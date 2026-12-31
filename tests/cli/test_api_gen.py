from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import pytest
import typer
import yaml

from openapi_spec_tools.api_gen import BodyType
from openapi_spec_tools.cli.api_gen import generate_api
from openapi_spec_tools.cli.api_gen import generate_api_project_files
from tests.cli.helpers import DUPLICATE_ERRORS
from tests.cli.helpers import MISSING_ERRORS
from tests.cli.helpers import read_text
from tests.helpers import StringIo
from tests.helpers import asset_filename


@pytest.mark.parametrize(
    ["code_dir", "expected_dir"],
    [
        pytest.param(None, "my_api_pkg", id="basic"),
        pytest.param("sna", "sna", id="overrides"),
    ],
)
def test_api_generate_success_directory(code_dir, expected_dir, temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_api_pkg"
    base_dir = Path(temp_working_dir)
    code_path = Path(base_dir, code_dir).as_posix() if code_dir else None

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        generate_api(
            oas_file,
            pkg_name,
            code_dir=code_path,
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    # NOTE: just check some basics here -- more detailed checks elsewhere
    path = Path(temp_working_dir) / expected_dir
    file = path / "pets.py"
    assert file.exists()

    text = file.read_text()
    assert f"Copyright {datetime.now().year}" in text

    filenames = {i.name for i in path.iterdir()}
    expected = {
        "__init__.py",
        "_constants.py",
        "_environment.py",
        "_logging.py",
        "_requests.py",
        "pets.py",
    }
    assert filenames == expected


def test_api_generate_success_copyright(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")

    pkg_name = "my_api_pkg"
    base_dir = Path(temp_working_dir)

    # create the copyright file
    copyright_text = "# Simple copyright message"
    copyright_file = base_dir / "copyright.txt"
    copyright_file.write_bytes(copyright_text.encode(encoding="utf-8"))
    code_dir = base_dir / "foo"

    # create the config file which references the copyright file
    config_file = base_dir / "config.yaml"
    config = {"copyright": copyright_file.name}
    config_file.write_text(yaml.dump(config, indent=4))

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        generate_api(
            oas_file,
            pkg_name,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix()
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    filenames = {
        "_constants.py",
        "_environment.py",
        "_logging.py",
        "_requests.py",
        "pets.py",
    }
    for fname in filenames:
        file = code_dir / fname
        text = read_text(file.as_posix())
        assert copyright_text in text


@pytest.mark.parametrize(
    ["layout", "expected_files"],
    [
        pytest.param(
            None,
            {
                'examine.py',
                'main.py',
                'owners.py',
                'pets.py',
                'vets.py',
            },
            id="all",
        ),
        pytest.param(asset_filename("layout_pets.yaml"), {"main.py"}, id="layout"),
    ],
)
def test_api_generate_success_layout(layout, expected_files, temp_working_dir):
    oas_file = asset_filename("pets_and_vets.yaml")
    pkg_name = "my_api_pkg"

    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
    ):
        generate_api(
            oas_file,
            pkg_name,
            layout_file=layout,
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    path = Path(temp_working_dir) / pkg_name
    filenames = {i.name for i in path.iterdir()}
    expected = {
        "__init__.py",
        "_constants.py",
        "_environment.py",
        "_logging.py",
        "_requests.py",
    }
    expected.update(expected_files)
    assert filenames == expected

@pytest.mark.parametrize(
    ["body_type", "expected"],
    [
        pytest.param(
            "flat", [
                'def create_pets(\n    id: int | None = None,',
                'body["id"] = id',
            ],
            id="flat",
        ),
        pytest.param(
            "opaque", [
                'def create_pets(\n    body: Any = None,',
            ],
            id="opaque",
        ),
        pytest.param(
            "property", [
                'def create_pets(\n    id: int | None = None,',
            ],
            id="property",
        ),
    ],
)
def test_api_generate_success_body_type(body_type, expected, temp_working_dir):
    oas_file = asset_filename("pet.yaml")
    pkg_name = "my_api_pkg"

    generate_api(
        oas_file,
        pkg_name,
        body_type=body_type,
    )

    file = Path(temp_working_dir) / pkg_name / "pets.py"
    text = read_text(file.as_posix())
    for item in expected:
        assert item in text


def test_api_generate_success_config():
    oas_file = asset_filename("pet2.yaml")

    pkg_name = "my_api_pkg"
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)

    copyright = "# Simple copyright message"
    config = {
        "copyright": copyright,
        "env_key": ["MY_API_KEY", "API_TOKEN"],
        "default_host": "https://127.0.0.1:8080",
    }
    config_file = base_dir / "config.yaml"
    config_file.write_text(yaml.dump(config))
    code_dir = base_dir / pkg_name

    with mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout:
        generate_api(
            oas_file,
            pkg_name,
            code_dir=code_dir,
            config_file=config_file.as_posix(),
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    # check copyright onthe file
    filenames = {
        "_constants.py",
        "_environment.py",
        "_logging.py",
        "_requests.py",
        "pets.py",
    }
    for fname in filenames:
        file = code_dir / fname
        text = read_text(file.as_posix())
        assert copyright in text

    # spot check other things
    file = code_dir / "pets.py"
    text = read_text(file.as_posix())
    assert '_e.env_string(["MY_API_KEY", "API_TOKEN"], except_missing=True)' in text
    assert '"API_HOST", default=_c.DEFAULT_HOST' in text
    assert 'from my_api_pkg import _constants as _c' in text

    file = code_dir / "_constants.py"
    text = read_text(file.as_posix())
    assert 'DEFAULT_HOST = "https://127.0.0.1:8080"' in text


@pytest.mark.parametrize("body_type", ["flat", "opaque", "property"])
def test_api_generate_defers_duplicate_arguments(body_type):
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
        generate_api(
            oas_file,
            "pkg",
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            body_type=body_type,
        )

    assert 1 == err.value.exit_code
    assert DUPLICATE_ERRORS == mock_stdout.getvalue()
    text = (code_dir / "main.py").read_text()
    assert "def show_pet(" in text
    assert "def show_vet(" in text


@pytest.mark.parametrize("body_type", ["flat", "opaque", "property"])
def test_api_generate_defers_missing_path_parameters(body_type):
    directory = TemporaryDirectory()
    base_dir = Path(directory.name)
    oas_file = asset_filename("pets_missing.yaml")
    layout_file = asset_filename("layout_missing.yaml")
    config_file = base_dir / "config.yaml"
    config_file.write_text("error_handling: defer\n", encoding="utf-8")
    code_dir = base_dir / "pkg"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        generate_api(
            oas_file,
            "pkg",
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            body_type=body_type,
        )

    assert 1 == err.value.exit_code
    assert MISSING_ERRORS == mock_stdout.getvalue()
    text = (code_dir / "main.py").read_text()
    assert "def migrate_pet(" in text
    assert "pet_id" in text


def test_api_generate_extra_config_property():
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
        generate_api(
            oas_file,
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
        )

    assert 1 == err.value.exit_code
    assert "not_a_field" in mock_stdout.getvalue()

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        generate_api(
            oas_file,
            layout_file=layout_file,
            code_dir=code_dir.as_posix(),
            config_file=config_file.as_posix(),
            strict=False,
        )
        assert "Generated API files\n" == mock_stdout.getvalue()


def test_api_generate_failure_no_package_name():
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
        generate_api(oas_file, code_dir=code_dir)
        ex = context.value
        assert ex.exit_code == 1
        assert message == mock_stdout.getvalue()


def _fake_uv_lock(*_args, **kwargs):
    Path(kwargs["cwd"], "uv.lock").write_text("locked\n", encoding="utf-8")
    result = mock.Mock()
    result.returncode = 0
    result.stdout = ""
    result.stderr = ""
    return result


def test_api_generate_project_dir(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_api_pkg"
    project_dir = Path(temp_working_dir) / "proj"

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        generate_api(
            oas_file,
            pkg_name,
            project_dir=project_dir.as_posix(),
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    assert (project_dir / pkg_name / "pets.py").exists()
    assert not (project_dir / "pyproject.toml").exists()


def test_api_generate_code_dir_overrides_default(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_api_pkg"
    code_dir = Path(temp_working_dir) / "src" / pkg_name

    with mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout:
        generate_api(
            oas_file,
            pkg_name,
            code_dir=code_dir.as_posix(),
        )
        assert "Generated API files\n" == mock_stdout.getvalue()

    assert (code_dir / "pets.py").exists()
    assert not (Path(temp_working_dir) / pkg_name).exists()


def test_api_generate_project_files(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_api_pkg"
    project_dir = Path(temp_working_dir) / "proj"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=_fake_uv_lock),
    ):
        generate_api_project_files(
            oas_file,
            pkg_name,
            project_dir=project_dir.as_posix(),
        )
        assert "Generated project files\n" == mock_stdout.getvalue()

    pyproject = project_dir / "pyproject.toml"
    makefile = project_dir / "Makefile"
    readme = project_dir / "README.md"
    assert pyproject.exists()
    assert (project_dir / "uv.lock").exists()
    assert makefile.exists()
    assert readme.exists()
    assert (project_dir / "layout_config.yaml").exists()
    assert (project_dir / "api_config.yaml").exists()
    gen_config = (project_dir / "api_config.yaml").read_text(encoding="utf-8")
    assert "package_name: my_api_pkg" in gen_config
    assert "body_type: flat" in gen_config
    assert "raw_body:" not in gen_config
    assert "# my_api_pkg" in readme.read_text(encoding="utf-8")
    text = pyproject.read_text(encoding="utf-8")
    assert 'name = "my_api_pkg"' in text
    assert "[project.scripts]" not in text
    assert "typer" not in text
    makefile_text = makefile.read_text(encoding="utf-8")
    assert "suggest:" in makefile_text
    assert "update:" in makefile_text
    assert "api-regen:" in makefile_text
    assert "GEN_CONFIG := api_config.yaml" in makefile_text
    assert "--config $(GEN_CONFIG)" in makefile_text
    assert "[tool.uv.sources]" not in text


def test_api_generate_project_files_body_type(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    project_dir = Path(temp_working_dir) / "proj"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=_fake_uv_lock),
    ):
        generate_api_project_files(
            oas_file,
            "my_api_pkg",
            project_dir=project_dir.as_posix(),
            body_type=BodyType.OPAQUE,
        )
        assert "Generated project files\n" == mock_stdout.getvalue()

    gen_config = (project_dir / "api_config.yaml").read_text(encoding="utf-8")
    assert "body_type: opaque" in gen_config


def test_api_generate_success_config_body_type(temp_working_dir):
    oas_file = asset_filename("pet.yaml")
    pkg_name = "my_api_pkg"
    config_file = Path(temp_working_dir) / "config.yaml"
    config_file.write_text("body_type: opaque\n", encoding="utf-8")

    generate_api(
        oas_file,
        pkg_name,
        config_file=config_file.as_posix(),
    )

    file = Path(temp_working_dir) / pkg_name / "pets.py"
    text = read_text(file.as_posix())
    assert "def create_pets(\n    body: Any = None," in text


def test_api_generate_body_type_overrides_config(temp_working_dir):
    oas_file = asset_filename("pet.yaml")
    pkg_name = "my_api_pkg"
    config_file = Path(temp_working_dir) / "config.yaml"
    config_file.write_text("body_type: opaque\n", encoding="utf-8")

    generate_api(
        oas_file,
        pkg_name,
        config_file=config_file.as_posix(),
        body_type="flat",
    )

    file = Path(temp_working_dir) / pkg_name / "pets.py"
    text = read_text(file.as_posix())
    assert "def create_pets(\n    id: int | None = None," in text
    assert 'body["id"] = id' in text


def test_api_generate_project_files_local(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    project_dir = Path(temp_working_dir) / "proj"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=_fake_uv_lock),
    ):
        generate_api_project_files(
            oas_file,
            "my_api_pkg",
            project_dir=project_dir.as_posix(),
            local_path="../local-src",
        )
        assert "Generated project files\n" == mock_stdout.getvalue()

    text = (project_dir / "pyproject.toml").read_text(encoding="utf-8")
    assert '"openapi-spec-tools"' in text
    assert '"openapi-spec-tools>=' not in text
    assert "[tool.uv.sources]" in text
    assert 'openapi-spec-tools = { path = "../local-src", editable = true }' in text


def test_api_generate_project_files_detects_prefixes(temp_working_dir):
    oas_file = asset_filename("mistral_ai.yaml")
    project_dir = Path(temp_working_dir) / "proj"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=_fake_uv_lock),
    ):
        generate_api_project_files(
            oas_file,
            "my_api_pkg",
            project_dir=project_dir.as_posix(),
        )
        assert "Generated project files\n" == mock_stdout.getvalue()

    layout_config = (project_dir / "layout_config.yaml").read_text(encoding="utf-8")
    assert layout_config.endswith(
        "prefixes: /v1\n"
        "page_size_params: page_size\n"
        "page_start_params: page\n"
        "items_properties:\n"
        "  - data\n"
        "  - results\n"
        "summary_fields:\n"
        "  - data\n"
        "  - results\n"
    )


def test_api_generate_project_files_uses_cwd(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    pkg_name = "my_api_pkg"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=_fake_uv_lock),
    ):
        generate_api_project_files(
            oas_file,
            pkg_name,
        )
        assert "Generated project files\n" == mock_stdout.getvalue()

    assert (Path(temp_working_dir) / "pyproject.toml").exists()
    assert (Path(temp_working_dir) / "uv.lock").exists()
    assert (Path(temp_working_dir) / "Makefile").exists()
    assert (Path(temp_working_dir) / "README.md").exists()


def test_api_generate_project_files_lock_failure(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    result = mock.Mock()
    result.returncode = 1
    result.stdout = ""
    result.stderr = "unable to lock"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", return_value=result),
        pytest.raises(typer.Exit) as err,
    ):
        generate_api_project_files(
            oas_file,
            "my_api_pkg",
        )

    assert 1 == err.value.exit_code
    assert "ERROR: unable to lock\n" == mock_stdout.getvalue()
    assert (Path(temp_working_dir) / "pyproject.toml").exists()


def test_api_generate_project_files_existing(temp_working_dir):
    oas_file = asset_filename("pet2.yaml")
    makefile = Path(temp_working_dir) / "Makefile"
    makefile.write_text("keep\n", encoding="utf-8")

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        generate_api_project_files(
            oas_file,
            "my_api_pkg",
        )

    assert 1 == err.value.exit_code
    assert "ERROR: project files already exist: Makefile\n" == mock_stdout.getvalue()
    assert makefile.read_text(encoding="utf-8") == "keep\n"
    assert not (Path(temp_working_dir) / "pyproject.toml").exists()


def test_api_project_files_failure_no_package_name():
    oas_file = asset_filename("pet2.yaml")
    message = "Must specify package_name with --package.\n"

    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as context,
    ):
        generate_api_project_files(oas_file)

    assert context.value.exit_code == 1
    assert message == mock_stdout.getvalue()


