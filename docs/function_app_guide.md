# Function App Guide

How the extract scripts run automatically in Azure: what the Function App is, how it was set up, how the code is
organized and how a daily run works, step by step.

**Status (2026-12-05):** the Function App exists in Azure and the code is written and tested script by script on the
local machine. Steps marked *(planned)* are not done yet.

## Overview

```
03:00 UTC  Timer in the Function App starts daily_extract
             ├─ categories.main(load_date)  ─┐
             ├─ products.main(load_date)     │
             ├─ orders.main(load_date)       ├─► JSON files in the Data Lake (raw container)
             ├─ ga4.main(load_date)          │
             └─ gsc.main(load_date)         ─┘
             └─ start the Data Factory pipeline with the same load_date       (planned)
           Data Factory: copy pipelines → raw tables → (later) mart procedures
```

**The Function App extracts, Data Factory loads.** Before the Function App, the scripts only ran when they were
started by hand on a laptop. The Function App runs the same Python code in Azure, on a schedule.

---

## Part 1: What a Function App is

A Function App is a small, serverless computer in Azure that only runs when something starts it. With the
**Flex Consumption** plan, it costs nothing while it is idle.

| Term | Meaning | In this project |
|---|---|---|
| Function App | The container in Azure | `fn-luandla-analytics` |
| Function | One piece of code inside it | `daily_extract` |
| Trigger | What starts a function | Timer (every day at 03:00 UTC) |
| App settings | Environment variables in Azure (replace the `.env` file) | API keys, via Key Vault *(planned)* |
| Managed identity | The Function App's own Azure login, no password | Writes to the lake |
| Deployment | Uploading the code from the laptop to Azure | *(planned)* |
| Application Insights | The log book of the Function App | Every run, every `print`/`logging` line, every error |

## Part 2: Setup in Azure (done on 2026-12-02)

All resources are in the resource group `rg-ecommerce-analytics`, region **Sweden Central**.

| Resource | Name | Purpose |
|---|---|---|
| Function App (Flex Consumption, Linux, Python 3.13) | `fn-luandla-analytics` | Runs the code |
| Storage account | `stluandlafunc` | The Function App's own storage (timer state, deployment package); not the Data Lake |
| Application Insights | `fn-luandla-analytics` (light bulb icon) | Logs and errors |
| App Service plan | `ASP-rgecommerceanalytic…` | The Flex Consumption plan (billing) |
| Log Analytics workspace | `DefaultWorkspace-…` (in `DefaultResourceGroup-SEC`) | Storage behind Application Insights |
| Alert rule + action group | `Failure Anomalies`, `Application Insights Smart Detection` | Automatic alert on unusually many errors |

The last four were created automatically together with the Function App.

**Steps:**
1. Azure Portal → *Ressource erstellen* → *Function App* → **Flex Consumption**.
2. Runtime **Python 3.13** (the same version as the local `python_course` environment), region Sweden Central,
   new storage account `stluandlafunc`, Application Insights on.
3. Turn on the **system-assigned managed identity**.
4. Give the managed identity the role **Storage Blob Data Contributor** on the Data Lake `stluandlalake`, so the code
   can write the JSON files without a storage key.

**Problem on the way:** `MissingSubscriptionRegistration` → the new subscription had never used these services.
Registered `Microsoft.Web`, `Microsoft.Insights`, `Microsoft.OperationalInsights` and `Microsoft.AlertsManagement`
(one-time, free).

## Part 3: The code

Everything that is deployed lives in `function_app/`. Azure uploads only this folder.

```
function_app/
  function_app.py       entry point: timer trigger + order of the scripts
  requirements.txt      libraries Azure installs
  host.json             settings for the whole Function App
  local.settings.json   local settings and secrets (not in Git)
  README.md             short description of every file
  extract/
    __init__.py         empty, makes extract a package
    lake.py             save_json(): upload a JSON file to the lake
    woocommerce.py      get_all(): read all pages of a WooCommerce endpoint
    google_auth.py      get_credentials(): Google login from Key Vault text or a local key file
    categories.py       WooCommerce categories
    products.py         WooCommerce products
    orders.py           WooCommerce orders (only the order attribution meta_data)
    ga4.py              six GA4 reports, including Google Ads cost
    gsc.py              Search Console search performance
```

