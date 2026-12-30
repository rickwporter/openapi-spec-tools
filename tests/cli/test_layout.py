from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest import mock

import pytest
import typer
import yaml
from rich_objects import to_ascii

from openapi_spec_tools.cli.layout import TreeFormat
from openapi_spec_tools.cli.layout import layout_check_format
from openapi_spec_tools.cli.layout import layout_copy_operations
from openapi_spec_tools.cli.layout import layout_copy_properties
from openapi_spec_tools.cli.layout import layout_format
from openapi_spec_tools.cli.layout import layout_missing
from openapi_spec_tools.cli.layout import layout_operations
from openapi_spec_tools.cli.layout import layout_remove_deprecated
from openapi_spec_tools.cli.layout import layout_suggest
from openapi_spec_tools.cli.layout import layout_tree
from tests.helpers import StringIo
from tests.helpers import asset_filename

BAD_LAYOUT_FILE = asset_filename("layout_bad.yaml")

ERR_SUB_MISSIING ="""\
Missing sub-commands for:
    dog_shows
"""
ERR_SUB_UNUSED = """\
Unused sub-commands for:
    shelters
"""
ERR_SUB_ORDER = """\
Sub-commands are misordered:
    owners < pets_health
"""
ERR_MISSING_PROPS = """\
Sub-commands have missing properties:
    owners: description, operations
    veterinarians: add operationId, subcommandId, or reference, delete operationId, subcommandId, or reference
"""
ERR_EXTRA_PROPS ="""\
Commands have extra properties:
    walkers: foo, list: sna, show: another, thing
"""
ERR_OPS_DUPES = """\
Duplicate operations in sub-commands:
    shelters: list at 0, 2
"""
ERR_OPS_ORDER = """\
Sub-command operation orders should be:
    main: owners, pet, shows, vets, walkers
    pets: create, delete, examine, health, update
    shelters: list, list, rescue
"""
ERR_PAGINATION = """\
Pagination parameter errors:
    shelters.list: cannot have next URL in both header and body property
"""
ERR_HARDCODED = """\
Hardcoded parameter errors:
    pets_health.someOperation: index#0 missing value
"""


def args_disabled(updates: dict[str, Any]) -> dict[str, Any]:
    options = {
        "filename": BAD_LAYOUT_FILE,
        "references": False,
        "sub_order": False,
        "missing_props": False,
        "op_dups": False,
        "op_order": False,
        "pagination": False,
        "hardcoded": False,
    }

    values = options.copy()
    values.update(updates)
    return values


@pytest.mark.parametrize(
    ["layout_args", "message"],
    [
        pytest.param(
            {"filename":BAD_LAYOUT_FILE},
            "".join([
                ERR_SUB_MISSIING,
                ERR_SUB_UNUSED,
                ERR_SUB_ORDER,
                ERR_MISSING_PROPS,
                ERR_OPS_DUPES,
                ERR_OPS_ORDER,
                ERR_PAGINATION,
                ERR_HARDCODED,
            ]),
            id="default"
        ),
        pytest.param(
            {"filename":BAD_LAYOUT_FILE, "extra_props": True},
            "".join([
                ERR_SUB_MISSIING,
                ERR_SUB_UNUSED,
                ERR_SUB_ORDER,
                ERR_MISSING_PROPS,
                ERR_EXTRA_PROPS,
                ERR_OPS_DUPES,
                ERR_OPS_ORDER,
                ERR_PAGINATION,
                ERR_HARDCODED,
            ]),
            id="all"
        ),
        pytest.param(
            args_disabled({"references": True}),
            "".join([ERR_SUB_MISSIING, ERR_SUB_UNUSED]),
            id="references",
        ),
        pytest.param(
            args_disabled({"sub_order": True}),
            ERR_SUB_ORDER,
            id="sub-order",
        ),
        pytest.param(
            args_disabled({"missing_props": True}),
            ERR_MISSING_PROPS,
            id="ops-missing",
        ),
        pytest.param(
            args_disabled({"extra_props": True}),
            ERR_EXTRA_PROPS,
            id="ops-extra",
        ),
        pytest.param(
            args_disabled({"op_dups": True}),
            ERR_OPS_DUPES,
            id="ops-dupes",
        ),
        pytest.param(
            args_disabled({"op_order": True}),
            ERR_OPS_ORDER,
            id="ops-order",
        ),
        pytest.param(
            args_disabled({"pagination": True}),
            ERR_PAGINATION,
            id="pagination",
        ),
        pytest.param(
            args_disabled({"hardcoded": True}),
            ERR_HARDCODED,
            id="hardcoded",
        ),
    ]
)
def test_layout_check_format_failure(layout_args: dict[str, Any], message: str) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        with pytest.raises(typer.Exit) as err:
            layout_check_format(**layout_args)
        assert err.value.exit_code == 1
        output = mock_stdout.getvalue()
        assert message == output


