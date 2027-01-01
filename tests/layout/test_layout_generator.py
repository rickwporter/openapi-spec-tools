import logging
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from openapi_spec_tools.core.constants import DEFAULT_SUPPORTED_CONTENT
from openapi_spec_tools.core.types import ContentType
from openapi_spec_tools.core.utils import map_operations
from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.layout.config import LayoutConfig
from openapi_spec_tools.layout.layout_generator import DEFAULT_MAX_HELP_LENGTH
from openapi_spec_tools.layout.layout_generator import DEFAULT_OPERATION_MAP
from openapi_spec_tools.layout.layout_generator import LayoutGenerator
from openapi_spec_tools.layout.layout_generator import _get_property_type
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.utils import write_layout
from tests.constants import COMPONENTS
from tests.constants import CONTENT
from tests.constants import DEPRECATED
from tests.constants import DESC
from tests.constants import HEADERS
from tests.constants import IN
from tests.constants import ITEMS
from tests.constants import NAME
from tests.constants import OP_ID
from tests.constants import PARAMS
from tests.constants import PATHS
from tests.constants import PROPS
from tests.constants import REFS
from tests.constants import REQUIRED
from tests.constants import RESPONSES
from tests.constants import SCHEMA
from tests.constants import SCHEMAS
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import TYPE
from tests.constants import URL
from tests.constants import X_DEPRECATED
from tests.constants import X_METHOD
from tests.constants import X_REF
from tests.helpers import asset_filename

PAGE_SIZE = "page_size_params"
PAGE_START = "page_start_params"
ITEM_START = "item_start_params"
ITEM_PROP = "items_properties"
NEXT_PROP = "next_properties"
NEXT_HEAD = "next_headers"


def test_config():
    config = LayoutConfig(
        prefixes="/api/v1",
        max_help_length=40,
        supported_content=[ContentType.APP_JSON],
        common_operations={"add": "create"},
        page_size_params="limit",
        page_start_params=["page", "offset"],
        item_start_params="start",
        items_properties=["results", "items"],
        next_properties="next",
        next_headers=["Link", "X-Next"],
        summary_fields=["id", "name"],
        include_deprecated=True,
    )
    uut = LayoutGenerator(
        {},
        config=config,
        prefixes="/pets",
        max_help_length=12,
        page_size_params="count",
        summary_fields="title",
        include_deprecated=False,
    )
    assert uut.prefixes == ["/pets"]
    assert uut.max_help_length == 12
    assert uut.supported_response_content == [ContentType.APP_JSON]
    assert uut.common_ops == {"add": "create"}
    assert uut.page_size_params == ["count"]
    assert uut.page_start_params == ["page", "offset"]
    assert uut.item_start_params == ["start"]
    assert uut.items_properties == ["results", "items"]
    assert uut.next_properties == ["next"]
    assert uut.next_headers == ["Link", "X-Next"]
    assert uut.summary_fields == ["title"]
    assert uut.include_deprecated is False

    uut = LayoutGenerator({}, config=config)
    assert uut.prefixes == ["/api/v1"]
    assert uut.summary_fields == ["id", "name"]
    assert uut.include_deprecated is True

    uut = LayoutGenerator({})
    assert uut.prefixes == []
    assert uut.max_help_length == DEFAULT_MAX_HELP_LENGTH
    assert uut.supported_response_content == DEFAULT_SUPPORTED_CONTENT
    assert uut.common_ops == DEFAULT_OPERATION_MAP
    assert uut.page_size_params == []
    assert uut.page_start_params == []
    assert uut.item_start_params == []
    assert uut.items_properties == []
    assert uut.next_properties == []
    assert uut.next_headers == []
    assert uut.summary_fields == []
    assert uut.include_deprecated is False


@pytest.mark.parametrize(
    ["parts", "expected"],
    [
        pytest.param([], [], id="empty"),
        pytest.param(["foo"], ["foo"], id="simple"),
        pytest.param(["Foo"], ["foo"], id="title"),
        pytest.param(["FooBar"], ["foo-bar"], id="camel"),
        pytest.param(["foo_bar"], ["foo-bar"], id="snake"),
    ]
)
def test_parts_to_commands(parts, expected):
    uut = LayoutGenerator({})
    assert expected == uut.parts_to_commands(parts)


@pytest.mark.parametrize(
    ["commands", "expected"],
    [
        pytest.param([], "", id="empty"),
        pytest.param(["foo"], "foo", id="simple"),
        pytest.param(["sna", "foo"], "sna_foo", id="multiple"),
        pytest.param(["sna", "fooBar"], "sna_foo_bar", id="camel"),
        pytest.param(["sna_foo", "bar"], "sna_foo_bar", id="snake"),
    ]
)
def test_commands_to_identifier(commands, expected):
    uut = LayoutGenerator({})
    assert expected == uut.commands_to_identifier(commands)


@pytest.mark.parametrize(
    ["name", "expected"],
    [
        pytest.param("my-name", {NAME: "my-name", "something": "else"}, id="found"),
        pytest.param("your-name", None, id="not-found")
    ],
)
def test_find_parameter(name, expected):
    parameters = [
        {NAME: "other", "value": None},
        {NAME: "my-name", "something": "else"},
    ]
    uut = LayoutGenerator({})
    assert expected == uut.find_parameter(parameters, name)


