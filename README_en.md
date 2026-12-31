# Cloud E-Commerce Analytics

🇩🇪 [Deutsche Version](README.md)

Automated batch data platform on Microsoft Azure for a real online shop for home and lifestyle products
([luandla.de](https://luandla.de/)). Orders, website traffic and Google search data are pulled through APIs every
night and stored as raw files in a data lake, then once a week cleaned in Azure SQL and shaped into a star schema for a Streamlit app with dashboards.

Portfolio project for the course **Cloud Programming** (IU, DLBSEPCP01_D).

## At a glance

| | |
|---|---|
| **Operation** | Running automatically in Azure since 2026-12-06: extraction every night, loading on Sundays (daily until 2026-12-27) |
| **Per run** | 4 sources → 15 JSON files + 3 CSV (DHL, operating costs, newsletters) → 22 raw tables → 20 mart tables |
| **Run time** | about 7 minutes (extraction about 40 s, loading about 6 min; first scheduled run 2026-12-07) |
| **Data volume** | small: a small online shop with 67 products, web data since 2025-11 |
| **Data quality** | more than 100 automated checks per full run; broken raw data never reaches the mart |
| **Credentials** | no passwords or keys in the code – managed identity and Key Vault |
| **Status** | raw, staging and mart implemented; Streamlit dashboards run locally, AI agents in progress ([roadmap](#roadmap)) |

## Business questions

- Which products and categories sell, with what net revenue?
- Through which channels do visitors and buyers reach the shop, and how many visits turn into orders (conversion rate)?
- How much net revenue does each euro of Google Ads budget bring (ROAS)?
- Which search terms find the shop on Google?
- *(Stage 2)* What margin is left after purchase price and shipping cost?

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        WC[WooCommerce API]
        GA[GA4 Data API]
        GSC[Search Console API]
    end

    subgraph Azure
        KV[Key Vault<br/>API keys]
        FN[Function App<br/>timer 03:00 UTC]
        DL[(Data Lake Gen2<br/>JSON per day)]
        ADF[Data Factory<br/>pl_daily_load]
        subgraph SQL[Azure SQL Database serverless]
            RAW[raw<br/>tables]
            STG[staging<br/>views]
            MART[mart<br/>star schema]
            DQ[dq<br/>checks]
        end
        AI[Application Insights]
    end

    APP[Streamlit app<br/>dashboards, agents]

    WC --> FN
    GA --> FN
    GSC --> FN
    KV -. keys .-> FN
    FN --> DL
    FN -- starts --> ADF
    DL --> ADF
    ADF --> RAW
    RAW --> STG
    STG -- usp_load_mart --> MART
    RAW -. checked .-> DQ
    MART -. checked .-> DQ
    MART --> APP
    FN -. logs .-> AI
```

### What is automated, what is manual?

| Component | Status |
|---|---|
| Extraction (Function App, timer) | ✅ automated |
| Load into `raw` (Data Factory, started by the function) | ✅ automated |
| Cleaning in `staging` (views, calculated when read) | ✅ automated |
| Data quality checks before and after the mart (`dq.usp_run_checks`) | ✅ automated |
| Mart load (`mart.usp_load_mart`) | ✅ automated – only if the raw checks passed |
| Function App deployment | 🔧 manual (`func azure functionapp publish`) |
| Data Factory deployment | 🔧 manual (save in the portal → Git, then publish) |
| Infrastructure | 🟡 partly Terraform (Key Vault, roles); other resources created in the portal |
| Dashboards (Streamlit) | 🟡 run locally, hosting in Azure planned |
| CI/CD | ⏳ planned |

The original concept from phase 1: [docs/architecture.png](docs/architecture.png)
([source](docs/architecture_concept.html)).

## How a run works

1. **03:00 UTC** – the timer starts the function `daily_extract`.
2. **Extract** – the function reads the three APIs one after another and saves each response as
   `raw/<source>/<name>_<date>.json` in the data lake. If a source fails, the run stops and Data Factory is not
   started.
3. **Load** – on Sundays the function starts `pl_daily_load` (if the run fails, it tries again on the next days). It runs the pipelines for WooCommerce, GA4 and Search Console one
   after another (each only after the previous one succeeded). Every copy step empties its raw table and loads the
   day's file.
4. **Staging** – views for types, empty values and names; nothing has to be loaded.
5. **Check raw** (`check_raw`) – empty, stale or sharply shrunk tables stop the run; the mart then keeps the state of
   the last run.
6. **Mart** (`load_mart`) – `mart.usp_load_mart` reloads all mart tables in one transaction.
7. **Check mart** (`check_mart`) – reconciliation with staging (orders, amounts, sessions, ad cost) and missing links.

```
run_woocommerce → run_ga4 → run_gsc → check_raw → load_mart → check_mart
```

Details: [docs/daily_run_guide.md](docs/daily_run_guide.md)

## Data sources and load strategy

Each source is loaded differently, because its data behaves differently:

| Source | Interface | Loaded per run | Why |
|---|---|---|---|
| WooCommerce | REST API, 100 records per page | all orders (with lines and attribution), products, categories | orders change later (status, refunds); at this volume "reload everything" is simpler and safer than change queries |
| Google Analytics 4 | GA4 Data API | 6 daily reports since 2025-11-01 (traffic, events, landing pages, page views, audience, Google Ads costs) | GA4 revises the last days' figures; a full pull picks up these corrections automatically |
| Google Search Console | Search Console API, 25,000 rows per page | search performance for the last 16 months (API limit) | same reason; data older than 16 months stays in the daily files in the data lake |

Search Console was not in the concept and was added: it shows the search terms GA4 does not provide. It uses the same
Google service account as GA4 – no extra service or cost.

## Reliability: what happens when …

| Situation | Current behavior |
|---|---|
| an API returns an error | the function stops, Data Factory does not start; the tables keep the state of the last run. Next attempt: next timer run or a manual start |
| the database is paused (serverless) | the first copy step of each pipeline retries up to 2 times after 60 s until it has woken up |
| a run is repeated on the same day | the day's file is overwritten, raw tables are emptied and reloaded → **no duplicates** |
| a copy step fails halfway | ⚠️ the affected raw table can be empty or incomplete until the next successful run; the mart is not reloaded and keeps the state of the last run |
| raw data is incomplete (empty, stale, > 10 % fewer rows) | `check_raw` stops the run, the mart keeps the state of the last run |
| the mart does not match staging | `check_mart` stops the run; result in `dq.check_results` |
| the mart load procedure fails | the transaction is rolled back; the mart keeps its previous state |
| old data needs to be reloaded | every daily file stays in the data lake; any day can be reloaded with its `load_date` |

## Data model (mart)

Star schema in Azure SQL, stage 1 (sales, channels, web traffic, ad cost):

| Table | One row = | Key |
|---|---|---|
| `dim_date` | one calendar day | `date_key` (YYYYMMDD) |
| `dim_channel` | one marketing channel, named like GA4's channel groups (Direct, Organic Search, Paid Search, …) | fixed number |
| `dim_campaign` | one Google Ads campaign | campaign ID |
| `dim_category` | one category (main and subcategory flattened) | WooCommerce ID |
| `dim_product` | one product, with its main category | WooCommerce ID |
| `dim_customer` | one customer (= one billing e-mail), numbered 1, 2, 3 … by first order | sequential number |
| `fact_orders` | one order (all statuses, `is_sale` marks sales) | order number |
| `fact_order_items` | one order line | line item ID |
| `fact_web_daily` | one day per channel (GA4 sessions) | day + channel |
| `fact_ad_spend_daily` | one day per campaign (cost, clicks, impressions) | day + campaign |
| `fact_search_daily` | one day per Google search type (Search Console: clicks, impressions, position) | day + search type |
| `fact_landing_page_daily` | one day per landing page (visits from GA4, sales from WooCommerce) | day + page |
| `dim_funnel_step` | one step of the purchase funnel (visit → cart → checkout → order) | fixed number = step order |
| `fact_funnel_daily` | one day per channel and funnel step (sessions from GA4, orders from WooCommerce) | day + channel + step |
| `fact_operating_costs` | one cost document per month (software, packaging, equipment, other) | document + month |
| `fact_email_campaigns` | one newsletter with its email funnel (sent, opened, clicked from MailPoet; visits from GA4; orders from WooCommerce) | campaign slug |
| `fact_stock_daily` | one product or variant in the shop on one day (stock, cost, price); keeps its history | day + product + variant |

Orders and sessions share `dim_date` and `dim_channel`: both are summed per day and channel first, then compared. A
direct join would repeat every order once per session row and multiply revenue.

**Semantic layer:** all business rules – what counts as a sale, how revenue is calculated, who is a customer, which
main category a product gets – are applied once in the load procedure and documented with rule IDs (`BR-…`) in the
data dictionary. The dashboards and the AI agents build on them; ratios and other KPIs have one place in
`app/metrics.py`.

All columns: [Data dictionary (English)](docs/data_dictionary.md) · [Datenwörterbuch (Deutsch)](docs/data_dictionary_de.md)

## Data quality

Every run checks the data twice and writes every result to `dq.check_results` (more than 100 results per full run):

| Stage | Checks | On an error |
|---|---|---|
| **raw** (before the mart) | table not empty · loaded within 30 h · not > 10 % fewer rows than the last run · GA4/Search Console up to date · no duplicate keys | run stops, mart stays unchanged |
| **mart** (after) | orders, amount paid, net revenue, GA4 sessions and ad cost: staging = mart · every fact row has its partners (product, customer, channel, campaign, day, order) · rows on "unknown" · orders without VAT · paid orders without a campaign · new GA4 channels | run is marked as failed |

Duplicate and empty keys are only checked where no primary key prevents them. The very first run found two real
issues: one order with a 2-cent rounding difference (VAT is rounded per line) and 3 lines with deleted products. All
checks and thresholds: [data dictionary](docs/data_dictionary.md#schema-dq--data-quality)

## Design decisions

The main ones; all decisions with their status: [docs/decisions.md](docs/decisions.md).

| Decision | Why | Downside | Revisit when … |
|---|---|---|---|
| **Full refresh** instead of incremental | small volume; source corrections arrive automatically; reruns create no duplicates | every run reloads everything | run time or API limits become noticeable |
| **Raw data first as files** in the data lake | every day is kept and can be reloaded | one extra step compared with loading straight into SQL | – |
| **JSON** instead of Parquet | as the APIs deliver it; readable in the portal; small files | larger and slower to read than Parquet | files grow large |
| **Data Factory** for loading into SQL | monitoring, retries and connections without custom code | two places of orchestration (function and Data Factory) | pipelines get more complex or costs rise |
| **Staging as views, mart as tables** | cleaning without storage; the app reads finished tables | views are recalculated on every read | staging queries become slow |
| **Stored procedure** instead of dbt | no extra software; one procedure, one transaction | tests and dependencies built by hand (`dq`) instead of built in as in dbt | more models and tests are added |
| **Checks as a gate before the mart** | broken raw data never overwrites a correct mart | on a false alarm the mart stays one day old | thresholds fire falsely too often |
| **Azure SQL serverless** | pauses when unused and then costs only storage | first access is slower (retries needed) | queries run regularly during the day |
| **Managed identity** instead of keys | no passwords to manage or leak | roles must be assigned carefully | – |

## Security and privacy

- **Keyless sign-in:** Function App (to data lake, Key Vault, Data Factory) and Data Factory (to data lake, database)
  use managed identities; the Function App's storage account allows no access keys.
- **API keys** (WooCommerce, Google) live in Key Vault and are read through Key Vault references.
- **Data minimization:** payment data, click IDs, street and phone number are dropped at extraction.
- **Pseudonymization:** in the mart, customers appear only as a number, without e-mail, name or address.
- **Public repository:** no credentials in the code; `.env` and the Terraform state are excluded.

## Operations and monitoring

| Question | Where the answer is |
|---|---|
| Did today's extraction run? | Application Insights (function logs; *Failure Anomalies* alert) |
| Which pipeline, which step failed? | Data Factory → Monitor |
| How many rows were loaded? | function log (count per source), Data Factory (rows per copy step), `dq.row_count_history` |
| Is the data complete and consistent? | `dq.check_results` – result of every check with the Data Factory run ID |
| How do I reload a day? | [daily_run_guide.md](docs/daily_run_guide.md) – manual start with `load_date` |
| How do invoices (DHL, operating costs) get into the mart? | [invoice_costs_guide.md](docs/invoice_costs_guide.md) – from PDF to the mart |
| Who notices a failure? | e-mail alert (Azure Monitor, hourly) as soon as a `pl_daily_load` run fails – including a failed `error` check |

## Known limitations

Stated openly – they are part of the [roadmap](#roadmap):

- **No automated tests for the Python code** – the data itself is checked on every run.
- **Conversion rate per channel is only approximate:** orders without a source land on *Unassigned*,
  while GA4 counts the same sessions as Direct or Organic Search. The overall rate is reliable.
- **ROAS is a lower bound:** orders via *Cross-network* (Performance Max outside search) carry no campaign ID.
- **No retries on API errors** in Python (timeouts only) – a short source outage fails the whole run.
- **Raw load is not atomic:** emptying and reloading a table are separate steps.
- **Manual deployment**, no CI/CD.
- **Terraform** manages only Key Vault and roles; the state is local.
- **Costs not measured:** the budget of about €10/month is a target.

## Technologies

**In use:** Python · Azure Functions (Flex Consumption) · Azure Data Lake Storage Gen2 · Azure Data Factory ·
Azure SQL Database (serverless) · Azure Key Vault · Application Insights · Terraform · Streamlit

**Planned:** Claude API · Docker, Azure Container Apps · GitHub Actions

## Structure

| Folder | Content | Guide |
|---|---|---|
| `function_app/` | Azure Function (Python): timer, extraction per source (`extract/`), start of Data Factory | [function_app_guide.md](docs/function_app_guide.md) |
| `adf/` | Data Factory pipelines, datasets, linked services as JSON (Git integration) | [pipeline_guide.md](docs/pipeline_guide.md) |
| `sql/` | SQL in run order: schemas (`01`), raw (`02`), staging (`03`), mart tables (`04`), mart load procedure (`05`), data quality checks (`06`) | [table_design.md](docs/table_design.md) |
| `infra/` | Terraform: Key Vault, managed identity roles | [terraform_guide.md](docs/terraform_guide.md) |
| `docs/` | Guides, data dictionary, [project log](docs/project_log.md) | [daily_run_guide.md](docs/daily_run_guide.md) |

Credentials are kept locally in `.env` (not in the repository); `.env.example` is the template.

## Roadmap

**Phase 1 – Concept:** ✅ done

**Phase 2 – Implementation**

- ✅ Daily load into raw and staging automated in Azure (2026-12-06)
- ✅ Key Vault, managed identity, storage account without access keys, Terraform (2026-12-06/07)
- ✅ Mart stage 1 (sales): tables, load procedure, data dictionary (2026-12-07)
- ✅ Data quality checks and mart load automated in `pl_daily_load` (2026-12-08)
- ✅ E-mail alert when the pipeline fails, via Terraform (2026-12-08)
- ✅ Web traffic and ad cost in the mart: conversion rate and ROAS (2026-12-08)
- ✅ Mart stage 2 (costs): purchase prices from WooCommerce, DHL shipping costs from the monthly invoices (2026-12-11)
- ✅ Sales returns from the WooCommerce refunds (2026-12-17)
- ✅ Search Console totals, operating costs and landing pages in the mart (2026-12-19)
- ✅ Purchase funnel and email funnel in the mart (2026-12-25)
- ✅ Daily stock per product and variant in the mart (2026-12-25)
- ✅ Loading once a week instead of daily, about 85 % less cost (2026-12-27)
- ✅ Five dashboards in Streamlit, design tested in Power BI before ([app](app/README.md), 2026-12-25)
- ⏳ AI agents in the same app: Analytics agent built, Claude API not connected yet ([plan](docs/agent_platform_plan.md))

**After that – reliability and operations**

- Retries with backoff on API errors
- Automated tests for the Python code
- Terraform for all resources, state in Azure
- CI/CD with GitHub Actions
- Measured monthly cost per service
