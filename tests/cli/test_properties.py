from unittest import mock

import pytest
import typer
from rich_objects import to_ascii

from openapi_spec_tools.cli.arguments import ExpansionType
from openapi_spec_tools.cli.properties import PropertySource
from openapi_spec_tools.cli.properties import _expand_spec
from openapi_spec_tools.cli.properties import properties_list
from openapi_spec_tools.cli.properties import properties_show
from tests.constants import PATHS
from tests.helpers import StringIo
from tests.helpers import asset_filename
from tests.helpers import open_test_oas

MISC2_YAML = asset_filename("misc2.yaml")
PET_YAML = asset_filename("pet.yaml")
LEGEND = "'*' denotes a required value, and '+' denotes a read-only value"

PET_PROPERTIES = f"""\
Found 7 properties:
    code:
        component/schemas/Error*
    id:
        component/schemas/Pet*
    limit:
        parameter/listPets
    message:
        component/schemas/Error*
    name:
        component/schemas/Pet*
    petId:
        parameter/showPetById*
    tag:
        component/schemas/Pet
{LEGEND}
"""

MISC_PROPERTIES = f"""\
Found 12 properties:
    data:
        component/schemas/Wrapper
        response/getComposed
    extra:
        response/getComposed
    fromA:
        component/schemas/LoopA
    fromB:
        component/schemas/LoopB
    id:
        component/schemas/Pet
    limit:
        parameter/getComposed
    links:
        component/schemas/Wrapper
        response/getComposed
    name:
        component/schemas/Foo*
        component/schemas/Pet
    next:
        component/schemas/LinksPage
    page:
        parameter/getComposed
    species:
        response/getSomethingElse
    tag:
        component/schemas/ComposedPet*
{LEGEND}
"""


PET_MODELS = f"""\
Found 5 properties:
    code:
        component/schemas/Error*
    id:
        component/schemas/Pet*
    message:
        component/schemas/Error*
    name:
        component/schemas/Pet*
    tag:
        component/schemas/Pet
{LEGEND}
"""

PET_PARAMETERS = f"""\
Found 2 properties:
    limit:
        parameter/listPets
    petId:
        parameter/showPetById*
{LEGEND}
"""

MISC_RESPONSES = f"""\
Found 4 properties:
    data:
        response/getComposed
    extra:
        response/getComposed
    links:
        response/getComposed
    species:
        response/getSomethingElse
{LEGEND}
"""


@pytest.mark.parametrize(
    ["filename", "search", "source", "expected"],
    [
        pytest.param(PET_YAML, None, PropertySource.ALL, PET_PROPERTIES, id="all"),
        pytest.param(
            PET_YAML,
            "a",
            PropertySource.ALL,
            "Found 3 properties matching 'a':\n"
            "    message:\n"
            "        component/schemas/Error*\n"
            "    name:\n"
            "        component/schemas/Pet*\n"
            "    tag:\n"
            "        component/schemas/Pet\n"
            f"{LEGEND}\n",
            id="search",
        ),
        pytest.param(PET_YAML, "Elliot", PropertySource.ALL, "No properties found matching 'Elliot'\n", id="not-found"),
        pytest.param(MISC2_YAML, None, PropertySource.ALL, MISC_PROPERTIES, id="inline-bodies"),
        pytest.param(PET_YAML, None, PropertySource.COMPONENTS, PET_MODELS, id="components"),
        pytest.param(PET_YAML, None, PropertySource.PARAMETERS, PET_PARAMETERS, id="parameters"),
        pytest.param(PET_YAML, None, PropertySource.REQUESTS, "No properties found\n", id="requests"),
        pytest.param(MISC2_YAML, None, PropertySource.RESPONSES, MISC_RESPONSES, id="responses"),
    ],
)
def test_properties_list(
    filename: str,
    search: str | None,
    source: PropertySource,
    expected: str,
) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_list(filename, search, source)

        assert mock_stdout.getvalue() == expected


PET_REQUESTS_EXPANDED = f"""\
Found 3 properties:
    id:
        request/createPets*
    name:
        request/createPets*
    tag:
        request/createPets
{LEGEND}
"""