@pytest.mark.parametrize(
    ["reference", "found"],
    [
        pytest.param("#/components/schemas/Pet", True, id="found"),
        pytest.param("#/components/", False, id="no-keys"),
        pytest.param("#/components/schemas/Animal", False, id="not-found"),
    ]
)
def test_get_model(reference, found):
    oas = open_oas(asset_filename("pet.yaml"))
    uut = LayoutGenerator(oas)

    item = uut.get_model(reference)
    assert found == (item is not None)


ANIMAL = {TYPE: 'object', PROPS: {'species': {TYPE: 'string'}}}
PET = {
    TYPE: 'object',
    PROPS: {
        'id': {TYPE: 'integer', X_REF: 'Pet'},
        'name': {TYPE: 'string', X_REF: 'Pet'},
    },
    X_REF: 'Pet',
}
COMPOSED = {
    TYPE: 'object',
    DESC: 'A wrapper',
    X_REF: 'Wrapper',
    PROPS: {
        'data': {
            TYPE: 'array',
            ITEMS: PET,
        },
        'links': {
            TYPE: 'object',
            PROPS: {
                'next': {TYPE: 'string', X_REF: 'LinksPage'},
            },
            X_REF: 'LinksPage',
        },
        'extra': {TYPE: 'string'},
    },
}
COMPOSED_PET = {
    TYPE: 'object',
    PROPS: {
        'id': {TYPE: 'integer', X_REF: 'Pet'},
        'name': {TYPE: 'string', X_REF: 'Pet'},
        'tag': {TYPE: 'string', X_REF: 'ComposedPet'},
    },
    DESC: 'Custom pet',
    REQUIRED: ['name', 'tag'],
    X_REF: 'ComposedPet',
}
COMPOSED_LOOP = {
    TYPE: 'object',
    PROPS: {
        'fromB': {TYPE: 'integer', X_REF: 'LoopB'},
        'fromA': {TYPE: 'string', X_REF: 'LoopA'},
    },
    X_REF: 'LoopA',
}

@pytest.mark.parametrize(
    ["op_id", "expected"],
    [
        pytest.param("getSomething", None, id="no-success"),
        pytest.param("deleteSomething", None, id="no-content"),
        pytest.param("putSomething", None, id="unsupported"),
        pytest.param("postSomething", PET, id="yaml"),
        pytest.param("deleteSomethingElse", PET, id="json"),
        pytest.param("getSomethingElse", ANIMAL, id="no-ref"),
        pytest.param("updateSomethingElse", None, id="no-schema"),
        pytest.param("getComposed", COMPOSED, id="allOf"),
        pytest.param("getComposedModel", COMPOSED_PET, id="ref-allOf"),
        pytest.param("getComposedLoop", COMPOSED_LOOP, id="allOf-cycle"),
        pytest.param("getMissingRef", {REFS: "#/components/schemas/DoesNotExist"}, id="missing-ref"),
    ]
)
def test_get_response_body(op_id, expected):
    oas = open_oas(asset_filename("misc2.yaml"))
    uut = LayoutGenerator(oas)

    operations = map_operations(oas.get(PATHS, {}))
    op = operations.get(op_id)
    actual = uut.get_response_body(op)
    assert expected == actual


def test_get_response_body_vnd_api_json():
    schema = {
        TYPE: "object",
        PROPS: {"data": {TYPE: "array"}},
    }
    op = {
        RESPONSES: {
            "200": {
                CONTENT: {
                    "application/vnd.api+json": {SCHEMA: schema},
                }
            }
        }
    }
    uut = LayoutGenerator({})

    assert schema == uut.get_response_body(op)


@pytest.mark.parametrize(
    ["op_data", "pagination", "expected"],
    [
        pytest.param({X_METHOD: "PUT", OP_ID: "foo_list"}, None, "set", id="put"),
        pytest.param({X_METHOD: "PaTCh", OP_ID: "foo_list"}, None, "update", id="update"),
        pytest.param({X_METHOD: "delete", OP_ID: "add_item"}, None, "create", id="begin"),
        pytest.param({X_METHOD: "delete", OP_ID: "itemRetrieve"}, None, "show", id="end"),
        pytest.param({X_METHOD: "delete", OP_ID: "item"}, None, "delete", id="method"),
        pytest.param({X_METHOD: "delete", OP_ID: "itemListGetAll"}, None, "list", id="segment"),
        pytest.param(
            {X_METHOD: "get", OP_ID: "itemRetrieve"},
            PaginationNames(page_size="foo"),
            "list",
            id="pagination",
        ),
    ]
)
def test_suggest_command(op_data, pagination, expected):
    uut = LayoutGenerator({})
    assert expected == uut.suggest_command(op_data, pagination)


