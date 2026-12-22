"""Generate project files for a generated API package."""
from pathlib import Path

from openapi_spec_tools.base_gen.base_project import BaseProject

API_DEPENDENCY_NAMES = ("requests", "pyyaml", "pydantic")


class ApiProject(BaseProject):
    """Generate project files for a generated API."""

    dependency_names = API_DEPENDENCY_NAMES
    project_label = "API"
    clean_target = "api-clean"
    regen_target = "api-regen"

    def __init__(
        self,
        package_name: str,
        project_dir: str | Path,
        code_dir: str | Path | None = None,
        openapi_file: str | None = None,
        layout_file: str | None = None,
        config_file: str | None = None,
        prefixes: list[str] | None = None,
        include_tests: bool = False,
        body_type: str = "flat",
        local: bool = False,
    ):
        """Store the API project data, including the request body type."""
        super().__init__(
            package_name,
            project_dir,
            code_dir=code_dir,
            openapi_file=openapi_file,
            layout_file=layout_file,
            config_file=config_file,
            prefixes=prefixes,
            include_tests=include_tests,
            local=local,
        )
        self.body_type = body_type

    def readme_usage(self) -> list[str]:
        """Return the API README usage section."""
        return [
            f"Install the package, then import `{self.module_name}`.",
            "",
            "```terminal",
            "uv sync",
            "```",
        ]

    def makefile_variables(self) -> list[str]:
        """Return the API Makefile body-type variable."""
        return [f"BODY_TYPE := {self.body_type}"]

    def makefile_all(self) -> list[str]:
        """Return the API Makefile ``all`` target."""
        return ["all: install regen lint ## Perform a full cycle"]

    def makefile_generation(self) -> list[str]:
        """Return the Makefile targets that generate API code."""
        return [
            "api-gen: layout-lint ## Generate API code",
            "\t$(UV_RUN) api-gen generate $(OPENAPI_SPEC) "
            "--layout-file $(LAYOUT_FILE) "
            "--body-type $(BODY_TYPE) --config $(GEN_CONFIG)",
            "",
            "api-clean: ## Remove generated code",
            "\tcd $(CODE_DIRECTORY) && find . ! -name '__init__.py' -delete",
            "",
            "api-regen: api-clean api-gen ## Regenerate API code",
        ]
