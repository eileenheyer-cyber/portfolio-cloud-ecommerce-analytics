# Decisions

All decisions of the project in one place: what was decided, why, and whether it still applies. Collected on
2026-12-17 from [project_log.md](project_log.md) (the day-by-day story behind each decision), the README, and the
guides. Business rules (`BR-…`) are in the private repository; this file only names them.

**How to use**
- A new decision gets the next number and a row in its topic. Write the details of the day in the project log as before.
- A decision is never deleted. When it changes, the old one moves to [Replaced decisions](#replaced-decisions) with the
  number of the new one.
- **Status:** `active` (applies) · `planned` (decided, not done yet) · `replaced by D…` (see the last section).
- **Date** = day in the project log.

**Topics:** [Architecture and tools](#1-architecture-and-tools) · [Azure setup](#2-azure-setup) ·
[Security and privacy](#3-security-and-privacy) · [Loading and scheduling](#4-loading-and-scheduling) ·
[Raw layer](#5-raw-layer) · [Staging layer](#6-staging-layer) · [Mart and data model](#7-mart-and-data-model) ·
[Sales, marketing and costs](#8-sales-marketing-and-costs) · [Shipping (DHL)](#9-shipping-dhl) ·
[Data quality](#10-data-quality) · [Code and operations](#11-code-and-operations) · [Frontend](#12-frontend) ·
[Replaced decisions](#replaced-decisions)

---

## 1. Architecture and tools

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D01 | 2026-09-27 | **Azure services instead of dbt** for loading and transforming | Cloud portfolio project: it should show Azure services; dbt is not one. Rejected: dbt Core (free, tests built in, but runs outside Azure). | active |
| D02 | 2026-10-03 | **Transformations as SQL in Azure SQL, started by Data Factory**, not Mapping Data Flows | The database does the work at almost no cost and the logic stays readable SQL in `sql/`; Data Flows run on Spark (~€10–15/month, minutes of start-up). | active |
| D03 | 2026-12-05 | **Function App extracts, Data Factory loads** | Python is better for calling APIs, Data Factory for loading and ordering database steps. | active |
| D04 | 2026-12-07 | **Data quality checks in SQL, not dbt** | No new tool; stored procedures in the schema `dq`. Downside: tests built by hand. | active |
| D05 | 2026-09-27 | **Raw data first as JSON files in the Data Lake**, then into SQL | Every day is kept and can be reloaded; JSON as the APIs deliver it, readable in the portal. Revisit Parquet if files grow large. | active |
| D06 | 2026-09-25 | **Layers as schemas** (`raw`, `staging`, `mart`, `dq`) instead of name prefixes | Standard pattern, clearer in the database explorer. | active |
| D07 | 2026-10-03 | **Staging as views, mart as tables** | Staging is a thin 1:1 cleaning layer: always current, no extra load step, fast enough at ≤ ~20k rows. The mart is read by the frontend and checked by foreign keys. Can be switched later without changing the mart. | active |
| D08 | 2026-10-03 | **Technical transformations in staging, business rules in the mart** | Test: would two people interpret it the same way? Yes → staging (types, `''` → `NULL`, renames); no → mart (customers, channels, keys). | active |
| D09 | 2026-12-06 | **Terraform for new resources only**; existing ones read with `data` blocks | Started late; older resources can be brought in with `terraform import` later. | active |
| D10 | 2026-12-06 | **Secret values and app settings outside Terraform** | Values in Terraform end up in plain text in the state file; app settings can only be set on resources Terraform manages. | active |

## 2. Azure setup

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D11 | 2026-12-02 | **Own Azure subscription for the business** | The project holds business data and must not depend on a university account that ends with the studies. | active |
| D12 | 2026-12-02 | **Region Sweden Central** | Germany West Central did not allow new SQL servers on this subscription; Sweden Central is still in the EU. | active |
| D13 | 2026-12-02 | **Same resource names in the new subscription where possible** | Keeps docs and code changes small. | active |
| D14 | 2026-09-27 | **Naming convention** (Microsoft Cloud Adoption Framework): `rg-`, `st`, `adf-`, `fn-`, `sql`, `kv-`; in Data Factory `ls_`, `ds_`, `pl_` | One pattern for all resources. | active |
| D15 | 2026-09-27 | **Separate storage account for the Data Lake** | The Function App's own storage account has no hierarchical namespace and stays untouched. | active |
| D16 | 2026-09-27 | **Data Lake: ADLS Gen2, Standard, LRS, Hot** | Cheapest settings that support folders and Entra ID access. | active |
| D17 | 2026-09-27 | **Azure SQL serverless** | Pauses when unused and then costs only storage. Downside: first access after a pause fails (error 40613), so retries are needed. | active |
| D18 | 2026-12-03 | **Database auto-pause at 60 minutes** | The free offer only allows the default delay; 15 minutes would need billing beyond the free amount. | active |
| D144 | 2026-12-27 | **The database stays on Azure SQL, no move to PostgreSQL** | It runs on the free offer, pauses by itself and is fast enough for the small amount of data. A move would mean converting about 3,900 lines of T-SQL (tables, views, load procedure, checks), changing the pipelines and logins, and comparing every figure again, with no gain. Look at it again if the free offer ends or no longer covers the use, or if the project leaves Azure. | active |
| D19 | 2026-12-06 | **Key Vault with RBAC, soft delete 7 days, no purge protection** | Roles instead of access policies; the vault can be deleted for good when the project ends. | active |

## 3. Security and privacy

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D20 | 2026-09-27 | **Managed identities and Entra ID instead of keys and passwords** | No passwords to manage or leak; every access goes through a role assignment. | active |
| D21 | 2026-09-27 | **Data Lake: anonymous access off, storage account keys off** | The lake holds personal data (GDPR); no shared master key without a person attached. | active |
| D22 | 2026-09-27 | **SQL firewall exception "Allow Azure services"** plus one rule for the home IP | Data Factory has no fixed IP. The exception only opens the network; a login and a database user are still needed. In production: private endpoint (extra cost). | active |
| D23 | 2026-12-05 | **Key Vault for the WooCommerce and Google keys**, not plain app settings | Secrets are not stored as plain text in the Function App configuration. | active |
| D24 | 2026-12-17 | **On a new machine, local keys come from Key Vault** | One source for Azure and local runs; no copies of `.env` between machines. | active |
| D25 | 2026-09-27 | **Request only the needed API fields (`_fields`)** | Data minimization; raw means "requested fields, unchanged". Categories file 346 KB → 3 KB. | active |
| D26 | 2026-12-01 | **Order `meta_data` filtered in the extract** (exception to "save the API response unchanged") | The 84 meta keys include payment tokens, card digits and a plugin secret key; only `META_KEYS` are kept. | active |
| D27 | 2026-12-01 | **No `user_agent` and no full `session_entry` with `gclid`** | Personal tracking data the analysis does not need. | active |
| D28 | 2026-12-02 | **Street and `payment_method_title` dropped** | Not needed; `payment_method_title` can contain the PayPal e-mail address. Name, e-mail, postcode, city and country stay (top customers, regions). | active |
| D29 | 2026-12-10 | **DHL invoice PDFs stay on the Mac; only a CSV without personal data goes to the lake** (BR-PRV-01) | Address and IBAN never leave the Mac. | active |
| D30 | 2026-12-01 | **Source data exports are not committed** (`ads-backfill/` in `.gitignore`) | Source data belongs in the lake; the export contains the Google Ads account ID (public repository). | active |
| D31 | 2026-12-07 | **Tenant ID stays in the public repo** (exception to "no account IDs") | Data Factory writes it into its own JSON on every save; it gives no access without a login and a role. Making the repo private would hide the portfolio. | active |
| D32 | 2026-10-03 | **Data Factory connected to GitHub (`/adf`)**; revoke the OAuth app after grading | Pipelines are versioned; the app gets access to all repositories of the account (cannot be limited). | planned (revoke) |

## 4. Loading and scheduling

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D33 | 2026-09-25 | **Every load is a full refresh** (BR-DAT-02): files hold the full history of the source, tables are emptied and refilled | Small volume; source corrections arrive automatically; reruns create no duplicates. Revisit when run time or API limits become noticeable. | active |
| D34 | 2026-12-17 | **DHL load stays a full refresh, not incremental** | Four safeguards prevent loading an invoice twice: the script skips a known invoice number, rebuilds and overwrites the whole CSV, `DELETE` before the raw copy, `TRUNCATE` before the mart. Incremental would remove three of them for 49 rows and a 6-minute run. Revisit only for large tables (orders, GA4). | active |
| D35 | 2026-12-06 | **Only one trigger: the timer in the Function App** (03:00 UTC) | The function starts `pl_daily_load` only after all files exist and never after a failed extract; Data Factory has no schedule of its own. | active |
| D36 | 2026-12-06 | **The function does not wait for the load** | Data Factory reports its own result; the run ID in the function log links both. | active |
| D37 | 2026-12-05 | **Stop the whole run on the first error** | A failed run is visible; a half load is not. | active |
| D38 | 2026-12-06 | **Retry only on the first copy activity** | It wakes the paused database; safe because every copy empties its table first. | active |
| D145 | 2026-12-27 | **Extract every night, load the database once a week (Sunday)**; after a failed load the function tries again every night | Data Factory is almost the whole bill and is charged per run (about €0.36): roughly €1.60 a month instead of €11. Saving the files is free, so no day of stock and prices is lost and any day can be loaded by hand. Downside: the app shows data up to a week old. | active |
| D146 | 2026-12-27 | **The weekly load also adds stock and prices of the days in between** (`extract/stock_history.py` → `raw.woocommerce_stock_history` → `fact_stock_daily`) | With one load a week the database would know only Sundays: a lower price in between would be missing for the 30-day rule on crossed-out prices, and deliveries would show too small. 14 days, so one failed load loses nothing. Known days are never changed; a failed step does not stop the load. Replaces the script run by hand. | active |
| D40 | 2026-10-01 | **One orders file feeds `orders` and `order_items`** (collection reference `line_items`) | Same API data, no need to store it twice. | active |
| D41 | 2026-09-27 | **Generic datasets with parameters** (one JSON, one CSV, one SQL dataset); mapping stored in each Copy activity | Instead of two datasets per table. A ForEach loop over a table list is possible later. | active |

## 5. Raw layer

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D42 | 2026-09-25 | **Raw stores data as delivered** | Raw always shows what the source sent; cleaning happens in staging. | active |
| D43 | 2026-09-30 | **Prices, amounts and report dates stored as text in raw** | WooCommerce sends prices as text and empty prices as `''`, which cannot become `DECIMAL`. Rejected: fault tolerance in the Copy activity (skips rows silently). | active |
| D44 | 2026-09-30 | **All three prices kept** (`price`, `regular_price`, `sale_price`) | Together they show whether and how much a product is discounted. | active |
| D45 | 2026-09-30 | **Product categories as a bridge table** | Many-to-many: one product has several categories. | active |
| D46 | 2026-09-27 | **Categories extracted from their own API endpoint** | Only it has `parent` (hierarchy) and categories without products. | active |
| D47 | 2026-09-25 | **Customers derived from order billing data** | Most orders were guest orders without an account. | active |
| D48 | 2026-09-25 | **GA4 via the Data API** (daily reports), not the BigQuery export | History since January 2026 available at once; the export only collects from the day it is enabled. | active |
| D49 | 2026-12-01 | **Google Ads cost from the GA4 Data API** | No new credentials, same pipeline. The Google Ads API only if more detail is needed. | active |
| D50 | 2026-12-03 | **Google Ads: own raw table `google_ads_daily`, campaign level only** | Different grain; Performance Max has no ad groups or keywords; "ads" alone would be ambiguous. | active |
| D51 | 2026-12-01 | **One generic key–value table `raw.woocommerce_order_meta`** | New meta keys need no new raw column; the pivot happens in staging. | active |
| D52 | 2026-10-03 | **No unique key on the Search Console raw table** | Google sends some queries twice in different Unicode forms; both rows are real source data. Staging merges them. | active |
| D53 | 2026-10-01 | **Long GA4 texts cut in Python** | Data Factory would fail on too-long values. | active |
| D54 | 2026-09-25 | **All keys `BIGINT`**, as in the source systems | Consistent with the sources. | active |
| D55 | 2026-12-01 | **No language field** | `de` on all orders that have one; an A/B test later needs its own stored variant. | active |

## 6. Staging layer

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D56 | 2026-10-04 | **A missing value is always `NULL`**: `''` → `NULL`, `0` as "no ID" → `NULL` | One meaning for "missing"; shown as "(Blank)" in the frontend. | active |
| D57 | 2026-10-04 | **`CAST`, not `TRY_CAST`** | An unexpected format fails loudly instead of silently becoming `NULL`. | active |
| D58 | 2026-10-04 | **Values not rounded in staging** (and Google Ads cost not rounded per day) | The mart aggregates again; rounding is formatting. | active |
| D59 | 2026-10-04 | **GA4 `(not set)` kept** | GA4's label for "could not be measured"; `NULL` would break joins and grouping. | active |
| D60 | 2026-10-04 | **Search Console duplicates merged with `GROUP BY`**: clicks and impressions summed, CTR recalculated, position weighted by impressions | CTRs cannot be added or averaged; this is how Google calculates the average position. | active |
| D61 | 2026-10-04 | **`page_path` derived from the Search Console URL** in GA4 format | Lets Search Console and GA4 pages be joined. | active |
| D62 | 2026-10-04 | **Customer = normalized e-mail** (trimmed, lower case), not `customer_id` | Most orders are guest orders; a guest who later opens an account would count twice. | active |
| D63 | 2026-12-12 | **UTM values trimmed, non-breaking spaces included** | One newsletter name ended with a non-breaking space. | active |

## 7. Mart and data model

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D64 | 2026-12-07 | **Customer key = 1, 2, 3 … by first order** (BR-CUS-02) | Easier to read than a hash; the e-mail is used only during the load and never reaches the frontend. | active |
| D65 | 2026-12-07 | **Fact tables keep all order statuses** with an `is_sale` flag | Cancellation rates stay possible; every measure filters on `is_sale = 1`. | active |
| D66 | 2026-12-11 | **Dimensions hold filter attributes only** | Prices, stock and order counts change over time and are measures from the facts. | active |
| D67 | 2026-12-12 | **No fact column that other columns give exactly** | Price per piece and revenue before discount are measures. Exceptions: `gross_margin`, `shop_paid_shipping_net` (NULL when the cost is missing). | active |
| D68 | 2026-12-12 | **`total_users` not in the mart** | Cannot be added up across days. | active |
| D69 | 2026-12-07 | **Main category = most assignments** (BR-CAT-03); labels skipped, tie → lowest ID | Products are assigned inconsistently; the rule gives the same result on every full refresh. | active |
| D70 | 2026-12-11 | **`main_category` as a column in `dim_product`; `dim_category` not linked** | All facts are at product level and every product has one main category, so the column gives the same numbers with one table and one relationship less (star schema). Alternative checked: `category_key` in `dim_product` → `dim_category` (snowflake); valid, but no gain today. **Switch when** there are facts per category (e.g. sales targets) or reports need subcategories (then a rule is needed for products with several). Confirmed 2026-12-19 while building the Power BI model. | active |
| D71 | 2026-12-09 | **Variations are a lookup only** (no `dim_variation`) | The mart procedure reads their cost from staging; no variation level in the frontend. | active |
| D72 | 2026-12-08 | **Channel names = GA4 names** (BR-MKT-07) | Orders and sessions comparable per channel without joining facts. | active |
| D73 | 2026-12-11 | **`email_campaign` instead of `utm_campaign`** | For paid search the column only repeated `campaign_key`; the newsletter name is the only new information. | active |
| D74 | 2026-12-11 | **Naming:** columns lower snake_case English; codes and shop names as the source sends them; labels in German like the shop; GA4 channels in English | Readable model; matches what users see in the shop. | active |
| D118 | 2026-12-17 | **One refund fact `fact_refunds`, one row per refund part** (`product`, `shipping`, `other`); no refund header table, no stored margin column. Staging turns WooCommerce's negative refund values positive | A header table repeated the lines (most refunds have one line); shipping and amounts without a line become own rows, so nothing is lost. Gross margin is calculated (net sales − net COGS), not stored. Every row has refund date and order date, for the accounting view and the order view. | active |
| D123 | 2026-12-18 | **Campaign run time = days with impressions** (`dim_campaign.first_active_date`, `last_active_date`, `active_days`, `inactive_days`, `campaign_status`) | GA4's Google Ads report has no campaign settings (start, end, budget); the actual delivery is better for before/during/after comparisons anyway. Gaps show as `inactive_days`; `campaign_status` running/ended from the last impression (2 days GA4 delay). The reasons for gaps (outage, pause) are not in the data and stay out of the model: they go into a separate business log later. | active |
| D125 | 2026-12-18 | **Facts carry their own dimension keys, never a fact-to-fact link**: `fact_refunds` keeps the order's `order_date_key`, `customer_key`, `channel_key`, `product_key` and the flags its measures filter on (`is_revenue_deduction`, `is_return`); `order_status` and `is_vat_corrected` removed | A link `fact_refunds` → `fact_orders` on `order_id` would make a fact act as a dimension: two-way filters, ambiguous paths, wrong totals in Power BI. Order details without a dimension are read in `fact_orders` (SQL: join on `order_id`). | active |
| D129 | 2026-12-19 | **`fact_order_items` carries `channel_key` and `campaign_key`** of its order (extends D125) | Product sales per channel and campaign were not possible in Power BI: the keys were only in `fact_orders`. A link between the two facts is ruled out by D125. Same values as in `fact_orders`. | active |
| D130 | 2026-12-19 | **`fact_search_daily` from a second Search Console extract (`gsc_daily_totals`, dimension date only)**, one row per day and search type; `weighted_position` stored for averages | Google leaves out rare queries once the report is split by query: `gsc_search_performance` holds less than half of the web clicks and impressions. Search type stays in the key because image (position 43) and web (10) cannot be mixed. Queries and pages stay in staging until a report needs them. | active |
| D131 | 2026-12-19 | **Operating costs from the accounting register** (`fact_operating_costs`, one row per document and month): only checked invoices; yearly subscriptions spread over 12 months, packaging counted in the month of purchase; goods, DHL, ads and payment fees left out | The register already holds every invoice, so no second cost list. One month with a yearly invoice would look unusually bad. The left-out costs are in the mart already and would count twice. An empty cost list warns but does not stop the mart. | active |
| D132 | 2026-12-19 | **`fact_landing_page_daily`: GA4 visits and WooCommerce sales per day and landing page in one table**; orders without a saved first page count as `(not set)`; login and unknown pages flagged with `is_shop_page` = 0 instead of deleted | One table answers which pages bring visits and which bring sales. Nothing is dropped, so the totals match staging and `fact_orders`. Order numbers in `/checkout/order-pay/…` are cut off, so it is one page. | active |
| D133 | 2026-12-25 | **Funnel as `fact_funnel_daily` (day × channel × step) with `dim_funnel_step`, from 2026-01-26**: steps 1–3 = GA4 sessions with `session_start`, `add_to_cart`, `begin_checkout`; step 4 = valid orders from WooCommerce (D110, D111). GA4 report G1 also split by channel | Sessions, not event counts: one visitor can fire `begin_checkout` several times, so only sessions give a funnel that goes down. One row per step lets Power BI draw the funnel directly. Before 2026-01-26 the cart and checkout events were not tracked. Channel because orders and sessions already share `dim_channel` | active |
| D134 | 2026-12-25 | **Email funnel as `fact_email_campaigns` (one row per newsletter), MailPoet totals from an own read-only WordPress endpoint**: sent, tracked, opened, clicked from `/wp-json/wc-luandla/v1/email-stats` (WPCode snippet, code in `wordpress/`) → `extract/mailpoet.py` in the daily run → `raw/email/email_campaigns.csv`; visits from GA4 (Email channel), orders from `fact_orders.email_campaign`; matched on the `utm_campaign` slug | First version the same day: totals typed into a CSV by hand, because the endpoint means PHP on the live shop and reading MailPoet's internal tables. Changed: no monthly manual work. Free MailPoet has no statistics API. Limits of the risk: read-only, WooCommerce API key required, totals only, no subscriber data (BR-PRV-01); rates use `tracked` (recipients sent with tracking), not `sent`: MailPoet can measure only a part of them; newsletters without a slug are loaded as `mailpoet-<id>` (most of them at the start), without visits and orders; a failed extract does not stop the daily run and the last good file stays. Clicks, not opens, are the main email step (Apple Mail opens every mail) | active |
| D135 | 2026-12-25 | **`fact_email_campaigns` keeps only newsletters with a `utm_campaign` slug**; newsletters without one (`mailpoet-<id>`) stay in `raw.email_campaigns` | Without a slug no visits or orders can be matched, so the row shows only MailPoet totals and makes the funnel look broken. Raw keeps all, so the rule can be changed without a new extract. | active |
| D141 | 2026-12-25 | **Stock history as `fact_stock_daily` (day × product: stock, cost, price), the only mart table that keeps its history**; filled for simple products from 2026-12-02 with `scripts/stock_history.py` | Raw only holds the latest product file. `usp_load_mart` replaces the current day only and script 04 never drops the table. Reorder rule: stock lasts less than 30 days (assumed delivery time) at the pace of the last 90 days, returns deducted, Christmas goods left out; a forecast makes no sense with so few orders. Purchase orders come later. | active |
| D142 | 2026-12-25 | **Stock per variant: `variation_key` in `fact_stock_daily`, `fact_order_items` and `fact_refunds`** (0 = no variant); no own dimension, the variant name stands in `fact_stock_daily` | A reorder is decided per size or colour. Variants that share one stock number in WooCommerce (Räucherkegel, spoon) are one row, so nothing counts twice. History starts on 2026-12-25: older files have no variant stock, and the app does not show that first day as a delivery. | active |

## 8. Sales, marketing and costs

Full wording in the business rules (`BR-…`, private repository).

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D110 | 2026-12-17 | **Valid order = `completed`, `processing`, `on-hold`, `refunded` or `cancelled`**; the status is taken exactly as WooCommerce shows it. `failed` and `pending` are not orders | Base for the order count and for cancellation and return rates (BI proposal). | active |
| D111 | 2026-12-17 | **GA4 for marketing and customer behaviour; orders, purchases and revenue from WooCommerce. GA4 data is only added, never reduced** | One source per number. GA4 sees only visitors who accept cookies and has no revenue. GA4 extract gets sessions per funnel step and users per period ([kpi_list.md](kpi_list.md), section 10). | active |
| D112 | 2026-12-17 | **Product views left out for now** – no `view_item`, no product conversion rate | Not tracked in the shop; tracking would only give data from that day on. | active |
| D113 | 2026-12-17 | **Refunds are extracted from WooCommerce and deducted in the period they are recorded** (amount, date, order; refunded items where WooCommerce has them) | Needed for net sales revenue, refund amount and refund rate (BI proposal); today a refunded order is only excluded by status, on its order date. | active |
| D114 | 2026-12-17 | **No delivery rate or delivery time** | DHL invoices have no delivery data; DHL tracking would need the tracking numbers, which are not stored (BR-PRV-01). With few parcels a month a lost parcel is noticed anyway. | active |
| D115 | 2026-12-17 | **No "qualified visit rate"** | Not defined in the BI proposal; the engagement rate (GA4 engaged sessions) measures the same. | active |
| D116 | 2026-12-17 | **A return is a WooCommerce refund on a shipped order** (BR-ORD-09) | WooCommerce has no return record; the refunds extract (D113) gives amounts, dates and refunded lines. | active |
| D117 | 2026-12-17 | **Revenue from `completed`, `processing`, `on-hold` and `refunded` orders, refunds deducted on their date** (BR-ORD-02, BR-ORD-05); status as WooCommerce shows it at the last load | Revenue less refunds in the period recorded (BI proposal). A cancellation changes the order month (no cancellation date in WooCommerce); a refund changes the refund month. | active |
| D119 | 2026-12-17 | **A refund reverses the cost of the returned goods** (BR-CST-16): refunded units × cost per unit of the order line, deducted from COGS in the refund period | Standard retail accounting (sales returns reduce sales, returned goods back to stock reduce COGS); a full return then has no margin left. Limit: a goodwill refund or a damaged return also reverses the cost. | active |
| D120 | 2026-12-17 | **Refunded orders count as shipped** (`is_shipped`, BR-ORD-09): their refunds are returns | WooCommerce keeps no shipping date on refunded orders. Limit: an order refunded before shipping would count as a return. | active |
| D122 | 2026-12-17 | **Accounting terms** in docs, KPIs and reports: gross sales, sales returns, net sales, COGS, cost of returned goods, net COGS, gross margin (German: Umsatzerlöse, Erlösschmälerungen, Nettoumsatzerlöse, Wareneinsatz, Rohertrag); all amounts net of VAT | Readers recognise the profit-and-loss structure; no home-made terms. "Gross sales" means before returns, not incl. VAT. | active |
| D75 | 2026-12-07 | **Revenue = net, without shipping, after discounts; order date = when placed** | The basis for margin and ROAS. | active |
| D77 | 2026-12-08 | **ROAS counts all paid, non-reversed orders** (BR-MKT-08) | Ad decisions need numbers within days. Downside: ROAS can drop later after a refund. | active |
| D78 | 2026-12-01 | **ROAS from WooCommerce revenue, joined on the campaign ID** | GA4 purchases have no revenue; campaign names change, IDs do not. | active |
| D80 | 2026-12-08 | **VAT-free orders were a system mistake**, corrected at 19 % (BR-ORD-07) | New cases show up as the warning `vat_free_order`. | active |
| D81 | 2026-12-09 | **Purchase price = WooCommerce COGS, net** (BR-CST-01); variations and sets have their own cost | One source for costs. | active |
| D82 | 2026-12-09 | **No estimated costs** (BR-CST-02/06): a line without a cost has no margin | All costs are entered in WooCommerce before the data is used. | active |
| D83 | 2026-12-09 | **Past orders use today's cost** (BR-CST-03) | There is no price history; `cogs_value` wins once orders carry it. | active |
| D84 | 2026-12-09 | **Negative and low margins are allowed**; no "cost higher than price" check | Clearance items, sales and old pricing mistakes are real. | active |
| D85 | 2026-12-10 | **Payment fee = fee stored on the order**, no VAT, kept on refunds, no estimate (BR-CST-13) | Only stored values. | active |
| D86 | 2026-12-10 | **No purchase VAT in the pipeline** (BR-CST-14 dropped) | The analysis uses net costs; VAT is for accounting. | active |

## 9. Shipping (DHL)

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D87 | 2026-12-10 | **Monthly shipping summary, not a cost per order** | Nothing estimated; a month without invoice shows no cost. A cost per order can be added later. | active |
| D88 | 2026-12-12 | **Shipping is a service, not a source of profit** (BR-CST-08): the table shows who paid the DHL cost | Orders above a limit ship free. | active |
| D89 | 2026-12-10 | **All DHL costs are shipping cost, return labels included** (BR-CST-12) | Returns are not matched to orders. | active |
| D90 | 2026-12-10 | **Month of a cost = drop-off date** (BR-CST-09); flat fee → invoice date | Parcels and orders line up by month. | active |
| D91 | 2026-12-11 | **Orders by order month, not completed month** | The completion date was set by hand until 2026-12-08 (about 22 days later). | active |
| D92 | 2026-12-11 | **One row per parcel** (BR-CST-05); late charges own rows; parcels, flat fees and late charges in one table (`is_parcel`) | Invoice prices are per parcel, so splitting is exact; one CSV, one copy step. | active |
| D93 | 2026-12-11 | **Only 6 columns in `raw.dhl_parcels`** | The rest is derivable or not needed. | active |
| D94 | 2026-12-10 | **VAT with 4 decimals, rounded to cents only in sums** (BR-CST-15) | DHL rounds once per invoice; rounding each line gave a few cents too much. | active |
| D95 | 2026-12-17 | **No check for one parcel billed on two invoice numbers**; a corrected invoice replaces the original PDF | Not seen so far, small amounts, every invoice filed by hand. Add a "more parcels than orders" warning only if volume grows a lot. | active |
| D96 | 2026-12-10 | **Switch to e-invoices (XRechnung/ZUGFeRD) when DHL sends them** | Structured data instead of PDF text. | planned (2027) |
| D121 | 2026-12-17 | **Shipped orders in the shipping summary = `completed` + `refunded`** (was: completed only) | Consistent with D120: a refunded order was shipped, so its DHL parcel has an order. | active |

## 10. Data quality

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D97 | 2026-12-07 | **Checks are a gate before the mart**: raw errors stop the run | Broken raw data never overwrites a correct mart. Downside: on a false alarm the mart stays one day old. | active |
| D98 | 2026-12-07 | **Thresholds:** row count drop > 10 % and table older than 30 h = error; GA4 > 3 days, GSC > 5 days behind = warning; 1 cent tolerance on totals, 5 cents per order | GA4 is always 2 days behind; WooCommerce rounds tax per line. | active |
| D99 | 2026-12-07 | **No duplicate or NULL checks where primary keys already enforce them** | The database already guarantees it. | active |
| D100 | 2026-12-10 | **Parcels vs. orders warns only on fewer parcels, and only for the latest invoiced month** (BR-CST-11) | Older months have known gaps. | active |

## 11. Code and operations

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D101 | 2026-12-05 | **Function code in `function_app/`**, not copies | Azure uploads only this folder; one place, nothing gets out of sync. | active |
| D102 | 2026-12-05 | **Logging instead of print; Azure SDK at `WARNING`** | Lines appear immediately with a level; 29 lines per run instead of about 750 (Application Insights is billed by volume). | active |
| D103 | 2026-12-05 | **`pandas` removed** from the extract | Only used for `print(head())`. | active |
| D104 | 2026-12-06 | **Role Data Factory Contributor** for the Function App, scoped to the factory | No built-in role can only start runs. | active |
| D105 | 2026-12-06 | **Storage Blob Data Owner** for the Function App on its storage | The runtime needs blob leases (timer lock); Contributor is not enough. | active |
| D106 | 2026-12-08 | **Storage health warning after a cold start is not watched** | Appears once while the managed identity starts; storage works right after. | active |
| D107 | 2026-12-06 | **`daily_run_guide.md` separate from `pipeline_guide.md`** | One explains how it runs, the other how it was built. | active |

## 12. Frontend

| ID | Date | Decision | Why | Status |
|---|---|---|---|---|
| D109 | 2026-12-12 | **Agents read only, see no personal data, and only suggest** ([agent_platform_plan.md](agent_platform_plan.md)) | Own database user that can only read the mart; a person decides. The only exception is their own insights table (D128). | planned |
| D126 | 2026-12-18 | **Hosting: Azure Container Apps**; the app is built as a Docker image from the start; login with Microsoft; managed identity to the mart (no password). Optional public demo on Streamlit Community Cloud with sample data only | Scales to zero: about 0–5 EUR/month for a few visits a week (App Service B1 about 12–13 EUR, always on). Stays inside Azure (Key Vault, firewall, read-only access). Streamlit Community Cloud would need a wide-open database firewall and keep the password outside Azure. Cost: 20–30 s start after a pause. | planned |
| D128 | 2026-12-18 | **Power BI and the agents are connected through the database**: shared KPI views; agents save insights in a table of their own schema `agent`, which Power BI shows; links in both directions | Same numbers in both tools, no extra licence. `mart` stays read-only for the app. Embedding the report in Streamlit stays possible later (Power BI Pro, about 14 USD per viewer and month). Downside: new insights appear only after a Power BI refresh. | changed by D137: insights in the schema `agent` stay planned, shown in the app instead of Power BI |
| D136 | 2026-12-25 | **App layout: one page per agent (Analytics, Price, Marketing, Trend) plus Home and business log; the Analytics agent opens on the four dashboards with a question bar** ([app/README.md](../app/README.md)) | Figures and questions in one place; the agent knows the selected dashboard and filters and uses the same KPI functions, so both show the same numbers. Price agent covers prices only; assortment questions go to the Analytics agent. | active, Claude API not connected yet |
| D137 | 2026-12-25 | **Streamlit is the only frontend: dashboards, agents and business log in one app**; it replaces the Power BI report ([app/README.md](../app/README.md)) | Power BI was used to test the design. The four pages are rebuilt in Streamlit with the same figures; one tool, one place for the formulas, and the questions stand next to the charts. Downside: design changes need code. | active |
| D138 | 2026-12-25 | **Test orders of the shop owner are left out in staging** (view `staging.test_orders`: 994963, 994964, 994966, 994995) | One list for orders, lines and refunds, so all mart tables, checks and the app agree; raw stays complete. They raised order count, return rate and repeat purchase rate. | active (deployed 2026-12-25) |
| D139 | 2026-12-25 | **Payment fees count only for orders with revenue** (`is_sale`, refunded orders included) | Fees stored on failed, pending and cancelled orders were never charged. The Power BI report counted them. | active |
| D143 | 2026-12-26 | **New agents are developed in a private repository**; the public app loads them through `private/pages.json` | The agents contain business rules of the shop. The public repository shows the pipeline, the data model and the dashboards. | active |
| D147 | 2026-12-30 | **Look of the app: soft light grey with white rounded cards, cobalt blue as the main colour, menu at the top** (`app/ui.py`) | The owner was not happy with the green look, above all the colours; chosen from a mockup. Colour rules: blue = focus, orange = second colour, red = losses only. | active |
| D148 | 2026-12-30 | **The app starts from a copy of the mart on the Mac** (`app/data.py`); it asks the database again only after the Sunday load or on request | The data changes once a week (D145), but every start woke the database and counted against its monthly free amount. The copy stays outside the repository. Downside: a correction in the database shows only after *Load new data*. | active |

---

## Replaced decisions

Kept so the project log still makes sense.

| ID | Date | Decision | Replaced by | Why it changed |
|---|---|---|---|---|
| R01 | 2026-09-25 | Cleaning and `dim_`/`fact_` tables built with dbt | D01, D02 (2026-09-27, 2026-10-03) | Azure services instead of dbt. |
| R02 | 2026-09-25 | Database auto-pause 15 minutes (to save student credit) | D18 (2026-12-03) | The free offer allows only 60 minutes. |
| R03 | 2026-09-27 | Data Lake and database in Germany West Central; lake `stecommercelake26` | D12 (2026-12-02) | New subscription; no new SQL servers in Germany West Central. Lake now `stluandlalake`. |
| R04 | 2026-09-27 | WooCommerce loaded every 2 weeks | D35, D39 (2026-12-05/06) | One daily run for all sources; weekly after the free trial. |
| R05 | 2026-10-04 | Customer key = hash of the e-mail | D64 (2026-12-07) | Numbers are easier to read. |
| R06 | 2026-12-01 | Google Ads cost for 24–30 Nov from the backfill CSV | D50 (2026-12-03) | GA4 imported those days by itself, matching the CSV to the cent. |
| R07 | 2026-12-07 | Purchase price fallback of 50 % of the price, flagged as estimated | D82 (2026-12-09) | No estimated costs; all costs are entered in WooCommerce. |
| R08 | 2026-12-07 | DHL cost = monthly average per parcel; flat fee as overhead | D87, D92 (2026-12-10/11) | Exact cost per parcel from the invoice lines; monthly summary. |
| R09 | 2026-12-10 | Shipping table shows a "shipping result" | D88 (2026-12-12) | Shipping is a service: the table shows who paid. |
| R10 | 2026-12-08 | Free returns cost shipping (open) | D89 (2026-12-10) | Decided: return labels are shipping cost. |
| R11 | 2026-12-08 | Revenue counts `completed` orders only (D76, BR-ORD-02) | D117 (2026-12-17) | Revenue less refunds in the period recorded (BI proposal) needs refunded orders in the revenue and refunds as their own records. |
| R12 | 2026-12-07 | Full refunds excluded by status; partial refunds added when the first one occurs (D79) | D113, D118 (2026-12-17) | Refunds are extracted and deducted in the refund period as their own records. |
| R13 | 2026-12-12 | Streamlit as the main frontend, Power BI optional later (D108) | D127 (2026-12-18) | The dashboard should be designed without code; a Windows PC for Power BI Desktop is available. Streamlit stays for the agents. |
| R14 | 2026-12-18 | Power BI for the dashboard pages, Streamlit for agents, insights and business log (D127) | D137 (2026-12-25) | Power BI was the design test; the finished design now runs in Streamlit next to the agents. |
| R15 | 2026-12-05 | Daily during the free trial, weekly afterwards with a timer on Mondays (D39) | D145 (2026-12-27) | The timer stays daily, only the load is weekly: the daily files keep the stock and price history, and a failed load is repeated. |
| R16 | 2026-12-25 | Light "fresh" look of the app in green, white cards on light green grey (D140) | D147 (2026-12-30) | The owner was not happy with the general design, above all the colours. |
