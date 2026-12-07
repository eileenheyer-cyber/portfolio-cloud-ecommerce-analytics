# Daily Run Guide

How the data load runs every day without anyone starting it: what triggers what, in which order, what happens when
something fails, and how to start, watch and check a run by hand.

**Status (2026-12-06):** runs in Azure. The first runs (started by hand) succeeded: function 29–31 seconds,
`pl_daily_load` about 5 minutes. From the night of 2026-12-07 the timer starts it at 03:00 UTC.

How the parts were built: [pipeline_guide.md](pipeline_guide.md) (lake, Data Factory), [function_app_guide.md](function_app_guide.md)
(Function App), [terraform_guide.md](terraform_guide.md) (Key Vault, roles).

## Overview

```
03:00 UTC   Timer trigger (Function App fn-luandla-analytics)
              └─ daily_extract(load_date = today)                         ≈ 30 s
                   ├─ categories, products, orders   (WooCommerce API)
                   ├─ ga4                            (GA4 Data API, 6 reports)
                   ├─ gsc                            (Search Console API)
                   │     └─► 10 JSON files in the lake (stluandlalake / raw)
                   └─ start pl_daily_load(load_date)  (Data Factory API)
            Data Factory adf-luandla-analytics
              └─ pl_daily_load(load_date)                                  ≈ 5 min
                   ├─ pl_copy_woocommerce_to_raw   6 tables
                   ├─ pl_copy_ga4_to_raw           6 tables   (only if WooCommerce succeeded)
                   └─ pl_copy_gsc_to_raw           1 table    (only if GA4 succeeded)
                        └─► 13 raw tables in Azure SQL (ecommerce-analytics-db)
```

**One trigger starts everything.** The timer in the Function App is the only trigger. The function extracts, then
starts Data Factory. Data Factory has no trigger of its own.

---

## Part 1: The triggers

| What starts | Started by | When | Shown as |
|---|---|---|---|
| `daily_extract` (Function App) | Timer trigger `0 0 3 * * *` | Every day 03:00 UTC (04:00 German winter time, 05:00 summer time) | Application Insights: *Executing 'Functions.daily_extract'* |
| `pl_daily_load` | The function, through the Data Factory API (`pipelines.create_run`) | Right after the last file is saved | Data Factory monitor: *Manueller Trigger* |
| `pl_copy_woocommerce_to_raw` | `pl_daily_load` (Execute Pipeline activity) | First | Data Factory monitor: the run ID of `pl_daily_load` |
| `pl_copy_ga4_to_raw` | `pl_daily_load` | After WooCommerce succeeded | Same |
| `pl_copy_gsc_to_raw` | `pl_daily_load` | After GA4 succeeded | Same |

**Why "Manueller Trigger":** Data Factory only knows its own triggers (schedule, tumbling window, event). Every run
started from outside, by the API or the *Trigger now* button, is shown as manual. It is still started automatically, by
the function.

**Why no Data Factory schedule trigger:** a fixed time in Data Factory (for example 03:30) does not know whether the
extract has finished or failed. Started by the function, the load begins exactly when all files exist, and never after
a failed extract.

**Schedule:** daily during the free trial; afterwards weekly (`0 0 3 * * 1`, Mondays) to keep the Data Factory cost
low. The schedule is in `function_app/function_app.py` (`@app.timer_trigger`); a change needs a new deployment.

### The cron expression

The timer uses six fields (with seconds), in UTC:

```
0  0  3  *  *  *
│  │  │  │  │  └─ day of week (* = every day, 1 = Monday)
│  │  │  │  └──── month
│  │  │  └─────── day of month
│  │  └────────── hour (3 = 03:00 UTC)
│  └───────────── minute
└──────────────── second
```

---

## Part 2: One run, step by step

### Function App (`daily_extract`)

1. **`load_date` = today's date** (`2026-12-06`). Every file and every pipeline run of this load uses it.
2. **Extract**, one script after the other. Each saves one JSON file per report to the lake:

   | Source | Files (`raw/…/<name>_<load_date>.json`) |
   |---|---|
   | WooCommerce | `woocommerce/categories`, `woocommerce/products`, `woocommerce/orders` |
   | GA4 | `ga4/daily_traffic`, `ga4/daily_events`, `ga4/landing_pages`, `ga4/page_events`, `ga4/audience`, `ga4/google_ads_daily` |
   | Search Console | `gsc/search_performance` |

3. **Start `pl_daily_load`** with the same `load_date` (`data_factory.py`) and log the run ID:
   `Data Factory started: pl_daily_load, run_id = …`. The function does not wait for the load; it ends here.

### Data Factory (`pl_daily_load`)

4. Runs the three copy pipelines **one after another** (Execute Pipeline, *wait on completion* on, connected
   *on success*). Each passes `load_date` on, so each copy reads the files of that day.
5. Each copy activity first **empties its raw table** (`DELETE FROM raw.<table>`), then inserts the file's rows
   (full refresh). Every file holds the full history, so the table always matches the latest file.

