from unittest import mock

import pytest
import typer

from openapi_spec_tools.cli.paths import paths_list
from openapi_spec_tools.cli.paths import paths_operations
from openapi_spec_tools.cli.paths import paths_prefixes
from openapi_spec_tools.cli.paths import paths_show
from tests.helpers import StringIo
from tests.helpers import asset_filename

PET_YAML = asset_filename("pet.yaml")
PET2_YAML = asset_filename("pet2.yaml")
MISC3_YAML = asset_filename("misc3.yaml")
CT_YAML = asset_filename("ct_trimmed.yaml")
MISTRAL_YAML = asset_filename("mistral_ai.yaml")
PATH_ITEMS_YAML = asset_filename("path_items.yaml")

@pytest.mark.parametrize(
    ["filename", "contains", "starts", "segment", "expected"],
    [
        pytest.param(
            PET_YAML,
            None,
            None,
            None,
            "Found 2 paths:\n    /pets\n    /pets/{petId}\n",
            id="no-search",
        ),
        pytest.param(
            PET_YAML,
            "/pets",
            None,
            None,
            "Found 2 paths matching '/pets':\n    /pets\n    /pets/{petId}\n",
            id="contains",
        ),
        pytest.param(
            PET_YAML,
            "/PETs",
            None,
            None,
            "Found 2 paths matching '/PETs':\n    /pets\n    /pets/{petId}\n",
            id="contains-case",
        ),
        pytest.param(
            PET_YAML,
            "pet",
            None,
            None,
            "Found 2 paths matching 'pet':\n    /pets\n    /pets/{petId}\n",
            id="contains-partial",
        ),
        pytest.param(
            PET_YAML,
            "/pets/name",
            None,
            None,
            "No paths found matching '/pets/name'\n",
            id="contains-none",
        ),
        pytest.param(
            PET_YAML,
            None,
            "/pets",
            None,
            "Found 2 paths starting with '/pets':\n    /pets\n    /pets/{petId}\n",
            id="starts",
        ),
        pytest.param(
            PET_YAML,
            None,
            "/PETs/{pet",
            None,
            "Found 1 paths starting with '/PETs/{pet':\n    /pets/{petId}\n",
            id="starts-partial",
        ),
        pytest.param(
            PET_YAML,
            None,
            "/owners",
            None,
            "No paths found starting with '/owners'\n",
            id="starts-none",
        ),
        pytest.param(
            PET_YAML,
            None,
            None,
            "pets",
            "Found 2 paths with segment 'pets':\n    /pets\n    /pets/{petId}\n",
            id="segment",
        ),
        pytest.param(
            PET_YAML,
            None,
            None,
            "{petId}",
            "Found 1 paths with segment '{petId}':\n    /pets/{petId}\n",
            id="segment-param",
        ),
        pytest.param(
            PET_YAML,
            None,
            None,
            "PETS",
            "Found 2 paths with segment 'PETS':\n    /pets\n    /pets/{petId}\n",
            id="segment-case",
        ),
        pytest.param(
            PET_YAML,
            None,
            None,
            "pet",
            "No paths found with segment 'pet'\n",
            id="segment-partial",
        ),
        pytest.param(
            MISC3_YAML,
            "search",
            None,
            None,
            "Found 1 paths matching 'search':\n    /sna/foo/search\n",
            id="contains-middle",
        ),
        pytest.param(
            MISC3_YAML,
            None,
            "/sna",
            None,
            "Found 2 paths starting with '/sna':\n    /sna/foo\n    /sna/foo/search\n",
            id="starts-prefix",
        ),
        pytest.param(
            MISC3_YAML,
            None,
            None,
            "foo",
            "Found 2 paths with segment 'foo':\n    /sna/foo\n    /sna/foo/search\n",
            id="segment-middle",
        ),
        pytest.param(
            MISC3_YAML,
            "search",
            "/sna",
            "foo",
            "Found 1 paths matching 'search', starting with '/sna', with segment 'foo':\n    /sna/foo/search\n",
            id="combined",
        ),
    ]
)
def test_paths_list(
    filename: str,
    contains: str | None,
    starts: str | None,
    segment: str | None,
    expected: str,
) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        paths_list(filename, contains, starts, segment)

        output = mock_stdout.getvalue()
        assert output == expected


@pytest.mark.parametrize(
    ["filename", "expected"],
    [
        pytest.param(PET_YAML, "No prefixes found\n", id="none"),
        pytest.param(PET2_YAML, "No prefixes found\n", id="resource-only"),
        pytest.param(MISC3_YAML, "No prefixes found\n", id="mixed-resources"),
        pytest.param(CT_YAML, "Found 1 prefixes:\n    /api/v1\n", id="api-version"),
        pytest.param(MISTRAL_YAML, "Found 1 prefixes:\n    /v1\n", id="version"),
    ],
)
def test_paths_prefixes(filename: str, expected: str) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        paths_prefixes(filename)

        output = mock_stdout.getvalue()
        assert output == expected


