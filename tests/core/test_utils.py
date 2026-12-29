from enum import Enum
from pathlib import Path
from typing import Any

import pytest

from openapi_spec_tools.core.utils import _or
from openapi_spec_tools.core.utils import add_models
from openapi_spec_tools.core.utils import count_values
from openapi_spec_tools.core.utils import determine_path_prefixes
from openapi_spec_tools.core.utils import filter_paths
from openapi_spec_tools.core.utils import find_diffs
from openapi_spec_tools.core.utils import find_paths
from openapi_spec_tools.core.utils import find_references
from openapi_spec_tools.core.utils import map_content_types
from openapi_spec_tools.core.utils import map_models
from openapi_spec_tools.core.utils import map_operations
from openapi_spec_tools.core.utils import model_filter
from openapi_spec_tools.core.utils import model_full_name
from openapi_spec_tools.core.utils import model_references
from openapi_spec_tools.core.utils import models_referenced_by
from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.core.utils import operation_id
from openapi_spec_tools.core.utils import operation_is_deprecated
from openapi_spec_tools.core.utils import reference_classname
from openapi_spec_tools.core.utils import remove_property
from openapi_spec_tools.core.utils import remove_schema_tags
from openapi_spec_tools.core.utils import replace_references
from openapi_spec_tools.core.utils import schema_operations_filter
from openapi_spec_tools.core.utils import schema_summary
from openapi_spec_tools.core.utils import set_nullable_not_required
from openapi_spec_tools.core.utils import short_ref
from openapi_spec_tools.core.utils import unroll
from openapi_spec_tools.core.utils import write_oas
from tests.constants import ALL_OF
from tests.constants import COMPONENTS
from tests.constants import CONTENT
from tests.constants import DEPRECATED
from tests.constants import DESC
from tests.constants import FORMAT
from tests.constants import IN
from tests.constants import INFO
from tests.constants import ITEMS
from tests.constants import NAME
from tests.constants import OP_ID
from tests.constants import OPENAPI
from tests.constants import PARAMS
from tests.constants import PATHS
from tests.constants import PROPS
from tests.constants import REFS
from tests.constants import REQ_BODY
from tests.constants import REQUIRED
from tests.constants import RESPONSES
from tests.constants import SCHEMA
from tests.constants import SCHEMAS
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import TAGS
from tests.constants import TITLE
from tests.constants import TYPE
from tests.constants import URL
from tests.constants import X_DEPRECATED
from tests.constants import X_METHOD
from tests.constants import X_PATH
from tests.constants import X_PATH_PARAMS
from tests.constants import X_REF
from tests.helpers import asset_filename
from tests.helpers import open_test_oas


@pytest.mark.parametrize(
    ["args", "expected"],
    [
        pytest.param(["param", "config", "default"], "param", id="param"),
        pytest.param([None, "config", "default"], "config", id="config"),
        pytest.param([None, None, "default"], "default", id="default"),
        pytest.param(["", "config", "default"], "", id="empty-param"),
        pytest.param([0, 1, 2], 0, id="zero-param"),
        pytest.param([False, True, None], False, id="false-param"),
        pytest.param([], None, id="no-args"),
        pytest.param([None], None, id="none-arg"),
    ],
)
def test_default(args, expected):
    assert expected == _or(*args)


def test_default_raises():
    with pytest.raises(ValueError, match="missing"):
        _or(None, ValueError("missing"))

    assert "param" == _or("param", None, ValueError("missing"))


def test_open_oas() -> None:
    # check we get same values for JSON and YAML versions
    pet_yaml = open_oas(asset_filename("pet2.yaml"))
    pet_json = open_oas(asset_filename("pet2.json"))
    assert pet_yaml == pet_json

    with pytest.raises(FileNotFoundError):
        open_oas("no-such-file")


def test_write_oas_round_trip(tmp_path: Path) -> None:
    spec = open_oas(asset_filename("pet2.yaml"))
    for name in ("copy.yaml", "copy.yml", "copy.json", "copy"):
        filename = str(tmp_path / name)
        write_oas(filename, spec)
        assert open_oas(filename) == spec


@pytest.mark.parametrize(
    ["filename", "indent", "expected"],
    [
        pytest.param(
            "spec.yaml",
            4,
            "info:\n    title: Pets\n    version: 1.0.0\n",
            id="yaml",
        ),
        pytest.param(
            "spec.yml",
            2,
            "info:\n  title: Pets\n  version: 1.0.0\n",
            id="yml",
        ),
        pytest.param(
            "spec.json",
            2,
            '{\n  "info": {\n    "title": "Pets",\n    "version": "1.0.0"\n  }\n}',
            id="json",
        ),
        pytest.param(
            "spec.json",
            4,
            '{\n    "info": {\n        "title": "Pets",\n        "version": "1.0.0"\n    }\n}',
            id="json-indent",
        ),
    ],
)
def test_write_oas_indent(tmp_path: Path, filename: str, indent: int, expected: str) -> None:
    spec = {INFO: {TITLE: "Pets", "version": "1.0.0"}}
    path = tmp_path / filename
    write_oas(str(path), spec, indent=indent)
    assert path.read_text(encoding="utf-8") == expected
    assert open_oas(str(path)) == spec


