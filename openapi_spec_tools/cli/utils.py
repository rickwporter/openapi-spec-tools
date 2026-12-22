"""Common extensions to Typer for local CLI use."""
import logging
import os
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any
from typing import TypeVar

import typer
from pydantic import ValidationError
from rich import print
from rich.console import Console
from yaml.parser import ParserError

from openapi_spec_tools.base_gen import BaseConfig
from openapi_spec_tools.base_gen import BaseGenerator
from openapi_spec_tools.base_gen import BaseProject
from openapi_spec_tools.cli.arguments import ExpansionType
from openapi_spec_tools.core import LOG_CLASS
from openapi_spec_tools.core import determine_path_prefixes
from openapi_spec_tools.core import expand_schema
from openapi_spec_tools.core import flatten_schema
from openapi_spec_tools.core import get_logger
from openapi_spec_tools.core import open_oas
from openapi_spec_tools.layout import LayoutConfig
from openapi_spec_tools.layout import LayoutNode
from openapi_spec_tools.layout import file_to_tree
from openapi_spec_tools.layout import open_layout
from openapi_spec_tools.layout import write_layout

# Common argument definition
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s %(message)s"
LOG_DATE_FMT = "%Y-%m-%d %I:%M:%S %p"

ConfigT = TypeVar("ConfigT", bound=BaseConfig | LayoutConfig)

logger = get_logger(__name__)


class LogLevel(str, Enum):
    """Enumeration for use by CLI to set log level."""

    CRITICAL = "critical"
    ERROR = "error"
    WARN = "warn"
    INFO = "info"
    DEBUG = "debug"


def init_logging(level: LogLevel) -> logging.Logger:
    """Initialize logging."""
    logging.basicConfig(format=LOG_FORMAT, datefmt=LOG_DATE_FMT)
    logger = logging.getLogger(name=LOG_CLASS)
    logger.setLevel(level.upper())
    return logger


def error_out(message: str, exit_code: int = 1) -> None:
    """Print provided error message (with red ERROR prefix) and exit."""
    print(f"[red]ERROR:[/red] {message}")
    raise typer.Exit(exit_code)


def check_errors(generator: BaseGenerator) -> None:
    """Print collected generation errors and exit when any are present."""
    if not generator.errors:
        return

    for message in generator.errors:
        typer.echo(f"ERROR: {message}")
    raise typer.Exit(1)


def generate_project_files_with_error_handling(project: BaseProject) -> None:
    """Write project files, printing a concise error and exiting on failure."""
    try:
        project.generate()
    except Exception as ex:  # noqa: BLE001
        typer.echo(f"ERROR: {ex}")
        raise typer.Exit(1) from ex


def prefixes_from_openapi(openapi_file: str) -> list[str] | None:
    """Return layout prefixes detected from the OpenAPI specification."""
    prefixes = determine_path_prefixes(open_oas_with_error_handling(openapi_file))
    return prefixes or None


def open_oas_with_error_handling(filename: str) -> Any:
    """Perform error handling around opening an OpenAPI spec.

    Avoids the standard Typer error handling that is quite verbose.
    """
    try:
        logger.debug(f"Opening {filename}")
        starttime = datetime.now()
        data = open_oas(filename)
        delta = datetime.now() - starttime
        logger.info(f"Opening {filename} took {delta.total_seconds()} seconds")
        return data
    except FileNotFoundError:
        message = f"failed to find {filename}"
    except Exception as ex:  # noqa: BLE001
        message = f"unable to parse {filename}: {ex}"

    typer.echo(f"ERROR: {message}")
    raise typer.Exit(1)


def open_layout_with_error_handling(filename: str) -> Any:
    """Perform error handling around opening a layout file.

    Avoids the standard Typer error handling that is quite verbose.
    """
    try:
        logger.debug(f"Opening {filename}")
        starttime = datetime.now()
        data = open_layout(filename)
        delta = datetime.now() - starttime
        logger.info(f"Opening {filename} took {delta.total_seconds()} seconds")
        return data
    except FileNotFoundError:
        message = f"failed to find {filename}"
    except Exception as ex:  # noqa: BLE001
        message = f"unable to parse {filename}: {ex}"

    typer.echo(f"ERROR: {message}")
    raise typer.Exit(1)


