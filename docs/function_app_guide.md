# Function App Guide

How the extract scripts run automatically in Azure: what the Function App is, how it was set up, how the code is
organized and how a daily run works, step by step.

**Status (2026-12-06):** deployed and running in Azure. One run: 10 files in about 30 seconds, then the function
starts the Data Factory pipeline `pl_daily_load`. API keys come from Key Vault; every login uses the managed identity.
How a daily run works: [daily_run_guide.md](daily_run_guide.md).

## Overview

```
03:00 UTC  Timer in the Function App starts daily_extract
             ├─ categories.main(load_date)  ─┐
             ├─ products.main(load_date)     │
             ├─ orders.main(load_date)       ├─► JSON files in the Data Lake (raw container)
             ├─ ga4.main(load_date)          │
             └─ gsc.main(load_date)         ─┘
             └─ start the Data Factory pipeline with the same load_date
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
| App settings | Environment variables in Azure (replace the `.env` file) | API keys, via Key Vault references |
| Managed identity | The Function App's own Azure login, no password | Writes to the lake |
| Deployment | Uploading the code from the laptop to Azure | `func azure functionapp publish` |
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
  .funcignore           files that are not uploaded on deployment
  .venv/                local Python environment (not in Git, not deployed)
  README.md             short description of every file
  extract/
    __init__.py         empty, makes extract a package
    lake.py             save_json(): upload a JSON file to the lake
    woocommerce.py      get_all(): read all pages of a WooCommerce endpoint
    google_auth.py      get_credentials(): Google login from Key Vault text or a local key file
    categories.py       WooCommerce categories
    products.py         WooCommerce products
    orders.py           WooCommerce orders (only the order attribution meta_data)
    ga4.py              seven GA4 reports, including Google Ads cost and funnel sessions
    gsc.py              Search Console search performance
    mailpoet.py         newsletter totals from our own WordPress endpoint (CSV)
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
- **If one script fails, the run stops** (exception: `mailpoet.py`, see D134) and is marked as failed in Application Insights. Data Factory is not started,
  so no half load reaches the database.
- `run_on_startup=False` – no extra run after every deployment or restart.

### Logging

- The scripts write with `logging.info(...)`, not `print(...)`. Logging lines appear immediately with a timestamp
  and a level (Info, Warning, Error) and can be filtered in Application Insights. `print` output was buffered and
  arrived only at the end of a run, so after a crash it would not show how far the run got.
- `function_app.py` sets the `azure` loggers to `WARNING`. Otherwise the Azure SDK logs every HTTP request to the
  lake with all its headers: about 700 lines per run instead of 29, and Application Insights is billed by volume.
- Loggers form a tree by name: setting `azure` applies to every `azure.…` logger below it.
- Running a single script locally needs `logging.basicConfig(level=logging.INFO)` (in the `__main__` block);
  without it Python only shows warnings and errors. In Azure the runtime turns on INFO.

### Configuration files

| File | Purpose |
|---|---|
| `requirements.txt` | Libraries Azure installs on deployment; versions pinned to the ones tested locally. `python-dotenv` (local only) and `pandas` (no longer used) are not listed. |
| `host.json` | `functionTimeout` 30 minutes (a run takes about a minute), Application Insights sampling, extension bundle 4.x (contains the timer trigger). JSON allows no comments, so the settings are explained in `function_app/README.md`. |
| `local.settings.json` | Only for local runs with the Core Tools: `FUNCTIONS_WORKER_RUNTIME`, `AzureWebJobsStorage` (local Azurite) the same API settings as `.env`, and `AZURE_SUBSCRIPTION_ID`. In `.gitignore`. |
| `.funcignore` | Files `func` does not upload on deployment: `.venv/`, `local.settings.json`, caches, README, editor files. Azure installs the libraries itself from `requirements.txt`. |

### Changes compared with the old scripts in `data/`

- One `load_date` per run, passed in by the caller (before: each script took its own `date.today()`).
- Timeouts and error checks for WooCommerce and Search Console.
- Google key from a setting instead of a fixed file path.
- `pandas` removed (only used for `print(head())`).
- Same fields, filters, data minimization and lake paths – Data Factory needs no changes.

The old scripts in `data/` were removed on 2026-12-06, after the first successful run in Azure (they are still in the
Git history).

## Part 4: Run and test locally

### Step 1: tools (one-time)

```bash
npm install -g azure-functions-core-tools@4      # local Azure Functions runtime (func)
npm install -g azurite                           # local storage for AzureWebJobsStorage
func --version                                   # first call downloads the runtime (about 650 MB)
```

### Step 2: local Python environment (one-time)

A `.venv` **inside `function_app/`** with only the libraries from `requirements.txt` – the same as Azure installs.

```bash
cd function_app
/opt/anaconda3/envs/python_course/bin/python -m venv .venv
source .venv/bin/activate                         # prompt starts with (.venv)
pip install -r requirements.txt python-dotenv --only-binary=:all:
```

- **Why not the `python_course` conda environment?** The Functions worker brings its own gRPC 1.70 and protobuf 5.29
  and puts them in front of every library folder outside the project. `google-analytics-data` needs gRPC 1.84 and
  protobuf 7, so the mixed versions crash Python (exit code 139). The worker only gives priority to a `site-packages`
  folder inside the project folder – that is why the `.venv` must be in `function_app/`. Azure does the same with the
  libraries from `requirements.txt`.
- **`--only-binary=:all:`** – the newest `cryptography` (needed by `azure-identity`) has no ready-made package for
  Intel Macs, so pip would try to build it from Rust source and fail. With this option pip takes the newest version
  that has one (48.0.1). Only a local issue; Azure (Linux) has packages for the newest version.
- `python-dotenv` is only for running single scripts locally (not in `requirements.txt`).

### Step 3: a single script

From the `function_app` folder (the `-m` form is needed so that `from extract...` imports work):

```bash
source .venv/bin/activate
python -m extract.categories
```

Results on 2026-12-05: 30 categories, 67 products, 37 orders (210 meta entries), GA4 482 / 1,717 / 1,017 / 6,559 /
579 / 11 rows, Search Console 22,990 rows.

### Step 4: the whole function with the local Azure runtime

Three terminal windows at the same time:

```bash
# 1 – local storage (keep it running)
azurite --silent --location ~/azurite-data

