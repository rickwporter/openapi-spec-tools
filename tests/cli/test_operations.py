import json
from typing import Any
from unittest import mock

import pytest
import typer
import yaml
from typer.testing import CliRunner

from openapi_spec_tools.cli.arguments import ExpansionType
from openapi_spec_tools.cli.operations import app as operations_app
from openapi_spec_tools.cli.operations import operation_list
from openapi_spec_tools.cli.operations import operation_models
from openapi_spec_tools.cli.operations import operation_pagination
from openapi_spec_tools.cli.operations import operation_request_body
from openapi_spec_tools.cli.operations import operation_response_body
from openapi_spec_tools.cli.operations import operation_show
from openapi_spec_tools.cli.operations import operations_parameters
from tests.cli.helpers import plain
from tests.helpers import StringIo
from tests.helpers import asset_filename

PET2_YAML = asset_filename("pet2.yaml")
PET3_YAML = asset_filename("pet3.yaml")
BODY_YAML = asset_filename("bodies.yaml")
MISC3_YAML = asset_filename("misc3.yaml")

@pytest.mark.parametrize(
    ["filename", "search", "expected"],
    [
        pytest.param(
            PET2_YAML,
            None,
            "Found 4 operations:\n    createPets\n    deletePetById\n    listPets\n    showPetById\n",
            id="no-search",
        ),
        pytest.param(
            PET2_YAML,
            "id",
            "Found 2 operations matching 'id':\n    deletePetById\n    showPetById\n",
            id="search-case",
        ),
        pytest.param(PET2_YAML, "dogs", "No operations found matching 'dogs'\n", id="search-none"),
        pytest.param(
            MISC3_YAML,
            "ownerid",
            "Found 1 operations matching 'ownerid':\n    getOwnersOwnerId\n",
            id="no-operation-id",
        ),
    ]
)
def test_operation_list(filename, search, expected) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operation_list(filename, search)

        output = mock_stdout.getvalue()
        assert output == expected


@pytest.mark.parametrize(
    ["filename", "operation_name", "show_all", "expected"],
    [
        pytest.param(
            PET2_YAML,
            None,
            False,
            "pageSize:\n"
            "    limit (1 operation)\n"
            "        listPets\n",
            id="pet2",
        ),
        pytest.param(
            PET2_YAML,
            "listPets",
            False,
            "pageSize: limit\n",
            id="pet2-list",
        ),
        pytest.param(
            PET2_YAML,
            "showPetById",
            False,
            "No pagination parameters found for showPetById\n",
            id="pet2-show",
        ),
        pytest.param(
            asset_filename("oas31.yaml"),
            None,
            False,
            "pageSize:\n"
            "    limit (1 operation)\n"
            "        serviceList\n"
            "itemStart:\n"
            "    offset (1 operation)\n"
            "        serviceList\n",
            id="oas31",
        ),
        pytest.param(
            MISC3_YAML,
            None,
            False,
            "pageSize:\n"
            "    limit (1 operation)\n"
            "        testPathParams\n"
            "    page-size (1 operation)\n"
            "        testPathParams\n"
            "itemProperty:\n"
            "    items (1 operation)\n"
            "        testPathParams\n"
            "nextProperty:\n"
            "    next-url (1 operation)\n"
            "        testPathParams\n",
            id="misc3",
        ),
        pytest.param(
            MISC3_YAML,
            "testPathParams",
            False,
            "pageSize: limit, page-size\n"
            "itemProperty: items\n"
            "nextProperty: next-url\n",
            id="misc3-list",
        ),
        pytest.param(
            asset_filename("ct_trimmed.yaml"),
            None,
            False,
            "pageSize:\n"
            "    page_size (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        + 2 more\n"
            "pageStart:\n"
            "    page (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        + 2 more\n"
            "itemProperty:\n"
            "    results (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        + 2 more\n"
            "nextProperty:\n"
            "    next (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        + 2 more\n",
            id="cloudtruth",
        ),
        pytest.param(
            asset_filename("ct_trimmed.yaml"),
            "audit_list",
            False,
            "pageSize: page_size\n"
            "pageStart: page\n"
            "itemProperty: results\n"
            "nextProperty: next\n",
            id="cloudtruth-audit-list",
        ),
        pytest.param(
            asset_filename("ct.yaml"),
            "integrations_explore_list",
            False,
            "pageSize: page_size\n"
            "pageStart: page\n"
            "itemStart: page_token\n"
            "itemProperty: results\n"
            "nextProperty: next\n",
            id="cloudtruth-explore",
        ),
        pytest.param(
            asset_filename("ct_trimmed.yaml"),
            None,
            True,
            "pageSize:\n"
            "    page_size (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        memberships_list\n"
            "        users_list\n"
            "pageStart:\n"
            "    page (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        memberships_list\n"
            "        users_list\n"
            "itemProperty:\n"
            "    results (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        memberships_list\n"
            "        users_list\n"
            "nextProperty:\n"
            "    next (7 operations)\n"
            "        audit_list\n"
            "        environments_list\n"
            "        environments_pushes_list\n"
            "        environments_tags_list\n"
            "        grants_list\n"
            "        memberships_list\n"
            "        users_list\n",
            id="cloudtruth-all",
        ),
        pytest.param(
            asset_filename("pet_deprecated.yaml"),
            None,
            False,
            "No pagination parameters found\n",
            id="none",
        ),
    ],
)
def test_operation_pagination(
    filename: str,
    operation_name: str | None,
    show_all: bool,
    expected: str,
) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        operation_pagination(filename, operation_name, show_all)

        output = mock_stdout.getvalue()
        assert output == expected


