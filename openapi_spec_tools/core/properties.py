"""Utilities for finding property names in an OpenAPI specification.

``$ref`` values are not followed. Nested property names stay on the element that
contains them. Each name maps to the parents that define it.
"""

from typing import Any
from typing import Iterator

from pydantic import BaseModel

from openapi_spec_tools.core.constants import NULL_TYPES
from openapi_spec_tools.core.types import HttpMethod
from openapi_spec_tools.core.types import OasField
from openapi_spec_tools.core.utils import operation_id

_PARAMETER = "parameter"
_REQUEST = "request"
_RESPONSE = "response"


class PropertyReference(BaseModel):
    """A parent that defines a property.

    ``parent`` is the component or operation that contains the property. ``required`` and
    ``read_only`` describe that use. ``oas_type`` is the schema type, or an empty string when the
    schema does not set one. A list of types is joined with ``|``.
    """

    parent: str
    required: bool
    read_only: bool
    oas_type: str


PropertyMap = dict[str, list[PropertyReference]]


def _component_source(section: str, name: str) -> str:
    """Return the source id for a component model."""
    return f"component/{section}/{name}"


def _operation_source(op_id: str, kind: str) -> str:
    """Return the source id for an operation parameter, request, or response."""
    return f"{kind}/{op_id}"


def _schema_type(schema: Any) -> str:
    """Return the schema ``type`` as a string.

    OAS 3.0 ``nullable: true`` appends ``null`` when that type is not already listed.
    """
    if not isinstance(schema, dict):
        return ""

    schema_type = schema.get(OasField.TYPE)
    if schema_type is None:
        return ""

    if isinstance(schema_type, list):
        types = [str(item) for item in schema_type]
    else:
        types = [str(schema_type)]

    if schema.get(OasField.NULLABLE) is True and not any(nt in types for nt in NULL_TYPES):
        types.append("null")
    return "|".join(types)


def _parameter_type(param: dict[str, Any]) -> str:
    """Return the type declared by a parameter schema."""
    schema = param.get(OasField.SCHEMA)
    if isinstance(schema, dict):
        return _schema_type(schema)

    content = param.get(OasField.CONTENT)
    if not isinstance(content, dict):
        return ""
    for media in content.values():
        if isinstance(media, dict):
            media_type = _schema_type(media.get(OasField.SCHEMA))
            if media_type:
                return media_type
    return ""


def _add_reference(
    found: PropertyMap,
    name: str,
    parent: str,
    required: bool,
    read_only: bool,
    schema_type: str,
) -> None:
    """Record one parent for ``name``, skipping an identical reference."""
    reference = PropertyReference(parent=parent, required=required, read_only=read_only, oas_type=schema_type)
    references = found.setdefault(name, [])
    if reference not in references:
        references.append(reference)


def _is_read_only(schema: Any) -> bool:
    """Return whether ``schema`` sets ``readOnly`` to true."""
    return isinstance(schema, dict) and schema.get(OasField.READ_ONLY) is True


def _is_required_schema(schema: Any) -> bool:
    """Return whether a property schema sets ``required`` to true."""
    return isinstance(schema, dict) and schema.get(OasField.REQUIRED) is True


def _required_names(node: Any) -> set[str]:
    """Return the names in ``node``'s required array."""
    if not isinstance(node, dict):
        return set()
    required = node.get(OasField.REQUIRED)
    if not isinstance(required, list):
        return set()
    return {item for item in required if isinstance(item, str)}


def _applicable_required(node: dict[str, Any], inherited: set[str]) -> set[str]:
    """Return required names for properties defined on this composed schema.

    Includes this schema's required list, ``inherited`` names, and required lists on immediate
    ``allOf`` items so those names apply to every sibling in the composed object.
    """
    names = set(inherited)
    names |= _required_names(node)
    items = node.get(OasField.ALL_OF)
    if isinstance(items, list):
        for item in items:
            names |= _required_names(item)
    return names


def _parameter_read_only(param: dict[str, Any]) -> bool:
    """Return whether a parameter or its schema is read-only."""
    if _is_read_only(param) or _is_read_only(param.get(OasField.SCHEMA)):
        return True

    content = param.get(OasField.CONTENT)
    if not isinstance(content, dict):
        return False
    return any(isinstance(media, dict) and _is_read_only(media.get(OasField.SCHEMA)) for media in content.values())


