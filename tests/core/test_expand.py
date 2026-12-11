from typing import Any

import pytest

from openapi_spec_tools.core.expand import expand_schema
from openapi_spec_tools.core.expand import merge_schema
from tests.constants import ALL_OF
from tests.constants import DESC
from tests.constants import ENUM
from tests.constants import FORMAT
from tests.constants import ITEMS
from tests.constants import ONE_OF
from tests.constants import PROPS
from tests.constants import REFS
from tests.constants import REQUIRED
from tests.constants import SCHEMAS
from tests.constants import TYPE
from tests.constants import X_ENUM
from tests.constants import X_REF


@pytest.mark.parametrize(
    ["base", "overlay", "expected"],
    [
        pytest.param(
            {
                TYPE: "object",
                DESC: "base",
                PROPS: {
                    "id": {TYPE: "integer"},
                    "name": {TYPE: "string", FORMAT: "password"},
                },
                REQUIRED: ["id", "name"],
            },
            {
                DESC: "overlay",
                PROPS: {"name": {TYPE: "string", DESC: "user"}},
                REQUIRED: ["name", "tag"],
            },
            {
                TYPE: "object",
                DESC: "overlay",
                PROPS: {
                    "id": {TYPE: "integer"},
                    "name": {TYPE: "string", DESC: "user"},
                },
                REQUIRED: ["id", "name", "tag"],
            },
            id="replace-and-combine",
        ),
        pytest.param(
            {TYPE: "object"},
            {PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]},
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]},
            id="missing-base",
        ),
        pytest.param(
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}},
            {},
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}},
            id="empty-overlay",
        ),
        pytest.param(
            {PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]},
            {PROPS: "bad", REQUIRED: "name"},
            {PROPS: "bad", REQUIRED: "name"},
            id="non-collection",
        ),
    ],
)
def test_merge_schema(base: dict[str, Any], overlay: dict[str, Any], expected: dict[str, Any]) -> None:
    assert expected == merge_schema(base, overlay)


def test_merge_schema_copies() -> None:
    base = {PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]}
    overlay = {PROPS: {"tag": {TYPE: "string"}}, REQUIRED: ["tag"]}
    merged = merge_schema(base, overlay)

    merged[PROPS]["name"][TYPE] = "integer"
    merged[REQUIRED].append("extra")

    assert base == {PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]}
    assert overlay == {PROPS: {"tag": {TYPE: "string"}}, REQUIRED: ["tag"]}


PET_COMPONENTS = {
    SCHEMAS: {
        "Pet": {
            TYPE: "object",
            DESC: "A pet",
            PROPS: {"id": {TYPE: "integer"}, "name": {TYPE: "string"}},
            REQUIRED: ["name"],
        },
        "ComposedPet": {
            DESC: "Pet plus extra",
            ALL_OF: [
                {REFS: "#/components/schemas/Pet"},
                {
                    TYPE: "object",
                    REQUIRED: ["tag"],
                    PROPS: {"tag": {TYPE: "string"}},
                },
            ],
        },
    }
}

LOOP_COMPONENTS = {
    SCHEMAS: {
        "LoopA": {
            ALL_OF: [
                {REFS: "#/components/schemas/LoopB"},
                {TYPE: "object", PROPS: {"fromA": {TYPE: "string"}}},
            ],
        },
        "LoopB": {
            ALL_OF: [
                {REFS: "#/components/schemas/LoopA"},
                {TYPE: "object", PROPS: {"fromB": {TYPE: "integer"}}},
            ],
        },
        "LoopC": [],
    }
}

EXPANDED_PET = {
    TYPE: "object",
    DESC: "A pet",
    PROPS: {
        "id": {TYPE: "integer", X_REF: "Pet"},
        "name": {TYPE: "string", X_REF: "Pet"},
    },
    REQUIRED: ["name"],
    X_REF: "Pet",
}

