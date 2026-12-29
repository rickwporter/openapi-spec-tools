import importlib.metadata
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import pytest

from openapi_spec_tools.api_gen import ApiProject
from openapi_spec_tools.base_gen.base_project import CLI_GEN_CONFIG_TEXT
from openapi_spec_tools.base_gen.base_project import DEFAULT_LAYOUT_CONFIG
from openapi_spec_tools.base_gen.base_project import DEFAULT_LAYOUT_FILE
from openapi_spec_tools.base_gen.base_project import DEFAULT_OPENAPI_SPEC
from openapi_spec_tools.base_gen.base_project import GEN_CONFIG_TEXT
from openapi_spec_tools.base_gen.base_project import LAYOUT_CONFIG_TEXT
from openapi_spec_tools.base_gen.base_project import LOCK_NAME
from openapi_spec_tools.base_gen.base_project import MAKEFILE_NAME
from openapi_spec_tools.base_gen.base_project import PACKAGE_DIST_NAME
from openapi_spec_tools.base_gen.base_project import PYPROJECT_NAME
from openapi_spec_tools.base_gen.base_project import README_NAME
from openapi_spec_tools.base_gen.base_project import _installed_requirement
from openapi_spec_tools.base_gen.base_project import _string_items
from openapi_spec_tools.base_gen.base_project import find_top_level_pyproject
from openapi_spec_tools.base_gen.base_project import makefile_path
from openapi_spec_tools.base_gen.base_project import module_root
from openapi_spec_tools.base_gen.base_project import requirement_name
from openapi_spec_tools.base_gen.base_project import top_level_requirements
from openapi_spec_tools.cli_gen import CliConfig
from openapi_spec_tools.cli_gen import CliProject
from openapi_spec_tools.cli_gen.cli_project import DEFAULT_CLI_CONFIG
from openapi_spec_tools.layout.config import LayoutConfig
from tests.helpers import asset_filename


def _completed(returncode: int = 0, stdout: str = "", stderr: str = "") -> mock.Mock:
    result = mock.Mock()
    result.returncode = returncode
    result.stdout = stdout
    result.stderr = stderr
    return result


def test_module_root(temp_working_dir):
    project = Path(temp_working_dir)
    assert "" == module_root(project, project / "pets_cli")
    assert "src" == module_root(project, project / "src" / "pets_cli")
    assert "" == module_root(project, Path("/elsewhere/pets_cli"))


def test_requirement_name():
    assert "pydantic" == requirement_name("pydantic>=2.14.3,<3")
    assert "rich-objects" == requirement_name("rich-objects>=0.4.0")
    assert "pyyaml" == requirement_name("PyYAML>=6.0.3")


def test_string_items():
    assert [] == _string_items(None)
    assert [] == _string_items([])
    assert ["typer>=1"] == _string_items(["typer>=1", 3])


def test_find_top_level_pyproject(temp_working_dir):
    path = find_top_level_pyproject()
    assert path is not None
    assert path.name == "pyproject.toml"
    assert 'name = "openapi-spec-tools"' in path.read_text(encoding="utf-8")

    root = Path(temp_working_dir)
    other = root / "pyproject.toml"
    other.write_text('[project]\nname = "other"\n', encoding="utf-8")
    nested = root / "pkg"
    nested.mkdir()
    assert find_top_level_pyproject(nested) is None

    other.write_text('[project]\nname = "openapi-spec-tools"\n', encoding="utf-8")
    assert other.resolve() == find_top_level_pyproject(nested)


def test_top_level_requirements_from_pyproject():
    requirements, version, requires_python = top_level_requirements()
    path = find_top_level_pyproject()
    text = path.read_text(encoding="utf-8")

    assert f'version = "{version}"' in text
    assert f'requires-python = "{requires_python}"' in text
    assert requirements["typer"] in text
    assert requirements["ruff"] in text
    assert requirements["pytest"] in text