def test_operation_pagination_missing_operation() -> None:
    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        operation_pagination(PET2_YAML, "missingOp")
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == "ERROR: failed to find missingOp\n"


PET2_SHOW_LIST_OP = """\
/pets:
    get:
        operationId: listPets
        parameters:
        -   description: How many items to return at one time (max 100)
            in: query
            name: limit
            required: false
            schema:
                format: int32
                maximum: 100
                type: integer
        responses:
            '200':
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Pets'
                description: A paged array of pets
                headers:
                    x-next:
                        description: A link to the next page of responses
                        schema:
                            type: string
            default:
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Error'
                description: unexpected error
        summary: List all pets
        tags:
        - pets

"""

PET2_SHOW_DELETE_OP = """\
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
    params:
    -   description: The id of the pet to retrieve
        in: path
        name: petId
        required: true
        schema:
            type: string

"""

NO_OP_ID_SHOW_DELETE = """\
/owners/:
    delete:
        description: Remove owners
        responses:
            '204':
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Error'
                description: Removed

"""

NO_OP_ID_SHOW_GET = """\
/owners/{ownerId}:
    get:
        responses:
            '200':
                content:
                    application/json:
                        schema:
                            $ref: '#/components/schemas/Owner'
                description: Owner
        summary: Info for a specific owner
    params:
    -   in: path
        name: ownerId
        required: true
        schema:
            type: string

"""

@pytest.mark.parametrize(
    ["filename", "operation", "expected"],
    [
        pytest.param(PET2_YAML, "listPets", PET2_SHOW_LIST_OP, id="found"),
        pytest.param(PET2_YAML, "deletePetById", PET2_SHOW_DELETE_OP, id="params"),
        pytest.param(MISC3_YAML, "deleteOwners", NO_OP_ID_SHOW_DELETE, id="no-operation-id"),
        pytest.param(MISC3_YAML, "getOwnersOwnerId", NO_OP_ID_SHOW_GET, id="no-operation-id-params"),
    ]
)
def test_operation_show_success(filename, operation, expected) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operation_show(filename, operation)

        output = mock_stdout.getvalue()
        assert output == expected


def test_operation_show_failure() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        search = "missingPets"
        with pytest.raises(typer.Exit) as err:
            operation_show(PET2_YAML, search)
        assert err.value.exit_code == 1
        output = mock_stdout.getvalue()
        assert output == f"ERROR: failed to find {search}\n"


@pytest.mark.parametrize(
    ["filename", "operation", "expected"],
    [
        pytest.param(PET2_YAML, "deletePetById", "Found deletePetById uses 1 models:\n    Error\n", id="delete"),
        pytest.param(
            PET2_YAML,
            "listPets", "Found listPets uses 3 models:\n    Error\n    Pet\n    Pets\n",
            id="list",
        ),
        pytest.param(PET3_YAML, "appVersion", "appVersion does not reference any models\n", id="none"),
        pytest.param(
            MISC3_YAML,
            "getOwnersOwnerId",
            "Found getOwnersOwnerId uses 3 models:\n    Address\n    Owner\n    Person\n",
            id="no-operation-id",
        ),
        pytest.param(
            MISC3_YAML,
            "deleteOwners",
            "Found deleteOwners uses 1 models:\n    Error\n",
            id="no-operation-id-delete",
        ),
    ]
)
def test_operation_models_success(filename, operation, expected) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operation_models(filename, operation)

        output = mock_stdout.getvalue()
        assert output == expected


