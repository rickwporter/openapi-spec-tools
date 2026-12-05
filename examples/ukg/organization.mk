# UKG Pro HCM organization spec

ORGANIZATION_SPEC := specs/ukg-organization-api-openapi.yml
ORGANIZATION_LAYOUT := layout/updated/organization.yaml
ORGANIZATION_SUGGESTED := layout/suggested/organization.yaml
ORGANIZATION_GEN := config/gen/organization.yaml
ORGANIZATION_DIR := ukg_cli/organization

organization-suggest: ## Suggest the organization layout
	$(uv_run) layout suggest $(ORGANIZATION_SPEC) $(ORGANIZATION_SUGGESTED) --config $(LAYOUT_CONFIG)

organization-layout-lint: ## Check the organization layout
	$(uv_run) layout check $(ORGANIZATION_LAYOUT)

organization-missing: ## List organization operations missing from the layout
	$(uv_run) cli-gen unreferenced $(ORGANIZATION_LAYOUT) $(ORGANIZATION_SPEC)

organization-clean: ## Remove generated organization code
	rm -rf $(ORGANIZATION_DIR)

organization-gen: organization-clean organization-layout-lint ## Generate the organization package
	$(uv_run) cli-gen generate $(ORGANIZATION_SPEC) --layout-file $(ORGANIZATION_LAYOUT) --config $(ORGANIZATION_GEN) --code-dir $(ORGANIZATION_DIR) --no-tests
