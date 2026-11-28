terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Remote state: uncomment and pass values with -backend-config, e.g. in CI.
  # backend "azurerm" {
  #   use_azuread_auth = true
  # }
}

# The subscription comes from ARM_SUBSCRIPTION_ID (or `az account show` locally).
provider "azurerm" {
  features {
    cognitive_account {
      purge_soft_delete_on_destroy = true
    }
  }
  storage_use_azuread = true
}