def test_layout_check_format_success() -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        filename = asset_filename("layout_pets.yaml")
        layout_check_format(filename=filename, extra_props=True)
        output = mock_stdout.getvalue()
        assert f"No errors found in {filename}\n" == output

FULL_TEXT = """\
┏━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Command              ┃ Identifier            ┃ Help                       ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ main                 │ main                  │ Pet management application │
│   owners             │ owners                │ Keepers of the pets        │
│     create           │ createOwner           │                            │
│     delete           │ deleteOwner           │                            │
│     pets             │ listOwnerPets         │                            │
│     update           │ updateOwner           │                            │
│   pet                │ pets                  │ Manage your pets           │
│     create           │ createPets            │                            │
│     delete           │ deletePetById         │                            │
│     examine          │ pets_examine          │ Examine your pet           │
│       blood-pressure │ checkPetBloodPressure │                            │
│       heart-rate     │ checkPetHeartRate     │                            │
│     update           │ showPetById           │                            │
│   vets               │ veterinarians         │ Manage veterinarians       │
│     add              │ createVet             │                            │
│     delete           │ deleteVet             │                            │
└──────────────────────┴───────────────────────┴────────────────────────────┘
"""

PET_TEXT = """\
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Command            ┃ Identifier            ┃ Help             ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ pets               │ pets                  │ Manage your pets │
│   create           │ createPets            │                  │
│   delete           │ deletePetById         │                  │
│   examine          │ pets_examine          │ Examine your pet │
│     blood-pressure │ checkPetBloodPressure │                  │
│     heart-rate     │ checkPetHeartRate     │                  │
│   update           │ showPetById           │                  │
└────────────────────┴───────────────────────┴──────────────────┘
"""

EXAMINE_TEXT = """\
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Command          ┃ Identifier            ┃ Help             ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ pets_examine     │ pets_examine          │ Examine your pet │
│   blood-pressure │ checkPetBloodPressure │                  │
│   heart-rate     │ checkPetHeartRate     │                  │
└──────────────────┴───────────────────────┴──────────────────┘
"""
EXAMINE_JSON = """\
{
  "command": "pets_examine",
  "identifier": "pets_examine",
  "description": "Examine your pet",
  "children": [
    {
      "command": "blood-pressure",
      "identifier": "checkPetBloodPressure"
    },
    {
      "command": "heart-rate",
      "identifier": "checkPetHeartRate"
    }
  ]
}
"""
EXAMINE_YAML = """\
command: pets_examine
identifier: pets_examine
description: Examine your pet
children:
- command: blood-pressure
  identifier: checkPetBloodPressure
- command: heart-rate
  identifier: checkPetHeartRate
"""

@pytest.mark.parametrize(
    ["start", "style", "expected"],
    [
        pytest.param("main", TreeFormat.TEXT, FULL_TEXT, id="main"),
        pytest.param("pets", TreeFormat.TEXT, PET_TEXT, id="pets"),
        pytest.param("pets_examine", TreeFormat.TEXT, EXAMINE_TEXT, id="examine-text"),
        pytest.param("pets_examine", TreeFormat.JSON, EXAMINE_JSON, id="examine-json"),
        pytest.param("pets_examine", TreeFormat.YAML, EXAMINE_YAML, id="examine-yaml"),
    ]
)
def test_layout_tree(start: str | None, style: TreeFormat, expected: str) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_tree(asset_filename("layout_pets2.yaml"), start=start, style=style)

        output = mock_stdout.getvalue()
        assert to_ascii(output) == to_ascii(expected)


