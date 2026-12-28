from typing import Any

import pytest

from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.layout.pagination import _record
from openapi_spec_tools.layout.pagination import infer_pagination
from openapi_spec_tools.layout.types import PaginationField
from openapi_spec_tools.layout.types import PaginationSource
from tests.constants import COMPONENTS
from tests.constants import CONTENT
from tests.constants import IN
from tests.constants import ITEMS
from tests.constants import NAME
from tests.constants import OP_ID
from tests.constants import PARAMS
from tests.constants import PATHS
from tests.constants import PROPS
from tests.constants import REFS
from tests.constants import RESPONSES
from tests.constants import SCHEMA
from tests.constants import SCHEMAS
from tests.constants import TYPE
from tests.helpers import asset_filename


def _query(name: str, schema_type: str | list[str] | None = "integer") -> dict[str, Any]:
    param: dict[str, Any] = {NAME: name, IN: "query"}
    if schema_type is not None:
        param[SCHEMA] = {TYPE: schema_type}
    return param


def _ok(schema: dict[str, Any], content_type: str = "application/json") -> dict[str, Any]:
    return {RESPONSES: {"200": {CONTENT: {content_type: {SCHEMA: schema}}}}}


def _list_schema(**properties: dict[str, Any]) -> dict[str, Any]:
    return {TYPE: "object", PROPS: properties}


def _source(name: str, *operation_ids: str) -> PaginationSource:
    return PaginationSource(name=name, operation_ids=list(operation_ids))


CT_LIST_OPS = (
    "audit_list",
    "environments_list",
    "environments_pushes_list",
    "environments_tags_list",
    "grants_list",
    "memberships_list",
    "users_list",
)


def test_record_skips_duplicate_operation() -> None:
    hits: dict[str, list[str]] = {}
    _record(hits, "limit", "listPets")
    _record(hits, "limit", "listPets")
    _record(hits, "limit", "listOwners")
    assert hits == {"limit": ["listPets", "listOwners"]}


def test_infer_pagination_empty() -> None:
    assert {} == infer_pagination({})
    assert {} == infer_pagination({PATHS: {}})
    assert {} == infer_pagination({PATHS: {"/pets": {"get": {OP_ID: "listPets"}}}})


