# the first target is the default, so just run help
help: ## This message
	@echo "===================="
	@echo " Available Commands"
	@echo "===================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[$$()% a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)


LAYOUT_FILE := layout.yaml
LAYOUT_CONFIG := layout_config.yaml
GEN_CONFIG := cli_config.yaml
SUGGESTED_FILE := suggested.yaml
OPENAPI_SPEC := sumup.json
CODE_DIRECTORY := sumup_cli

UV_RUN ?= uv run


###########
##@ General
default: help

wheel: ## Build the wheel package that is installable
	uv build

install: ## Install the package
	uv sync

all: suggest update regen lint install ## Perform a full cycle
	$(UV_RUN) sumup-cli --help
	$(UV_RUN) sumup-cli commands

clean: cli-clean ## Remove build artifacts
	rm -rf __pycache__ .ruff_cache dist

###########
##@ Layout
layout-lint:  ## Check the layout file format
	$(UV_RUN) layout check $(LAYOUT_FILE)

suggest: ## Generates the suggested layout for OAS
	$(UV_RUN) layout suggest $(OPENAPI_SPEC) $(SUGGESTED_FILE) --config $(LAYOUT_CONFIG)

tree-suggest: ## Display the suggested layout as a tree
	$(UV_RUN) layout tree $(SUGGESTED_FILE)

tree-layout: ## Display the layout as a tree
	$(UV_RUN) layout tree $(LAYOUT_FILE)

update: ## Suggest using updates to the hand tailored spec
	$(UV_RUN) layout copy-ops $(SUGGESTED_FILE) $(LAYOUT_FILE)

missing: ## Print the OAS operations not in the layout
	$(UV_RUN) layout missing $(LAYOUT_FILE) $(OPENAPI_SPEC)

###########
##@ Code generation
regen: cli-regen ## Regenerates generated code

cli-gen: layout-lint ## Generate CLI code
	$(UV_RUN) cli-gen generate $(OPENAPI_SPEC) --layout-file $(LAYOUT_FILE) --no-tests --config $(GEN_CONFIG)

cli-clean: ## Remove generated code
	cd $(CODE_DIRECTORY) && find . ! -name '__init__.py' -delete

cli-regen: cli-clean cli-gen ## Regenerate CLI code

###########
##@ Linting
lint: ## Check code formatting
	$(UV_RUN) ruff check

delint: ## Fix formatting issues
	$(UV_RUN) ruff check --fix
