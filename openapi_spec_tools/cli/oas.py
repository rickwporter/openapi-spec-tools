#!/usr/bin/env python3
"""Implement the 'oas' CLI with options for analyzing and modifying OpenAPI specs."""
from copy import deepcopy
from enum import Enum
from pathlib import Path
from typing import Annotated

import typer
import yaml
from rich_objects import console_factory

from openapi_spec_tools.cli.analyze import app as analyze_app
from openapi_spec_tools.cli.arguments import IndentOption
from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.arguments import UpdatedOpenApiFilenameOption
from openapi_spec_tools.cli.constants import FILENAME
from openapi_spec_tools.cli.constants import INDENT
from openapi_spec_tools.cli.history import app as history_app
from openapi_spec_tools.cli.references import app as references_app
from openapi_spec_tools.cli.utils import error_out
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli.utils import short_filename
from openapi_spec_tools.core import HttpMethod
from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import count_values
from openapi_spec_tools.core import find_diffs
from openapi_spec_tools.core import map_models
from openapi_spec_tools.core import merge_oas
from openapi_spec_tools.core import operation_id
from openapi_spec_tools.core import remove_property
from openapi_spec_tools.core import remove_schema_tags
from openapi_spec_tools.core import schema_operations_filter
from openapi_spec_tools.core import set_nullable_not_required
from openapi_spec_tools.core import write_oas

#################################################
# Top-level stuff
app = typer.Typer(
    name="oas",
    no_args_is_help=True,
    short_help="OpenAPI specification tools",
    help="Various utilities for inspecting, analyzing and modifying OpenAPI specifications.",
)
app.add_typer(history_app, name="history")
app.add_typer(analyze_app, name="analyze")
app.add_typer(references_app, name="references")


@app.command("info", short_help="Display the 'info' from the OpenAPI specification")
def info(
    filename: OpenApiFilenameArgument,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)

    info = spec.get("info", {})
    console = console_factory()
    console.print(yaml.dump({"info": info}, indent=len(INDENT)))
    return


@app.command("servers", short_help="Display the 'servers' from the OpenAPI specification")
def servers(
    filename: OpenApiFilenameArgument,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)

    default_servers = spec.get(OasField.SERVERS, {})
    servers = {"default servers": default_servers}

    for path_value, path_data in spec.get(OasField.PATHS, {}).items():
        path_servers = path_data.get(OasField.SERVERS)
        if path_servers:
            servers["path/" + path_value] = path_servers
        for method, op_data in path_data.items():
            if not HttpMethod.is_value(method) or not isinstance(op_data, dict):
                continue
            op_servers = op_data.get(OasField.SERVERS)
            if op_servers:
                op_id = operation_id(op_data, method, path_value)
                servers["operation/" + op_id] = op_servers

    console = console_factory()
    console.print(yaml.dump(servers, indent=len(INDENT)))
    return


@app.command("summary", short_help="Display summary of OAS data")
def summary(
    filename: OpenApiFilenameArgument,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)
    method_count = {
        'get': 0,
        'put': 0,
        'patch': 0,
        'delete': 0,
        'post': 0,
    }
    path_count = 0
    model_count = len(map_models(spec.get(OasField.COMPONENTS, {})))
    tag_count = {}

    for path_data in spec.get(OasField.PATHS, {}).values():
        path_count += 1
        for method, operation in path_data.items():
            if not HttpMethod.is_value(method) or not isinstance(operation, dict):
                continue

            if method not in method_count:
                method_count[method] = 0
            method_count[method] += 1
            for tag in operation.get(OasField.TAGS, []):
                orig = tag_count.get(tag, 0)
                tag_count[tag] = orig + 1

    console = console_factory()
    console.print(f"OpenAPI spec ({short_filename(filename)}):")
    console.print(f"{INDENT}Models: {model_count}")
    console.print(f"{INDENT}Paths: {path_count}")
    console.print(f"{INDENT}Operation methods ({sum(method_count.values())}):")
    for k, v in method_count.items():
        console.print(f"{INDENT * 2}{k}: {v}")
    console.print(f"{INDENT}Tags ({len(tag_count)}) with operation counts:")
    for k, v in tag_count.items():
        console.print(f"{INDENT * 2}{k}: {v}")

    return