@pytest.mark.parametrize(
    ["node", "expected"],
    [
        pytest.param(
            LayoutNode(command="main", identifier="main", children=[LayoutNode(command="foo", identifier="foo_func")]),
            LayoutNode(command="main", identifier="main", children=[LayoutNode(command="foo", identifier="foo_func")]),
            id="unchanged",
        ),
        pytest.param(
            LayoutNode(
                command="main",
                identifier="main",
                children=[
                    LayoutNode(
                        command="foo",
                        identifier="foo_func",
                        children=[LayoutNode(command="bar", identifier="bar_func")],
                    )
                ],
            ),
            LayoutNode(
                command="main",
                identifier="main",
                children=[LayoutNode(command="foo", identifier="bar_func")],
            ),
            id="simple",
        ),
        pytest.param(
            LayoutNode(
                command="main",
                identifier="main",
                children=[
                    LayoutNode(
                        command="a",
                        identifier="a_func",
                        children=[
                            LayoutNode(command="b", identifier="b_func"),
                            LayoutNode(command="c", identifier="c_func", children=[
                                LayoutNode(command="d", identifier="d_func"),
                            ]),
                        ],
                    )
                ],
            ),
            LayoutNode(
                command="main",
                identifier="main",
                children=[
                    LayoutNode(
                        command="a",
                        identifier="a_func",
                        children=[
                            LayoutNode(command="b", identifier="b_func"),
                            LayoutNode(command="c", identifier="d_func"),
                        ],
                    )
                ],
            ),
            id="nested",
        ),
        pytest.param(
            LayoutNode(
                command="main",
                identifier="main",
                children=[
                    LayoutNode(
                        command="foo",
                        identifier="foo_func",
                        children=[
                            LayoutNode(
                                command="bar",
                                identifier="bar_func",
                                pagination=PaginationNames(page_size="page"),
                            ),
                        ],
                    )
                ],
            ),
            LayoutNode(
                command="main",
                identifier="main",
                children=[
                    LayoutNode(
                        command="foo",
                        identifier="bar_func",
                        pagination=PaginationNames(page_size="page"),
                    ),
                ],
            ),
            id="extra-props",
        ),
    ]
)
def test_condense(node: LayoutNode, expected: LayoutNode) -> None:
    uut = LayoutGenerator({})
    result = uut.condense(node)
    assert expected.as_dict() == result.as_dict()


def _op(command: str, identifier: str) -> LayoutNode:
    return LayoutNode(command=command, identifier=identifier)


def _group(command: str, children: list[LayoutNode]) -> LayoutNode:
    return LayoutNode(command=command, identifier=command, children=children)


def _oas_paths(paths: dict[str, Any]) -> dict[str, Any]:
    return {PATHS: paths}


SHOW_LIST_OAS = _oas_paths({
    "/accounts": {"get": {OP_ID: "getAccounts"}},
    "/accounts/{accountId}": {"get": {OP_ID: "getAccount"}},
    "/orgs/{orgId}/accounts": {"get": {OP_ID: "getOrgAccounts"}},
    "/orgs/{orgId}/accounts/{accountId}": {"get": {OP_ID: "getOrgAccount"}},
    "/pets": {"get": {OP_ID: "listPets"}},
    "/pets/{petId}": {"get": {OP_ID: "getPet"}},
})

DELETE_OAS = _oas_paths({
    "/items/{itemId}": {"delete": {OP_ID: "deleteItem"}},
    "/items": {"delete": {OP_ID: "deleteBulkItems"}},
    "/widgets/{widgetId}": {"delete": {OP_ID: "deleteWidget"}},
    "/widgets": {"delete": {OP_ID: "deleteManyWidgets"}},
    "/gadgets/{gadgetId}": {"delete": {OP_ID: "deleteGadget"}},
    "/gadgets": {"delete": {OP_ID: "deleteGadgets"}},
    "/tools/{toolId}": {"delete": {OP_ID: "DeleteBulkTools"}},
})