MISC_COMPONENTS_EXPANDED = f"""\
Found 8 properties:
    data:
        component/schemas/Wrapper
    fromA:
        component/schemas/LoopA
        component/schemas/LoopB
    fromB:
        component/schemas/LoopA
        component/schemas/LoopB
    id:
        component/schemas/ComposedPet
        component/schemas/Pet
    links:
        component/schemas/Wrapper
    name:
        component/schemas/ComposedPet*
        component/schemas/Foo*
        component/schemas/Pet
    next:
        component/schemas/LinksPage
    tag:
        component/schemas/ComposedPet*
{LEGEND}
"""

MISC_RESPONSES_FLATTENED = f"""\
Found 10 properties:
    data.id:
        response/getComposed
    data.name:
        response/getComposed
    extra:
        response/getComposed
    fromA:
        response/getComposedLoop
    fromB:
        response/getComposedLoop
    id:
        response/deleteSomethingElse
        response/getComposedModel
        response/getSomething
        response/postSomething
        response/putSomething
    links.next:
        response/getComposed
    name:
        response/deleteSomethingElse
        response/getComposedModel*
        response/getSomething
        response/postSomething
        response/putSomething
    species:
        response/getSomethingElse
    tag:
        response/getComposedModel*
{LEGEND}
"""

@pytest.mark.parametrize(
    ["filename", "source", "expansion", "expected"],
    [
        pytest.param(PET_YAML, PropertySource.REQUESTS, ExpansionType.EXPAND, PET_REQUESTS_EXPANDED, id="expand"),
        pytest.param(
            MISC2_YAML, PropertySource.COMPONENTS, ExpansionType.EXPAND, MISC_COMPONENTS_EXPANDED, id="expand-models",
        ),
        pytest.param(
            MISC2_YAML, PropertySource.RESPONSES, ExpansionType.FLATTEN, MISC_RESPONSES_FLATTENED, id="flatten",
        ),
    ],
)
def test_properties_list_expansion(
    filename: str,
    source: PropertySource,
    expansion: ExpansionType,
    expected: str,
) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_list(filename, None, source, expansion=expansion)

        assert mock_stdout.getvalue() == expected


def test_expand_spec_skips_non_operations() -> None:
    spec = open_test_oas("path_items.yaml")
    expanded = _expand_spec(spec, ExpansionType.EXPAND)

    original_path = spec[PATHS]["/pets"]
    expanded_path = expanded[PATHS]["/pets"]
    assert expanded_path["get"] != original_path["get"]
    for field in ("x-operation", "put", "trace"):
        assert expanded_path[field] == original_path[field]


def test_properties_list_expansion_skips_malformed(tmp_path) -> None:
    malformed = tmp_path / "malformed.yaml"
    malformed.write_text(
        "components:\n"
        "  schemas: 1\n"
        "  parameters:\n"
        "    Broken: 1\n"
        "paths:\n"
        "  /skip: nope\n"
        "  /pets:\n"
        "    summary: hi\n"
        "    parameters:\n"
        "    - 1\n"
        "    get:\n"
        "      operationId: listPets\n"
        "      responses: []\n",
        encoding="utf-8",
    )
    empty = tmp_path / "empty.yaml"
    empty.write_text("components: []\n", encoding="utf-8")

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_list(str(malformed), None, PropertySource.ALL, expansion=ExpansionType.EXPAND)
        properties_list(str(empty), None, PropertySource.ALL, expansion=ExpansionType.EXPAND)

        assert mock_stdout.getvalue() == "No properties found\nNo properties found\n"


