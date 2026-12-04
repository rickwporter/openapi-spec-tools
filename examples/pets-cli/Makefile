# the first target is the default, so just run help
help: ## This message
	@echo "===================="
	@echo " Available Commands"
	@echo "===================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[$$()% a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

LAYOUT_FILE := layout.yaml
SUGGESTED_FILE := suggested.yaml
OPENAPI_SPEC := pet.yaml
PROJECT_DIRECTORY := .
PACKAGE_NAME := pets_cli

TEST_TARGET ?= tests
uv_run ?= uv run

###########
##@ General
default: help

wheel: ## Build the wheel package that is installable
	uv build

install: ## Install the package
	uv sync

all: install gen lint cov ## Perform a full cycle
	$(uv_run) pets --help

clean: ## Remove build artifacts
	rm -rf __pycache__
	rm -rf .ruff_cache
	rm -rf dist

###########
##@ CLI generation
gen: cli-regen ## Regenerate CLI code

layout-lint:  ## Check the layout file format
	$(uv_run) layout check $(LAYOUT_FILE)

layout-suggest: ## Create suggested layout file
	$(uv_run) layout suggest $(OPENAPI_SPEC) $(SUGGESTED_FILE) --prefix /pets

cli-gen: layout-suggest layout-lint ## Generate CLI code
	$(uv_run) cli-gen generate $(OPENAPI_SPEC) --package $(PACKAGE_NAME) --layout-file $(LAYOUT_FILE) --project-dir $(PROJECT_DIRECTORY)

missing: ## Print the OAS operations not in the layout
	$(uv_run) cli-gen unreferenced $(LAYOUT_FILE) $(OPENAPI_SPEC)

cli-clean: ## Delete generated CLI code
	cd $(PACKAGE_NAME) && find . ! -name '__init__.py' -delete
	rm -rf tests/

cli-regen: cli-clean cli-gen ## Regenerate CLI code

###########
##@ Linting
lint: ## Check code formatting
	$(uv_run) ruff check

delint: ## Fix formatting issues
	$(uv_run) ruff check --fix

###########
##@ Test
test: ## Run unit tests
	$(uv_run) pytest -v $(TEST_TARGET)

cov: ## Run unit tests with code coverage measurments
	$(uv_run) coverage run -m pytest -v $(TEST_TARGET)
	$(uv_run) coverage report -m
	$(uv_run) coverage html