def test_dependencies_cli_and_api():
    requirements, version, requires_python = top_level_requirements()
    cli = CliProject("pets_cli", ".", include_tests=True)
    api = ApiProject("pets_api", ".")
    cli_deps, cli_dev, cli_python = cli.dependencies()
    api_deps, api_dev, api_python = api.dependencies()

    assert cli_python == requires_python
    assert api_python == requires_python
    assert requirements["typer"] in cli_deps
    assert requirements["typer"] not in api_deps
    assert requirements["requests"] in api_deps
    assert requirements["pytest"] in cli_dev
    assert requirements["ruff"] in api_dev
    assert f"openapi-spec-tools>={version}" in cli_dev
    assert f"openapi-spec-tools>={version}" in api_dev


def test_dependencies_local():
    cli = CliProject("pets_cli", ".", local_path="../local-src")
    api = ApiProject("pets_api", ".", local_path="../local-src")
    _cli_deps, cli_dev, _cli_python = cli.dependencies()
    _api_deps, api_dev, _api_python = api.dependencies()

    assert PACKAGE_DIST_NAME in cli_dev
    assert PACKAGE_DIST_NAME in api_dev
    assert not any(item.startswith(f"{PACKAGE_DIST_NAME}>=") for item in cli_dev)
    assert not any(item.startswith(f"{PACKAGE_DIST_NAME}>=") for item in api_dev)


def test_dependencies_missing_package():
    project = CliProject("pets_cli", ".")
    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.top_level_requirements",
            return_value=({}, "0.0.0", ">=3.10"),
        ),
        pytest.raises(KeyError, match="missing dependency typer"),
    ):
        project.dependencies()


def test_top_level_requirements_from_metadata():
    requires = ["typer>=0.29.1", 'colorama>=0.4; extra == "windows"']
    metadata = mock.Mock()
    metadata.get.return_value = None
    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.find_top_level_pyproject",
            return_value=None,
        ),
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.importlib.metadata.requires",
            return_value=None,
        ),
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.importlib.metadata.metadata",
            return_value=metadata,
        ),
    ):
        requirements, version, requires_python = top_level_requirements()

    assert version
    assert ">=3.10" == requires_python
    assert "typer" not in requirements
    assert requirements["ruff"].startswith("ruff")

    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.find_top_level_pyproject",
            return_value=None,
        ),
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.importlib.metadata.requires",
            return_value=requires,
        ),
    ):
        requirements, _version, requires_python = top_level_requirements()

    assert requires_python
    assert "typer>=0.29.1" == requirements["typer"]
    assert "colorama" not in requirements


def test_top_level_requirements_missing_pyproject_fields(temp_working_dir):
    path = Path(temp_working_dir) / "pyproject.toml"
    path.write_text(
        '[project]\nname = "openapi-spec-tools"\ndependencies = ["typer>=1", 3]\n',
        encoding="utf-8",
    )
    with mock.patch(
        "openapi_spec_tools.base_gen.base_project.find_top_level_pyproject",
        return_value=path,
    ):
        requirements, version, requires_python = top_level_requirements()

    assert "typer>=1" == requirements["typer"]
    assert version
    assert ">=3.10" == requires_python


def test_installed_requirement_missing_package():
    with mock.patch(
        "openapi_spec_tools.base_gen.base_project.importlib.metadata.version",
        side_effect=importlib.metadata.PackageNotFoundError("ruff"),
    ):
        assert "ruff" == _installed_requirement("ruff")


def test_write_pyproject(temp_working_dir):
    project_dir = Path(temp_working_dir) / "proj"
    project = CliProject("pets_cli", project_dir, code_dir=project_dir / "src" / "pets_cli")
    path = project.write_pyproject()

    assert path == project_dir / PYPROJECT_NAME
    text = path.read_text(encoding="utf-8")
    assert 'module-root = "src"' in text
    assert "[tool.uv.sources]" not in text


