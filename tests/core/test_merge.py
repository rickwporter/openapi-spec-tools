import copy
import logging
from typing import Any

import pytest

from openapi_spec_tools.core.merge import merge_components
from openapi_spec_tools.core.merge import merge_info
from openapi_spec_tools.core.merge import merge_oas
from openapi_spec_tools.core.merge import merge_paths
from openapi_spec_tools.core.merge import merge_property_maps
from openapi_spec_tools.core.merge import merge_servers
from openapi_spec_tools.core.merge import merge_version
from openapi_spec_tools.core.merge import update_servers
from openapi_spec_tools.core.properties import PropertyReference
from tests.constants import COMPONENTS
from tests.constants import DEF
from tests.constants import DESC
from tests.constants import IN
from tests.constants import INFO
from tests.constants import NAME
from tests.constants import OP_ID
from tests.constants import OPENAPI
from tests.constants import PARAMS
from tests.constants import PATHS
from tests.constants import PROPS
from tests.constants import REQUIRED
from tests.constants import RESPONSES
from tests.constants import SCHEMAS
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import TITLE
from tests.constants import TYPE
from tests.constants import URL


def _spec(
    openapi: str = "3.0.3",
    info: dict[str, Any] | None = None,
    servers: list[dict[str, Any]] | None = None,
    paths: dict[str, Any] | None = None,
    components: dict[str, Any] | None = None,
) -> dict[str, Any]:
    document = {
        OPENAPI: openapi,
        INFO: {TITLE: "API", "version": "1.0.0"} if info is None else info,
        PATHS: {} if paths is None else paths,
    }
    if servers is not None:
        document[SERVERS] = servers
    if components is not None:
        document[COMPONENTS] = components
    return document


