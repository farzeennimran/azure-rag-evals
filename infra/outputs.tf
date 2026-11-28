locals {
  openai_endpoint = "https://${azurerm_cognitive_account.ai.custom_subdomain_name}.openai.azure.com/"
  search_endpoint = "https://${azurerm_search_service.this.name}.search.windows.net"
}

output "resource_group" {
  value = azurerm_resource_group.this.name
}

output "openai_endpoint" {
  value = local.openai_endpoint
}

output "search_endpoint" {
  value = local.search_endpoint
}

output "chat_deployment" {
  value = azurerm_cognitive_deployment.chat.name
}

output "embedding_deployment" {
  value = azurerm_cognitive_deployment.embedding.name
}

output "acr_name" {
  value = azurerm_container_registry.this.name
}

output "acr_login_server" {
  value = azurerm_container_registry.this.login_server
}

output "container_app_name" {
  value = try(azurerm_container_app.api[0].name, null)
}

output "api_url" {
  value = try("https://${azurerm_container_app.api[0].ingress[0].fqdn}", null)
}