def test_properties_list_marks_read_only(tmp_path) -> None:
    spec = tmp_path / "readonly.yaml"
    spec.write_text(
        "components:\n"
        "  schemas:\n"
        "    Pet:\n"
        "      type: object\n"
        "      required: [id]\n"
        "      properties:\n"
        "        id:\n"
        "          type: integer\n"
        "          readOnly: true\n"
        "        name:\n"
        "          type: string\n"
        "          readOnly: true\n"
        "paths: {}\n",
        encoding="utf-8",
    )
    expected = f"""\
Found 2 properties:
    id:
        component/schemas/Pet*+
    name:
        component/schemas/Pet+
{LEGEND}
"""

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_list(str(spec), None, PropertySource.COMPONENTS)
        properties_list(str(spec), None, PropertySource.COMPONENTS, read_only=True)
        properties_list(str(spec), None, PropertySource.COMPONENTS, required=True, read_only=True)
        properties_list(str(spec), None, PropertySource.COMPONENTS, read_only=False)

        assert mock_stdout.getvalue() == (
            expected
            + f"""\
Found 2 properties read_only='True':
    id:
        component/schemas/Pet*+
    name:
        component/schemas/Pet+
{LEGEND}
Found 1 properties required='True', read_only='True':
    id:
        component/schemas/Pet*+
{LEGEND}
No properties found read_only='False'
"""
        )


PET_INTEGERS = f"""\
Found 3 properties type='integer':
    code:
        component/schemas/Error*
    id:
        component/schemas/Pet*
    limit:
        parameter/listPets
{LEGEND}
"""

PET_REQUIRED = f"""\
Found 5 properties required='True':
    code:
        component/schemas/Error*
    id:
        component/schemas/Pet*
    message:
        component/schemas/Error*
    name:
        component/schemas/Pet*
    petId:
        parameter/showPetById*
{LEGEND}
"""

PET_OPTIONAL = f"""\
Found 2 properties required='False':
    limit:
        parameter/listPets
    tag:
        component/schemas/Pet
{LEGEND}
"""

PET_STRING_REQUIRED = f"""\
Found 3 properties type='string', required='True':
    message:
        component/schemas/Error*
    name:
        component/schemas/Pet*
    petId:
        parameter/showPetById*
{LEGEND}
"""

MISC_REQUIRED = f"""\
Found 2 properties required='True':
    name:
        component/schemas/Foo*
    tag:
        component/schemas/ComposedPet*
{LEGEND}
"""

MISC_STRINGS = f"""\
Found 6 properties type='string':
    extra:
        response/getComposed
    fromA:
        component/schemas/LoopA
    name:
        component/schemas/Pet
    next:
        component/schemas/LinksPage
    species:
        response/getSomethingElse
    tag:
        component/schemas/ComposedPet*
{LEGEND}
"""

MISC_NULLABLE_STRINGS = f"""\
Found 1 properties type='string|null':
    name:
        component/schemas/Foo*
{LEGEND}
"""


@pytest.mark.parametrize(
    ["filename", "type_", "required", "read_only", "expected"],
    [
        pytest.param(PET_YAML, "integer", None, None, PET_INTEGERS, id="type"),
        pytest.param(
            PET_YAML,
            "Integer",
            None,
            None,
            PET_INTEGERS.replace("type='integer'", "type='Integer'"),
            id="type-case",
        ),
        pytest.param(PET_YAML, "boolean", None, None, "No properties found type='boolean'\n", id="type-missing"),
        pytest.param(PET_YAML, None, True, None, PET_REQUIRED, id="required"),
        pytest.param(PET_YAML, None, False, None, PET_OPTIONAL, id="optional"),
        pytest.param(
            PET_YAML,
            None,
            None,
            False,
            PET_PROPERTIES.replace("Found 7 properties:", "Found 7 properties read_only='False':"),
            id="not-read-only",
        ),
        pytest.param(PET_YAML, None, None, True, "No properties found read_only='True'\n", id="read-only-missing"),
        pytest.param(PET_YAML, "string", True, None, PET_STRING_REQUIRED, id="type-and-required"),
        pytest.param(MISC2_YAML, None, True, None, MISC_REQUIRED, id="required-subset"),
        pytest.param(MISC2_YAML, "string", None, None, MISC_STRINGS, id="type-subset"),
        pytest.param(MISC2_YAML, "string|null", None, None, MISC_NULLABLE_STRINGS, id="nullable-type"),
    ],
)
def test_properties_list_filters(
    filename: str,
    type_: str | None,
    required: bool | None,
    read_only: bool | None,
    expected: str,
) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_list(filename, None, PropertySource.ALL, type_, required, read_only)

        assert mock_stdout.getvalue() == expected


def _ascii_lines(text: str) -> str:
    return "\n".join(line.rstrip() for line in to_ascii(text).splitlines())


