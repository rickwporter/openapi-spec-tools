# UKG Pro Workforce Management accruals spec

ACCRUALS_SPEC := specs/ukg-accruals-api-openapi.yml
ACCRUALS_LAYOUT := layout/updated/accruals.yaml
ACCRUALS_SUGGESTED := layout/suggested/accruals.yaml
ACCRUALS_GEN := config/gen/accruals.yaml
ACCRUALS_DIR := ukg_cli/accruals

accruals-suggest: ## Suggest the accruals layout
	$(uv_run) layout suggest $(ACCRUALS_SPEC) $(ACCRUALS_SUGGESTED) --config $(LAYOUT_CONFIG)

accruals-layout-lint: ## Check the accruals layout
	$(uv_run) layout check $(ACCRUALS_LAYOUT)

accruals-missing: ## List accruals operations missing from the layout
	$(uv_run) cli-gen unreferenced $(ACCRUALS_LAYOUT) $(ACCRUALS_SPEC)

accruals-clean: ## Remove generated accruals code
	rm -rf $(ACCRUALS_DIR)

accruals-gen: accruals-clean accruals-layout-lint ## Generate the accruals package
	$(uv_run) cli-gen generate $(ACCRUALS_SPEC) --layout-file $(ACCRUALS_LAYOUT) --config $(ACCRUALS_GEN) --code-dir $(ACCRUALS_DIR) --no-tests
