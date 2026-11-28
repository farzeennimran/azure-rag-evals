# Azure AI Services (the Azure AI Foundry resource): hosts the OpenAI model deployments.
resource "azurerm_cognitive_account" "ai" {
  name                          = "ais-${local.unique}"
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  kind                          = "AIServices"
  sku_name                      = "S0"
  custom_subdomain_name         = "ais-${local.unique}"
  local_auth_enabled            = false # Entra ID only: no API keys
  public_network_access_enabled = var.public_network_access
  tags                          = local.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_deployment" "chat" {
  name                 = var.chat_model.deployment_name
  cognitive_account_id = azurerm_cognitive_account.ai.id

  model {
    format  = "OpenAI"
    name    = var.chat_model.name
    version = var.chat_model.version
  }

  sku {
    name     = var.chat_model.sku
    capacity = var.chat_model.capacity
  }
}

resource "azurerm_cognitive_deployment" "embedding" {
  name                 = var.embedding_model.deployment_name
  cognitive_account_id = azurerm_cognitive_account.ai.id

  model {
    format  = "OpenAI"
    name    = var.embedding_model.name
    version = var.embedding_model.version
  }

  sku {
    name     = var.embedding_model.sku
    capacity = var.embedding_model.capacity
  }

  # Deployments on the same account conflict if created concurrently.
  depends_on = [azurerm_cognitive_deployment.chat]
}

# Azure AI Search: BM25 + vector (HNSW) + semantic ranker.
resource "azurerm_search_service" "this" {
  name                          = "srch-${local.unique}"
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  sku                           = var.search_sku
  semantic_search_sku           = "free"
  replica_count                 = 1
  partition_count               = 1
  local_authentication_enabled  = false # Entra ID only: no admin or query keys
  public_network_access_enabled = var.public_network_access
  tags                          = local.tags
}