DEPTH_0_TEXT = """\
┏━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Command ┃ Identifier ┃ Help                       ┃
┡━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ main    │ main       │ Pet management application │
└─────────┴────────────┴────────────────────────────┘
"""
DEPTH_1_TEXT = """\
┏━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Command  ┃ Identifier    ┃ Help                       ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ main     │ main          │ Pet management application │
│   owners │ owners        │ Keepers of the pets        │
│   pet    │ pets          │ Manage your pets           │
│   vets   │ veterinarians │ Manage veterinarians       │
└──────────┴───────────────┴────────────────────────────┘
"""
DEPTH_2_TEXT = """\
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Command     ┃ Identifier    ┃ Help                       ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ main        │ main          │ Pet management application │
│   owners    │ owners        │ Keepers of the pets        │
│     create  │ createOwner   │                            │
│     delete  │ deleteOwner   │                            │
│     pets    │ listOwnerPets │                            │
│     update  │ updateOwner   │                            │
│   pet       │ pets          │ Manage your pets           │
│     create  │ createPets    │                            │
│     delete  │ deletePetById │                            │
│     examine │ pets_examine  │ Examine your pet           │
│     update  │ showPetById   │                            │
│   vets      │ veterinarians │ Manage veterinarians       │
│     add     │ createVet     │                            │
│     delete  │ deleteVet     │                            │
└─────────────┴───────────────┴────────────────────────────┘
"""
DEPTH_0_JSON = """\
{
  "command": "pets_examine",
  "identifier": "pets_examine",
  "description": "Examine your pet"
}
"""
DEPTH_1_JSON = """\
{
  "command": "main",
  "identifier": "main",
  "description": "Pet management application",
  "children": [
    {
      "command": "owners",
      "identifier": "owners",
      "description": "Keepers of the pets"
    },
    {
      "command": "pet",
      "identifier": "pets",
      "description": "Manage your pets"
    },
    {
      "command": "vets",
      "identifier": "veterinarians",
      "description": "Manage veterinarians"
    }
  ]
}
"""


@pytest.mark.parametrize(
    ["start", "style", "max_depth", "expected"],
    [
        pytest.param("main", TreeFormat.TEXT, 0, DEPTH_0_TEXT, id="depth=0"),
        pytest.param("main", TreeFormat.TEXT, 1, DEPTH_1_TEXT, id="depth=1"),
        pytest.param("main", TreeFormat.TEXT, 2, DEPTH_2_TEXT, id="depth=2"),
        pytest.param("pets_examine", TreeFormat.JSON, 0, DEPTH_0_JSON, id="json-depth=0"),
        pytest.param("main", TreeFormat.JSON, 1, DEPTH_1_JSON, id="json-depth=1"),
    ]
)
def test_layout_tree_max_depth(start: str, style: TreeFormat, max_depth: int, expected: str) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_tree(asset_filename("layout_pets2.yaml"), start=start, style=style, max_depth=max_depth)

        output = mock_stdout.getvalue()
        assert to_ascii(output) == to_ascii(expected)


LAYOUT_OPS_PET = """\
createPets
deletePetById
listPets
showPetById
"""
LAYOUT_OPS_CT_FULL = """\
audit_list
audit_retrieve
audit_summary_retrieve
backup_snapshot_create
environments_create
environments_destroy
environments_list
environments_partial_update
environments_pushes_list
environments_retrieve
environments_tags_create
environments_tags_destroy
environments_tags_list
environments_tags_partial_update
environments_tags_retrieve
environments_tags_update
environments_update
grants_create
grants_destroy
grants_list
grants_multi_destroy
grants_partial_update
grants_retrieve
grants_update
memberships_create
memberships_destroy
memberships_list
memberships_partial_update
memberships_retrieve
memberships_update
users_current_retrieve
users_destroy
users_list
users_retrieve
utils_generate_password_create
"""
LAYOUT_OPS_CT_ENV = """\
environments_create
environments_destroy
environments_list
environments_partial_update
environments_pushes_list
environments_retrieve
environments_tags_create
environments_tags_destroy
environments_tags_list
environments_tags_partial_update
environments_tags_retrieve
environments_tags_update
environments_update
"""