def test_operation_models_failure() -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        search = "listCoyoteFood"
        with pytest.raises(typer.Exit) as err:
            operation_models(PET2_YAML, search)
        assert err.value.exit_code == 1
        output = mock_stdout.getvalue()
        assert output == f"ERROR: failed to find {search}\n"


def printed_schema(title: str, schema: str) -> str:
    """Match body output, including the indent the command adds after the final newline."""
    if not schema.endswith("\n"):
        schema += "\n"
    return f"{title}\n{schema}\n"


WIDGET_EXPANDED = """\
properties:
    name:
        type: string
        x-reference: Widget
    tag:
        type: string
        x-reference: Widget
required:
- name
type: object
x-reference: Widget
"""

REF_RESPONSE_SCHEMA = """\
content:
    application/json:
        schema:
            type: string
description: ok
x-reference: Ok
"""


@pytest.mark.parametrize(
    ["operation", "kwargs", "title", "schema"],
    [
        pytest.param(
            "expandRequest",
            {},
            "Found expandRequest required request-body (application/json):",
            "$ref: '#/components/schemas/Widget'\n",
            id="unexpanded",
        ),
        pytest.param(
            "expandRequest",
            {"expansion": ExpansionType.EXPAND},
            "Found expandRequest required request-body (application/json):",
            WIDGET_EXPANDED,
            id="expanded",
        ),
        pytest.param(
            "firstStandard",
            {},
            "Found firstStandard required request-body (application/xml):",
            "type: boolean\n",
            id="first-standard",
        ),
        pytest.param(
            "firstStandard",
            {"content_type": "application/json"},
            "Found firstStandard required request-body (application/json):",
            "type: integer\n",
            id="later-type",
        ),
        pytest.param(
            "firstStandard",
            {"content_type": "application/xml"},
            "Found firstStandard required request-body (application/xml):",
            "type: boolean\n",
            id="explicit-xml",
        ),
        pytest.param(
            "skipSchema",
            {},
            "Found skipSchema request-body (application/yaml):",
            "type: string\n",
            id="skip-missing-schema",
        ),
    ],
)
def test_operation_request_body_success(
    operation: str,
    kwargs: dict[str, Any],
    title: str,
    schema: str,
) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operation_request_body(BODY_YAML, operation, **kwargs)

        assert mock_stdout.getvalue() == printed_schema(title, schema)


@pytest.mark.parametrize(
    ["operation", "kwargs", "expected"],
    [
        pytest.param("missingOp", {}, "ERROR: failed to find missingOp\n", id="no-op"),
        pytest.param("noBody", {}, "ERROR: no requestBody for noBody\n", id="no-body"),
        pytest.param(
            "expandRequest",
            {"content_type": "application/yaml"},
            "ERROR: no application/yaml content found for expandRequest\n",
            id="content-type",
        ),
        pytest.param("noSchema", {}, "ERROR: no standard content found for noSchema\n", id="no-schema"),
        pytest.param("plainOnly", {}, "ERROR: no standard content found for plainOnly\n", id="nonstandard"),
        pytest.param("emptyContent", {}, "ERROR: no requestBody for emptyContent\n", id="empty-content"),
        pytest.param(
            "firstStandard",
            {"content_type": "multipart/form-data"},
            "ERROR: no multipart/form-data content found for firstStandard\n",
            id="nonstandard-type",
        ),
    ],
)
def test_operation_request_body_failure(
    operation: str,
    kwargs: dict[str, Any],
    expected: str,
) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        operation_request_body(BODY_YAML, operation, **kwargs)
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == expected


