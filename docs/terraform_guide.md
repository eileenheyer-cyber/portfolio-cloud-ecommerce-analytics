# Terraform Guide

How the Azure infrastructure is described as code: what Terraform is, how it was set up, how it works, and what it
manages in this project.

**Status (2026-12-06):** Terraform is set up in `infra/`. It manages the Key Vault and four role assignments: three for the
Function App's managed identity (Key Vault, Data Factory, its own storage) and one for the own user. The other
resources were created in the portal and are only read by Terraform. The state file is local.

## Overview

```
infra/*.tf  ──►  terraform plan   ──►  shows the difference to Azure (changes nothing)
            ──►  terraform apply  ──►  makes Azure match the code
                                        └─ terraform.tfstate remembers what Terraform created
```

**Infrastructure as Code:** instead of clicking in the portal, the resources are written down in files. The files
are the documentation, they are in git, and the same setup can be created again with one command.

---

## Part 1: What Terraform is

Terraform reads `.tf` files, compares them with what really exists in Azure, and creates, changes or deletes
resources until both match. It only ever does the **difference**.

| Term | Meaning | In this project |
|---|---|---|
| Provider | Plugin that translates between Terraform and one platform | `azurerm` (Azure), v4.81.0 |
| `resource` | Something Terraform **creates and manages** | Key Vault, role assignments |
| `data` | Something that already exists; Terraform **only reads** it | Resource group, Function App |
| `output` | A value printed after `plan`/`apply` | Function App identity, location |
| State | `terraform.tfstate`: Terraform's memory of what it created | Local file in `infra/`, not in git |
| Lock file | `.terraform.lock.hcl`: the exact provider version | In git |

**Terraform reads all `.tf` files in a folder together.** File names are only for order: `providers.tf` for the
settings, `main.tf` for the resources.

### The three commands

| Command | What it does | Changes Azure? |
|---|---|---|
| `terraform init` | Downloads the provider into `.terraform/`, creates the lock file | No |
| `terraform plan` | Shows what would be created (`+`), changed (`~`) or deleted (`-`) | No |
| `terraform apply` | Shows the plan again, asks for `yes`, then makes the changes | Yes |

Also useful: `terraform fmt` (formats the code), `terraform validate` (checks the code), `terraform state list`
(lists everything in the state).

### References

Blocks refer to each other, so a value is written only once:

```hcl
data.azurerm_resource_group.main.name   # data.<type>.<name>.<attribute>
azurerm_key_vault.main.id               # <type>.<name>.<attribute> (resource, no "data.")
```

A reference also sets the order: the role assignments use `azurerm_key_vault.main.id`, so Terraform creates the vault
first.

---

## Part 2: Setup (done on 2026-12-06)

**1. Install Terraform** (Homebrew is not installed on this Mac, so via conda):

```bash
conda install -c conda-forge terraform
terraform -version        # Terraform v1.17.2 on darwin_amd64
```

**2. Log in and choose the subscription.** Terraform uses the existing `az login` session, so no password is in the
code. Provider v4 needs the subscription ID, which comes from an environment variable instead of the code:

```bash
export ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
```

The variable only lasts for the current terminal window; run it again in a new one.

**3. Create `infra/`** with `providers.tf` and `main.tf` (see Part 3).

**4. Keep generated files out of git** (`.gitignore`):

```
infra/.terraform/     # downloaded provider (~200 MB)
*.tfstate             # state, can contain secrets and IDs
*.tfstate.*           # state backups
```

**5. First run:**

```bash
cd infra
terraform init
terraform plan
terraform apply           # type: yes
```

---

## Part 3: The code

### `infra/providers.tf`

```hcl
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
```

### `infra/main.tf`

