# Daily Run Guide

How the extract runs every night and the load every Sunday without anyone starting it: what triggers what, in which order, what happens when
something fails, and how to start, watch and check a run by hand.

**Status (2026-12-27):** the files are saved every night (timer at 03:00 UTC), the database is loaded once a week, on Sunday
(D145; daily from 2026-12-07 to 2026-12-27). Since 2026-12-08 the
pipeline also runs the data quality checks and loads the mart; since 2026-12-11 it loads the DHL costs. Night run of
2026-12-11: `pl_daily_load` 5 min 41 s, 63 checks, no errors.

From PDF invoice to mart (DHL, operating costs): [invoice_costs_guide.md](invoice_costs_guide.md).

How the parts were built: [pipeline_guide.md](pipeline_guide.md) (lake, Data Factory), [function_app_guide.md](function_app_guide.md)
(Function App), [terraform_guide.md](terraform_guide.md) (Key Vault, roles).

## Overview

```
03:00 UTC   Timer trigger (Function App fn-luandla-analytics)
              └─ daily_extract(load_date = today)                         ≈ 30 s
                   ├─ categories, products,          (WooCommerce API)
                   │  variations, orders
                   ├─ ga4                            (GA4 Data API, 6 reports)
                   ├─ gsc                            (Search Console API)
                   │     └─► 11 JSON files in the lake (stluandlalake / raw)
                   └─ Sunday: start pl_daily_load(load_date)  (Data Factory API)
            Data Factory adf-luandla-analytics
              └─ pl_daily_load(load_date)                                  ≈ 6 min
                   ├─ pl_copy_woocommerce_to_raw   10 tables
                   ├─ pl_copy_ga4_to_raw           6 tables   (only if WooCommerce succeeded)
                   ├─ pl_copy_gsc_to_raw           2 tables   (only if GA4 succeeded)
                   ├─ pl_copy_dhl_to_raw           1 table    (only if GSC succeeded)
                   ├─ pl_copy_costs_to_raw         1 table    (only if DHL succeeded)
                   │     └─► 15 raw tables in Azure SQL (ecommerce-analytics-db)
                   ├─ check_raw    dq.usp_run_checks 'raw'     (stops the run on an error)
                   ├─ load_mart    mart.usp_load_mart          (full refresh, one transaction)
                   └─ check_mart   dq.usp_run_checks 'mart'
                         └─► results in dq.check_results

Once a month, on the Mac (by hand, see Part 6)
              └─ scripts/dhl_invoices.py: DHL invoice PDFs → raw/dhl/dhl_parcels.csv in the lake
```

**One trigger starts everything.** The timer in the Function App is the only trigger. The function extracts, then
starts Data Factory. Data Factory has no trigger of its own.

---

## Part 1: The triggers

| What starts | Started by | When | Shown as |
|---|---|---|---|
| `daily_extract` (Function App) | Timer trigger `0 0 3 * * *` | Every day 03:00 UTC (04:00 German winter time, 05:00 summer time) | Application Insights: *Executing 'Functions.daily_extract'* |
| `pl_daily_load` | The function, through the Data Factory API (`pipelines.create_run`) | Sunday, right after the last file is saved; after a failed run also on the next days | Data Factory monitor: *Manueller Trigger* |
| `pl_copy_woocommerce_to_raw` | `pl_daily_load` (Execute Pipeline activity) | First | Data Factory monitor: the run ID of `pl_daily_load` |
| `pl_copy_ga4_to_raw` | `pl_daily_load` | After WooCommerce succeeded | Same |
| `pl_copy_gsc_to_raw` | `pl_daily_load` | After GA4 succeeded | Same |
| `pl_copy_dhl_to_raw` | `pl_daily_load` | After GSC succeeded | Same |
| `pl_copy_costs_to_raw` | `pl_daily_load` | After DHL succeeded | Same |
| `check_raw`, `load_mart`, `check_mart` | `pl_daily_load` (stored procedure activities) | One after another, each only if the step before succeeded | Same |

**Why "Manueller Trigger":** Data Factory only knows its own triggers (schedule, tumbling window, event). Every run
started from outside, by the API or the *Trigger now* button, is shown as manual. It is still started automatically, by
the function.

**Why no Data Factory schedule trigger:** a fixed time in Data Factory (for example 03:30) does not know whether the
extract has finished or failed. Started by the function, the load begins exactly when all files exist, and never after
a failed extract.

**Schedule:** the timer runs every night and saves all files. `start_weekly_load` in `function_app/data_factory.py` then asks
Data Factory whether `pl_daily_load` has already succeeded this week (Sunday to Saturday, UTC) and starts it only if not. So the
load runs on Sunday; if it fails, the function tries again every night until it works. Reason: Data Factory is billed per run,
the function is free. A change of the schedule needs a new deployment.

