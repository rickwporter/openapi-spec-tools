"""Infer layout pagination parameters from an OpenAPI specification.

The collection of *_NAMES reflect the values that have been seen. There may be misses, or false positives
with these collections -- they are not intended to catch everything.
"""
from __future__ import annotations

from typing import Any

from openapi_spec_tools.core import DEFAULT_SUPPORTED_CONTENT
from openapi_spec_tools.core import NULL_TYPES
from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import expand_schema
from openapi_spec_tools.core import map_operations
from openapi_spec_tools.layout.types import PaginationField
from openapi_spec_tools.layout.types import PaginationSource

# Candidate names are ordered from most to least common. Matching names are kept,
# ordered by frequency, then by this candidate order.
PAGE_SIZE_NAMES = (
    "limit",
    "page_size",
    "pageSize",
    "per_page",
    "perPage",
    "page[size]",
    "page_limit",
    "pageLimit",
    "page-size",
    "max_results",
    "maxResults",
    "_limit",
    "count",
    "size",
)
PAGE_START_NAMES = (
    "page",
    "page_number",
    "pageNumber",
    "page[number]",
    "page_num",
    "pageNum",
)
ITEM_START_INTEGER_NAMES = (
    "offset",
    "skip",
    "start",
    "_skip",
    "from",
    "startAt",
    "start_at",
)
ITEM_START_STRING_NAMES = (
    "cursor",
    "after",
    "page[cursor]",
    "page_token",
    "pageToken",
    "page_cursor",
    "next_token",
    "nextToken",
    "starting_after",
    "startingAfter",
)
ITEM_START_NAMES = ITEM_START_INTEGER_NAMES + ITEM_START_STRING_NAMES
ITEMS_NAMES = (
    "data",
    "results",
    "items",
    "records",
    "values",
    "entries",
)
NEXT_LEAF_NAMES = (
    "next",
    "next_page",
    "nextPage",
    "next_url",
    "nextUrl",
    "nextURL",
    "next-url",
    "next_page_url",
    "nextPageUrl",
    "nextPageURL",
)
NEXT_PARENT_NAMES = (
    "links",
    "pagination",
    "meta",
    "paging",
    "page",
)
INTEGER_TYPES = frozenset({"integer", "number"})
STRING_TYPES = frozenset({"string"})
DISPLAY_ORDER = (
    PaginationField.PAGE_SIZE,
    PaginationField.PAGE_START,
    PaginationField.ITEM_START,
    PaginationField.ITEM_PROP,
    PaginationField.NEXT_PROP,
)


def _schema_types(schema: dict[str, Any]) -> set[str]:
    """Return the non-null type names declared on ``schema``."""
    declared = schema.get(OasField.TYPE)
    if isinstance(declared, list):
        return {item for item in declared if isinstance(item, str) and item not in NULL_TYPES}
    if isinstance(declared, str) and declared not in NULL_TYPES:
        return {declared}
    return set()


def _types_match(found: set[str], allowed: frozenset[str]) -> bool:
    """Return true when ``found`` is empty or overlaps ``allowed``."""
    if not found:
        return True
    return bool(found & allowed)


def _resolve_parameter(param: dict[str, Any], components: dict[str, Any]) -> dict[str, Any]:
    """Return the parameter, resolving a ``$ref`` into ``components.parameters``."""
    reference = param.get(OasField.REFS)
    if not reference or not isinstance(reference, str):
        return param

    parts = [part for part in reference.split("/") if part and part not in {"#", OasField.COMPONENTS.value}]
    value: Any = components
    for part in parts:
        value = value.get(part) if isinstance(value, dict) else None
        if not isinstance(value, dict):
            return param
    return value


def _query_parameters(op_data: dict[str, Any], components: dict[str, Any]) -> list[dict[str, Any]]:
    """Return resolved query parameters from the path item and the operation."""
    raw = [
        *(op_data.get(OasField.X_PATH_PARAMS) or []),
        *(op_data.get(OasField.PARAMS) or []),
    ]
    resolved = []
    for param in raw:
        if not isinstance(param, dict):
            continue
        item = _resolve_parameter(param, components)
        if item.get(OasField.IN) == "query" and item.get(OasField.NAME):
            resolved.append(item)
    return resolved


def _success_response_schema(op_data: dict[str, Any], components: dict[str, Any]) -> dict[str, Any] | None:
    """Return the first successful response body with a supported content type."""
    responses = op_data.get(OasField.RESPONSES) or {}
    if not isinstance(responses, dict):
        return None

    for code, data in responses.items():
        if not str(code).startswith("2") or not isinstance(data, dict):
            continue
        content = data.get(OasField.CONTENT) or {}
        if not isinstance(content, dict):
            continue
        for content_type, details in content.items():
            if content_type not in DEFAULT_SUPPORTED_CONTENT or not isinstance(details, dict):
                continue
            schema = details.get(OasField.SCHEMA)
            if isinstance(schema, dict):
                return expand_schema(schema, components, schema.get(OasField.REFS))
    return None


