from typing import Any

import pytest

from openapi_spec_tools.core.flatten import _collection_type
from openapi_spec_tools.core.flatten import _is_complex
from openapi_spec_tools.core.flatten import apply_any_of
from openapi_spec_tools.core.flatten import apply_one_of
from openapi_spec_tools.core.flatten import flatten_collection
from openapi_spec_tools.core.flatten import flatten_schema
from openapi_spec_tools.core.flatten import is_simple_type


@pytest.mark.parametrize(
    ["schema", "expected"],
    [
        pytest.param(None, {}, id="none"),
        pytest.param({}, {}, id="empty"),
        pytest.param(
            {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
            {
                "type": "object",
                "properties": {"name": {"type": "string", "x-field": "name", "required": True}},
                "required": ["name"],
            },
            id="plain",
        ),
        pytest.param(
            {
                "type": "object",
                "description": "root",
                "properties": {
                    "id": {"type": "integer"},
                    "owner": {
                        "type": "object",
                        "description": "the owner",
                        "properties": {"name": {"type": "string", "description": "owner name"}},
                    },
                },
            },
            {
                "type": "object",
                "description": "root",
                "properties": {
                    "id": {"type": "integer", "x-field": "id", "required": False},
                    "owner.name": {
                        "type": "string",
                        "description": "owner name",
                        "x-parents": ["owner"],
                        "x-field": "name",
                        "required": False,
                    },
                },
            },
            id="one-level",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["id", "owner", "missing"],
                "properties": {
                    "id": {"type": "integer"},
                    "owner": {
                        "type": "object",
                        "required": ["name", "home"],
                        "properties": {
                            "name": {"type": "string"},
                            "nickname": {"type": "string"},
                            "home": {
                                "type": "object",
                                "required": ["street"],
                                "properties": {
                                    "street": {"type": "string"},
                                    "city": {"type": "string"},
                                },
                            },
                        },
                    },
                    "tag": {"type": "string"},
                },
            },
            {
                "type": "object",
                "required": ["id", "owner.name", "owner.home.street", "missing"],
                "properties": {
                    "id": {"type": "integer", "x-field": "id", "required": True},
                    "owner.name": {"type": "string", "x-parents": ["owner"], "x-field": "name", "required": True},
                    "owner.nickname": {
                        "type": "string",
                        "x-parents": ["owner"],
                        "x-field": "nickname",
                        "required": False,
                    },
                    "owner.home.street": {
                        "type": "string",
                        "x-parents": ["owner", "home"],
                        "x-field": "street",
                        "required": True,
                    },
                    "owner.home.city": {
                        "type": "string",
                        "x-parents": ["owner", "home"],
                        "x-field": "city",
                        "required": False,
                    },
                    "tag": {"type": "string", "x-field": "tag", "required": False},
                },
            },
            id="nested-required",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["id"],
                "properties": {
                    "id": {"type": "integer"},
                    "owner": {
                        "type": "object",
                        "required": ["name"],
                        "properties": {"name": {"type": "string"}},
                    },
                },
            },
            {
                "type": "object",
                "required": ["id"],
                "properties": {
                    "id": {"type": "integer", "x-field": "id", "required": True},
                    "owner.name": {"type": "string", "x-parents": ["owner"], "x-field": "name", "required": False},
                },
            },
            id="optional-parent",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["owner"],
                "properties": {
                    "owner": {
                        "type": "object",
                        "properties": {"name": {"type": "string"}},
                    }
                },
            },
            {
                "type": "object",
                "required": [],
                "properties": {
                    "owner.name": {"type": "string", "x-parents": ["owner"], "x-field": "name", "required": False},
                },
            },
            id="required-parent-without-required-children",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "tags": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["meta"],
                            "properties": {
                                "meta": {
                                    "type": "object",
                                    "required": ["color"],
                                    "properties": {"color": {"type": "string"}},
                                }
                            },
                        },
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "tags.meta.color": {
                        "type": "string",
                        "x-parents": ["tags", "meta"],
                        "x-field": "color",
                        "x-forced-single": True,
                        "required": False,
                    }
                },
            },
            id="items",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["tags"],
                "properties": {
                    "id": {"type": "integer"},
                    "tags": {
                        "type": ["array", "null"],
                        "items": {
                            "type": "object",
                            "required": ["name"],
                            "properties": {
                                "name": {"type": "string"},
                                "color": {"type": "string"},
                                "home": {
                                    "type": "object",
                                    "required": ["city"],
                                    "properties": {
                                        "city": {"type": "string"},
                                        "street": {"type": "string"},
                                    },
                                },
                            },
                        },
                    },
                    "labels": {"type": "array", "items": {"type": "string"}},
                },
            },
            {
                "type": "object",
                "required": [],
                "properties": {
                    "id": {"type": "integer", "x-field": "id", "required": False},
                    "tags.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "tags.color": {
                        "type": "string",
                        "x-field": "color",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "tags.home.city": {
                        "type": "string",
                        "x-field": "city",
                        "x-parents": ["tags", "home"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "tags.home.street": {
                        "type": "string",
                        "x-field": "street",
                        "x-parents": ["tags", "home"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "labels": {
                        "type": "string",
                        "x-collection": "array",
                        "x-field": "labels",
                        "required": False,
                    },
                },
            },
            id="complex-collection",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["id", "tags"],
                "properties": {
                    "id": {"type": "integer"},
                    "tags": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["name", "home"],
                            "properties": {
                                "name": {"type": "string"},
                                "color": {"type": "string"},
                                "home": {
                                    "type": "object",
                                    "required": ["city"],
                                    "properties": {
                                        "city": {"type": "string"},
                                        "street": {"type": "string"},
                                    },
                                },
                            },
                        },
                    },
                },
            },
            {
                "type": "object",
                "required": ["id", "tags.name", "tags.home.city"],
                "properties": {
                    "id": {"type": "integer", "x-field": "id", "required": True},
                    "tags.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": True,
                    },
                    "tags.color": {
                        "type": "string",
                        "x-field": "color",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "tags.home.city": {
                        "type": "string",
                        "x-field": "city",
                        "x-parents": ["tags", "home"],
                        "x-forced-single": True,
                        "required": True,
                    },
                    "tags.home.street": {
                        "type": "string",
                        "x-field": "street",
                        "x-parents": ["tags", "home"],
                        "x-forced-single": True,
                        "required": False,
                    },
                },
            },
            id="required-collection-min-items",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["tags"],
                "properties": {
                    "tags": {
                        "type": "array",
                        "minItems": 0,
                        "items": {
                            "type": "object",
                            "required": ["name"],
                            "properties": {"name": {"type": "string"}},
                        },
                    }
                },
            },
            {
                "type": "object",
                "required": [],
                "properties": {
                    "tags.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    }
                },
            },
            id="required-collection-min-items-zero",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "tags": {
                        "type": ["array", "null"],
                        "minItems": 2,
                        "items": {
                            "type": "object",
                            "required": ["name"],
                            "properties": {"name": {"type": "string"}},
                        },
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "tags.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    }
                },
            },
            id="optional-collection-min-items",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "owner": {
                        "type": "object",
                        "required": ["tags"],
                        "properties": {
                            "tags": {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {"name": {"type": "string"}},
                                },
                            }
                        },
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "owner.tags.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["owner", "tags"],
                        "x-forced-single": True,
                        "required": False,
                    }
                },
            },
            id="optional-parent-required-collection",
        ),
        pytest.param(
            {
                "type": "object",
                "required": ["pet"],
                "properties": {
                    "pet": {
                        "oneOf": [
                            {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {
                                        "name": {"type": "string"},
                                        "color": {"type": "string"},
                                    },
                                },
                            },
                            {
                                "type": "object",
                                "required": "id",
                                "properties": {
                                    "id": {"type": "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                "type": "object",
                "required": ["pet.name"],
                "properties": {
                    "pet.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": True,
                    },
                    "pet.color": {
                        "type": "string",
                        "x-field": "color",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    },
                },
            },
            id="required-oneOf-collection-min-items",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "pet": {
                        "oneOf": [
                            {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {"name": {"type": "string"}},
                                },
                            },
                            {
                                "type": "object",
                                "required": "id",
                                "properties": {
                                    "id": {"type": "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "pet.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    }
                },
            },
            id="optional-oneOf-collection-min-items",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "labels": {"type": "array", "description": "Names", "items": {"type": "string"}},
                    "flags": {"type": "array", "items": {"type": "boolean"}},
                    "scores": {"type": "array", "items": {"type": "number", "format": "double"}},
                    "ids": {"type": ["array", "null"], "items": {"type": "integer", "format": "int64"}},
                },
            },
            {
                "type": "object",
                "properties": {
                    "labels": {
                        "type": "string",
                        "description": "Names",
                        "x-collection": "array",
                        "x-field": "labels",
                        "required": False,
                    },
                    "flags": {
                        "type": "boolean",
                        "x-collection": "array",
                        "x-field": "flags",
                        "required": False,
                    },
                    "scores": {
                        "type": "number",
                        "format": "double",
                        "x-collection": "array",
                        "x-field": "scores",
                        "required": False,
                    },
                    "ids": {
                        "type": "integer",
                        "format": "int64",
                        "x-collection": "array",
                        "x-field": "ids",
                        "required": False,
                    },
                },
            },
            id="simple-array",
        ),
        pytest.param(
            {
                "description": "A pet",
                "oneOf": [
                    {
                        "type": "object",
                        "required": ["name"],
                        "properties": {
                            "name": {"type": "string"},
                            "home": {"type": "object", "properties": {"city": {"type": "string"}}},
                        },
                    },
                    {
                        "type": "object",
                        "required": "id",
                        "properties": {
                            "id": {"type": "string"},
                        }
                    },
                ],
            },
            {
                "description": "A pet",
                "type": "object",
                "required": ["name"],
                "properties": {
                    "name": {"type": "string", "x-field": "name", "required": True},
                    "home.city": {
                        "type": "string",
                        "x-field": "city",
                        "x-parents": ["home"],
                        "required": False,
                    },
                },
            },
            id="oneOf",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "nullable": True,
                        "oneOf": [
                            {"type": "string", "enum": ["open", "closed"]},
                            {"type": "integer"},
                        ],
                    },
                    "label": {
                        "description": "outer",
                        "oneOf": [{"type": "string", "description": "inner"}],
                    },
                },
            },
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "nullable": True,
                        "type": "string",
                        "enum": ["open", "closed"],
                        "x-field": "status",
                        "required": False,
                    },
                    "label": {
                        "description": "inner",
                        "type": "string",
                        "x-field": "label",
                        "required": False,
                    },
                },
            },
            id="oneOf-property",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "pet": {
                        "oneOf": [
                            {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "color": {"type": "string"},
                                    },
                                },
                            },
                            {
                                "type": "object",
                                "required": "id",
                                "properties": {
                                    "id": {"type": "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "pet.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "pet.color": {
                        "type": "string",
                        "x-field": "color",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    },
                },
            },
            id="oneOf-collection",
        ),
        pytest.param({"oneOf": []}, {"oneOf": []}, id="empty-oneOf"),
        pytest.param(
            {
                "description": "A pet",
                "anyOf": [
                    {
                        "type": "object",
                        "required": ["name"],
                        "properties": {
                            "name": {"type": "string"},
                            "home": {"type": "object", "properties": {"city": {"type": "string"}}},
                        },
                    },
                    {"type": "string"},
                ],
            },
            {
                "description": "A pet",
                "type": "object",
                "required": ["name"],
                "properties": {
                    "name": {"type": "string", "x-field": "name", "required": True},
                    "home.city": {
                        "type": "string",
                        "x-field": "city",
                        "x-parents": ["home"],
                        "required": False,
                    },
                },
            },
            id="anyOf-complex",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "anyOf": [
                            {"type": "string", "enum": ["open", "closed"]},
                            {"type": "integer"},
                        ],
                    },
                    "label": {
                        "description": "outer",
                        "anyOf": [
                            {
                                "type": "object",
                                "properties": {"text": {"type": "string", "description": "inner"}},
                            },
                            {"type": "string"},
                        ],
                    },
                },
            },
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "type": "string",
                        "enum": ["open", "closed"],
                        "x-field": "status",
                        "required": False,
                    },
                    "label.text": {
                        "type": "string",
                        "description": "inner",
                        "x-field": "text",
                        "x-parents": ["label"],
                        "required": False,
                    },
                },
            },
            id="anyOf-property",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "pet": {
                        "anyOf": [
                            {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "color": {"type": "string"},
                                    },
                                },
                            },
                            {"type": "string"},
                        ]
                    },
                    "labels": {
                        "anyOf": [
                            {"type": "array", "items": {"type": "string"}},
                            {"type": "null"},
                        ]
                    },
                },
            },
            {
                "type": "object",
                "properties": {
                    "pet.name": {
                        "type": "string",
                        "x-field": "name",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "pet.color": {
                        "type": "string",
                        "x-field": "color",
                        "x-parents": ["pet"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "labels": {
                        "type": "string",
                        "x-collection": "array",
                        "x-field": "labels",
                        "required": False,
                    },
                },
            },
            id="anyOf-collection",
        ),
        pytest.param({"anyOf": []}, {"anyOf": []}, id="empty-anyOf"),
        pytest.param(
            {
                "readOnly": True,
                "anyOf": [
                    {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "color": {"type": "string", "readOnly": False},
                        },
                    },
                    {"type": "string"},
                ],
            },
            {
                "readOnly": True,
                "type": "object",
                "properties": {
                    "name": {"type": "string", "readOnly": True, "x-field": "name", "required": False},
                    "color": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "color",
                        "required": False,
                    },
                },
            },
            id="read-only-anyOf",
        ),
        pytest.param(
            {
                "allOf": [
                    {
                        "type": "object",
                        "properties": {
                            "home": {"type": "object", "properties": {"city": {"type": "string"}}}
                        },
                    }
                ]
            },
            {
                "allOf": [
                    {
                        "type": "object",
                        "properties": {
                            "home.city": {
                                "type": "string",
                                "x-parents": ["home"],
                                "x-field": "city",
                                "required": False,
                            },
                        },
                    }
                ]
            },
            id="allOf",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "extra": {"type": "object", "additionalProperties": {"type": "string"}},
                    "empty": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "object",
                "properties": {
                    "extra": {
                        "type": "object",
                        "additionalProperties": {"type": "string"},
                        "x-field": "extra",
                        "required": False,
                    },
                    "empty": {"type": "object", "properties": {}, "x-field": "empty", "required": False},
                },
            },
            id="no-cascaded-properties",
        ),
        pytest.param(
            {
                "properties": {
                    "owner": {
                        "properties": {
                            "home.city": {"type": "string", "x-parents": ["home"]},
                            "name": "bad",
                        }
                    }
                }
            },
            {
                "properties": {
                    "owner.home.city": {
                        "type": "string",
                        "x-parents": ["owner", "home"],
                        "x-field": "city",
                        "required": False,
                    },
                    "owner.name": "bad",
                }
            },
            id="existing-parents",
        ),
        pytest.param(
            {"properties": {"owner": {"properties": {"city": {"type": "string", "x-parents": "home"}}}}},
            {
                "properties": {
                    "owner.city": {
                        "type": "string",
                        "x-parents": ["owner", "home"],
                        "x-field": "city",
                        "required": False,
                    },
                },
            },
            id="scalar-parents",
        ),
        pytest.param(
            {
                "$ref": "#/components/schemas/Owner",
                "x-reference": "Owner",
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "home": {
                        "$ref": "#/components/schemas/Address",
                        "type": "object",
                        "properties": {
                            "street": {"type": "string"},
                            "zip_code": {"$ref": "#/components/schemas/ZipCode", "type": "string"},
                        },
                    },
                },
            },
            {
                "$ref": "#/components/schemas/Owner",
                "x-reference": "Owner",
                "type": "object",
                "properties": {
                    "name": {"type": "string", "x-field": "name", "x-reference": "Owner", "required": False},
                    "home.street": {
                        "type": "string",
                        "x-field": "street",
                        "x-parents": ["home"],
                        "x-reference": "Address",
                        "required": False,
                    },
                    "home.zip_code": {
                        "$ref": "#/components/schemas/ZipCode",
                        "type": "string",
                        "x-field": "zip_code",
                        "x-parents": ["home"],
                        "x-reference": "ZipCode",
                        "required": False,
                    },
                },
            },
            id="lowest-ref",
        ),
        pytest.param(
            {
                "x-reference": "Owner",
                "properties": {
                    "home": {"type": "object", "properties": {"city": {"type": "string"}}},
                },
            },
            {
                "x-reference": "Owner",
                "properties": {
                    "home.city": {
                        "type": "string",
                        "x-field": "city",
                        "x-parents": ["home"],
                        "x-reference": "Owner",
                        "required": False,
                    },
                },
            },
            id="inherited-ref",
        ),
        pytest.param(
            {
                "type": "object",
                "readOnly": True,
                "example": {"name": "ada"},
                "additionalProperties": {"type": "string"},
                "properties": {
                    "id": {"type": "integer", "readOnly": False},
                    "owner": {
                        "type": "object",
                        "readOnly": False,
                        "properties": {
                            "name": {"type": "string"},
                            "home": {
                                "type": "object",
                                "properties": {"city": {"type": "string", "readOnly": False}},
                            },
                        },
                    },
                },
            },
            {
                "type": "object",
                "readOnly": True,
                "example": {"name": "ada"},
                "additionalProperties": {"type": "string", "readOnly": True},
                "properties": {
                    "id": {"type": "integer", "readOnly": True, "x-field": "id", "required": False},
                    "owner.name": {
                        "type": "string",
                        "readOnly": True,
                        "x-parents": ["owner"],
                        "x-field": "name",
                        "required": False,
                    },
                    "owner.home.city": {
                        "type": "string",
                        "readOnly": True,
                        "x-parents": ["owner", "home"],
                        "x-field": "city",
                        "required": False,
                    },
                },
            },
            id="read-only-propagates",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "owner": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "home": {
                                "type": "object",
                                "readOnly": True,
                                "properties": {
                                    "city": {"type": "string"},
                                    "zip": {"type": "string", "readOnly": False},
                                },
                            },
                        },
                    }
                },
            },
            {
                "type": "object",
                "properties": {
                    "owner.name": {
                        "type": "string",
                        "x-parents": ["owner"],
                        "x-field": "name",
                        "required": False,
                    },
                    "owner.home.city": {
                        "type": "string",
                        "readOnly": True,
                        "x-parents": ["owner", "home"],
                        "x-field": "city",
                        "required": False,
                    },
                    "owner.home.zip": {
                        "type": "string",
                        "readOnly": True,
                        "x-parents": ["owner", "home"],
                        "x-field": "zip",
                        "required": False,
                    },
                },
            },
            id="read-only-nested",
        ),
        pytest.param(
            {
                "type": "object",
                "readOnly": False,
                "properties": {
                    "id": {"type": "integer", "readOnly": True},
                    "name": {"type": "string"},
                    "title": {"type": "string", "readOnly": False},
                    "owner": {
                        "type": "object",
                        "readOnly": False,
                        "properties": {
                            "nickname": {"type": "string", "readOnly": True},
                            "alias": {"type": "string"},
                        },
                    },
                },
            },
            {
                "type": "object",
                "readOnly": False,
                "properties": {
                    "id": {"type": "integer", "readOnly": True, "x-field": "id", "required": False},
                    "name": {"type": "string", "x-field": "name", "required": False},
                    "title": {"type": "string", "readOnly": False, "x-field": "title", "required": False},
                    "owner.nickname": {
                        "type": "string",
                        "readOnly": True,
                        "x-parents": ["owner"],
                        "x-field": "nickname",
                        "required": False,
                    },
                    "owner.alias": {
                        "type": "string",
                        "x-parents": ["owner"],
                        "x-field": "alias",
                        "required": False,
                    },
                },
            },
            id="read-only-child-overrides",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "tags": {
                        "type": "array",
                        "readOnly": True,
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "readOnly": False},
                                "color": {"type": "string"},
                            },
                        },
                    },
                    "notes": {
                        "type": "array",
                        "readOnly": False,
                        "items": {
                            "type": "object",
                            "readOnly": True,
                            "properties": {"text": {"type": "string"}},
                        },
                    },
                    "labels": {
                        "type": "array",
                        "readOnly": False,
                        "items": {"type": "string", "readOnly": True},
                    },
                    "flags": {
                        "type": "array",
                        "readOnly": True,
                        "items": {"type": "boolean", "readOnly": False},
                    },
                    "scores": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "value": {"type": "number"},
                                "secret": {"type": "string", "readOnly": True},
                            },
                        },
                    },
                },
            },
            {
                "type": "object",
                "properties": {
                    "tags.name": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "name",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "tags.color": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "color",
                        "x-parents": ["tags"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "notes.text": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "text",
                        "x-parents": ["notes"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "labels": {
                        "type": "string",
                        "readOnly": True,
                        "x-collection": "array",
                        "x-field": "labels",
                        "required": False,
                    },
                    "flags": {
                        "type": "boolean",
                        "readOnly": True,
                        "x-collection": "array",
                        "x-field": "flags",
                        "required": False,
                    },
                    "scores.value": {
                        "type": "number",
                        "x-field": "value",
                        "x-parents": ["scores"],
                        "x-forced-single": True,
                        "required": False,
                    },
                    "scores.secret": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "secret",
                        "x-parents": ["scores"],
                        "x-forced-single": True,
                        "required": False,
                    },
                },
            },
            id="read-only-collection",
        ),
        pytest.param(
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "readOnly": True,
                        "oneOf": [
                            {"type": "string", "readOnly": False, "enum": ["open", "closed"]},
                            {"type": "integer"},
                        ],
                    },
                    "label": {
                        "readOnly": False,
                        "oneOf": [{"type": "string", "readOnly": True}],
                    },
                    "pet": {
                        "oneOf": [
                            {
                                "type": "object",
                                "readOnly": True,
                                "properties": {
                                    "name": {"type": "string"},
                                    "color": {"type": "string", "readOnly": False},
                                },
                            }
                        ]
                    },
                },
            },
            {
                "type": "object",
                "properties": {
                    "status": {
                        "description": "Current status",
                        "readOnly": True,
                        "type": "string",
                        "enum": ["open", "closed"],
                        "x-field": "status",
                        "required": False,
                    },
                    "label": {"type": "string", "readOnly": True, "x-field": "label", "required": False},
                    "pet.name": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "name",
                        "x-parents": ["pet"],
                        "required": False,
                    },
                    "pet.color": {
                        "type": "string",
                        "readOnly": True,
                        "x-field": "color",
                        "x-parents": ["pet"],
                        "required": False,
                    },
                },
            },
            id="read-only-one-of",
        ),
        pytest.param(
            {
                "readOnly": True,
                "allOf": [
                    {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "home": {
                                "type": "object",
                                "properties": {"city": {"type": "string", "readOnly": False}},
                            },
                        },
                    }
                ],
            },
            {
                "readOnly": True,
                "allOf": [
                    {
                        "type": "object",
                        "readOnly": True,
                        "properties": {
                            "name": {
                                "type": "string",
                                "readOnly": True,
                                "x-field": "name",
                                "required": False,
                            },
                            "home.city": {
                                "type": "string",
                                "readOnly": True,
                                "x-parents": ["home"],
                                "x-field": "city",
                                "required": False,
                            },
                        },
                    }
                ],
            },
            id="read-only-all-of",
        ),
    ],
)
def test_flatten_schema(schema: dict[str, Any] | None, expected: dict[str, Any]) -> None:
    flattened = flatten_schema(schema)
    assert expected == flattened