def test_render_pyproject_local():
    local_path = "../local-src"
    text = CliProject("pets_cli", ".", local_path=local_path).render_pyproject()

    assert f'"{PACKAGE_DIST_NAME}"' in text
    assert f'"{PACKAGE_DIST_NAME}>=' not in text
    assert "[tool.uv.sources]" in text
    assert f'{PACKAGE_DIST_NAME} = {{ path = "{local_path}", editable = true }}' in text


def test_lock_missing_pyproject(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir)
    with pytest.raises(FileNotFoundError, match="failed to find"):
        project.lock()


def test_lock_success(temp_working_dir):
    project_dir = Path(temp_working_dir)
    (project_dir / PYPROJECT_NAME).write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir)

    def fake_run(*_args, **kwargs):
        Path(kwargs["cwd"], LOCK_NAME).write_text("locked\n", encoding="utf-8")
        return _completed()

    with mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=fake_run) as run:
        lock_file = project.lock()

    run.assert_called_once()
    assert ["uv", "lock"] == list(run.call_args.args[0])
    assert lock_file == project_dir / LOCK_NAME
    assert lock_file.exists()


def test_lock_uv_missing(temp_working_dir):
    project_dir = Path(temp_working_dir)
    (project_dir / PYPROJECT_NAME).write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir)

    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.subprocess.run",
            side_effect=FileNotFoundError("uv"),
        ),
        pytest.raises(RuntimeError, match="uv is required"),
    ):
        project.lock()


@pytest.mark.parametrize(
    ["stdout", "stderr", "expected"],
    [
        pytest.param("", "lock failed", "lock failed", id="stderr"),
        pytest.param("stdout failed", "", "stdout failed", id="stdout"),
        pytest.param("", "", "uv lock failed", id="empty"),
    ],
)
def test_lock_failure(temp_working_dir, stdout, stderr, expected):
    project_dir = Path(temp_working_dir)
    (project_dir / PYPROJECT_NAME).write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir)

    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.subprocess.run",
            return_value=_completed(returncode=1, stdout=stdout, stderr=stderr),
        ),
        pytest.raises(RuntimeError, match=expected),
    ):
        project.lock()


def test_lock_missing_lock_file(temp_working_dir):
    project_dir = Path(temp_working_dir)
    (project_dir / PYPROJECT_NAME).write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir)

    with (
        mock.patch(
            "openapi_spec_tools.base_gen.base_project.subprocess.run",
            return_value=_completed(),
        ),
        pytest.raises(RuntimeError, match="uv lock did not create"),
    ):
        project.lock()


def test_generate(temp_working_dir):
    project_dir = Path(temp_working_dir)
    project = CliProject(
        "pets_cli",
        project_dir,
        code_dir=project_dir / "pets_cli",
        openapi_file=asset_filename("pet_deprecated.yaml"),
        layout_file="layout.yaml",
        include_tests=True,
    )

    def fake_run(*_args, **kwargs):
        Path(kwargs["cwd"], LOCK_NAME).write_text("locked\n", encoding="utf-8")
        return _completed()

    with mock.patch("openapi_spec_tools.base_gen.base_project.subprocess.run", side_effect=fake_run):
        project.generate()

    pyproject = project_dir / PYPROJECT_NAME
    lock_file = project_dir / LOCK_NAME
    makefile = project_dir / MAKEFILE_NAME
    readme = project_dir / README_NAME
    assert pyproject.exists()
    assert lock_file.exists()
    assert makefile.exists()
    assert readme.exists()
    assert (project_dir / DEFAULT_LAYOUT_CONFIG).read_text(encoding="utf-8") == LAYOUT_CONFIG_TEXT
    assert (project_dir / DEFAULT_CLI_CONFIG).read_text(encoding="utf-8") == project.render_gen_config()
    assert "package_name: pets_cli" in project.render_gen_config()
    init_file = project_dir / "pets_cli" / "__init__.py"
    assert init_file.exists()
    assert "" == init_file.read_text(encoding="utf-8")
    assert 'name = "pets_cli"' in pyproject.read_text(encoding="utf-8")
    assert "# pets_cli" in readme.read_text(encoding="utf-8")
    makefile_text = makefile.read_text(encoding="utf-8")
    assert "suggest:" in makefile_text
    assert "tree-suggest:" in makefile_text
    assert "layout tree $(SUGGESTED_FILE)" in makefile_text
    assert "tree-layout:" in makefile_text
    assert "layout tree $(LAYOUT_FILE)" in makefile_text
    assert "update:" in makefile_text
    assert "##@ Layout" in makefile_text
    assert "cli-regen:" in makefile_text


