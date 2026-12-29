import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
import typer

from openapi_spec_tools.cli.oas import DisplayOption
from openapi_spec_tools.cli.oas import diff
from openapi_spec_tools.cli.oas import format_spec
from openapi_spec_tools.cli.oas import info
from openapi_spec_tools.cli.oas import merge_specs
from openapi_spec_tools.cli.oas import servers
from openapi_spec_tools.cli.oas import summary
from openapi_spec_tools.cli.oas import update
from openapi_spec_tools.core.utils import open_oas
from tests.constants import COMPONENTS
from tests.constants import DESC
from tests.constants import INFO
from tests.constants import OP_ID
from tests.constants import OPENAPI
from tests.constants import PATHS
from tests.constants import RESPONSES
from tests.constants import SCHEMAS
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import TITLE
from tests.constants import TYPE
from tests.constants import URL
from tests.helpers import StringIo
from tests.helpers import asset_filename

PET2_YAML = asset_filename("pet2.yaml")


#################################################
# Top-level stuff
def test_info() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        info(PET2_YAML)

        output = mock_stdout.getvalue()
        expected = """\
info:
    license:
        name: MIT
    title: Swagger Petstore
    version: 1.0.0

"""
        assert output == expected


def test_servers() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        servers(PET2_YAML)

        output = mock_stdout.getvalue()
        expected = """\
default servers:
-   url: http://petstore.swagger.io/v1

"""
        assert output == expected


_SERVERS_SPEC = """\
openapi: "3.0.0"
info:
  title: Servers
  version: "1.0.0"
servers:
  - url: https://default.example
    description: Default
paths:
  /plain:
    summary: skipped
    parameters:
      - name: limit
        in: query
        schema:
          type: integer
    get:
      operationId: listPlain
      responses:
        "200":
          description: ok
    head: not-an-operation
  /override:
    servers:
      - url: https://path.example
    post:
      operationId: createThing
      servers:
        - url: https://op.example
          description: Operation
      responses:
        "201":
          description: created
    put:
      servers:
        - url: https://generated.example
      responses:
        "200":
          description: ok
"""

_SERVERS_EXPECTED = """\
default servers:
-   description: Default
    url: https://default.example
operation/createThing:
-   description: Operation
    url: https://op.example
operation/putOverride:
-   url: https://generated.example
path//override:
-   url: https://path.example

"""


def test_servers_includes_path_and_operation() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        filename = _write_spec(Path(temp_dir), "servers.yaml", _SERVERS_SPEC)
        with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
            servers(filename)

            output = mock_stdout.getvalue()
            assert output == _SERVERS_EXPECTED


def test_summary() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        summary(PET2_YAML)

        output = mock_stdout.getvalue()
        expected = """\
OpenAPI spec (pet2.yaml):
    Models: 3
    Paths: 2
    Operation methods (4):
        get: 2
        put: 0
        patch: 0
        delete: 1
        post: 1
    Tags (2) with operation counts:
        pets: 3
        admin: 1
"""
        assert output == expected


_SUMMARY_SKIPPED_SPEC = """\
openapi: "3.0.0"
info:
  title: Summary
  version: "1.0.0"
paths:
  /pets:
    summary: skipped
    description: skipped
    servers:
      - url: https://path.example
    parameters:
      - name: limit
        in: query
        schema:
          type: integer
    x-extension:
      tags: [skipped]
    get:
      tags: [pets]
      responses:
        "200":
          description: ok
    put: not-an-operation
    head: not-an-operation
"""


def test_summary_skips_non_operations() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        filename = _write_spec(Path(temp_dir), "summary.yaml", _SUMMARY_SKIPPED_SPEC)
        with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
            summary(filename)

            output = mock_stdout.getvalue()
            expected = """\
OpenAPI spec (summary.yaml):
    Models: 0
    Paths: 1
    Operation methods (1):
        get: 1
        put: 0
        patch: 0
        delete: 0
        post: 0
    Tags (1) with operation counts:
        pets: 1
"""
            assert output == expected


_SUMMARY_EXTRA_METHODS_SPEC = """\
openapi: "3.0.0"
info:
  title: Summary
  version: "1.0.0"
paths:
  /pets:
    head:
      tags: [pets]
      responses:
        "200":
          description: ok
    options:
      responses:
        "200":
          description: ok
  /vets:
    head:
      tags: [vets]
      responses:
        "200":
          description: ok
"""


def test_summary_counts_additional_methods() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        filename = _write_spec(Path(temp_dir), "summary.yaml", _SUMMARY_EXTRA_METHODS_SPEC)
        with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
            summary(filename)

            output = mock_stdout.getvalue()
            expected = """\
OpenAPI spec (summary.yaml):
    Models: 0
    Paths: 2
    Operation methods (3):
        get: 0
        put: 0
        patch: 0
        delete: 0
        post: 0
        head: 2
        options: 1
    Tags (2) with operation counts:
        pets: 1
        vets: 1
"""
            assert output == expected