def test_flatten_schema_copies() -> None:
    schema = {
        "type": "object",
        "required": ["owner"],
        "properties": {
            "owner": {
                "type": "object",
                "required": ["name"],
                "properties": {"name": {"type": "string"}},
            }
        },
    }
    original = {
        "type": "object",
        "required": ["owner"],
        "properties": {
            "owner": {
                "type": "object",
                "required": ["name"],
                "properties": {"name": {"type": "string"}},
            }
        },
    }
    flattened = flatten_schema(schema)

    flattened["properties"]["owner.name"]["type"] = "integer"
    flattened["required"].append("extra")
    assert schema == original


@pytest.mark.parametrize(
    ["model", "expected"],
    [
        pytest.param({"type": "array"}, "array", id="simple"),
        pytest.param({"type": "number"}, None, id="type-str"),
        pytest.param({"type": {"array"}}, None, id="type-set"),
        pytest.param({"type": ["null", "array"]}, "array", id="list-null"),
        pytest.param({"type": ["foo", "array"]}, None, id="list-unknown"),
    ]
)
def test__collection_type(model: dict[str, Any], expected: str | None) -> None:
    assert expected == _collection_type(model)


@pytest.mark.parametrize(
    ["model", "force", "updated", "expected"],
    [
        pytest.param({}, True, {}, False, id="empty"),
        pytest.param({"type": "string"}, True, {"type": "string"}, False, id="no-update"),
        pytest.param({"type": "array"}, True, {"type": "array"}, False, id="no-item"),
        pytest.param(
            {"type": "array", "items": ["string"]},
            True,
            {"type": "array", "items": ["string"]},
            False,
            id="non-dict-items",
        ),
        pytest.param(
            {"type": "array", "items": {"type": "string"}, "description": "simple"},
            True,
            {"type": "string", "x-collection": "array", "description": "simple"},
            True,
            id="simple",
        ),
        pytest.param(
            {"type": "array", "items": {"oneOf": [{"type": "string"}, {"type": "number"}]}, "x-some": "value"},
            True,
            {"type": "string", "x-collection": "array", "x-some": "value"},
            True,
            id="one-of",
        ),
        pytest.param(
            {
                "type": "array",
                "items": {"properties": {"A": {"type": "string"}, "B": {"type": "number"}}},
                "x-some": "value",
            },
            True,
            {
                "x-some": "value",
                "x-forced-single": True,
                "properties": {"A": {"type": "string"}, "B": {"type": "number"}},
            },
            True,
            id="complex-single",
        ),
        pytest.param(
            {
                "type": "array",
                "items": {"properties": {"A": {"type": "string"}, "B": {"type": "number"}}},
                "x-some": "value",
            },
            False,
            {
                "x-some": "value",
                "x-collection": "array",
                "properties": {"A": {"type": "string"}, "B": {"type": "number"}},
            },
            True,
            id="complex-list",
        ),
    ]
)
def test_flatten_collection(model: dict[str, Any], force: bool, updated: dict[str, Any], expected: bool) -> None:
    assert expected == flatten_collection(model, force_single=force)
    assert model == updated


