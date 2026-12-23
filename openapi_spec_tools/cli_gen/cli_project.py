"""Generate project files for a generated CLI package."""
from openapi_spec_tools.base_gen.base_project import CLI_GEN_CONFIG_TEXT
from openapi_spec_tools.base_gen.base_project import BaseProject

CLI_DEPENDENCY_NAMES = ("typer", "rich", "requests", "pyyaml", "rich-objects", "pydantic")
DEFAULT_CLI_CONFIG = "cli_config.yaml"


class CliProject(BaseProject):
    """Generate project files for a generated CLI."""

    dependency_names = CLI_DEPENDENCY_NAMES
    project_label = "CLI"
    clean_target = "cli-clean"
    regen_target = "cli-regen"
    config_filename = DEFAULT_CLI_CONFIG

    def gen_config_comments(self) -> str:
        """Return the CLI generator configuration template."""
        return super().gen_config_comments() + CLI_GEN_CONFIG_TEXT

    def pyproject_scripts(self) -> list[str]:
        """Return the CLI script entry for ``pyproject.toml``."""
        return [
            "[project.scripts]",
            "# this adds the main CLI function to allow calling directly from a shell",
            f'{self.package_name} = "{self.module_name}.main:app"',
            "",
        ]

    def ruff_ignores(self) -> list[str]:
        """Return per-file Ruff ignores for the generated CLI."""
        return [
            *super().ruff_ignores(),
            '    "SIM102",  # combine if-statements depends on number of required parameters (not worth changes)',
        ]

    def readme_usage(self) -> list[str]:
        """Return the CLI README usage section."""
        return [
            f"Install the package, then run `{self.package_name}`.",
            "",
            "```terminal",
            "uv sync",
            f"uv run {self.package_name} --help",
            "```",
            "",
            "Set `API_KEY` so commands do not need `--api-key` each time. Common command options are:",
            "",
            "* `--api-host` sets the API host",
            "* `--api-key` sets the API key",
            "* `--log` sets the log level",
            "* `--format` selects table, JSON, or YAML output",
            "* `--style` controls output highlighting",
            "",
            "The `commands` sub-command lists the commands under the current command.",
        ]

    def makefile_all(self) -> list[str]:
        """Return the CLI Makefile ``all`` target."""
        return [
            "all: suggest update regen lint install ## Perform a full cycle",
            f"\t$(UV_RUN) {self.package_name} --help",
            f"\t$(UV_RUN) {self.package_name} commands",
        ]

    def makefile_generation(self) -> list[str]:
        """Return the Makefile targets that generate CLI code."""
        tests_arg = "" if self.include_tests else " --no-tests"
        lines = [
            "cli-gen: layout-lint ## Generate CLI code",
            "\t$(UV_RUN) cli-gen generate $(OPENAPI_SPEC) "
            "--layout-file $(LAYOUT_FILE)"
            f"{tests_arg} --config $(GEN_CONFIG)",
            "",
            "cli-clean: ## Remove generated code",
            "\tcd $(CODE_DIRECTORY) && find . ! -name '__init__.py' -delete",
        ]
        if self.include_tests:
            lines.append("\trm -rf tests/")
        lines.extend([
            "",
            "cli-regen: cli-clean cli-gen ## Regenerate CLI code",
        ])
        return lines
