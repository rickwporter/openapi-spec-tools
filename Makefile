# the first target is the default, so just run help
help: ## This message
	@echo "===================="
	@echo " Available Commands"
	@echo "===================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[$$()% a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

TEST_TARGET ?= tests
uv_run ?= uv run

# EXAMPLE_GEN_DIRS regenerate code each 'make all' (and in CICD pipeliens)
EXAMPLE_GEN_DIRS := examples/cloudtruth-api
EXAMPLE_GEN_DIRS += examples/cloudtruth-gen-cli
EXAMPLE_GEN_DIRS += examples/pets-cli
EXAMPLE_GEN_DIRS += examples/sumup
EXAMPLE_GEN_DIRS += examples/trains

# EXAMPLE_DIRS are kept updated with Python dependencies, but do NOT generate code by default
EXAMPLE_DIRS := $(EXAMPLE_GEN_DIRS)
EXAMPLE_DIRS += examples/close_cli
EXAMPLE_DIRS += examples/figma
EXAMPLE_DIRS += examples/github
EXAMPLE_DIRS += examples/launchdarkly
EXAMPLE_DIRS += examples/mangovoice
EXAMPLE_DIRS += examples/pets-api
EXAMPLE_DIRS += examples/sumup
EXAMPLE_DIRS += examples/ukg

default: help

###########
##@ General
all: lint toml-check example-gen lint cov wheel ## Complete cycle: generate/lint/test everything

# NOTE: due to example sub-projects, clean up all occurrances of these files/directories
clean: example-clean ## Remove build/test artifacts
	rm -rf `find . -name __pycache__`
	rm -rf `find . -name .pytest_cache`
	rm -rf `find . -name .ruff_cache`
	rm -rf `find . -name .coverage`
	rm -rf `find . -name htmlcov`
	rm -rf `find . -name dist`
	make -C tools clean

uv-update: ## Update uv lockfiles in top-level, and then all examples (part of release)
	uv sync --upgrade
	@for dname in $(EXAMPLE_DIRS); do \
		echo "Entering $${dname}" && cd $${dname} && uv sync --upgrade && cd - > /dev/null || exit 1; \
	done

###########
##@ Build
build: wheel
wheel: ## Build the wheel file
	uv build

prereq: install
install: ## Install package(s) and development tools
	uv sync

uncommitted: ## Check for uncommitted changes
	make -f uncommitted.mk check

###########
##@ Lint
lint: ## Check code formatting
	$(uv_run) ruff check

delint: ## Fix formatting issues
	$(uv_run) ruff check --fix

toml-check: ## Check the project/sub-projects are using the same Python package versions
	$(uv_run) tools/toml.py check .

###########
##@ Test
test: ## Run unit tests (use TEST_TARGET to scope)
	$(uv_run) pytest -v $(TEST_TARGET)

cov: ## Run unit tests with code coverage measurments (use TEST_TARGET to scope)
	$(uv_run) coverage run --branch -m pytest -v $(TEST_TARGET)
	$(uv_run) coverage report -m
	$(uv_run) coverage html

###########
##@ Examples
example-all: ## Complete cycle on all examples
	@for dname in $(EXAMPLE_DIRS); do \
		echo "Entering $${dname}" && make -C $${dname} all || exit 1; \
	done

example-gen: ## Generate example code (no tests)
	@for dname in $(EXAMPLE_GEN_DIRS); do \
		echo "Entering $${dname}" && make -C $${dname} gen || exit 1; \
	done

example-clean: ## Clean all examples
	@for dname in $(EXAMPLE_DIRS); do \
		echo "Entering $${dname}" && make -C $${dname} clean || exit 1; \
	done