def _record(hits: dict[str, list[str]], name: str, operation_id: str) -> None:
    """Record that ``operation_id`` uses pagination name ``name``."""
    operations = hits.setdefault(name, [])
    if operation_id not in operations:
        operations.append(operation_id)


def _order(candidates: tuple[str, ...], hits: dict[str, list[str]]) -> list[PaginationSource]:
    """Return every matching candidate, most frequent first, then candidate order."""
    ranked = [
        (len(hits[name]), rank, name)
        for rank, name in enumerate(candidates)
        if hits.get(name)
    ]
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [
        PaginationSource(name=name, operation_ids=sorted(hits[name]))
        for _, _, name in ranked
    ]


def _collect_query_hits(
    params: list[dict[str, Any]],
    operation_id: str,
    hits: dict[PaginationField, dict[str, list[str]]],
) -> None:
    """Record query parameters that look like pagination controls."""
    by_name = {param[OasField.NAME]: param for param in params}

    def _match(field: PaginationField, names: tuple[str, ...], allowed: frozenset[str]) -> None:
        for name in names:
            param = by_name.get(name)
            if not param:
                continue
            types = _schema_types(param.get(OasField.SCHEMA) if isinstance(param.get(OasField.SCHEMA), dict) else param)
            if _types_match(types, allowed):
                _record(hits[field], name, operation_id)

    _match(PaginationField.PAGE_SIZE, PAGE_SIZE_NAMES, INTEGER_TYPES)
    _match(PaginationField.PAGE_START, PAGE_START_NAMES, INTEGER_TYPES)
    _match(PaginationField.ITEM_START, ITEM_START_INTEGER_NAMES, INTEGER_TYPES)
    _match(PaginationField.ITEM_START, ITEM_START_STRING_NAMES, STRING_TYPES)


def _collect_body_hits(
    schema: dict[str, Any] | None,
    operation_id: str,
    hits: dict[PaginationField, dict[str, list[str]]],
) -> None:
    """Record response body properties that look like pagination wrappers."""
    if not isinstance(schema, dict):
        return

    properties = schema.get(OasField.PROPS)
    if not isinstance(properties, dict):
        return

    for name in ITEMS_NAMES:
        item = properties.get(name)
        if isinstance(item, dict) and "array" in _schema_types(item):
            _record(hits[PaginationField.ITEM_PROP], name, operation_id)

    for name in NEXT_LEAF_NAMES:
        if isinstance(properties.get(name), dict):
            _record(hits[PaginationField.NEXT_PROP], name, operation_id)

    for parent in NEXT_PARENT_NAMES:
        nested = properties.get(parent)
        if not isinstance(nested, dict):
            continue
        nested_props = nested.get(OasField.PROPS)
        if not isinstance(nested_props, dict):
            continue
        for leaf in NEXT_LEAF_NAMES:
            if isinstance(nested_props.get(leaf), dict):
                _record(hits[PaginationField.NEXT_PROP], f"{parent}.{leaf}", operation_id)


def infer_pagination(oas: dict[str, Any]) -> dict[PaginationField, list[PaginationSource]]:
    """Infer pagination parameter names from query parameters and response bodies.

    Each pagination field maps to a list of ``PaginationSource`` values, one per
    matching name. Names are ordered by frequency, then by candidate order. Each
    source lists every operation that uses that name, sorted by operationId.
    """
    components = oas.get(OasField.COMPONENTS) or {}
    if not isinstance(components, dict):
        components = {}

    hits: dict[PaginationField, dict[str, list[str]]] = {
        PaginationField.PAGE_SIZE: {},
        PaginationField.PAGE_START: {},
        PaginationField.ITEM_START: {},
        PaginationField.ITEM_PROP: {},
        PaginationField.NEXT_PROP: {},
    }
    next_candidates = NEXT_LEAF_NAMES + tuple(
        f"{parent}.{leaf}" for parent in NEXT_PARENT_NAMES for leaf in NEXT_LEAF_NAMES
    )

    ops = map_operations(oas.get(OasField.PATHS) or {})
    for op_id, op_data in ops.items():
        _collect_query_hits(_query_parameters(op_data, components), op_id, hits)
        _collect_body_hits(_success_response_schema(op_data, components), op_id, hits)

    candidates = {
        PaginationField.PAGE_SIZE: PAGE_SIZE_NAMES,
        PaginationField.PAGE_START: PAGE_START_NAMES,
        PaginationField.ITEM_START: ITEM_START_NAMES,
        PaginationField.ITEM_PROP: ITEMS_NAMES,
        PaginationField.NEXT_PROP: next_candidates,
    }
    found: dict[PaginationField, list[PaginationSource]] = {}
    for field in DISPLAY_ORDER:
        sources = _order(candidates[field], hits[field])
        if sources:
            found[field] = sources
    return found
