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

# Alerts ---------------------------------------------------------------------

# Who gets notified
resource "azurerm_monitor_action_group" "email" {
  name                = "ag-luandla-alerts"
  resource_group_name = data.azurerm_resource_group.main.name
  short_name          = "luandla" # max 12 characters, shown in the e-mail

  email_receiver {
    name                    = "owner"
    email_address           = var.alert_email
    use_common_alert_schema = true # same e-mail layout for all alert types
  }
}

# When: any Data Factory pipeline run failed
resource "azurerm_monitor_metric_alert" "adf_pipeline_failed" {
  name                = "alert-adf-pipeline-failed"
  resource_group_name = data.azurerm_resource_group.main.name
  scopes              = [data.azurerm_data_factory.main.id]
  description         = "A Data Factory pipeline run failed (copy step or data quality check)"
  severity            = 1      # 0 = critical ... 4 = verbose
  frequency           = "PT1H" # check every hour
  window_size         = "PT1H" # look at the last hour
  auto_mitigate       = true   # resolve itself after a good hour

  criteria {
    metric_namespace = "Microsoft.DataFactory/factories"
    metric_name      = "PipelineFailedRuns"
    aggregation      = "Total"
    operator         = "GreaterThan"
    threshold        = 0
  }

  action {
    action_group_id = azurerm_monitor_action_group.email.id
  }
}

# Outputs --------------------------------------------------------------------

output "resource_group_location" {
  value = data.azurerm_resource_group.main.location
}

output "function_app_principal_id" {
  value = data.azurerm_linux_function_app.main.identity[0].principal_id
}