@app.command("diff", short_help="Compare two OAS files")
def diff(
    original: Annotated[
        str,
        typer.Argument(metavar="FILENAME", show_default=False, help="Original OpenAPI specification filename"),
    ],
    updated: Annotated[
        str,
        typer.Argument(metavar="FILENAME", show_default=False, help="Updated OpenAPI specification filename"),
    ],
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    old_spec = open_oas_with_error_handling(original)
    new_spec = open_oas_with_error_handling(updated)

    console = console_factory()
    diffs = find_diffs(old_spec, new_spec)
    if not diffs:
        console.print(f"No differences between {short_filename(original)} and {short_filename(updated)}")
    else:
        console.print(yaml.dump(diffs, indent=len(INDENT)))
    return


class DisplayOption(str, Enum):
    """Options for displaying the output."""

    NONE = "none"
    SUMMARY = "summary"
    DIFF = "diff"
    FINAL = "final"


@app.command("update", short_help="Update the OpenAPI spec")
def update(
    original_filename: OpenApiFilenameArgument,
    updated_filename: UpdatedOpenApiFilenameOption = None,
    nullable_not_required: Annotated[
        bool,
        typer.Option(help="Remove 'nullable' properties from required list"),
    ] = False,
    remove_all_tags: Annotated[bool, typer.Option(help="Remove all tags")] = False,
    remove_operations: Annotated[
        list[str] | None,
        typer.Option("--remove-op", show_default=False, help="List of operations to remove"),
    ] = None,
    allowed_operations: Annotated[
        list[str] | None,
        typer.Option("--allow-op", show_default=False, help="List of operations to keep"),
    ] = None,
    remove_properties: Annotated[
        list[str] | None,
        typer.Option("--remove", show_default=False, help="List of properties to remove."),
    ] = None,
    display_option: Annotated[
        DisplayOption,
        typer.Option("--display", help="Shown on console at conclusion", case_sensitive=False),
    ] = DisplayOption.DIFF,
    indent: Annotated[
        int,
        typer.Option(min=1, max=10, help="Number of characters to indent on YAML display"),
    ] = len(INDENT),
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    old_spec = open_oas_with_error_handling(original_filename)
    updated = deepcopy(old_spec)

    if allowed_operations and remove_operations:
        error_out("cannot specify both --allow-op and --remove-op")

    if remove_all_tags:
        updated = remove_schema_tags(updated)

    if remove_properties:
        for prop_name in remove_properties:
            updated = remove_property(updated, prop_name)

    if nullable_not_required:
        updated = set_nullable_not_required(updated)

    if remove_operations:
        updated = schema_operations_filter(updated, remove=set(remove_operations))

    if allowed_operations:
        updated = schema_operations_filter(updated, allow=set(allowed_operations))

    if updated_filename:
        write_oas(updated_filename, updated, indent=indent)

    console = console_factory()
    diffs = find_diffs(old_spec, updated)
    if display_option == DisplayOption.NONE:
        pass
    elif display_option == DisplayOption.FINAL:
        console.print(yaml.dump(updated, indent=indent))
    elif not diffs:
        console.print(f"No differences between {short_filename(original_filename)} and updated")
    elif display_option == DisplayOption.DIFF:
        console.print(yaml.dump(diffs, indent=indent))
    else:  # must be DisplayOption.SUMMARY:
        diff_count = count_values(diffs)
        console.print(f"Found {diff_count} differences from {short_filename(original_filename)}")

    return


@app.command("merge", short_help="Merge OpenAPI specifications into one file")
def merge_specs(
    output_file: Annotated[
        str,
        typer.Argument(metavar=FILENAME, help="Destination filename for merge OpenAPI specification")
    ],
    input_files: Annotated[
        list[str],
        typer.Argument(metavar="FILENAMES", show_default=False, help="OpenAPI specification filenames", min=2),
    ],
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    if output_file in input_files:
        error_out(f"Cannot rewrite one of the inputs -- {output_file} is listed as the output and an input file")

    input_data = {
        Path(name).as_posix(): open_oas_with_error_handling(name) for name in input_files
    }
    result, errors = merge_oas(input_data)
    if errors:
        error_out("\n".join(errors))

    write_oas(output_file, result, indent=indent)
    return


@app.command("format", short_help="Reformats source file.")
def format_spec(
    filename: OpenApiFilenameArgument,
    out_file: Annotated[
        str | None,
        typer.Option(
            metavar="OUT",
            help="Optional output OpenAPI file. Will reuse source if not provided.",
        ),
    ] = None,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Write the reformatted source file to the out-file (or source file if no out-file provided).

    This is useful for changing the indent, or just sorting elements.
    """
    init_logging(log_level)
    spec = open_oas_with_error_handling(filename)
    write_oas(out_file or filename, spec, indent=indent)
    return


if __name__ == "__main__":
    app()
