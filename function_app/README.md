# Function App – daily extraction

Runs the extract scripts in Azure (`fn-luandla-analytics`) on a schedule and saves the data as JSON files
to the Data Lake (`stluandlalake`, container `raw`). Data Factory then loads the files into the raw tables.

## Files

| File | Purpose |
|---|---|
| `function_app.py` | Entry point for Azure: the timer trigger (when) and the order of the extract scripts (what) |
| `requirements.txt` | Libraries Azure installs on deployment |
| `host.json` | Settings for the whole Function App (maximum run time, logging, add-ons) |
| `local.settings.json` | Settings and secrets for local runs only – **not in Git** |
| `extract/` | The extract scripts and their helpers (plain Python, no Azure Functions code) |

### `extract/`

| File | Purpose |
|---|---|
| `__init__.py` | Empty; makes `extract` a package, so `from extract import ...` works |
| `lake.py` | `save_json()`: saves records as `raw/<folder>/<name>_<load_date>.json` |
| `woocommerce.py` | `get_all()`: reads all pages of a WooCommerce endpoint (timeout, stops on errors) |
| `google_auth.py` | `get_credentials()`: Google login from `GOOGLE_KEY_JSON` (Azure) or `GOOGLE_KEY_FILE` (local) |
| `categories.py`, `products.py`, `orders.py` | WooCommerce extracts |
| `ga4.py` | Six GA4 reports, including Google Ads cost |
| `gsc.py` | Search Console search performance |

Every extract script has `main(load_date)`, called by `function_app.py` with the same date for all files.

## `host.json` explained

JSON does not allow comments, so the settings are explained here.

| Setting | Meaning |
|---|---|
| `"version": "2.0"` | Format version of the file (always 2.0) |
| `"functionTimeout": "00:30:00"` | A run is stopped after 30 minutes at the latest (a normal run takes about 1 minute) |
| `logging.applicationInsights.samplingSettings` | With many log entries, Application Insights keeps only a sample to save cost; `"excludedTypes": "Request"` keeps every run complete |
| `extensionBundle` | Ready-made add-ons from Microsoft, including the timer trigger; `[4.*, 5.0.0)` = any version 4.x |

## `local.settings.json` explained

Used only by the Azure Functions Core Tools on the local machine (`func start`). In Azure, the same settings
come from the Function App's app settings and Key Vault. Contains secrets, so it is listed in `.gitignore`.

| Setting | Meaning |
|---|---|
| `FUNCTIONS_WORKER_RUNTIME` | `python`: tells the runtime which language the code is in |
| `AzureWebJobsStorage` | Storage the Function App needs for itself (e.g. when the timer last ran); `UseDevelopmentStorage=true` = local Azurite, in Azure `stluandlafunc` |
| `WC_CONSUMER_KEY`, `WC_CONSUMER_SECRET` | WooCommerce API keys (same values as in `.env`) |
| `GOOGLE_KEY_FILE` | Path to the Google service account key file (same as in `.env`) |

## Run locally

Single script (from this folder):

```bash
/opt/anaconda3/envs/python_course/bin/python -m extract.categories
```