PET_NAME_SHOW = """\
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent                ┃ Type   ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ component/schemas/Pet │ string │ yes      │           │
└───────────────────────┴────────┴──────────┴───────────┘
Found 1 references for name
"""

MISC_NAME_SHOW = """\
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent                ┃ Type        ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ component/schemas/Foo │ string|null │ yes      │           │
│ component/schemas/Pet │ string      │          │           │
└───────────────────────┴─────────────┴──────────┴───────────┘
Found 2 references for name
"""

PET_NAME_REQUEST_SHOW = """\
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent             ┃ Type   ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ request/createPets │ string │ yes      │           │
└────────────────────┴────────┴──────────┴───────────┘
Found 1 references for name
"""

MISC_DATA_COMPONENT_SHOW = """\
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent                    ┃ Type  ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ component/schemas/Wrapper │ array │          │           │
└───────────────────────────┴───────┴──────────┴───────────┘
Found 1 references for data
"""

MISC_DATA_RESPONSE_SHOW = """\
┏━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent               ┃ Type  ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ response/getComposed │ array │          │           │
└──────────────────────┴───────┴──────────┴───────────┘
Found 1 references for data
"""


@pytest.mark.parametrize(
    ["filename", "property_name", "source", "expansion", "expected"],
    [
        pytest.param(PET_YAML, "name", PropertySource.ALL, ExpansionType.NONE, PET_NAME_SHOW, id="one"),
        pytest.param(MISC2_YAML, "name", PropertySource.ALL, ExpansionType.NONE, MISC_NAME_SHOW, id="several"),
        pytest.param(
            PET_YAML,
            "name",
            PropertySource.REQUESTS,
            ExpansionType.EXPAND,
            PET_NAME_REQUEST_SHOW,
            id="expanded-request",
        ),
        pytest.param(
            MISC2_YAML,
            "data",
            PropertySource.COMPONENTS,
            ExpansionType.NONE,
            MISC_DATA_COMPONENT_SHOW,
            id="components",
        ),
        pytest.param(
            MISC2_YAML,
            "data",
            PropertySource.RESPONSES,
            ExpansionType.NONE,
            MISC_DATA_RESPONSE_SHOW,
            id="responses",
        ),
    ],
)
def test_properties_show(
    filename: str,
    property_name: str,
    source: PropertySource,
    expansion: ExpansionType,
    expected: str,
) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_show(filename, property_name, source, expansion)

        assert _ascii_lines(mock_stdout.getvalue()) == _ascii_lines(expected)


@pytest.mark.parametrize(
    ["filename", "property_name", "source"],
    [
        pytest.param(PET_YAML, "missing", PropertySource.ALL, id="missing"),
        pytest.param(PET_YAML, "name", PropertySource.PARAMETERS, id="other-source"),
        pytest.param(PET_YAML, "Name", PropertySource.ALL, id="case"),
    ],
)
def test_properties_show_missing(filename: str, property_name: str, source: PropertySource) -> None:
    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        with pytest.raises(typer.Exit) as err:
            properties_show(filename, property_name, source)

        assert err.value.exit_code == 1
        assert mock_stdout.getvalue() == f"ERROR: failed to find {property_name}\n"


def test_properties_show_same_parent_different_types(tmp_path) -> None:
    spec = tmp_path / "types.yaml"
    spec.write_text(
        "components:\n"
        "  schemas:\n"
        "    Thing:\n"
        "      type: object\n"
        "      properties:\n"
        "        value:\n"
        "          type: string\n"
        "      allOf:\n"
        "        - type: object\n"
        "          properties:\n"
        "            value:\n"
        "              type: integer\n"
        "              readOnly: true\n"
        "paths: {}\n",
        encoding="utf-8",
    )
    expected = """\
┏━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Parent                  ┃ Type    ┃ Required ┃ Read-only ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━┩
│ component/schemas/Thing │ string  │          │           │
│ component/schemas/Thing │ integer │          │ yes       │
└─────────────────────────┴─────────┴──────────┴───────────┘
Found 2 references for value
"""

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        properties_show(str(spec), "value")

        assert _ascii_lines(mock_stdout.getvalue()) == _ascii_lines(expected)