def test_existing_files_empty(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir)
    assert project.existing_files() == []
    project.ensure_files_absent()


@pytest.mark.parametrize(
    "name",
    [PYPROJECT_NAME, README_NAME, MAKEFILE_NAME, LOCK_NAME, DEFAULT_LAYOUT_CONFIG, DEFAULT_CLI_CONFIG],
)
def test_generate_existing_file(temp_working_dir, name):
    project_dir = Path(temp_working_dir)
    existing = project_dir / name
    existing.write_text("keep\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir, openapi_file="openapi.yaml")

    with pytest.raises(FileExistsError, match=f"project files already exist: {name}"):
        project.generate()

    assert existing.read_text(encoding="utf-8") == "keep\n"
    written = {
        PYPROJECT_NAME,
        README_NAME,
        MAKEFILE_NAME,
        LOCK_NAME,
        DEFAULT_LAYOUT_CONFIG,
        DEFAULT_CLI_CONFIG,
    } - {name}
    assert not any((project_dir / item).exists() for item in written)
    assert not (project_dir / "pets_cli").exists()


def test_generate_existing_files(temp_working_dir):
    project_dir = Path(temp_working_dir)
    (project_dir / PYPROJECT_NAME).write_text("keep\n", encoding="utf-8")
    (project_dir / LOCK_NAME).write_text("locked\n", encoding="utf-8")
    project = CliProject("pets_cli", project_dir, openapi_file="openapi.yaml")

    with pytest.raises(FileExistsError, match="project files already exist: pyproject.toml, uv.lock"):
        project.generate()

    assert (project_dir / PYPROJECT_NAME).read_text(encoding="utf-8") == "keep\n"
    assert not (project_dir / README_NAME).exists()
    assert not (project_dir / MAKEFILE_NAME).exists()
    assert not (project_dir / DEFAULT_LAYOUT_CONFIG).exists()
    assert not (project_dir / DEFAULT_CLI_CONFIG).exists()


def test_default_files(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir)

    assert DEFAULT_OPENAPI_SPEC == project.openapi_file
    assert DEFAULT_LAYOUT_FILE == project.layout_file
    assert DEFAULT_CLI_CONFIG == project.config_file


def test_default_config_files(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("pet_deprecated.yaml"))
    project.read_oas()
    layout_path = project.write_layout_config()
    gen_path = project.write_gen_config()

    assert LayoutConfig() == LayoutConfig.from_yaml(layout_path)
    assert CliConfig(package_name="pets_cli") == CliConfig.from_yaml(gen_path)
    assert "prefixes:" in LAYOUT_CONFIG_TEXT
    assert "package_name:" in GEN_CONFIG_TEXT
    assert "raw_body:" in CLI_GEN_CONFIG_TEXT
    assert not any(line and not line.startswith("#") for line in LAYOUT_CONFIG_TEXT.splitlines())
    assert not any(line and not line.startswith("#") for line in GEN_CONFIG_TEXT.splitlines())
    assert not any(line and not line.startswith("#") for line in CLI_GEN_CONFIG_TEXT.splitlines())
    assert "package_name: pets_cli" in gen_path.read_text(encoding="utf-8")


def test_layout_config_includes_prefixes(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("ct_trimmed.yaml"))
    project.read_oas()
    layout_path = project.write_layout_config()
    text = layout_path.read_text(encoding="utf-8")

    assert text.startswith(LAYOUT_CONFIG_TEXT)
    assert "prefixes: /api/v1\n" in text
    assert LayoutConfig(
        prefixes="/api/v1",
        page_size_params="page_size",
        page_start_params="page",
        items_properties="results",
        next_properties="next",
        summary_fields="results",
    ) == LayoutConfig.from_yaml(layout_path)

    multi_oas = Path(temp_working_dir) / "multi_oas.yaml"
    multi_oas.write_text(
        "openapi: 3.0.0\n"
        "info: {title: demo, version: '1'}\n"
        "paths:\n"
        "  /v1/pets:\n"
        "    get: {operationId: listPets}\n"
        "  /v2/pets:\n"
        "    get: {operationId: listPetsV2}\n",
        encoding="utf-8",
    )
    multi = CliProject("pets_cli", temp_working_dir, openapi_file=multi_oas.as_posix())
    multi.read_oas()
    multi_path = Path(temp_working_dir) / "multi.yaml"
    multi_path.write_text(multi.render_layout_config(), encoding="utf-8")
    assert "prefixes:\n  - /v1\n  - /v2\n" in multi.render_layout_config()
    assert LayoutConfig(prefixes=["/v1", "/v2"]) == LayoutConfig.from_yaml(multi_path)


def test_layout_config_includes_pagination(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("oas31.yaml"))
    project.read_oas()
    layout_path = project.write_layout_config()
    text = layout_path.read_text(encoding="utf-8")

    assert text.startswith(LAYOUT_CONFIG_TEXT)
    assert "page_size_params: limit\n" in text
    assert "item_start_params: offset\n" in text
    assert LayoutConfig(page_size_params="limit", item_start_params="offset") == LayoutConfig.from_yaml(layout_path)

    nested = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("misc2.yaml"))
    nested.read_oas()
    nested_text = nested.render_layout_config()
    assert nested_text.startswith(LAYOUT_CONFIG_TEXT)
    assert "page_size_params: limit\n" in nested_text
    assert "page_start_params: page\n" in nested_text
    assert "items_properties: data\n" in nested_text
    assert "next_properties: links.next\n" in nested_text
    assert "summary_fields: data\n" in nested_text
    nested_path = Path(temp_working_dir) / "nested.yaml"
    nested_path.write_text(nested_text, encoding="utf-8")
    assert LayoutConfig(
        page_size_params="limit",
        page_start_params="page",
        items_properties="data",
        next_properties="links.next",
        summary_fields="data",
    ) == LayoutConfig.from_yaml(nested_path)

    multi_oas = Path(temp_working_dir) / "multi_items.yaml"
    multi_oas.write_text(
        "openapi: 3.0.0\n"
        "info: {title: demo, version: '1'}\n"
        "paths:\n"
        "  /groups:\n"
        "    get:\n"
        "      operationId: listGroups\n"
        "      responses:\n"
        "        '200':\n"
        "          content:\n"
        "            application/json:\n"
        "              schema:\n"
        "                type: object\n"
        "                properties:\n"
        "                  values: {type: array, items: {type: object}}\n"
        "  /users:\n"
        "    get:\n"
        "      operationId: listUsers\n"
        "      responses:\n"
        "        '200':\n"
        "          content:\n"
        "            application/json:\n"
        "              schema:\n"
        "                type: object\n"
        "                properties:\n"
        "                  values: {type: array, items: {type: object}}\n"
        "  /audit:\n"
        "    get:\n"
        "      operationId: listAudit\n"
        "      responses:\n"
        "        '200':\n"
        "          content:\n"
        "            application/json:\n"
        "              schema:\n"
        "                type: object\n"
        "                properties:\n"
        "                  entries: {type: array, items: {type: object}}\n",
        encoding="utf-8",
    )
    multi = CliProject("pets_cli", temp_working_dir, openapi_file=multi_oas.as_posix())
    multi.read_oas()
    multi_text = multi.render_layout_config()
    assert "items_properties:\n  - values\n  - entries\n" in multi_text
    assert "summary_fields:\n  - values\n  - entries\n" in multi_text
    multi_path = Path(temp_working_dir) / "multi_items_config.yaml"
    multi_path.write_text(multi_text, encoding="utf-8")
    assert LayoutConfig(
        items_properties=["values", "entries"],
        summary_fields=["values", "entries"],
    ) == LayoutConfig.from_yaml(multi_path)