@pytest.mark.parametrize(
    ["operation", "kwargs", "title", "schema"],
    [
        pytest.param(
            "multiType",
            {},
            "Found multiType 200 response (application/xml):",
            "type: boolean\n",
            id="skip-error-and-html",
        ),
        pytest.param(
            "multiType",
            {"content_type": "application/json"},
            "Found multiType 200 response (application/json):",
            "type: number\n",
            id="content-type",
        ),
        pytest.param(
            "multiType",
            {"response_code": "400"},
            "Found multiType 400 response (application/json):",
            "type: string\n",
            id="response-code",
        ),
        pytest.param(
            "emptyThenBody",
            {},
            "Found emptyThenBody 201 response (application/json):",
            "type: string\n",
            id="skip-empty",
        ),
        pytest.param(
            "schemaLater",
            {},
            "Found schemaLater 200 response (application/yaml):",
            "type: string\n",
            id="skip-missing-schema",
        ),
        pytest.param(
            "refResponse",
            {},
            "Found refResponse 200 response:",
            "$ref: '#/components/responses/Ok'\n",
            id="ref-only",
        ),
        pytest.param(
            "refResponse",
            {"expansion": ExpansionType.EXPAND},
            "Found refResponse 200 response:",
            REF_RESPONSE_SCHEMA,
            id="ref-expand",
        ),
        pytest.param(
            "expandRequest",
            {"expansion": ExpansionType.EXPAND, "response_code": "default"},
            "Found expandRequest default response (application/json):",
            WIDGET_EXPANDED,
            id="expand-error",
        ),
    ],
)
def test_operation_response_body_success(
    operation: str,
    kwargs: dict[str, Any],
    title: str,
    schema: str,
) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operation_response_body(BODY_YAML, operation, **kwargs)

        assert mock_stdout.getvalue() == printed_schema(title, schema)


@pytest.mark.parametrize(
    ["operation", "kwargs", "expected"],
    [
        pytest.param("missingOp", {}, "ERROR: failed to find missingOp\n", id="no-op"),
        pytest.param(
            "expandRequest",
            {},
            "ERROR: no successful standard response found for expandRequest\n",
            id="no-resp-content",
        ),
        pytest.param(
            "expandRequest",
            {"response_code": "201"},
            "ERROR: no 201 standard response found for expandRequest\n",
            id="code",
        ),
        pytest.param(
            "expandRequest",
            {"content_type": "application/yaml"},
            "ERROR: no successful application/yaml response found for expandRequest\n",
            id="content",
        ),
        pytest.param(
            "expandRequest",
            {"response_code": "201", "content_type": "application/foo"},
            "ERROR: no 201 application/foo response found for expandRequest\n",
            id="code-content",
        ),
        pytest.param(
            "expandRequest",
            {"response_code": "404"},
            "ERROR: no 404 standard response found for expandRequest\n",
            id="unknown-code",
        ),
        pytest.param("missingResponses", {}, "ERROR: no responses for missingResponses\n", id="no-resp"),
        pytest.param("noResponses", {}, "ERROR: no responses for noResponses\n", id="empty-resp"),
    ],
)
def test_operation_response_body_failure(
    operation: str,
    kwargs: dict[str, Any],
    expected: str,
) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        operation_response_body(BODY_YAML, operation, **kwargs)
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == expected


LIST_PETS_PARAMS = """\
-   description: How many items to return at one time (max 100)
    in: query
    name: limit
    required: false
    schema:
        format: int32
        maximum: 100
        type: integer
"""

SHOW_PET_PARAMS = """\
-   description: The id of the pet to retrieve
    in: path
    name: petId
    required: true
    schema:
        type: string
"""

PATH_PARAMS = """\
-   in: path
    name: petId
    required: true
    schema:
        type: string
-   in: query
    name: limit
    schema:
        type: integer
"""

WITH_PARAMS = """\
-   in: path
    name: petId
    required: true
    schema:
        type: string
-   in: query
    name: limit
    schema:
        type: integer
-   $ref: '#/components/parameters/PageSize'
-   allOf:
    -   $ref: '#/components/parameters/PageSize'
    -   description: Items in a page
-   in: query
    name: filter
    schema:
        allOf:
        -   $ref: '#/components/schemas/Widget'
        -   properties:
                extra:
                    type: boolean
            type: object
"""

WITH_PARAMS_EXPANDED = """\
-   in: path
    name: petId
    required: true
    schema:
        type: string
-   in: query
    name: limit
    schema:
        type: integer
-   description: Maximum items per page
    in: query
    name: page-size
    schema:
        default: 100
        type: integer
    x-reference: PageSize
-   description: Items in a page
    in: query
    name: page-size
    schema:
        default: 100
        type: integer
    x-reference: PageSize
-   in: query
    name: filter
    schema:
        properties:
            extra:
                type: boolean
            name:
                type: string
                x-reference: Widget
            tag:
                type: string
                x-reference: Widget
        required:
        - name
        type: object
        x-reference: Widget
"""


