"""Generate Python project files for generated API and CLI packages."""
from __future__ import annotations

import importlib.metadata
import subprocess
from abc import ABC
from abc import abstractmethod
from pathlib import Path
from typing import Any

import tomlkit

from openapi_spec_tools.core import determine_path_prefixes
from openapi_spec_tools.core import get_logger
from openapi_spec_tools.core import open_oas
from openapi_spec_tools.layout.pagination import infer_pagination
from openapi_spec_tools.layout.types import PaginationField

PYPROJECT_NAME = "pyproject.toml"
LOCK_NAME = "uv.lock"
MAKEFILE_NAME = "Makefile"
README_NAME = "README.md"
DEFAULT_OPENAPI_SPEC = "openapi.yaml"
DEFAULT_LAYOUT_FILE = "layout.yaml"
DEFAULT_LAYOUT_CONFIG = "layout_config.yaml"
LAYOUT_PAGINATION_KEYS = {
    PaginationField.PAGE_SIZE: "page_size_params",
    PaginationField.PAGE_START: "page_start_params",
    PaginationField.ITEM_START: "item_start_params",
    PaginationField.ITEM_PROP: "items_properties",
    PaginationField.NEXT_PROP: "next_properties",
}
LAYOUT_CONFIG_TEXT = """\
# Layout suggestion configuration for `layout suggest`.
# Every property is optional. Leave a property commented out to use the built-in default.
# See layout.md for the full description of each property.
#
# prefixes: path prefix removed before the remaining segments become commands.
#   Path parameters such as {id} are dropped. Defaults to an empty string.
# max_help_length: maximum length of a generated description before it is truncated.
#   Defaults to 80.
# supported_content: response content types inspected for pagination body properties.
#   The first matching type on a successful response is used. Defaults to
#   application/json, application/vnd.api+json, and application/yaml.
# common_operations: map of operationId segments and HTTP methods to command names.
#   The default map is documented in layout.md.
# page_size_params: query parameter name, or list of names, for the page size.
# page_start_params: query parameter name, or list of names, for the starting page.
# item_start_params: query parameter name, or list of names, for the starting item.
# items_properties: response body property name, or list of names, that holds the items.
# next_properties: response body property name, or list of names, for the next-page URL.
#   Nested properties can use dotted notation, such as links.next.
# next_headers: response header name, or list of names, that holds the next-page URL.
# summary_fields: property name, or list of names, shown unless the user asks for full details.
# include_deprecated: when true, deprecated operations are written into the layout.
#   Defaults to false.
"""
GEN_CONFIG_TEXT = """\
# Generator configuration for `cli-gen generate` and `api-gen generate`.
# Every property is optional. Leave a property commented out to use the built-in default.
# See gen_config.md for the full description of each property.
#
# package_name: Python package name written into generated imports and copied files.
#   The generated file sets this property.
# supported_content: content types checked when selecting a request body.
#   The first match is used. Defaults to application/json, application/vnd.api+json,
#   and application/yaml.
# max_help_length: maximum length of generated help text before it is truncated.
# reserved: names that generated functions and variables must not use.
# conflict_suffix: text appended when a generated name is in reserved.
# copyright: header text written at the top of generated files.
#   A path to an existing file is read as that text.
# infra_files: source-to-destination map of infrastructure modules copied into the package.
# infra_replacements: text replacements applied while copying infrastructure files.
# test_files: source-to-destination map of test modules copied into the test directory.
# test_replacements: text replacements applied while copying test files.
# env_host: environment variable name, or list of names, for the API host.
# env_key: environment variable name, or list of names, for the API key.
# env_timeout: environment variable name, or list of names, for the request timeout.
# env_log_level: environment variable name, or list of names, for the log level.
# default_host: API host used when the environment variable is unset.
#   The first OpenAPI server URL is used when this is omitted.
# default_log_level: log level used when the environment variable is unset.
# default_timeout: request timeout, in seconds, used when the environment variable is unset.
# error_handling: how to handle generation errors such as duplicate arguments.
#   ignore logs the error and continues. defer records the errors and continues.
#   immediate raises when the error is found. Defaults to defer.
"""
CLI_GEN_CONFIG_TEXT = """\
# raw_body: when true, generated CLI commands with a request body accept --raw-body.
#   Defaults to true.
# no_arg_help: when true, generated CLI commands with a required path argument
#   include no_args_is_help. Defaults to true.
# hide_deprecated: when true, deprecated operations are generated as hidden commands.
#   Defaults to true.
"""
DEFAULT_SUGGESTED_FILE = "suggested.yaml"
PACKAGE_DIST_NAME = "openapi-spec-tools"

