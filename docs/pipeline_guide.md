# Pipeline Guide

How the data gets from WooCommerce, GA4 and Google Search Console into Azure SQL (`raw` schema),
step by step: how the parts were built. How a daily run works: [daily_run_guide.md](daily_run_guide.md).

## Overview

```
WooCommerce API ─┐
GA4 Data API ────┼─► Python (function_app/extract) ─► Azure Data Lake (JSON) ─► Data Factory ─► Azure SQL (raw)
GSC API ─────────┘
```

**Python extracts, the lake stores, Data Factory loads.** Each tool has one job. The Function App runs the Python
code every day and then starts Data Factory.

---

## Step 1: One-time setup in Azure

All resources are in the resource group `rg-ecommerce-analytics`, region **Sweden Central**, in the business's own
subscription (moved from a university subscription on 2026-12-02).

| Resource | Name | Purpose |
|---|---|---|
| Azure SQL server | `sql-luandla-analytics` | Entra ID login only (no SQL passwords) |
| Azure SQL Database (serverless, free offer) | `ecommerce-analytics-db` | Target, with schemas `raw`, `staging`, `mart` |
| Storage account (ADLS Gen2) | `stluandlalake`, container `raw` | Landing zone for the JSON files |
| Data Factory | `adf-luandla-analytics` | Loads the files into SQL |
| Function App (Flex Consumption, Python 3.13) | `fn-luandla-analytics`, storage account `stluandlafunc` | Runs the extract every day at 03:00 UTC and starts the load on Mondays ([function_app_guide.md](function_app_guide.md)) |
| Key Vault | `kv-luandla-analytics` | API keys for the Function App ([terraform_guide.md](terraform_guide.md)) |

**Security:** no passwords, no storage keys.
- Locally, the Python code uses the Azure CLI login (`az login`) via `DefaultAzureCredential`; in Azure, the same
  code uses the Function App's managed identity.
- Data Factory uses its **managed identity**, an Azure identity that belongs to the service itself:
  - role *Storage Blob Data Contributor* on the lake
  - database user `FROM EXTERNAL PROVIDER` with `db_datareader`, `db_datawriter`, `db_ddladmin`
- SQL firewall: "Allow Azure services and resources to access this server", because Data Factory has no fixed IP.

## Step 2: Create the raw tables

`sql/01_create_schemas.sql` → `sql/02_create_raw_tables.sql`: 13 tables, named `<source>_<object>`,
storing values **as delivered** (e.g. prices and dates as text, converted in staging).

## Step 3: API access

| Source | Access | Where it's stored |
|---|---|---|
| WooCommerce | Consumer key + secret (REST API) | Key Vault in Azure; locally `local.settings.json` / `.env` (not in Git) |
| GA4 | Google Cloud service account, added as a user on the GA4 property `518947113` | Key file content in Key Vault; locally the path to the key file |
| Search Console | **Same** service account, added as a user on the property `https://luandla.de/` | same |

## Step 4: Python extracts and writes to the lake

The extract modules are in `function_app/extract/`, each with `main(load_date)`. Every module follows the same
pattern: **call the API page by page → build JSON → upload it to the lake** (`lake.py`).

| Module | What it fetches | Lake path (container `raw`) |
|---|---|---|
| `categories.py` | Categories (`_fields`: only the needed fields) | `woocommerce/categories/categories_<date>.json` |
| `products.py` | Products incl. categories and brand | `woocommerce/products/products_<date>.json` |
| `orders.py` | Orders incl. billing data, `line_items` and `meta_data` (only the order attribution keys) | `woocommerce/orders/orders_<date>.json` |
| `ga4.py` | 6 daily reports (traffic, events, landing pages, page events, audience, Google Ads cost) | `ga4/<report>/<report>_<date>.json` |
| `gsc.py` | Search performance (date × query × page × country × device × search type) | `gsc/search_performance/search_performance_<date>.json` |
| `gsc.py` | Search Console site totals (date × search type) | `gsc/daily_totals/daily_totals_<date>.json` |

- **WooCommerce:** the API response is saved **unchanged**; renaming happens in the Data Factory mapping.
  One exception: `orders.py` keeps only the `meta_data` keys listed in `META_KEYS` (order attribution) and
  cuts the query string (click IDs) from the landing page – `meta_data` also holds payment tokens, card digits and
  plugin secrets, which should not reach the lake.
- **GA4 / GSC:** Python builds rows with the **raw column names** and cuts long texts to the column length
  (Data Factory does not cut them and would fail).
- The file name contains the **load date**; a second run on the same day overwrites that day's file.

## Step 5: Data Factory building blocks

**Linked services** (connections, both via managed identity):
- `ls_adls_datalake` → Data Lake
- `ls_azure_sql` → database

