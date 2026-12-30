#!/usr/bin/env python3
"""Implement the 'layout' CLI."""
from enum import Enum
from typing import Annotated

import typer
import yaml
from pydantic import Field
from rich import print
from rich import print_json
from rich.table import Table
from rich_objects import console_factory

from openapi_spec_tools.base_gen import to_camel_case
from openapi_spec_tools.cli.arguments import ConfigFileOption
from openapi_spec_tools.cli.arguments import IndentOption
from openapi_spec_tools.cli.arguments import LayoutFilenameArgument
from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import MaxDepthOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.arguments import PathPrefixOption
from openapi_spec_tools.cli.arguments import StartPointOption
from openapi_spec_tools.cli.constants import SEP
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import layout_config_from_file
from openapi_spec_tools.cli.utils import layout_tree_with_error_handling
from openapi_spec_tools.cli.utils import open_layout_with_error_handling
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli.utils import write_layout_tree
from openapi_spec_tools.core import OasField
from openapi_spec_tools.layout import DEFAULT_START
from openapi_spec_tools.layout import LayoutGenerator
from openapi_spec_tools.layout import LayoutNode
from openapi_spec_tools.layout import check_hardcoded
from openapi_spec_tools.layout import check_pagination_definitions
from openapi_spec_tools.layout import copy_node_properties
from openapi_spec_tools.layout import copy_operations
from openapi_spec_tools.layout import file_to_tree
from openapi_spec_tools.layout import find_unreferenced
from openapi_spec_tools.layout import merge
from openapi_spec_tools.layout import missing_operation_ids
from openapi_spec_tools.layout import operation_duplicates
from openapi_spec_tools.layout import operation_order
from openapi_spec_tools.layout import remove_deprecated
from openapi_spec_tools.layout import subcommand_extra_properties
from openapi_spec_tools.layout import subcommand_missing_properties
from openapi_spec_tools.layout import subcommand_order
from openapi_spec_tools.layout import subcommand_references

app = typer.Typer(
    name="layout",
    no_args_is_help=True,
    help="Various utilities for inspecting, analyzing and modifying CLI layout file.",
)

SourceFileArg = Annotated[
    str,
    typer.Argument(metavar="SOURCE", show_default=False, help="Source layout file"),
]
OutFileOption = Annotated[
    str | None,
    typer.Option(
        metavar="OUT",
        help="Optional output layout file. Will reuse destination if not provided.",
    ),
]


