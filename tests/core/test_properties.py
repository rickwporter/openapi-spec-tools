from openapi_spec_tools.core.properties import PropertyReference
from openapi_spec_tools.core.properties import map_model_properties
from openapi_spec_tools.core.properties import map_parameter_properties
from openapi_spec_tools.core.properties import map_request_properties
from openapi_spec_tools.core.properties import map_response_properties
from tests.constants import ADDITIONAL_PROPS
from tests.constants import ALL_OF
from tests.constants import ANY_OF
from tests.constants import COMPONENTS
from tests.constants import CONTENT
from tests.constants import DESC
from tests.constants import IN
from tests.constants import ITEMS
from tests.constants import NAME
from tests.constants import NULLABLE
from tests.constants import OP_ID
from tests.constants import PARAMS
from tests.constants import PATHS
from tests.constants import PROPS
from tests.constants import READ_ONLY
from tests.constants import REFS
from tests.constants import REQ_BODY
from tests.constants import REQUIRED
from tests.constants import RESPONSES
from tests.constants import SCHEMA
from tests.constants import SCHEMAS
from tests.constants import SUM
from tests.constants import TYPE


def _ref(parent: str, schema_type: str, required: bool = False, read_only: bool = False) -> PropertyReference:
    return PropertyReference(parent=parent, required=required, read_only=read_only, oas_type=schema_type)


