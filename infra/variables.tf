variable "prefix" {
  description = "Short project prefix used in resource names (lowercase letters and digits)."
  type        = string
  default     = "ragevl"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{2,9}$", var.prefix))
    error_message = "prefix must be 3-10 lowercase letters or digits, starting with a letter."
  }
}

variable "environment" {
  description = "Environment name, e.g. dev or prod."
  type        = string
  default     = "dev"

  validation {
    condition     = can(regex("^[a-z0-9]{2,6}$", var.environment))
    error_message = "environment must be 2-6 lowercase letters or digits."
  }
}

variable "location" {
  description = "Azure region. It must offer the chosen models with the chosen SKU and the semantic ranker."
  type        = string
  default     = "swedencentral"
}

variable "chat_model" {
  description = "Chat model deployment used for answers and as the eval judge."
  type = object({
    deployment_name = string
    name            = string
    version         = string
    sku             = string
    capacity        = number # thousands of tokens per minute
  })
  default = {
    deployment_name = "gpt-4.1-mini"
    name            = "gpt-4.1-mini"
    version         = "2025-04-14"
    sku             = "GlobalStandard"
    capacity        = 50
  }
}

variable "embedding_model" {
  description = "Embedding model deployment. Its dimensions must match EMBEDDING_DIMENSIONS in the app."
  type = object({
    deployment_name = string
    name            = string
    version         = string
    sku             = string
    capacity        = number
  })
  default = {
    deployment_name = "text-embedding-3-small"
    name            = "text-embedding-3-small"
    version         = "1"
    sku             = "GlobalStandard"
    capacity        = 100
  }
}

variable "search_sku" {
  description = "Azure AI Search SKU. basic is the cheapest tier that supports the semantic ranker."
  type        = string
  default     = "basic"
}

variable "container_image" {
  description = "API image to run. Leave null on the first apply; the Container App is created once an image exists in ACR."
  type        = string
  default     = null
}

variable "public_network_access" {
  description = "Allow public endpoints. Turn this off when deploying into a private landing zone."
  type        = bool
  default     = true
}

variable "data_plane_principal_ids" {
  description = "Extra Entra object IDs (e.g. the GitHub Actions identity) that may embed, index and query. The identity running Terraform is always included."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Extra tags merged into every resource."
  type        = map(string)
  default     = {}
}