def test_diff_found() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        diff(asset_filename("pet.yaml"), PET2_YAML)

        output = mock_stdout.getvalue()
        expected = """\
components:
    schemas:
        Pet:
            properties:
                owner: added
            required: added owner
paths:
    /pets/{petId}:
        delete: added
        get:
            parameters: removed
        parameters: added
tags: added

"""
        assert output == expected

def test_diff_not_found() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        diff(PET2_YAML, PET2_YAML)

        output = mock_stdout.getvalue().replace("\n", "")
        expected = "No differences between pet2.yaml and pet2.yaml"
        assert output == expected

PET2_DIFF_TAG_YAML = """\
paths:
    /pets:
        get:
            tags: removed
        post:
            tags: removed
    /pets/{petId}:
        delete:
            tags: removed
        get:
            tags: removed
tags: removed

"""

PET2_UPDATE_DELETE = """\
components:
    schemas:
        Error:
            properties:
                code:
                    format: int32
                    type: integer
                message:
                    type: string
            required:
            - code
            - message
            type: object
info:
    license:
        name: MIT
    title: Swagger Petstore
    version: 1.0.0
openapi: 3.0.0
paths:
    /pets/{petId}:
        delete:
            operationId: deletePetById
            responses:
                '204':
                    description: Expected empty response for successful delete
                default:
                    content:
                        application/json:
                            schema:
                                $ref: '#/components/schemas/Error'
                    description: unexpected error
            summary: Delete a pet
        parameters:
        -   description: The id of the pet to retrieve
            in: path
            name: petId
            required: true
            schema:
                type: string
servers:
-   url: http://petstore.swagger.io/v1

"""
PET2_HEADERS_REMOVED = """\
paths:
    /pets:
        get:
            responses:
                '200':
                    headers: removed

"""

@pytest.mark.parametrize(
    ["filename", "kwargs", "expected"],
    [
        pytest.param(PET2_YAML, {}, "No differences between pet2.yaml and updated\n", id="no-updates"),
        pytest.param(PET2_YAML, {"remove_all_tags": True}, PET2_DIFF_TAG_YAML, id="remove-tags"),
        pytest.param(
            PET2_YAML,
            {"remove_all_tags": True, "display_option": DisplayOption.DIFF},
            PET2_DIFF_TAG_YAML,
            id="remove-tags-diff",
        ),
        pytest.param(
            PET2_YAML,
            {"remove_all_tags": True, "display_option": DisplayOption.NONE},
            "",
            id="remove-tags-none",
        ),
        pytest.param(
            PET2_YAML,
            {"remove_all_tags": True, "display_option": DisplayOption.SUMMARY},
            "Found 5 differences from pet2.yaml\n",
            id="remove-tags-summary",
        ),
        pytest.param(
            PET2_YAML,
            {"nullable_not_required": True, "indent": 2},
            "components:\n  schemas:\n    Pet:\n      required: removed owner\n\n",
            id="nullable-not-required",
        ),
        pytest.param(
            PET2_YAML,
            {"remove_operations": ["listPets", "createPets"], "display_option": DisplayOption.SUMMARY},
            "Found 2 differences from pet2.yaml\n",
            id="remove-ops",
        ),
        pytest.param(
            PET2_YAML,
            {"allowed_operations": ["deletePetById"], "remove_all_tags": True, "display_option": DisplayOption.FINAL},
            PET2_UPDATE_DELETE,
            id="allow-ops",
        ),
        pytest.param(
            PET2_YAML,
            {"remove_properties": ["headers"]},
            PET2_HEADERS_REMOVED,
            id="remove-property",
        )
    ]
)
def test_update_success(filename: str, kwargs: dict[str, Any], expected: str) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        update(filename, **kwargs)
        output = mock_stdout.getvalue()
        assert output == expected

def test_update_success_save() -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        tempfile.TemporaryDirectory() as temp_dir,
    ):
        temp_file = Path(temp_dir) / "foo.yaml"
        assert not temp_file.exists()
        update(
            PET2_YAML,
            allowed_operations=["deletePetById", "listPets"],
            display_option=DisplayOption.FINAL,
            updated_filename=temp_file.as_posix(),
        )
        output = mock_stdout.getvalue()
        assert temp_file.exists()
        expected = temp_file.read_text() + "\n"
        assert output == expected


def test_update_failure() -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        update(PET2_YAML, allowed_operations=["listPets"], remove_operations=["deletePetById"])
    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output == "ERROR: cannot specify both --allow-op and --remove-op\n"


_PETS_SPEC = """\
openapi: "3.0.1"
info:
  title: Pets
  version: "1.0.0"
  description: A
servers:
  - url: https://api.example
    description: A
paths:
  /pets:
    get:
      operationId: listPets
      summary: List
      responses:
        "200":
          description: ok
components:
  schemas:
    Pet:
      type: object
      description: A pet
"""