@pytest.mark.parametrize(
    ["full_name", "expected"],
    [
        pytest.param("", "", id="empty"),
        pytest.param("#/components/sna", "sna", id="one"),
        pytest.param("#/components/sna/foo", "sna/foo", id="two"),
        pytest.param("/sna/foo/bar", "sna/foo/bar", id="no-component"),
    ]
)
def test_short_ref(full_name, expected) -> None:
    assert expected == short_ref(full_name)


@pytest.mark.parametrize(
    ["full_name", "expected"],
    [
        pytest.param("", "", id="empty"),
        pytest.param("#/components/schemas/Xxx", "Xxx", id="schema"),
        pytest.param("#/components/parameters/PetId", "PetId", id="parameter"),
        pytest.param("schemas/Error", "Error", id="short"),
        pytest.param("AlreadyClass", "AlreadyClass", id="bare"),
    ],
)
def test_reference_classname(full_name, expected) -> None:
    assert expected == reference_classname(full_name)


@pytest.mark.parametrize(
    ["asset", "path", "references"],
    [
        pytest.param("pet.yaml", "/pets", {"schemas/Error", "schemas/Pet", "schemas/Pets"}, id="/pet"),
        pytest.param("pet.yaml", "/pets/{petId}", {"schemas/Error", "schemas/Pet"}, id="/pets/{petId}"),
        pytest.param("ct.yaml", "/api/schema/", set(), id="/api/schema"),
        pytest.param(
            "ct.yaml",
            "/api/v1/environments/",
            {"schemas/Environment", "schemas/EnvironmentCreate", "schemas/PaginatedEnvironmentList"},
            id="/api/v1/environments",
        )
    ],
)
def test_utils_find_path_references(asset, path, references) -> None:
    oas = open_test_oas(asset)
    path_data = oas.get(PATHS, {}).get(path)
    found = find_references(path_data)
    assert references == found


@pytest.mark.parametrize(
    ["obj", "expected"],
    [
        pytest.param(
            {SCHEMA: {REFS: "#/components/schemas/Pet"}},
            {"schemas/Pet"},
            id="local",
        ),
        pytest.param(
            {SCHEMA: {REFS: "https://example.com/api.yaml#/components/schemas/Pet"}},
            {"https://example.com/api.yaml#/components/schemas/Pet"},
            id="external-url",
        ),
        pytest.param(
            {SCHEMA: {REFS: "https://example.com/components/common.yaml#/components/schemas/Pet"}},
            {"https://example.com/components/common.yaml#/components/schemas/Pet"},
            id="url-path-components",
        ),
        pytest.param(
            {SCHEMA: {REFS: "./common.yaml#/components/schemas/Error"}},
            {"./common.yaml#/components/schemas/Error"},
            id="relative-file",
        ),
        pytest.param(
            {SCHEMA: {REFS: "../components/Pet.yaml"}},
            {"../components/Pet.yaml"},
            id="relative-components-path",
        ),
        pytest.param(
            {
                "local": {REFS: "#/components/schemas/Pet"},
                "remote": {REFS: "other.yaml#/components/schemas/Owner"},
                ITEMS: [
                    {REFS: "#/components/parameters/PageSize"},
                    {REFS: "https://cdn.example/defs.json#/Foo"},
                ],
            },
            {
                "schemas/Pet",
                "other.yaml#/components/schemas/Owner",
                "parameters/PageSize",
                "https://cdn.example/defs.json#/Foo",
            },
            id="mixed",
        ),
    ],
)
def test_find_references_keeps_external(obj, expected) -> None:
    assert expected == find_references(obj)


def test_find_diffs_pet_forward() -> None:
    orig = open_test_oas("pet.yaml")
    updated = open_test_oas("pet2.yaml")
    diff = find_diffs(orig, updated)
    assert diff[TAGS] == "added"
    assert diff[COMPONENTS][SCHEMAS] == {
        "Pet": {
            PROPS: {"owner": "added"},
            REQUIRED: "added owner",
        },
    }
    assert diff[PATHS] == {
        "/pets/{petId}": {
            PARAMS: "added",
            "delete": "added",
            "get": {PARAMS: "removed"},
        }
    }

    assert 6 == count_values(diff)

def test_find_diffs_pet_reverse() -> None:
    orig = open_test_oas("pet2.yaml")
    updated = open_test_oas("pet.yaml")
    diff = find_diffs(orig, updated)
    assert diff[TAGS] == "removed"
    assert diff[COMPONENTS][SCHEMAS] == {
        "Pet": {
            PROPS: {"owner": "removed"},
            REQUIRED: "removed owner",
        },
    }
    assert diff[PATHS] == {
        "/pets/{petId}": {
            PARAMS: "removed",
            "delete": "removed",
            "get": {PARAMS: "added"},
        }
    }

    assert 6 == count_values(diff)


def test_find_diffs_none_values() -> None:
    orig = {"a": None, "b": None, "c": "C"}
    updated = {"a": None, "b": "B", "c": None}
    diff = find_diffs(orig, updated)
    assert "a" not in diff
    assert diff["b"] == "original is None"
    assert diff["c"] == "updated is None"
    assert 2 == count_values(diff)


def test_find_diffs_long_text() -> None:
    orig = {"a": "this is text"}
    updated = {"a": "this is some long text that gets truncated to a shorter value"}
    diff = find_diffs(orig, updated)
    assert diff["a"] == "this is text != this is some ..."
    assert 1 == count_values(diff)

    diff = find_diffs(updated, orig)
    assert diff["a"] == "this is some ... != this is text"
    assert 1 == count_values(diff)