UV_BUILD_REQUIRES = "uv_build>=0.12.18,<0.13.0"

DEV_DEPENDENCY_NAMES = ("ruff",)
TEST_DEPENDENCY_NAMES = ("pytest", "coverage")

logger = get_logger(__name__)


def requirement_name(requirement: str) -> str:
    """Return the normalized distribution name from a requirement string."""
    name = requirement.split(";", maxsplit=1)[0].strip()
    for separator in ("[", ">", "<", "=", "!", "~"):
        name = name.split(separator, maxsplit=1)[0]
    return name.strip().lower().replace("_", "-")


def load_pyproject(path: Path) -> dict[str, Any]:
    """Load a ``pyproject.toml`` file."""
    with path.open(encoding="utf-8") as fp:
        return tomlkit.load(fp)


def find_top_level_pyproject(start: Path | None = None) -> Path | None:
    """Find the openapi-spec-tools ``pyproject.toml`` above this package."""
    origin = (start or Path(__file__)).resolve()
    directories = origin.parents if origin.is_file() else (origin, *origin.parents)
    for directory in directories:
        candidate = directory / PYPROJECT_NAME
        if not candidate.is_file():
            continue
        project = load_pyproject(candidate).get("project", {})
        if str(project.get("name", "")) == PACKAGE_DIST_NAME:
            return candidate
    return None


def _string_items(items: Any) -> list[str]:
    """Return string entries from a TOML array."""
    if not items:
        return []
    return [str(item) for item in items if isinstance(item, str)]


def _requirements_by_name(items: list[str]) -> dict[str, str]:
    """Index requirement strings by normalized distribution name."""
    return {requirement_name(item): item for item in items}


def _requirement(requirements: dict[str, str], name: str) -> str:
    """Return the requirement string for ``name``."""
    try:
        return requirements[name]
    except KeyError as ex:
        raise KeyError(f"missing dependency {name} in top-level {PYPROJECT_NAME}") from ex


def _installed_requirement(name: str) -> str:
    """Return a minimum-version requirement from an installed distribution."""
    try:
        return f"{name}>={importlib.metadata.version(name)}"
    except importlib.metadata.PackageNotFoundError:
        return name


def top_level_requirements() -> tuple[dict[str, str], str, str]:
    """Load dependency requirements, package version, and requires-python.

    Values come from the top-level ``pyproject.toml`` when that file is present.
    Installed package metadata is used when the source file is unavailable.
    """
    path = find_top_level_pyproject()
    if path is not None:
        document = load_pyproject(path)
        project = document.get("project", {})
        groups = document.get("dependency-groups", {})
        requirements = _requirements_by_name(_string_items(project.get("dependencies")))
        requirements.update(_requirements_by_name(_string_items(groups.get("dev"))))
        version = str(project.get("version") or importlib.metadata.version(PACKAGE_DIST_NAME))
        requires_python = str(project.get("requires-python") or ">=3.10")
        return requirements, version, requires_python

    requirements = {}
    for item in importlib.metadata.requires(PACKAGE_DIST_NAME) or []:
        if "extra ==" in item:
            continue
        requirement = item.split(";", maxsplit=1)[0].strip()
        requirements[requirement_name(requirement)] = requirement
    for name in DEV_DEPENDENCY_NAMES + TEST_DEPENDENCY_NAMES:
        requirements[name] = _installed_requirement(name)
    version = importlib.metadata.version(PACKAGE_DIST_NAME)
    requires_python = importlib.metadata.metadata(PACKAGE_DIST_NAME).get("Requires-Python") or ">=3.10"
    return requirements, version, requires_python


def module_root(project_dir: str | Path, code_dir: str | Path) -> str:
    """Return the uv build module root for code generated under ``project_dir``."""
    project = Path(project_dir).resolve()
    code = Path(code_dir).resolve()
    try:
        relative = code.relative_to(project)
    except ValueError:
        return ""

    parent = relative.parent
    if parent == Path("."):
        return ""
    return parent.as_posix()