@pytest.mark.parametrize(
    ["filename", "start", "expected"],
    [
        pytest.param("layout_pets.yaml", "main", LAYOUT_OPS_PET, id="simple"),
        pytest.param("layout_cloudtruth.yaml", "main", LAYOUT_OPS_CT_FULL, id="subcommands"),
        pytest.param("layout_cloudtruth.yaml", "environments", LAYOUT_OPS_CT_ENV, id="start"),
    ]
)
def test_layout_operations(filename, start, expected) -> None:
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_operations(asset_filename(filename), start=start)

        output = mock_stdout.getvalue()
        assert to_ascii(output) == to_ascii(expected)


def test_layout_suggest():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    layout_suggest(asset_filename("pet.yaml"), layout_file.as_posix(), prefixes="/pets", indent=3)

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert 'main:' in text
    assert '\n   description: CLI to manage your application' in text
    assert 'name: create' in text
    assert '\n      operationId: createPets' in text
    assert 'name: list' in text
    assert 'operationId: listPets' in text
    assert 'name: show' in text
    assert 'operationId: showPetById' in text

    # modify the layout file
    data = yaml.safe_load(text)
    data['main']['description'] = "Updated CLI description"
    data['main']['operations'][0]['summaryFields'] = "short, brief"
    data['main']['operations'][1]['bugIds'] = "black-fly, gnat"
    layout_file.write_text(yaml.dump(data))

    layout_suggest(asset_filename("pet.yaml"), layout_file.as_posix(), prefixes="/pets", indent=3, update=True)

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert 'description: Updated CLI description' in text
    assert 'summaryFields:' in text
    assert '- short' in text
    assert '- brief' in text
    assert 'bugIds:' in text
    assert '- black-fly' in text
    assert '- gnat' in text

    # do it again without the update flag and see we lose the previous updates
    layout_suggest(asset_filename("pet.yaml"), layout_file.as_posix(), prefixes="/pets", indent=3, update=False)

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert 'description: Updated CLI description' not in text
    assert 'summaryFields:' not in text
    assert '- short' not in text
    assert '- brief' not in text
    assert 'bugIds:' not in text
    assert '- black-fly' not in text
    assert '- gnat' not in text


def test_layout_suggest_config():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    config_file = Path(directory.name) / "layout_config.yaml"
    config_file.write_text(
        "page_size_params: limit\nnext_headers: x-next\n",
        encoding="utf-8",
    )

    layout_suggest(
        asset_filename("pet.yaml"),
        layout_file.as_posix(),
        prefixes="/pets",
        indent=3,
        config_file=config_file.as_posix(),
    )

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert "pageSize: limit" in text
    assert "nextHeader: x-next" in text


def test_layout_suggest_prefix_from_config():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    config_file = Path(directory.name) / "layout_config.yaml"
    config_file.write_text("prefixes: /pets\n", encoding="utf-8")

    layout_suggest(
        asset_filename("pet.yaml"),
        layout_file.as_posix(),
        config_file=config_file.as_posix(),
    )

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert "subcommandId: pets" not in text
    assert "operationId: listPets" in text

    # a command-line prefix overrides the configuration file
    config_file.write_text("prefixes: /ignored\n", encoding="utf-8")
    layout_suggest(
        asset_filename("pet.yaml"),
        layout_file.as_posix(),
        prefixes="/pets",
        config_file=config_file.as_posix(),
    )

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert "subcommandId: pets" not in text
    assert "operationId: listPets" in text


def test_layout_suggest_config_extra_properties():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    config_file = Path(directory.name) / "layout_config.yaml"
    config_file.write_text("prefixes: /pets\nprefix: /ignored\n", encoding="utf-8")

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        layout_suggest(
            asset_filename("pet.yaml"),
            layout_file.as_posix(),
            config_file=config_file.as_posix(),
        )

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith("ERROR: invalid LayoutConfig with 1 error(s):")
    assert "prefix" in output
    assert "Extra inputs are not permitted" in output