def test_find_diffs_list_dicts_length() -> None:
    orig = {"a": [{"x": "something"}, {"y": "else"}]}
    updated = {"a": [{"x": 1, "y": "text", "z": True}]}
    diff = find_diffs(orig, updated)
    assert diff["a"] == "different lengths: 2 != 1"
    assert 1 == count_values(diff)


def test_find_diffs_list_dicts_item() -> None:
    orig = {"a": [{"w": "something", "x": 1, "y": "text", "z": True}, {"a": 1}, {"b": 1, "c": 2}]}
    updated = {"a": [{"x": 1, "y": "text", "z": True}, {"a": 1}, {"b": 2, "c": 2, "d": 2}]}
    diff = find_diffs(orig, updated)
    assert diff["a[0]"] == {"w": "removed"}
    assert "a[1]" not in diff
    assert diff["a[2]"] == {"b": "1 != 2", "d": "added"}
    assert 3 == count_values(diff)


@pytest.mark.parametrize(
    ["obj", "count"],
    [
        pytest.param({}, 0, id="empty"),
        pytest.param({"a": 1, "b": True, "c": 3.0, "d": "result"}, 4, id="simple"),
        pytest.param({"deeper": {"a": 1, "b": True, "c": 3.0, "d": "result"}}, 4, id="nested"),
        pytest.param({"my-list": []}, 0, id="empty-list"),
        pytest.param({"my-list": ["a", 1, True, 2.5]}, 4, id="list-simple"),
        pytest.param({"my-list": [{"a": 1, "b": 2}, {"c": 2}]}, 3, id="list-dict"),
        pytest.param({"my-list": {1, 2, 3, 4, 5}}, 5, id="set-simple"),
    ],
)
def test_count_values_success(obj, count) -> None:
    assert count == count_values(obj)


def test_count_values_failure() -> None:
    class MyEnum(Enum):
        A = "a"
        B = "b"

    obj = {"a": "a", "b": MyEnum.A}
    with pytest.raises(ValueError) as error:
        count_values(obj)
    assert error.match("Unhandled type MyEnum for 'b'")


def test_model_references() -> None:
    oas = open_test_oas("pet2.yaml")
    models = map_models(oas.get(COMPONENTS, {}))
    expected = {
        "schemas/Pets": {"schemas/Pet"},
        "schemas/Pet": set(),
        "schemas/Error": set(),
    }
    assert expected == model_references(models)


@pytest.mark.parametrize(
    ["asset", "model_name", "keys"],
    [
        pytest.param("pet2.yaml", "schemas/Pets", ["schemas/Pets", "schemas/Pet"], id="multi"),
        pytest.param("pet2.yaml", "schemas/Pet", ["schemas/Pet"], id="single"),
    ],
)
def test_model_filter(
    asset: str,
    model_name: str,
    keys: list[str],
) -> None:
    schema = open_test_oas(asset)
    models = map_models(schema.get(COMPONENTS, {}))
    filtered = model_filter(models, {model_name})
    assert set(keys) == set(filtered)


@pytest.mark.parametrize(
    ["needle", "expected"],
    [
        pytest.param("", None, id="empty"),
        pytest.param("Error", "schemas/Error", id="partial"),
        pytest.param("schemas/Pets", "schemas/Pets", id="fullname"),
        # NOTE: does not test multiples in different sections
    ]
)
def test_model_full_name(needle, expected) -> None:
    schema = open_test_oas("pet2.yaml")
    models = map_models(schema.get(COMPONENTS, {}))
    assert expected == model_full_name(models, needle)


@pytest.mark.parametrize(
    ["asset", "model_name", "keys"],
    [
        pytest.param("pet2.yaml", "schemas/Pets", [], id="no-refs"),
        pytest.param("pet2.yaml", "schemas/Pet", ["schemas/Pets"], id="referenced"),
    ]
)
def test_models_referenced_by(
    asset: str,
    model_name: str,
    keys: list[str],
) -> None:
    schema = open_test_oas(asset)
    models = map_models(schema.get(COMPONENTS, {}))
    referenced_by = models_referenced_by(models, model_name)
    assert set(keys) == set(referenced_by)



def test_map_models() -> None:
    oas = open_test_oas("misc3.yaml")
    models = map_models(oas.get(COMPONENTS))
    keys = models.keys()
    expected = {
        "parameters/PageSize",
        "schemas/Pets",
        "schemas/Address",
        "schemas/Owner",
        "schemas/Species",
    }
    assert expected.issubset(keys)