@pytest.mark.parametrize(
    ["oas", "node", "expected"],
    [
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("show", "getAccounts"), _op("show", "getAccount")]),
            _group("main", [_op("list", "getAccounts"), _op("show", "getAccount")]),
            id="show-to-list",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "listPets"), _op("show", "getPet"), _op("show", "getAccount")]),
            _group("main", [_op("list", "listPets"), _op("show", "getPet"), _op("show", "getAccount")]),
            id="show-keeps-existing-list",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("show", "getAccount")]),
            _group("main", [_op("show", "getAccount")]),
            id="single-show",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("show", "getAccount"), _op("show", "getOrgAccounts")]),
            _group("main", [_op("show", "getAccount"), _op("show", "getOrgAccounts")]),
            id="show-tied-path-params",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("show", "missingShow"), _op("show", "getAccount")]),
            _group("main", [_op("show", "missingShow"), _op("show", "getAccount")]),
            id="show-unknown-operation",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group(
                "main",
                [
                    _group("accounts", [_op("show", "getAccount"), _op("show", "getAccounts")]),
                ],
            ),
            _group(
                "main",
                [
                    _group("accounts", [_op("list", "getAccounts"), _op("show", "getAccount")]),
                ],
            ),
            id="nested-show-to-list",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "getAccounts"), _op("list", "getAccount")]),
            _group("main", [_op("list", "getAccounts"), _op("show", "getAccount")]),
            id="list-to-show",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "listPets"), _op("list", "getPet"), _op("show", "getAccount")]),
            _group("main", [_op("list", "listPets"), _op("list", "getPet"), _op("show", "getAccount")]),
            id="list-keeps-existing-show",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "getAccounts")]),
            _group("main", [_op("list", "getAccounts")]),
            id="single-list",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "getAccount"), _op("list", "getOrgAccounts")]),
            _group("main", [_op("list", "getAccount"), _op("list", "getOrgAccounts")]),
            id="list-tied-path-params",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group("main", [_op("list", "missingList"), _op("list", "getAccount")]),
            _group("main", [_op("list", "missingList"), _op("list", "getAccount")]),
            id="list-unknown-operation",
        ),
        pytest.param(
            SHOW_LIST_OAS,
            _group(
                "main",
                [
                    _group("accounts", [_op("list", "getAccount"), _op("list", "getAccounts")]),
                ],
            ),
            _group(
                "main",
                [
                    _group("accounts", [_op("list", "getAccounts"), _op("show", "getAccount")]),
                ],
            ),
            id="nested-list-to-show",
        ),
        pytest.param(
            DELETE_OAS,
            _group("main", [_op("delete", "deleteItem"), _op("delete", "deleteBulkItems")]),
            _group("main", [_op("delete", "deleteItem"), _op("delete-bulk", "deleteBulkItems")]),
            id="delete-bulk",
        ),
        pytest.param(
            DELETE_OAS,
            _group("main", [_op("delete", "deleteWidget"), _op("delete", "deleteManyWidgets")]),
            _group("main", [_op("delete", "deleteWidget"), _op("delete-many", "deleteManyWidgets")]),
            id="delete-many",
        ),
        pytest.param(
            DELETE_OAS,
            _group("main", [_op("delete", "deleteGadget"), _op("delete", "deleteGadgets")]),
            _group("main", [_op("delete", "deleteGadget"), _op("delete", "deleteGadgets")]),
            id="delete-no-suffix",
        ),
        pytest.param(
            DELETE_OAS,
            _group("main", [_op("delete", "deleteBulkItems")]),
            _group("main", [_op("delete", "deleteBulkItems")]),
            id="single-delete-bulk",
        ),
        pytest.param(
            DELETE_OAS,
            _group("main", [_op("delete", "deleteItem"), _op("delete", "DeleteBulkTools")]),
            _group("main", [_op("delete", "deleteItem"), _op("delete-bulk", "DeleteBulkTools")]),
            id="delete-bulk-case",
        ),
        pytest.param(
            {},
            _group("main", [_op("delete", "deleteItem"), _op("delete", "deleteOneItem")]),
            _group("main", [_op("delete", "deleteItem"), _op("delete-one", "deleteOneItem")]),
            id="delete-one",
        ),
        pytest.param(
            {},
            _group("main", [_op("delete", "deleteItem"), _op("delete", "deleteAllItems")]),
            _group("main", [_op("delete", "deleteItem"), _op("delete-all", "deleteAllItems")]),
            id="delete-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("create", "createBulkItems")]),
            _group("main", [_op("create", "createItem"), _op("create-bulk", "createBulkItems")]),
            id="create-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("create", "createManyItems")]),
            _group("main", [_op("create", "createItem"), _op("create-many", "createManyItems")]),
            id="create-many",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("create", "createOneItem")]),
            _group("main", [_op("create", "createItem"), _op("create-one", "createOneItem")]),
            id="create-one",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("create", "createAllItems")]),
            _group("main", [_op("create", "createItem"), _op("create-all", "createAllItems")]),
            id="create-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createAllowance"), _op("create", "createAllowanceOne")]),
            _group("main", [_op("create", "createAllowance"), _op("create-one", "createAllowanceOne")]),
            id="create-allowance-one",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("create", "createItems")]),
            _group("main", [_op("create", "createItem"), _op("create", "createItems")]),
            id="create-no-suffix",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createBulkItems")]),
            _group("main", [_op("create", "createBulkItems")]),
            id="single-create-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateItem"), _op("update", "updateBulkItems")]),
            _group("main", [_op("update", "updateItem"), _op("update-bulk", "updateBulkItems")]),
            id="update-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateItem"), _op("update", "updateManyItems")]),
            _group("main", [_op("update", "updateItem"), _op("update-many", "updateManyItems")]),
            id="update-many",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateItem"), _op("update", "updateOneItem")]),
            _group("main", [_op("update", "updateItem"), _op("update-one", "updateOneItem")]),
            id="update-one",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateItem"), _op("update", "updateAllItems")]),
            _group("main", [_op("update", "updateItem"), _op("update-all", "updateAllItems")]),
            id="update-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateItem"), _op("update", "updateItems")]),
            _group("main", [_op("update", "updateItem"), _op("update", "updateItems")]),
            id="update-no-suffix",
        ),
        pytest.param(
            {},
            _group("main", [_op("update", "updateBulkItems")]),
            _group("main", [_op("update", "updateBulkItems")]),
            id="single-update-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setItem"), _op("set", "setBulkItems")]),
            _group("main", [_op("set", "setItem"), _op("set-bulk", "setBulkItems")]),
            id="set-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setItem"), _op("set", "setManyItems")]),
            _group("main", [_op("set", "setItem"), _op("set-many", "setManyItems")]),
            id="set-many",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setItem"), _op("set", "setOneItem")]),
            _group("main", [_op("set", "setItem"), _op("set-one", "setOneItem")]),
            id="set-one",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setItem"), _op("set", "setAllItems")]),
            _group("main", [_op("set", "setItem"), _op("set-all", "setAllItems")]),
            id="set-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setItem"), _op("set", "setItems")]),
            _group("main", [_op("set", "setItem"), _op("set", "setItems")]),
            id="set-no-suffix",
        ),
        pytest.param(
            {},
            _group("main", [_op("set", "setBulkItems")]),
            _group("main", [_op("set", "setBulkItems")]),
            id="single-set-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("list", "listItems"), _op("list", "listAllItems")]),
            _group("main", [_op("list", "listItems"), _op("list-all", "listAllItems")]),
            id="list-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("show", "getItem"), _op("show", "getAllItems")]),
            _group("main", [_op("show", "getItem"), _op("show-all", "getAllItems")]),
            id="show-all",
        ),
        pytest.param(
            {},
            _group("main", [_op("list", "listItems"), _op("list", "listBulkItems")]),
            _group("main", [_op("list", "listItems"), _op("list-bulk", "listBulkItems")]),
            id="list-bulk",
        ),
        pytest.param(
            {},
            _group("main", [_op("show", "getItem"), _op("show", "getManyItems")]),
            _group("main", [_op("show", "getItem"), _op("show-many", "getManyItems")]),
            id="show-many",
        ),
        pytest.param(
            {},
            _group("main", [_op("create", "createItem"), _op("show", "getItem")]),
            _group("main", [_op("create", "createItem"), _op("show", "getItem")]),
            id="unchanged",
        ),
    ],
)
def test_deduplicate(oas: dict[str, Any], node: LayoutNode, expected: LayoutNode) -> None:
    uut = LayoutGenerator(oas)
    result = uut.deduplicate(node)
    assert expected.as_dict() == result.as_dict()


