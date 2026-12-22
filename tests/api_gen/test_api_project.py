from pathlib import Path

from openapi_spec_tools.api_gen import ApiProject
from openapi_spec_tools.base_gen.base_project import top_level_requirements


def test_render_pyproject_without_tests(temp_working_dir):
    requirements, _version, _requires_python = top_level_requirements()
    project_dir = Path(temp_working_dir)
    text = ApiProject("pets_api", project_dir, code_dir=project_dir / "src" / "pets_api").render_pyproject()

    assert 'name = "pets_api"' in text
    assert 'description = "Generated API for pets_api"' in text
    assert f'"{requirements["requests"]}"' in text
    assert f'"{requirements["pyyaml"]}"' in text
    assert f'"{requirements["pydantic"]}"' in text
    assert "typer" not in text
    assert "[project.scripts]" not in text
    assert "pytest" not in text
    assert "SIM102" not in text
    assert 'module-name = "pets_api"' in text
    assert 'module-root = "src"' in text
    assert "[tool.coverage.run]" not in text
    assert "[tool.uv.sources]" not in text


def test_render_readme(temp_working_dir):
    project_dir = Path(temp_working_dir)
    text = ApiProject(
        "pets_api",
        project_dir,
        openapi_file="pet.yaml",
        code_dir=project_dir / "src" / "pets_api",
    ).render_readme()

    assert "# pets_api" in text
    assert "import `pets_api`" in text
    assert "`make api-regen`" in text
    assert "* `src/pets_api/` - generated package" in text
    assert "cli-regen" not in text


def test_render_makefile(temp_working_dir):
    project_dir = Path(temp_working_dir)
    text = ApiProject(
        "pets_api",
        project_dir,
        openapi_file="pet.yaml",
        body_type="opaque",
        code_dir=project_dir / "pets_api",
    ).render_makefile()

    assert "BODY_TYPE := opaque" in text
    assert "all: install regen lint" in text
    assert "regen: api-regen" in text
    assert "api-regen:" in text
    assert "api-gen generate $(OPENAPI_SPEC)" in text
    assert "--project-dir" not in text
    assert "PROJECT_DIRECTORY" not in text
    assert "--body-type $(BODY_TYPE)" in text
    assert "--config $(GEN_CONFIG)" in text
    assert "$(UV_RUN) api-gen generate" in text
    assert "cli-gen" not in text
    assert "suggest:" in text
    assert "##@ Layout" in text
    assert "tree-suggest:" in text
    assert "layout tree $(SUGGESTED_FILE)" in text
    assert "tree-layout:" in text
    assert "layout tree $(LAYOUT_FILE)" in text
    assert "update:" in text
    assert "layout-update:" not in text