**Generic datasets** (one each, reused everywhere):
- `ds_json_lake` – parameters `folder_path`, `file_name`
- `ds_sql_table` – parameters `schema_name`, `table_name`
- No stored schema, so they work for every file and table. If *Schemas importieren* ever saves a schema on
  `ds_json_lake`, clear it on the dataset's *Schema* tab.

**Git connection:** Data Factory is connected to this repository (collaboration branch `main`, root folder `/adf`,
publish branch `adf_publish`).
- *Speichern* commits the change to `main` (with your own commit message); run `git pull` locally afterwards.
- *Veröffentlichen* deploys to the live factory and writes deployment templates to `adf_publish`.
- *Debuggen* runs what is on the canvas, saved or not – a change can be tested before it is committed.
- Files: `adf/pipeline/`, `adf/dataset/`, `adf/linkedService/`, `adf/factory/` – no secrets, all connections use
  the managed identity.

## Step 6: Build a pipeline (example: Search Console)

1. **New pipeline** `pl_copy_gsc_to_raw` with parameter `load_date` (String).
2. **Copy activity** `copy_gsc_search_performance_json_to_sql`:
   - **Source:** `ds_json_lake`
     - `folder_path` = `gsc/search_performance`
     - `file_name` = `@concat('search_performance_', pipeline().parameters.load_date, '.json')`
   - **Sink:** `ds_sql_table` → `raw` / `gsc_search_performance`
     - pre-copy script `DELETE FROM raw.gsc_search_performance` (full refresh)
   - **Mapping:** *Schemas importieren* → JSON field → SQL column; `loaded_at` stays unmapped
     (filled by the database default).
3. **Debug run** – type the date by hand – then compare the row count in SQL.
4. **Speichern** (Git commit), then **Veröffentlichen** (live factory).

**One pipeline per source, one Copy activity per table:**

| Pipeline | Copy activities |
|---|---|
| `pl_copy_woocommerce_to_raw` | 6 – categories → products → product_categories, orders → order_items → order_meta |
| `pl_copy_ga4_to_raw` | 6 – one per report |
| `pl_copy_gsc_to_raw` | 2 |
| `pl_copy_costs_to_raw` | 1 – CSV from the Mac |
| `pl_daily_load` | none – runs the three pipelines above one after another (Execute Pipeline) |

**Special cases in the mapping:**
- Renames: `id → product_id`
- Nested values: `$['brands'][0]['name'] → brand`
- Lists to rows: **collection reference** on `categories`, `line_items` or `meta_data` – one order with 3 items
  becomes 3 rows in `order_items`, so several tables come from one file. Use relative paths (`['id']`) inside the
  collection; `$['line_items'][0][…]` loads only the first item.

## Step 7: Run a load

**Automatically (since 2026-12-06):** the Function App's timer starts `daily_extract` at 03:00 UTC; it writes all
files and, on Mondays, then starts `pl_daily_load` with the same `load_date` (D145). Triggers, run order, failures and manual runs:
[daily_run_guide.md](daily_run_guide.md).

**One source by hand** (for example after changing a module):
1. `cd function_app` and `python -m extract.<module>` → file lands in the lake
2. Start the matching copy pipeline with that `load_date` (*Trigger now*)
3. Check: `SELECT COUNT(*), MAX(loaded_at) FROM raw.<table>;`

## Pitfalls

- **Count rows after every load** – that's how the mapping that loaded only a part of the order items was found.
- **Read the error message literally** – `search_performance_2026-10-03 .json` showed the trailing space from
  the start. Popups (*Debuggen*, *Schemas importieren*, *Datenvorschau*) remember the last value, and that value
  is not in the pipeline code. Type parameter values by hand instead of pasting them; `categories_2026-12-01..json`
  (a full stop typed after the date) was the same problem.
- **Clone an activity on the canvas, not the pipeline** – *Klonen* in the resource list copies the whole pipeline.
  Select the activity box and use ⧉ in its toolbar; name it in the bottom panel (*Allgemein*), not in the
  *Eigenschaften* panel on the right, which belongs to the pipeline.
- **Edit mappings in the pipeline code (`{}`)** – the `</>` view of a single activity is read-only. When replacing
  the `translator` block, keep the closing brace of `typeProperties` after it.
- **Schema import with a parameter fails** → temporarily set `file_name` to the plain file name, import,
  then restore the expression (the mapping stores only column names).
- **Raw keeps what the source delivered** – `raw.gsc_search_performance` has no unique key because Google sends
  some queries in two Unicode forms (`é` vs. `e` + accent), which Data Factory normalizes to the same text.
- **Data Factory rolls back the whole copy on an error** – after a failed run the table is empty
  (the pre-copy `DELETE` has already run).

## Still open

- **Staging → mart → Power BI.**
