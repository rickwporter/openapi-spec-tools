# UKG CLI

This example generates one CLI package per OpenAPI spec in `specs/`, then mounts those packages on a hand-written `ukg` command.

Each spec keeps its own layout and generator config:

* `<name>.mk` — generate, clean, and missing-operation targets
* `config/layout.yaml` — shared prefixes and pagination for `layout suggest`
* `config/gen/<name>.yaml` — package name, host, and environment variables
* `layout/suggested/<name>.yaml` — layout suggested from the spec
* `layout/updated/<name>.yaml` — layout used to generate the package

Generated code is written to `ukg_cli/<name>/`. `ukg_cli/main.py` is not generated. It imports each spec package and registers it as a sub-command. `ukg commands` loads each package's `tree.yaml` and prints one tree.

## Development

```terminal
make install
make gen
uv run ukg --help
uv run ukg commands
```

`make <name>-suggest` writes `layout/suggested/<name>.yaml` from that spec using `config/layout.yaml`. `make <name>-gen` regenerates a single spec from `layout/updated/<name>.yaml`. `make <name>-missing` lists operations that the updated layout does not reference.

The employees spec suggests `list` for both the HCM and workforce collections. The workforce command in `layout/updated/employees.yaml` is named `wfm` so that layout checks cleanly.

### Layout Config

The layout configuration was done as one file [config/layout.yaml](config/layout.yaml) because the specifications were not large enough to warrant a separate layout configuration for each. The list of prefixes is long to accomodate the various specifications. This file is used for generating all the `layout/suggested/*.yaml` files with `layout suggest`.

### Generator Config

Each `<name>` has a separate configuration file in `config/gen/<name>.yaml`. 

Here are a couple important design notes:
* `package_name` translates to the sub-module within `ukg_cli`. 
* `env_host` and `env_key` provide lists that allow for setting separate host/key values in unique environment variables per spec.
* `env_timeout` and `env_log_level` provide more "universal" means of specifying values which apply across all specs