_VETS_SPEC = """\
openapi: "3.0.3"
info:
  title: Pets
  version: "2.0.0"
  description: B
servers:
  - url: https://b.example
  - url: https://api.example
    description: B
paths:
  /vets:
    get:
      operationId: listVets
      responses:
        "200":
          description: ok
components:
  schemas:
    Vet:
      type: object
"""


def _write_spec(directory: Path, filename: str, text: str) -> str:
    path = directory / filename
    path.write_text(text, encoding="utf-8", newline="\n")
    return path.as_posix()


def test_merge_specs_writes_merged_file() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)
        pets = _write_spec(directory, "pets.yaml", _PETS_SPEC)
        vets = _write_spec(directory, "vets.yaml", _VETS_SPEC)
        output = directory / "merged.yaml"

        merge_specs(output.as_posix(), [pets, vets], indent=2)

        assert open_oas(output.as_posix()) == {
            COMPONENTS: {
                SCHEMAS: {
                    "Pet": {DESC: "A pet", TYPE: "object"},
                    "Vet": {TYPE: "object"},
                },
            },
            INFO: {TITLE: "Pets"},
            OPENAPI: "3.0.3",
            PATHS: {
                "/pets": {
                    "get": {
                        OP_ID: "listPets",
                        RESPONSES: {"200": {DESC: "ok"}},
                        SUM: "List",
                    },
                },
                "/vets": {
                    "get": {
                        OP_ID: "listVets",
                        RESPONSES: {"200": {DESC: "ok"}},
                    },
                },
            },
            SERVERS: [{DESC: "A", URL: "https://api.example"}],
        }
        assert "  title: Pets\n" in output.read_text(encoding="utf-8")
        assert (directory / "pets.yaml").read_text(encoding="utf-8") == _PETS_SPEC
        assert (directory / "vets.yaml").read_text(encoding="utf-8") == _VETS_SPEC


def test_merge_specs_rejects_rewriting_an_input() -> None:
    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        merge_specs("pets.yaml", ["pets.yaml", "vets.yaml"])
    assert err.value.exit_code == 1
    assert " ".join(mock_stdout.getvalue().split()) == (
        "ERROR: Cannot rewrite one of the inputs -- pets.yaml is listed as the output and an input file"
    )


def test_merge_specs_reports_merge_errors() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)
        older = _write_spec(
            directory,
            "older.yaml",
            'openapi: "2.0"\ninfo:\n  title: Old\n  version: "1"\npaths: {}\n',
        )
        newer = _write_spec(
            directory,
            "newer.yaml",
            'openapi: "3.0.3"\ninfo:\n  title: New\n  version: "1"\npaths: {}\n',
        )
        output = directory / "merged.yaml"
        with (
            mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
            pytest.raises(typer.Exit) as err,
        ):
            merge_specs(output.as_posix(), [older, newer])
    assert err.value.exit_code == 1
    assert not output.exists()
    assert " ".join(mock_stdout.getvalue().split()) == (
        "ERROR: OpenAPI versions must be the same major version: "
        f"{older} is 2.0, {newer} is 3.0.3"
    )


def test_merge_specs_missing_input() -> None:
    missing = "missing-spec.yaml"
    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        merge_specs("merged.yaml", [missing, PET2_YAML])
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == f"ERROR: failed to find {missing}\n"


def test_format_spec() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)
        source_file = directory / "source.yaml"
        dest_file = directory / "dest.yaml"
        source_file.write_text(Path(PET2_YAML).read_text(encoding="utf-8"), encoding="utf-8")
        source_text = source_file.read_text(encoding="utf-8")
        original = open_oas(source_file.as_posix())

        format_spec(source_file.as_posix(), out_file=dest_file.as_posix())
        first_text = dest_file.read_text(encoding="utf-8")
        assert first_text != source_text
        assert open_oas(dest_file.as_posix()) == original
        assert source_file.read_text(encoding="utf-8") == source_text
        assert "    title: Swagger Petstore\n" in first_text

        format_spec(source_file.as_posix(), out_file=dest_file.as_posix(), indent=2)
        last_text = dest_file.read_text(encoding="utf-8")
        assert last_text != first_text
        assert open_oas(dest_file.as_posix()) == original
        assert "  title: Swagger Petstore\n" in last_text

        format_spec(source_file.as_posix(), indent=4)
        last_text = source_file.read_text(encoding="utf-8")
        assert last_text == first_text
        assert open_oas(source_file.as_posix()) == original


def test_format_spec_json_out_file() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)
        source_file = directory / "source.yaml"
        dest_file = directory / "dest.json"
        source_file.write_text(Path(PET2_YAML).read_text(encoding="utf-8"), encoding="utf-8")
        original = open_oas(source_file.as_posix())

        format_spec(source_file.as_posix(), out_file=dest_file.as_posix(), indent=2)

        text = dest_file.read_text(encoding="utf-8")
        assert text.startswith("{\n")
        assert open_oas(dest_file.as_posix()) == original


def test_format_spec_missing_input() -> None:
    missing = "missing-spec.yaml"
    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        format_spec(missing)
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == f"ERROR: failed to find {missing}\n"
