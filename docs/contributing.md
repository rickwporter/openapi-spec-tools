# openapi-spec-tools Development

Thanks for thinking about contributing to the openapi-spec-tools project.

## Getting Started

There are many resources on cloning a repository, so that is not repeated here. 

This project uses Python as the programming language, and [uv](https://docs.astral.sh/uv/) for managing packages.

Install uv, then install the `openapi-spec-tools` package with all the dependencies (including the development tools).

```terminal
% make install
uv sync
```

`uv sync` creates a `.venv` in the project and installs the locked dependencies, including the development group. Your development environment is then ready for coding and testing.

## Workflow Hints

The project has been setup with `make` as a driver for most commands a develop may want. The `make help` is intended to provide a quick reference for those commands. Close variants of many of these commands are used in the CI pipeline.

The `make` targets will likely change, but here's a snapshot of the help. 

```terminal
% make help
====================
 Available Commands
====================

Usage:
  make 
  help             This message

General
  all              Complete cycle: generate/lint/test everything
  clean            Remove build/test artifacts
  uv-update        Update uv lockfiles in top-level, and then all examples (part of release)

Build
  wheel            Build the wheel file
  install          Install package(s) and development tools
  uncommitted      Check for uncommitted changes

Lint
  lint             Check code formatting
  delint           Fix formatting issues
  toml-check       Check the project/sub-projects are using the same Python package versions

Test
  test             Run unit tests (use TEST_TARGET to scope)
  cov              Run unit tests with code coverage measurments (use TEST_TARGET to scope)

Examples
  example-all      Complete cycle on all examples
  example-gen      Generate example code (no tests)
  example-clean    Clean all examples
% 
```

The `make` command allows users to see the command that is run by design. This allows developers to run the `make` command and see what it is doing, so you can copy/modify the command if you want. The test commands have an overridable `TEST_TARGET` so you can do more focused testing. For example, if you only cared about measuring the `cli/tags.py` test coverage, you could do something like:

```terminal
% TEST_TARGET=tests/cli/test_tags.py make cov
uv run coverage run --branch -m pytest -v tests/cli/test_tags.py
============================= test session starts ==============================
platform darwin -- Python 3.10.21, pytest-9.2.0, pluggy-1.7.0 -- /Users/rick/src/openapi-spec-tools/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/rick/src/openapi-spec-tools
configfile: pyproject.toml
collecting ... collected 7 items

tests/cli/test_tags.py::test_tags_list[no-search] PASSED                 [ 14%]
tests/cli/test_tags.py::test_tags_list[search-simple] PASSED             [ 28%]
tests/cli/test_tags.py::test_tags_list[not-found] PASSED                 [ 42%]
tests/cli/test_tags.py::test_tags_list[path-item-corner-cases] PASSED    [ 57%]
tests/cli/test_tags.py::test_tags_show_success[found] PASSED             [ 71%]
tests/cli/test_tags.py::test_tags_show_success[path-item-corner-cases] PASSED [ 85%]
tests/cli/test_tags.py::test_tags_show_failure PASSED                    [100%]

============================== 7 passed in 0.18s ===============================
uv run coverage report -m
Name                                               Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------------------------
openapi_spec_tools/__init__.py                        17      0      0      0   100%
openapi_spec_tools/cli/oas.py                        160    160     54      0     0%   3-294
openapi_spec_tools/cli/tags.py                        61      0     26      0   100%
openapi_spec_tools/core/types.py                      83      5      0      0    94%   97-101
openapi_spec_tools/core/utils.py                     451    382    242      3    10%   26-32, 39, 43, 49-56, 83-93, 101-110, 115-120, 125-127, 132-135, 140-147, 152-159, 164-176, 187-217, 225-240, 245-249, 254, 263-267, 272-281, 287-293, 298-304, 312-336, 345-346, 352, 360-363, 368-376, 381-386, 392-401, 406-413, 426-427, 435, 493-509, 514-528, 537, 553-568, 573, 578-589, 599-605, 615-629, 635-653, 702-716, 730-791, 796-809, 814-841, 850-856, 861-873
...
----------------------------------------------------------------------------------------------
TOTAL                                               6398   5365   2250      3    12%
uv run coverage html
Wrote HTML report to htmlcov/index.html
% 
```

## Formatting

The project uses Python's `ruff` for formatting. The `make delint` attempts to correct formatting violations, but does not fix everything. The CI pipeline has a `Lint` job that verifies you comply with the formatting the same way the `make lint` checks.

## Testing

Testing and test coverage are very important aspects to maintain a package that works. It is expected that any code changes will have corresponding test changes, and possibly new/updated test assets. The `make cov` should be available in your local environment to allow for measuring code coverage. When making changes, it is often desirable to run a more targeted test using the command directly (e.g. `uv run pytest -vv --pdb tests/cli/test_tags.py -k search-simple`)

The files in `tests/assets/` are where all the YAML files (or others) should be put. The layout files should have a `layout_` prefix to distinguish them from the OpenAPI specifications.

## Submitting Code

The project has been setup with CI pipelines to help verify that coding and testing standards are adhered to. However, all the things that are done in the CI pipelines should be repeatable in a local development environment.

## Releasing

So far, the `openapi-spec-tools` version has been updated just prior to the release. When updating the version in `pyproject.toml`, the example projects need update, too! It is also a good time to udpate the project dependencies. After update the project version, run `make uv-update` to update the main and example projects.

Creating a new release is done using the Releases page from GitHub. The best way to generate release notes is using the button to do so. Upon creating a new release, it is automatically published to PyPi for consumption by others.

## tools/client/Makefile

The `tools/client/Makefile` file is an example of a `Makefile` to invoke the [OpenAPI generator](https://github.com/OpenAPITools/openapi-generator) via a container. The file can be copied/modified to be invoked with an OpenAPI specfication (other than `openapi.yaml`) and a real package name. For a more complete list of generator options, look at the [OpenAPI generator usage documentation](https://openapi-generator.tech/docs/usage#generate).

