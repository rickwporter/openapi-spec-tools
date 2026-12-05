# UKG employees spec (HCM and workforce management)

EMPLOYEES_SPEC := specs/ukg-employees-api-openapi.yml
EMPLOYEES_LAYOUT := layout/updated/employees.yaml
EMPLOYEES_SUGGESTED := layout/suggested/employees.yaml
EMPLOYEES_GEN := config/gen/employees.yaml
EMPLOYEES_DIR := ukg_cli/employees

# The updated layout names the workforce list command "wfm". Suggestion names both collection GETs "list".
employees-suggest: ## Suggest the employees layout
	$(uv_run) layout suggest $(EMPLOYEES_SPEC) $(EMPLOYEES_SUGGESTED) --config $(LAYOUT_CONFIG)

employees-layout-lint: ## Check the employees layout
	$(uv_run) layout check $(EMPLOYEES_LAYOUT)

employees-missing: ## List employees operations missing from the layout
	$(uv_run) cli-gen unreferenced $(EMPLOYEES_LAYOUT) $(EMPLOYEES_SPEC)

employees-clean: ## Remove generated employees code
	rm -rf $(EMPLOYEES_DIR)

employees-gen: employees-clean employees-layout-lint ## Generate the employees package
	$(uv_run) cli-gen generate $(EMPLOYEES_SPEC) --layout-file $(EMPLOYEES_LAYOUT) --config $(EMPLOYEES_GEN) --code-dir $(EMPLOYEES_DIR) --no-tests
