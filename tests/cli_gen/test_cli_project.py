from pathlib import Path

from openapi_spec_tools.base_gen.base_project import MAKEFILE_NAME
from openapi_spec_tools.base_gen.base_project import top_level_requirements
from openapi_spec_tools.cli_gen import CliProject


def test_render_pyproject_with_tests():
    requirements, version, requires_python = top_level_requirements()
    text = CliProject("pets_cli", ".", include_tests=True).render_pyproject()

    assert 'name = "pets_cli"' in text
    assert 'description = "Generated CLI for pets_cli"' in text
    assert 'readme = "README.md"' in text
    assert f'requires-python = "{requires_python}"' in text
    assert f'"{requirements["typer"]}"' in text
    assert f'"{requirements["rich-objects"]}"' in text
    assert f'"{requirements["pydantic"]}"' in text
    assert 'pets_cli = "pets_cli.main:app"' in text
    assert f'"{requirements["pytest"]}"' in text
    assert f'"{requirements["coverage"]}"' in text
    assert f'"openapi-spec-tools>={version}"' in text
    assert "[tool.uv.sources]" not in text
    assert '"SIM102"' in text
    assert 'module-name = "pets_cli"' in text
    assert 'module-root = ""' in text
    assert "[tool.coverage.run]" in text
    assert '"pets_cli"' in text


def test_render_pyproject_uses_module_directory_name():
    text = CliProject("snyk-cli", ".", include_tests=True).render_pyproject()

    assert 'name = "snyk-cli"' in text
    assert 'snyk-cli = "snyk_cli.main:app"' in text
    assert 'module-name = "snyk_cli"' in text
    assert '    "snyk_cli",' in text
    assert "snyk-cli.main:app" not in text


def test_write_package_uses_module_directory_name(temp_working_dir):
    project_dir = Path(temp_working_dir)
    project = CliProject("snyk-cli", project_dir)
    init_file = project.write_package()

    assert project_dir / "snyk_cli" / "__init__.py" == init_file
    assert "" == init_file.read_text(encoding="utf-8")
    assert not (project_dir / "snyk-cli").exists()


def test_write_package_keeps_existing_init(temp_working_dir):
    project_dir = Path(temp_working_dir)
    package = project_dir / "pets_cli"
    package.mkdir()
    init_file = package / "__init__.py"
    init_file.write_text("keep\n", encoding="utf-8")

    CliProject("pets_cli", project_dir).write_package()

    assert "keep\n" == init_file.read_text(encoding="utf-8")


def test_render_readme(temp_working_dir):
    project_dir = Path(temp_working_dir)
    text = CliProject(
        "pets_cli",
        project_dir,
        openapi_file="openapi.yaml",
        layout_file="layout.yaml",
        code_dir=project_dir / "pets_cli",
    ).render_readme()

    assert text.startswith("# pets_cli\n")
    assert "uv run pets_cli --help" in text
    assert "`make cli-regen`" in text
    assert "* `openapi.yaml` - OpenAPI specification" in text
    assert "* `layout.yaml` - layout used to generate the package" in text
    assert "* `pets_cli/` - generated package" in text


def test_render_makefile_with_tests(temp_working_dir):
    project_dir = Path(temp_working_dir)
    text = CliProject(
        "pets_cli",
        project_dir,
        openapi_file="openapi.yaml",
        layout_file="layout.yaml",
        config_file="cli_config.yaml",
        include_tests=True,
        code_dir=project_dir / "pets_cli",
    ).render_makefile()

    assert "OPENAPI_SPEC := openapi.yaml" in text
    assert "LAYOUT_FILE := layout.yaml" in text
    assert "--config $(GEN_CONFIG)" in text
    assert "suggest:" in text
    assert "layout suggest $(OPENAPI_SPEC) $(SUGGESTED_FILE)" in text
    assert "--config $(LAYOUT_CONFIG)" in text
    assert "wildcard $(LAYOUT_CONFIG)" not in text
    assert "##@ Layout" in text
    assert "tree-suggest:" in text
    assert "layout tree $(SUGGESTED_FILE)" in text
    assert "tree-layout:" in text
    assert "layout tree $(LAYOUT_FILE)" in text
    assert "update:" in text
    assert "layout-update:" not in text
    assert "layout copy-ops $(SUGGESTED_FILE) $(LAYOUT_FILE)" in text
    assert "missing:" in text
    assert "layout-lint:" in text
    assert "layout check $(LAYOUT_FILE)" in text
    assert "--no-op-dups" not in text
    assert "all: suggest update regen lint install" in text
    assert "regen: cli-regen" in text
    assert "cli-regen:" in text
    assert "cli-gen generate" in text
    assert "--project-dir" not in text
    assert "PROJECT_DIRECTORY" not in text
    assert "--no-tests" not in text
    assert "rm -rf tests/" in text
    assert "$(UV_RUN) pets_cli --help" in text
    assert "$(UV_RUN) pets_cli commands" in text
    assert "\t$(UV_RUN) layout suggest" in text


def test_write_makefile(temp_working_dir):
    project_dir = Path(temp_working_dir) / "proj"
    path = CliProject("pets_cli", project_dir, openapi_file="openapi.yaml").write_makefile()
    assert path == project_dir / MAKEFILE_NAME
    text = path.read_text(encoding="utf-8")
    assert "cli-regen:" in text
    assert "--no-tests" in text
