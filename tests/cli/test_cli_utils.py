import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import pytest
import typer

from openapi_spec_tools.api_gen import ApiConfig
from openapi_spec_tools.api_gen import ApiProject
from openapi_spec_tools.base_gen import BaseGenerator
from openapi_spec_tools.cli.arguments import ExpansionType
from openapi_spec_tools.cli.utils import check_errors
from openapi_spec_tools.cli.utils import console_factory
from openapi_spec_tools.cli.utils import gen_config_from_file
from openapi_spec_tools.cli.utils import generate_project_files_with_error_handling
from openapi_spec_tools.cli.utils import layout_config_from_file
from openapi_spec_tools.cli.utils import layout_tree_with_error_handling
from openapi_spec_tools.cli.utils import open_layout_with_error_handling
from openapi_spec_tools.cli.utils import open_oas_with_error_handling
from openapi_spec_tools.cli.utils import perform_expansion
from openapi_spec_tools.cli.utils import prefixes_from_openapi
from openapi_spec_tools.cli.utils import remove_dict_prefix
from openapi_spec_tools.cli.utils import remove_list_prefix
from openapi_spec_tools.cli_gen import CliConfig
from openapi_spec_tools.layout import LayoutConfig
from tests.helpers import StringIo
from tests.helpers import asset_filename


@pytest.mark.parametrize(
    ["filename", "message"],
    [
        pytest.param("gone", "ERROR: failed to find", id="missing"),
        pytest.param("bad.json", "ERROR: unable to parse", id="bad-json"),
        pytest.param("bad.yaml", "ERROR: unable to parse", id="bad-yaml"),
    ]
)
def test_open_oas(filename, message) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        open_oas_with_error_handling(asset_filename(filename))

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith(message)


@pytest.mark.parametrize(
    ["filename", "message"],
    [
        pytest.param("gone", "ERROR: failed to find", id="missing"),
        pytest.param("bad.yaml", "ERROR: unable to parse", id="bad-yaml"),
        pytest.param("bad.json", "ERROR: unable to parse", id="bad-json"),
    ]
)
def test_open_layout_with_error(filename, message) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        open_layout_with_error_handling(asset_filename(filename))

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith(message)


@pytest.mark.parametrize(
    ["filename", "message"],
    [
        pytest.param("gone", "ERROR: failed to find", id="missing"),
        pytest.param("bad.yaml", "ERROR: unable to parse", id="parse"),
        pytest.param("pet2.yaml", "ERROR: No start value found for 'start'", id="values"),
    ]
)
def test_layout_tree_with_error(filename, message) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        layout_tree_with_error_handling(asset_filename(filename), "start")

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith(message)


@pytest.mark.parametrize(
    ["filename", "expected"],
    [
        pytest.param(None, CliConfig(), id="none"),
        pytest.param("", CliConfig(), id="empty"),
        pytest.param(
            asset_filename("simple_config.yaml"),
            CliConfig(
                package_name="my_package",
                env_host="DIFFERENT_ENV_VAR",
                default_timeout=37,
                env_key="API_TOKEN",
            ),
            id="simple",
        ),
    ]
)
def test_config_from_file_success(filename: str | None, expected: CliConfig) -> None:
    assert expected == gen_config_from_file(filename, CliConfig)
    assert ApiConfig(
        package_name=expected.package_name,
        env_host=expected.env_host,
        default_timeout=expected.default_timeout,
        env_key=expected.env_key,
    ) == gen_config_from_file(filename, ApiConfig)


def test_config_from_file_extra_properties() -> None:
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "config.yaml"
        path.write_text("package_name: pets\nnot_a_field: 1\n", encoding="utf-8")
        filename = path.as_posix()

        with (
            mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
            pytest.raises(typer.Exit) as err,
        ):
            gen_config_from_file(filename, CliConfig)

        assert 1 == err.value.exit_code
        assert "not_a_field" in mock_stdout.getvalue()
        assert CliConfig(package_name="pets") == gen_config_from_file(filename, CliConfig, strict=False)


@pytest.mark.parametrize(
    ["filename", "message"],
    [
        pytest.param("foo.yaml", "ERROR: failed to find ", id="missing"),
        pytest.param(asset_filename("bad.yaml"), "ERROR: unable to parse", id="parse"),
        pytest.param(asset_filename("bad_config.yaml"), "ERROR: invalid CliConfig with 1 error(s)", id="values"),
    ]
)
def test_config_from_file_error(filename, message) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        gen_config_from_file(filename, CliConfig)

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith(message)


@pytest.mark.parametrize(
    ["filename", "expected"],
    [
        pytest.param(None, LayoutConfig(), id="none"),
        pytest.param("", LayoutConfig(), id="empty"),
    ]
)
def test_layout_config_from_file_success(filename: str | None, expected: LayoutConfig) -> None:
    assert expected == layout_config_from_file(filename)


def test_layout_config_from_file_yaml() -> None:
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "layout.yaml"
        path.write_text("max_help_length: 40\npage_size_params: limit\n", encoding="utf-8")
        config = layout_config_from_file(path.as_posix())

    assert LayoutConfig(max_help_length=40, page_size_params="limit") == config


@pytest.mark.parametrize(
    ["filename", "message"],
    [
        pytest.param("foo.yaml", "ERROR: failed to find ", id="missing"),
        pytest.param(asset_filename("bad.yaml"), "ERROR: unable to parse", id="parse"),
    ]
)
def test_layout_config_from_file_error(filename, message) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        layout_config_from_file(filename)

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith(message)


