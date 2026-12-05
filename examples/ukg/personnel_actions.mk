# UKG Pro HCM personnel actions spec

PERSONNEL_ACTIONS_SPEC := specs/ukg-personnel-actions-api-openapi.yml
PERSONNEL_ACTIONS_LAYOUT := layout/updated/personnel_actions.yaml
PERSONNEL_ACTIONS_SUGGESTED := layout/suggested/personnel_actions.yaml
PERSONNEL_ACTIONS_GEN := config/gen/personnel_actions.yaml
PERSONNEL_ACTIONS_DIR := ukg_cli/personnel_actions

personnel_actions-suggest: ## Suggest the personnel actions layout
	$(uv_run) layout suggest $(PERSONNEL_ACTIONS_SPEC) $(PERSONNEL_ACTIONS_SUGGESTED) --config $(LAYOUT_CONFIG)

personnel_actions-layout-lint: ## Check the personnel actions layout
	$(uv_run) layout check $(PERSONNEL_ACTIONS_LAYOUT)

personnel_actions-missing: ## List personnel action operations missing from the layout
	$(uv_run) cli-gen unreferenced $(PERSONNEL_ACTIONS_LAYOUT) $(PERSONNEL_ACTIONS_SPEC)

personnel_actions-clean: ## Remove generated personnel actions code
	rm -rf $(PERSONNEL_ACTIONS_DIR)

personnel_actions-gen: personnel_actions-clean personnel_actions-layout-lint ## Generate the personnel actions package
	$(uv_run) cli-gen generate $(PERSONNEL_ACTIONS_SPEC) --layout-file $(PERSONNEL_ACTIONS_LAYOUT) --config $(PERSONNEL_ACTIONS_GEN) --code-dir $(PERSONNEL_ACTIONS_DIR) --no-tests
