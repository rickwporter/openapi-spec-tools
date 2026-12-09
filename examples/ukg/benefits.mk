# UKG Pro HCM benefits spec

BENEFITS_SPEC := specs/ukg-benefits-api-openapi.yml
BENEFITS_LAYOUT := layout/updated/benefits.yaml
BENEFITS_SUGGESTED := layout/suggested/benefits.yaml
BENEFITS_GEN := config/gen/benefits.yaml
BENEFITS_DIR := ukg_cli/benefits

benefits-suggest: ## Suggest the benefits layout
	$(uv_run) layout suggest $(BENEFITS_SPEC) $(BENEFITS_SUGGESTED) --config $(LAYOUT_CONFIG)

benefits-layout-lint: ## Check the benefits layout
	$(uv_run) layout check $(BENEFITS_LAYOUT)

benefits-missing: ## List benefits operations missing from the layout
	$(uv_run) cli-gen unreferenced $(BENEFITS_LAYOUT) $(BENEFITS_SPEC)

benefits-clean: ## Remove generated benefits code
	rm -rf $(BENEFITS_DIR)

benefits-gen: benefits-clean benefits-layout-lint ## Generate the benefits package
	$(uv_run) cli-gen generate $(BENEFITS_SPEC) --layout-file $(BENEFITS_LAYOUT) --config $(BENEFITS_GEN) --code-dir $(BENEFITS_DIR) --no-tests