def test_layout_config_from_file_invalid() -> None:
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "layout.yaml"
        path.write_text("max_help_length: not-a-number\n", encoding="utf-8")
        with (
            mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
            pytest.raises(typer.Exit) as err,
        ):
            layout_config_from_file(path.as_posix())

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith("ERROR: invalid LayoutConfig with 1 error(s):")


@pytest.fixture
def layout_config_extra_file():
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "layout.yaml"
        path.write_text("max_help_length: 40\nnot_a_field: 1\n", encoding="utf-8")
        yield path.as_posix()


def test_layout_config_from_file_extra(layout_config_extra_file: str) -> None:
    with (
        mock.patch('sys.stdout', new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        layout_config_from_file(layout_config_extra_file)

    assert err.value.exit_code == 1
    output = mock_stdout.getvalue()
    assert output.startswith("ERROR: invalid LayoutConfig with 1 error(s):")
    assert "not_a_field" in output
    assert "Extra inputs are not permitted" in output


def test_layout_config_from_file_extra_disabled(layout_config_extra_file: str) -> None:
    config = layout_config_from_file(layout_config_extra_file, strict=False)

    assert LayoutConfig(max_help_length=40) == config


def test_check_errors_none() -> None:
    generator = BaseGenerator(oas={}, package_name="pkg")
    check_errors(generator)


def test_check_errors_exits() -> None:
    generator = BaseGenerator(oas={}, package_name="pkg")
    generator.errors = ["Duplicate arguments for listPets: name", "Duplicate arguments for listVets: name"]
    with (
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        check_errors(generator)

    assert 1 == err.value.exit_code
    output = mock_stdout.getvalue()
    assert "ERROR: Duplicate arguments for listPets: name\n" in output
    assert "ERROR: Duplicate arguments for listVets: name\n" in output


def test_generate_project_files_with_error_handling(temp_working_dir):
    def fake_run(*_args, **kwargs):
        Path(kwargs["cwd"], "uv.lock").write_text("locked\n", encoding="utf-8")
        result = mock.Mock()
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""
        return result

    project = ApiProject(
        "pets_api",
        temp_working_dir,
        code_dir=str(Path(temp_working_dir) / "pets_api"),
        openapi_file="pet.yaml",
    )
    with mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=fake_run):
        generate_project_files_with_error_handling(project)

    assert (Path(temp_working_dir) / "pyproject.toml").exists()
    assert (Path(temp_working_dir) / "uv.lock").exists()
    assert (Path(temp_working_dir) / "Makefile").exists()
    assert (Path(temp_working_dir) / "README.md").exists()


def test_prefixes_from_openapi():
    assert prefixes_from_openapi(asset_filename("pet2.yaml")) is None
    assert ["/api/v1"] == prefixes_from_openapi(asset_filename("ct_trimmed.yaml"))


def test_generate_project_files_with_error_handling_failure(temp_working_dir):
    with (
        mock.patch.object(ApiProject, "generate", side_effect=RuntimeError("boom")),
        mock.patch("sys.stdout", new_callable=StringIo) as mock_stdout,
        pytest.raises(typer.Exit) as err,
    ):
        generate_project_files_with_error_handling(ApiProject("pets_api", temp_working_dir))

    assert 1 == err.value.exit_code
    assert "ERROR: boom\n" == mock_stdout.getvalue()


def test_console_factory() -> None:
    # when running the tests, the PYTEST_VERSION is defined by default
    console = console_factory()
    assert 3000 == console.width

    with mock.patch.dict(os.environ, {"TERMINAL_WIDTH": "12"}):
        console = console_factory()
        assert 12 == console.width

    # using default width for the platform, so it seems to vary
    with mock.patch.dict(os.environ, {}, clear=True):
        console = console_factory()
        assert console.width != 3000


@pytest.mark.parametrize(
    ["items", "expected"],
    [
        pytest.param(["a/b"], ["b"], id="single"),
        pytest.param(["a/b", "a/c"], ["b", "c"], id="common"),
        pytest.param(["a/b", "b/c"], ["a/b", "b/c"], id="no-common"),
    ]
)
def test_remove_list_prefix(items, expected) -> None:
    assert expected == remove_list_prefix(items)


@pytest.mark.parametrize(
    ["map", "expected"],
    [
        pytest.param({"a/b": {"foo": "bar"}}, {"b": {"foo": "bar"}}, id="single"),
        pytest.param({"a/b": None, "a/c": "sna"}, {"b": None, "c": "sna"}, id="common"),
        pytest.param({"a/b": "x", "b/c": "y"}, {"a/b": "x", "b/c": "y"}, id="no-common"),
    ]
)
def test_remove_dict_prefix(map, expected) -> None:
    assert expected == remove_dict_prefix(map)


def test_perform_expansion() -> None:
    components = {
        "schemas": {
            "Owner": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            }
        }
    }
    schema = {"type": "object", "properties": {"owner": {"$ref": "#/components/schemas/Owner"}}}

    assert perform_expansion(ExpansionType.NONE, schema, components, "schemas/Pet") is schema

    expanded = perform_expansion(ExpansionType.EXPAND, schema, components, "schemas/Pet")
    owner = expanded["properties"]["owner"]
    assert owner["x-reference"] == "Owner"
    assert owner["properties"]["name"]["type"] == "string"
    assert "$ref" not in owner

    flat = perform_expansion(ExpansionType.FLATTEN, schema, components, "schemas/Pet")
    assert "owner" not in flat["properties"]
    assert flat["properties"]["owner.name"] == {
        "type": "string",
        "x-reference": "Owner",
        "required": False,
        "x-parents": ["owner"],
        "x-field": "name",
    }
    assert schema["properties"]["owner"] == {"$ref": "#/components/schemas/Owner"}