@pytest.mark.parametrize(
    ["schema", "expected"],
    [
        pytest.param({}, False, id="empty"),
        pytest.param({"type": {"foo": "bar"}}, False, id="dict"),
        pytest.param({"type": "object"}, False, id="single-complex"),
        pytest.param({"type": "number"}, True, id="single-simple"),
        pytest.param({"type": ["object", "boolean", "foo"]}, True, id="list-simple"),
        pytest.param({"type": ["object", "foo"]}, False, id="list-complex"),
    ]
)
def test_is_simple_type(schema: dict[str, Any], expected: bool) -> None:
    assert is_simple_type(schema) is expected


@pytest.mark.parametrize(
    ["model", "expected"],
    [
        pytest.param({}, False, id="empty"),
        pytest.param({"properties": {}}, False, id="dict-empty"),
        pytest.param({"properties": ["a"]}, False, id="prop-list"),
        pytest.param({"properties": {"a": {"type": "string"}}}, True, id="properties"),
        pytest.param({"items": {"type": "string"}}, False, id="items-simple"),
        pytest.param({"items": {"properties": {"a": {"type": "string"}}}}, True, id="items-complex"),
        pytest.param({"allOf": [{"type": "number"}]}, False, id="all-of-simple"),
        pytest.param({"allOf": [{"properties": {"a": {"type": "string"}}}]}, True, id="all-of-complex"),
    ],
)
def test__is_complex(model: dict[str, Any], expected: bool) -> None:
    assert _is_complex(model) is expected


