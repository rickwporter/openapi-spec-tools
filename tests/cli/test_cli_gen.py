from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import pytest
import typer
import yaml

from openapi_spec_tools.cli.cli_gen import TreeDisplay
from openapi_spec_tools.cli.cli_gen import generate_check_missing
from openapi_spec_tools.cli.cli_gen import generate_cli
from openapi_spec_tools.cli.cli_gen import generate_unreferenced
from openapi_spec_tools.cli.cli_gen import show_cli_tree
from openapi_spec_tools.cli.cli_gen import trim_oas
from openapi_spec_tools.cli.cli_gen import update_layout
from tests.cli.cli_gen_output import P_V_ALL
from tests.cli.cli_gen_output import P_V_MID
from tests.cli.cli_gen_output import P_V_PETS
from tests.cli.cli_gen_output import P_V_SHALLOW
from tests.cli.cli_gen_output import PET_ADD
from tests.cli.cli_gen_output import PET_ALL
from tests.cli.cli_gen_output import PET_FUNC
from tests.cli.cli_gen_output import PET_HELP
from tests.cli.cli_gen_output import PET_OP
from tests.cli.cli_gen_output import PET_PATH
from tests.cli.helpers import DUPLICATE_ERRORS
from tests.cli.helpers import read_text
from tests.helpers import StringIo
from tests.helpers import asset_filename


@pytest.mark.parametrize(
    ["code_dir", "test_dir", "include_tests", "expected_code", "expected_test"],
    [
        pytest.param(None, None, True, "my_cli_pkg", "tests", id="basic"),
        pytest.param(None, None, False, "my_cli_pkg", "tests", id="no-tests"),
        pytest.param("sna", "foo", True, "sna", "foo", id="overrides"),
        pytest.param("sna", "foo", False, "sna", "foo", id="untested-overrides"),
    ],
)
def test_cli_generate_success(code_dir, test_dir, include_tests, expected_code, expected_test):
    layout_file = asset_filename("layout_pets.yaml")
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_cli_pkg"
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    code_path = Path(base_dir, code_dir).as_posix() if code_dir else None
    test_path = Path(base_dir, test_dir).as_posix() if test_dir else None

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        generate_cli(
            oas_file,
            pkg_name,
            layout_file=layout_file,
            project_dir=directory.name,
            code_dir=code_path,
            test_dir=test_path,
            include_tests=include_tests
        )
        assert "Generated files\n" == mock_stdout.getvalue()

    # NOTE: just check some basics here -- more detailed checks elsewhere
    path = Path(directory.name) / expected_code
    file = path / "main.py"
    assert file.exists()

    text = file.read_text()
    assert "#!/usr/bin/env python3" in text
    assert f"Copyright {datetime.now().year}" in text
    assert "from typing import Annotated" in text
    assert 'app = typer.Typer(no_args_is_help=True, help="Manage pets")' in text
    assert 'if __name__ == "__main__":' in text

    filenames = {i.name for i in path.iterdir()}
    expected = {
        "__init__.py",
        "_arguments.py",
        "_constants.py",
        "_display.py",
        "_exceptions.py",
        "_json.py",
        "_logging.py",
        "_requests.py",
        "_tree.py",
        "main.py",
        "tree.yaml",
    }
    assert filenames == expected

    path = Path(directory.name) / expected_test
    if not include_tests:
        assert not path.exists()
    else:
        filenames = {i.name for i in path.iterdir()}
        expected = {
            "__init__.py",
            "test_display.py",
            "test_exceptions.py",
            "test_json.py",
            "test_logging.py",
            "test_main.py",
            "test_requests.py",
            "test_tree.py",
        }
        assert filenames == expected


