# UKG Pro HCM payroll spec

PAYROLL_SPEC := specs/ukg-payroll-api-openapi.yml
PAYROLL_LAYOUT := layout/updated/payroll.yaml
PAYROLL_SUGGESTED := layout/suggested/payroll.yaml
PAYROLL_GEN := config/gen/payroll.yaml
PAYROLL_DIR := ukg_cli/payroll

payroll-suggest: ## Suggest the payroll layout
	$(uv_run) layout suggest $(PAYROLL_SPEC) $(PAYROLL_SUGGESTED) --config $(LAYOUT_CONFIG)

payroll-layout-lint: ## Check the payroll layout
	$(uv_run) layout check $(PAYROLL_LAYOUT)

payroll-missing: ## List payroll operations missing from the layout
	$(uv_run) cli-gen unreferenced $(PAYROLL_LAYOUT) $(PAYROLL_SPEC)

payroll-clean: ## Remove generated payroll code
	rm -rf $(PAYROLL_DIR)

payroll-gen: payroll-clean payroll-layout-lint ## Generate the payroll package
	$(uv_run) cli-gen generate $(PAYROLL_SPEC) --layout-file $(PAYROLL_LAYOUT) --config $(PAYROLL_GEN) --code-dir $(PAYROLL_DIR) --no-tests