def test_generate_deduplicates_show_and_delete():
    oas = {
        PATHS: {
            "/accounts": {
                "get": {OP_ID: "getAccounts"},
                "delete": {OP_ID: "deleteManyAccounts"},
            },
            "/accounts/{accountId}": {
                "get": {OP_ID: "getAccount"},
                "delete": {OP_ID: "deleteAccount"},
            },
        },
    }
    node = LayoutGenerator(oas).generate()
    accounts = node.find("accounts")
    assert [(op.command, op.identifier) for op in accounts.operations()] == [
        ("delete", "deleteAccount"),
        ("delete-many", "deleteManyAccounts"),
        ("list", "getAccounts"),
        ("show", "getAccount"),
    ]


def test_generate_deduplicates_create_update_and_set():
    oas = {
        PATHS: {
            "/accounts": {
                "post": {OP_ID: "createAllAccounts"},
                "patch": {OP_ID: "updateAllAccounts"},
                "put": {OP_ID: "setAllAccounts"},
            },
            "/accounts/{accountId}": {
                "post": {OP_ID: "createAccount"},
                "patch": {OP_ID: "updateAccount"},
                "put": {OP_ID: "setAccount"},
            },
        },
    }
    node = LayoutGenerator(oas).generate()
    accounts = node.find("accounts")
    assert [(op.command, op.identifier) for op in accounts.operations()] == [
        ("create", "createAccount"),
        ("create-all", "createAllAccounts"),
        ("set", "setAccount"),
        ("set-all", "setAllAccounts"),
        ("update", "updateAccount"),
        ("update-all", "updateAllAccounts"),
    ]


def test_generate_deduplicates_list_and_show_suffixes():
    oas = {
        PATHS: {
            "/accounts/{accountId}": {
                "get": {OP_ID: "listAccounts"},
            },
            "/accounts/{accountName}": {
                "get": {OP_ID: "listAllAccounts"},
            },
            "/owners/{ownerId}": {
                "get": {OP_ID: "getOwner"},
            },
            "/owners/{ownerName}": {
                "get": {OP_ID: "getAllOwners"},
            },
        },
    }
    node = LayoutGenerator(oas).generate()
    accounts = node.find("accounts")
    assert [(op.command, op.identifier) for op in accounts.operations()] == [
        ("list", "listAccounts"),
        ("list-all", "listAllAccounts"),
    ]
    owners = node.find("owners")
    assert [(op.command, op.identifier) for op in owners.operations()] == [
        ("show", "getOwner"),
        ("show-all", "getAllOwners"),
    ]


def test_generate_deduplicates_list():
    oas = {
        PATHS: {
            "/accounts": {
                "get": {OP_ID: "listAccounts"},
            },
            "/accounts/{accountId}": {
                "get": {OP_ID: "listAccount"},
            },
        },
    }
    node = LayoutGenerator(oas).generate()
    accounts = node.find("accounts")
    assert [(op.command, op.identifier) for op in accounts.operations()] == [
        ("list", "listAccounts"),
        ("show", "listAccount"),
    ]


def test_generate_pets(caplog: pytest.LogCaptureFixture):
    oas = open_oas(asset_filename("pet.yaml"))

    uut = LayoutGenerator(oas, prefixes="/pets")
    uut.info_duration = timedelta(seconds=-1)
    uut.info_count = 1
    with caplog.at_level(logging.INFO, logger="oas.layout.layout_generator"):
        node = uut.generate()
    assert [] == node.subcommands()
    ops = node.operations()
    assert 3 == len(ops)
    assert {"list", "create", "show"} == {o.command for o in ops}
    assert {"listPets", "createPets", "showPetById"} == {o.identifier for o in ops}

    messages = [record.message for record in caplog.records]
    duration_logs = [message for message in messages if message.startswith("Processing ")]
    count_logs = [message for message in messages if message.startswith("Processed ")]
    assert count_logs == [
        "Processed 1 operations",
        "Processed 2 operations",
        "Processed 3 operations",
    ]
    assert [message.split(" took ", 1)[0] for message in duration_logs] == [
        "Processing listPets",
        "Processing createPets",
        "Processing showPetById",
    ]
    for message in duration_logs:
        assert message.endswith("seconds (more than suggested -1.0 seconds)")