def layout_tree_with_error_handling(filename: str, start: str) -> LayoutNode:
    """Perform error handling around opening a layout file.

    Avoids the standard Typer error handling that is quite verbose.
    """
    try:
        logger.debug(f"Opening {filename}")
        starttime = datetime.now()
        tree = file_to_tree(filename, start)
        delta = datetime.now() - starttime
        logger.info(f"Parsing {filename} into tree took {delta.total_seconds()} seconds")
        return tree
    except FileNotFoundError:
        message = f"failed to find {filename}"
    except ValueError as ex:
        message = str(ex)
    except Exception as ex:  # noqa: BLE001
        message = f"unable to parse {filename}: {ex}"

    typer.echo(f"ERROR: {message}")
    raise typer.Exit(1)


def _config_from_file(filename: str | None, config_type: type[ConfigT], **kwargs: Any) -> ConfigT:
    """Load configuration from a YAML file, or return an empty configuration."""
    if not filename:
        return config_type()

    try:
        return config_type.from_yaml(filename, **kwargs)
    except FileNotFoundError:
        message = f"failed to find {filename}"
    except ValidationError as ex:
        errors = []
        for err in ex.errors():
            msg = err.get('msg') or err.get('type') or "invalid"
            props = err.get('loc') or ["unknown"]
            errors.append(f"{msg} ({', '.join(props)})")
        nl = "\n    "
        message = f"invalid {ex.title} with {len(errors)} error(s):{nl}{nl.join(errors)}"
    except ParserError as ex:
        message = f"unable to parse {filename}: {ex.context}"

    typer.echo(f"ERROR: {message}")
    raise typer.Exit(1)


def gen_config_from_file(
    filename: str | None,
    config_type: type[ConfigT],
    strict: bool = True,
) -> ConfigT:
    """Get the configuration from the specified filename.

    If no filename is provided, this returns an empty configuration.
    Unknown properties are an error when ``strict`` is true.
    """
    return _config_from_file(filename, config_type, strict=strict)


def layout_config_from_file(filename: str | None, strict: bool = True) -> LayoutConfig:
    """Get the layout configuration from the specified filename.

    If no filename is provided, this returns an empty configuration.
    Unknown properties are an error unless ``strict`` is false.
    """
    return _config_from_file(filename, LayoutConfig, strict=strict)


def write_layout_tree(filename: str, node: LayoutNode, indent: int = 4) -> None:
    """Write the layout node tree to the specified file."""
    start = datetime.now()
    write_layout(filename, node, indent)
    delta = datetime.now() - start
    logger.info(f"Writing {filename} took {delta.total_seconds()} seconds")


def short_filename(long: str) -> str:
    """Shorten the filename to just the name portion."""
    return Path(long).name


def remove_list_prefix(items: list[str]) -> list[str]:
    """Remove a common model prefix. This typically happens when everything is in schemas/."""
    prefix = items[0].split('/')[0] + '/'
    if not all(_.startswith(prefix) for _ in items):
        return items

    return [_.replace(prefix, "") for _ in items]


def remove_dict_prefix(map: dict[str, Any]) -> dict[str, Any]:
    """Remove common prefix segements (delineated by /'s) from dictionary keys.

    If all the keys of the provided map start with the same prefix (before /), it removes the prefix from the keys.
    """
    keys = list(map.keys())
    prefix = keys[0].split('/')[0] + '/'
    if not all(_.startswith(prefix) for _ in keys):
        return map

    return {k.replace(prefix, ""): v for k, v in map.items()}


def console_factory() -> Console:
    """Consolidate creation/initialization of Console.

    A little hacky here... Allow terminal width to be set directly by an environment variable, or
    when detecting that we're testing use a wide terminal to avoid line wrap issues.
    """
    width = os.environ.get("TERMINAL_WIDTH")
    pytest_version = os.environ.get("PYTEST_VERSION")
    if width is not None:
        width = int(width)
    elif pytest_version is not None:
        width = 3000
    return Console(width=width)


def perform_expansion(
    expansion: ExpansionType,
    schema: dict[str, Any],
    components: dict[str, Any],
    name: str | None,
) -> dict[str, Any]:
    """Perform the specified ExpansionType on the schema.

    This utility avoids repeated code in several CLI functions.
    """
    if expansion == ExpansionType.NONE:
        return schema

    expanded = expand_schema(schema, components=components, reference=name)
    if expansion == ExpansionType.EXPAND:
        return expanded

    # this is for ExpansionType.FLATTEN
    return flatten_schema(expanded, reference=name)
