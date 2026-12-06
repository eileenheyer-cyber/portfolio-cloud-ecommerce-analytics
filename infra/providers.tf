terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0" # any 4.x, never 5.0
    }
  }
}

# Login via `az login`, subscription via ARM_SUBSCRIPTION_ID
provider "azurerm" {
  features {}
}
