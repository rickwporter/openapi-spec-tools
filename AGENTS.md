# Repository guide

## What this project is

This project provides a set of Python utilities for working on OpenAPI specifications. It has a CLI for many functions (e.g. OpenAPI spec analysis, modification). It also provides the ability to generate a CLI or API from a layout file -- the layout file allows the user to customize the generated code, and the layout file may also be generated.

## Commands

- Install: `make install` (or `uv sync`)
- Lint: `make lint` (or `uv run ruff check`); auto-fix with `make delint`
- Tests: `make test` (or `TEST_TARGET=tests/cli/test_tags.py make test`)
- Coverage: `make cov` for branch coverage (or `TEST_TARGET=tests/cli/test_tags.py make cov`) 
- Build: `make wheel` (or `uv build`)
- Full check: `make all`

## Project layout

- `openapi_spec_tools/` contains the code modules:
    - `core/` contains general purpose items which may be useful on their own
    - `cli/` contains the CLI commands users run
    - `base_gen/` contains the common project and code generation capabilities
    - `api_gen/` contains the API project and code generation capabilities
    - `cli_gen/` contains the CLI project and code generation capabilities
    - `layout/` contains the things related to layout (e.g. generation, checking, etc)
- `docs/` contains detailed user-facing documentation 
- `examples/` contains examples which use layout, API, and CLI code generation capabilities.
- `tests/` contains tests with sub-directories mirroring the sub-modules which are directories.
- `tests/assets/` contains the assets used during tests.
- `tools/` contains code used for managing example project dependencies, generating OAS client code, and a sample pets server

## Coding conventions

- Keep code compatible with Python 3.10+.
- Match existing patterns before introducing new ones.
- Keep changes scoped to the requested task.
- Prefer existing utilities and dependencies.
- Add or update tests when changing behavior to maintain 100% coverage.
- Prefer small, focused modules with explicit types.
- Match existing component and file naming patterns.
- In main code, use `openapi_spec_tools.core.OasField` values for accessing, and the enum `.value` when updating.
- In tests, use `tests.constants` for standard OpenAPI key values
- Do not hand-edit generated example packages. Change the generator, then regenerate.
- After generator or copied-runtime changes, keep regenerated example files in the working tree.
- The files with leading `_` are copied from the main project to the example projects during generation. The leading `_` helps identify them, and avoid potential conflict with generated files.
- `make all` regenerates `EXAMPLE_GEN_DIRS`. CI also checks the other example dirs.
- Shared CLI options go into `openapi_spec_tools/cli/arguments.py` to be shared between `openapi_spec_tools.cli` sub-modules.
- Avoid adding dependencies unless explicitly told to do so. When doing so, update top-level `pyproject.toml` and run `make uv-update`.
- Update user-facing `docs/` as prudent.

## Testing

- Focused testing can be done with `uv run pytest <filename>`.
- Focused code coverage measurements can be done with `uv run coverage run --branch -m pytest <filename>`, or `TEST_TARGET=<filename> make cov`.
- When modifying CLI output, make sure it works on Windows with minimal adjustments. Prefer `tests.helpers.StringIo` and `tests.cli.helpers.plain`.
- When using `typer.CliRunner` in `tests/cli/`, use the `cli_terminal_width_env` fixture.
- Maintain 100% branch coverage of `openapi_spec_tools`. Use `# pragma: no cover` only for the same cases already marked that way.
- Put fixtures in `tests/assets/`.
- Name layout fixtures with a `layout_` prefix.
- Load them with `tests.helpers.asset_filename` / `open_test_oas`.

## Verification

Before calling work finished, run `make all`. If the command fails, fix the issue and rerun it.