def test_cli_generate_success_copyright(temp_working_dir):
    layout_file = asset_filename("layout_pets.yaml")
    oas_file = asset_filename("pet2.yaml")

    pkg_name = "my_cli_pkg"
    base_dir = Path(temp_working_dir)

    # create the copyright file
    copyright_text = "# Simple copyright message"
    copyright_file = base_dir / "copyright.txt"
    copyright_file.write_bytes(copyright_text.encode(encoding="utf-8"))

    # create the config file which references the copyright file
    config_file = base_dir / "config.yaml"
    config = {"copyright": copyright_file.name}
    config_file.write_text(yaml.dump(config, indent=4))

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        generate_cli(
            oas_file,
            pkg_name,
            layout_file=layout_file,
            project_dir=base_dir.as_posix(),
            include_tests=True,
            config_file=config_file.as_posix()
        )
        assert "Generated files\n" == mock_stdout.getvalue()

    filenames = {
        "_arguments.py",
        "_constants.py",
        "_display.py",
        "_exceptions.py",
        "_json.py",
        "_logging.py",
        "_requests.py",
        "_tree.py",
        "main.py",
        "tree.yaml",
    }
    path = base_dir / pkg_name
    for fname in filenames:
        file = path / fname
        text = read_text(file.as_posix())
        assert copyright_text in text

    filenames = {
        "test_display.py",
        "test_exceptions.py",
        "test_json.py",
        "test_logging.py",
        "test_main.py",
        "test_requests.py",
        "test_tree.py",
    }
    path = base_dir / "tests"
    for fname in filenames:
        file = path / fname
        text = read_text(file.as_posix())
        assert copyright_text in text


def test_cli_generate_success_no_layout():
    oas_file = asset_filename("pet2.yaml")

    pkg_name = "my_cli_pkg"
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    code_dir = base_dir / "other_location"
    test_dir = base_dir / "where" / "my" / "tests" / "live"

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        generate_cli(
            oas_file,
            pkg_name,
            code_dir=code_dir.as_posix(),
            test_dir=test_dir.as_posix(),
            include_tests=True,
            prefixes="/pets"
        )
        text = mock_stdout.getvalue()
        assert "Generated layout -- equivalent can be saved using 'layout suggest'" in text
        assert "Generated files" in text

    filenames = {
        "__init__.py",
        "_arguments.py",
        "_constants.py",
        "_display.py",
        "_exceptions.py",
        "_json.py",
        "_logging.py",
        "_requests.py",
        "_tree.py",
        "main.py",
        "tree.yaml",
    }
    found = {item.name for item in code_dir.iterdir()}
    assert filenames == found

    test_files = {
        '__init__.py',
        'test_display.py',
        'test_exceptions.py',
        'test_json.py',
        'test_logging.py',
        'test_main.py',
        'test_requests.py',
        'test_tree.py'
    }
    found = {item.name for item in test_dir.iterdir()}
    assert test_files == found


@pytest.mark.parametrize(
    ["code_dir", "test_dir", "include_tests", "error"],
    [
        pytest.param(
            None,
            "foo",
            False,
            (
                "Must provide code directory using either `--project-dir` (which "
                "uses package name), or `--code-dir`\n"
            ),
            id="no-code",
        ),
        pytest.param(
            "sna",
            None,
            True,
            (
                "Must provide test directory using either `--project-dir` (which uses "
                "tests sub-directory), or `--tests-dir`\n"
            ),
            id="no-test",
        ),
    ]
)
def test_cli_generate_location_errors(code_dir, test_dir, include_tests, error):
    layout_file = asset_filename("layout_pets.yaml")
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_cli_pkg"

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as context,

    ):
        generate_cli(
            oas_file,
            pkg_name,
            layout_file=layout_file,
            code_dir=code_dir,
            test_dir=test_dir,
            include_tests=include_tests,
        )
        ex = context.value
        assert ex.exit_code == 1
        assert error == mock_stdout.getvalue()


def test_cli_generate_failure():
    layout_file = asset_filename("layout_pets2.yaml")
    oas_file = asset_filename("pet.yaml")
    pkg_name = "my_cli_pkg"
    directory = TemporaryDirectory()
    message = """\
Commands with missing operations:
    owners: createOwner, deleteOwner, listOwnerPets, updateOwner
    pets: deletePetById
    veterinarians: createVet, deleteVet
"""

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as context,
    ):
        generate_cli(oas_file, pkg_name, layout_file, directory.name)
        ex = context.value
        assert ex.exit_code == 1
        assert message == mock_stdout.getvalue()


