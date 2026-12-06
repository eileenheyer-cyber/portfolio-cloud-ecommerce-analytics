# Existing resources (read only) ---------------------------------------------

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "main" {
  name = "rg-ecommerce-analytics"
}

data "azurerm_linux_function_app" "main" {
  name                = "fn-luandla-analytics"
  resource_group_name = data.azurerm_resource_group.main.name
}

data "azurerm_data_factory" "main" {
  name                = "adf-luandla-analytics"
  resource_group_name = data.azurerm_resource_group.main.name
}

data "azurerm_storage_account" "func" {
  name                = "stluandlafunc"
  resource_group_name = data.azurerm_resource_group.main.name
}

# Key Vault ------------------------------------------------------------------

resource "azurerm_key_vault" "main" {
  name                = "kv-luandla-analytics"
  location            = data.azurerm_resource_group.main.location
  resource_group_name = data.azurerm_resource_group.main.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"

  rbac_authorization_enabled = true  # access via Azure roles
  soft_delete_retention_days = 7     # restore window after delete
  purge_protection_enabled   = false # allow final delete (portfolio project)
}

# Access roles ---------------------------------------------------------------

resource "azurerm_role_assignment" "kv_me" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id # you
}

resource "azurerm_role_assignment" "kv_function_app" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = data.azurerm_linux_function_app.main.identity[0].principal_id
}

resource "azurerm_role_assignment" "adf_function_app" {
  scope                = data.azurerm_data_factory.main.id
  role_definition_name = "Data Factory Contributor" # start pipeline runs
  principal_id         = data.azurerm_linux_function_app.main.identity[0].principal_id
}

resource "azurerm_role_assignment" "func_storage_function_app" {
  scope                = data.azurerm_storage_account.func.id
  role_definition_name = "Storage Blob Data Owner" # host storage + code package
  principal_id         = data.azurerm_linux_function_app.main.identity[0].principal_id
}

# Outputs --------------------------------------------------------------------

output "resource_group_location" {
  value = data.azurerm_resource_group.main.location
}

output "function_app_principal_id" {
  value = data.azurerm_linux_function_app.main.identity[0].principal_id
}