def test_layout_suggest_config_extra_properties_disabled():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    config_file = Path(directory.name) / "layout_config.yaml"
    config_file.write_text("prefixes: /pets\nprefix: /ignored\n", encoding="utf-8")

    layout_suggest(
        asset_filename("pet.yaml"),
        layout_file.as_posix(),
        config_file=config_file.as_posix(),
        strict=False,
    )

    text = layout_file.read_text(encoding="utf-8", errors="ignore")
    assert "subcommandId: pets" not in text
    assert "operationId: listPets" in text


def test_layout_suggest_missing_config():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        layout_suggest(
            asset_filename("pet.yaml"),
            layout_file.as_posix(),
            config_file="missing-layout-config.yaml",
        )

    assert err.value.exit_code == 1
    assert mock_stdout.getvalue().startswith("ERROR: failed to find missing-layout-config.yaml")


@pytest.mark.parametrize(
    "properties",
    [
        pytest.param(["hidden_fields", "allowed_fields"], id="snake"),
        pytest.param(["hiddenFields", "allowedFields"], id="camel"),
        pytest.param(["hiddenFields", "allowed_fields"], id="mixed"),
    ]
)
def test_copy_layout_properties(properties):
    directory = TemporaryDirectory()
    final_file = Path(directory.name) / "final.yaml"
    src_file = asset_filename("layout_pets2.yaml")
    dst_file = asset_filename("layout_pets.yaml")

    # copy hidden and allowed fields, but no columns
    layout_copy_properties(
        source_file=src_file,
        dest_file=dst_file,
        properties=properties,
        out_file=final_file.as_posix(),
    )

    text = final_file.read_text(encoding="utf-8", errors="ignore")
    assert "hiddenFields:" in text
    assert "- sna" in text
    assert "- foo" in text
    assert "- bar" in text

    assert "allowedFields:" in text
    assert "- red-sox" in text
    assert "- bruins" in text

    assert "columns:" not in text
    assert "- east" not in text
    assert "- south" not in text
    assert "- north" not in text


def test_layout_copy_operations_none():
    directory = TemporaryDirectory()
    updated_file = Path(directory.name) / "layout.yaml"
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_copy_operations(
            asset_filename("layout_pets.yaml"),
            asset_filename("layout_pets.yaml"),
            out_file=updated_file.as_posix(),
        )

    assert "No missing operations found" in mock_stdout.getvalue()
    assert not updated_file.exists()


def test_layout_copy_operations_writes_missing_operations():
    directory = TemporaryDirectory()
    updated_file = Path(directory.name) / "layout.yaml"
    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_copy_operations(
            asset_filename("layout_pets2.yaml"),
            asset_filename("layout_pets.yaml"),
            out_file=updated_file.as_posix(),
            indent=2,
        )

    assert f"Added 8 operations to {updated_file.as_posix()}" in mock_stdout.getvalue()
    data = yaml.safe_load(updated_file.read_text(encoding="utf-8"))
    main_ops = {op["name"]: op for op in data["main"]["operations"]}
    assert main_ops["add"]["operationId"] == "createPets"
    assert main_ops["list"]["operationId"] == "listPets"
    assert main_ops["list"]["pagination"]["pageSize"] == "limit"
    assert data["main"]["description"] == "Manage pets"
    assert data["owners"]["description"] == "Keepers of the pets"
    assert {op["operationId"] for op in data["owners"]["operations"]} == {
        "createOwner",
        "deleteOwner",
        "listOwnerPets",
        "updateOwner",
    }
    assert {op["operationId"] for op in data["pets_examine"]["operations"]} == {
        "checkPetBloodPressure",
        "checkPetHeartRate",
    }
    assert {op["operationId"] for op in data["veterinarians"]["operations"]} == {
        "createVet",
        "deleteVet",
    }


def test_layout_copy_operations_in_place():
    directory = TemporaryDirectory()
    dest_file = Path(directory.name) / "layout.yaml"
    dest_file.write_text(Path(asset_filename("layout_pets.yaml")).read_text(encoding="utf-8"), encoding="utf-8")

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_copy_operations(
            asset_filename("layout_pets2.yaml"),
            dest_file.as_posix(),
        )

    assert f"Added 8 operations to {dest_file.as_posix()}" in mock_stdout.getvalue()
    text = dest_file.read_text(encoding="utf-8")
    assert "operationId: createOwner" in text
    assert "operationId: listPets" in text