def test_cli_check_failure():
    layout_file = asset_filename("layout_pets2.yaml")
    oas_file = asset_filename("pet.yaml")
    message = """\
Commands with missing operations:
    owners: createOwner, deleteOwner, listOwnerPets, updateOwner
    pets: deletePetById
    veterinarians: createVet, deleteVet
"""

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as context,
    ):
        generate_check_missing(layout_file, oas_file)
        ex = context.value
        assert ex.exit_code == 1
        assert message == mock_stdout.getvalue()


def test_cli_check_success():
    layout_file = asset_filename("layout_pets.yaml")
    oas_file = asset_filename("pet2.yaml")

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        generate_check_missing(layout_file, oas_file)
        assert f"All operations in {layout_file} found in {oas_file}\n" == mock_stdout.getvalue()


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
def test_unreferenced(layout_file, oas_file, full, expected):
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        lf_name = asset_filename(layout_file)
        generate_unreferenced(lf_name, asset_filename(oas_file), full_path=full)
        result = mock_stdout.getvalue()
        assert expected == result


@pytest.mark.parametrize(
    ["layout_file", "oas_file", "start", "display", "depth", "search", "expected"],
    [
        pytest.param(
            "layout_operationless.yaml",
            "pet2.yaml",
            "hospital",
            TreeDisplay.ALL,
            10,
            None,
            "No operations or sub-commands found\n",
            id="empty",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.ALL, 10, None, PET_ALL, id="all",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.HELP, 10, None, PET_HELP, id="help",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.FUNCTION, 10, None, PET_FUNC, id="func",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.OPERATION, 10, None, PET_OP, id="operation",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.PATH, 10, None, PET_PATH, id="path",
        ),
        pytest.param(
            "layout_pets2.yaml", "pets_and_vets.yaml", "main", TreeDisplay.ALL, 10, None, P_V_ALL, id="complete",
        ),
        pytest.param(
            "layout_pets2.yaml", "pets_and_vets.yaml", "pets", TreeDisplay.OPERATION, 10, "", P_V_PETS, id="alt-start",
        ),
        pytest.param(
            "layout_pets2.yaml", "pets_and_vets.yaml", "main", TreeDisplay.OPERATION, 0, "", P_V_SHALLOW, id="depth=0",
        ),
        pytest.param(
            "layout_pets2.yaml", "pets_and_vets.yaml", "main", TreeDisplay.OPERATION, 1, None, P_V_MID, id="depth=1",
        ),
        pytest.param(
            "layout_pets.yaml", "pet2.yaml", "main", TreeDisplay.FUNCTION, 10, "add", PET_ADD, id="search",
        )
    ]
)
def test_show_cli_tree(layout_file, oas_file, start, display, depth, search, expected):
    lname = asset_filename(layout_file)
    oname = asset_filename(oas_file)
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        show_cli_tree(lname, oname, start=start, display=display, max_depth=depth, search=search)

        result = mock_stdout.getvalue()
        assert expected == result


def test_trim_oas_changes():
    directory = TemporaryDirectory()
    updated = Path(directory.name) / "trimmed.yaml"
    trim_oas(
        asset_filename("layout_cloudtruth.yaml"),
        asset_filename("ct.yaml"),
        updated_file=updated.as_posix(),
        remove_properties=["example"],
    )
    expected = Path(asset_filename("ct_trimmed.yaml")).read_text()
    actual = updated.read_text()
    assert expected == actual


def test_trim_oas_unchanged():
    directory = TemporaryDirectory()
    trimmed_file = Path(directory.name) / "trimmed_pets.yaml"
    oas_file = asset_filename("pet2.yaml")
    trim_oas(
        asset_filename("layout_pets.yaml"),
        oas_file,
        updated_file=trimmed_file.as_posix(),
        nullable_not_required=False,
        remove_all_tags=False,
    )
    original = yaml.safe_load(Path(oas_file).open())
    trimmed = yaml.safe_load(trimmed_file.open())
    assert original == trimmed


def test_update_layout_none():
    directory = TemporaryDirectory()
    updated_file = Path(directory.name) / "layout.yaml"
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        update_layout(
            asset_filename("layout_pets.yaml"),
            asset_filename("pet.yaml"),
            updated_file.as_posix(),
            prefixes="/pets",
            indent=1,
        )
        assert "No unreferenced operations found" in mock_stdout.getvalue()
        assert not updated_file.exists()


