"""Collection of utilities used for expanding the OpenAPI spec models."""
from copy import deepcopy
from typing import Any

from openapi_spec_tools.core.logging import get_logger
from openapi_spec_tools.core.types import OasField
from openapi_spec_tools.core.utils import reference_classname
from openapi_spec_tools.core.utils import short_ref

logger = get_logger(__name__)


def _merge_owned(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Merge ``overlay`` onto ``base`` by adopting objects this expansion already owns.

    A property in ``overlay`` replaces a property of the same name in ``base``.
    ``base`` is updated and returned. Callers that still share their inputs with
    someone else copy those inputs first; see ``merge_schema``.
    """
    for key, value in overlay.items():
        if key == OasField.PROPS and isinstance(value, dict):
            properties = dict(base.get(key, {}))
            properties.update(value)
            base[key] = properties
        elif key == OasField.REQUIRED and isinstance(value, list):
            base[key] = list(dict.fromkeys([*base.get(key, []), *value]))
        else:
            base[key] = value
    return base


def merge_schema(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Merge ``overlay`` onto ``base``, combining properties and required lists.

    A property in ``overlay`` replaces a property of the same name in ``base``.
    Both inputs are copied and left unchanged.
    """
    return _merge_owned(deepcopy(base), deepcopy(overlay))


def expand_schema(
    schema: dict[str, Any] | None,
    components: dict[str, Any],
    reference: str | None = None,
) -> dict[str, Any]:
    """Resolve ``$ref`` values and merge ``allOf`` items into one schema.

    The walk is single-pass: nested schemas are expanded, then merged, and that
    result is returned. Each component is expanded once per call. A later ``$ref``
    receives a copy of the cached body, which is where copying happens. The copy
    is what gets an ``x-reference`` stamp, so stamps and caller mutations do not
    alias the cache or the original component.

    A ``$ref`` already on the stack is omitted. That result is not cached, because
    the omitted reference depends on the path that reached it. A reference that
    cannot be resolved is left in place. A resolved reference records its short
    name in ``x-reference``, and in ``x-enum`` when it has an ``enum`` list.
    Properties brought in by that reference record the same name, unless they
    already have an ``x-reference``. Later ``allOf`` items replace properties that
    share a name. ``components`` is the OpenAPI components object used to resolve
    references.
    """
    # Component name -> expanded body, without the caller's x-reference stamp.
    cache: dict[str, dict[str, Any]] = {}

    def _model(ref: str) -> dict[str, Any] | None:
        """Return the component schema named by ``ref``."""
        value: Any = components
        for key in short_ref(ref).split("/"):
            if not key or not isinstance(value, dict):
                return None
            value = value.get(key)
            if not value:
                return None
        return value

    def _mark_reference_properties(expanded: dict[str, Any], class_name: str) -> None:
        """Record ``class_name`` on properties brought in by a resolved reference."""
        properties = expanded.get(OasField.PROPS)
        if not isinstance(properties, dict):
            return
        for prop in properties.values():
            if isinstance(prop, dict):
                prop.setdefault(OasField.X_REF.value, class_name)

    def _stamp(expanded: dict[str, Any], ref: str) -> dict[str, Any]:
        """Record ``ref`` on a private copy of an expanded component."""
        class_name = reference_classname(ref)
        expanded[OasField.X_REF.value] = class_name
        enum = expanded.get(OasField.ENUM)
        if enum and isinstance(enum, list):
            expanded[OasField.X_ENUM.value] = class_name
        _mark_reference_properties(expanded, class_name)
        logger.debug(f"expanded reference to {class_name}")
        return expanded

    def _expand_value(value: Any, seen: set[str]) -> tuple[Any, bool]:
        """Expand schemas in ``value``.

        The boolean is true when a ``$ref`` already on the stack was omitted.
        """
        if isinstance(value, dict):
            return _expand(value, seen)
        if isinstance(value, list):
            cyclic = False
            items = []
            for item in value:
                expanded, item_cyclic = _expand_value(item, seen)
                items.append(expanded)
                cyclic = cyclic or item_cyclic
            return items, cyclic
        return value, False

    def _expanded_component(ref: str, seen: set[str]) -> tuple[dict[str, Any] | None, bool]:
        """Return a private copy of the expanded component named by ``ref``.

        The boolean is true when expansion omitted a ``$ref`` already on the stack.
        That result is not cached. A missing component returns ``None``.
        """
        seen.add(ref)
        try:
            target = _model(ref)
            if not target:
                return None, False
            cached = cache.get(ref)
            if cached is not None:
                return deepcopy(cached), False
            built, cyclic = _expand(target, seen)
            if cyclic:
                return built, True
            cache[ref] = built
            return deepcopy(built), False
        finally:
            seen.remove(ref)

    def _expand(model: dict[str, Any] | None, seen: set[str]) -> tuple[dict[str, Any], bool]:
        """Expand one schema.

        The boolean is true when a ``$ref`` already on the stack was omitted.
        """
        if not model:
            return {}, False

        pending = dict(model)
        resolved: dict[str, Any] = {}
        cyclic = False

        ref = pending.pop(OasField.REFS, None)
        if ref and ref not in seen:
            expanded, cyclic = _expanded_component(ref, seen)
            if expanded is None:
                pending[OasField.REFS.value] = ref
                logger.warning(f"unable to find {ref} model")
            else:
                resolved = _stamp(expanded, ref)
        elif ref:
            cyclic = True

        for item in pending.pop(OasField.ALL_OF, None) or []:
            expanded, item_cyclic = _expand(item, seen)
            resolved = _merge_owned(resolved, expanded)
            cyclic = cyclic or item_cyclic

        if pending:
            expanded_pending: dict[str, Any] = {}
            for key, value in pending.items():
                expanded, item_cyclic = _expand_value(value, seen)
                expanded_pending[key] = expanded
                cyclic = cyclic or item_cyclic
            resolved = _merge_owned(resolved, expanded_pending)
        return resolved, cyclic

    result, _cyclic = _expand(schema, set())
    if reference:
        _mark_reference_properties(result, reference_classname(reference))

    return result