UNREF_PETS_VETS_NORMAL = """\
owners
  - createOwner
  - deleteOwner
  - updateOwner
owners/pets
  - listOwnerPets
examine/bloodPressure
  - checkPetBloodPressure
examine/heartRate
  - checkPetHeartRate
version
  - appVersion
vets
  - createVet
  - deleteVet

Found 9 operations in 6 paths
"""

UNREF_PETS_VETS_FULL = """\
/owners
  - createOwner
/owners/{ownerId}
  - deleteOwner
  - updateOwner
/owners/{ownerId}/pets
  - listOwnerPets
/examine/bloodPressure
  - checkPetBloodPressure
/examine/heartRate
  - checkPetHeartRate
/version/
  - appVersion
/vets
  - createVet
/vets/{vetId}
  - deleteVet

Found 9 operations in 8 paths
"""


@pytest.mark.parametrize(
    ["layout_file", "oas_file", "full", "expected"],
    [
        pytest.param("layout_pets.yaml", "pet.yaml", True, "No unreferenced operations found\n", id="empty"),
        pytest.param("layout_pets.yaml", "pets_and_vets.yaml", False, UNREF_PETS_VETS_NORMAL, id="normal"),
        pytest.param("layout_pets.yaml", "pets_and_vets.yaml", True, UNREF_PETS_VETS_FULL, id="full"),
    ]
)
def test_layout_missing(layout_file, oas_file, full, expected):
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        lf_name = asset_filename(layout_file)
        layout_missing(lf_name, asset_filename(oas_file), full_path=full)
        result = mock_stdout.getvalue()
        assert expected == result


MISSING_DEPRECATED_SKIPPED = """\
owners
  - listOwners
  - deleteOwners

Found 2 operations in 1 paths
"""

MISSING_DEPRECATED_INCLUDED = """\
pets
  - deletePets
legacy
  - getLegacy
  - createLegacy
owners
  - listOwners
  - deleteOwners

Found 5 operations in 3 paths
"""


def test_layout_missing_deprecated():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    oas_file = Path(directory.name) / "oas.yaml"
    layout_file.write_text(
        "main:\n"
        "  description: Manage pets\n"
        "  operations:\n"
        "  - name: list\n"
        "    operationId: listPets\n",
        encoding="utf-8",
    )
    oas_file.write_text(
        "openapi: '3.0.0'\n"
        "info:\n"
        "  title: Pets\n"
        "  version: '1'\n"
        "paths:\n"
        "  /pets:\n"
        "    get:\n"
        "      operationId: listPets\n"
        "      responses:\n"
        "        '200':\n"
        "          description: ok\n"
        "    delete:\n"
        "      operationId: deletePets\n"
        "      deprecated: true\n"
        "      responses:\n"
        "        '204':\n"
        "          description: gone\n"
        "  /legacy:\n"
        "    get:\n"
        "      operationId: getLegacy\n"
        "      x-deprecated: 1.2.3\n"
        "      responses:\n"
        "        '200':\n"
        "          description: old\n"
        "    post:\n"
        "      operationId: createLegacy\n"
        "      deprecated: true\n"
        "      responses:\n"
        "        '201':\n"
        "          description: created\n"
        "  /owners:\n"
        "    get:\n"
        "      operationId: listOwners\n"
        "      responses:\n"
        "        '200':\n"
        "          description: owners\n"
        "    delete:\n"
        "      operationId: deleteOwners\n"
        "      x-deprecated: ''\n"
        "      responses:\n"
        "        '204':\n"
        "          description: gone\n",
        encoding="utf-8",
    )

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_missing(layout_file.as_posix(), oas_file.as_posix())
        assert MISSING_DEPRECATED_SKIPPED == mock_stdout.getvalue()

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_missing(layout_file.as_posix(), oas_file.as_posix(), include_deprecated=True)
        assert MISSING_DEPRECATED_INCLUDED == mock_stdout.getvalue()


