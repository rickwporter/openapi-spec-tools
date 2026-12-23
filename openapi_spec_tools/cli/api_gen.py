#!/usr/bin/env python3
"""Implementation of the CLI generation CLI."""
import os
from typing import Annotated

import typer

from openapi_spec_tools.api_gen import ApiConfig
from openapi_spec_tools.api_gen import ApiProject
from openapi_spec_tools.api_gen import BodyType
from openapi_spec_tools.api_gen import FlatApiGenerator
from openapi_spec_tools.api_gen import OpaqueApiGenerator
from openapi_spec_tools.api_gen import PropertyApiGenerator
from openapi_spec_tools.cli.arguments import CodeDirectoryOption
from openapi_spec_tools.cli.arguments import ConfigFileOption
from openapi_spec_tools.cli.arguments import LayoutFilenameOption
from openapi_spec_tools.cli.arguments import LocalOption
from openapi_spec_tools.cli.arguments import LogLevelOption
from openapi_spec_tools.cli.arguments import OpenApiFilenameArgument
from openapi_spec_tools.cli.arguments import PackageNameOption
from openapi_spec_tools.cli.arguments import PathPrefixOption
from openapi_spec_tools.cli.arguments import ProjectDirectoryOption
from openapi_spec_tools.cli.arguments import StartPointOption
from openapi_spec_tools.cli.arguments import StrictGeneratorConfigOption
from openapi_spec_tools.cli.utils import check_errors
from openapi_spec_tools.cli.utils import gen_config_from_file
from openapi_spec_tools.cli.utils import generate_project_files_with_error_handling
from openapi_spec_tools.cli.utils import init_logging
from openapi_spec_tools.cli.utils import layout_tree_with_error_handling
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli.utils import prefixes_from_openapi
from openapi_spec_tools.layout import DEFAULT_START
from openapi_spec_tools.layout import LayoutGenerator

BodyTypeOption = Annotated[
    BodyType | None,
    typer.Option(case_sensitive=False, help="Request body handling for API functions"),
]

#################################################
# Top-level stuff
app = typer.Typer(
    no_args_is_help=True,
    help="Various operations for API generation."
)


#################################################
# Generate stuff
@app.command("generate", short_help="Generate API code")
def generate_api(
    openapi_file: OpenApiFilenameArgument,
    package_name: PackageNameOption = None,
    config_file: ConfigFileOption = None,
    strict: StrictGeneratorConfigOption = True,
    project_dir: ProjectDirectoryOption = None,
    code_dir: CodeDirectoryOption = None,
    prefixes: PathPrefixOption = None,
    layout_file: LayoutFilenameOption = None,
    start: StartPointOption = DEFAULT_START,
    body_type: BodyTypeOption = None,
    log_level: LogLevelOption = "info",
) -> None:
    """Generate API code based on the provided parameters.

    The body-type only applies to functions with a request body. It determines the granularity of
    the function arguments, and the amount of work done to form the body.
    When `--body-type` is omitted, the value comes from the configuration file, then `flat`.
    The project directory defaults to the current directory. Use `--project-dir`
    to choose another directory. `--code-dir` overrides the default code location.
    """
    init_logging(log_level)

    oas = open_oas_with_error_handling(openapi_file)
    if layout_file:
        commands = layout_tree_with_error_handling(layout_file, start)
    else:
        layout_gen = LayoutGenerator(oas, prefixes=prefixes)
        commands = layout_gen.generate()

    config = gen_config_from_file(config_file, ApiConfig, strict=strict)

    if not package_name and not config.package_name:
        typer.echo("Must specify package_name in arguments or configuration.")
        raise typer.Exit(1)

    body_type = body_type or config.body_type or BodyType.FLAT
    kwargs = {"package_name": package_name, "oas": oas, "config": config}
    if body_type == BodyType.FLAT:
        generator = FlatApiGenerator(**kwargs)
    elif body_type == BodyType.PROPERTY:
        generator = PropertyApiGenerator(**kwargs)
    else:
        generator = OpaqueApiGenerator(**kwargs)

    files_dir = project_dir or os.getcwd()
    if project_dir:
        os.makedirs(project_dir, exist_ok=True)
    code_dir = code_dir or os.path.join(files_dir, generator.package_name.replace("-", "_"))
    os.makedirs(code_dir, exist_ok=True)

    # copy over the basic infrastructure
    generator.add_init_file(code_dir)
    generator.copy_infrastructure_files(code_dir)
    generator.generate_files(commands, code_dir)
    check_errors(generator)

    typer.echo("Generated API files")


@app.command("project-files", short_help="Generate API project files")
def generate_api_project_files(
    openapi_file: OpenApiFilenameArgument,
    package_name: PackageNameOption = None,
    project_dir: ProjectDirectoryOption = None,
    code_dir: CodeDirectoryOption = None,
    body_type: BodyTypeOption = BodyType.FLAT,
    local: LocalOption = False,
    log_level: LogLevelOption = "info",
) -> None:
    """Write the API project files, then generate `uv.lock`.

    Generation fails when any of those files already exist.
    The files are `pyproject.toml`, `README.md`, `Makefile`, `layout_config.yaml`,
    `api_config.yaml`, and `uv.lock`.
    Use `--project-dir` to choose the project directory. The default is the current directory.
    """
    init_logging(log_level)

    if not package_name:
        typer.echo("Must specify package_name with --package.")
        raise typer.Exit(1)

    files_dir = project_dir or os.getcwd()
    code_dir = code_dir or os.path.join(files_dir, package_name.replace("-", "_"))
    generate_project_files_with_error_handling(
        ApiProject(
            package_name,
            files_dir,
            code_dir=code_dir,
            openapi_file=openapi_file,
            prefixes=prefixes_from_openapi(openapi_file),
            body_type=body_type.value,
            local=local,
        )
    )
    typer.echo("Generated project files")


if __name__ == "__main__":
    app()
