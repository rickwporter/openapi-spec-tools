# UKG Pro Workforce Management scheduling spec

SCHEDULING_SPEC := specs/ukg-scheduling-api-openapi.yml
SCHEDULING_LAYOUT := layout/updated/scheduling.yaml
SCHEDULING_SUGGESTED := layout/suggested/scheduling.yaml
SCHEDULING_GEN := config/gen/scheduling.yaml
SCHEDULING_DIR := ukg_cli/scheduling

scheduling-suggest: ## Suggest the scheduling layout
	$(uv_run) layout suggest $(SCHEDULING_SPEC) $(SCHEDULING_SUGGESTED) --config $(LAYOUT_CONFIG)

scheduling-layout-lint: ## Check the scheduling layout
	$(uv_run) layout check $(SCHEDULING_LAYOUT)

scheduling-missing: ## List scheduling operations missing from the layout
	$(uv_run) cli-gen unreferenced $(SCHEDULING_LAYOUT) $(SCHEDULING_SPEC)

scheduling-clean: ## Remove generated scheduling code
	rm -rf $(SCHEDULING_DIR)

scheduling-gen: scheduling-clean scheduling-layout-lint ## Generate the scheduling package
	$(uv_run) cli-gen generate $(SCHEDULING_SPEC) --layout-file $(SCHEDULING_LAYOUT) --config $(SCHEDULING_GEN) --code-dir $(SCHEDULING_DIR) --no-tests