def test_layout_config_missing_openapi(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir)
    with pytest.raises(FileNotFoundError, match="failed to find openapi.yaml"):
        project.read_oas()

    with pytest.raises(FileNotFoundError, match="failed to find openapi.yaml"):
        project.generate()
    assert not (Path(temp_working_dir) / PYPROJECT_NAME).exists()


def test_layout_config_invalid_openapi(temp_working_dir):
    bad = Path(temp_working_dir) / "bad.yaml"
    bad.write_text(":\n  - invalid\n", encoding="utf-8")
    project = CliProject("pets_cli", temp_working_dir, openapi_file=bad.as_posix())
    with pytest.raises(ValueError, match="unable to parse"):
        project.read_oas()

    empty = Path(temp_working_dir) / "empty.yaml"
    empty.write_text("", encoding="utf-8")
    empty_project = CliProject("pets_cli", temp_working_dir, openapi_file=empty.as_posix())
    with pytest.raises(ValueError, match="expected a mapping"):
        empty_project.read_oas()


def test_layout_values(temp_working_dir):
    project = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("pet2.yaml"))
    assert {"page_size_params": "limit"} == project.layout_values(project.read_oas())

    prefixed = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("ct_trimmed.yaml"))
    hints = prefixed.layout_values(prefixed.read_oas())
    assert ["/api/v1"] == hints["prefixes"]
    assert "page_size_params" in hints

    mistral = CliProject("pets_cli", temp_working_dir, openapi_file=asset_filename("mistral_ai.yaml"))
    mistral_hints = mistral.layout_values(mistral.read_oas())
    assert ["data", "results"] == mistral_hints["items_properties"]
    assert ["data", "results"] == mistral_hints["summary_fields"]