def test_map_properties() -> None:
    schema = {
        COMPONENTS: {
            SCHEMAS: {
                "Pet": {
                    TYPE: "object",
                    REQUIRED: ["id", "owner"],
                    PROPS: {
                        "id": {TYPE: "integer", READ_ONLY: True},
                        "owner": {
                            TYPE: "object",
                            PROPS: {"name": {TYPE: "string", READ_ONLY: True}},
                        },
                        "nicknames": {
                            TYPE: "array",
                            READ_ONLY: False,
                            ITEMS: {
                                TYPE: "object",
                                PROPS: {"label": {TYPE: "string"}},
                            },
                        },
                        "extra": {
                            ADDITIONAL_PROPS: {
                                TYPE: "object",
                                PROPS: {"note": {TYPE: "string"}},
                            },
                        },
                        "flags": {ADDITIONAL_PROPS: True, READ_ONLY: True},
                        "alias": {TYPE: "string", NULLABLE: True},
                        "rank": {TYPE: ["integer", "null"], NULLABLE: True},
                        "score": {TYPE: ["number", "null"]},
                        "active": {TYPE: "boolean", NULLABLE: False},
                    },
                },
                "Error": {
                    ALL_OF: [
                        {REFS: "#/components/schemas/Pet"},
                        {
                            TYPE: "object",
                            REQUIRED: ["message"],
                            PROPS: {"message": {TYPE: "string"}},
                        },
                    ],
                },
                "Wrapped": {
                    REQUIRED: ["label"],
                    ALL_OF: [
                        {
                            TYPE: "object",
                            PROPS: {"label": {TYPE: "string"}},
                        },
                    ],
                },
                "Sibling": {
                    ALL_OF: [
                        {REQUIRED: ["code"]},
                        {
                            TYPE: "object",
                            PROPS: {
                                "code": {TYPE: "integer"},
                                "detail": {TYPE: "string"},
                            },
                        },
                    ],
                },
                "Choice": {
                    ANY_OF: [
                        {REQUIRED: ["extra"]},
                        {
                            TYPE: "object",
                            PROPS: {"extra": {TYPE: "string"}},
                        },
                    ],
                },
            },
            REQ_BODY: {
                "PetBody": {
                    CONTENT: {
                        "application/json": {
                            SCHEMA: {
                                TYPE: "object",
                                REQUIRED: ["name"],
                                PROPS: {"name": {TYPE: "string"}},
                            },
                        },
                    },
                },
            },
            RESPONSES: {
                "Err": {
                    DESC: "err",
                    CONTENT: {
                        "application/json": {
                            SCHEMA: {REFS: "#/components/schemas/Error"},
                        },
                    },
                },
            },
            PARAMS: {
                "Filter": {
                    NAME: "filter",
                    IN: "query",
                    SCHEMA: {
                        TYPE: "object",
                        PROPS: {"tag": {TYPE: "string"}},
                    },
                },
            },
        },
        PATHS: {
            "/pets": {
                SUM: "no properties here",
                PARAMS: [
                    {
                        NAME: "limit",
                        IN: "query",
                        REQUIRED: True,
                        SCHEMA: {
                            TYPE: "object",
                            READ_ONLY: True,
                            PROPS: {"max": {TYPE: "integer"}},
                        },
                    },
                ],
                "post": {
                    OP_ID: "createPet",
                    PARAMS: [
                        {REFS: "#/components/parameters/Filter"},
                        {
                            NAME: "verbose",
                            IN: "query",
                            CONTENT: {
                                "application/json": {
                                    SCHEMA: {
                                        TYPE: "object",
                                        READ_ONLY: True,
                                        PROPS: {"level": {TYPE: "string"}},
                                    },
                                },
                            },
                        },
                    ],
                    REQ_BODY: {
                        CONTENT: {
                            "application/json": {
                                SCHEMA: {
                                    TYPE: "object",
                                    REQUIRED: ["name"],
                                    PROPS: {
                                        "name": {TYPE: "string"},
                                        "tag": {TYPE: "string", READ_ONLY: True},
                                    },
                                },
                            },
                        },
                    },
                    RESPONSES: {
                        "201": {
                            DESC: "created",
                            CONTENT: {
                                "application/json": {
                                    SCHEMA: {
                                        TYPE: "object",
                                        REQUIRED: ["id"],
                                        PROPS: {"id": {TYPE: "integer", READ_ONLY: True}},
                                    },
                                },
                            },
                        },
                        "default": {REFS: "#/components/responses/Err"},
                    },
                },
            },
            "/skip": "not-a-path",
            "/raw": {
                "get": {
                    RESPONSES: {
                        "200": {
                            CONTENT: {
                                "application/json": {
                                    SCHEMA: {
                                        PROPS: {"raw": {TYPE: "string", REQUIRED: True}},
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }

    actual = map_model_properties(schema)
    assert actual == {
        "id": [_ref("component/schemas/Pet", "integer", required=True, read_only=True)],
        "owner": [_ref("component/schemas/Pet", "object", required=True)],
        "name": [
            _ref("component/schemas/Pet", "string", read_only=True),
            _ref("component/requestBody/PetBody", "string", required=True),
        ],
        "nicknames": [_ref("component/schemas/Pet", "array")],
        "label": [
            _ref("component/schemas/Pet", "string"),
            _ref("component/schemas/Wrapped", "string", required=True),
        ],
        "extra": [
            _ref("component/schemas/Pet", ""),
            _ref("component/schemas/Choice", "string"),
        ],
        "note": [_ref("component/schemas/Pet", "string")],
        "flags": [_ref("component/schemas/Pet", "", read_only=True)],
        "alias": [_ref("component/schemas/Pet", "string|null")],
        "rank": [_ref("component/schemas/Pet", "integer|null")],
        "score": [_ref("component/schemas/Pet", "number|null")],
        "active": [_ref("component/schemas/Pet", "boolean")],
        "message": [_ref("component/schemas/Error", "string", required=True)],
        "code": [_ref("component/schemas/Sibling", "integer", required=True)],
        "detail": [_ref("component/schemas/Sibling", "string")],
        "tag": [_ref("component/parameters/Filter", "string")],
    }
    actual = map_parameter_properties(schema)
    assert actual == {
        "limit": [_ref("parameter/createPet", "object", required=True, read_only=True)],
        "max": [_ref("parameter/createPet", "integer")],
        "verbose": [_ref("parameter/createPet", "object", read_only=True)],
        "level": [_ref("parameter/createPet", "string")],
    }
    actual = map_request_properties(schema)
    assert actual == {
        "name": [_ref("request/createPet", "string", required=True)],
        "tag": [_ref("request/createPet", "string", read_only=True)],
    }
    actual = map_response_properties(schema)
    assert actual == {
        "id": [_ref("response/createPet", "integer", required=True, read_only=True)],
        "raw": [_ref("response/getRaw", "string", required=True)],
    }


def test_map_properties_skips_malformed_sections() -> None:
    schema = {
        COMPONENTS: {
            SCHEMAS: "schemas",
            PARAMS: {"Filter": "not-a-model"},
            "responses": {"my-model": {ALL_OF: ["should-be-a-dict"]}},
        },
        PATHS: {
            "/pets": {
                "get": {
                    SUM: "text",
                    OP_ID: "getPets",
                    RESPONSES: "none",
                },
            },
            "/vets": {
                "post": {
                    REQ_BODY: {CONTENT: {"application/blah": None}},
                }
            },
        },
    }

    assert map_model_properties({COMPONENTS: []}) == {}
    assert map_model_properties(schema) == {}
    assert map_parameter_properties({}) == {}
    assert map_parameter_properties(schema) == {}
    assert map_request_properties(schema) == {}
    assert map_response_properties(schema) == {}


def test_map_properties_type_edges() -> None:
    schema = {
        COMPONENTS: {
            SCHEMAS: {
                "Pet": {
                    TYPE: "object",
                    PROPS: {
                        "name": {TYPE: "string"},
                        "enabled": True,
                    },
                    ALL_OF: [
                        {
                            TYPE: "object",
                            PROPS: {"name": {TYPE: "string"}},
                        },
                    ],
                },
            },
        },
        PATHS: {
            "/pets": {
                "get": {
                    OP_ID: "listPets",
                    PARAMS: [
                        {NAME: "bare", IN: "query"},
                        {
                            NAME: "typed",
                            IN: "query",
                            CONTENT: {
                                "text/plain": None,
                                "application/xml": {SCHEMA: {DESC: "no type"}},
                                "application/json": {SCHEMA: {TYPE: "integer"}},
                            },
                        },
                        {
                            NAME: "empty",
                            IN: "query",
                            CONTENT: {
                                "text/plain": "nope",
                                "application/xml": {SCHEMA: True},
                            },
                        },
                    ],
                },
            },
        },
    }

    assert map_model_properties(schema) == {
        "name": [_ref("component/schemas/Pet", "string")],
        "enabled": [_ref("component/schemas/Pet", "")],
    }
    assert map_parameter_properties(schema) == {
        "bare": [_ref("parameter/listPets", "")],
        "typed": [_ref("parameter/listPets", "integer")],
        "empty": [_ref("parameter/listPets", "")],
    }