def _op(
    operation_id: str,
    summary: str | None = None,
    description: str | None = None,
    servers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    operation: dict[str, Any] = {
        OP_ID: operation_id,
        RESPONSES: {"200": {DESC: "ok"}},
    }
    if summary is not None:
        operation[SUM] = summary
    if description is not None:
        operation[DESC] = description
    if servers is not None:
        operation[SERVERS] = servers
    return operation


def test_merge_version_chooses_latest_patch() -> None:
    version, errors = merge_version({
        "a.yaml": _spec(openapi="3.0.1"),
        "b.yaml": _spec(openapi="3.0.3"),
        "c.yaml": _spec(openapi="3.0.0"),
    })
    assert errors == []
    assert version == "3.0.3"


def test_merge_version_prefers_explicit_patch_when_equal() -> None:
    version, errors = merge_version({
        "a.yaml": _spec(openapi="3.0"),
        "b.yaml": _spec(openapi="3.0.0"),
    })
    assert errors == []
    assert version == "3.0.0"


@pytest.mark.parametrize(
    ["versions", "expected"],
    [
        pytest.param(
            {"a.yaml": "2.0", "b.yaml": "3.0.3"},
            ["OpenAPI versions must be the same major version: a.yaml is 2.0, b.yaml is 3.0.3"],
            id="major",
        ),
        pytest.param(
            {"a.yaml": "3.0.3", "b.yaml": "3.1.0"},
            ["OpenAPI versions must be the same minor version: a.yaml is 3.0.3, b.yaml is 3.1.0"],
            id="minor",
        ),
        pytest.param(
            {"a.yaml": "3.0.3", "b.yaml": "nope"},
            [f"b.yaml has an invalid {OPENAPI} version: 'nope'"],
            id="invalid",
        ),
        pytest.param(
            {"a.yaml": "3.0.x"},
            [f"a.yaml has an invalid {OPENAPI} version: '3.0.x'"],
            id="non-numeric",
        ),
        pytest.param(
            {"a.yaml": "3.0.1.2"},
            [f"a.yaml has an invalid {OPENAPI} version: '3.0.1.2'"],
            id="too-many-parts",
        ),
        pytest.param(
            {"a.yaml": None},
            [f"a.yaml has an invalid {OPENAPI} version: None"],
            id="missing",
        ),
    ],
)
def test_merge_version_errors(versions: dict[str, Any], expected: list[str]) -> None:
    version, errors = merge_version({name: _spec(openapi=version) for name, version in versions.items()})
    assert version == ""
    assert errors == expected


def test_merge_version_reports_each_invalid_document() -> None:
    version, errors = merge_version({
        "a.yaml": {OPENAPI: "nope"},
        "b.yaml": {},
    })
    assert version == ""
    assert errors == [
        f"a.yaml has an invalid {OPENAPI} version: 'nope'",
        f"b.yaml has an invalid {OPENAPI} version: None",
    ]


def test_merge_version_requires_documents() -> None:
    version, errors = merge_version({})
    assert version == ""
    assert errors == ["No OpenAPI documents to merge"]


def test_merge_info_keeps_shared_values() -> None:
    info, errors = merge_info({
        "a.yaml": _spec(info={
            TITLE: "Pets",
            "version": "1.0.0",
            DESC: "A",
            "contact": {NAME: "Ada", "email": "ada@example.com"},
        }),
        "b.yaml": _spec(info={
            TITLE: "Pets",
            "version": "2.0.0",
            DESC: "B",
            "contact": {NAME: "Grace", "email": "ada@example.com"},
        }),
    })
    assert errors == []
    assert info == {TITLE: "Pets", "contact": {"email": "ada@example.com"}}


def test_merge_info_warns_when_nothing_is_shared(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="oas.core.merge"):
        info, errors = merge_info({
            "a.yaml": _spec(info={TITLE: "A", "version": "1"}),
            "b.yaml": _spec(info={TITLE: "B", "version": "2"}),
        })
    assert errors == []
    assert info == {}
    assert f"No common elements in {INFO} across a.yaml, b.yaml" in caplog.text


def test_merge_info_partial_overlap_does_not_warn(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="oas.core.merge"):
        info, errors = merge_info({
            "a.yaml": _spec(info={TITLE: "Pets", "version": "1"}),
            "b.yaml": _spec(info={TITLE: "Pets", "version": "2"}),
        })
    assert errors == []
    assert info == {TITLE: "Pets"}
    assert caplog.records == []


def test_merge_info_requires_an_object() -> None:
    info, errors = merge_info({
        "a.yaml": _spec(info={TITLE: "Pets", "version": "1"}),
        "b.yaml": {INFO: ["not", "an", "object"]},
    })
    assert info == {}
    assert errors == [f"b.yaml {INFO} must be an object"]


def test_merge_info_skips_missing_and_empty_info(caplog: pytest.LogCaptureFixture) -> None:
    kept = {TITLE: "Pets", "version": "1"}
    with caplog.at_level(logging.WARNING, logger="oas.core.merge"):
        info, errors = merge_info({
            "a.yaml": {INFO: None},
            "b.yaml": {},
            "c.yaml": _spec(info={}),
            "d.yaml": _spec(info=kept),
        })
    assert errors == []
    assert info == kept
    assert caplog.records == []


def test_merge_info_warns_when_every_info_is_empty(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="oas.core.merge"):
        info, errors = merge_info({
            "a.yaml": {INFO: None},
            "b.yaml": _spec(info={}),
        })
    assert errors == []
    assert info == {}
    assert f"No common elements in {INFO} across a.yaml, b.yaml" in caplog.text


def test_merge_info_requires_documents() -> None:
    info, errors = merge_info({})
    assert info == {}
    assert errors == ["No OpenAPI documents to merge"]


def test_merge_servers_matches_url_and_keeps_first_source_order() -> None:
    first = {
        URL: "https://api.example/{env}",
        DESC: "A",
        "variables": {"env": {DEF: "prod"}},
    }
    servers = merge_servers({
        "a.yaml": _spec(servers=[
            {URL: "https://a.example", DESC: "A only"},
            first,
            {URL: "https://api.example/{env}", DESC: "duplicate"},
        ]),
        "b.yaml": _spec(servers=[{
            URL: "https://api.example/{env}",
            DESC: "B",
            "variables": {"env": {DEF: "dev"}},
        }]),
    })
    assert servers == [first]


def test_merge_servers_skips_malformed_entries() -> None:
    servers = merge_servers({
        "a.yaml": {SERVERS: ["nope", {URL: "https://api.example", DESC: "A"}]},
        "b.yaml": {SERVERS: [{URL: "https://api.example", DESC: "B"}]},
    })
    assert servers == [{URL: "https://api.example", DESC: "A"}]


def test_merge_servers_is_empty_when_no_url_is_shared() -> None:
    assert merge_servers({
        "a.yaml": _spec(servers=[{URL: "https://a.example"}]),
        "b.yaml": _spec(servers=[{URL: "https://b.example"}]),
    }) == []
    assert merge_servers({}) == []
    assert merge_servers({"a.yaml": {SERVERS: "nope"}}) == []


def test_update_servers_copies_default_onto_inherited_operations() -> None:
    sources = {
        "a.yaml": _spec(
            servers=[{URL: "https://a.example", DESC: "A"}, {URL: "https://a-backup.example"}],
            paths={
                "/pets": {
                    "get": _op("listPets"),
                    "post": _op("createPet", servers=[{URL: "https://write.example"}]),
                    PARAMS: [{NAME: "verbose", IN: "query"}],
                },
                "/other": {
                    SERVERS: [{URL: "https://other.example"}],
                    "get": _op("getOther"),
                },
                "/broken": "not-a-path",
            },
        ),
        "b.yaml": _spec(
            servers=[{URL: "https://b.example"}],
            paths={"/vets": {"get": _op("listVets")}},
        ),
        "c.yaml": _spec(paths={"/stores": {"get": _op("listStores")}}),
    }
    original = copy.deepcopy(sources)
    updated = update_servers(sources)

    assert sources == original
    pets = updated["a.yaml"][PATHS]["/pets"]
    assert pets["get"][SERVERS] == [{URL: "https://a.example", DESC: "A"}]
    assert pets["post"][SERVERS] == [{URL: "https://write.example"}]
    assert pets[PARAMS] == [{NAME: "verbose", IN: "query"}]
    assert SERVERS not in updated["a.yaml"][PATHS]["/other"]["get"]
    assert updated["a.yaml"][PATHS]["/other"][SERVERS] == [{URL: "https://other.example"}]
    assert updated["a.yaml"][PATHS]["/broken"] == "not-a-path"
    assert updated["b.yaml"][PATHS]["/vets"]["get"][SERVERS] == [{URL: "https://b.example"}]
    assert SERVERS not in updated["c.yaml"][PATHS]["/stores"]["get"]


def test_update_servers_leaves_non_list_paths() -> None:
    sources = {"a.yaml": {SERVERS: [{URL: "https://a.example"}], PATHS: ["not", "an", "object"]}}
    updated = update_servers(sources)
    assert updated["a.yaml"][PATHS] == ["not", "an", "object"]
    assert updated["a.yaml"][SERVERS] == [{URL: "https://a.example"}]


def test_merge_components_combines_unique_names_and_wording() -> None:
    pet = {
        TYPE: "object",
        REQUIRED: ["some-prop"],
        PROPS: {"some-prop": {TYPE: "string", DESC: "pet name"}},
    }
    components, errors = merge_components({
        "a.yaml": _spec(components={
            SCHEMAS: {"Pet": {**pet, DESC: "A pet"}, "Toy": {TYPE: "object"}},
        }),
        "b.yaml": _spec(components={
            SCHEMAS: {
                "Pet": {
                    TYPE: "object",
                    DESC: "B pet",
                    REQUIRED: ["some-prop"],
                    PROPS: {"some-prop": {TYPE: "string", DESC: "name"}},
                },
                "Vet": {TYPE: "object"},
            },
            "other-section": {"limit": {TYPE: "object", DESC: "Some limit", PROPS: {"a": {}}}},
        }),
    })
    assert errors == []
    assert components[SCHEMAS]["Pet"][DESC] == "A pet"
    assert components[SCHEMAS]["Pet"][PROPS]["some-prop"][DESC] == "pet name"
    assert set(components[SCHEMAS]) == {"Pet", "Toy", "Vet"}
    assert components["other-section"]["limit"][DESC] == "Some limit"


def test_merge_components_reports_conflicts() -> None:
    components, errors = merge_components({
        "a.yaml": _spec(components={SCHEMAS: {"Pet": {TYPE: "object"}}}),
        "b.yaml": _spec(components={SCHEMAS: {"Pet": {TYPE: "array"}}}),
        "c.yaml": _spec(components={SCHEMAS: {"Pet": {TYPE: "string"}}}),
    })
    assert components[SCHEMAS]["Pet"] == {TYPE: "object"}
    assert errors == [
        f"component {SCHEMAS} 'Pet' conflicts between a.yaml and b.yaml",
        f"component {SCHEMAS} 'Pet' conflicts between a.yaml and c.yaml",
    ]


def test_merge_components_requires_objects() -> None:
    _components, errors = merge_components({
        "a.yaml": {COMPONENTS: ["not", "an", "object"]},
        "b.yaml": {COMPONENTS: {SCHEMAS: ["Pet"]}},
    })
    assert f"a.yaml {COMPONENTS} must be an object" in errors
    assert f"b.yaml {COMPONENTS}.{SCHEMAS} must be an object" in errors


def test_merge_components_requires_documents() -> None:
    components, errors = merge_components({})
    assert components == {}
    assert errors == ["No OpenAPI documents to merge"]


def test_merge_paths_combines_unique_paths_and_wording() -> None:
    paths, errors = merge_paths({
        "a.yaml": _spec(paths={
            "/pets": {
                SUM: "Pets",
                "get": _op("listPets", description="A", summary="List"),
            },
        }),
        "b.yaml": _spec(paths={
            "/pets": {
                SUM: "Pet collection",
                DESC: "B",
                "get": _op("listPets", description="B", summary="List pets"),
            },
            "/vets": {"get": _op("listVets")},
        }),
    })
    assert errors == []
    assert paths["/pets"][SUM] == "Pets"
    assert paths["/pets"]["get"][DESC] == "A"
    assert paths["/vets"]["get"][OP_ID] == "listVets"


def test_merge_paths_reports_conflicts() -> None:
    paths, errors = merge_paths({
        "a.yaml": _spec(paths={"/pets": {"get": _op("listPets")}}),
        "b.yaml": _spec(paths={"/pets": {"post": _op("createPet")}}),
    })
    assert paths["/pets"]["get"][OP_ID] == "listPets"
    assert errors == ["path '/pets' conflicts between a.yaml and b.yaml"]


def test_merge_paths_requires_an_object() -> None:
    paths, errors = merge_paths({
        "a.yaml": _spec(paths={"/pets": {"get": _op("listPets")}}),
        "b.yaml": {PATHS: ["not", "an", "object"]},
    })
    assert paths["/pets"]["get"][OP_ID] == "listPets"
    assert errors == [f"b.yaml {PATHS} must be an object"]


def test_merge_paths_requires_documents() -> None:
    paths, errors = merge_paths({})
    assert paths == {}
    assert errors == ["No OpenAPI documents to merge"]


def test_merge_oas_assembles_shared_document() -> None:
    prop_name = "foo"
    result, errors = merge_oas({
        "a.yaml": _spec(
            openapi="3.0.1",
            info={
                TITLE: "Pets",
                "version": "1.0.0",
                DESC: "A",
                "contact": {NAME: "Ada", "email": "ada@example.com"},
            },
            servers=[
                {URL: "https://api.example", DESC: "A"},
                {URL: "https://a.example"},
            ],
            paths={"/pets": {"get": _op("listPets", summary="List", description="A")}},
            components={
                SCHEMAS: {
                    "Pet": {
                        TYPE: "object",
                        DESC: "A pet",
                        PROPS: {prop_name: {TYPE: "string", DESC: "A name"}},
                    },
                },
            },
        ),
        "b.yaml": _spec(
            openapi="3.0.3",
            info={
                TITLE: "Pets",
                "version": "2.0.0",
                DESC: "B",
                "contact": {NAME: "Grace", "email": "ada@example.com"},
            },
            servers=[
                {URL: "https://b.example"},
                {URL: "https://api.example", DESC: "B"},
            ],
            paths={
                "/pets": {"get": _op("listPets", summary="List pets", description="B")},
                "/vets": {"get": _op("listVets")},
            },
            components={
                SCHEMAS: {
                    "Pet": {
                        TYPE: "object",
                        DESC: "B pet",
                        PROPS: {prop_name: {TYPE: "string", DESC: "B name"}},
                    },
                    "Vet": {TYPE: "object", PROPS: {prop_name: {TYPE: "string"}}},
                },
            },
        ),
    })
    assert errors == []
    assert result[OPENAPI] == "3.0.3"
    assert result[INFO] == {TITLE: "Pets", "contact": {"email": "ada@example.com"}}
    assert result[SERVERS] == [{URL: "https://api.example", DESC: "A"}]
    assert set(result[PATHS]) == {"/pets", "/vets"}
    assert result[PATHS]["/pets"]["get"][DESC] == "A"
    assert set(result[COMPONENTS][SCHEMAS]) == {"Pet", "Vet"}
    assert result[COMPONENTS][SCHEMAS]["Pet"][DESC] == "A pet"


def test_merge_oas_stops_when_versions_disagree() -> None:
    result, errors = merge_oas({
        "a.yaml": _spec(openapi="2.0", info={TITLE: "A", "version": "1"}),
        "b.yaml": _spec(openapi="3.0.3", info={TITLE: "B", "version": "2"}),
    })
    assert result == {}
    assert errors == ["OpenAPI versions must be the same major version: a.yaml is 2.0, b.yaml is 3.0.3"]


def test_merge_oas_copies_servers_when_none_are_shared(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="oas.core.merge"):
        result, errors = merge_oas({
            "a.yaml": _spec(
                servers=[{URL: "https://a.example"}],
                paths={"/pets": {"get": _op("listPets")}},
            ),
            "b.yaml": _spec(
                servers=[{URL: "https://b.example"}],
                paths={"/vets": {"get": _op("listVets")}},
            ),
        })
    assert errors == []
    assert SERVERS not in result
    assert result[PATHS]["/pets"]["get"][SERVERS] == [{URL: "https://a.example"}]
    assert result[PATHS]["/vets"]["get"][SERVERS] == [{URL: "https://b.example"}]
    assert "No servers are common across a.yaml, b.yaml" in caplog.text


def test_merge_property_maps_skips_duplicate_reference() -> None:
    shared = PropertyReference(parent="component/schemas/Pet", required=True, read_only=False, oas_type="string")
    other = PropertyReference(parent="component/schemas/Error", required=False, read_only=True, oas_type="string")

    merged = merge_property_maps({"name": [shared]}, {"name": [shared, other]})

    assert merged == {"name": [shared, other]}