def _record_properties(
    found: PropertyMap,
    node: Any,
    owner: str,
    inherited_required: set[str] | None = None,
) -> None:
    """Record property names defined under ``node`` for ``owner``."""
    if isinstance(node, list):
        for item in node:
            _record_properties(found, item, owner, inherited_required)
        return
    if not isinstance(node, dict):
        return

    applicable = _applicable_required(node, inherited_required or set())
    properties = node.get(OasField.PROPS)
    if isinstance(properties, dict):
        for name, prop_schema in properties.items():
            _add_reference(
                found,
                str(name),
                owner,
                required=str(name) in applicable or _is_required_schema(prop_schema),
                read_only=_is_read_only(prop_schema),
                schema_type=_schema_type(prop_schema),
            )
            _record_properties(found, prop_schema, owner)

    _record_properties(found, node.get(OasField.ALL_OF), owner, applicable)
    for keyword in (OasField.ANY_OF, OasField.ONE_OF, OasField.ITEMS, OasField.SCHEMA):
        _record_properties(found, node.get(keyword), owner)

    additional = node.get(OasField.ADDITIONAL_PROPS)
    if isinstance(additional, dict):
        _record_properties(found, additional, owner)

    content = node.get(OasField.CONTENT)
    if isinstance(content, dict):
        for media in content.values():
            if isinstance(media, dict):
                _record_properties(found, media.get(OasField.SCHEMA), owner)


def _record_parameter(found: PropertyMap, param: Any, owner: str) -> None:
    """Record a parameter name, and properties defined on its schema, for ``owner``."""
    if isinstance(param, dict):
        name = param.get(OasField.NAME)
        if isinstance(name, str) and name:
            _add_reference(
                found,
                name,
                owner,
                required=param.get(OasField.REQUIRED) is True,
                read_only=_parameter_read_only(param),
                schema_type=_parameter_type(param),
            )

    _record_properties(found, param, owner)


def _record_parameter_list(found: PropertyMap, params: Any, owner: str) -> None:
    """Record each parameter in ``params`` for ``owner``."""
    if not isinstance(params, list):
        return

    for param in params:
        _record_parameter(found, param, owner)


def _iter_operations(paths: Any) -> Iterator[tuple[dict[str, Any], dict[str, Any], str]]:
    """Yield each path item, its operation, and that operation's id."""
    if not isinstance(paths, dict):
        return

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if not HttpMethod.is_value(method) or not isinstance(operation, dict):
                continue
            yield path_item, operation, operation_id(operation, str(method), str(path))


def map_model_properties(schema: dict[str, Any]) -> PropertyMap:
    """Map property names to the component models that define them.

    Every component section is included. Parents use ``component/<section>/<name>``, such as
    ``component/schemas/Pet`` or ``component/parameters/Filter``.
    """
    found: PropertyMap = {}
    components = schema.get(OasField.COMPONENTS, {})
    if not isinstance(components, dict):
        return found

    for section, models in components.items():
        if not isinstance(models, dict):
            continue
        for name, model in models.items():
            section_name = section.value if isinstance(section, OasField) else section
            _record_properties(found, model, _component_source(section_name, name))
    return found


def map_parameter_properties(schema: dict[str, Any]) -> PropertyMap:
    """Map operation parameter names, and properties on those schemas, to their operations.

    Path-level parameters are included. Parents use ``parameter/<operationId>``.
    """
    found: PropertyMap = {}
    for path_item, operation, op_id in _iter_operations(schema.get(OasField.PATHS)):
        owner = _operation_source(op_id, _PARAMETER)
        _record_parameter_list(found, path_item.get(OasField.PARAMS), owner)
        _record_parameter_list(found, operation.get(OasField.PARAMS), owner)
    return found


def map_request_properties(schema: dict[str, Any]) -> PropertyMap:
    """Map property names defined by operation request bodies.

    Parents use ``request/<operationId>``.
    """
    found: PropertyMap = {}
    for _path_item, operation, op_id in _iter_operations(schema.get(OasField.PATHS)):
        owner = _operation_source(op_id, _REQUEST)
        _record_properties(found, operation.get(OasField.REQ_BODY), owner)
    return found


def map_response_properties(schema: dict[str, Any]) -> PropertyMap:
    """Map property names defined by operation responses.

    Parents use ``response/<operationId>``.
    """
    found: PropertyMap = {}
    for _path_item, operation, op_id in _iter_operations(schema.get(OasField.PATHS)):
        responses = operation.get(OasField.RESPONSES)
        if not isinstance(responses, dict):
            continue
        owner = _operation_source(op_id, _RESPONSE)
        for response in responses.values():
            _record_properties(found, response, owner)
    return found