**Newer data in between:** start `pl_daily_load` by hand with today's date (Part 4); the files are already there. A load by hand
counts for its week.

**Stock and prices of the days in between** (D146): every night `extract/stock_history.py` collects them for the last 14 days from
the saved files into `woocommerce/stock_history/stock_history.json`; the weekly load adds the missing days to
`mart.fact_stock_daily`. After a longer gap: `python -m extract.stock_history 60` from `function_app/`, then start the load.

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
   | WooCommerce | `woocommerce/categories`, `woocommerce/products`, `woocommerce/variations`, `woocommerce/orders` |
   | GA4 | `ga4/daily_traffic`, `ga4/daily_events`, `ga4/landing_pages`, `ga4/page_events`, `ga4/audience`, `ga4/google_ads_daily` |
   | Search Console | `gsc/search_performance`, `gsc/daily_totals` |

3. **Start `pl_daily_load`** with the same `load_date` (`data_factory.py`) and log the run ID:
   `Data Factory started: pl_daily_load, run_id = …`. The function does not wait for the load; it ends here.

### Data Factory (`pl_daily_load`)

4. Runs the four copy pipelines **one after another** (Execute Pipeline, *wait on completion* on, connected
   *on success*). Each passes `load_date` on, so each copy reads the files of that day.
5. Each copy activity first **empties its raw table** (`DELETE FROM raw.<table>`), then inserts the file's rows
   (full refresh). Every file holds the full history, so the table always matches the latest file.
6. **`check_raw`** runs the raw checks (empty table, freshness, row count drop, duplicates). An error-level check
   stops the run, so the mart is not reloaded and keeps yesterday's state.
7. **`load_mart`** rebuilds all mart tables from staging in one transaction (`mart.usp_load_mart`).
8. **`check_mart`** compares staging and mart (orders, revenue, sessions, ad cost) and checks the keys. Results of
   both checks go to `dq.check_results`.

| Copy pipeline | Raw tables |
|---|---|
| `pl_copy_woocommerce_to_raw` | `woocommerce_categories`, `woocommerce_products`, `woocommerce_product_categories`, `woocommerce_variations`, `woocommerce_orders`, `woocommerce_order_items`, `woocommerce_order_meta` |
| `pl_copy_ga4_to_raw` | `ga4_daily_traffic`, `ga4_daily_events`, `ga4_landing_pages`, `ga4_page_events`, `ga4_audience`, `ga4_google_ads_daily`, `ga4_funnel_sessions` |
| `pl_copy_gsc_to_raw` | `gsc_search_performance`, `gsc_daily_totals` |
| `pl_copy_dhl_to_raw` | `dhl_parcels` (from `raw/dhl/dhl_parcels.csv`, always the same file, no `load_date`) |
| `pl_copy_costs_to_raw` | `operating_costs` (from `raw/costs/operating_costs.csv`, always the same file, no `load_date`) |
| `pl_copy_email_to_raw` | `email_campaigns` (from `raw/email/email_campaigns.csv`, always the same file, no `load_date`) |

**Typical durations (2026-12-11, before DHL):** WooCommerce 3 min, GA4 1 min 45 s, GSC 20 s, checks and mart about
40 s; `pl_daily_load` 5 min 41 s.

---

## Part 3: When something fails

**Rule: a failed run is visible, a half load is not.**

| Fails | What happens | Raw tables |
|---|---|---|
| An extract script (API down, wrong key) | The function stops with an error; Data Factory is **not** started | Unchanged (data of the last run) |
| Starting Data Factory (role, setting) | The function ends with an error after the files are saved | Unchanged; the files are in the lake and can be loaded by hand (Part 4) |
| A copy pipeline | `pl_daily_load` stops; the following copy pipelines do not start | Tables of earlier pipelines are new, the rest unchanged |
| `check_raw` finds an error | `pl_daily_load` stops; the mart is **not** reloaded | Raw tables are new; the mart keeps the state of the last run |
| `check_mart` finds an error | `pl_daily_load` is marked as failed | The mart is already reloaded; check the details in `dq.check_results` |
| SQL database paused (first connection at night) | The first copy activity of each copy pipeline retries **2×, 60 s apart**; the database wakes up in about a minute | Loaded normally |

**Why the retry is safe:** each copy empties its table before loading, so a second attempt cannot create duplicates.

**Where a failure shows up:**
- Function: Application Insights → *Failures*, or the query in Part 5; the alert rule *Failure Anomalies* sends an
  e-mail on unusually many errors.
