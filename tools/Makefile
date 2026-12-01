CLEAN_SUBDIRS := client
CLEAN_SUBDIRS += pets_server

#####################
# Targets
default: help

help: ## This message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}'

clean: ## clean up build artifacts
	@for dname in $(CLEAN_SUBDIRS); do \
		echo "Entering $${dname}" && make -C $${dname} clean || exit 1; \
	done