def test_generate_cloudtruth():
    oas = open_oas(asset_filename("ct.yaml"))

    uut = LayoutGenerator(oas, prefixes="/api/v1")
    node = uut.generate()

    assert 'CloudTruth centralizes your configuration parameters' in node.description

    # no direct operations -- all in sub-commands
    feature_node = LayoutNode(command='features', identifier='features_retrieve')
    import_node = LayoutNode(command='import', identifier='import_create')
    assert [feature_node, import_node] == node.operations()

    subcmds = node.subcommands()
    assert 15 == len(subcmds)

    # a couple spot checks
    current_user = node.find("users", "current")
    assert [] == current_user.subcommands()
    assert [] == current_user.operations()
    assert "current" == current_user.command
    assert "users_current_retrieve" == current_user.identifier

    key_list = node.find("integrations", "azure", "key-vault", "list")
    assert "list" == key_list.command
    assert "integrations_azure_key_vault_list" == key_list.identifier


def test_generate_ignores_non_http_methods():
    oas = {
        PATHS: {
            "/pets": {
                SUM: "Pets collection",
                DESC: "All pets",
                REFS: "#/components/pathItems/Pets",
                SERVERS: [{URL: "https://pets.example"}],
                PARAMS: [{NAME: "limit", IN: "query"}],
                "x-internal": {OP_ID: "skipExtension"},
                "additionalOperations": {"LINK": {OP_ID: "linkPets"}},
                "get": {OP_ID: "listPets", SUM: "List pets"},
                "QUERY": {OP_ID: "queryPets"},
                "delete": {},
            },
        },
    }
    node = LayoutGenerator(oas).generate()

    def identifiers(current: LayoutNode) -> set[str]:
        found = {op.identifier for op in current.operations()}
        for child in current.subcommands():
            found.update(identifiers(child))
        return found

    assert identifiers(node) == {"listPets", "queryPets", "deletePets"}


def _operation_identifiers(node: LayoutNode) -> set[str]:
    found = {op.identifier for op in node.operations()}
    for child in node.subcommands():
        found.update(_operation_identifiers(child))
    return found


def test_generate_include_deprecated(caplog: pytest.LogCaptureFixture):
    oas = {
        PATHS: {
            "/pets": {
                "get": {OP_ID: "listPets"},
                "delete": {OP_ID: "deletePets", DEPRECATED: True},
            },
            "/legacy": {
                "get": {OP_ID: "getLegacy", DEPRECATED: True},
                "post": {OP_ID: "createLegacy", X_DEPRECATED: "1.2.3"},
            },
            "/owners": {
                "get": {OP_ID: "listOwners", DEPRECATED: False},
                "delete": {OP_ID: "deleteOwners", X_DEPRECATED: ""},
            },
        },
    }

    uut = LayoutGenerator(oas, config=LayoutConfig(include_deprecated=False))
    uut.info_count = 1
    with caplog.at_level(logging.DEBUG, logger="oas.layout.layout_generator"):
        node = uut.generate()

    assert _operation_identifiers(node) == {"listPets", "listOwners", "deleteOwners"}
    assert node.find("legacy") is None

    messages = [record.message for record in caplog.records]
    assert "Skipping deprecated operation deletePets" in messages
    assert "Skipping deprecated operation getLegacy" in messages
    assert "Skipping deprecated operation createLegacy" in messages
    assert "Skipped 3 deprecated operations" in messages

    included = LayoutGenerator(oas, include_deprecated=True).generate()
    assert _operation_identifiers(included) == {
        "listPets",
        "deletePets",
        "getLegacy",
        "createLegacy",
        "listOwners",
        "deleteOwners",
    }


def test_generate_misc():
    oas = open_oas(asset_filename("misc3.yaml"))

    uut = LayoutGenerator(oas)
    node = uut.generate(description="this is it")

    assert node.description == "this is it"
    assert [] == node.operations()

    sub_cmds = node.subcommands()
    assert 3 == len(sub_cmds)

    pets = node.find("pets")
    pet_cmds = pets.operations()
    assert 2 == len(pet_cmds)
    assert {"show", "delete"} == {cmd.command for cmd in pet_cmds}

    owners = node.find("owners")
    assert [(op.command, op.identifier) for op in owners.operations()] == [
        ("create", "createOwner"),
        ("delete", "deleteOwners"),
        ("list", "listOwners"),
        ("show", "getOwnersOwnerId"),
    ]

    # generated ids are written back so later steps can read operationId
    paths = oas[PATHS]
    assert paths["/owners/"]["delete"][OP_ID] == "deleteOwners"
    assert paths["/owners/{ownerId}"]["get"][OP_ID] == "getOwnersOwnerId"


def test_generate_node_file():
    oas = open_oas(asset_filename("pet.yaml"))
    tempdir = TemporaryDirectory()
    file = Path(tempdir.name) / "layout.yaml"
    generator = LayoutGenerator(oas)
    node = generator.generate()

    assert "CLI to manage your application" == node.description

    write_layout(file.as_posix(), node)

    text = file.read_text(encoding="utf-8", errors="ignore")
    expected = '''\
main:
    description: CLI to manage your application
    operations:
    -   name: pets
        subcommandId: pets
pets:
    description: Manage pets
    operations:
    -   name: create
        operationId: createPets
    -   name: list
        operationId: listPets
    -   name: show
        operationId: showPetById
'''
    assert expected in text

    write_layout(file.as_posix(), node, 2)

    text = file.read_text(encoding="utf-8", errors="ignore")
    expected = '''\
main:
  description: CLI to manage your application
  operations:
  - name: pets
    subcommandId: pets
pets:
  description: Manage pets
  operations:
  - name: create
    operationId: createPets
  - name: list
    operationId: listPets
  - name: show
    operationId: showPetById
'''
    assert expected in text