@pytest.mark.parametrize(
    ["model", "updated", "expected"],
    [
        pytest.param({}, {}, False, id="empty"),
        pytest.param(
            {"anyOf": True},
            {"anyOf": True},
            False,
            id="bool",
        ),
        pytest.param(
            {"anyOf": []},
            {"anyOf": []},
            False,
            id="empty-list",
        ),
        pytest.param(
            {"anyOf": [1, True]},
            {"anyOf": [1, True]},
            False,
            id="non-dict",
        ),
        pytest.param(
            {"anyOf": [{"type": "number", "format": "int32"}, {"type": "string"}]},
            {"type": "number", "format": "int32"},
            True,
            id="non-complex",
        ),
        pytest.param(
            {
                "anyOf": [
                    {"type": "object", "properties": {"a": {"type": "string", "format": "datetime"}}},
                    {"properties": {"b": {"type": "number", "format": "uint32"}}},
                ],
            },
            {"type": "object", "properties": {"a": {"type": "string", "format": "datetime"}}},
            True,
            id="nested-complex",
        ),

    ],
)
def test_apply_any_of(model: dict[str, Any], updated: dict[str, Any], expected: bool) -> None:
    assert expected == apply_any_of(model)
    assert model == updated


@pytest.mark.parametrize(
    ["model", "updated", "expected"],
    [
        pytest.param({}, {}, False, id="empty"),
        pytest.param(
            {"oneOf": True},
            {"oneOf": True},
            False,
            id="bool",
        ),
        pytest.param(
            {"oneOf": []},
            {"oneOf": []},
            False,
            id="empty-list",
        ),
        pytest.param(
            {"oneOf": [1, True]},
            {"oneOf": [1, True]},
            False,
            id="non-dict",
        ),
        pytest.param(
            {"oneOf": [{"type": "number", "format": "int32"}, {"type": "string"}]},
            {"type": "string"},
            True,
            id="non-complex",
        ),
        pytest.param(
            {
                "oneOf": [
                    {"type": "object", "properties": {"a": {"type": "string", "format": "datetime"}}},
                    {"properties": {"b": {"type": "number", "format": "uint32"}}},
                ],
            },
            {"type": "object", "properties": {"a": {"type": "string", "format": "datetime"}}},
            True,
            id="nested-complex",
        ),
        pytest.param(
            {"oneOf": [{"type": "foo"}, {"type": "array", "items": {"type": "foo"}}]},
            {"type": "array", "items": {"type": "foo"}},
            True,
            id="complex-list",
        ),
    ],
)
def test_apply_one_of(model: dict[str, Any], updated: dict[str, Any], expected: bool) -> None:
    assert expected == apply_one_of(model)
    assert model == updated