ENUM_COMPONENTS = {
    SCHEMAS: {
        "Status": {
            TYPE: "string",
            ENUM: ["open", "closed"],
        },
        "EmptyStatus": {
            TYPE: "string",
            ENUM: [],
        },
        "BadStatus": {
            TYPE: "string",
            ENUM: "open",
        },
        "LabeledStatus": {
            DESC: "A labeled status",
            ALL_OF: [
                {REFS: "#/components/schemas/Status"},
                {DESC: "labeled"},
            ],
        },
        "Pet": {
            TYPE: "object",
            PROPS: {
                "status": {REFS: "#/components/schemas/Status"},
                "name": {TYPE: "string"},
            },
        },
    }
}

EXPANDED_STATUS = {
    TYPE: "string",
    ENUM: ["open", "closed"],
    X_REF: "Status",
    X_ENUM: "Status",
}


@pytest.mark.parametrize(
    ["schema", "components", "name", "expected"],
    [
        pytest.param(None, {}, None, {}, id="none"),
        pytest.param({}, {}, None, {}, id="empty"),
        pytest.param(
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}},
            {},
            None,
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}},
            id="plain",
        ),
        pytest.param({REFS: "#/components/schemas/Pet"}, PET_COMPONENTS, None, EXPANDED_PET, id="ref"),
        pytest.param(
            {REFS: "#/components/schemas/Missing"},
            PET_COMPONENTS,
            None,
            {REFS: "#/components/schemas/Missing"},
            id="missing-ref",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Missing", DESC: "still here"},
            PET_COMPONENTS,
            None,
            {REFS: "#/components/schemas/Missing", DESC: "still here"},
            id="missing-ref-sibling",
        ),
        pytest.param(
            {TYPE: "object", PROPS: {"pet": {REFS: "#/components/schemas/Missing"}}},
            PET_COMPONENTS,
            None,
            {TYPE: "object", PROPS: {"pet": {REFS: "#/components/schemas/Missing"}}},
            id="missing-property-ref",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Pet", DESC: "Custom pet"},
            PET_COMPONENTS,
            None,
            {**EXPANDED_PET, DESC: "Custom pet"},
            id="ref-sibling",
        ),
        pytest.param(
            {REFS: "#/components/schemas/ComposedPet"},
            PET_COMPONENTS,
            None,
            {
                TYPE: "object",
                DESC: "Pet plus extra",
                PROPS: {
                    "id": {TYPE: "integer", X_REF: "Pet"},
                    "name": {TYPE: "string", X_REF: "Pet"},
                    "tag": {TYPE: "string", X_REF: "ComposedPet"},
                },
                REQUIRED: ["name", "tag"],
                X_REF: "ComposedPet",
            },
            id="allOf",
        ),
        pytest.param(
            PET_COMPONENTS[SCHEMAS]["ComposedPet"],
            PET_COMPONENTS,
            None,
            {
                TYPE: "object",
                DESC: "Pet plus extra",
                PROPS: {
                    "id": {TYPE: "integer", X_REF: "Pet"},
                    "name": {TYPE: "string", X_REF: "Pet"},
                    "tag": {TYPE: "string"},
                },
                REQUIRED: ["name", "tag"],
                X_REF: "Pet",
            },
            id="allOf-inline",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Owned"},
            {
                SCHEMAS: {
                    **PET_COMPONENTS[SCHEMAS],
                    "Owned": {
                        TYPE: "object",
                        PROPS: {
                            "pet": {REFS: "#/components/schemas/Pet"},
                            "note": {TYPE: "string"},
                        },
                    },
                },
            },
            None,
            {
                TYPE: "object",
                PROPS: {
                    "pet": EXPANDED_PET,
                    "note": {TYPE: "string", X_REF: "Owned"},
                },
                X_REF: "Owned",
            },
            id="property-ref",
        ),
        pytest.param(
            {TYPE: "array", ITEMS: {REFS: "#/components/schemas/Pet"}},
            PET_COMPONENTS,
            None,
            {TYPE: "array", ITEMS: EXPANDED_PET},
            id="nested-ref",
        ),
        pytest.param(
            {ONE_OF: [{REFS: "#/components/schemas/Pet"}, {TYPE: "string"}]},
            PET_COMPONENTS,
            None,
            {ONE_OF: [EXPANDED_PET, {TYPE: "string"}]},
            id="list",
        ),
        pytest.param(
            {
                ALL_OF: [
                    {PROPS: {"name": {TYPE: "string"}, "id": {TYPE: "integer"}}, REQUIRED: ["name"]},
                    {PROPS: {"name": {DESC: "overridden"}}, REQUIRED: ["id"]},
                ]
            },
            {},
            None,
            {
                PROPS: {
                    "name": {DESC: "overridden"},
                    "id": {TYPE: "integer"},
                },
                REQUIRED: ["name", "id"],
            },
            id="allOf-replace",
        ),
        pytest.param(
            {REFS: "#/components/schemas/LoopA"},
            LOOP_COMPONENTS,
            None,
            {
                TYPE: "object",
                PROPS: {
                    "fromB": {TYPE: "integer", X_REF: "LoopB"},
                    "fromA": {TYPE: "string", X_REF: "LoopA"},
                },
                X_REF: "LoopA",
            },
            id="cycle",
        ),
        pytest.param(
            {REFS: "#/components/schema/LoopC"},
            LOOP_COMPONENTS,
            None,
            {REFS: "#/components/schema/LoopC"},
            id="bad-ref",
        ),
        pytest.param(
            {REFS: "#/components/schema/LoopC"},
            LOOP_COMPONENTS,
            None,
            {REFS: "#/components/schema/LoopC"},
            id="missing-ref",
        ),
        pytest.param(
            {REFS: "#/components/schema/LoopA"},
            [],
            None,
            {REFS: "#/components/schema/LoopA"},
            id="bad-component",
        ),
        pytest.param(
            {PROPS: []},
            {},
            "foo",
            {PROPS: []},
            id="prop-list",
        ),
        pytest.param(
            {PROPS: {"name": []}},
            {},
            "foo",
            {PROPS: {"name": []}},
            id="prop-value",
        ),
        pytest.param(
            {PROPS: {"a": {TYPE: "string"}, "b":{"typer": "integer"}}},
            {},
            "/foo/Bar",
            {
                PROPS:{
                    "a": {TYPE: "string", X_REF: "Bar"},
                    "b":{"typer": "integer", X_REF: "Bar"},
                },
            },
            id="name",
        ),
        pytest.param(
            {TYPE: "string", ENUM: ["open", "closed"]},
            {},
            None,
            {TYPE: "string", ENUM: ["open", "closed"]},
            id="inline-enum",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Status"},
            ENUM_COMPONENTS,
            None,
            EXPANDED_STATUS,
            id="enum-ref",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Status", DESC: "Custom status"},
            ENUM_COMPONENTS,
            None,
            {**EXPANDED_STATUS, DESC: "Custom status"},
            id="enum-ref-sibling",
        ),
        pytest.param(
            {REFS: "#/components/schemas/EmptyStatus"},
            ENUM_COMPONENTS,
            None,
            {TYPE: "string", ENUM: [], X_REF: "EmptyStatus"},
            id="empty-enum",
        ),
        pytest.param(
            {REFS: "#/components/schemas/BadStatus"},
            ENUM_COMPONENTS,
            None,
            {TYPE: "string", ENUM: "open", X_REF: "BadStatus"},
            id="non-list-enum",
        ),
        pytest.param(
            {REFS: "#/components/schemas/Pet"},
            ENUM_COMPONENTS,
            None,
            {
                TYPE: "object",
                PROPS: {
                    "status": EXPANDED_STATUS,
                    "name": {TYPE: "string", X_REF: "Pet"},
                },
                X_REF: "Pet",
            },
            id="property-enum",
        ),
        pytest.param(
            {TYPE: "array", ITEMS: {REFS: "#/components/schemas/Status"}},
            ENUM_COMPONENTS,
            None,
            {TYPE: "array", ITEMS: EXPANDED_STATUS},
            id="nested-enum",
        ),
        pytest.param(
            ENUM_COMPONENTS[SCHEMAS]["LabeledStatus"],
            ENUM_COMPONENTS,
            None,
            {
                TYPE: "string",
                ENUM: ["open", "closed"],
                DESC: "A labeled status",
                X_REF: "Status",
                X_ENUM: "Status",
            },
            id="allOf-enum",
        ),
        pytest.param(
            {REFS: "#/components/schemas/LabeledStatus"},
            ENUM_COMPONENTS,
            None,
            {
                TYPE: "string",
                ENUM: ["open", "closed"],
                DESC: "A labeled status",
                X_REF: "LabeledStatus",
                X_ENUM: "LabeledStatus",
            },
            id="allOf-enum-ref",
        ),
    ],
)
def test_expand_schema(
    schema: dict[str, Any] | None,
    components: dict[str, Any],
    name: str | None,
    expected: dict[str, Any],
) -> None:
    assert expected == expand_schema(schema, components, name)