| Block | Type | Purpose |
|---|---|---|
| `azurerm_client_config.current` | data | Who runs Terraform: tenant ID and own user ID (`object_id`) |
| `azurerm_resource_group.main` | data | The existing `rg-ecommerce-analytics` |
| `azurerm_linux_function_app.main` | data | The existing `fn-luandla-analytics` and its managed identity |
| `azurerm_data_factory.main` | data | The existing `adf-luandla-analytics` |
| `azurerm_storage_account.func` | data | The existing `stluandlafunc` (the Function App's own storage, not the lake) |
| `azurerm_key_vault.main` | resource | Key Vault `kv-luandla-analytics` |
| `azurerm_role_assignment.kv_me` | resource | Own user: *Key Vault Secrets Officer* |
| `azurerm_role_assignment.kv_function_app` | resource | Function App: *Key Vault Secrets User* |
| `azurerm_role_assignment.adf_function_app` | resource | Function App: *Data Factory Contributor* (start `pl_daily_load`) |
| `azurerm_role_assignment.func_storage_function_app` | resource | Function App: *Storage Blob Data Owner* on `stluandlafunc` |

**Key Vault settings:**

| Setting | Value | Why |
|---|---|---|
| `sku_name` | `standard` | `premium` only adds hardware keys (HSM) |
| `rbac_authorization_enabled` | `true` | Access through Azure roles, not the old access policies |
| `soft_delete_retention_days` | `7` | A deleted secret can be restored for 7 days (minimum) |
| `purge_protection_enabled` | `false` | The vault can be deleted for good when the project ends |

**Roles** are scoped to one resource each, not the subscription (least privilege):

| Role | Scope | Why |
|---|---|---|
| Key Vault Secrets Officer | Key Vault | Own user creates and changes secrets |
| Key Vault Secrets User | Key Vault | Function App only reads secrets |
| Data Factory Contributor | Data Factory | Function App starts `pl_daily_load`; no built-in role can only start runs |
| Storage Blob Data Owner | `stluandlafunc` | The runtime sets blob leases (timer lock) and reads the code package; *Owner* is needed for leases |

A new role can take up to 5 minutes to work everywhere in Azure: wait before switching a setting that depends on it.

---

## Part 4: What is not in Terraform, and why

| What | How it was done | Why not Terraform |
|---|---|---|
| Secret values | `az keyvault secret set` by hand | Values in Terraform end up in plain text in the state file |
| Function App app settings | `az functionapp config appsettings set` | The Function App is only read (`data`); Terraform can only set settings on resources it manages |
| All resources created before 2026-12-06 | Azure portal | Can be brought under Terraform later with `terraform import` |

**Secrets** (names allow only letters, numbers and hyphens):

| App setting (code) | Secret in the vault |
|---|---|
| `WC_CONSUMER_KEY` | `wc-consumer-key` |
| `WC_CONSUMER_SECRET` | `wc-consumer-secret` |
| `GOOGLE_KEY_JSON` | `google-key-json` (content of the Google key file) |

```bash
read -s WC_VALUE                     # paste the value, Enter (nothing is shown)
echo ${#WC_VALUE}                    # length only: 43 for a WooCommerce key
az keyvault secret set --vault-name kv-luandla-analytics --name wc-consumer-key \
  --value "$WC_VALUE" --query name -o tsv
unset WC_VALUE

az keyvault secret set --vault-name kv-luandla-analytics --name google-key-json \
  --file "/path/to/keys_ga4.json" --query name -o tsv
```

`read -s` keeps the value off the screen and out of the shell history; `--query name` stops `az` from printing the
value; `unset` removes it from the terminal's memory.

**App settings** hold a reference, not the value. Azure fetches the secret with the Function App's managed identity:

```
WC_CONSUMER_KEY = @Microsoft.KeyVault(VaultName=kv-luandla-analytics;SecretName=wc-consumer-key)
```

Check: portal → *fn-luandla-analytics* → *Environment variables* → source "Key vault Reference" with a green tick.
The code needed no change: `extract/google_auth.py` uses `GOOGLE_KEY_JSON` in Azure and `GOOGLE_KEY_FILE` locally.

**Function App storage without keys.** Both storage settings used a storage key (full access to the account, never
expires). After the role *Storage Blob Data Owner* (above) they were switched to the managed identity:

| Used for | Before (key) | After (identity) |
|---|---|---|
| Runtime storage (timer state, host lock) | `AzureWebJobsStorage` | `AzureWebJobsStorage__accountName = stluandlafunc` |
| Code package for deployment | `DEPLOYMENT_STORAGE_CONNECTION_STRING` | Deployment storage auth type `SystemAssignedIdentity` |

```bash
az functionapp config appsettings set -g rg-ecommerce-analytics -n fn-luandla-analytics \
  --settings AzureWebJobsStorage__accountName=stluandlafunc
az functionapp config appsettings delete -g rg-ecommerce-analytics -n fn-luandla-analytics \
  --setting-names AzureWebJobsStorage

az functionapp deployment config set -g rg-ecommerce-analytics -n fn-luandla-analytics \
  --deployment-storage-auth-type SystemAssignedIdentity
az functionapp config appsettings delete -g rg-ecommerce-analytics -n fn-luandla-analytics \
  --setting-names DEPLOYMENT_STORAGE_CONNECTION_STRING
```

The double underscore in `AzureWebJobsStorage__accountName` tells the runtime to log in to that account with the
managed identity instead of reading a connection string. Checked with a redeploy and one run: the log shows
`Host lock lease acquired`, no warnings.

**Storage keys switched off (2026-12-07).** With no setting using a key anymore, key access on the account itself was
turned off, so the two account keys no longer work at all (same as on the lake):

```bash
az storage account update -g rg-ecommerce-analytics -n stluandlafunc --allow-shared-key-access false
```

Checked before: storage metric *Transactions* split by *Authentication* – 0 `AccountKey` requests since the switch,
only `OAuth`. Checked after: Function App restarted, `Host lock lease acquired`, no warnings. Browsing the containers
in the portal now also needs a data role. Undo: the same command with `true`.

Other app settings without a secret: `AZURE_SUBSCRIPTION_ID` (used by `data_factory.py` to start the pipeline).

---

## Part 5: Daily workflow

1. Change the `.tf` files.
2. `terraform fmt` and `terraform validate`.
3. `terraform plan`: read the plan; check the line `Plan: X to add, Y to change, Z to destroy`.
4. `terraform apply`: type `yes`.
5. Commit the `.tf` files (and the lock file if it changed).

**Rule:** never change a Terraform-managed resource in the portal. The next `plan` would show it as a difference and
`apply` would undo it.

---

## Troubleshooting

| Problem | Cause | Solution |
|---|---|---|
| `command not found: brew` | Homebrew not installed | `conda install -c conda-forge terraform` |
| `Proceed ([y]/n)? Invalid choice: terraform -version` | Text typed while conda was still working went into its prompt | Type `y`; wait for the prompt before typing |
| `Still reading...` on `azurerm_linux_function_app` | The Function App lookup reads a lot of detail | Normal, about 25 seconds |
| `read -s` length is not 43 | More than the key was copied, or nothing | Double-click the value in VS Code to select only the key |
| `Forbidden` on `az keyvault secret set` | New role not active yet | Wait up to 5 minutes |
| Red cross on a Key Vault reference | Function App role not active yet, or wrong secret name | Wait and refresh; click the setting for the reason |

## Next steps

- [ ] Remote state: move `terraform.tfstate` into a storage account container (backup, works from any machine)
- [ ] `terraform import` the existing resources (Function App, storage, Data Factory, SQL), then manage the app
      settings in Terraform
- [ ] Make `ARM_SUBSCRIPTION_ID` permanent (`~/.zshrc`)
- [x] Turn off storage key access on `stluandlafunc` (done 2026-12-07 with `az`; in Terraform after `import`)