@pytest.mark.parametrize(
    ["filename", "operation", "kwargs", "expected"],
    [
        pytest.param(
            PET2_YAML,
            "createPets",
            {},
            "createPets has no parameters\n",
            id="none",
        ),
        pytest.param(
            BODY_YAML,
            "noParams",
            {},
            "noParams has no parameters\n",
            id="empty",
        ),
        pytest.param(
            PET2_YAML,
            "listPets",
            {},
            printed_schema("Found listPets parameters:", LIST_PETS_PARAMS),
            id="operation",
        ),
        pytest.param(
            PET2_YAML,
            "showPetById",
            {},
            printed_schema("Found showPetById parameters:", SHOW_PET_PARAMS),
            id="path",
        ),
        pytest.param(
            MISC3_YAML,
            "getOwnersOwnerId",
            {},
            printed_schema(
                "Found getOwnersOwnerId parameters:",
                "-   in: path\n    name: ownerId\n    required: true\n    schema:\n        type: string\n",
            ),
            id="no-operation-id",
        ),
        pytest.param(
            BODY_YAML,
            "pathParamsOnly",
            {},
            printed_schema("Found pathParamsOnly parameters:", PATH_PARAMS),
            id="path-only",
        ),
        pytest.param(
            BODY_YAML,
            "withParams",
            {},
            printed_schema("Found withParams parameters:", WITH_PARAMS),
            id="unexpanded",
        ),
        pytest.param(
            BODY_YAML,
            "withParams",
            {"expansion": ExpansionType.EXPAND},
            printed_schema("Found withParams parameters:", WITH_PARAMS_EXPANDED),
            id="expanded",
        ),
    ],
)
def test_operations_parameters_success(
    filename: str,
    operation: str,
    kwargs: dict[str, Any],
    expected: str,
) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        operations_parameters(filename, operation, **kwargs)

        assert mock_stdout.getvalue() == expected


def test_operations_parameters_failure() -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        operations_parameters(PET2_YAML, "missingOp")
    assert err.value.exit_code == 1
    assert mock_stdout.getvalue() == "ERROR: failed to find missingOp\n"


def _load_display(stdout: str, titled: bool) -> Any:
    """Return the structured document printed after an optional title line."""
    text = plain(stdout)
    if titled:
        text = text.split("\n", 1)[1]
    body = text.strip()
    if body.startswith("{") or body.startswith("["):
        return json.loads(body)
    return yaml.safe_load(body)


@pytest.mark.parametrize(
    ["command", "args", "titled"],
    [
        pytest.param("show", [PET2_YAML, "listPets"], False, id="show"),
        pytest.param("parameters", [PET2_YAML, "listPets"], True, id="parameters"),
        pytest.param("request", [BODY_YAML, "firstStandard"], True, id="request"),
        pytest.param("response", [BODY_YAML, "multiType"], True, id="response"),
    ],
)
@pytest.mark.usefixtures("cli_terminal_width_env")
def test_output_format_json_yaml_option(command: str, args: list[str], titled: bool) -> None:
    runner = CliRunner()
    help_result = runner.invoke(operations_app, [command, "--help"], terminal_width=1000)
    default = runner.invoke(operations_app, [command, *args], terminal_width=1000)
    yaml_result = runner.invoke(operations_app, [command, *args, "--format", "YaMl"], terminal_width=1000)
    json_result = runner.invoke(operations_app, [command, *args, "--format", "JsOn"], terminal_width=1000)
    rejected = runner.invoke(operations_app, [command, *args, "--format", "table"], terminal_width=1000)

    assert help_result.exit_code == 0
    help_text = plain(help_result.stdout)
    assert "--format" in help_text
    assert "json|yaml" in help_text
    assert "Style for output" in help_text
    assert "[default: yaml]" in help_text

    assert default.exit_code == 0
    assert yaml_result.exit_code == 0
    assert json_result.exit_code == 0
    yaml_text = plain(yaml_result.stdout)
    json_text = plain(json_result.stdout)
    assert plain(default.stdout) == yaml_text
    assert json_text != yaml_text
    assert _load_display(yaml_text, titled) == _load_display(json_text, titled)

    assert rejected.exit_code == 2
    error = plain(f"{rejected.stdout}{rejected.stderr}")
    assert "Invalid value for '--format'" in error
    assert "json" in error
    assert "yaml" in error
