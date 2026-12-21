#!/usr/bin/env python3
"""Implementation of the CLI generation CLI."""
import os
from copy import deepcopy
from typing import Annotated

import typer
from rich_objects import console_factory

from openapi_spec_tools.cli.arguments import CodeDirectoryOption
from openapi_spec_tools.cli.arguments import ConfigFileOption
from openapi_spec_tools.cli.arguments import LayoutFilenameArgument
from openapi_spec_tools.cli.arguments import LayoutFilenameOption
from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import MaxDepthOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.arguments import PackageNameOption
from openapi_spec_tools.cli.arguments import PathPrefixOption
from openapi_spec_tools.cli.arguments import ProjectDirectoryOption
from openapi_spec_tools.cli.arguments import StartPointOption
from openapi_spec_tools.cli.arguments import StrictGeneratorConfigOption
from openapi_spec_tools.cli.arguments import UpdatedOpenApiFilenameOption
from openapi_spec_tools.cli.constants import DIRECTORY
from openapi_spec_tools.cli.constants import SEP
from openapi_spec_tools.cli.utils import check_errors
from openapi_spec_tools.cli.utils import gen_config_from_file
from openapi_spec_tools.cli.utils import generate_project_files_with_error_handling
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import layout_tree_with_error_handling
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli_gen import CliGenerator
from openapi_spec_tools.cli_gen import CliProject
from openapi_spec_tools.cli_gen import TreeDisplay
from openapi_spec_tools.cli_gen import check_for_missing
from openapi_spec_tools.cli_gen import create_tree_table
from openapi_spec_tools.cli_gen import generate_tree_node
from openapi_spec_tools.core import remove_property
from openapi_spec_tools.core import remove_schema_tags
from openapi_spec_tools.core import schema_operations_filter
from openapi_spec_tools.core import set_nullable_not_required
from openapi_spec_tools.core import write_oas
from openapi_spec_tools.layout import DEFAULT_START
from openapi_spec_tools.layout import LayoutGenerator
from openapi_spec_tools.layout import LayoutNode

#################################################
# Utilities
#################################################
# Top-level stuff
app = typer.Typer(
    no_args_is_help=True,
    help="Various operations for CLI generation."
)


#################################################
# Generate stuff

def render_missing(missing: dict[str, list[str]]) -> str:
    """Pretty-print string of dictionary of missing items."""
    return (
        f"Commands with missing operations:{SEP}" +
        SEP.join(f"{cmd}: {', '.join(ops)}" for cmd, ops in missing.items())
    )


@app.command("generate", short_help="Generate CLI code")
def generate_cli(
    openapi_file: OpenApiFilenameArgument,
    package_name: PackageNameOption = None,
    layout_file: LayoutFilenameOption = None,
    project_dir: ProjectDirectoryOption = None,
    code_dir: CodeDirectoryOption = None,
    test_dir: Annotated[
        str | None,
        typer.Option(metavar=DIRECTORY, show_default=False, help="Directory for tests -- overrides default")
    ] = None,
    config_file: ConfigFileOption = None,
    strict: StrictGeneratorConfigOption = True,
    include_tests: Annotated[bool, typer.Option("--tests/--no-tests", help="Include tests in generated code")] = True,
    prefixes: PathPrefixOption = None,
    start: StartPointOption = DEFAULT_START,
    log_level: LogLevelOption = "info",
) -> None:
    """Generate CLI code based on the provided parameters.

    Use either `--project-dir` to set both relative code and test directories, or
    set the paths specifically using `--code-dir` and `--test-dir`.
    """
    init_logging(log_level)

    oas = open_oas_with_error_handling(openapi_file)
    if layout_file:
        commands = layout_tree_with_error_handling(layout_file, start)

        missing = check_for_missing(commands, oas)
        if missing:
            typer.echo(render_missing(missing))
            raise typer.Exit(1)
    else:
        layout_gen = LayoutGenerator(oas, prefixes=prefixes)
        commands = layout_gen.generate()
        typer.echo("Generated layout -- equivalent can be saved using 'layout suggest'.")

    config = gen_config_from_file(config_file, strict=strict)
    if not package_name and not config.package_name:
        typer.echo("Must specify package_name in arguments or configuration.")
        raise typer.Exit(1)

    generator = CliGenerator(package_name=package_name, oas=oas, config=config)

    if project_dir:
        code_dir = code_dir or os.path.join(project_dir, generator.package_name.replace("-", "_"))
        test_dir = test_dir or os.path.join(project_dir, "tests")
    else:
        if not code_dir:
            typer.echo(
                "Must provide code directory using either `--project-dir` (which uses package"
                " name), or `--code-dir`"
            )
            raise typer.Exit(1)
        if not test_dir and include_tests:
            typer.echo(
                "Must provide test directory using either `--project-dir` (which uses "
                "tests sub-directory), or `--tests-dir`"
            )
            raise typer.Exit(1)

    os.makedirs(code_dir, exist_ok=True)

    # copy over the basic infrastructure
    generator.add_init_file(code_dir)
    generator.copy_infrastructure_files(code_dir)
    generator.generate_files(commands, code_dir)
    check_errors(generator)

    if include_tests:
        os.makedirs(test_dir, exist_ok=True)
        generator.add_init_file(test_dir)
        generator.copy_test_files(test_dir)

    typer.echo("Generated files")