# 2 – the function (keep it running, shows the logs)
cd function_app
source .venv/bin/activate        # func uses the active Python
func start                       # expected: "daily_extract: timerTrigger"

# 3 – start one run now instead of waiting for 03:00
curl -X POST http://localhost:7071/admin/functions/daily_extract \
  -H "Content-Type: application/json" -d '{"input":""}'
```

Window 2 then shows `Executing 'Functions.daily_extract'`, the messages of all five scripts and
`Executed 'Functions.daily_extract' (Succeeded, …)`. First successful run on 2026-12-05: 9 files, about 60 seconds.

Stop with **control** + C (not command) in windows 1 and 2.

### Problems seen while testing

| Message | Cause | Solution |
|---|---|---|
| `No module named 'extract'` | Started from the wrong folder (a new terminal starts in the home folder `~`) | `cd function_app` first |
| No output at all | The file was empty on disk (not saved in VS Code) | Cmd + S, or *File → Auto Save* |
| `I… ev_poll_posix.cc … FD from fork parent` / `fork_posix.cc … skipping fork() handlers` | Info messages from gRPC (GA4 library); only locally | Harmless; hide with `export GRPC_VERBOSITY=ERROR` |
| `func --version`: `ENOENT … bin/func` | The first-time setup downloaded the runtime zip but stopped unpacking it | In the Core Tools `bin` folder: `unzip -o -q Azure.Functions.Cli.osx-x64.4.17.0.zip` and `chmod +x func` |
| `python3 exited with code 139` | Worker's gRPC/protobuf mixed with newer versions from the conda environment | Use the `.venv` inside `function_app/` (step 2) |
| `Failed building wheel for cryptography` | No ready-made package of the newest version for Intel Macs; no Rust compiler | `--only-binary=:all:` (step 2) |
| `Connection refused (127.0.0.1:10000)`, `Unable to access AzureWebJobsStorage` | Azurite is not running | Start Azurite in its own window, then restart `func start` |
| `npm warn deprecated …` | Outdated packages used inside Azurite | Only a warning (`warn`), not an error (`ERR!`) |
| `Can't determine project language from files` / `Worker runtime cannot be 'None'` on deploy | No `local.settings.json` on this machine (it holds `FUNCTIONS_WORKER_RUNTIME` and is not in Git) | `func azure functionapp publish fn-luandla-analytics --python` |
| `Refusing to load formula … from untrusted tap azure/functions` (Homebrew) | Homebrew asks before using formulas from a tap outside its own repository | Trust only the two Core Tools formulas: `brew trust --formula azure/functions/azure-functions-core-tools@4` and `… /azure-functions-core-tools`, then `brew install azure-functions-core-tools@4` and `brew link …@4` |
| Hundreds of lines with request headers in the run log | The Azure SDK logs every HTTP request at INFO | `logging.getLogger("azure").setLevel(logging.WARNING)` in `function_app.py` |

## Part 5: Go-live (done on 2026-12-06)

1. **Key Vault** – the WooCommerce keys and the content of the Google key file are secrets in `kv-luandla-analytics`;
   the app settings `WC_CONSUMER_KEY`, `WC_CONSUMER_SECRET` and `GOOGLE_KEY_JSON` reference them
   (`@Microsoft.KeyVault(...)`). Details: [terraform_guide.md](terraform_guide.md).
2. **Master pipeline** `pl_daily_load` in Data Factory runs the three copy pipelines one after another.
3. **Start from the function** – `data_factory.py` starts `pl_daily_load` after the last module, with the same
   `load_date` (role *Data Factory Contributor*, setting `AZURE_SUBSCRIPTION_ID`).
4. **Deploy:** `func azure functionapp publish fn-luandla-analytics` from `function_app/` (about 20 KB uploaded,
   remote build on Linux). On a machine without `local.settings.json` add `--python`.
5. **First run in Azure**, started by hand: function 29 seconds, `pl_daily_load` 4 min 43 s, all succeeded.
6. **Function App storage** without keys: `AzureWebJobsStorage__accountName` and identity-based deployment storage.
7. **Old scripts in `data/` removed**, docs updated.

Manual runs, monitoring and failure handling: [daily_run_guide.md](daily_run_guide.md).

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
