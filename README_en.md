# Cloud E-Commerce Analytics

🇩🇪 [Deutsche Version](README.md)

End-to-end cloud data pipeline on Microsoft Azure for a real online shop for home and lifestyle products
([luandla.de](https://luandla.de/)). Shop, website and search data are pulled automatically every night through APIs,
stored in a data lake, cleaned in Azure SQL and shaped into a star schema for Power BI.

Portfolio project for the course **Cloud Programming** (IU, DLBSEPCP01_D).

**At a glance**

- Running automatically in Azure every day since 2026-12-06 – no manual step
- 3 data sources, 10 JSON files per run, 13 raw tables, 6 mart tables
- One run takes about 7 minutes (extraction about 40 s, loading about 6 min)
- No passwords or keys in the code: managed identity and Key Vault

## Goal

- **Business:** bring sales, website traffic and Google search together in one data model: Which products and
  categories sell? Through which channels do visitors reach the shop? Which search terms find the shop on Google?
- **Technical:** build a cloud architecture with Azure services – storage, orchestration, secret management,
  monitoring and infrastructure as code – in batch mode, on a budget of about €10 per month (target, not yet
  measured).

## Data sources

| Source | Interface | Content |
|---|---|---|
| WooCommerce | REST API | Orders, order lines, products, categories (customers are derived from the orders' billing data) |
| Google Analytics 4 | GA4 Data API | Daily reports: traffic by channel, events, landing pages, page views, audience, Google Ads costs (imported into GA4) |
| Google Search Console | Search Console API | Search performance per day: queries, pages, impressions, clicks, click-through rate, position |

Search Console was not part of the concept and was added during implementation: it shows which search terms bring
visitors to the shop – something GA4 alone does not cover. It uses the same Google service account as GA4, so no
extra service and no extra cost.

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
        DL[(Data Lake Gen2<br/>JSON files)]
        ADF[Data Factory<br/>pl_daily_load]
        subgraph SQL[Azure SQL Database]
            RAW[raw<br/>tables]
            STG[staging<br/>views]
            MART[mart<br/>star schema]
        end
        AI[Application Insights]
    end

    PBI[Power BI<br/>planned]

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
    MART --> PBI
    FN -. logs .-> AI
```

The original architecture concept from phase 1 is in [docs/architecture.png](docs/architecture.png)
([source](docs/architecture_concept.html)).

## Daily run

1. **03:00 UTC** – the timer starts the Function App (`daily_extract`).
2. **Extract** – the function reads WooCommerce, GA4 and Search Console through their APIs and saves the responses as
   JSON in the data lake (`raw/<source>/<name>_<date>.json`). If a source fails, the run stops and Data Factory is not
   started.
3. **Load** – the function starts the Data Factory pipeline `pl_daily_load`. It runs the pipelines for WooCommerce,
   GA4 and Search Console one after another; each empties its raw tables and reloads the day's files.
4. **Clean** – the staging views (types, empty values, names) are calculated when read; nothing has to be loaded.
5. **Mart** – the stored procedure `mart.usp_load_mart` fully reloads the star schema in one transaction.
   *Currently run by hand; planned as the last step of `pl_daily_load`.*

Details: [docs/daily_run_guide.md](docs/daily_run_guide.md)

## Data model (mart)

Star schema in Azure SQL, stage 1 (sales):

| Table | One row = |
|---|---|
| `dim_date` | one calendar day |
| `dim_category` | one product category (main and subcategory) |
| `dim_product` | one product, with its main category |
| `dim_customer` | one customer, pseudonymized as K00001, K00002 … |
| `fact_orders` | one order |
| `fact_order_items` | one order line |

Every column is described in the data dictionary: [English](docs/data_dictionary.md) ·
[Deutsch](docs/data_dictionary_de.md)

## Design decisions

| Decision | Why |
|---|---|
| **Full refresh instead of incremental** – every run reloads all data | Small data volumes (39 orders, 67 products); simple, and a repeated run gives the same result. With larger volumes, incremental loading would be the next step. |
| **Raw data first as files in the data lake** | Every day is kept as JSON; tables can be rebuilt from the files at any time. |
| **Staging as views, mart as tables** | Cleaning without extra storage; Power BI reads fast, finished tables. |
| **Mart in one transaction** | Power BI never sees a half-loaded table; on an error the previous state stays. |
| **Retries on the first copy step** (2 × after 60 s) | The serverless database pauses when unused to save cost; the first access wakes it up. |
| **No keys in the code** | Function App (to data lake, Key Vault, Data Factory) and Data Factory (to data lake, database) sign in with managed identities; API keys live in Key Vault; the Function App's storage account allows no access keys. |
| **Data minimization** | Payment data, click IDs, street and phone number are dropped at extraction; in the mart, customers appear only as a number, without e-mail, name or address. |
| **Semantic layer: business rules in one place** | All business rules – e.g. what counts as a sale, how revenue is calculated, who is a customer, which main category a product gets – are applied once in the mart load procedure and documented with rule IDs (`BR-…`) in the data dictionary. Power BI and a later AI agent use the same definitions instead of recalculating them per report. A Power BI semantic model (measures) is planned. |

## Technologies

**In use:** Python · Azure Functions (Flex Consumption) · Azure Data Lake Storage Gen2 · Azure Data Factory ·
Azure SQL Database (serverless) · Azure Key Vault · Application Insights (Azure Monitor) · Terraform

**Planned:** Power BI · GitHub Actions (deployment is manual so far)

## Structure

| Folder | Content | Guide |
|---|---|---|
| `function_app/` | Azure Function (Python): timer, extraction per source (`extract/`), start of Data Factory | [function_app_guide.md](docs/function_app_guide.md) |
| `adf/` | Data Factory pipelines, datasets and linked services as JSON (saved from the portal through Git integration) | [pipeline_guide.md](docs/pipeline_guide.md) |
| `sql/` | SQL scripts in run order: schemas (`01`), raw tables (`02`), staging views (`03`), mart tables (`04`), mart load procedure (`05`) | [table_design.md](docs/table_design.md) |
| `infra/` | Terraform: Key Vault and managed identity roles; the other resources are only read so far | [terraform_guide.md](docs/terraform_guide.md) |
| `docs/` | Guides, data dictionary, [project log](docs/project_log.md) | [daily_run_guide.md](docs/daily_run_guide.md) |

Credentials are kept locally in `.env` (not in the repository); `.env.example` is the template.

## Roadmap

- **Phase 1 – Concept:** ✅ done
- **Phase 2 – Implementation:**
  - ✅ Daily load into raw and staging runs automatically in Azure (since 2026-12-06)
  - ✅ Key Vault, managed identity, storage account without access keys, Terraform
  - ✅ Mart stage 1 (sales): tables, load procedure, data dictionary (2026-12-07)
  - ⏳ Mart load procedure as the last step of `pl_daily_load`
  - ⏳ E-mail alert when `pl_daily_load` fails
  - ⏳ Mart stage 2 (costs): purchase prices from WooCommerce, DHL shipping costs from the monthly invoices
  - ⏳ Power BI report
- **After that:**
  - Terraform manages all resources, state in Azure instead of local
  - CI/CD with GitHub Actions
  - Weekly instead of daily run once the trial phase is over
  - Measured monthly cost per service
