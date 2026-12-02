"""Merge multiple OpenAPI documents into one specification."""
from copy import deepcopy
from typing import Any

from openapi_spec_tools.core.logging import get_logger
from openapi_spec_tools.core.properties import PropertyMap
from openapi_spec_tools.core.types import HttpMethod
from openapi_spec_tools.core.types import OasField

logger = get_logger(__name__)

_TEXT_FIELDS = {OasField.SUMMARY.value, OasField.DESCRIPTION.value}
_MIN_VERSION_PARTS = 2
_VERSION_PARTS = 3
_MISSING = object()


def merge_oas(sources: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Merge OpenAPI documents into one specification.

    ``sources`` maps a label, usually a filename, to a parsed document. Every document
    must use the same major and minor OpenAPI version. The result uses the newest patch
    version. ``info`` keeps values shared by every document that has an info object.
    Top-level ``servers`` keep entries whose ``url`` is present in every document,
    using the first document's server objects and order. When no URL is shared, each
    document's default server is copied onto operations that inherit the root server.

    ``paths`` and ``components`` accept a repeated name when the only differences are
    ``summary`` or ``description`` fields. Any other difference is an error. The first
    document supplies the kept object.

    Warnings are logged when ``info`` has nothing in common, or when servers are
    declared but none are shared. The returned list contains errors. An empty list
    means the merged document is complete.
    """
    version, errors = merge_version(sources)
    if errors:
        return {}, errors

    info, info_errors = merge_info(sources)
    servers = merge_servers(sources)
    if not servers:
        filenames = ", ".join(sources)
        logger.warning(f"No servers are common across {filenames}")
        sources = update_servers(sources)

    components, component_errors = merge_components(sources)
    paths, path_errors = merge_paths(sources)

    errors.extend(info_errors)
    errors.extend(component_errors)
    errors.extend(path_errors)

    result: dict[str, Any] = {OasField.OPENAPI.value: version, OasField.INFO.value: info}
    if servers:
        result[OasField.SERVERS.value] = servers
    result[OasField.PATHS.value] = paths
    if components:
        result[OasField.COMPONENTS.value] = components
    return result, errors


def merge_version(sources: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    """Choose the newest patch among documents that share a major and minor version."""
    if not sources:
        return "", ["No OpenAPI documents to merge"]

    errors: list[str] = []
    parsed: list[tuple[str, tuple[int, int, int], str]] = []
    for filename, spec in sources.items():
        raw = spec.get(OasField.OPENAPI)
        version = _parse_version(raw)
        if version is None:
            errors.append(f"{filename} has an invalid openapi version: {raw!r}")
        else:
            parsed.append((filename, version, str(raw)))
    if errors:
        return "", errors

    major = parsed[0][1][0]
    if any(version[0] != major for _, version, _ in parsed):
        return "", [_version_error("major", parsed)]
    minor = parsed[0][1][1]
    if any(version[1] != minor for _, version, _ in parsed):
        return "", [_version_error("minor", parsed)]

    _name, _version, raw = max(parsed, key=lambda item: (item[1], item[2].count(".")))
    return raw, []


def _parse_version(raw: Any) -> tuple[int, int, int] | None:
    """Return major, minor, and patch for an OpenAPI version string."""
    if not isinstance(raw, str):
        return None
    pieces = raw.split(".")
    if len(pieces) < _MIN_VERSION_PARTS or len(pieces) > _VERSION_PARTS:
        return None
    numbers: list[int] = []
    for piece in pieces:
        if not piece.isdigit():
            return None
        numbers.append(int(piece))
    while len(numbers) < _VERSION_PARTS:
        numbers.append(0)
    return numbers[0], numbers[1], numbers[2]


def _version_error(level: str, parsed: list[tuple[str, tuple[int, int, int], str]]) -> str:
    """Describe documents whose OpenAPI versions disagree at ``level``."""
    details = ", ".join(f"{name} is {raw}" for name, _version, raw in parsed)
    return f"OpenAPI versions must be the same {level} version: {details}"


def merge_info(sources: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Return the info values that are identical in every document that has info.

    Documents with no info object, either ``None`` or an empty mapping, are ignored.
    """
    if not sources:
        return {}, ["No OpenAPI documents to merge"]

    infos: list[dict[str, Any]] = []
    errors: list[str] = []
    for filename, spec in sources.items():
        info = spec.get(OasField.INFO)
        if not info:
            logger.info(f"No info found for {filename}")
            continue
        if not isinstance(info, dict):
            errors.append(f"{filename} info must be an object")
            continue
        infos.append(info)
    if errors:
        return {}, errors

    common = _common_value(infos)
    if not isinstance(common, dict):
        filenames = ", ".join(sources)
        logger.warning(f"No common elements in info across {filenames}")
        return {}, []
    return common, []


def _common_value(values: list[Any]) -> Any:
    """Return the value shared by every item, or a missing marker."""
    if not values:
        return _MISSING
    if all(isinstance(value, dict) for value in values):
        return _common_mapping(values)
    first = values[0]
    if all(value == first for value in values):
        return deepcopy(first)
    return _MISSING


def _common_mapping(values: list[dict[str, Any]]) -> Any:
    """Return the nested mapping entries shared by every input."""
    shared_keys = [key for key in values[0] if all(key in value for value in values)]
    result: dict[str, Any] = {}
    for key in shared_keys:
        child = _common_value([value[key] for value in values])
        if child is not _MISSING:
            result[key] = child
    if not result:
        return _MISSING
    return result


def merge_servers(sources: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Return servers whose URL is present in every document.

    The result uses the first document's server objects and order. Other server fields
    are not compared.
    """
    spec_servers = [_server_list(spec) for spec in sources.values()]
    if not spec_servers:
        return []

    shared_urls = set.intersection(*({server.get(OasField.URL) for server in servers} for servers in spec_servers))
    result: list[dict[str, Any]] = []
    seen: set[Any] = set()
    for server in spec_servers[0]:
        url = server.get(OasField.URL)
        if url in shared_urls and url not in seen:
            result.append(deepcopy(server))
            seen.add(url)
    return result


def update_servers(sources: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Copy each document's default server onto operations that inherit it.

    Used when no server is shared, so dropping the root server list does not change
    which server an operation calls. Documents that declare no servers are left as
    they are, and no warning is logged when none of the documents declare a server.
    """
    return {filename: _propagate_default_server(spec) for filename, spec in sources.items()}


def _server_list(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the document's server objects, skipping malformed entries."""
    servers = spec.get(OasField.SERVERS) or []
    if not isinstance(servers, list):
        return []
    return [server for server in servers if isinstance(server, dict)]


def _propagate_default_server(spec: dict[str, Any]) -> dict[str, Any]:
    """Copy the first root server onto operations that inherit it.

    An operation keeps its own servers. A path with servers also keeps them, and its
    operations continue to inherit that list instead of the root default.
    """
    spec = deepcopy(spec)
    servers = _server_list(spec)
    if not servers:
        return spec
    default = deepcopy(servers[0])
    paths = spec.get(OasField.PATHS) or {}
    if not isinstance(paths, dict):
        return spec
    for path_item in paths.values():
        _set_path_server(path_item, default)
    return spec


def _set_path_server(path_item: Any, default: dict[str, Any]) -> None:
    """Record ``default`` on operations in ``path_item`` that inherit the root server."""
    if not isinstance(path_item, dict) or path_item.get(OasField.SERVERS):
        return
    for method, operation in path_item.items():
        if not HttpMethod.is_value(method) or not isinstance(operation, dict):
            continue
        if operation.get(OasField.SERVERS):
            continue
        operation[OasField.SERVERS.value] = [deepcopy(default)]


def merge_components(sources: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Merge every component section. Conflicting names are errors."""
    if not sources:
        return {}, ["No OpenAPI documents to merge"]

    errors: list[str] = []
    sections: list[str] = []
    seen: set[str] = set()
    for filename, spec in sources.items():
        components = spec.get(OasField.COMPONENTS) or {}
        if not isinstance(components, dict):
            errors.append(f"{filename} components must be an object")
            continue
        for section in components:
            if section not in seen:
                seen.add(section)
                sections.append(section)

    merged: dict[str, Any] = {}
    for section in sections:
        grouped: dict[str, dict[str, Any]] = {}
        for filename, spec in sources.items():
            items, error = _component_section(filename, spec, section)
            if error:
                errors.append(error)
            grouped[filename] = items
        items, item_errors = _merge_maps(grouped, f"component {section}")
        errors.extend(item_errors)
        if items:
            merged[section] = items
    return merged, errors


def _component_section(
    name: str,
    spec: dict[str, Any],
    section: str,
) -> tuple[dict[str, Any], str | None]:
    """Return one component section, or an error when it is not an object."""
    components = spec.get(OasField.COMPONENTS) or {}
    if not isinstance(components, dict) or section not in components:
        return {}, None
    items = components.get(section) or {}
    if not isinstance(items, dict):
        return {}, f"{name} components.{section} must be an object"
    return items, None


def merge_paths(sources: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Merge path items. Conflicting paths are errors."""
    if not sources:
        return {}, ["No OpenAPI documents to merge"]

    grouped: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for filename, spec in sources.items():
        paths = spec.get(OasField.PATHS) or {}
        if not isinstance(paths, dict):
            errors.append(f"{filename} paths must be an object")
            paths = {}
        grouped[filename] = paths
    merged, merge_errors = _merge_maps(grouped, "path")
    return merged, errors + merge_errors


def merge_property_maps(*prop_maps: PropertyMap) -> PropertyMap:
    """Combine property maps, keeping every reference for a shared property name."""
    found: PropertyMap = {}
    for prop_map in prop_maps:
        for name, references in prop_map.items():
            existing = found.setdefault(name, [])
            for reference in references:
                if reference not in existing:
                    existing.append(reference)
    return PropertyMap(sorted(found.items()))


def _merge_maps(
    grouped: dict[str, dict[str, Any]],
    label: str,
) -> tuple[dict[str, Any], list[str]]:
    """Merge named objects, allowing summary and description to differ."""
    merged: dict[str, Any] = {}
    owners: dict[str, str] = {}
    comparable: dict[str, Any] = {}
    errors: list[str] = []
    for source, items in grouped.items():
        for key, body in items.items():
            if key not in merged:
                merged[key] = deepcopy(body)
                owners[key] = source
                comparable[key] = _ignoring_text(body)
                continue
            if _ignoring_text(body) != comparable[key]:
                errors.append(f"{label} '{key}' conflicts between {owners[key]} and {source}")
    return merged, errors


def _ignoring_text(value: Any) -> Any:
    """Remove summary and description fields at every level."""
    if isinstance(value, dict):
        return {
            key: _ignoring_text(item)
            for key, item in value.items()
            if key not in _TEXT_FIELDS
        }
    if isinstance(value, list):
        return [_ignoring_text(item) for item in value]
    return value
