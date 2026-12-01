#!/usr/bin/env python3
"""Implement the 'oas analyze properties' CLI commands."""

from copy import deepcopy
from enum import Enum
from typing import Annotated
from typing import Any
from typing import Callable

import typer
from rich_objects import console_factory

from openapi_spec_tools.cli.arguments import ExpansionOption
from openapi_spec_tools.cli.arguments import ExpansionType
from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.constants import INDENT
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli.utils import perform_expansion
from openapi_spec_tools.properties import PropertyMap
from openapi_spec_tools.properties import PropertyReference
from openapi_spec_tools.properties import map_model_properties
from openapi_spec_tools.properties import map_parameter_properties
from openapi_spec_tools.properties import map_request_properties
from openapi_spec_tools.properties import map_response_properties
from openapi_spec_tools.types import OasField

app = typer.Typer(no_args_is_help=True, short_help="Inspect things related to properties")

PropertyCollector = Callable[[dict[str, Any]], PropertyMap]


class PropertySource(str, Enum):
    """Kind of property to list."""

    ALL = "all"
    COMPONENTS = "components"
    REQUESTS = "requests"
    RESPONSES = "responses"
    PARAMETERS = "parameters"


_PROPERTY_MAPS: dict[PropertySource, PropertyCollector] = {
    PropertySource.COMPONENTS: map_model_properties,
    PropertySource.REQUESTS: map_request_properties,
    PropertySource.RESPONSES: map_response_properties,
    PropertySource.PARAMETERS: map_parameter_properties,
}


def _expand_schema(schema: Any, expansion: ExpansionType, components: dict[str, Any], reference: str | None) -> Any:
    """Expand or flatten one schema object."""
    if not isinstance(schema, dict):
        return schema
    return perform_expansion(expansion, schema, components, reference)


def _expand_parameters(container: dict[str, Any], expansion: ExpansionType, components: dict[str, Any]) -> None:
    """Expand parameter schemas stored on a path item or operation."""
    params = container.get(OasField.PARAMS)
    if not isinstance(params, list):
        return

    expanded = []
    for param in params:
        expanded.append(_expand_schema(param, expansion, components, None))
    container[OasField.PARAMS.value] = expanded


def _expand_spec(spec: dict[str, Any], expansion: ExpansionType) -> dict[str, Any]:
    """Return ``spec`` with component and operation schemas expanded or flattened.

    References are resolved against the original components. ``none`` returns ``spec`` unchanged.
    """
    if expansion == ExpansionType.NONE:
        return spec

    components = spec.get(OasField.COMPONENTS, {})
    if not isinstance(components, dict):
        components = {}

    prepared = deepcopy(spec)
    prepared_components = prepared.get(OasField.COMPONENTS)
    if isinstance(prepared_components, dict):
        for section, models in prepared_components.items():
            if not isinstance(models, dict):
                continue
            for name, model in list(models.items()):
                models[name] = _expand_schema(model, expansion, components, f"{section}/{name}")

    paths = prepared.get(OasField.PATHS)
    if isinstance(paths, dict):
        for path_item in paths.values():
            if not isinstance(path_item, dict):
                continue
            _expand_parameters(path_item, expansion, components)
            for method, operation in list(path_item.items()):
                if method == OasField.PARAMS or not isinstance(operation, dict):
                    continue
                _expand_parameters(operation, expansion, components)
                body = operation.get(OasField.REQ_BODY)
                if isinstance(body, dict):
                    operation[OasField.REQ_BODY.value] = _expand_schema(body, expansion, components, None)
                responses = operation.get(OasField.RESPONSES)
                if not isinstance(responses, dict):
                    continue
                for code, response in list(responses.items()):
                    responses[code] = _expand_schema(response, expansion, components, None)
    return prepared


def _parent_label(reference: PropertyReference) -> str:
    """Return the parent name with required and read-only markers."""
    parent = reference.parent
    if reference.required:
        parent += "*"
    if reference.read_only:
        parent += "+"
    return parent


def _merge_property_maps(*prop_maps: PropertyMap) -> PropertyMap:
    """Combine property maps, keeping every reference for a shared property name."""
    found: PropertyMap = {}
    for prop_map in prop_maps:
        for name, references in prop_map.items():
            existing = found.setdefault(name, [])
            for reference in references:
                if reference not in existing:
                    existing.append(reference)
    return PropertyMap(sorted(found.items()))


@app.command(name="list", short_help="List properties in OpenAPI spec")
def properties_list(
    filename: OpenApiFilenameArgument,
    search: Annotated[
        str | None,
        typer.Option("--contains", help="Search for this value in the property names"),
    ] = None,
    source: Annotated[
        PropertySource,
        typer.Option(
            "--source",
            case_sensitive=False,
            help="Property sources to list. Models come from components, and others come from operations.",
        ),
    ] = PropertySource.ALL,
    type_: Annotated[
        str | None,
        typer.Option(
            "--type",
            help="Only show properties of the specified OAS type (e.g. string, number, object, array).",
        ),
    ] = None,
    required: Annotated[
        bool | None,
        typer.Option(help="Show only parents whose reference is, or is not, required matching the specified value"),
    ] = None,
    read_only: Annotated[
        bool | None,
        typer.Option(help="Show only parents whose reference is, or is not, read_only matching the specified value"),
    ] = None,
    expansion: ExpansionOption = "none",
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = _expand_spec(open_oas_with_error_handling(filename), expansion)

    collectors = _PROPERTY_MAPS.values() if source == PropertySource.ALL else (_PROPERTY_MAPS[source],)
    properties = _merge_property_maps(*(collector(spec) for collector in collectors))
    criteria = []

    if search:
        criteria.append(f"matching '{search}'")
        needle = search.lower()
        properties = {name: refs for name, refs in properties.items() if needle in name.lower()}

    if type_:
        criteria.append(f"type='{type_}'")
        needle = type_.lower()
        updated = PropertyMap()
        for name, refs in properties.items():
            items = [ref for ref in refs if ref.oas_type.lower() == needle]
            if items:
                updated[name] = items
        properties = updated

    if required is not None:
        criteria.append(f"required='{required}'")
        updated = PropertyMap()
        for name, refs in properties.items():
            items = [ref for ref in refs if ref.required == required]
            if items:
                updated[name] = items
        properties = updated

    if read_only is not None:
        criteria.append(f"read_only='{read_only}'")
        updated = PropertyMap()
        for name, refs in properties.items():
            items = [ref for ref in refs if ref.read_only == read_only]
            if items:
                updated[name] = items
        properties = updated

    match_info = "" if not criteria else " " + ", ".join(criteria)

    console = console_factory()
    if not properties:
        console.print(f"No properties found{match_info}")
        return

    console.print(f"Found {len(properties)} properties{match_info}:")
    for name, references in properties.items():
        console.print(f"{INDENT}{name}:")
        for reference in sorted(references, key=lambda x: x.parent):
            console.print(f"{INDENT}{INDENT}{_parent_label(reference)}")

    console.print("'*' denotes a required value, and '+' denotes a read-only value")
    return