def test_infer_pagination_query_and_body() -> None:
    oas = {
        PATHS: {
            "/pets": {
                "get": {
                    OP_ID: "listPets",
                    PARAMS: [_query("limit"), _query("offset"), _query("page")],
                    **_ok(
                        _list_schema(
                            results={TYPE: "array", ITEMS: {TYPE: "object"}},
                            next={TYPE: "string"},
                        )
                    ),
                },
            },
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.PAGE_SIZE: [_source("limit", "listPets")],
        PaginationField.PAGE_START: [_source("page", "listPets")],
        PaginationField.ITEM_START: [_source("offset", "listPets")],
        PaginationField.ITEM_PROP: [_source("results", "listPets")],
        PaginationField.NEXT_PROP: [_source("next", "listPets")],
    }


def test_infer_pagination_keeps_frequent_name_first() -> None:
    oas = {
        PATHS: {
            "/a": {"get": {OP_ID: "listA", PARAMS: [_query("page_size")]}},
            "/b": {"get": {OP_ID: "listB", PARAMS: [_query("limit")]}},
            "/c": {"get": {OP_ID: "listC", PARAMS: [_query("limit")]}},
            "/d": {"get": {OP_ID: "listD", PARAMS: [_query("startAt")]}},
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.PAGE_SIZE: [_source("limit", "listB", "listC"), _source("page_size", "listA")],
        PaginationField.ITEM_START: [_source("startAt", "listD")],
    }


def test_infer_pagination_tie_keeps_candidate_order() -> None:
    oas = {
        PATHS: {
            "/a": {"get": {OP_ID: "listA", PARAMS: [_query("page_size")]}},
            "/b": {"get": {OP_ID: "listB", PARAMS: [_query("limit")]}},
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.PAGE_SIZE: [_source("limit", "listB"), _source("page_size", "listA")],
    }


def test_infer_pagination_keeps_multiple_item_properties() -> None:
    oas = {
        PATHS: {
            "/groups": {
                "get": {
                    OP_ID: "listGroups",
                    **_ok(_list_schema(values={TYPE: "array", ITEMS: {TYPE: "object"}})),
                },
            },
            "/users": {
                "get": {
                    OP_ID: "listUsers",
                    **_ok(_list_schema(values={TYPE: "array", ITEMS: {TYPE: "object"}})),
                },
            },
            "/audit": {
                "get": {
                    OP_ID: "listAudit",
                    **_ok(_list_schema(entries={TYPE: "array", ITEMS: {TYPE: "object"}})),
                },
            },
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.ITEM_PROP: [
            _source("values", "listGroups", "listUsers"),
            _source("entries", "listAudit"),
        ],
    }


def test_infer_pagination_skips_wrong_types_and_locations() -> None:
    oas = {
        PATHS: {
            "/pets": {
                PARAMS: [
                    {NAME: "limit", IN: "path", SCHEMA: {TYPE: "integer"}},
                    "skip-me",
                    {NAME: "offset", IN: "header", SCHEMA: {TYPE: "integer"}},
                    _query("limit"),
                ],
                "get": {
                    OP_ID: "listPets",
                    PARAMS: [
                        _query("limit"),
                        {NAME: "page_size", IN: "query", REFS: 12},
                        _query("cursor", "integer"),
                        _query("page", None),
                        {NAME: "offset", IN: "query", SCHEMA: {TYPE: "string"}},
                        {NAME: "start", IN: "query", SCHEMA: {TYPE: 1}},
                        {NAME: "skip", IN: "query", TYPE: ["integer", "null"]},
                        {IN: "query", SCHEMA: {TYPE: ["integer", '"null"']}},
                    ],
                    **_ok(
                        _list_schema(
                            results={TYPE: "object"},
                            data={TYPE: ["array", "null"], ITEMS: {TYPE: "string"}},
                        )
                    ),
                },
            },
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.PAGE_SIZE: [_source("limit", "listPets"), _source("page_size", "listPets")],
        PaginationField.PAGE_START: [_source("page", "listPets")],
        PaginationField.ITEM_START: [_source("skip", "listPets"), _source("start", "listPets")],
        PaginationField.ITEM_PROP: [_source("data", "listPets")],
    }


def test_infer_pagination_resolves_refs_and_nested_next() -> None:
    oas = {
        COMPONENTS: {
            "parameters": {
                "PageSize": {NAME: "page-size", IN: "query", SCHEMA: {TYPE: "integer"}},
                "Broken": "nope",
            },
            SCHEMAS: {
                "Page": {
                    TYPE: "object",
                    PROPS: {
                        "items": {TYPE: "array", ITEMS: {TYPE: "object"}},
                        "links": {TYPE: "object", PROPS: {"next": {TYPE: "string"}}},
                    },
                },
            },
        },
        PATHS: {
            "/pets": {
                PARAMS: [{REFS: "#/components/parameters/PageSize"}],
                "get": {
                    OP_ID: "listPets",
                    PARAMS: [
                        {REFS: "#/components/parameters/Missing"},
                        {REFS: "#/components/parameters/Broken/Deep"},
                        {REFS: "#/not/a/parameter"},
                        {NAME: "after", IN: "query", SCHEMA: {TYPE: "string"}},
                    ],
                    **_ok({REFS: "#/components/schemas/Page"}),
                },
            },
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.PAGE_SIZE: [_source("page-size", "listPets")],
        PaginationField.ITEM_START: [_source("after", "listPets")],
        PaginationField.ITEM_PROP: [_source("items", "listPets")],
        PaginationField.NEXT_PROP: [_source("links.next", "listPets")],
    }


def test_infer_pagination_response_edge_cases() -> None:
    oas = {
        COMPONENTS: "nope",
        PATHS: {
            "/skip": {
                "get": {
                    OP_ID: "skipTypes",
                    RESPONSES: "bad",
                },
            },
            "/plain": {
                "get": {
                    OP_ID: "plain",
                    RESPONSES: {
                        "200": "bad",
                        "201": {CONTENT: "bad"},
                        "202": {CONTENT: {"text/plain": {SCHEMA: {TYPE: "object"}}}},
                        "203": {CONTENT: {"application/json": {}}},
                        "204": {CONTENT: {"application/json": {SCHEMA: "bad"}}},
                        "205": {
                            CONTENT: {
                                "application/json": {
                                    SCHEMA: {TYPE: "object", PROPS: ["items"]},
                                },
                            },
                        },
                    },
                },
            },
            "/nested": {
                "get": {
                    OP_ID: "nested",
                    **_ok(
                        _list_schema(
                            links={TYPE: "object"},
                            meta={TYPE: "object", PROPS: {"next": {TYPE: "string"}}},
                            pagination="nope",
                        )
                    ),
                },
            },
        },
    }
    assert infer_pagination(oas) == {
        PaginationField.NEXT_PROP: [_source("meta.next", "nested")],
    }


@pytest.mark.parametrize(
    ["filename", "expected"],
    [
        pytest.param(
            "pet2.yaml",
            {PaginationField.PAGE_SIZE: [_source("limit", "listPets")]},
            id="pet2",
        ),
        pytest.param(
            "oas31.yaml",
            {
                PaginationField.PAGE_SIZE: [_source("limit", "serviceList")],
                PaginationField.ITEM_START: [_source("offset", "serviceList")],
            },
            id="oas31",
        ),
        pytest.param(
            "ct_trimmed.yaml",
            {
                PaginationField.PAGE_SIZE: [_source("page_size", *CT_LIST_OPS)],
                PaginationField.PAGE_START: [_source("page", *CT_LIST_OPS)],
                PaginationField.ITEM_PROP: [_source("results", *CT_LIST_OPS)],
                PaginationField.NEXT_PROP: [_source("next", *CT_LIST_OPS)],
            },
            id="cloudtruth",
        ),
        pytest.param(
            "misc2.yaml",
            {
                PaginationField.PAGE_SIZE: [_source("limit", "getComposed")],
                PaginationField.PAGE_START: [_source("page", "getComposed")],
                PaginationField.ITEM_PROP: [_source("data", "getComposed")],
                PaginationField.NEXT_PROP: [_source("links.next", "getComposed")],
            },
            id="misc2",
        ),
    ],
)
def test_infer_pagination_assets(
    filename: str,
    expected: dict[PaginationField, list[PaginationSource]],
) -> None:
    assert expected == infer_pagination(open_oas(asset_filename(filename)))


def test_infer_pagination_cloudtruth_page_size_operations() -> None:
    found = infer_pagination(open_oas(asset_filename("ct.yaml")))
    assert found[PaginationField.PAGE_SIZE][0].name == "page_size"
    assert 39 == len(found[PaginationField.PAGE_SIZE][0].operation_ids)
    assert "audit_list" in found[PaginationField.PAGE_SIZE][0].operation_ids
    assert "users_list" in found[PaginationField.PAGE_SIZE][0].operation_ids