def test_map_operations() -> None:
    oas = open_test_oas("pet2.yaml")
    ops = map_operations(oas.get(PATHS))
    assert {"listPets", "createPets", "showPetById", "deletePetById"} == ops.keys()
    baseline_keys = {
        OP_ID,
        RESPONSES,
        SUM,
        TAGS,
        X_PATH,
        X_PATH_PARAMS,
        X_METHOD,
    }

    expected_keys = baseline_keys | {PARAMS}
    item = ops["listPets"]
    assert expected_keys == set(item.keys())
    assert item[OP_ID] == "listPets"
    assert item[X_PATH] == "/pets"
    assert item[X_METHOD] == "get"
    assert item[X_PATH_PARAMS] is None

    expected_keys = baseline_keys | {REQ_BODY}
    item = ops["createPets"]
    assert expected_keys == set(item.keys())
    assert item[OP_ID] == "createPets"
    assert item[X_PATH] == "/pets"
    assert item[X_METHOD] == "post"
    assert item[X_PATH_PARAMS] is None

    expected_keys = baseline_keys
    item = ops["deletePetById"]
    assert expected_keys == set(item.keys())
    assert item[OP_ID] == "deletePetById"
    assert item[X_PATH] == "/pets/{petId}"
    assert item[X_METHOD] == "delete"
    assert item[X_PATH_PARAMS] == [
        {
            NAME: "petId",
            IN: "path",
            REQUIRED: True,
            DESC: "The id of the pet to retrieve",
            SCHEMA: {TYPE: "string"},
        },
    ]

    expected_keys = baseline_keys
    item = ops["showPetById"]
    assert expected_keys == set(item.keys())
    assert item[OP_ID] == "showPetById"
    assert item[X_PATH] == "/pets/{petId}"
    assert item[X_METHOD] == "get"
    assert item[X_PATH_PARAMS] == [
        {
            NAME: "petId",
            IN: "path",
            REQUIRED: True,
            DESC: "The id of the pet to retrieve",
            SCHEMA: {TYPE: "string"},
        },
    ]

    # make sure this was non-destructive
    reread = open_test_oas("pet2.yaml")
    delta = find_diffs(oas, reread)
    assert not delta


@pytest.mark.parametrize(
    ["op_data", "method", "path", "expected"],
    [
        pytest.param({OP_ID: "listPets"}, "get", "/pets", "listPets", id="present"),
        pytest.param({OP_ID: "listPets"}, "GET", "/ignored", "listPets", id="present-ignores-path"),
        pytest.param({}, "GET", "/pets", "getPets", id="missing"),
        pytest.param({OP_ID: ""}, "post", "/pets", "postPets", id="empty"),
        pytest.param({OP_ID: None}, "delete", "/pets/{petId}", "deletePetsPetId", id="null"),
        pytest.param({}, "PUT", "/pet-stores/{store-id}/hours", "putPet-storesStore-idHours", id="hyphen-param"),
        pytest.param({}, "patch", "/", "patch", id="root"),
        pytest.param({}, "get", "/{id}", "getId", id="param-only"),
        pytest.param({}, "Get", "/a/b/", "getAB", id="single-letters"),
        pytest.param({}, "delete", "//pets//", "deletePets", id="empty-segments"),
    ],
)
def test_operation_id(op_data: dict[str, Any], method: str, path: str, expected: str) -> None:
    assert operation_id(op_data, method, path) == expected


def test_map_operations_without_operation_id() -> None:
    oas = open_test_oas("misc3.yaml")
    ops = map_operations(oas.get(PATHS))

    item = ops["deleteOwners"]
    assert OP_ID not in item
    assert item[X_PATH] == "/owners/"
    assert item[X_METHOD] == "delete"
    assert item[X_PATH_PARAMS] is None

    item = ops["getOwnersOwnerId"]
    assert OP_ID not in item
    assert item[X_PATH] == "/owners/{ownerId}"
    assert item[X_METHOD] == "get"
    assert item[X_PATH_PARAMS] == [
        {
            NAME: "ownerId",
            IN: "path",
            REQUIRED: True,
            SCHEMA: {TYPE: "string"},
        },
    ]

    # an operationId in the same document is left as the map key
    assert ops["listOwners"][OP_ID] == "listOwners"

    # make sure this was non-destructive
    reread = open_test_oas("misc3.yaml")
    assert not find_diffs(oas, reread)


def test_map_operations_mixed_operation_ids() -> None:
    paths = {
        "/widgets": {
            "get": {SUM: "List"},
            "post": {OP_ID: "createWidget", SUM: "Create"},
            "put": {OP_ID: "", SUM: "Replace"},
        },
    }
    ops = map_operations(paths)
    assert set(ops) == {"getWidgets", "createWidget", "putWidgets"}
    assert OP_ID not in ops["getWidgets"]
    assert ops["createWidget"][OP_ID] == "createWidget"
    assert ops["putWidgets"][OP_ID] == ""


def test_map_operations_ignores_non_http_methods() -> None:
    paths = {
        "/pets": {
            SUM: "Pets collection",
            DESC: "All pets",
            REFS: "#/components/pathItems/Pets",
            PARAMS: [{NAME: "limit", IN: "query"}],
            SERVERS: [{URL: "https://pets.example"}],
            "x-internal": {OP_ID: "skipExtension"},
            "additionalOperations": {"LINK": {OP_ID: "linkPets"}},
            "get": {OP_ID: "listPets"},
            "put": "putPets",
            "post": {OP_ID: "createPets"},
            "DELETE": {OP_ID: "deletePets"},
            "optioNs": {OP_ID: "optionsPets"},
            "head": {OP_ID: "headPets"},
            "patch": {},
            "trace": {OP_ID: "tracePets"},
            "query": {OP_ID: "queryPets"},
        },
    }
    ops = map_operations(paths)
    assert set(ops) == {
        "listPets",
        "createPets",
        "deletePets",
        "optionsPets",
        "headPets",
        "patchPets",
        "tracePets",
        "queryPets",
    }
    assert ops["listPets"][X_PATH_PARAMS] == [{NAME: "limit", IN: "query"}]
    assert ops["listPets"][SERVERS][0][URL] == "https://pets.example"
    assert ops["listPets"][X_METHOD] == "get"
    assert ops["queryPets"][X_METHOD] == "query"


