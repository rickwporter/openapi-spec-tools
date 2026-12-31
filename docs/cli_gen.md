# CLI Generation

The CLI generation tool helps users create a CLI that talks to their service. The CLI structure is provided in a JSON or YAML file, referred to as the layout file. The layout file links the CLI structure into the OpenAPI specification. More details on layout file format are available in [layout.md](layout.md).

## Getting Started

To help bootstrap users quickly, a `cli-gen project-files` command was added to set up a Python project for the CLI. The original steps for creating the project manually were moved to [Manual project creation](#manual-project-creation). The rest of this assumes that you have `uv` and this package installed.

The project files command can write the project files for you:
```shell
# copy your OpenAPI spec into the directory for your project (e.g. openapi.yaml in this case), and initialize project
cli-gen project-files openapi.yaml --package <package-name>
```

Here are the files that are generated:
* `pyproject.toml` with the generated CLI dependencies and a script entry
* `uv.lock` corresponds to the "resolved" items in the `pyproject.toml`
* `README.md` with sections on using the CLI, and CLI development
* `layout_config.yaml` provides brief description of other layout config options. The following detected in the OpenAPI specification: 
    * Path prefixes such as `/api/v1` or `/v1`
    * Pagination parameter names such as `page_size`, or `offset`.
* `cli_config.yaml` sets `package_name`, and provides brief description of other generation config options
* `Makefile` with several common `make` targets (more info below)
* `<module_name>/__init__.py` - empty init file required for `uv` to work correctly (the module-name is derived from the `--package` value).

Generation fails when any of those files already exist. Tests are omitted by default. Pass `--tests` to include pytest, coverage, and the test Makefile targets.

After setting up the project, you can get to a working CLI with the following steps:
```shell
# build the suggested.yaml file from the OpenAPI specification
make suggest

# initialize the layout file from the suggested layout
cp suggested.yaml layout.yaml

# generate the CLI code
make cli-gen

# verify your CLI
uv run <package-name> --help
```

The `Makefile` has several other targets which can be seen just by typing `make`.

## Background

A CLI is something that many seasoned developers utilize (yeah, old guys like Rick). A CLI is a common tool to use when trying to determine whether there's an issue with the API or the GUI. This tool leverages learning from a couple jobs where CLI development was being done various ways. This documents some of the design decisions.

### Use of Python

Python is relatively easy to read, write, understand, and debug. It has good frameworks for a CLI, and is Rick's most frequently used language (at the time of writing).

### Use of Typer

The [typer project](https://github.com/fastapi/typer) provides a user friendly product. It also provides a developer friendly interface that makes code generation relatively easy (e.g. help is colocated with the variables).

### Use of rich-objects

The [rich-objects](https://github.com/rickwporter/rich-objects) was effectively created to be the display layer for this project. Rather than repeatedly test the code here, it was moved into a separate repository/package. By putting it in another location, Python projects other than generated CLIs could also use it quite readily.

### Layout File

It is difficult to get a good CLI structure through inference from the OAS. Rather than get it wrong, let the user tell you what the CLI should look like. Hopefully, the layout structure is easy to extend over time. 

The `layout suggest` command is a tool which attempts to infer a CLI structure from the OAS. It is most useful for generating an initial attempt at a layout file.

### No OpenAPI Models

There were a couple reasons that drove development in the direction of not using output from the [OpenAPI Generator](https://github.com/OpenAPITools/openapi-generator):
1. Runtime performance
1. Service Non-Conformance

The runtime performance suffered when using OpenAPI generated apis/models. The models were loaded from each module which took a lot of time on each user command. As there got to be 500+ operations/models, the load time just to get help from the CLI took upwards of 4 seconds.

Not all services do a good job of adhering to their OpenAPI specification. For example, some provide an integer in cases when the OAS says they will return a string. Failures to parse server responses due to non-conformant data caused a bad user experience (leading users to blame the CLI). The CLI is not the tool to test adherence to the OAS.

### Modules

The modules whose names start with an underscore (`_`) are modules that get "copied" to the projects using the CLI generation. These modules can refer to other modules with the leading underscore in the name, but should not refer to the modules without the leading underscore. 

Here are some quick explanations of the `openapi_spec_tools` modules:
* `cli/cli_gen` - code for the `cli-gen` commands. This should remain rather thin -- most utility functions should live (and be tested) elsewhere such that other developers can use them
* `cli_gen/cli_project` - writes the project files for a generated CLI package
* `cli_gen/cli_generator` - contains the `CliGenerator` class with bulk of logic for generating CLI code
* `cli_gen/files` - utilities to create/copy CLI files

Shared generation behavior lives in `base_gen`.

### Extension

The `CliGenerator` was done in an object-oriented fashion to allow for easier extensions by others if they decide to fork the repository. Some utility functions were left out of the object-oriented, but those should not be anything where an override is needed.

The OpenAPI spec objects are treated as dictionaries to allow for easier extension. This means your additional properties should be forwarded to the point where you can use those in CLI generation.

There are a few `OasField` values that are added to when changing bodies and parameters into a flat list of properties that are used to create the CLI. For example, the `x-path` is added to avoid the need for maintaining the OpenAPI specification hierarchy when creating the CLI. The `*_settable_properties` functions flatten the body/parameter properties and sub-objects into one list of properties -- this avoids all the need to walk the hierarchy several times.

## Manual project creation

This section describes the essential things that are done in project creation. The [Getting Started](#getting-started)  section has been updated to use the `cli-gen project-files` command to automate much of the work in this section. It has been left here to provide an alternate means of getting your project up and going, and provide understanding of the project.

uv is the tool that is being used in this project, but you can use almost any virtual environment.

Here's an overview of the steps:
1. Create your virtual environment with required dependencies
1. Add OpenAPI specification
1. Create CLI layout file
1. Run code generation tool

The sections below walk through a "widget" service. The `examples/pets-cli` is provided as a more concrete, complete example.

### Creating virtual environment

uv is the tool that is being used in this project, but you can use almost any virtual environment.

Here are the steps used for creating a CLI:
```terminal
# creates the main project, including src/widgets and a script entry
uv init --package widgets
cd widgets

# adds the runtime dependencies
uv add typer rich requests

# add the development tools
uv add --group dev ruff pytest coverage openapi-spec-tools
```

`uv init --package` adds a `[project.scripts]` entry. After generation, point that script at the generated module, for example `widgets.main:app`.

Add the `tools.ruff*` sections to help check formatting.

### Add OpenAPI specification

The OpenAPI specification (OAS) defines the interface for talking to your service. The layout file creates a link between the CLI and the OAS using the `operationId` from the specification.

### Create CLI layout file

The CLI layout file provides the structure to the CLI, and refers to the OAS operations for the details. 

The easiest way to get started is to get a suggested layout file using `layout suggest` for your OpenAPI specification. This creates a layout file that uses the path names to form the CLI structure, and uses all the OpenAPI spec operations. This process is imperfect, but provides a good starting point.

A short example of a `widget` service is provided below. The idea is that your OAS would define the operations referred to by `operationId`.

```yaml
main:
  description: Manage widgets
  operations:
  - name: add
    operationId: widget_create
  - name: delete
    operationId: widget_delete
  - name: list
    operationId: widget_list
  - name: update
    operationId: widget_patch
  - name: set
    operationId: widget_put
  - name: show
    operationId: widget_get
```

The `name` fields are the commands that the CLI user will type. The `operationId` tells the generation tool what that command does -- it pulls information about the request body (if any), parameters, and help based on the `operationId`.

More details are provided in [layout.md](layout.md).

### Run the CLI generation tool

CLI generation reports an error when a path template names a parameter that the OpenAPI operation does not declare. Path parameters are required, so a command cannot be generated without them. Use `bugIds` in the layout file to skip those operations. The same check runs during API generation.

The CLI generation tools are installed as `cli-gen`. The command to generate the CLI code looks like:
```terminal
cli-gen generate openapi.yaml --package widgets --layout-file layout.yaml --code-dir src/widgets --test-dir tests --tests
```

This puts all the generated code into `src/widgets/`, and test code into `tests/`.

The generation tool overwrites existing files with new content, so it is expected that you will need to run this many times to get a complete CLI for your service. However, it does NOT delete previously generated files, so just be aware that you will need to manually delete files associated with an old sub-command.

The CLI generator can be configured using a YAML file. For more details, see [gen_config.md](gen_config.md).