@pytest.mark.parametrize(
    ["gen_args", "expected"],
    [
        pytest.param({}, None, id="none"),
        pytest.param({PAGE_SIZE: "limit"}, PaginationNames(page_size="limit"), id="simple"),
        pytest.param({ITEM_START: ["limit"]}, PaginationNames(item_start="limit"), id="single-list"),
        pytest.param(
            {PAGE_START: ["start", "foobar", "another"]},
            PaginationNames(page_start="foobar"),
            id="multi-list",
        ),
        pytest.param(
            {PAGE_START: "more", PAGE_SIZE: "limit"},
            PaginationNames(page_size="limit", page_start="more"),
            id="multi-params",
        ),
        pytest.param(
            {PAGE_START: "more", ITEM_START: "limit", PAGE_SIZE: "page-size"},
            PaginationNames(page_size="page-size", item_start="limit"),
            id="prefer-item-start",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", ITEM_PROP: "items", NEXT_PROP: ["ahead", "next-url"]},
            PaginationNames(page_size="limit", items_property="items", next_property="next-url"),
            id="props",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", NEXT_HEAD: ["next", "X-next", "x-next"]},
            PaginationNames(page_size="limit", next_header="x-next"),
            id="next-head",
        ),
        pytest.param(
            {PAGE_SIZE: "page-size", PAGE_START: ["foo", "bar"]},
            PaginationNames(page_size="page-size"),
            id="ref",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", ITEM_PROP: "page-size"},
            PaginationNames(page_size="limit"),
            id="items-non-array",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", ITEM_PROP: ["next-url", "items"]},
            PaginationNames(page_size="limit", items_property="items"),
            id="skip-non-array",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", ITEM_PROP: "missing", NEXT_PROP: "absent"},
            PaginationNames(page_size="limit"),
            id="props-unmatched",
        ),
        pytest.param(
            {PAGE_SIZE: "limit", NEXT_HEAD: "X-missing"},
            PaginationNames(page_size="limit"),
            id="next-head-unmatched",
        ),
        pytest.param(
            {ITEM_PROP: "items", NEXT_PROP: ["ahead", "next-url"]},
            None,
            id="props-without-query",
        ),
        pytest.param(
            {NEXT_HEAD: ["next", "X-next", "x-next"]},
            None,
            id="next-head-without-query",
        ),
        pytest.param(
            {PAGE_SIZE: "absent", ITEM_PROP: "items", NEXT_HEAD: "x-next"},
            None,
            id="body-header-without-matching-query",
        ),
    ]
)
def test_get_pagination(gen_args: dict[str, Any], expected: PaginationNames | None) -> None:
    oas = open_oas(asset_filename("misc3.yaml"))
    path = "/pets/{numFeet}/{species}/{neutered}/{birthday}"
    op_data = oas.get(PATHS).get(path).get("get")

    uut = LayoutGenerator(oas, **gen_args)
    assert expected == uut.get_pagination(op_data)


@pytest.mark.parametrize(
    ["properties", "path", "expected"],
    [
        pytest.param({}, "", None, id="no-key"),
        pytest.param({}, "foo", None, id="empty"),
        pytest.param({"foo": {}}, "foo", None, id="no-props"),
        pytest.param({"foo": {TYPE: "string", PROPS: {}}}, "foo", "string", id="simple"),
        pytest.param({"foo": {PROPS: {"bar": {TYPE: "number"}}}}, "foo.bar", "number", id="nested-simple"),
        pytest.param({"foo": {PROPS: {"bar": {TYPE: "number"}}}}, "foo.baz", None, id="nested-missing"),
        pytest.param({"foo": {PROPS: [{"bar": {TYPE: "number"}}]}}, "foo.bar", None, id="non-dict"),
    ],
)
def test_get_property_type(properties: dict[str, Any], path: str, expected: str | None) -> None:
    assert expected == _get_property_type(properties, path)

def test_get_pagination_nested_next_property():
    oas = {
        COMPONENTS: {
            SCHEMAS: {
                "PageLinks": {
                    TYPE: "object",
                    PROPS: {
                        "next": {TYPE: "string"},
                        "prev": {TYPE: "string"},
                    },
                },
            },
        },
    }
    op_data = {
        PARAMS: [{NAME: "limit", IN: "query"}],
        RESPONSES: {
            "200": {
                CONTENT: {
                    "application/json": {
                        SCHEMA: {
                            TYPE: "object",
                            PROPS: {
                                "items": {TYPE: "array", ITEMS: {TYPE: "object"}},
                                "links": {REFS: "#/components/schemas/PageLinks"},
                            },
                        },
                    },
                },
            },
        },
    }
    uut = LayoutGenerator(
        oas,
        page_size_params="limit",
        items_properties="items",
        next_properties=["next", "links.next"],
    )
    expected = PaginationNames(page_size="limit", items_property="items", next_property="links.next")
    assert expected == uut.get_pagination(op_data)

    preferred = LayoutGenerator(oas, page_size_params="limit", next_properties=["links.prev", "links.next"])
    assert PaginationNames(page_size="limit", next_property="links.prev") == preferred.get_pagination(op_data)

    body_only = LayoutGenerator(oas, items_properties="items", next_properties=["next", "links.next"])
    assert body_only.get_pagination(op_data) is None