def test_map_operations_servers() -> None:
    paths = {
        "/businesses/by_email": {
            SUM: "ignored path field",
            "post": {
                OP_ID: "postBusinessesByEmail",
                SERVERS: [{URL: "https://api.example/v1"}],
            },
        },
        "/inherited": {
            SERVERS: [{URL: "https://path.example/v1"}],
            "get": {OP_ID: "getInherited"},
            "delete": {
                OP_ID: "deleteInherited",
                SERVERS: [{URL: "https://op.example/v1"}],
            },
        },
    }
    ops = map_operations(paths)
    assert set(ops) == {"postBusinessesByEmail", "getInherited", "deleteInherited"}
    assert ops["postBusinessesByEmail"][SERVERS][0][URL] == "https://api.example/v1"
    assert ops["getInherited"][SERVERS][0][URL] == "https://path.example/v1"
    assert ops["deleteInherited"][SERVERS][0][URL] == "https://op.example/v1"


@pytest.mark.parametrize(
    ["filename", "search", "subpaths", "expected"],
    [
        pytest.param("pet2.yaml", "/pets", False, ["/pets"], id="pets"),
        pytest.param("pet2.yaml", "/pets", True, ["/pets", "/pets/{petId}"], id="pets-subpath"),
        pytest.param("pet2.yaml", "/pets/{petId}", True, ["/pets/{petId}"], id="petId"),
        pytest.param("pet2.yaml", "/pets/", False, ["/pets"], id="trailing-slash"),
        pytest.param("pet2.yaml", "/pETs", True, ["/pets", "/pets/{petId}"], id="case-insensitive"),
    ],
)
def test_find_paths(filename, search, subpaths, expected) -> None:
    oas = open_test_oas(filename)
    actual = find_paths(oas.get(PATHS), search, subpaths)
    assert set(expected) == set(actual.keys())


@pytest.mark.parametrize(
    ["oas", "expected"],
    [
        pytest.param({}, [], id="missing-paths"),
        pytest.param({PATHS: {}}, [], id="empty-paths"),
        pytest.param({PATHS: {"/pets": {}, "/pets/{petId}": {}}}, [], id="resource-only"),
        pytest.param({PATHS: {"/v1/models": {}, "/v1/files": {}}}, ["/v1"], id="version"),
        pytest.param({PATHS: {"/api/v1/users": {}, "/api/v1/users/{id}": {}}}, ["/api/v1"], id="api-version"),
        pytest.param({PATHS: {"/v1/files": {}, "/v2/webhooks": {}}}, ["/v1", "/v2"], id="multi-version"),
        pytest.param(
            {PATHS: {"/api/v1/pets": {}, "/api/health": {}, "/rest/v2/status": {}}},
            ["/rest/v2", "/api/v1", "/api"],
            id="mixed-longest-first",
        ),
        pytest.param({PATHS: {"/api/accounts": {}, "/client/lists": {}}}, ["/api"], id="partial-api"),
        pytest.param({PATHS: {"/V2/items": {}}}, ["/V2"], id="version-case"),
        pytest.param({PATHS: {"/1/models": {}, "/1/files": {}}}, ["/1"], id="version-no-v"),
        pytest.param({PATHS: {"/api/2/users": {}}}, ["/api/2"], id="api-version-no-v"),
        pytest.param({PATHS: {"/v2010/Accounts": {}}}, ["/v2010"], id="year-version"),
        pytest.param({PATHS: {"/{id}": {}, "/v1/{id}": {}, "/v1/": {}}}, ["/v1"], id="parameter-segments"),
    ],
)
def test_determine_path_prefixes(oas, expected):
    assert expected == determine_path_prefixes(oas)


def test_determine_path_prefixes_from_assets():
    assert [] == determine_path_prefixes(open_oas(asset_filename("pet2.yaml")))
    assert ["/v1"] == determine_path_prefixes(open_oas(asset_filename("mistral_ai.yaml")))
    assert ["/api/v1"] == determine_path_prefixes(open_oas(asset_filename("ct_trimmed.yaml")))


PATH_FILTER_SAMPLE = {
    "/pets": {},
    "/pets/{petId}": {},
    "/carpet": {},
    "/owners/": {},
    "/sna/foo/search": {},
    "https://api.example.com/v1/pets/{petId}": {},
    "https://api.example.com": {},
    "/petstore.swagger.io/pets": {},
}


