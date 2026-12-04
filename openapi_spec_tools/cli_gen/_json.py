"""Decode unchecked JSON request bodies for generated CLIs."""
import json
from typing import Any

import typer


def decode_json(text: str) -> Any:
    """Decode a JSON string into a request body.

    Prints a message and exits when ``text`` is not valid JSON.
    """
    try:
        return json.loads(text)
    except json.JSONDecodeError as ex:
        typer.echo(f"Invalid JSON body: {ex}")
        raise typer.Exit(1) from ex