#################################################
# Layout stuff
@app.command(
    "check",
    short_help="Check formatting of layout file"
)
def layout_check_format(
    filename: LayoutFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    references: Annotated[bool, typer.Option(help="Check for missing and unused subcommands")] = True,
    sub_order: Annotated[bool, typer.Option(help="Check the sub-command order")] = True,
    missing_props: Annotated[bool, typer.Option(help="Check for missing properties")] = True,
    extra_props: Annotated[bool, typer.Option(help="Check for any extra properties")] = False,
    op_dups: Annotated[bool, typer.Option(help="Check for duplicate names in sub-commands")] = True,
    op_order: Annotated[bool, typer.Option(help="Check the operations order within each sub-command")] = True,
    pagination: Annotated[bool, typer.Option(help="Check the pagination parameters for issues")] = True,
    hardcoded: Annotated[bool, typer.Option(help="Check the hardCoded parameters")] = True,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    data = open_layout_with_error_handling(filename)

    def _dict_to_str(errors: dict[str, str], sep=SEP) -> str:
        return f"{sep}{sep.join([f'{k}: {v}' for k, v in errors.items()])}"

    result = 0
    if references:
        unused, missing = subcommand_references(data, start)
        if missing:
            typer.echo(f"Missing sub-commands for:{SEP}{SEP.join(missing)}")
            result = 1

        if unused:
            typer.echo(f"Unused sub-commands for:{SEP}{SEP.join(unused)}")
            result = 1

    if sub_order:
        errors = subcommand_order(data, start)
        if errors:
            typer.echo(f"Sub-commands are misordered:{SEP}{SEP.join(errors)}")
            result = 1

    if missing_props:
        errors = subcommand_missing_properties(data)
        if errors:
            typer.echo(f"Sub-commands have missing properties:{_dict_to_str(errors)}")
            result = 1

    if extra_props:
        errors = subcommand_extra_properties(data)
        if errors:
            typer.echo(f"Commands have extra properties:{_dict_to_str(errors)}")
            result = 1

    if op_dups:
        errors = operation_duplicates(data)
        if errors:
            typer.echo(f"Duplicate operations in sub-commands:{_dict_to_str(errors)}")
            result = 1

    if op_order:
        errors = operation_order(data)
        if errors:
            typer.echo(f"Sub-command operation orders should be:{_dict_to_str(errors)}")
            result = 1

    if pagination:
        errors = check_pagination_definitions(data)
        if errors:
            typer.echo(f"Pagination parameter errors:{_dict_to_str(errors)}")
            result = 1

    if hardcoded:
        errors = check_hardcoded(data)
        if errors:
            typer.echo(f"Hardcoded parameter errors:{_dict_to_str(errors)}")
            result = 1

    if result:
        raise typer.Exit(result)

    typer.echo(f"No errors found in {filename}")
    return


class TreeFormat(str, Enum):
    """Display options for show the tree output."""

    TEXT = "text"
    JSON = "json"
    YAML = "yaml"


def _limit_depth(node: LayoutNode, max_depth: int, level: int = 0) -> LayoutNode:
    """Return a copy of the node with descendants beyond max_depth removed."""
    if max_depth > level:
        children = [_limit_depth(child, max_depth, level + 1) for child in node.children]
    else:
        children = []

    if children == node.children:
        return node
    return node.model_copy(update={"children": children})


@app.command(
    "tree",
    short_help="Display the tree of commands"
)
def layout_tree(
    filename: LayoutFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    max_depth: MaxDepthOption = 10,
    style: Annotated[TreeFormat, typer.Option(case_sensitive=False, help="Output style")] = TreeFormat.TEXT,
    indent: Annotated[int, typer.Option(min=1, max=10, help="Number of characters of indent")] = 2,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    tree = _limit_depth(layout_tree_with_error_handling(filename, start=start), max_depth)
    if style == TreeFormat.JSON:
        print_json(data=tree.as_dict(sparse=True), indent=indent, sort_keys=False)
        return

    if style == TreeFormat.YAML:
        print(yaml.dump(tree.as_dict(sparse=True), indent=indent, sort_keys=False))
        return

    def add_node(table: Table, node: LayoutNode, level: int) -> None:
        name = f"{' ' * indent * level}{node.command}"
        table.add_row(name, node.identifier, node.description)
        for child in node.children:
            add_node(table, child, level + 1)

    table = Table(
        highlight=True,
        expand=False,
        leading=0,
        show_header=True,
        show_edge=True,
    )
    headers = ["Command", "Identifier", "Help"]
    for name in headers:
        table.add_column(name, justify="left", no_wrap=True, overflow="ignore")

    add_node(table, tree, 0)
    console = console_factory()
    console.print(table)
    return


@app.command(
    "operations",
    short_help="List all operationIds referenced"
)
def layout_operations(
    filename: LayoutFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    log_level: LogLevelOption = "info",
) -> None:
    """Get a list of opertionId's used in the specified layout file."""
    def _operations(_node: LayoutNode) -> set[str]:
        ops = {op.identifier for op in _node.operations()}
        for sub in _node.subcommands():
            ops.update(_operations(sub))
        return ops

    init_logging(log_level)
    tree = layout_tree_with_error_handling(filename, start=start)
    operations = _operations(tree)
    print('\n'.join(sorted(operations)))
    return


@app.command(
    "missing",
    short_help="Look for operations in the OAS not referenced by the layout",
)
def layout_missing(
    filename: LayoutFilenameArgument,
    openapi_file: OpenApiFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    full_path: Annotated[bool, typer.Option(help="Use full URL path that included variables")] = False,
    include_deprecated: Annotated[
        bool,
        typer.Option(help="Include deprecated operations"),
    ] = False,
    log_level: LogLevelOption = "info",
) -> None:
    """List OpenAPI operations that the layout does not reference.

    Deprecated operations are omitted unless ``--include-deprecated`` is set.
    """
    init_logging(log_level)
    commands = layout_tree_with_error_handling(filename, start=start)
    oas = open_oas_with_error_handling(openapi_file)

    unreferenced = find_unreferenced(commands, oas, include_deprecated=include_deprecated)
    if not unreferenced:
        typer.echo("No unreferenced operations found")
        return

    # group by path
    paths = {}
    for op in unreferenced.values():
        path = op.get(OasField.X_PATH)
        if not full_path:
            # remove the variable elements from the path
            parts = path.split("/")
            path = "/".join([p for p in parts if p and '{' not in p])

        paths.setdefault(path, []).append(op)

    # display each operation below the path
    for path, ops in paths.items():
        typer.echo(path)
        for op in ops:
            typer.echo(f"  - {op.get(OasField.OP_ID)}")

    typer.echo(f"\nFound {len(unreferenced)} operations in {len(paths)} paths")
    return


@app.command(
    "suggest",
    short_help="Suggest layout based on OpenAPI spec"
)
def layout_suggest(
    openapi_file: OpenApiFilenameArgument,
    output_file: Annotated[str, typer.Argument(metavar="FILENAME", show_default=False, help="File name for output")],
    config_file: ConfigFileOption = None,
    strict: Annotated[
        bool,
        typer.Option(help="Error when the config file contains unknown properties"),
    ] = True,
    update: Annotated[
        bool,
        typer.Option(help="Read from original file and update, rather than completely new suggestion."),
    ] = False,
    prefixes: PathPrefixOption = None,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Create a suggested layout based on the OpenAPI spec paths and operations.

    This is a way to quick-start creating a layout file, but has a few issues:

    * May have duplicate commands that may need to be fixed (detected with `layout check`)

    * May have some small modules (extra layers), such as `deploy list` instead of a desired `deploy`.
    """
    init_logging(log_level)
    oas = open_oas_with_error_handling(openapi_file)
    config = layout_config_from_file(config_file, strict=strict)
    generator = LayoutGenerator(oas, config=config, prefixes=prefixes)
    node = generator.generate()

    if update:
        original = file_to_tree(output_file)
        node = merge(original=original, suggested=node)

    write_layout_tree(output_file, node, indent)
    print(f"Wrote {output_file}")
    return


@app.command("copy-ops", short_help="Copy missing operations into a layout")
def layout_copy_operations(
    source_file: SourceFileArg,
    dest_file: Annotated[
        str,
        typer.Argument(metavar="DESTINATION", show_default=False, help="Destination layout file"),
    ],
    out_file: OutFileOption = None,
    start: StartPointOption = DEFAULT_START,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Copy operations that are in the source layout and missing from the destination.

    Operations already in the destination keep their command names and properties. A missing
    operation is placed beside a source neighbor that is already in the destination. When none of
    those neighbors are present, the source command path is created under the closest destination
    command that already exists.
    """
    logger = init_logging(log_level)
    source_node = layout_tree_with_error_handling(source_file, start=start)
    dest_node = layout_tree_with_error_handling(dest_file, start=start)
    added = missing_operation_ids(source_node, dest_node)
    if not added:
        typer.echo("No missing operations found")
        return

    for op_id in added:
        logger.debug(f"Added operation {op_id}")

    updated = copy_operations(source_node, dest_node, added)
    out_file = out_file or dest_file
    write_layout_tree(out_file, updated, indent)
    typer.echo(f"Added {len(added)} operations to {out_file}")
    return


@app.command("copy-props", short_help="Copy properties between layouts")
def layout_copy_properties(
    source_file: SourceFileArg,
    dest_file: Annotated[
        str,
        typer.Argument(metavar="DESTINATION", show_default=False, help="Destination layout file")
    ],
    properties: Annotated[
        list[str],
        typer.Argument(metavar="PROPERTY...", help="List of properties to copy from source to destination"),
        Field(min_length=1),
    ],
    out_file: OutFileOption = None,
    start: StartPointOption = DEFAULT_START,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Merge properties from the source file into the destination file."""
    init_logging(log_level)
    source_node = layout_tree_with_error_handling(source_file, start=start)
    dest_node = layout_tree_with_error_handling(dest_file, start=start)

    # accept camelCase equivalents of LayoutNode properties (e.g. hiddenFields -> hidden_fields)
    aliases = {to_camel_case(name): name for name in LayoutNode.model_fields}
    properties = [aliases.get(prop, prop) for prop in properties]

    result = copy_node_properties(properties, source_node, dest_node)

    out_file = out_file or dest_file
    write_layout_tree(out_file, result, indent)
    print(f"Wrote {out_file}")
    return


@app.command("remove-deprecated", short_help="Remove deprecated operations from a layout")
def layout_remove_deprecated(
    filename: LayoutFilenameArgument,
    openapi_file: OpenApiFilenameArgument,
    out_file: OutFileOption = None,
    start: StartPointOption = DEFAULT_START,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Remove layout nodes whose OpenAPI operation is deprecated.

    An operation is deprecated when the spec sets ``deprecated: true`` or a non-empty
    ``x-deprecated`` value. Command groups that no longer contain any nodes are removed.
    Operations that are not in the spec are left in place.
    """
    logger = init_logging(log_level)
    node = layout_tree_with_error_handling(filename, start=start)
    oas = open_oas_with_error_handling(openapi_file)
    updated, removed = remove_deprecated(node, oas)
    if not removed:
        typer.echo("No deprecated operations found")
        return

    for op_id in removed:
        logger.debug(f"Removed deprecated operation {op_id}")

    out_file = out_file or filename
    write_layout_tree(out_file, updated, indent)
    typer.echo(f"Removed {len(removed)} deprecated operations from {out_file}")
    return


@app.command("format", short_help="Reformats source file.")
def layout_format(
    source_file: SourceFileArg,
    out_file: OutFileOption = None,
    start: StartPointOption = DEFAULT_START,
    indent: IndentOption = 4,
    log_level: LogLevelOption = "info",
) -> None:
    """Write the reformatted source-file to the out-file (or source-file if no out-file provided).

    This is useful for changing the indent, or just sorting elements.
    """
    init_logging(log_level)
    node = layout_tree_with_error_handling(source_file, start=start)
    write_layout_tree(out_file or source_file, node, indent)

    return


if __name__ == "__main__":
    app()