@pytest.mark.parametrize(
    ["contains", "starts", "segment", "expected"],
    [
        pytest.param(None, None, None, set(PATH_FILTER_SAMPLE), id="all"),
        pytest.param(
            "pet",
            None,
            None,
            {
                "/pets",
                "/pets/{petId}",
                "/carpet",
                "https://api.example.com/v1/pets/{petId}",
                "/petstore.swagger.io/pets",
            },
            id="contains-partial",
        ),
        pytest.param(
            "/pets",
            None,
            None,
            {
                "/pets",
                "/pets/{petId}",
                "https://api.example.com/v1/pets/{petId}",
                "/petstore.swagger.io/pets",
            },
            id="contains-path",
        ),
        pytest.param(
            "/PETs",
            None,
            None,
            {
                "/pets",
                "/pets/{petId}",
                "https://api.example.com/v1/pets/{petId}",
                "/petstore.swagger.io/pets",
            },
            id="contains-case",
        ),
        pytest.param("nope", None, None, set(), id="contains-none"),
        pytest.param(
            None,
            "/pets",
            None,
            {"/pets", "/pets/{petId}", "/petstore.swagger.io/pets"},
            id="starts",
        ),
        pytest.param(None, "/PETs/{pet", None, {"/pets/{petId}"}, id="starts-case"),
        pytest.param(
            None,
            "https://API.example.com",
            None,
            {"https://api.example.com/v1/pets/{petId}", "https://api.example.com"},
            id="starts-url",
        ),
        pytest.param(None, "/owners/", None, {"/owners/"}, id="starts-trailing-slash"),
        pytest.param(None, "/nope", None, set(), id="starts-none"),
        pytest.param(
            None,
            None,
            "pets",
            {
                "/pets",
                "/pets/{petId}",
                "https://api.example.com/v1/pets/{petId}",
                "/petstore.swagger.io/pets",
            },
            id="segment",
        ),
        pytest.param(None, None, "pet", set(), id="segment-partial"),
        pytest.param(
            None,
            None,
            "PETS",
            {
                "/pets",
                "/pets/{petId}",
                "https://api.example.com/v1/pets/{petId}",
                "/petstore.swagger.io/pets",
            },
            id="segment-case",
        ),
        pytest.param(
            None,
            None,
            "{petId}",
            {"/pets/{petId}", "https://api.example.com/v1/pets/{petId}"},
            id="segment-param",
        ),
        pytest.param(None, None, "api.example.com", set(), id="segment-ignores-host"),
        pytest.param(None, None, "v1", {"https://api.example.com/v1/pets/{petId}"}, id="segment-after-host"),
        pytest.param(None, None, "petstore.swagger.io", {"/petstore.swagger.io/pets"}, id="segment-in-path"),
        pytest.param(None, None, "search", {"/sna/foo/search"}, id="segment-last"),
        pytest.param(None, None, "foo/search", set(), id="segment-not-across-slash"),
        pytest.param("foo/search", None, None, {"/sna/foo/search"}, id="contains-across-slash"),
        pytest.param(
            "pet",
            "/pets",
            "pets",
            {"/pets", "/pets/{petId}", "/petstore.swagger.io/pets"},
            id="combined",
        ),
        pytest.param(
            "pet",
            "/pets",
            "{petId}",
            {"/pets/{petId}"},
            id="combined-narrow",
        ),
    ],
)
def test_filter_paths(contains: str | None, starts: str | None, segment: str | None, expected: set[str]) -> None:
    actual = filter_paths(PATH_FILTER_SAMPLE, contains, starts, segment)
    assert set(actual) == expected


def path_tag_count(schema: dict[str, Any]) -> int:
    tag_count = 0

    for path_data in schema.get(PATHS, {}).values():
        for op_data in path_data.values():
            # parameters field is a list, instead of a dict
            if not isinstance(op_data, dict):
                continue
            tags = op_data.get(TAGS, [])
            tag_count += len(tags)

    return tag_count


def test_remove_schema_tags_full() -> None:
    orig = open_test_oas("pet2.yaml")
    orig_count = path_tag_count(orig)
    assert 0 != orig_count
    assert TAGS in orig

    updated = remove_schema_tags(orig)
    up_count = path_tag_count(updated)
    assert 0 == up_count
    assert TAGS not in updated

    diff = find_diffs(orig, updated)
    assert diff == {
        PATHS: {
            '/pets': {
                "get": {TAGS: "removed"},
                "post": {TAGS: "removed"},
            },
            "/pets/{petId}": {
                "delete": {TAGS: "removed"},
                "get": {TAGS: "removed"}
            }
        },
        TAGS: "removed",
    }


def test_remove_schema_tags_no_top() -> None:
    orig = open_test_oas("ct.yaml")
    orig_count = path_tag_count(orig)
    assert 0 != orig_count
    assert TAGS not in orig

    updated = remove_schema_tags(orig)
    up_count = path_tag_count(updated)
    assert 0 == up_count
    assert TAGS not in updated

    diff = find_diffs(orig, updated)
    assert 191 == count_values(diff)


@pytest.mark.parametrize(
    ["filename", "expected"],
    [
        pytest.param(
            "pet2.yaml",
            {COMPONENTS: {SCHEMAS: {'Pet' : {REQUIRED: "removed owner"}}}},
            id="pet2",
        ),
        pytest.param(
            "oas31.yaml",
            {COMPONENTS: {SCHEMAS: {'Service': {REQUIRED: "removed consumers, websites"}}}},
            id="oas31"
        ),
        pytest.param(
            "misc2.yaml",
            {COMPONENTS: {SCHEMAS: {'Foo': {REQUIRED: 'removed'}}}},
            id="no-required"
        ),
    ]
)
def test_set_nullable_not_required(filename: str, expected: dict[str, Any]) -> None:
    orig = open_test_oas(filename)
    updated = set_nullable_not_required(orig)
    diff = find_diffs(orig, updated)

    assert diff == expected


def test_schema_operations_filter_remove() -> None:
    original = open_test_oas("pet2.yaml")
    updated = schema_operations_filter(original, remove={"deletePetById"})

    diff = find_diffs(original, updated)
    assert diff == {
        PATHS: {"/pets/{petId}": {"delete": "removed"}},
        TAGS: "different lengths: 2 != 1"
    }

    # make sure we throw an exception when operation is not found
    with pytest.raises(ValueError, match="schema is missing: deletePetById"):
        schema_operations_filter(updated, remove={"deletePetById", "listPets"})

    third = schema_operations_filter(updated, remove={"listPets"})
    diff = find_diffs(updated, third)
    assert diff == {
        COMPONENTS: {SCHEMAS: {"Pets": "removed"}},
        PATHS: {"/pets": {"get": "removed"}},
    }


