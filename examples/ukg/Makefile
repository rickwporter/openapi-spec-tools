# the first target is the default, so just run help
help: ## This message
	@echo "===================="
	@echo " Available Commands"
	@echo "===================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[$$()% a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-28s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

SPECS := accruals
SPECS += benefits
SPECS += employees
SPECS += organization
SPECS += payroll
SPECS += personnel_actions
SPECS += scheduling
SPECS += timekeeping

uv_run ?= uv run
LAYOUT_CONFIG := config/layout.yaml

include $(addsuffix .mk,$(SPECS))

###########
##@ General
default: help

wheel: ## Build the wheel package that is installable
	uv build

install: ## Install the package
	uv sync

all: install gen lint ## Install, regenerate, and lint
	$(uv_run) ukg --help
	$(uv_run) ukg commands

clean: cli-clean ## Remove build artifacts and generated code
	rm -rf __pycache__
	rm -rf .ruff_cache
	rm -rf dist
	rm -rf *.egg-info

###########
##@ CLI generation
gen: $(addsuffix -gen,$(SPECS)) ## Regenerate every spec package

cli-clean: $(addsuffix -clean,$(SPECS)) ## Remove generated spec packages

suggest: $(addsuffix -suggest,$(SPECS))  ## Create suggested CLI layouts

layout-lint: $(addsuffix -layout-lint,$(SPECS))  ## Check updated layout files

###########
##@ Linting
lint: ## Check code formatting
	$(uv_run) ruff check

delint: ## Fix formatting issues
	$(uv_run) ruff check --fix

###########
##@ Sub-modules
# NOTE: all the included targets get include after this