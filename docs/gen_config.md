# Generator Config

The `BaseGenerator` is the basis for both CLI and API code generation.
It can be configured using a YAML file with properties that help control outputs.

## How it works

The `BaseGenerator` constructor accepts a `BaseConfig` object named `config` as an optional parameter.
`CliGenerator` accepts a `CliConfig`, and `ApiGenerator` accepts an `ApiConfig`. Both of those types
derive from `BaseConfig` and add options that apply only to that generator.
The generator constructors initialize most data members with the first non-`None` value in order of:
* passed parameter
* configured parameter
* the default

In both `api-gen` and `cli-gen`, there is a `--config` option where users can specify the configuration file name.
`cli-gen generate` loads the file as `CliConfig`. `api-gen generate` loads the file as `ApiConfig`.
`cli-gen project-files` writes `cli_config.yaml`. `api-gen project-files` writes `api_config.yaml`.
Unknown properties in that file are an error. `--strict` is the default on `api-gen generate` and `cli-gen generate`. `--no-strict` ignores unknown properties.

## Configuration Options

Here are the shared configuration options, and a general idea of their scope.

| Field | Description |
| --- | --- |
| `package_name` | Python package name written into generated imports and copied files. |
| `supported_content` | Content types checked when selecting a request body. The first match is used. Defaults to `application/json`, `application/vnd.api+json`, and `application/yaml`. |
| `max_help_length` | Maximum length of generated help text before it is truncated. |
| `reserved` | Names that generated functions and variables must not use. |
| `conflict_suffix` | Text appended when a generated name is in `reserved`. |
| `copyright` | Header text written at the top of generated files. A path to an existing file is read as that text. |
| `infra_files` | Source-to-destination map of infrastructure modules copied into the generated package. |
| `infra_replacements` | Text replacements applied while copying infrastructure files. |
| `test_files` | Source-to-destination map of test modules copied into the test directory. |
| `test_replacements` | Text replacements applied while copying test files. |
| `env_host` | Environment variable name, or list of names, for the API host. |
| `env_key` | Environment variable name, or list of names, for the API key. |
| `env_timeout` | Environment variable name, or list of names, for the request timeout. |
| `env_log_level` | Environment variable name, or list of names, for the log level. |
| `default_host` | API host used when the environment variable is unset. The first OpenAPI server URL is used when this is omitted. |
| `default_log_level` | Log level used when the environment variable is unset. |
| `default_timeout` | Request timeout, in seconds, used when the environment variable is unset. |
| `error_handling` | How to handle generation errors such as duplicate arguments, unknown parameter types, or missing path parameters. `ignore` logs the error and continues. `defer` records the errors and continues. `immediate` raises when the error is found. Defaults to `defer`. |

## CLI Configuration Options

These options apply to CLI generation only.

| Field | Description |
| --- | --- |
| `raw_body` | When true, generated CLI commands with a request body accept `--raw-body`. Defaults to true. |
| `no_arg_help` | When true, generated CLI commands with a required path argument include `no_args_is_help=True`. Defaults to true. |
| `hide_deprecated` | When true, deprecated operations are generated as hidden commands. Defaults to true. |

## API Configuration Options

These options apply to API generation only.

| Field | Description |
| --- | --- |
| `body_type` | Request body handling for generated API functions. `flat` unrolls nested body properties into function arguments when possible. `property` uses top-level body properties as function arguments. `opaque` takes the request body as a single argument. Defaults to `flat`. |

## Example

Currently, the `examples/cloudtruth-gen-cli/` uses a configuration file ([gen_config.yaml](../examples/cloudtruth-gen-cli/gen_config.yaml)) for CLI generation.
