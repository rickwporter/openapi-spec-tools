# Repository guide

## What this project is

This project provides a set of Python utilities for working on OpenAPI specifications. It has a CLI for many functions (e.g. OpenAPI spec analysis, modification). It also provides the ability to generate a CLI or API from a layout file -- the layout file allows the user to customize the generated code, and the layout file may also be generated.

## Commands

- Install: `uv sync`
- Run locally: `uv run`
- Run tests: `uv run pytest`
- Run lint: `uv run ruff check`
- Build: `uv build`

## Project layout

- `openapi_spec_tools/` contains the code modules:
    - `core/` contains general purpose items which may be useful on their own
    - `cli/` contains the CLI commands users run
    - `base_gen/` contains the common code generation capabilities
    - `api_gen/` contains the API code generation capabilities
    - `cli_gen/` contains the CLI code generation capabilities
    - `layout/` contains the things related to layout (e.g. generation, checking, etc)
- `examples/` contains examples which use layout, API, and CLI code generation capabilities.
- `tests/` contains tests with sub-directories mirroring the sub-modules which are directories.
- `tests/assets/` contains the assets used during tests.
- `tools/` contains code used for managing example project dependencies, generating OAS client code, and a sample pets server

## Coding conventions

- Match existing patterns before introducing new ones.
- Keep changes scoped to the requested task.
- Prefer existing utilities and dependencies.
- Add or update tests when changing behavior to maintain 100% coverage.
- Prefer small, focused modules with explicit types.
- Match existing component and file naming patterns.
- In main code, use `OasField` values for accessing, and the enum `.value` when updating.
- In tests, use `tests.constants` for standard OpenAPI key values

## Testing

- Focused testing can be done with `uv run pytest <filename>`.
- Focused code coverage measurements can be done with `uv run coverage run --branch -m pytest <filename>`
- When modifying CLI output, make sure it works on Windows with minimal adjustments.
- When using `typer.CliRunner` in `tests/cli/`, use the `cli_terminal_width_env` fixture.

## Verification

Before calling work finished, run `make all`. If the command fails, fix the issue and rerun it.