### Two kinds of code

| File | Kind | Knows about Azure Functions? |
|---|---|---|
| `extract/*.py` | Plain Python: fetch data, save to the lake | No – runs the same on the laptop |
| `function_app.py` | The Azure entry point: trigger and order | Yes |

The extract scripts stay testable without Azure, and a new trigger (for example an HTTP trigger or a later AI agent)
only changes `function_app.py`.

### Pattern of every extract script

```python
def main(load_date):
    records = ...                                    # call the API
    return save_json(records, "<folder>", "<name>", load_date)

if __name__ == "__main__":                           # only when started by hand
    from dotenv import load_dotenv
    load_dotenv()
    main(date.today().isoformat())
```

- **`main(load_date)`** – nothing runs when the file is imported; the Function App decides when.
- **`if __name__ == "__main__"`** – runs only when the script is started by hand. Loads the local `.env` file;
  in Azure there is no `.env`.
- **Anything that changes over time goes inside `main`** – the date, the login and the API clients. Code at the top
  of a file runs once when the file is loaded, and a Function App can stay loaded for a while between runs, so a date
  calculated there would be out of date on the next day. Only constants (in capitals, e.g. `SITE_URL`) stay at the top.

### The shared helpers

| Helper | What it does | Why |
|---|---|---|
| `lake.save_json(records, folder, name, load_date)` | Logs in with `DefaultAzureCredential`, turns the records into JSON text, uploads `raw/<folder>/<name>_<load_date>.json` (overwrites a file of the same day) | The same 15 lines were in all five old scripts |
| `woocommerce.get_all(endpoint, fields)` | Reads all pages with `per_page=100`, `timeout=60`, stops with an error on an HTTP error (`raise_for_status`) | The old loop had no timeout and would save an error answer as data |
| `google_auth.get_credentials(scopes)` | Uses `GOOGLE_KEY_JSON` (the key as text, from Key Vault in Azure) if it exists, otherwise `GOOGLE_KEY_FILE` (a path, locally) | The local key file does not exist in Azure |

`DefaultAzureCredential` tries several login methods one after another: on the laptop it finds `az login`, in Azure
the managed identity. That is why the same code works in both places.

### The trigger (`function_app.py`)

```python
@app.timer_trigger(schedule="0 0 3 * * *", arg_name="timer", run_on_startup=False)
def daily_extract(timer: func.TimerRequest) -> None:
    load_date = date.today().isoformat()
    categories.main(load_date)
    ...
```

- **CRON expression** `second minute hour day month weekday`: `0 0 3 * * *` = every day at 03:00:00.
  Azure counts in **UTC** (04:00 in German winter time, 05:00 in summer time).
- **One `load_date`** for all files of a run, also if the run crosses midnight.
- **If one script fails, the run stops** and is marked as failed in Application Insights. Data Factory is not started,
  so no half load reaches the database.
- `run_on_startup=False` – no extra run after every deployment or restart.

### Configuration files

| File | Purpose |
|---|---|
| `requirements.txt` | Libraries Azure installs on deployment; versions pinned to the ones tested locally. `python-dotenv` (local only) and `pandas` (no longer used) are not listed. |
| `host.json` | `functionTimeout` 30 minutes (a run takes about a minute), Application Insights sampling, extension bundle 4.x (contains the timer trigger). JSON allows no comments, so the settings are explained in `function_app/README.md`. |
| `local.settings.json` | Only for local runs with the Core Tools: `FUNCTIONS_WORKER_RUNTIME`, `AzureWebJobsStorage` (local Azurite) and the same API settings as `.env`. In `.gitignore`. |

### Changes compared with the old scripts in `data/`