def makefile_path(project_dir: str | Path, filename: str | Path | None, default: str) -> str:
    """Return a Makefile path, preferring a location relative to the project directory."""
    if not filename:
        return default

    path = Path(filename)
    try:
        return path.resolve().relative_to(Path(project_dir).resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _toml_list(items: list[str], indent: str = "    ") -> str:
    """Render a TOML array of strings."""
    lines = ",\n".join(f'{indent}"{item}"' for item in items)
    return f"[\n{lines},\n]"


class BaseProject(ABC):
    """Generate the project files shared by API and CLI packages.

    Subclasses provide the package-specific dependencies, descriptions, and
    generation commands.
    """

    dependency_names: tuple[str, ...] = ()
    project_label = "project"
    clean_target = "clean"
    regen_target = "regen"
    config_filename = ""

    def __init__(
        self,
        package_name: str,
        project_dir: str | Path,
        code_dir: str | Path | None = None,
        openapi_file: str | None = None,
        layout_file: str | None = None,
        config_file: str | None = None,
        include_tests: bool = False,
        local_path: str | None = None,
    ):
        """Store the project data used to write the generated files."""
        self.package_name = package_name
        self.project_dir = Path(project_dir)
        code = Path(code_dir) if code_dir else self.project_dir / package_name
        self.code_dir = code.with_name(code.name.replace("-", "_"))
        self.module_name = self.code_dir.name
        self.openapi_file = openapi_file or DEFAULT_OPENAPI_SPEC
        self.layout_file = layout_file or DEFAULT_LAYOUT_FILE
        self.config_file = config_file or self.config_filename
        self.include_tests = include_tests
        self.local_path = local_path
        self.oas: dict[str, Any] | None = None

    def description(self) -> str:
        """Return the project description."""
        return f"Generated {self.project_label} for {self.package_name}"

    def dependencies(self) -> tuple[list[str], list[str], str]:
        """Return runtime dependencies, development dependencies, and requires-python."""
        requirements, version, requires_python = top_level_requirements()
        dependencies = [_requirement(requirements, name) for name in self.dependency_names]
        dev_dependencies = [_requirement(requirements, name) for name in DEV_DEPENDENCY_NAMES]
        if self.include_tests:
            test_dependencies = [_requirement(requirements, name) for name in TEST_DEPENDENCY_NAMES]
            dev_dependencies = test_dependencies + dev_dependencies
        if self.local_path:
            dev_dependencies.append(PACKAGE_DIST_NAME)
        else:
            dev_dependencies.append(f"{PACKAGE_DIST_NAME}>={version}")
        return dependencies, dev_dependencies, requires_python

    def pyproject_scripts(self) -> list[str]:
        """Return project script entries for ``pyproject.toml``."""
        return []

    def ruff_ignores(self) -> list[str]:
        """Return per-file Ruff ignores for the generated project."""
        return ['    "RUF100",  # non-enabled: allow unused noqa values']

    @abstractmethod
    def readme_usage(self) -> list[str]:
        """Return the README usage section."""
        pass  # pragma: no cover

    def makefile_variables(self) -> list[str]:
        """Return Makefile variables specific to this project type."""
        return []

    def makefile_layout_lint_args(self) -> str:
        """Return extra arguments for the ``layout-lint`` check."""
        return ""

    @abstractmethod
    def makefile_all(self) -> list[str]:
        """Return the Makefile ``all`` target."""
        pass  # pragma: no cover

    @abstractmethod
    def makefile_generation(self) -> list[str]:
        """Return the Makefile targets that generate package code."""
        pass  # pragma: no cover

    def render_pyproject(self) -> str:
        """Render a ``pyproject.toml`` for this project."""
        dependencies, dev_dependencies, requires_python = self.dependencies()
        root = module_root(self.project_dir, self.code_dir)
        sections = [
            "[project]",
            f'name = "{self.package_name}"',
            'version = "0.1.0"',
            f'description = "{self.description()}"',
            f'readme = "{README_NAME}"',
            f'requires-python = "{requires_python}"',
            "classifiers = [",
            '    "Programming Language :: Python :: 3",',
            '    "Programming Language :: Python :: 3.10",',
            '    "Programming Language :: Python :: 3.11",',
            '    "Programming Language :: Python :: 3.12",',
            '    "Programming Language :: Python :: 3.13",',
            '    "Programming Language :: Python :: 3.14",',
            "]",
            f"dependencies = {_toml_list(dependencies)}",
            "",
        ]
        sections.extend(self.pyproject_scripts())
        sections.extend([
            "[dependency-groups]",
            f"dev = {_toml_list(dev_dependencies)}",
            "",
            "[tool.uv]",
            'default-groups = "all"',
            "",
        ])
        if self.local_path:
            sections.extend([
                "[tool.uv.sources]",
                f'{PACKAGE_DIST_NAME} = {{ path = "{self.local_path}", editable = true }}',
                "",
            ])
        sections.extend([
            "[tool.uv.build-backend]",
            f'module-name = "{self.module_name}"',
            f'module-root = "{root}"',
            "",
            "[build-system]",
            f'requires = ["{UV_BUILD_REQUIRES}"]',
            'build-backend = "uv_build"',
            "",
            "[tool.ruff]",
            "line-length = 150",
            "",
            "[tool.ruff.lint.isort]",
            "force-single-line = true",
            "split-on-trailing-comma = true",
            "",
            "[tool.ruff.lint.pylint]",
            "max-args = 25",
            "max-branches = 12",
            "max-returns = 10",
            "max-statements = 75",
            "",
            "[tool.ruff.lint.per-file-ignores]",
            '"*.py" = [',
            *self.ruff_ignores(),
            "]",
        ])

        if self.include_tests:
            sections.extend([
                "",
                "[tool.coverage.run]",
                'data_file = ".coverage"',
                "source = [",
                f'    "{self.module_name}",',
                "]",
                "",
                "[tool.coverage.report]",
                "exclude_lines = [",
                '    "pragma: no cover",',
                '    "@overload",',
                """    'if __name__ == "__main__":',""",
                "]",
            ])

        return "\n".join(sections) + "\n"

    def render_readme(self) -> str:
        """Render a README for this project."""
        openapi_spec = makefile_path(self.project_dir, self.openapi_file, self.openapi_file)
        layout = makefile_path(self.project_dir, self.layout_file, DEFAULT_LAYOUT_FILE)
        code_directory = makefile_path(self.project_dir, self.code_dir, self.package_name)
        lines = [
            f"# {self.package_name}",
            "",
            f"{self.description()}.",
            "",
            "## Usage",
            "",
            *self.readme_usage(),
            "",
            "## Development",
            "",
            "This project is managed with uv. It is used to generate and update `pyproject.toml` and `uv.lock`.",
            "",
            "The `Makefile` runs the common generation commands:",
            "",
            "* `make suggest` writes `suggested.yaml` from the OpenAPI specification",
            f"* `make update` copies missing operations into `{layout}`",
            f"* `make {self.regen_target}` regenerates the package",
            "",
            "### Main components",
            "",
            f"* `{openapi_spec}` - OpenAPI specification",
            "* `layout_config.yaml` - hints for layout suggestions",
            "* `suggested.yaml` - suggested layout",
            f"* `{layout}` - layout used to generate the package",
            f"* `{self.config_filename}` - generator configuration",
            f"* `{code_directory}/` - generated package",
            "",
        ]
        return "\n".join(lines)

    def render_makefile(self) -> str:
        """Render a Makefile for suggesting, updating layout, and regenerating code."""
        openapi_spec = makefile_path(self.project_dir, self.openapi_file, self.openapi_file)
        layout = makefile_path(self.project_dir, self.layout_file, DEFAULT_LAYOUT_FILE)
        gen_config = makefile_path(self.project_dir, self.config_file, self.config_filename)
        code_directory = makefile_path(self.project_dir, self.code_dir, self.package_name)

        lines = [
            "# the first target is the default, so just run help",
            "help: ## This message",
            '\t@echo "===================="',
            '\t@echo " Available Commands"',
            '\t@echo "===================="',
            "\t@awk 'BEGIN {FS = \":.*##\"; printf \"\\nUsage:\\n  make \\033[36m\\033[0m\\n\"} "
            "/^[$$()% a-zA-Z_-]+:.*?##/ { printf \"  \\033[36m%-15s\\033[0m %s\\n\", $$1, $$2 } "
            "/^##@/ { printf \"\\n\\033[1m%s\\033[0m\\n\", substr($$0, 5) } ' $(MAKEFILE_LIST)",
            "",
            "",
            f"LAYOUT_FILE := {layout}",
            f"LAYOUT_CONFIG := {DEFAULT_LAYOUT_CONFIG}",
            f"GEN_CONFIG := {gen_config}",
            f"SUGGESTED_FILE := {DEFAULT_SUGGESTED_FILE}",
            f"OPENAPI_SPEC := {openapi_spec}",
            f"CODE_DIRECTORY := {code_directory}",
            *self.makefile_variables(),
        ]
        if self.include_tests:
            lines.append("TEST_TARGET ?= tests")
        lines.extend([
            "",
            "UV_RUN ?= uv run",
            "",
            "",
            "###########",
            "##@ General",
            "default: help",
            "",
            "wheel: ## Build the wheel package that is installable",
            "\tuv build",
            "",
            "install: ## Install the package",
            "\tuv sync",
            "",
            *self.makefile_all(),
            "",
            f"clean: {self.clean_target} ## Remove build artifacts",
            "\trm -rf __pycache__ .ruff_cache dist",
            "",
            "###########",
            "##@ Layout",
            "layout-lint:  ## Check the layout file format",
            f"\t$(UV_RUN) layout check $(LAYOUT_FILE){self.makefile_layout_lint_args()}",
            "",
            "suggest: ## Generates the suggested layout for OAS",
            "\t$(UV_RUN) layout suggest $(OPENAPI_SPEC) $(SUGGESTED_FILE) --config $(LAYOUT_CONFIG)",
            "",
            "tree-suggest: ## Display the suggested layout as a tree",
            "\t$(UV_RUN) layout tree $(SUGGESTED_FILE)",
            "",
            "tree-layout: ## Display the layout as a tree",
            "\t$(UV_RUN) layout tree $(LAYOUT_FILE)",
            "",
            "update: ## Suggest using updates to the hand tailored spec",
            "\t$(UV_RUN) layout copy-ops $(SUGGESTED_FILE) $(LAYOUT_FILE)",
            "",
            "missing: ## Print the OAS operations not in the layout",
            "\t$(UV_RUN) layout missing $(LAYOUT_FILE) $(OPENAPI_SPEC)",
            "",
            "###########",
            "##@ Code generation",
            f"regen: {self.regen_target} ## Regenerates generated code",
            "",
            *self.makefile_generation(),
            "",
            "###########",
            "##@ Linting",
            "lint: ## Check code formatting",
            "\t$(UV_RUN) ruff check",
            "",
            "delint: ## Fix formatting issues",
            "\t$(UV_RUN) ruff check --fix",
        ])
        if self.include_tests:
            lines.extend([
                "",
                "###########",
                "##@ Test",
                "test: ## Run unit tests",
                "\t$(UV_RUN) pytest -v $(TEST_TARGET)",
                "",
                "coverage: cov",
                "cov: ## Run unit tests with code coverage measurments",
                "\t$(UV_RUN) coverage run -m pytest -v $(TEST_TARGET)",
                "\t$(UV_RUN) coverage report -m",
                "\t$(UV_RUN) coverage html",
            ])

        return "\n".join(lines) + "\n"

    def _write(self, filename: str, text: str) -> Path:
        """Write ``text`` to ``filename`` in the project directory."""
        self.project_dir.mkdir(parents=True, exist_ok=True)
        path = self.project_dir / filename
        path.write_text(text, encoding="utf-8", newline="\n")
        logger.info(f"Created {path.as_posix()}")
        return path

    def write_pyproject(self) -> Path:
        """Write ``pyproject.toml`` and return the file path."""
        return self._write(PYPROJECT_NAME, self.render_pyproject())

    def write_readme(self) -> Path:
        """Write ``README.md`` and return the file path."""
        return self._write(README_NAME, self.render_readme())

    def write_makefile(self) -> Path:
        """Write ``Makefile`` and return the file path."""
        return self._write(MAKEFILE_NAME, self.render_makefile())

    def read_oas(self) -> dict[str, Any]:
        """Read the OpenAPI specification and store it on the project."""
        try:
            spec = open_oas(self.openapi_file)
        except FileNotFoundError as ex:
            raise FileNotFoundError(f"failed to find {self.openapi_file}") from ex
        except Exception as ex:  # noqa: BLE001
            raise ValueError(f"unable to parse {self.openapi_file}: {ex}") from ex

        if not isinstance(spec, dict):
            raise ValueError(f"unable to parse {self.openapi_file}: expected a mapping")

        self.oas = spec
        return spec

    def layout_values(self, oas: dict[str, Any]) -> dict[str, str | list[str]]:
        """Return layout configuration inferred from the OpenAPI specification.

        Keys match ``layout_config.yaml`` properties. ``prefixes`` is included when path
        prefixes are found. Pagination keys map to the inferred parameter names.
        """
        values: dict[str, str | list[str]] = {}
        prefixes = determine_path_prefixes(oas)
        if prefixes:
            values["prefixes"] = prefixes
        found = infer_pagination(oas)
        for field, sources in found.items():
            names = [source.name for source in sources]
            values[LAYOUT_PAGINATION_KEYS[field]] = names[0] if len(names) == 1 else names
        # piggyback summary_fields on the items_properties
        summary = values.get("items_properties")
        if summary:
            values["summary_fields"] = summary
        return values

    def render_layout_config(self) -> str:
        """Render ``layout_config.yaml``, including detected prefixes and pagination when present."""
        text = LAYOUT_CONFIG_TEXT
        for key, value in self.layout_values(self.oas).items():
            values = [value] if isinstance(value, str) else value
            if len(values) == 1:
                text += f"{key}: {values[0]}\n"
            else:
                lines = "\n".join(f"  - {item}" for item in values)
                text += f"{key}:\n{lines}\n"
        return text

    def write_layout_config(self) -> Path:
        """Write ``layout_config.yaml`` and return the file path."""
        return self._write(DEFAULT_LAYOUT_CONFIG, self.render_layout_config())

    def gen_config_comments(self) -> str:
        """Return the commented generator configuration template."""
        return GEN_CONFIG_TEXT

    def render_gen_config(self) -> str:
        """Render the generator configuration with the Python module name."""
        return self.gen_config_comments() + f"package_name: {self.module_name}\n"

    def write_gen_config(self) -> Path:
        """Write the default generator configuration and return the file path."""
        return self._write(self.config_filename, self.render_gen_config())

    def write_package(self) -> Path:
        """Create the package directory and an empty ``__init__.py`` when needed."""
        self.code_dir.mkdir(parents=True, exist_ok=True)
        init_file = self.code_dir / "__init__.py"
        if not init_file.exists():
            init_file.write_text("", encoding="utf-8", newline="\n")
            logger.info(f"Created {init_file.as_posix()}")
        return init_file

    def lock(self) -> Path:
        """Generate ``uv.lock`` from the project ``pyproject.toml``."""
        pyproject = self.project_dir / PYPROJECT_NAME
        if not pyproject.exists():
            raise FileNotFoundError(f"failed to find {pyproject.as_posix()}")

        try:
            result = subprocess.run(
                ["uv", "lock"],
                cwd=self.project_dir,
                check=False,
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as ex:
            raise RuntimeError("uv is required to generate uv.lock") from ex

        if result.returncode != 0:
            message = (result.stderr or result.stdout or "uv lock failed").strip()
            raise RuntimeError(message)

        lock_file = self.project_dir / LOCK_NAME
        if not lock_file.exists():
            raise RuntimeError(f"uv lock did not create {lock_file.as_posix()}")
        logger.info(f"Created {lock_file.as_posix()}")
        return lock_file

    def existing_files(self) -> list[Path]:
        """Return project files that already exist in the project directory."""
        names = (
            PYPROJECT_NAME,
            README_NAME,
            MAKEFILE_NAME,
            LOCK_NAME,
            DEFAULT_LAYOUT_CONFIG,
            self.config_filename,
        )
        return [self.project_dir / name for name in names if (self.project_dir / name).exists()]

    def ensure_files_absent(self) -> None:
        """Raise when any generated project file is already present."""
        existing = self.existing_files()
        if not existing:
            return

        names = ", ".join(path.name for path in existing)
        raise FileExistsError(f"project files already exist: {names}")

    def generate(self) -> None:
        """Write the project files and generate ``uv.lock``.

        Fails when any of those files already exist.
        """
        self.ensure_files_absent()
        self.read_oas()
        self.write_pyproject()
        self.write_readme()
        self.write_makefile()
        self.write_layout_config()
        self.write_gen_config()
        self.write_package()
        self.lock()
