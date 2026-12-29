# sumup-cli

Generated CLI for sumup-cli.

## Usage

Install the package, then run `sumup-cli`.

```terminal
uv sync
uv run sumup-cli --help
```

Set `API_KEY` so commands do not need `--api-key` each time. Common command options are:

* `--api-host` sets the API host
* `--api-key` sets the API key
* `--log` sets the log level
* `--format` selects table, JSON, or YAML output
* `--style` controls output highlighting

The `commands` sub-command lists the commands under the current command.

## Development

This project is managed with uv. It is used to generate and update `pyproject.toml` and `uv.lock`.

The `Makefile` runs the common generation commands:

* `make suggest` writes `suggested.yaml` from the OpenAPI specification
* `make update` copies missing operations into `layout.yaml`
* `make cli-regen` regenerates the package

### Main components

* `sumup.json` - OpenAPI specification
* `layout_config.yaml` - hints for layout suggestions
* `suggested.yaml` - suggested layout
* `layout.yaml` - layout used to generate the package
* `cli_config.yaml` - generator configuration
* `sumup_cli/` - generated package
