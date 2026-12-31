# API Generation

The API generation tool helps users create a Python package that talks to their service. The OpenAPI specification provides the operation details. A JSON or YAML layout file is optional, and can be used to group operations into modules. More details on layout file format are available in [layout.md](layout.md).

The generated Python code provides type hints and helpful comments from the OpenAPI specification. Return values are typically dictionaries, which keeps the generated package small and usable when a service drifts from its OpenAPI specification.

## Getting Started

To help bootstrap users quickly, an `api-gen project-files` command was added to set up a Python project for the API. The original steps for creating the project manually were moved to [Manual project creation](#manual-project-creation). The rest of this assumes that you have `uv` and this package installed.

The project files command can write the project files for you:
```shell
# copy your OpenAPI spec into the directory for your project (e.g. openapi.yaml in this case), and initialize project
api-gen project-files openapi.yaml --package <package-name>
```

Here are the files that are generated:
* `pyproject.toml` with the generated API dependencies
* `uv.lock` corresponds to the "resolved" items in the `pyproject.toml`
* `README.md` with sections on using the API, and API development
* `layout_config.yaml` provides brief description of other layout config options. The following detected in the OpenAPI specification: 
    * Path prefixes such as `/api/v1` or `/v1`
    * Pagination parameter names such as `page_size`, or `offset`.
* `api_config.yaml` sets `package_name` and `body_type`, and provides brief description of other generation config options
* `Makefile` with several common `make` targets (more info below)
* `<module_name>/__init__.py` - empty init file required for `uv` to work correctly (the module-name is derived from the `--package` value).

Generation fails when any of those files already exist. Pass `--body-type` to record the request body handling in `api_config.yaml`. The default body type is `flat`. `make api-gen` reads that value from the configuration file.

After setting up the project, you can get to a working API with the following steps:
```shell
# build the suggested.yaml file from the OpenAPI specification
make suggest

# initialize the layout file from the suggested layout
cp suggested.yaml layout.yaml

# generate the API code
make api-gen

# verify your API
uv run python -c "import <module-name>"
```

The `Makefile` has several other targets which can be seen just by typing `make`.

`api-gen generate` can also infer a layout from the OpenAPI paths when `--layout-file` is omitted. The generated `Makefile` uses a layout file so the module grouping stays under your control.

## Generated code

Each layout node that contains operations becomes a Python module. The module name is the node identifier converted to snake case. Each operation becomes a function named from the OpenAPI `operationId`.

For the petstore specification, `createPets` with the default `flat` body type looks like:
```python
def create_pets(
    id: int | None = None,  # see Pet for info [required]
    name: str | None = None,  # see Pet for info [required]
    tag: str | None = None,  # see Pet for info
    _api_host: str | None = None,  # API host, read from API_HOST if not provided, defaults to http://petstore.swagger.io/v1
    _api_key: str | None = None,  # API key for bearer auth, read from API_KEY if not provided
    _api_timeout: int | None = None,  # timeout for operation, read from API_TIMEOUT if not provided, defaults to 5
    _log_level: str | None = None,  # log level, read from API_LOG_LEVEL if not provided, defaults to info
) -> Any:
    ...
```

Callers can pass the host, key, timeout, and log level, or set `API_HOST`, `API_KEY`, `API_TIMEOUT`, and `API_LOG_LEVEL`. The first OpenAPI server URL is the default host when one is present.

The generated package also includes infrastructure modules copied into the package:
* `_constants.py` - default host and related constants
* `_environment.py` - environment variable helpers
* `_logging.py` - logging setup
* `_requests.py` - HTTP request helpers

### Body types

`body_type` in `api_config.yaml`, or `--body-type` on `api-gen generate`, controls how a request body is represented on functions that send one. Path, query, and header parameters stay the same for every body type.

| Body type | Request body handling |
| --- | --- |
| `flat` | Nested body properties are unrolled into function arguments when possible. The function rebuilds the request body. This is the default. |
| `property` | Top-level body properties become function arguments. Nested objects stay as dictionaries. |
| `opaque` | The request body is a single `body` argument that is sent through as provided. |

`examples/cloudtruth-api` generates all three body types for the same operations, which makes the differences easy to compare.

## Background

A generated API package is useful when you want typed Python functions over a service without taking on a full OpenAPI model layer. This documents some of the design decisions.

### Use of Python

Python is relatively easy to read, write, understand, and debug. The generated functions are ordinary Python, so they can be imported from scripts, notebooks, and other applications.

### Use of requests

The generated code uses the `requests` library through a small helper module. That keeps the runtime dependencies small, and keeps logging, headers, and error handling consistent across operations.

### Layout File

The layout file is optional for API generation. When it is omitted, `api-gen generate` infers module grouping from the OpenAPI paths. A layout file is still useful when you want to choose which operations are generated, how they are grouped, or which operations to skip with `bugIds`.

The `layout suggest` command is a tool which attempts to infer a structure from the OAS. It is most useful for generating an initial attempt at a layout file.

### No OpenAPI Models

There were a couple reasons that drove development in the direction of not using output from the [OpenAPI Generator](https://github.com/OpenAPITools/openapi-generator):
1. Runtime performance
1. Service Non-Conformance

Loading a large set of generated models on import adds startup cost. A generated API package that returns dictionaries stays cheaper to import and call.

Not all services do a good job of adhering to their OpenAPI specification. For example, some provide an integer in cases when the OAS says they will return a string. Returning the parsed response body lets callers work with the data the service actually sent.

### Modules

The modules whose names start with an underscore (`_`) are modules that get "copied" to the projects using the API generation. These modules can refer to other modules with the leading underscore in the name, but should not refer to the modules without the leading underscore.

Here are some quick explanations of the `openapi_spec_tools` modules:
* `cli/api_gen` - code for the `api-gen` CLI commands. This should remain rather thin -- most utility functions should live (and be tested) elsewhere such that other developers can use them
* `api_gen/api_project` - writes the project files for a generated API package
* `api_gen/api_generator` - contains the `ApiGenerator` class with shared logic for generating API modules
* `api_gen/flat_generator` - generates functions that unroll request body properties
* `api_gen/property_generator` - generates functions that take top-level request body properties
* `api_gen/opaque_generator` - generates functions that take the request body as a single argument

Shared generation behavior lives in `base_gen`.

### Extension

The generators were done in an object-oriented fashion to allow for easier extensions by others if they decide to fork the repository. Some utility functions were left out of the object-oriented, but those should not be anything where an override is needed.

The OpenAPI spec objects are treated as dictionaries to allow for easier extension. This means your additional properties should be forwarded to the point where you can use those in API generation.

There are a few `OasField` values that are added to when changing bodies and parameters into a flat list of properties that are used to create the API. For example, the `x-path` is added to avoid the need for maintaining the OpenAPI specification hierarchy when creating the API. The `*_settable_properties` functions flatten the body/parameter properties and sub-objects into one list of properties -- this avoids all the need to walk the hierarchy several times.

## Manual project creation

This section describes the essential things that are done in project creation. The [Getting Started](#getting-started) section has been updated to use the `api-gen project-files` command to automate much of the work in this section. It has been left here to provide an alternate means of getting your project up and going, and provide understanding of the project.

uv is the tool that is being used in this project, but you can use almost any virtual environment.

Here's an overview of the steps:
1. Create your virtual environment with required dependencies
1. Add OpenAPI specification
1. Create API layout file
1. Run code generation tool

The sections below walk through a "widget" service. The `examples/pets-api` is provided as a more concrete, complete example. The `examples/cloudtruth-api` shows the three body types in one project.

### Creating virtual environment

uv is the tool that is being used in this project, but you can use almost any virtual environment.

Here are the steps used for creating an API package:
```terminal
# creates the main project
uv init --name widgets-api
cd widgets-api

# adds the runtime dependencies
uv add requests pyyaml pydantic

# add the development tools
uv add --group dev ruff openapi-spec-tools
```

Add the `tools.ruff*` sections to help check formatting.

### Add OpenAPI specification

The OpenAPI specification (OAS) defines the interface for talking to your service. The layout file creates a link between the generated modules and the OAS using the `operationId` from the specification.

### Create API layout file

The API layout file groups operations into modules, and refers to the OAS operations for the details.

The easiest way to get started is to get a suggested layout file using `layout suggest` for your OpenAPI specification. This creates a layout file that uses the path names to form the module grouping, and uses all the OpenAPI spec operations. This process is imperfect, but provides a good starting point.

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

The `operationId` tells the generation tool what that function does -- it pulls information about the request body (if any), parameters, and help based on the `operationId`. The layout `name` fields are used by CLI generation. API generation names each function from the `operationId`.

More details are provided in [layout.md](layout.md).

### Run the API generation tool

API generation reports an error when a path template names a parameter that the OpenAPI operation does not declare. Path parameters are required, so a function cannot be generated without them. Use `bugIds` in the layout file to skip those operations.

The API generation tools are installed as `api-gen`. The command to generate the API code looks like:
```terminal
api-gen generate openapi.yaml --package widgets --layout-file layout.yaml --code-dir widgets --body-type flat
```

This puts all the generated code into `widgets/`.

The generation tool overwrites existing files with new content, so it is expected that you will need to run this many times to get a complete API for your service. Previously generated files that are no longer produced stay in place, so files associated with an old module need to be deleted manually.

The API generator can be configured using a YAML file. For more details, see [gen_config.md](gen_config.md).