PET_SHOW_PATH = """\
/pets/{petId}:
    get:
        operationId: showPetById
        parameters:
        -   description: The id of the pet to retrieve
            in: path
            name: petId
            required: true
            schema:
                type: string
        responses:
            '200':
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Pet'
                description: Expected response to a valid request
            default:
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Error'
                description: unexpected error
        summary: Info for a specific pet
        tags:
        - pets

"""

PET2_SHOW_PATH = """\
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
        tags:
        - admin
    get:
        operationId: showPetById
        responses:
            '200':
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Pet'
                description: Expected response to a valid request
            default:
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Error'
                description: unexpected error
        summary: Info for a specific pet
        tags:
        - pets
    parameters:
    -   description: The id of the pet to retrieve
        in: path
        name: petId
        required: true
        schema:
            type: string

"""

PET2_SHOW_PATH_REF = """\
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
        Pet:
            properties:
                id:
                    format: int64
                    type: integer
                name:
                    type: string
                owner:
                    nullable: true
                    type: string
                tag:
                    type: string
            required:
            - id
            - name
            - owner
            type: object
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
            tags:
            - admin
        get:
            operationId: showPetById
            responses:
                '200':
                    content:
                        application/json:
                            schema:
                                $ref: '#/components/schemas/Pet'
                    description: Expected response to a valid request
                default:
                    content:
                        application/json:
                            schema:
                                $ref: '#/components/schemas/Error'
                    description: unexpected error
            summary: Info for a specific pet
            tags:
            - pets
        parameters:
        -   description: The id of the pet to retrieve
            in: path
            name: petId
            required: true
            schema:
                type: string

"""

@pytest.mark.parametrize(
    ["filename", "path", "references", "expected"],
    [
        pytest.param(PET_YAML, "/pets/{petId}", False, PET_SHOW_PATH, id="found"),
        pytest.param(PET2_YAML, "/pets/{petId}", False, PET2_SHOW_PATH, id="params"),
        pytest.param(PET2_YAML, "/pets/{petId}", True, PET2_SHOW_PATH_REF, id="references"),
    ]
)
def test_paths_show_success(filename: str, path: str, references: bool, expected: str) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        paths_show(filename, path, include_models=references)

        output = mock_stdout.getvalue()
        assert output == expected


def test_paths_show_failure() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        search = "/pet/name"
        with pytest.raises(typer.Exit) as err:
            paths_show(PET2_YAML, search)
        assert err.value.exit_code == 1
        output = mock_stdout.getvalue()
        assert output == f"ERROR: failed to find {search}\n"


@pytest.mark.parametrize(
    ["filename", "search", "subpaths", "expected"],
    [
        pytest.param(
            PET_YAML,
            None,
            False,
            "/pets:\n- listPets\n- createPets\n/pets/{petId}:\n- showPetById\n\n",
            id="no-search",
        ),
        pytest.param(PET_YAML, "/pets", False, "/pets:\n- listPets\n- createPets\n\n", id="search-simple"),
        pytest.param(PET_YAML, "/PETs", False, "/pets:\n- listPets\n- createPets\n\n", id="search-case"),
        pytest.param(
            PET_YAML,
            "/pets",
            True,
            "/pets:\n- listPets\n- createPets\n/pets/{petId}:\n- showPetById\n\n",
            id="simple-subpath",
        ),
        pytest.param(
            PET2_YAML,
            "/pets/{petId}",
            True,
            "/pets/{petId}:\n- showPetById\n- deletePetById\n\n",
            id="params",
        ),
        pytest.param(
            MISC3_YAML,
            "/owners",
            True,
            "/owners/:\n- listOwners\n- createOwner\n- deleteOwners\n/owners/{ownerId}:\n- getOwnersOwnerId\n\n",
            id="no-operation-id",
        ),
        pytest.param(
            PATH_ITEMS_YAML,
            None,
            False,
            "/pets:\n- listPets\n- createPet\n- checkPets\n- describePets\n"
            "/vets:\n- checkVets\n- traceVets\n- searchVets\n\n",
            id="path-item-corner-cases",
        ),
    ]
)
def test_paths_operations_successs(filename: str, search: str | None, subpaths: bool, expected: str) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        paths_operations(filename, search, subpaths)

        output = mock_stdout.getvalue()
        assert output == expected


def test_paths_operations_failure() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        search = "/no/such/path"
        with pytest.raises(typer.Exit) as err:
            paths_operations(PET2_YAML, search)
        assert err.value.exit_code == 1
        output = mock_stdout.getvalue()
        assert output == f"ERROR: failed to find {search}\n"