- Data Factory: *Monitor* → *Pipeline runs* → status *Failed*; click the run for the activity and its error.
- **E-mail:** the alert rule `alert-adf-pipeline-failed` (action group `ag-luandla-alerts`) sends an e-mail when a
  pipeline run fails; it is checked every hour.
- Check warnings do not stop the run and send no e-mail: they only show up in `dq.check_results` (Part 5).

---

## Part 4: Start a run by hand

| Case | How |
|---|---|
| Whole run in Azure (extract, and load if this week has none yet) | `curl` to the function's admin endpoint (below) |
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

**4. Check results** of the night (errors and warnings only):

```sql
SELECT stage, check_name, object_name, status, actual_value, details
FROM dq.check_results
WHERE checked_at >= CAST(CAST(SYSUTCDATETIME() AS DATE) AS DATETIME2)
  AND status <> 'ok'
ORDER BY stage, check_name;
```

---

## Part 6: Monthly – DHL invoices

DHL sends its invoices as PDF (several per month). They contain the address and IBAN, so they stay on the Mac; only a
CSV without personal data goes to the lake. The night run loads whatever CSV is in the lake.

1. Save the new invoice PDF in the invoice folder (`DHL_INVOICE_DIR` in `.env`), in its year and quarter
   subfolder, e.g. `2026/Q4/2026-12-10_DHL_1708783375_55.88_EUR.pdf`. The script also reads subfolders.
2. On the Mac, in the project folder (`az login` must be valid):

   ```bash
   scripts/.venv/bin/python scripts/dhl_invoices.py
   ```

   It reads **all** PDFs in the folder and its subfolders (all years, not only the new invoice), checks each
   invoice (lines = invoice total, VAT, number of parcels) and uploads `raw/dhl/dhl_parcels.csv`. Expected output:
   `… invoices, … rows, net … + VAT … EUR` and `uploaded to raw/dhl/dhl_parcels.csv`. With `--no-upload` it only
   writes the local CSV.
3. The next night run loads it into `raw.dhl_parcels` and `mart.fact_shipping_monthly`.

**If the script stops** with an error (e.g. `lines … != invoice total …` or `unexpected line …`), nothing is uploaded
and the lake keeps the previous CSV: a new invoice layout the parser does not know yet.

**If you forget it:** the month shows no DHL cost (`dhl_cost_net` empty) until the CSV is uploaded; nothing breaks.

---

## Part 7: After filing new cost invoices – operating costs

1. Check the invoice in the accounting agent (`Prüfen.command`). Only checked invoices are loaded.
2. Costs without an invoice (e.g. bank fees): add a line to `data/costs/manual_costs.csv`.
   `category`: `software`, `packaging`, `equipment` or `other`.
3. Yearly subscription from a new supplier: add the supplier to `data/costs/cost_rules.csv` with `spread_months` 12.
   The same file can give a supplier another category.
4. On the Mac, in the project folder:

   ```bash
   scripts/.venv/bin/python scripts/operating_costs.py
   ```

   It prints the number of costs, the total, and every invoice it did **not** load with the reason. With `--no-upload`
   it only writes the local CSV.
5. The next night run loads it into `raw.operating_costs` and `mart.fact_operating_costs`.

---

## Part 8: Newsletter totals (email funnel)

Nothing to do by hand. The daily run reads sent, tracked, opened and clicked of all sent newsletters from the WordPress endpoint
`/wp-json/wc-luandla/v1/email-stats` and replaces `raw/email/email_campaigns.csv` (D134).

**For every newsletter:** all links need the same `utm_campaign` slug (`CONFIG.campaign` in the mail script), and a new
slug per newsletter. Without a slug the newsletter is loaded into raw as `mailpoet-<id>`, but left out of the mart (D135); with a slug used twice the totals
are added up.

**If the extract fails** (e.g. after a MailPoet update): the run goes on, the last good file is loaded again, and
Application Insights shows `MailPoet extract failed`. New newsletters then appear in the check
`email_campaign_not_in_csv`.

**The file must exist once** before `pl_copy_email_to_raw` runs for the first time, otherwise the copy step fails and
stops `pl_daily_load`. From `function_app/`: `python -m extract.mailpoet`.

**By hand, only if the endpoint is off for longer:** fill `data/email/email_stats.csv` (`tracked` = sent minus "not tracked" in MailPoet) and run
`scripts/.venv/bin/python scripts/email_campaigns.py`. It writes the same file in the lake.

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
- [x] Mart procedures after the raw load (`check_raw`, `load_mart`, `check_mart`, since 2026-12-08)
- [x] E-mail alert when `pl_daily_load` fails (since 2026-12-08)
- [ ] Raw checks do not cover `raw.dhl_parcels` and `raw.woocommerce_variations` yet