| Copy pipeline | Raw tables |
|---|---|
| `pl_copy_woocommerce_to_raw` | `woocommerce_categories`, `woocommerce_products`, `woocommerce_product_categories`, `woocommerce_orders`, `woocommerce_order_items`, `woocommerce_order_meta` |
| `pl_copy_ga4_to_raw` | `ga4_daily_traffic`, `ga4_daily_events`, `ga4_landing_pages`, `ga4_page_events`, `ga4_audience`, `ga4_google_ads_daily` |
| `pl_copy_gsc_to_raw` | `gsc_search_performance` |

**Typical durations (2026-12-06):** function 29–31 s; WooCommerce 2 min 10 s, GA4 2 min, GSC 20 s;
`pl_daily_load` 4 min 45 s – 5 min.

---

## Part 3: When something fails

**Rule: a failed run is visible, a half load is not.**

| Fails | What happens | Raw tables |
|---|---|---|
| An extract script (API down, wrong key) | The function stops with an error; Data Factory is **not** started | Unchanged (yesterday's data) |
| Starting Data Factory (role, setting) | The function ends with an error after the files are saved | Unchanged; the files are in the lake and can be loaded by hand (Part 4) |
| A copy pipeline | `pl_daily_load` stops; the following copy pipelines do not start | Tables of earlier pipelines are new, the rest unchanged |
| SQL database paused (first connection at night) | The first copy activity of each copy pipeline retries **2×, 60 s apart**; the database wakes up in about a minute | Loaded normally |

**Why the retry is safe:** each copy empties its table before loading, so a second attempt cannot create duplicates.

**Where a failure shows up:**
- Function: Application Insights → *Failures*, or the query in Part 5; the alert rule *Failure Anomalies* sends an
  e-mail on unusually many errors.
- Data Factory: *Monitor* → *Pipeline runs* → status *Failed*; click the run for the activity and its error.

---

## Part 4: Start a run by hand

| Case | How |
|---|---|
| Whole run in Azure (extract + load) | `curl` to the function's admin endpoint (below) |
| Only the load, files already in the lake | Data Factory Studio → `pl_daily_load` → *Add trigger* → *Trigger now*, `load_date` = the date of the files |
| Test changed pipelines before publishing | Data Factory Studio → *Debug* (uses the Git version, not the published one) |
| Whole run on the laptop | Azurite + `func start` + `curl` to `localhost:7071` ([function_app_guide.md](function_app_guide.md)) |

**Whole run in Azure** (the master key stays in a variable and is not printed):

```bash
HOST=$(az functionapp show -g rg-ecommerce-analytics -n fn-luandla-analytics --query properties.defaultHostName -o tsv)
MASTER_KEY=$(az functionapp keys list -g rg-ecommerce-analytics -n fn-luandla-analytics --query masterKey -o tsv)
curl -X POST "https://$HOST/admin/functions/daily_extract" -H "x-functions-key: $MASTER_KEY" \
  -H "Content-Type: application/json" -d '{}' -w "HTTP %{http_code}\n"
unset MASTER_KEY
```

`HTTP 202` means accepted; the run continues in Azure. Flex Consumption keeps the host name in
`properties.defaultHostName` (the top-level `defaultHostName` is empty).

**Published vs. Git version in Data Factory:** the function and *Trigger now* run the **published** pipelines;
*Debug* runs the version saved in Git. After a change: *Save all*, then *Publish*.

---

## Part 5: Watch and check a run

**1. Function log** (Application Insights, query or portal → *Logs*):

```bash
az monitor app-insights query --app fn-luandla-analytics -g rg-ecommerce-analytics --offset 24h \
  --analytics-query "traces | where timestamp > ago(1d) | project timestamp, message | order by timestamp asc"
```

`--offset 24h` is needed: without it the command only searches the **last hour**, and a run from 03:00 returns
nothing (the `where` in the query cannot widen that window).

Look for: `Daily extraction finished`, `Data Factory started: pl_daily_load, run_id = …`,
`Executed 'Functions.daily_extract' (Succeeded, …)`.

**2. Data Factory monitor:** Data Factory Studio → *Monitor* (gauge icon) → *Pipeline runs* → tab *Triggered*.
`pl_daily_load` and the three copy pipelines should show *Succeeded*; the run ID matches the one in the function log.

**3. Raw tables:** the row counts match the counts in the function log (for example
`Number of products extracted: 67` → `raw.woocommerce_products` has 67 rows).

---

## Logins (no passwords or keys in the run)

| Step | Logs in to | With |
|---|---|---|
| Function reads API keys | Key Vault `kv-luandla-analytics` | Managed identity (Key Vault references in the app settings) |
| Function writes files | Data Lake `stluandlalake` | Managed identity |
| Function starts the pipeline | Data Factory | Managed identity (*Data Factory Contributor*) |
| Runtime timer lock, code package | Storage `stluandlafunc` | Managed identity (*Storage Blob Data Owner*) |
| Data Factory reads files, writes tables | Lake, Azure SQL | Data Factory's managed identity (linked services) |

## Still open

- [ ] Switch the timer to weekly (`0 0 3 * * 1`) when the free trial ends
- [ ] Mart procedures after the raw load (a fourth step in `pl_daily_load`)
- [ ] E-mail alert when `pl_daily_load` fails (Data Factory alert rule)