@app.command("project-files", short_help="Generate CLI project files")
def generate_cli_project_files(
    openapi_file: OpenApiFilenameArgument,
    package_name: PackageNameOption = None,
    project_dir: ProjectDirectoryOption = None,
    code_dir: CodeDirectoryOption = None,
    include_tests: Annotated[
        bool,
        typer.Option("--tests/--no-tests", help="Include tests in generated project"),
    ] = False,
    log_level: LogLevelOption = "info",
) -> None:
    """Write the CLI project files, then generate `uv.lock`.

    Generation fails when any of those files already exist.
    The files are `pyproject.toml`, `README.md`, `Makefile`, `layout_config.yaml`,
    `gen_config.yaml`, and `uv.lock`.
    Use `--project-dir` to choose the project directory. The default is the current directory.
    """
    init_logging(log_level)

    if not package_name:
        typer.echo("Must specify package_name with --package.")
        raise typer.Exit(1)

    files_dir = project_dir or os.getcwd()
    code_dir = code_dir or os.path.join(files_dir, package_name.replace("-", "_"))
    generate_project_files_with_error_handling(
        CliProject(
            package_name,
            files_dir,
            code_dir=code_dir,
            openapi_file=openapi_file,
            include_tests=include_tests,
        )
    )
    typer.echo("Generated project files")


@app.command("check", help="Check OAS contains layout operations")
def generate_check_missing(
    layout_file: LayoutFilenameArgument,
    openapi_file: OpenApiFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    commands = layout_tree_with_error_handling(layout_file, start=start)
    oas = open_oas_with_error_handling(openapi_file)

    missing = check_for_missing(commands, oas)
    if missing:
        typer.echo(render_missing(missing))
        raise typer.Exit(1)

    typer.echo(f"All operations in {layout_file} found in {openapi_file}")


@app.command("tree", help="Displays the CLI tree")
def show_cli_tree(
    layout_file: LayoutFilenameArgument,
    openapi_file: OpenApiFilenameArgument,
    start: StartPointOption = DEFAULT_START,
    display: Annotated[
        TreeDisplay,
        typer.Option(case_sensitive=False, help="Details to show about tree")
    ] = TreeDisplay.ALL,
    max_depth: MaxDepthOption = 10,
    search: Annotated[
        str | None,
        typer.Option(metavar="NEEDLE", help="Only show the tree for items with this needle.")
    ] = None,
    log_level: LogLevelOption = "info",
) -> None:
    init_logging(log_level)
    layout = layout_tree_with_error_handling(layout_file, start=start)
    oas = open_oas_with_error_handling(openapi_file)
    generator = CliGenerator(package_name="", oas=oas)

    tree = generate_tree_node(generator, layout)
    check_errors(generator)
    if not tree.children:
        typer.echo("No operations or sub-commands found")
        return

    table = create_tree_table(tree, display, max_depth, search)
    table.show_header = True
    table.expand = False
    console = console_factory()
    console.print(table)


@app.command(
    "trim",
    short_help="Create an OpenAPI spec that only contains data referenced by layout"
)
def trim_oas(
    layout_file: LayoutFilenameArgument,
    openapi_file: OpenApiFilenameArgument,
    updated_file: UpdatedOpenApiFilenameOption = None,
    remove_properties: Annotated[
        list[str] | None,
        typer.Option("--remove", metavar="PROPERTIES", show_default=False, help="List of properties to remove."),
    ] = None,
    start: StartPointOption = DEFAULT_START,
    nullable_not_required: Annotated[
        bool,
        typer.Option(help="Remove 'nullable' properties from required list"),
    ] = True,
    remove_all_tags: Annotated[bool, typer.Option(help="Remove all tags")] = True,
    indent: Annotated[
        int,
        typer.Option(min=1, max=10, help="Number of characters to indent on YAML display"),
    ] = 2,
    log_level: LogLevelOption = "info",
) -> None:
    """Create a version of the OpenAPI spec with limited data.

    The data is focused on the operations and paths required for use with the provide layout file.
    """
    def _operations(_node: LayoutNode) -> set[str]:
        ops = {op.identifier for op in _node.operations()}
        for sub in _node.subcommands():
            ops.update(_operations(sub))
        return ops

    init_logging(log_level)
    layout = layout_tree_with_error_handling(layout_file, start=start)
    oas = open_oas_with_error_handling(openapi_file)
    updated = deepcopy(oas)

    operations = _operations(layout)
    if remove_properties:
        for prop_name in remove_properties:
            updated = remove_property(updated, prop_name)

    updated = schema_operations_filter(updated, allow=operations)
    if remove_all_tags:
        updated = remove_schema_tags(updated)

    if nullable_not_required:
        updated = set_nullable_not_required(updated)

    out_file = updated_file or openapi_file
    write_oas(out_file, updated, indent=indent)

    typer.echo(f"Wrote to {out_file}")
    return


if __name__ == "__main__":
    app()