def test_get_pagination_response_headers():
    uut = LayoutGenerator({}, page_size_params="limit", next_headers=["X-Next", "Link"])
    op_data = {
        PARAMS: [{NAME: "limit", IN: "query"}],
        RESPONSES: {
            "404": {HEADERS: {"X-Next": {SCHEMA: {TYPE: "string"}}}},
            "201": {DESC: "created"},
            "200": {HEADERS: {"Link": {SCHEMA: {TYPE: "string"}}}},
        },
    }
    expected = PaginationNames(page_size="limit", next_header="Link")
    assert expected == uut.get_pagination(op_data)

    no_headers = {
        PARAMS: [{NAME: "limit", IN: "query"}],
        RESPONSES: {
            "500": {DESC: "error"},
            "200": {DESC: "ok"},
        },
    }
    assert PaginationNames(page_size="limit") == uut.get_pagination(no_headers)


def test_get_summary_fields_non_dict_properties():
    op_data = {
        RESPONSES: {
            "200": {
                CONTENT: {
                    "application/json": {
                        SCHEMA: {
                            TYPE: "object",
                            PROPS: ["id", "name"],
                        },
                    },
                },
            },
        },
    }
    uut = LayoutGenerator({}, summary_fields=["id", "name"])
    assert [] == uut.get_summary_fields(op_data, PaginationNames(page_size="limit"))


def test_get_summary_fields_top_level_object():
    oas = open_oas(asset_filename("pet.yaml"))
    show = oas.get(PATHS).get("/pets/{petId}").get("get")
    listed = oas.get(PATHS).get("/pets").get("get")
    uut = LayoutGenerator(oas, summary_fields=["tag", "missing", "id"])

    assert ["tag", "id"] == uut.get_summary_fields(show, None)
    assert ["tag", "id"] == uut.get_summary_fields(show, PaginationNames(page_size="limit"))
    # an array response has no top-level object properties
    assert [] == uut.get_summary_fields(listed, None)
    assert [] == uut.get_summary_fields(listed, PaginationNames(page_size="limit"))

    unset = LayoutGenerator(oas)
    assert [] == unset.get_summary_fields(show, None)

    missing = LayoutGenerator(oas, summary_fields="not-there")
    assert [] == missing.get_summary_fields(show, None)


def test_get_summary_fields_items_property():
    oas = open_oas(asset_filename("misc3.yaml"))
    path = "/pets/{numFeet}/{species}/{neutered}/{birthday}"
    op_data = oas.get(PATHS).get(path).get("get")
    uut = LayoutGenerator(oas, summary_fields=["name", "absent", "id"])
    pagination = PaginationNames(page_size="limit", items_property="items")

    assert ["name", "id"] == uut.get_summary_fields(op_data, pagination)
    assert [] == uut.get_summary_fields(op_data, PaginationNames(page_size="limit"))
    assert [] == uut.get_summary_fields(op_data, PaginationNames(items_property="missing"))

    wrapper = LayoutGenerator(oas, summary_fields=["items", "next-url"])
    assert ["items", "next-url"] == wrapper.get_summary_fields(op_data, None)
    assert [] == wrapper.get_summary_fields(op_data, pagination)


def test_get_summary_fields_nested_items_property():
    oas = {
        COMPONENTS: {
            SCHEMAS: {
                "Pet": {
                    TYPE: "object",
                    PROPS: {
                        "id": {TYPE: "integer"},
                        "name": {TYPE: "string"},
                    },
                },
            },
        },
    }
    op_data = {
        RESPONSES: {
            "200": {
                CONTENT: {
                    "application/json": {
                        SCHEMA: {
                            TYPE: "object",
                            PROPS: {
                                "page": {
                                    TYPE: "object",
                                    PROPS: {
                                        "data": {
                                            TYPE: "array",
                                            ITEMS: {REFS: "#/components/schemas/Pet"},
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }
    uut = LayoutGenerator(oas, summary_fields=["name", "missing", "id"])
    assert ["name", "id"] == uut.get_summary_fields(op_data, PaginationNames(items_property="page.data"))
    assert [] == uut.get_summary_fields(op_data, None)


def test_get_summary_fields_allof_body():
    oas = open_oas(asset_filename("misc2.yaml"))
    op_data = map_operations(oas.get(PATHS, {})).get("getComposed")
    uut = LayoutGenerator(oas, summary_fields=["id", "name", "extra"])
    assert ["extra"] == uut.get_summary_fields(op_data, None)
    pagination = PaginationNames(page_size="limit", items_property="data")
    assert ["id", "name"] == uut.get_summary_fields(op_data, pagination)


def test_generate_summary_fields():
    oas = open_oas(asset_filename("pet.yaml"))
    uut = LayoutGenerator(oas, page_size_params="limit", summary_fields=["id", "absent", "name"])
    node = uut.generate()

    listed = node.find("pets", "list")
    assert [] == listed.summary_fields
    assert listed.pagination == PaginationNames(page_size="limit")
    assert ["id", "name"] == node.find("pets", "show").summary_fields
    assert [] == node.find("pets", "create").summary_fields


def test_get_pagination_allof_body():
    oas = open_oas(asset_filename("misc2.yaml"))
    op = map_operations(oas.get(PATHS, {})).get("getComposed")
    uut = LayoutGenerator(oas, page_size_params="limit", page_start_params="page", items_properties="data")
    expected = PaginationNames(page_size="limit", page_start="page", items_property="data")
    assert expected == uut.get_pagination(op)

    body_only = LayoutGenerator(oas, items_properties="data")
    assert body_only.get_pagination(op) is None