- One `load_date` per run, passed in by the caller (before: each script took its own `date.today()`).
- Timeouts and error checks for WooCommerce and Search Console.
- Google key from a setting instead of a fixed file path.
- `pandas` removed (only used for `print(head())`).
- Same fields, filters, data minimization and lake paths – Data Factory needs no changes.

The old scripts in `data/` stay until the Function App runs in Azure; then they are removed and the docs updated.

## Part 4: Run and test locally

### A single script

From the `function_app` folder (the `-m` form is needed so that `from extract...` imports work):

```bash
cd function_app
/opt/anaconda3/envs/python_course/bin/python -m extract.categories
```

Results on 2026-12-05: 30 categories, 67 products, 37 orders (210 meta entries), GA4 482 / 1,717 / 1,017 / 6,559 /
579 / 11 rows, Search Console 22,990 rows.

### The whole function with the local Azure runtime

One-time installation:

```bash
npm install -g azure-functions-core-tools@4      # local Azure Functions runtime (func)
npm install -g azurite                           # local storage for AzureWebJobsStorage
/opt/anaconda3/envs/python_course/bin/python -m pip install azure-functions
```

Then, in three terminal windows:

```bash
# 1 – local storage (keep it running)
azurite --silent --location ~/azurite-data

# 2 – the function (keep it running, shows the logs)
cd function_app
conda activate python_course     # func uses the active Python
func start                       # expected: "daily_extract: timerTrigger"

# 3 – start one run now instead of waiting for 03:00
curl -X POST http://localhost:7071/admin/functions/daily_extract \
  -H "Content-Type: application/json" -d '{"input":""}'
```

Stop with Ctrl + C in windows 1 and 2.

### Problems seen while testing

| Message | Cause | Solution |
|---|---|---|
| `No module named 'extract'` | Started from the wrong folder (a new terminal starts in the home folder `~`) | `cd function_app` first |
| No output at all | The file was empty on disk (not saved in VS Code) | Cmd + S, or *File → Auto Save* |
| `I… ev_poll_posix.cc … FD from fork parent still in poll list` | Info message from gRPC (GA4 library) when the Azure login starts an `az` process; only locally | Harmless; hide with `export GRPC_VERBOSITY=ERROR` |

## Part 5: Next steps *(planned)*

1. **Key Vault** – store the WooCommerce keys and the content of the Google key file as secrets; the Function App's
   managed identity gets *Key Vault Secrets User*; app settings reference the secrets
   (`@Microsoft.KeyVault(...)`), so `GOOGLE_KEY_JSON`, `WC_CONSUMER_KEY` and `WC_CONSUMER_SECRET` exist as
   environment variables in Azure.
2. **Master pipeline in Data Factory** – `pl_daily_load` runs `pl_copy_woocommerce_to_raw`, `pl_copy_ga4_to_raw` and
   `pl_copy_gsc_to_raw` one after another with the `load_date` it receives (later also the mart procedures).
3. **Permission to start it** – the Function App's managed identity gets a role on the Data Factory, and
   `daily_extract` starts `pl_daily_load` after the last script.
4. **Deploy** the code to `fn-luandla-analytics`.
5. **First run in Azure** – start it by hand, check the logs in Application Insights and the files in the lake.
6. **Function App storage** – switch `AzureWebJobsStorage` from the storage key to the managed identity.
7. **Remove the old scripts** in `data/` and update the docs.

## Decisions

- **Function App + Data Factory instead of one tool** – Python is better for calling APIs, Data Factory for loading
  and ordering the database steps. The function starts the pipeline only after all files exist.
- **Code moved to `function_app/`** instead of copies – one place, nothing gets out of sync.
- **Key Vault instead of plain app settings** – secrets are not stored as plain text in the Function App
  configuration.
- **Daily during the free trial, weekly afterwards** – the main cost is Data Factory (roughly €6–7 a month daily,
  €1–2 weekly, estimated from list prices). Weekly = `schedule="0 0 3 * * 1"` (Mondays). The database stays on the
  free offer either way.
- **Stop the whole run on the first error** – a failed run is visible; a half load would not be.
