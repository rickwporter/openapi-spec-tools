from typing import Any

import pytest

from openapi_spec_tools.core.flatten import _collection_type
from openapi_spec_tools.core.flatten import _is_complex
from openapi_spec_tools.core.flatten import apply_any_of
from openapi_spec_tools.core.flatten import apply_one_of
from openapi_spec_tools.core.flatten import flatten_collection
from openapi_spec_tools.core.flatten import flatten_schema
from openapi_spec_tools.core.flatten import is_simple_type
from tests.constants import ADDITIONAL_PROPS
from tests.constants import ALL_OF
from tests.constants import ANY_OF
from tests.constants import COLLECT
from tests.constants import DESC
from tests.constants import ENUM
from tests.constants import FORMAT
from tests.constants import ITEMS
from tests.constants import MIN_ITEMS
from tests.constants import NULLABLE
from tests.constants import ONE_OF
from tests.constants import PROPS
from tests.constants import READ_ONLY
from tests.constants import REFS
from tests.constants import REQUIRED
from tests.constants import SINGLE
from tests.constants import TYPE
from tests.constants import X_FIELD
from tests.constants import X_PARENTS
from tests.constants import X_REF


@pytest.mark.parametrize(
    ["schema", "expected"],
    [
        pytest.param(None, {}, id="none"),
        pytest.param({}, {}, id="empty"),
        pytest.param(
            {TYPE: "object", PROPS: {"name": {TYPE: "string"}}, REQUIRED: ["name"]},
            {
                TYPE: "object",
                PROPS: {"name": {TYPE: "string", X_FIELD: "name", REQUIRED: True}},
                REQUIRED: ["name"],
            },
            id="plain",
        ),
        pytest.param(
            {
                TYPE: "object",
                DESC: "root",
                PROPS: {
                    "id": {TYPE: "integer"},
                    "owner": {
                        TYPE: "object",
                        DESC: "the owner",
                        PROPS: {"name": {TYPE: "string", DESC: "owner name"}},
                    },
                },
            },
            {
                TYPE: "object",
                DESC: "root",
                PROPS: {
                    "id": {TYPE: "integer", X_FIELD: "id", REQUIRED: False},
                    "owner.name": {
                        TYPE: "string",
                        DESC: "owner name",
                        X_PARENTS: ["owner"],
                        X_FIELD: "name",
                        REQUIRED: False,
                    },
                },
            },
            id="one-level",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["id", "owner", "missing"],
                PROPS: {
                    "id": {TYPE: "integer"},
                    "owner": {
                        TYPE: "object",
                        REQUIRED: ["name", "home"],
                        PROPS: {
                            "name": {TYPE: "string"},
                            "nickname": {TYPE: "string"},
                            "home": {
                                TYPE: "object",
                                REQUIRED: ["street"],
                                PROPS: {
                                    "street": {TYPE: "string"},
                                    "city": {TYPE: "string"},
                                },
                            },
                        },
                    },
                    "tag": {TYPE: "string"},
                },
            },
            {
                TYPE: "object",
                REQUIRED: ["id", "owner.name", "owner.home.street", "missing"],
                PROPS: {
                    "id": {TYPE: "integer", X_FIELD: "id", REQUIRED: True},
                    "owner.name": {TYPE: "string", X_PARENTS: ["owner"], X_FIELD: "name", REQUIRED: True},
                    "owner.nickname": {
                        TYPE: "string",
                        X_PARENTS: ["owner"],
                        X_FIELD: "nickname",
                        REQUIRED: False,
                    },
                    "owner.home.street": {
                        TYPE: "string",
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "street",
                        REQUIRED: True,
                    },
                    "owner.home.city": {
                        TYPE: "string",
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "city",
                        REQUIRED: False,
                    },
                    "tag": {TYPE: "string", X_FIELD: "tag", REQUIRED: False},
                },
            },
            id="nested-required",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["id"],
                PROPS: {
                    "id": {TYPE: "integer"},
                    "owner": {
                        TYPE: "object",
                        REQUIRED: ["name"],
                        PROPS: {"name": {TYPE: "string"}},
                    },
                },
            },
            {
                TYPE: "object",
                REQUIRED: ["id"],
                PROPS: {
                    "id": {TYPE: "integer", X_FIELD: "id", REQUIRED: True},
                    "owner.name": {TYPE: "string", X_PARENTS: ["owner"], X_FIELD: "name", REQUIRED: False},
                },
            },
            id="optional-parent",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["owner"],
                PROPS: {
                    "owner": {
                        TYPE: "object",
                        PROPS: {"name": {TYPE: "string"}},
                    }
                },
            },
            {
                TYPE: "object",
                REQUIRED: [],
                PROPS: {
                    "owner.name": {TYPE: "string", X_PARENTS: ["owner"], X_FIELD: "name", REQUIRED: False},
                },
            },
            id="required-parent-without-required-children",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "tags": {
                        TYPE: "array",
                        ITEMS: {
                            TYPE: "object",
                            REQUIRED: ["meta"],
                            PROPS: {
                                "meta": {
                                    TYPE: "object",
                                    REQUIRED: ["color"],
                                    PROPS: {"color": {TYPE: "string"}},
                                }
                            },
                        },
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "tags.meta.color": {
                        TYPE: "string",
                        X_PARENTS: ["tags", "meta"],
                        X_FIELD: "color",
                        SINGLE: True,
                        REQUIRED: False,
                    }
                },
            },
            id="items",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["tags"],
                PROPS: {
                    "id": {TYPE: "integer"},
                    "tags": {
                        TYPE: ["array", "null"],
                        ITEMS: {
                            TYPE: "object",
                            REQUIRED: ["name"],
                            PROPS: {
                                "name": {TYPE: "string"},
                                "color": {TYPE: "string"},
                                "home": {
                                    TYPE: "object",
                                    REQUIRED: ["city"],
                                    PROPS: {
                                        "city": {TYPE: "string"},
                                        "street": {TYPE: "string"},
                                    },
                                },
                            },
                        },
                    },
                    "labels": {TYPE: "array", ITEMS: {TYPE: "string"}},
                },
            },
            {
                TYPE: "object",
                REQUIRED: [],
                PROPS: {
                    "id": {TYPE: "integer", X_FIELD: "id", REQUIRED: False},
                    "tags.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "tags.color": {
                        TYPE: "string",
                        X_FIELD: "color",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "tags.home.city": {
                        TYPE: "string",
                        X_FIELD: "city",
                        X_PARENTS: ["tags", "home"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "tags.home.street": {
                        TYPE: "string",
                        X_FIELD: "street",
                        X_PARENTS: ["tags", "home"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "labels": {
                        TYPE: "string",
                        COLLECT: "array",
                        X_FIELD: "labels",
                        REQUIRED: False,
                    },
                },
            },
            id="complex-collection",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["id", "tags"],
                PROPS: {
                    "id": {TYPE: "integer"},
                    "tags": {
                        TYPE: "array",
                        MIN_ITEMS: 1,
                        ITEMS: {
                            TYPE: "object",
                            REQUIRED: ["name", "home"],
                            PROPS: {
                                "name": {TYPE: "string"},
                                "color": {TYPE: "string"},
                                "home": {
                                    TYPE: "object",
                                    REQUIRED: ["city"],
                                    PROPS: {
                                        "city": {TYPE: "string"},
                                        "street": {TYPE: "string"},
                                    },
                                },
                            },
                        },
                    },
                },
            },
            {
                TYPE: "object",
                REQUIRED: ["id", "tags.name", "tags.home.city"],
                PROPS: {
                    "id": {TYPE: "integer", X_FIELD: "id", REQUIRED: True},
                    "tags.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: True,
                    },
                    "tags.color": {
                        TYPE: "string",
                        X_FIELD: "color",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "tags.home.city": {
                        TYPE: "string",
                        X_FIELD: "city",
                        X_PARENTS: ["tags", "home"],
                        SINGLE: True,
                        REQUIRED: True,
                    },
                    "tags.home.street": {
                        TYPE: "string",
                        X_FIELD: "street",
                        X_PARENTS: ["tags", "home"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                },
            },
            id="required-collection-min-items",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["tags"],
                PROPS: {
                    "tags": {
                        TYPE: "array",
                        MIN_ITEMS: 0,
                        ITEMS: {
                            TYPE: "object",
                            REQUIRED: ["name"],
                            PROPS: {"name": {TYPE: "string"}},
                        },
                    }
                },
            },
            {
                TYPE: "object",
                REQUIRED: [],
                PROPS: {
                    "tags.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    }
                },
            },
            id="required-collection-min-items-zero",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "tags": {
                        TYPE: ["array", "null"],
                        MIN_ITEMS: 2,
                        ITEMS: {
                            TYPE: "object",
                            REQUIRED: ["name"],
                            PROPS: {"name": {TYPE: "string"}},
                        },
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "tags.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    }
                },
            },
            id="optional-collection-min-items",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "owner": {
                        TYPE: "object",
                        REQUIRED: ["tags"],
                        PROPS: {
                            "tags": {
                                TYPE: "array",
                                MIN_ITEMS: 1,
                                ITEMS: {
                                    TYPE: "object",
                                    REQUIRED: ["name"],
                                    PROPS: {"name": {TYPE: "string"}},
                                },
                            }
                        },
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "owner.tags.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["owner", "tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    }
                },
            },
            id="optional-parent-required-collection",
        ),
        pytest.param(
            {
                TYPE: "object",
                REQUIRED: ["pet"],
                PROPS: {
                    "pet": {
                        ONE_OF: [
                            {
                                TYPE: "array",
                                MIN_ITEMS: 1,
                                ITEMS: {
                                    TYPE: "object",
                                    REQUIRED: ["name"],
                                    PROPS: {
                                        "name": {TYPE: "string"},
                                        "color": {TYPE: "string"},
                                    },
                                },
                            },
                            {
                                TYPE: "object",
                                REQUIRED: "id",
                                PROPS: {
                                    "id": {TYPE: "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                TYPE: "object",
                REQUIRED: ["pet.name"],
                PROPS: {
                    "pet.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: True,
                    },
                    "pet.color": {
                        TYPE: "string",
                        X_FIELD: "color",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                },
            },
            id="required-oneOf-collection-min-items",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "pet": {
                        ONE_OF: [
                            {
                                TYPE: "array",
                                MIN_ITEMS: 1,
                                ITEMS: {
                                    TYPE: "object",
                                    REQUIRED: ["name"],
                                    PROPS: {"name": {TYPE: "string"}},
                                },
                            },
                            {
                                TYPE: "object",
                                REQUIRED: "id",
                                PROPS: {
                                    "id": {TYPE: "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "pet.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    }
                },
            },
            id="optional-oneOf-collection-min-items",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "labels": {TYPE: "array", DESC: "Names", ITEMS: {TYPE: "string"}},
                    "flags": {TYPE: "array", ITEMS: {TYPE: "boolean"}},
                    "scores": {TYPE: "array", ITEMS: {TYPE: "number", FORMAT: "double"}},
                    "ids": {TYPE: ["array", "null"], ITEMS: {TYPE: "integer", FORMAT: "int64"}},
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "labels": {
                        TYPE: "string",
                        DESC: "Names",
                        COLLECT: "array",
                        X_FIELD: "labels",
                        REQUIRED: False,
                    },
                    "flags": {
                        TYPE: "boolean",
                        COLLECT: "array",
                        X_FIELD: "flags",
                        REQUIRED: False,
                    },
                    "scores": {
                        TYPE: "number",
                        FORMAT: "double",
                        COLLECT: "array",
                        X_FIELD: "scores",
                        REQUIRED: False,
                    },
                    "ids": {
                        TYPE: "integer",
                        FORMAT: "int64",
                        COLLECT: "array",
                        X_FIELD: "ids",
                        REQUIRED: False,
                    },
                },
            },
            id="simple-array",
        ),
        pytest.param(
            {
                DESC: "A pet",
                ONE_OF: [
                    {
                        TYPE: "object",
                        REQUIRED: ["name"],
                        PROPS: {
                            "name": {TYPE: "string"},
                            "home": {TYPE: "object", PROPS: {"city": {TYPE: "string"}}},
                        },
                    },
                    {
                        TYPE: "object",
                        REQUIRED: "id",
                        PROPS: {
                            "id": {TYPE: "string"},
                        }
                    },
                ],
            },
            {
                DESC: "A pet",
                TYPE: "object",
                REQUIRED: ["name"],
                PROPS: {
                    "name": {TYPE: "string", X_FIELD: "name", REQUIRED: True},
                    "home.city": {
                        TYPE: "string",
                        X_FIELD: "city",
                        X_PARENTS: ["home"],
                        REQUIRED: False,
                    },
                },
            },
            id="oneOf",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        NULLABLE: True,
                        ONE_OF: [
                            {TYPE: "string", ENUM: ["open", "closed"]},
                            {TYPE: "integer"},
                        ],
                    },
                    "label": {
                        DESC: "outer",
                        ONE_OF: [{TYPE: "string", DESC: "inner"}],
                    },
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        NULLABLE: True,
                        TYPE: "string",
                        ENUM: ["open", "closed"],
                        X_FIELD: "status",
                        REQUIRED: False,
                    },
                    "label": {
                        DESC: "inner",
                        TYPE: "string",
                        X_FIELD: "label",
                        REQUIRED: False,
                    },
                },
            },
            id="oneOf-property",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "pet": {
                        ONE_OF: [
                            {
                                TYPE: "array",
                                ITEMS: {
                                    TYPE: "object",
                                    PROPS: {
                                        "name": {TYPE: "string"},
                                        "color": {TYPE: "string"},
                                    },
                                },
                            },
                            {
                                TYPE: "object",
                                REQUIRED: "id",
                                PROPS: {
                                    "id": {TYPE: "string"},
                                }
                            },
                        ]
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "pet.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "pet.color": {
                        TYPE: "string",
                        X_FIELD: "color",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                },
            },
            id="oneOf-collection",
        ),
        pytest.param({ONE_OF: []}, {ONE_OF: []}, id="empty-oneOf"),
        pytest.param(
            {
                DESC: "A pet",
                ANY_OF: [
                    {
                        TYPE: "object",
                        REQUIRED: ["name"],
                        PROPS: {
                            "name": {TYPE: "string"},
                            "home": {TYPE: "object", PROPS: {"city": {TYPE: "string"}}},
                        },
                    },
                    {TYPE: "string"},
                ],
            },
            {
                DESC: "A pet",
                TYPE: "object",
                REQUIRED: ["name"],
                PROPS: {
                    "name": {TYPE: "string", X_FIELD: "name", REQUIRED: True},
                    "home.city": {
                        TYPE: "string",
                        X_FIELD: "city",
                        X_PARENTS: ["home"],
                        REQUIRED: False,
                    },
                },
            },
            id="anyOf-complex",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        ANY_OF: [
                            {TYPE: "string", ENUM: ["open", "closed"]},
                            {TYPE: "integer"},
                        ],
                    },
                    "label": {
                        DESC: "outer",
                        ANY_OF: [
                            {
                                TYPE: "object",
                                PROPS: {"text": {TYPE: "string", DESC: "inner"}},
                            },
                            {TYPE: "string"},
                        ],
                    },
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        TYPE: "string",
                        ENUM: ["open", "closed"],
                        X_FIELD: "status",
                        REQUIRED: False,
                    },
                    "label.text": {
                        TYPE: "string",
                        DESC: "inner",
                        X_FIELD: "text",
                        X_PARENTS: ["label"],
                        REQUIRED: False,
                    },
                },
            },
            id="anyOf-property",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "pet": {
                        ANY_OF: [
                            {
                                TYPE: "array",
                                ITEMS: {
                                    TYPE: "object",
                                    PROPS: {
                                        "name": {TYPE: "string"},
                                        "color": {TYPE: "string"},
                                    },
                                },
                            },
                            {TYPE: "string"},
                        ]
                    },
                    "labels": {
                        ANY_OF: [
                            {TYPE: "array", ITEMS: {TYPE: "string"}},
                            {TYPE: "null"},
                        ]
                    },
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "pet.name": {
                        TYPE: "string",
                        X_FIELD: "name",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "pet.color": {
                        TYPE: "string",
                        X_FIELD: "color",
                        X_PARENTS: ["pet"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "labels": {
                        TYPE: "string",
                        COLLECT: "array",
                        X_FIELD: "labels",
                        REQUIRED: False,
                    },
                },
            },
            id="anyOf-collection",
        ),
        pytest.param({ANY_OF: []}, {ANY_OF: []}, id="empty-anyOf"),
        pytest.param(
            {
                READ_ONLY: True,
                ANY_OF: [
                    {
                        TYPE: "object",
                        PROPS: {
                            "name": {TYPE: "string"},
                            "color": {TYPE: "string", READ_ONLY: False},
                        },
                    },
                    {TYPE: "string"},
                ],
            },
            {
                READ_ONLY: True,
                TYPE: "object",
                PROPS: {
                    "name": {TYPE: "string", READ_ONLY: True, X_FIELD: "name", REQUIRED: False},
                    "color": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "color",
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-anyOf",
        ),
        pytest.param(
            {
                ALL_OF: [
                    {
                        TYPE: "object",
                        PROPS: {
                            "home": {TYPE: "object", PROPS: {"city": {TYPE: "string"}}}
                        },
                    }
                ]
            },
            {
                ALL_OF: [
                    {
                        TYPE: "object",
                        PROPS: {
                            "home.city": {
                                TYPE: "string",
                                X_PARENTS: ["home"],
                                X_FIELD: "city",
                                REQUIRED: False,
                            },
                        },
                    }
                ]
            },
            id="allOf",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "extra": {TYPE: "object", ADDITIONAL_PROPS: {TYPE: "string"}},
                    "empty": {TYPE: "object", PROPS: {}},
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "extra": {
                        TYPE: "object",
                        ADDITIONAL_PROPS: {TYPE: "string"},
                        X_FIELD: "extra",
                        REQUIRED: False,
                    },
                    "empty": {TYPE: "object", PROPS: {}, X_FIELD: "empty", REQUIRED: False},
                },
            },
            id="no-cascaded-properties",
        ),
        pytest.param(
            {
                PROPS: {
                    "owner": {
                        PROPS: {
                            "home.city": {TYPE: "string", X_PARENTS: ["home"]},
                            "name": "bad",
                        }
                    }
                }
            },
            {
                PROPS: {
                    "owner.home.city": {
                        TYPE: "string",
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "city",
                        REQUIRED: False,
                    },
                    "owner.name": "bad",
                }
            },
            id="existing-parents",
        ),
        pytest.param(
            {PROPS: {"owner": {PROPS: {"city": {TYPE: "string", X_PARENTS: "home"}}}}},
            {
                PROPS: {
                    "owner.city": {
                        TYPE: "string",
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "city",
                        REQUIRED: False,
                    },
                },
            },
            id="scalar-parents",
        ),
        pytest.param(
            {
                REFS: "#/components/schemas/Owner",
                X_REF: "Owner",
                TYPE: "object",
                PROPS: {
                    "name": {TYPE: "string"},
                    "home": {
                        REFS: "#/components/schemas/Address",
                        TYPE: "object",
                        PROPS: {
                            "street": {TYPE: "string"},
                            "zip_code": {REFS: "#/components/schemas/ZipCode", TYPE: "string"},
                        },
                    },
                },
            },
            {
                REFS: "#/components/schemas/Owner",
                X_REF: "Owner",
                TYPE: "object",
                PROPS: {
                    "name": {TYPE: "string", X_FIELD: "name", X_REF: "Owner", REQUIRED: False},
                    "home.street": {
                        TYPE: "string",
                        X_FIELD: "street",
                        X_PARENTS: ["home"],
                        X_REF: "Address",
                        REQUIRED: False,
                    },
                    "home.zip_code": {
                        REFS: "#/components/schemas/ZipCode",
                        TYPE: "string",
                        X_FIELD: "zip_code",
                        X_PARENTS: ["home"],
                        X_REF: "ZipCode",
                        REQUIRED: False,
                    },
                },
            },
            id="lowest-ref",
        ),
        pytest.param(
            {
                X_REF: "Owner",
                PROPS: {
                    "home": {TYPE: "object", PROPS: {"city": {TYPE: "string"}}},
                },
            },
            {
                X_REF: "Owner",
                PROPS: {
                    "home.city": {
                        TYPE: "string",
                        X_FIELD: "city",
                        X_PARENTS: ["home"],
                        X_REF: "Owner",
                        REQUIRED: False,
                    },
                },
            },
            id="inherited-ref",
        ),
        pytest.param(
            {
                TYPE: "object",
                READ_ONLY: True,
                "example": {"name": "ada"},
                ADDITIONAL_PROPS: {TYPE: "string"},
                PROPS: {
                    "id": {TYPE: "integer", READ_ONLY: False},
                    "owner": {
                        TYPE: "object",
                        READ_ONLY: False,
                        PROPS: {
                            "name": {TYPE: "string"},
                            "home": {
                                TYPE: "object",
                                PROPS: {"city": {TYPE: "string", READ_ONLY: False}},
                            },
                        },
                    },
                },
            },
            {
                TYPE: "object",
                READ_ONLY: True,
                "example": {"name": "ada"},
                ADDITIONAL_PROPS: {TYPE: "string", READ_ONLY: True},
                PROPS: {
                    "id": {TYPE: "integer", READ_ONLY: True, X_FIELD: "id", REQUIRED: False},
                    "owner.name": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_PARENTS: ["owner"],
                        X_FIELD: "name",
                        REQUIRED: False,
                    },
                    "owner.home.city": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "city",
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-propagates",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "owner": {
                        TYPE: "object",
                        PROPS: {
                            "name": {TYPE: "string"},
                            "home": {
                                TYPE: "object",
                                READ_ONLY: True,
                                PROPS: {
                                    "city": {TYPE: "string"},
                                    "zip": {TYPE: "string", READ_ONLY: False},
                                },
                            },
                        },
                    }
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "owner.name": {
                        TYPE: "string",
                        X_PARENTS: ["owner"],
                        X_FIELD: "name",
                        REQUIRED: False,
                    },
                    "owner.home.city": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "city",
                        REQUIRED: False,
                    },
                    "owner.home.zip": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_PARENTS: ["owner", "home"],
                        X_FIELD: "zip",
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-nested",
        ),
        pytest.param(
            {
                TYPE: "object",
                READ_ONLY: False,
                PROPS: {
                    "id": {TYPE: "integer", READ_ONLY: True},
                    "name": {TYPE: "string"},
                    "title": {TYPE: "string", READ_ONLY: False},
                    "owner": {
                        TYPE: "object",
                        READ_ONLY: False,
                        PROPS: {
                            "nickname": {TYPE: "string", READ_ONLY: True},
                            "alias": {TYPE: "string"},
                        },
                    },
                },
            },
            {
                TYPE: "object",
                READ_ONLY: False,
                PROPS: {
                    "id": {TYPE: "integer", READ_ONLY: True, X_FIELD: "id", REQUIRED: False},
                    "name": {TYPE: "string", X_FIELD: "name", REQUIRED: False},
                    "title": {TYPE: "string", READ_ONLY: False, X_FIELD: "title", REQUIRED: False},
                    "owner.nickname": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_PARENTS: ["owner"],
                        X_FIELD: "nickname",
                        REQUIRED: False,
                    },
                    "owner.alias": {
                        TYPE: "string",
                        X_PARENTS: ["owner"],
                        X_FIELD: "alias",
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-child-overrides",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "tags": {
                        TYPE: "array",
                        READ_ONLY: True,
                        ITEMS: {
                            TYPE: "object",
                            PROPS: {
                                "name": {TYPE: "string", READ_ONLY: False},
                                "color": {TYPE: "string"},
                            },
                        },
                    },
                    "notes": {
                        TYPE: "array",
                        READ_ONLY: False,
                        ITEMS: {
                            TYPE: "object",
                            READ_ONLY: True,
                            PROPS: {"text": {TYPE: "string"}},
                        },
                    },
                    "labels": {
                        TYPE: "array",
                        READ_ONLY: False,
                        ITEMS: {TYPE: "string", READ_ONLY: True},
                    },
                    "flags": {
                        TYPE: "array",
                        READ_ONLY: True,
                        ITEMS: {TYPE: "boolean", READ_ONLY: False},
                    },
                    "scores": {
                        TYPE: "array",
                        ITEMS: {
                            TYPE: "object",
                            PROPS: {
                                "value": {TYPE: "number"},
                                "secret": {TYPE: "string", READ_ONLY: True},
                            },
                        },
                    },
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "tags.name": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "name",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "tags.color": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "color",
                        X_PARENTS: ["tags"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "notes.text": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "text",
                        X_PARENTS: ["notes"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "labels": {
                        TYPE: "string",
                        READ_ONLY: True,
                        COLLECT: "array",
                        X_FIELD: "labels",
                        REQUIRED: False,
                    },
                    "flags": {
                        TYPE: "boolean",
                        READ_ONLY: True,
                        COLLECT: "array",
                        X_FIELD: "flags",
                        REQUIRED: False,
                    },
                    "scores.value": {
                        TYPE: "number",
                        X_FIELD: "value",
                        X_PARENTS: ["scores"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                    "scores.secret": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "secret",
                        X_PARENTS: ["scores"],
                        SINGLE: True,
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-collection",
        ),
        pytest.param(
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        READ_ONLY: True,
                        ONE_OF: [
                            {TYPE: "string", READ_ONLY: False, ENUM: ["open", "closed"]},
                            {TYPE: "integer"},
                        ],
                    },
                    "label": {
                        READ_ONLY: False,
                        ONE_OF: [{TYPE: "string", READ_ONLY: True}],
                    },
                    "pet": {
                        ONE_OF: [
                            {
                                TYPE: "object",
                                READ_ONLY: True,
                                PROPS: {
                                    "name": {TYPE: "string"},
                                    "color": {TYPE: "string", READ_ONLY: False},
                                },
                            }
                        ]
                    },
                },
            },
            {
                TYPE: "object",
                PROPS: {
                    "status": {
                        DESC: "Current status",
                        READ_ONLY: True,
                        TYPE: "string",
                        ENUM: ["open", "closed"],
                        X_FIELD: "status",
                        REQUIRED: False,
                    },
                    "label": {TYPE: "string", READ_ONLY: True, X_FIELD: "label", REQUIRED: False},
                    "pet.name": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "name",
                        X_PARENTS: ["pet"],
                        REQUIRED: False,
                    },
                    "pet.color": {
                        TYPE: "string",
                        READ_ONLY: True,
                        X_FIELD: "color",
                        X_PARENTS: ["pet"],
                        REQUIRED: False,
                    },
                },
            },
            id="read-only-one-of",
        ),
        pytest.param(
            {
                READ_ONLY: True,
                ALL_OF: [
                    {
                        TYPE: "object",
                        PROPS: {
                            "name": {TYPE: "string"},
                            "home": {
                                TYPE: "object",
                                PROPS: {"city": {TYPE: "string", READ_ONLY: False}},
                            },
                        },
                    }
                ],
            },
            {
                READ_ONLY: True,
                ALL_OF: [
                    {
                        TYPE: "object",
                        READ_ONLY: True,
                        PROPS: {
                            "name": {
                                TYPE: "string",
                                READ_ONLY: True,
                                X_FIELD: "name",
                                REQUIRED: False,
                            },
                            "home.city": {
                                TYPE: "string",
                                READ_ONLY: True,
                                X_PARENTS: ["home"],
                                X_FIELD: "city",
                                REQUIRED: False,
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
        TYPE: "object",
        REQUIRED: ["owner"],
        PROPS: {
            "owner": {
                TYPE: "object",
                REQUIRED: ["name"],
                PROPS: {"name": {TYPE: "string"}},
            }
        },
    }
    original = {
        TYPE: "object",
        REQUIRED: ["owner"],
        PROPS: {
            "owner": {
                TYPE: "object",
                REQUIRED: ["name"],
                PROPS: {"name": {TYPE: "string"}},
            }
        },
    }
    flattened = flatten_schema(schema)

    flattened[PROPS]["owner.name"][TYPE] = "integer"
    flattened[REQUIRED].append("extra")
    assert schema == original


@pytest.mark.parametrize(
    ["model", "expected"],
    [
        pytest.param({TYPE: "array"}, "array", id="simple"),
        pytest.param({TYPE: "number"}, None, id="type-str"),
        pytest.param({TYPE: {"array"}}, None, id="type-set"),
        pytest.param({TYPE: ["null", "array"]}, "array", id="list-null"),
        pytest.param({TYPE: ["foo", "array"]}, None, id="list-unknown"),
    ]
)
def test__collection_type(model: dict[str, Any], expected: str | None) -> None:
    assert expected == _collection_type(model)


@pytest.mark.parametrize(
    ["model", "force", "updated", "expected"],
    [
        pytest.param({}, True, {}, False, id="empty"),
        pytest.param({TYPE: "string"}, True, {TYPE: "string"}, False, id="no-update"),
        pytest.param({TYPE: "array"}, True, {TYPE: "array"}, False, id="no-item"),
        pytest.param(
            {TYPE: "array", ITEMS: ["string"]},
            True,
            {TYPE: "array", ITEMS: ["string"]},
            False,
            id="non-dict-items",
        ),
        pytest.param(
            {TYPE: "array", ITEMS: {TYPE: "string"}, DESC: "simple"},
            True,
            {TYPE: "string", COLLECT: "array", DESC: "simple"},
            True,
            id="simple",
        ),
        pytest.param(
            {TYPE: "array", ITEMS: {ONE_OF: [{TYPE: "string"}, {TYPE: "number"}]}, "x-some": "value"},
            True,
            {TYPE: "string", COLLECT: "array", "x-some": "value"},
            True,
            id="one-of",
        ),
        pytest.param(
            {
                TYPE: "array",
                ITEMS: {PROPS: {"A": {TYPE: "string"}, "B": {TYPE: "number"}}},
                "x-some": "value",
            },
            True,
            {
                "x-some": "value",
                SINGLE: True,
                PROPS: {"A": {TYPE: "string"}, "B": {TYPE: "number"}},
            },
            True,
            id="complex-single",
        ),
        pytest.param(
            {
                TYPE: "array",
                ITEMS: {PROPS: {"A": {TYPE: "string"}, "B": {TYPE: "number"}}},
                "x-some": "value",
            },
            False,
            {
                "x-some": "value",
                COLLECT: "array",
                PROPS: {"A": {TYPE: "string"}, "B": {TYPE: "number"}},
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
        pytest.param({TYPE: {"foo": "bar"}}, False, id="dict"),
        pytest.param({TYPE: "object"}, False, id="single-complex"),
        pytest.param({TYPE: "number"}, True, id="single-simple"),
        pytest.param({TYPE: ["object", "boolean", "foo"]}, True, id="list-simple"),
        pytest.param({TYPE: ["object", "foo"]}, False, id="list-complex"),
    ]
)
def test_is_simple_type(schema: dict[str, Any], expected: bool) -> None:
    assert is_simple_type(schema) is expected


@pytest.mark.parametrize(
    ["model", "expected"],
    [
        pytest.param({}, False, id="empty"),
        pytest.param({PROPS: {}}, False, id="dict-empty"),
        pytest.param({PROPS: ["a"]}, False, id="prop-list"),
        pytest.param({PROPS: {"a": {TYPE: "string"}}}, True, id="properties"),
        pytest.param({ITEMS: {TYPE: "string"}}, False, id="items-simple"),
        pytest.param({ITEMS: {PROPS: {"a": {TYPE: "string"}}}}, True, id="items-complex"),
        pytest.param({ALL_OF: [{TYPE: "number"}]}, False, id="all-of-simple"),
        pytest.param({ALL_OF: [{PROPS: {"a": {TYPE: "string"}}}]}, True, id="all-of-complex"),
    ],
)
def test__is_complex(model: dict[str, Any], expected: bool) -> None:
    assert _is_complex(model) is expected


@pytest.mark.parametrize(
    ["model", "updated", "expected"],
    [
        pytest.param({}, {}, False, id="empty"),
        pytest.param(
            {ANY_OF: True},
            {ANY_OF: True},
            False,
            id="bool",
        ),
        pytest.param(
            {ANY_OF: []},
            {ANY_OF: []},
            False,
            id="empty-list",
        ),
        pytest.param(
            {ANY_OF: [1, True]},
            {ANY_OF: [1, True]},
            False,
            id="non-dict",
        ),
        pytest.param(
            {ANY_OF: [{TYPE: "number", FORMAT: "int32"}, {TYPE: "string"}]},
            {TYPE: "number", FORMAT: "int32"},
            True,
            id="non-complex",
        ),
        pytest.param(
            {
                ANY_OF: [
                    {TYPE: "object", PROPS: {"a": {TYPE: "string", FORMAT: "datetime"}}},
                    {PROPS: {"b": {TYPE: "number", FORMAT: "uint32"}}},
                ],
            },
            {TYPE: "object", PROPS: {"a": {TYPE: "string", FORMAT: "datetime"}}},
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
            {ONE_OF: True},
            {ONE_OF: True},
            False,
            id="bool",
        ),
        pytest.param(
            {ONE_OF: []},
            {ONE_OF: []},
            False,
            id="empty-list",
        ),
        pytest.param(
            {ONE_OF: [1, True]},
            {ONE_OF: [1, True]},
            False,
            id="non-dict",
        ),
        pytest.param(
            {ONE_OF: [{TYPE: "number", FORMAT: "int32"}, {TYPE: "string"}]},
            {TYPE: "string"},
            True,
            id="non-complex",
        ),
        pytest.param(
            {
                ONE_OF: [
                    {TYPE: "object", PROPS: {"a": {TYPE: "string", FORMAT: "datetime"}}},
                    {PROPS: {"b": {TYPE: "number", FORMAT: "uint32"}}},
                ],
            },
            {TYPE: "object", PROPS: {"a": {TYPE: "string", FORMAT: "datetime"}}},
            True,
            id="nested-complex",
        ),
        pytest.param(
            {ONE_OF: [{TYPE: "foo"}, {TYPE: "array", ITEMS: {TYPE: "foo"}}]},
            {TYPE: "array", ITEMS: {TYPE: "foo"}},
            True,
            id="complex-list",
        ),
    ],
)
def test_apply_one_of(model: dict[str, Any], updated: dict[str, Any], expected: bool) -> None:
    assert expected == apply_one_of(model)
    assert model == updated
