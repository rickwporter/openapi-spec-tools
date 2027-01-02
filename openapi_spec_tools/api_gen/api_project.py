"""Generate project files for a generated API package."""
from pathlib import Path

from openapi_spec_tools.api_gen.types import BodyType
from openapi_spec_tools.base_gen.base_project import BaseProject

API_DEPENDENCY_NAMES = ("requests", "pyyaml", "pydantic")
DEFAULT_API_CONFIG = "api_config.yaml"
API_GEN_CONFIG_TEXT = """\
# body_type: request body handling for generated API functions.
#   flat unrolls nested body properties into function arguments when possible.
#   property uses top-level body properties as function arguments.
#   opaque takes the request body as a single argument. Defaults to flat.
#   The generated file sets this property.
"""


class ApiProject(BaseProject):
    """Generate project files for a generated API."""

    dependency_names = API_DEPENDENCY_NAMES
    project_label = "API"
    clean_target = "api-clean"
    regen_target = "api-regen"
    config_filename = DEFAULT_API_CONFIG

    def __init__(
        self,
        package_name: str,
        project_dir: str | Path,
        code_dir: str | Path | None = None,
        openapi_file: str | None = None,
        layout_file: str | None = None,
        config_file: str | None = None,
        include_tests: bool = False,
        body_type: str = BodyType.FLAT.value,
        local_path: str | None = None,
    ):
        """Store the API project data, including the request body type."""
        super().__init__(
            package_name,
            project_dir,
            code_dir=code_dir,
            openapi_file=openapi_file,
            layout_file=layout_file,
            config_file=config_file,
            include_tests=include_tests,
            local_path=local_path,
        )
        self.body_type = body_type

    def gen_config_comments(self) -> str:
        """Return the API generator configuration template."""
        return super().gen_config_comments() + API_GEN_CONFIG_TEXT

    def render_gen_config(self) -> str:
        """Render ``api_config.yaml`` with the module name and body type."""
        return super().render_gen_config() + f"body_type: {self.body_type}\n"

    def readme_usage(self) -> list[str]:
        """Return the API README usage section."""
        return [
            f"Install the package, then import `{self.module_name}`.",
            "",
            "```terminal",
            "uv sync",
            "```",
        ]

    def makefile_layout_lint_args(self) -> str:
        """Skip duplicate command names, which API generation does not require."""
        return " --no-op-dups"

    def makefile_all(self) -> list[str]:
        """Return the API Makefile ``all`` target."""
        return ["all: install regen lint ## Perform a full cycle"]

    def makefile_generation(self) -> list[str]:
        """Return the Makefile targets that generate API code."""
        return [
            "api-gen: layout-lint ## Generate API code",
            "\t$(UV_RUN) api-gen generate $(OPENAPI_SPEC) "
            "--layout-file $(LAYOUT_FILE) --config $(GEN_CONFIG)",
            "",
            "api-clean: ## Remove generated code",
            "\tcd $(CODE_DIRECTORY) && find . ! -name '__init__.py' -delete",
            "",
            "api-regen: api-clean api-gen ## Regenerate API code",
        ]
