from io import StringIO
from unittest import mock

import pytest
import typer

from openapi_spec_tools.cli_gen._json import decode_json


@pytest.mark.parametrize(
    ["text", "expected"],
    [
        pytest.param('{"id": 1, "name": "fido"}', {"id": 1, "name": "fido"}, id="object"),
        pytest.param("[1, 2]", [1, 2], id="array"),
        pytest.param("null", None, id="null"),
        pytest.param("  12  ", 12, id="number"),
        pytest.param('"ok"', "ok", id="string"),
    ],
)
def test_decode_json(text: str, expected) -> None:
    assert expected == decode_json(text)


def test_decode_json_invalid() -> None:
    with (
        mock.patch("sys.stdout", new_callable=StringIO) as mock_stdout,
        pytest.raises(typer.Exit) as ex,
    ):
        decode_json("{")

    assert ex.value.exit_code == 1
    assert "Invalid JSON body" in mock_stdout.getvalue()
