# SumUp CLI

This project provides an example of using the `cli-gen project-files` to bootstrap a CLI project.

## History

This project was created in the following steps:
1. Add the OpenAPI specification `generated/sumup.json`
2. Add `Makefile` to automate testing
    * Only necessary for continued testing (would not be required for the `sumup-cli`)
3. Run `make project-files` to create Python project and other infrastructure
    * Uses `cli-gen project-files` to build things
4. Change to `generated/` and run `make suggest` to generate the `suggested.yaml`
5. In `generated/`, copy `suggested.yaml` to `layout.yaml`
6. From this directory, run `make gen` to generate all the CLI code

To do this as a standalone project, the top-level `Makefile` would not be needed. And, the `--local-path` parameters would not be required -- that is used to keep the example in sync with the parent.