def test_layout_remove_deprecated_none():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    oas_file = Path(directory.name) / "oas.yaml"
    updated_file = Path(directory.name) / "updated.yaml"
    layout_file.write_text(
        "main:\n"
        "  description: Manage pets\n"
        "  operations:\n"
        "  - name: list\n"
        "    operationId: listPets\n",
        encoding="utf-8",
    )
    oas_file.write_text(
        "openapi: '3.0.0'\n"
        "info:\n"
        "  title: Pets\n"
        "  version: '1'\n"
        "paths:\n"
        "  /pets:\n"
        "    get:\n"
        "      operationId: listPets\n"
        "      responses:\n"
        "        '200':\n"
        "          description: ok\n"
        "    delete:\n"
        "      operationId: deletePets\n"
        "      deprecated: true\n"
        "      responses:\n"
        "        '204':\n"
        "          description: gone\n",
        encoding="utf-8",
    )
    original = layout_file.read_text(encoding="utf-8")

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_remove_deprecated(
            layout_file.as_posix(),
            oas_file.as_posix(),
            out_file=updated_file.as_posix(),
        )

    assert "No deprecated operations found" in mock_stdout.getvalue()
    assert not updated_file.exists()
    assert layout_file.read_text(encoding="utf-8") == original


def test_layout_remove_deprecated_writes():
    directory = TemporaryDirectory()
    layout_file = asset_filename("layout_deprecated.yaml")
    oas_file = asset_filename("pet_deprecated.yaml")
    updated_file = Path(directory.name) / "updated.yaml"

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_remove_deprecated(
            layout_file,
            oas_file,
            out_file=updated_file.as_posix(),
            indent=2,
        )

    assert f"Removed 3 deprecated operations from {updated_file.as_posix()}" in mock_stdout.getvalue()
    assert "deletePets" in Path(layout_file).read_text(encoding="utf-8")
    data = yaml.safe_load(updated_file.read_text(encoding="utf-8"))
    assert [op["name"] for op in data["main"]["operations"]] == ["list", "owners"]
    assert data["main"]["operations"][0]["operationId"] == "listPets"
    assert data["main"]["operations"][0]["summaryFields"] == ["name"]
    assert data["main"]["operations"][1]["subcommandId"] == "owners"
    assert "legacy" not in data
    assert {op["operationId"] for op in data["owners"]["operations"]} == {"listOwners", "deleteOwners"}
    assert data["owners"]["description"] == "Keepers"


def test_layout_remove_deprecated_in_place():
    directory = TemporaryDirectory()
    layout_file = Path(directory.name) / "layout.yaml"
    layout_file.write_text(
        Path(asset_filename("layout_deprecated.yaml")).read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        layout_remove_deprecated(layout_file.as_posix(), asset_filename("pet_deprecated.yaml"))

    assert f"Removed 3 deprecated operations from {layout_file.as_posix()}" in mock_stdout.getvalue()
    data = yaml.safe_load(layout_file.read_text(encoding="utf-8"))
    assert "legacy" not in data
    assert {op.get("operationId") for op in data["main"]["operations"]} == {"listPets", None}
    assert {op["operationId"] for op in data["owners"]["operations"]} == {"listOwners", "deleteOwners"}


def test_layout_format():
    directory = TemporaryDirectory()
    dest_file = Path(directory.name) / "dest.yaml"
    source_file = Path(directory.name) / "source.yaml"
    source_file.write_text(Path(asset_filename("layout_pets.yaml")).read_text(encoding="utf-8"), encoding="utf-8")
    source_text = source_file.read_text(encoding="utf-8")

    # write to new location
    layout_format(source_file=source_file.as_posix(), out_file=dest_file.as_posix())
    first_text = dest_file.read_text(encoding="utf-8")
    assert first_text != source_text
    assert 4 == first_text.count("operationId:")

    # do it again with odd indent
    layout_format(source_file=source_file.as_posix(), out_file=dest_file.as_posix(), indent=8)
    last_text = dest_file.read_text(encoding="utf-8")
    assert last_text != first_text
    assert 4 == last_text.count("operationId:")

    # do it in place
    layout_format(source_file=source_file.as_posix(), indent=4)
    last_text = source_file.read_text(encoding="utf-8")
    assert last_text == first_text
    assert 4 == last_text.count("operationId:")
