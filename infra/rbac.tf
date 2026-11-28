# Least-privilege, keyless access. The API can only read the index and call models;
# operators and CI can additionally create indexes and upload documents.

locals {
  app_roles = {
    openai = { scope = azurerm_cognitive_account.ai.id, role = "Cognitive Services OpenAI User" }
    search = { scope = azurerm_search_service.this.id, role = "Search Index Data Reader" }
    acr    = { scope = azurerm_container_registry.this.id, role = "AcrPull" }
  }

  operator_roles = {
    openai       = { scope = azurerm_cognitive_account.ai.id, role = "Cognitive Services OpenAI User" }
    search_data  = { scope = azurerm_search_service.this.id, role = "Search Index Data Contributor" }
    search_admin = { scope = azurerm_search_service.this.id, role = "Search Service Contributor" }
  }

  operators = toset(concat([data.azurerm_client_config.current.object_id], var.data_plane_principal_ids))

  operator_assignments = {
    for pair in setproduct(local.operators, keys(local.operator_roles)) :
    "${pair[0]}-${pair[1]}" => {
      principal_id = pair[0]
      scope        = local.operator_roles[pair[1]].scope
      role         = local.operator_roles[pair[1]].role
    }
  }
}

resource "azurerm_role_assignment" "app" {
  for_each = local.app_roles

  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "operators" {
  for_each = local.operator_assignments

  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = each.value.principal_id
}