def test_update_layout_updates():
    directory = TemporaryDirectory()
    updated_file = Path(directory.name) / "layout.yaml"
    orig_filename = asset_filename("layout_pets3.yaml")
    original_text = read_text(orig_filename)
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        update_layout(
            orig_filename,
            asset_filename("pet3.yaml"),
            updated_file.as_posix(),
            prefixes="/pets",
            indent=1,
        )

    assert "Added 3 operations" in mock_stdout.getvalue()
    assert updated_file.exists()
    updated_text = updated_file.read_text()

    # check that the getSchema operation was added
    assert "operationId: getSchema" not in original_text
    assert "operationId: getSchema" in updated_text

    # check that another already exists
    assert "operationId: showPetById" in original_text
    assert "operationId: showPetById" in updated_text


def test_cli_generate_success_config():
    layout_file = asset_filename("layout_pets.yaml")
    oas_file = asset_filename("pet2.yaml")

    pkg_name = "my_cli_pkg"
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)

    copyright = "# Another simple copyright message"
    config = {
        "copyright": copyright,
        "env_host": ["CLI_SERVER", "API_HOST", "CLI_HOST"],
        "default_timeout": 42,
    }
    config_file = base_dir / "config.yaml"
    config_file.write_text(yaml.dump(config))

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        generate_cli(
            oas_file,
            pkg_name,
            layout_file=layout_file,
            project_dir=directory.name,
            config_file=config_file.as_posix()
        )
        assert "Generated files\n" == mock_stdout.getvalue()

    # check the copyright in all files
    filenames = {
        "_arguments.py",
        "_constants.py",
        "_display.py",
        "_exceptions.py",
        "_json.py",
        "_logging.py",
        "_requests.py",
        "_tree.py",
        "main.py",
        "tree.yaml",
    }
    code_dir = base_dir / pkg_name
    for fname in filenames:
        file = code_dir / fname
        text = read_text(file.as_posix())
        assert copyright in text

    # spot check others
    file = code_dir / "_arguments.py"
    text = read_text(file.as_posix())
    assert 'ENV_API_HOST = ["CLI_SERVER", "API_HOST", "CLI_HOST"]' in text

    file = code_dir / "main.py"
    text = read_text(file.as_posix())
    assert '_api_timeout: _a.ApiTimeoutOption = 42' in text


def test_cli_generate_defers_duplicate_arguments():
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    oas_file = asset_filename("pets_duplicate.yaml")
    layout_file = asset_filename("layout_duplicate.yaml")
    config_file = base_dir / "config.yaml"
    config_file.write_text("error_handling: defer\n", encoding="utf-8")
    code_dir = base_dir / "pkg"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        generate_cli(
            oas_file,
            "pkg",
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            include_tests=False,
        )

    assert 1 == err.value.exit_code
    assert DUPLICATE_ERRORS == mock_stdout.getvalue()
    text = (code_dir / "main.py").read_text()
    assert "def show_pet(" in text
    assert "def show_vet(" in text


def test_cli_generate_extra_config_property():
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    config_file = base_dir / "config.yaml"
    config_file.write_text("package_name: pets\nnot_a_field: 1\n", encoding="utf-8")
    oas_file = asset_filename("pet2.yaml")
    layout_file = asset_filename("layout_pets.yaml")
    code_dir = base_dir / "pets"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        generate_cli(
            oas_file,
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            include_tests=False,
        )

    assert 1 == err.value.exit_code
    assert "not_a_field" in mock_stdout.getvalue()

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        generate_cli(
            oas_file,
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            include_tests=False,
            strict=False,
        )
        assert "Generated files\n" == mock_stdout.getvalue()


def test_cli_generate_failure_no_package_name():
    oas_file = asset_filename("pet2.yaml")

    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    pkg_name = "some_package"
    code_dir = base_dir / pkg_name
    message = "Must specify package_name in arguments or configuration"

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as context,
    ):
        generate_cli(oas_file, code_dir=code_dir)
        ex = context.value
        assert ex.exit_code == 1
        assert message == mock_stdout.getvalue()

