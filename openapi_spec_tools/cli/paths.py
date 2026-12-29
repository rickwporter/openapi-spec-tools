#!/usr/bin/env python3
"""Implement the 'oas analyze paths' CLI commands."""
from typing import Annotated

import typer
import yaml
from rich_objects import console_factory

from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.constants import INDENT
from openapi_spec_tools.cli.utils import error_out
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.core import HttpMethod
from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import determine_path_prefixes
from openapi_spec_tools.core import filter_paths
from openapi_spec_tools.core import find_paths
from openapi_spec_tools.core import find_references
from openapi_spec_tools.core import map_models
from openapi_spec_tools.core import model_filter
from openapi_spec_tools.core import operation_id
from openapi_spec_tools.core import unmap_models

app = typer.Typer(no_args_is_help=True, short_help="Inspect things related to paths")

PathContainsOption = Annotated[
    str | None,
    typer.Option("--contains", help="Match paths that contain this value"),
]
PathStartsOption = Annotated[
    str | None,
    typer.Option("--starts", help="Match paths that start with this value"),
]
PathSegmentOption = Annotated[
    str | None,
    typer.Option("--segment", help="Match paths with a segment, equal to this value"),
]
PathSubpathOption = Annotated[
    bool,
    typer.Option("--sub-paths", help="Include sub-paths of the search value"),
]
PathModelsOption = Annotated[bool, typer.Option("--models", help="Include the referenced models")]

@app.command(name="list", short_help="List paths in OpenAPI spec")
def paths_list(
    filename: OpenApiFilenameArgument,
    contains: PathContainsOption = None,
    starts: PathStartsOption = None,
    segment: PathSegmentOption = None,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)

    criteria = []
    if contains:
        criteria.append(f"matching '{contains}'")
    if starts:
        starts = starts if starts.startswith("/") else "/" + starts
        criteria.append(f"starting with '{starts}'")
    if segment:
        criteria.append(f"with segment '{segment}'")
    match_info = "" if not criteria else " " + ", ".join(criteria)

    paths = filter_paths(spec.get(OasField.PATHS, {}), contains, starts, segment)
    names = sorted(paths.keys())

    console = console_factory()
    if not names:
        console.print(f"No paths found{match_info}")
    else:
        console.print(f"Found {len(names)} paths{match_info}:")
        for name in names:
            console.print(f"{INDENT}{name}")

    return


@app.command(name="prefixes", short_help="List path prefixes in OpenAPI spec")
def paths_prefixes(
    filename: OpenApiFilenameArgument,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)
    prefixes = determine_path_prefixes(spec)

    console = console_factory()
    if not prefixes:
        console.print("No prefixes found")
    else:
        console.print(f"Found {len(prefixes)} prefixes:")
        for prefix in prefixes:
            console.print(f"{INDENT}{prefix}")

    return


@app.command(name="show", short_help="Show the path schema")
def paths_show(
    filename: OpenApiFilenameArgument,
    path_name: Annotated[str, typer.Argument(help="Name of the path to show")],
    include_subpaths: PathSubpathOption = False,
    include_models: PathModelsOption = False,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)

    paths = find_paths(spec.get(OasField.PATHS, {}), path_name, include_subpaths)
    if not paths:
        error_out(f"failed to find {path_name}")

    if include_models:
        references = find_references(paths)
        models = map_models(spec.get(OasField.COMPONENTS, {}))
        used = model_filter(models, references)
        results = {
            OasField.PATHS.value: paths,
            OasField.COMPONENTS.value: unmap_models(used),
        }
        paths = results

    console = console_factory()
    console.print(yaml.dump(paths, indent=len(INDENT)))
    return



@app.command(name="ops", short_help="Show the operations in the specified path")
def paths_operations(
    filename: OpenApiFilenameArgument,
    path_name: Annotated[str, typer.Option(help="Name of the path to show")],
    include_subpaths: PathSubpathOption = False,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)

    result = {}
    paths = find_paths(spec.get(OasField.PATHS, {}), path_name, include_subpaths)
    for path, path_data in paths.items():
        for method, op_data in path_data.items():
            if not HttpMethod.is_value(method) or not isinstance(op_data, dict):
                continue
            op_id = operation_id(op_data, method, path)
            result.setdefault(path, []).append(op_id)

    if not result:
        error_out(f"failed to find {path_name}")

    console = console_factory()
    console.print(yaml.dump(result, indent=len(INDENT)))
    return