def test_expand_schema_copies() -> None:
    components = {SCHEMAS: {"Pet": {TYPE: "object", PROPS: {"name": {TYPE: "string"}}}}}
    schema = {REFS: "#/components/schemas/Pet", DESC: "Custom"}
    expanded = expand_schema(schema, components)

    expanded[PROPS]["name"][TYPE] = "integer"
    assert components[SCHEMAS]["Pet"][PROPS]["name"][TYPE] == "string"
    assert schema == {REFS: "#/components/schemas/Pet", DESC: "Custom"}


def test_expand_schema_copies_each_use_of_a_component() -> None:
    components = {SCHEMAS: {"Pet": {TYPE: "object", PROPS: {"name": {TYPE: "string"}}}}}
    expanded = expand_schema(
        {
            TYPE: "object",
            PROPS: {
                "first": {REFS: "#/components/schemas/Pet"},
                "second": {REFS: "#/components/schemas/Pet"},
            },
        },
        components,
    )

    expanded[PROPS]["first"][PROPS]["name"][TYPE] = "integer"
    assert expanded[PROPS]["second"][PROPS]["name"][TYPE] == "string"
    assert components[SCHEMAS]["Pet"][PROPS]["name"][TYPE] == "string"


def test_expand_schema_does_not_cache_a_cyclic_expansion() -> None:
    components = {
        SCHEMAS: {
            **LOOP_COMPONENTS[SCHEMAS],
            "Holder": {
                TYPE: "object",
                PROPS: {
                    "first": {REFS: "#/components/schemas/LoopA"},
                    "second": {REFS: "#/components/schemas/LoopB"},
                },
            },
        },
    }
    expanded = expand_schema({REFS: "#/components/schemas/Holder"}, components)

    assert expanded[PROPS]["first"] == {
        TYPE: "object",
        PROPS: {
            "fromB": {TYPE: "integer", X_REF: "LoopB"},
            "fromA": {TYPE: "string", X_REF: "LoopA"},
        },
        X_REF: "LoopA",
    }
    assert expanded[PROPS]["second"] == {
        TYPE: "object",
        PROPS: {
            "fromA": {TYPE: "string", X_REF: "LoopA"},
            "fromB": {TYPE: "integer", X_REF: "LoopB"},
        },
        X_REF: "LoopB",
    }


def test_expand_schema_omits_cyclic_reference_inside_a_list() -> None:
    expanded = expand_schema({ONE_OF: [{REFS: "#/components/schemas/LoopA"}]}, LOOP_COMPONENTS)

    assert expanded == {
        ONE_OF: [
            {
                TYPE: "object",
                PROPS: {
                    "fromB": {TYPE: "integer", X_REF: "LoopB"},
                    "fromA": {TYPE: "string", X_REF: "LoopA"},
                },
                X_REF: "LoopA",
            },
        ],
    }

