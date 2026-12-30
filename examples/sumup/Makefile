# the first target is the default, so just run help
help: ## This message
	@echo "===================="
	@echo " Available Commands"
	@echo "===================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[$$()% a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

PROJECT_DIR := generated
OPENAPI_SPEC := sumup.json
PACKAGE_NAME := sumup-cli
PACKAGE_DIR  := sumup_cli
LOCAL_TOOLS_DIR := ../../..

GEN_PROJECT_FILES := pyproject.toml
GEN_PROJECT_FILES += uv.lock
GEN_PROJECT_FILES += layout_config.yaml
GEN_PROJECT_FILES += cli_config.yaml
GEN_PROJECT_FILES += Makefile
GEN_PROJECT_FILES += README.md
GEN_PROJECT_FILES += $(PACKAGE_DIR)/__init__.py

UV_RUN ?= uv run

###########
##@ Project generation
project-clean: ## Removes generated project files
	cd $(PROJECT_DIR) && rm -f $(GEN_PROJECT_FILES)

project-files: project-clean ## Generates project files
	cd $(PROJECT_DIR) && $(UV_RUN) cli-gen project-files $(OPENAPI_SPEC) --package $(PACKAGE_NAME) --local-path $(LOCAL_TOOLS_DIR)

project-unlock: ## Remove uv.lock changes since PyPi updates can cause differences
	git checkout -- $(PROJECT_DIR)/uv.lock

###########
##@ CLI generation
cli-all: ## Generate CLI code
	make -C $(PROJECT_DIR) all

cli-clean: ## Remove generated CLI code
	make -C $(PROJECT_DIR) cli-clean

###########
##@ General
all: project-files cli-all ## Renerate the project files, and code

gen: project-files project-unlock ## Regenerate the project files

clean: cli-clean project-unlock ## Removes generated code