def test_gen_config_uses_module_name(temp_working_dir):
    project = CliProject("snyk-cli", temp_working_dir)
    text = project.write_gen_config().read_text(encoding="utf-8")

    assert "package_name: snyk_cli" in text
    assert "package_name: snyk-cli" not in text
    assert CliConfig(package_name="snyk_cli") == CliConfig.from_yaml(
        Path(temp_working_dir) / DEFAULT_CLI_CONFIG
    )


def test_write_pyproject_creates_directory():
    directory = TemporaryDirectory()
    project_dir = Path(directory.name) / "nested" / "proj"
    path = CliProject("pets_cli", project_dir).write_pyproject()
    assert path.exists()


def test_makefile_path(temp_working_dir):
    project = Path(temp_working_dir)
    nested = project / "specs" / "openapi.yaml"
    nested.parent.mkdir()
    nested.write_text("openapi: 3.0.0\n", encoding="utf-8")

    assert "layout.yaml" == makefile_path(project, None, "layout.yaml")
    assert "layout.yaml" == makefile_path(project, "layout.yaml", "layout.yaml")
    assert "specs/openapi.yaml" == makefile_path(project, nested, "openapi.yaml")
    outside = Path("/elsewhere/openapi.yaml")
    assert outside.as_posix() == makefile_path(project, outside, "openapi.yaml")