def test_unroll_cycle() -> None:
    full_set = {"a": {"b"}, "b": {"a", "c"}, "c": set()}
    assert {"a", "b", "c"} == unroll(full_set, {"a"})


def test_schema_operations_filter_remove_tags() -> None:
    original = open_test_oas("misc2.yaml")
    updated = schema_operations_filter(original, remove={"deleteSomethingElse"})
    diff = find_diffs(original, updated)
    assert diff == {
        COMPONENTS: {SCHEMAS: {"Foo": "removed"}},
        PATHS: {"/something/else": {"delete": "removed"}},
        TAGS: "removed",
    }


def test_schema_operations_filter_allow() -> None:
    original = open_test_oas("pet2.yaml")
    updated = schema_operations_filter(original, allow={"showPetById", "deletePetById"})

    diff = find_diffs(original, updated)
    assert diff == {
        PATHS: {"/pets": "removed"},
        COMPONENTS: {SCHEMAS: {"Pets": "removed"}},
    }

    # make sure we throw an exception when operation is not found
    with pytest.raises(ValueError, match="schema is missing: createPets"):
        schema_operations_filter(updated, allow={"createPets", "showPetById"})

    third = schema_operations_filter(updated, allow={"deletePetById"})
    diff = find_diffs(updated, third)
    assert diff == {
        PATHS: {"/pets/{petId}": {"get": "removed"}},
        TAGS: "different lengths: 2 != 1",
        COMPONENTS: {SCHEMAS: {"Pet": "removed"}},
    }


def test_map_content_types():
    schema = open_test_oas("pet2.yaml")
    result = map_content_types(schema)
    expected = {'createPets', 'deletePetById', 'showPetById', 'listPets'}
    assert expected == result['application/json']


def test_map_content_types_without_operation_id() -> None:
    schema = open_test_oas("misc3.yaml")
    result = map_content_types(schema)
    assert {"deleteOwners", "getOwnersOwnerId"} <= result["application/json"]


def test_map_content_types_path_item_corner_cases() -> None:
    schema = open_test_oas("path_items.yaml")
    result = map_content_types(schema)
    assert result == {"application/json": {"listPets"}, "application/xml": {"searchVets"}}


def test_schema_operations_filter_without_operation_id() -> None:
    original = open_test_oas("misc3.yaml")
    updated = schema_operations_filter(original, remove={"deleteOwners"})
    paths = updated[PATHS]
    assert find_diffs(original[PATHS], paths) == {"/owners/": {"delete": "removed"}}
    assert OP_ID not in paths["/owners/{ownerId}"]["get"]
    assert paths["/owners/"]["get"][OP_ID] == "listOwners"


@pytest.mark.parametrize(
    ["model", "expected"],
    [
        pytest.param({}, "schema", id="empty"),
        pytest.param({REFS: "#/components/schemas/Pet"}, "Pet", id="ref"),
        pytest.param({X_REF: "Pet", TYPE: "object", PROPS: {"id": {}, "name": {}}}, "Pet", id="x-ref"),
        pytest.param({TYPE: "array", ITEMS: {TYPE: "string"}}, "array[string]", id="array-simple"),
        pytest.param({TYPE: "array", ITEMS: {REFS: "#/components/foo/Bar"}}, "array[Bar]", id="array-complex"),
        pytest.param({TYPE: "string", FORMAT: "date-time"}, "string(date-time)", id="format"),
        pytest.param({TYPE: ["string", "null"]}, "string|null", id="type-list"),
        pytest.param({DESC: "A labeled status"}, '"A labeled status"', id="description"),
        pytest.param({DESC: "a" * 80}, f'"{"a" * 57}..."', id="long-description"),
        pytest.param({ALL_OF: [{}, {}]}, "allOf[2]", id="all-of"),
        pytest.param({TYPE: "string", DESC: "labeled"}, "string", id="type-over-description"),
        pytest.param(
            {TYPE: "object", PROPS: {"sna": {}, "foo": {TYPE: "number"}, "bar": {}}},
            "object{sna, foo, bar}",
            id="properties",
        ),
        pytest.param(
            {TYPE: "object", PROPS: {"mickey": {}, "minnie": {}, "goofy": {}, "donald": {}, "pluto": {}, "daisy": {}}},
            "object{mickey, minnie, goofy, +3 more}",
            id="many-props",
        ),
        pytest.param({TITLE: "SnaFoo", X_REF: "Blah", PROPS: {"a": {}}}, "SnaFoo", id="title"),
    ],
)
def test_schema_summary(model: Any, expected: str) -> None:
    assert schema_summary(model) == expected


def test_remove_property():
    original = {
        "a": "b",
        "b": "c",
        "c": {"d": "e"},  # empty dict is removed
        "d": None,
        "e": {},
        "f": [
            None,
            "a",
            {"d": 1},  # keep empty dict's in list to preserve order/size
            {"d": 2, "e": True},
        ],
        "g": [],
        "h": None,
    }
    expected = {
        "a": "b",
        "b": "c",
        "e": {},
        "f": [None, "a", {}, {"e": True}],
        "g": [],
        "h": None,
    }
    assert expected == remove_property(original, "d")


