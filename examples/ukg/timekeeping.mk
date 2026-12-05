# UKG Pro Workforce Management timekeeping spec

TIMEKEEPING_SPEC := specs/ukg-timekeeping-api-openapi.yml
TIMEKEEPING_LAYOUT := layout/updated/timekeeping.yaml
TIMEKEEPING_SUGGESTED := layout/suggested/timekeeping.yaml
TIMEKEEPING_GEN := config/gen/timekeeping.yaml
TIMEKEEPING_DIR := ukg_cli/timekeeping

timekeeping-suggest: ## Suggest the timekeeping layout
	$(uv_run) layout suggest $(TIMEKEEPING_SPEC) $(TIMEKEEPING_SUGGESTED) --config $(LAYOUT_CONFIG)

timekeeping-layout-lint: ## Check the timekeeping layout
	$(uv_run) layout check $(TIMEKEEPING_LAYOUT)

timekeeping-missing: ## List timekeeping operations missing from the layout
	$(uv_run) cli-gen unreferenced $(TIMEKEEPING_LAYOUT) $(TIMEKEEPING_SPEC)

timekeeping-clean: ## Remove generated timekeeping code
	rm -rf $(TIMEKEEPING_DIR)

timekeeping-gen: timekeeping-clean timekeeping-layout-lint ## Generate the timekeeping package
	$(uv_run) cli-gen generate $(TIMEKEEPING_SPEC) --layout-file $(TIMEKEEPING_LAYOUT) --config $(TIMEKEEPING_GEN) --code-dir $(TIMEKEEPING_DIR) --no-tests
