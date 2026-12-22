[![codecov](https://codecov.io/gh/rickwporter/openapi-spec-tools/branch/main/graph/badge.svg)](https://codecov.io/gh/rickwporter/openapi-spec-tools)

# openapi-spec-tools

This is a collection of tools for using OpenAPI specifications. The OpenAPI community has a plethora of tools, and this is intended to supplement those. The tools here provide functionality that has not been readily available elsewhere.

## Getting started

The project has been published to PyPi, so you should be able to install it with something like one of the following (depending on how you do Python package management):
```terminal
% pip install openapi-spec-tools
% uv add openapi-spec-tools
```

Generally, there are two intended ways to utilize this package:
* Use the CLI tools to perform actions
    * `oas` - analyzing and modifying an OpenAPI spec
    * `layout` - generating and analyzing a JSON or YAML file that provides structure to the CLI/API generator
    * `cli-gen` - generates a CLI from an OpenAPI spec (and optionally a layout file)
    * `api-gen` - generates API code from an OpenAPI spec (and optionally a layout file)
* Use the code in the Python modules for your own purpose

The sections below provide a brief description with links to more examples and details.

## OAS

The `oas` script provides a tool for analyzing and modifying an OpenAPI spec. See [oas.md](docs/oas.md) for more info.

Here's a trivial example:
```terminal
(.env) % oas analyze models list pet.yaml 
Found 3 models:
    Error
    Pet
    Pets
(.env) % oas analyze models ops pet.yaml Pet
Found Pet is used by 3 operations:
    createPets
    listPets
    showPetById
(.env) % 
```

## Layout

The CLI and API generation allow users to specify a layout file to reduce assumptions. More information about the layout generation, format and schema are covered in [layout.md](docs/layout.md). 

## CLI Generation

The `cli-gen` tool allows users to create a user-friendly CLI using the OpenAPI spec and a layout file. The layout file provides the CLI structure and refers to the OpenAPI spec for details of operations.  [layout.md](docs/layout.md) has more details about the layout file, and the [cli_gen.md](docs/cli_gen.md) has more info about CLI generation.

Turn a simple layout like:
```YAML
main:
  description: Manage pets
  operations:
    - name: add
      operationId: createPets
```

Into code that produces a CLI that has commands like:
```terminal
% pets add --help
                                                                                                                                                        
 Usage: pets add [OPTIONS]                                             

 Create a pet
 
╭─ Options ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --id                 INTEGER                                                                                                                         │
│ --name               TEXT                                                                                                                            │
│ --tag                TEXT                                                                                                                            │
│ --owner              TEXT                                                                                                                            │
│ --api-host           TEXT                              API host address [env var: API_HOST]                                                          │
│ --api-key            TEXT                              API key for authentication [env var: API_KEY]                                                 │
│ --api-timeout        INTEGER                           API request timeout in seconds for a single request [env var: API_TIMEOUT] [default: 5]       │
│ --log                [critical|error|warn|info|debug]  Log level [env var: LOG_LEVEL] [default: warn]                                                │
│ --format             [table|json|yaml]                 Output format style [env var: OUTPUT_FORMAT] [default: table]                                 │
│ --style              [none|bold|all]                   Style for output [env var: OUTPUT_STYLE] [default: all]                                       │
│ --help                                                 Show this message and exit.                                                                   │
╰──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
% 
```

See the examples in `examples/` for some more complete works.

The CLI generator can be configured using a YAML file. For more details, see [gen_config.md](docs/gen_config.md).

Use `cli-gen project-files` to quickly bootstrap your CLI project. More details are in [cli_gen.md](docs/cli_gen.md). 


## API Generation

The `api-gen` tool allows users to generate API code using the OpenAPI spec. The generated Python code provides type hints and helpful comments, but does no real checking of the arguments and/or return values. The return values are typically dictionaries instead of a data class, such as the models provided in the standard OpenAPI generator. [api_gen.md](docs/api_gen.md) has more info about API generation.

The API generator can be configured using a YAML file. For more details, see [gen_config.md](docs/gen_config.md).

Use `api-gen project-files` to quickly bootstrap your API project. More details are in [api_gen.md](docs/api_gen.md).

## Contributing

The [contributing.md](docs/contributing.md) has more information about getting setup as a developer.

The [TODO.md](TODO.md) has some ideas where this project can be improved and expanded -- please add your ideas here, or email Rick directly (rickwporter@gmail.com). 