def test_add_models_merges_sections(caplog: pytest.LogCaptureFixture) -> None:
    schema = {OPENAPI: "3.0.3", COMPONENTS: {SCHEMAS: {"Local": {TYPE: "object"}}}}
    pet = {TYPE: "object", PROPS: {"id": {TYPE: "integer"}}}
    page_size = {NAME: "pageSize", IN: "query", SCHEMA: {TYPE: "integer"}}
    with caplog.at_level("WARNING", logger="oas.core.utils"):
        add_models(schema, {SCHEMAS: {"Pet": pet}, PARAMS: {"PageSize": page_size}})

    components = schema[COMPONENTS]
    assert schema[OPENAPI] == "3.0.3"
    assert components[SCHEMAS]["Local"] == {TYPE: "object"}
    assert components[SCHEMAS]["Pet"] is pet
    assert components[PARAMS]["PageSize"] is page_size
    assert [] == caplog.records


def test_add_models_replaces_existing_name(caplog: pytest.LogCaptureFixture) -> None:
    schema = {COMPONENTS: {SCHEMAS: {"Pet": {TYPE: "object"}, "Error": {TYPE: "object"}}}}
    replacement = {TYPE: "string"}
    with caplog.at_level("WARNING", logger="oas.core.utils"):
        add_models(schema, {SCHEMAS: {"Pet": replacement}})

    schemas = schema[COMPONENTS][SCHEMAS]
    assert schemas["Pet"] is replacement
    assert schemas["Error"] == {TYPE: "object"}
    assert [("WARNING", f"Overwriting {SCHEMAS} models for Pet")] == [
        (record.levelname, record.message) for record in caplog.records
    ]


def test_add_models_logs_existing_entries(caplog: pytest.LogCaptureFixture) -> None:
    schema = {
        COMPONENTS: {
            SCHEMAS: {"Pet": {TYPE: "object"}, "Error": {TYPE: "object"}},
            PARAMS: {"Limit": {NAME: "limit"}},
        },
    }
    with caplog.at_level("WARNING", logger="oas.core.utils"):
        add_models(
            schema,
            {
                SCHEMAS: {
                    "Pet": {TYPE: "string"},
                    "Error": {TYPE: "string"},
                    "Owner": {TYPE: "object"},
                },
                PARAMS: {"Limit": {NAME: "pageSize"}, "Offset": {NAME: "offset"}},
            },
        )

    logged: dict[str, set[str]] = {}
    for record in caplog.records:
        assert record.levelname == "WARNING"
        assert record.name == "oas.core.utils"
        prefix, listed = record.message.split(" models for ", 1)
        logged[prefix.removeprefix("Overwriting ")] = set(listed.split(", "))
    assert logged == {
        f"{SCHEMAS}": {"Error", "Pet"},
        f"{PARAMS}": {"Limit"},
    }


def test_add_models_creates_components() -> None:
    schema = {OPENAPI: "3.0.3"}
    pet = {TYPE: "object"}
    add_models(schema, {SCHEMAS: {"Pet": pet}})

    assert schema[COMPONENTS][SCHEMAS]["Pet"] is pet


def test_replace_references_updates_nested_refs() -> None:
    external = "https://example.com/common.yaml#/components/schemas/Pet"
    local = "#/components/schemas/Pet"
    untouched = "#/components/parameters/Limit"
    schema = {
        PATHS: {
            "/pets": {
                "get": {
                    PARAMS: [
                        {SCHEMA: {REFS: external}},
                        {SCHEMA: {REFS: untouched}},
                    ],
                    RESPONSES: {
                        "200": {
                            CONTENT: {
                                "application/json": {
                                    SCHEMA: {
                                        ALL_OF: [
                                            {REFS: external},
                                            {TYPE: "object", DESC: external},
                                        ],
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }

    replace_references(schema, {external: local})

    parameters = schema[PATHS]["/pets"]["get"][PARAMS]
    assert parameters[0][SCHEMA][REFS] == local
    assert parameters[1][SCHEMA][REFS] == untouched
    composed = schema[PATHS]["/pets"]["get"][RESPONSES]["200"][CONTENT]["application/json"][SCHEMA][ALL_OF]
    assert composed[0][REFS] == local
    assert composed[1] == {TYPE: "object", DESC: external}


def test_replace_references_leaves_unmatched_values() -> None:
    schema = {SCHEMA: {REFS: "#/components/schemas/Pet", X_REF: "Pet"}}
    replace_references(schema, {})
    replace_references(schema, {"https://example.com/other.yaml#/components/schemas/Pet": "#/components/schemas/Other"})
    assert schema == {SCHEMA: {REFS: "#/components/schemas/Pet", X_REF: "Pet"}}


@pytest.mark.parametrize(
    ["op_data", "expected"],
    [
        pytest.param({OP_ID: "listPets"}, False, id="absent"),
        pytest.param({DEPRECATED: False}, False, id="false"),
        pytest.param({DEPRECATED: True}, True, id="deprecated"),
        pytest.param({X_DEPRECATED: "1.2.3"}, True, id="x-deprecated"),
        pytest.param({X_DEPRECATED: ""}, False, id="x-deprecated-empty"),
        pytest.param({DEPRECATED: False, X_DEPRECATED: "2.0"}, True, id="extension-wins"),
    ],
)
def test_operation_is_deprecated(op_data: dict[str, Any], expected: bool):
    assert expected == operation_is_deprecated(op_data)
