# Table Design

Database design of the Azure SQL Database `ecommerce-analytics-db`
(server `sql-luandla-analytics.database.windows.net`).

How the data gets into the `raw` schema is described in [`pipeline_guide.md`](pipeline_guide.md);
all decisions are listed in [`decisions.md`](decisions.md), the day-by-day reasons in [`project_log.md`](project_log.md).

---

## 1. Purpose

The database brings sales, website traffic and Google search together in one model for Power BI.
It should answer questions like these (from the README):

- Which products and categories sell?
- Through which channels do visitors come to the shop?
- Which search terms bring the shop up in Google?

The detailed questions, and the facts and dimensions that answer them, are defined with the mart (section 5).

---

## 2. Layers

The database has three layers, one schema each:

```
raw (tables)  ──►  staging (views)  ──►  mart (tables)  ──►  Power BI
 as delivered       cleaned               dimensions + facts
```

| | **raw** | **staging** | **mart** |
|---|---|---|---|
| **Purpose** | Source data as delivered | Cleaned source data | Model for Power BI (dimensions and facts) |
| **One object per** | source object | raw table (1:1) | business object or process |
| **Naming** | `raw.<source>_<object>` | `staging.<source>_<object>` | `mart.dim_<name>`, `mart.fact_<name>` |
| **Built as** | tables | views | tables |
| **Filled by** | Data Factory Copy activities (full refresh) | – (a view is calculated when it is read) | stored procedures (full refresh), started by Data Factory |
| **Keys** | source ID where one exists | source ID | source ID where one exists, otherwise surrogate keys; dates as `date_key` (INT, `YYYYMMDD`) |
| **Foreign keys** | none | none | yes |
| **SQL file** | `sql/02_create_raw_tables.sql` | `sql/03_create_staging_views.sql` | `sql/04_create_mart_tables.sql`, `sql/05_create_mart_procedures.sql` |

**Load flow:** Python → Data Lake → Data Factory Copy (`raw`) → Data Factory runs the mart procedures
(reading `staging`) → Power BI reads `mart`.

### What happens where

| Layer | Allowed | Not allowed |
|---|---|---|
| **raw** | loading only | any cleaning |
| **staging** | **technical transformations:** convert types (text → number/date), `''` → `NULL`, trim, HTML unescape (`&amp;` → `&`), `product_id = 0` → `NULL`, merge technical duplicates, URL → path, rename columns | joins between sources, business rules |
| **mart** | **business transformations:** derive customers from billing data, map country codes, choose a main category, join sources, surrogate keys, foreign keys | – |

**Test for the boundary:** would two people interpret the rule the same way?
`'19.90'` → `19.90` has only one sensible result → staging.
"Two orders with the same e-mail address belong to the same customer" is a decision → mart.

### Why staging is a view and the mart a table

- **Staging as views** – a thin 1:1 cleaning layer: no extra load step, always current, easy to change while the rules
  are still evolving, fast enough at ≤ ~20k rows per table.
- **Mart as tables** – Power BI reads it, so it should be stable; foreign keys check the model.
- This is the common pattern in SQL warehouses (e.g. dbt's default). Staging can be turned into tables later without
  changing the mart.

---

## 3. Raw layer

12 tables, defined in [`sql/02_create_raw_tables.sql`](../sql/02_create_raw_tables.sql).

Rules: column names follow the source fields; values are stored as delivered (amounts and GA4/GSC dates as text);
no surrogate or foreign keys; `loaded_at` records when a row was loaded.

| Table | Grain (one row = …) | Key | Lake file (container `raw`) | Pipeline |
|---|---|---|---|---|
| `woocommerce_orders` | one order (incl. billing data) | `order_id` | `woocommerce/orders/` | `pl_copy_woocommerce_to_raw` |
| `woocommerce_order_items` | one product line of an order | `item_id` | `woocommerce/orders/` (`line_items`) | `pl_copy_woocommerce_to_raw` |
| `woocommerce_order_meta` | one order × meta key (only the keys kept by `extract/orders.py`: order attribution) | `order_id, meta_key` | `woocommerce/orders/` (`meta_data`) | `pl_copy_woocommerce_to_raw` |
| `woocommerce_products` | one product | `product_id` | `woocommerce/products/` | `pl_copy_woocommerce_to_raw` |
| `woocommerce_categories` | one category (main and subcategories) | `category_id` | `woocommerce/categories/` | `pl_copy_woocommerce_to_raw` |
| `woocommerce_product_categories` | one product × category assignment | `product_id, category_id` | `woocommerce/products/` (`categories`) | `pl_copy_woocommerce_to_raw` |
| `ga4_daily_traffic` | day × channel × source × medium × campaign | all five columns | `ga4/daily_traffic/` | `pl_copy_ga4_to_raw` |
| `ga4_daily_events` | day × event name | `report_date, event_name` | `ga4/daily_events/` | `pl_copy_ga4_to_raw` |
| `ga4_landing_pages` | day × landing page | `report_date, landing_page` | `ga4/landing_pages/` | `pl_copy_ga4_to_raw` |
| `ga4_page_events` | day × page × event name | `report_date, page_path, event_name` | `ga4/page_events/` | `pl_copy_ga4_to_raw` |
| `ga4_audience` | day × device category × country | `report_date, device_category, country` | `ga4/audience/` | `pl_copy_ga4_to_raw` |
| `gsc_search_performance` | day × query × page × country × device × search type | none (see below) | `gsc/search_performance/` | `pl_copy_gsc_to_raw` |
| `gsc_daily_totals` | day × search type (site totals) | `report_date, search_type` | `gsc/daily_totals/` | `pl_copy_gsc_to_raw` |

Special cases:

- **Stored as text, converted in staging:** WooCommerce prices and amounts (`''` for empty values), GA4 `report_date`
  (`20260315`), GSC `report_date` (`2026-03-15`).
- **`gsc_search_performance` has no unique key** – Google delivers some queries in two Unicode forms (`é` as one
  character and as `e` + combining accent), which Data Factory normalizes to the same text. Staging merges these rows
  (section 4).
- **GA4 data is aggregated** (Data API daily reports) – there are no single users, sessions or events.
- **`woocommerce_order_meta` holds selected keys only** – WooCommerce's `meta_data` has 84 keys from many plugins
  (payment tokens, card digits, plugin secrets, fees, shipping dates). `extract/orders.py` keeps only the order
  attribution (`META_KEYS`, 11 keys, without `user_agent`) and cuts the query string (click IDs) from
  `session_entry`. Fees (`_paypal_fee`, …) or shipping dates (`_date_shipped`) can be added later through
  `META_KEYS` without changing the table.

---

## 4. Staging layer

12 views, defined in [`sql/03_create_staging_views.sql`](../sql/03_create_staging_views.sql), built and checked
on 2026-10-04 (`woocommerce_order_meta` on 2026-12-01).

Rules: one view per raw table with the same name in schema `staging`; column names stay as in raw (plus one new
column, `gsc_search_performance.page_path`); `loaded_at` is dropped; views are created with `CREATE OR ALTER VIEW`, so
the file can be run again at any time.

### Cleaning per view

| View | Rows | Cleaning |
|---|---|---|
| `woocommerce_categories` | 30 | `name`: `&amp;` → `&` (the only HTML entity found) and trimmed · `parent_id`: `0` → `NULL` (= main category) · new `category_level`: `main` / `sub` |
| `woocommerce_product_categories` | 175 | none (pass-through, so the mart reads only from staging) |
| `woocommerce_products` | 67 | `price`, `regular_price`, `sale_price`: text → `DECIMAL(10,2)`, `''` → `NULL` · `sku`, `brand`: `''` → `NULL` |
| `woocommerce_orders` | 35 | `customer_id`: `0` → `NULL` (= guest order) · amounts: text → `DECIMAL(10,2)` · billing fields: trimmed, `''` → `NULL` · `billing_email` in lower case |
| `woocommerce_order_items` | 65 | `product_id`: `0` → `NULL` (= product deleted) · `variation_id`: `0` → `NULL` (= no variation) · `sku`: `''` → `NULL` · amounts: text → `DECIMAL(10,2)` · `price`: text → `DECIMAL(18,8)` (up to 7 decimals as delivered) |
| `woocommerce_order_meta` | 24 (raw 200) | pivot: one row per order, one column per key, prefix `_wc_order_attribution_` removed · `''` → `NULL` · `session_count`, `session_pages`: text → `INT` · `session_start_time`: text → `DATETIME2(0)` |
| `ga4_daily_traffic` | 353 | `report_date`: text `YYYYMMDD` → `DATE` |
| `ga4_daily_events` | 1,336 | `report_date` → `DATE` |
| `ga4_landing_pages` | 759 | `report_date` → `DATE` |
| `ga4_page_events` | 4,591 | `report_date` → `DATE` |
| `ga4_audience` | 456 | `report_date` → `DATE` |
| `gsc_search_performance` | 20,358 (raw 20,362) | `report_date`: text `YYYY-MM-DD` → `DATE` · Unicode duplicates merged (see below) · new `page_path` (see below) |

Row counts as of 2026-12-01 for WooCommerce (reloaded) and 2026-10-04 for GA4 and Search Console; every view has the
same number of rows as its raw table, except `gsc_search_performance` (merged duplicates) and
`woocommerce_order_meta` (pivot: 200 raw rows → 24 orders).

### Decisions

- **Empty values:** `''` → `NULL` and `0` as "no ID" → `NULL`, so a missing value is always `NULL` (shown as
  "(Blank)" in Power BI).
- **Amounts are cast with `CAST`, not `TRY_CAST`** – an unexpected value (e.g. `12,50`) stops the view with an error
  instead of silently becoming `NULL`.
- **Values are not rounded** (`ctr`, `position`, `price`) – the mart aggregates them again; rounding is formatting
  and belongs in Power BI.
- **GA4 `(not set)` is kept** – it is GA4's label for "could not be measured", not an empty value; `NULL` would also
  break joins and grouping in the mart. `(direct)` / `(none)` are real values anyway.
- **`gsc_search_performance` – merging duplicates:** `GROUP BY` over all six dimensions (date, query, page, country,
  device, search type) merges the 4 Unicode pairs; the view has a unique key again.
  - `clicks`, `impressions`: `SUM`
  - `ctr`: recalculated as `SUM(clicks) / SUM(impressions)` – CTRs cannot be added or averaged
  - `position`: weighted by impressions, `SUM(position × impressions) / SUM(impressions)` – the average position over
    all impressions, as Google calculates it
  - For a group of one row (all rows except the 4 pairs) the formulas return Google's values unchanged.
- **`gsc_search_performance.page_path`:** `page` (full URL, kept) → path in the same format as GA4: domain removed
  (all URLs start with `https://luandla.de/`), query string cut off (117 rows with `?orderby=…`, WooCommerce's sort
  parameter), trailing `/` removed (the home page stays `/`).
- **`woocommerce_order_meta` – pivot in staging:** raw has one row per order and key, so new keys need no new
  column in raw. Turning the rows into columns has only one sensible result, so it is a technical transformation.
  Orders without attribution (cookies declined, manual orders, orders before the feature) have no row; the mart
  joins with a `LEFT JOIN`. `session_entry` keeps the full URL – the path for joins with GA4/GSC is derived in the
  mart or a later staging step.

---

## 5. Mart layer

*To be designed: business questions, dimensions and facts with grain, keys and relationships.*

### Notes collected so far

**`dim_category`** (from `staging.woocommerce_categories`, checked 2026-10-04):

- The category tree has exactly **two levels** – every subcategory's parent is a main category, so one step up through
  `parent_id` always reaches the main category.
- Flatten the tree with a self-join on `parent_id`: every row carries `main_category_key` / `main_category`; the subcategory name is `category_name` with `category_level = 'sub'` (no separate `subcategory` column, removed 2026-12-18 as a duplicate).
- Products are assigned inconsistently: some only to subcategories, some to main and subcategories, many to several
  trees at once.
- Not every main category is a product type: **Geschenke** (gift ideas), **Neuheiten** (new arrivals) and
  **Uncategorized** (WooCommerce default) are labels. Choosing a product's main category should skip them.

**`dim_product`** (from `staging.woocommerce_products`, checked 2026-12-01 after 12 new products):

- **Variable products** (`type = variable`, 11 of 67) have no `regular_price`, `sale_price`, `sku` or
  `stock_quantity` – WooCommerce keeps these on each variation (e.g. sock size), which is not extracted; `price` on
  the parent is the lowest variation price. Revenue is not affected (order items have their own `price` and
  `variation_id`). Planned: `price` as the "from" price; a variations extract only if a price list, discount or stock
  analysis needs it.
- **Drafts** (`status = draft`, 6 products) are kept with a flag (e.g. `is_published`) – a product that was ordered
  and later set back to draft must still appear in sales.
- New products are assigned to the label categories **Neuheiten** (all 12) and **Geschenke** (11 of 12) as well as a
  product type (`Mode & Textilien`, `Duftkerzen`, `Duftwachs Bar`), so the main-category rule in `dim_category`
  (skip labels) still finds a product type.

**`dim_customer`** (from `staging.woocommerce_orders`, checked 2026-10-04):

- 14 of 17 orders are guest orders (`customer_id` is `NULL` in staging), so `customer_id` cannot be the customer key.
- **One rule for everyone: customer = normalized e-mail** (`billing_email`, lower case and trimmed in staging; never
  empty as of 2026-10-04). Using `customer_id` with an e-mail fallback would count a guest who later opens an account
  as two customers.
- **Key = 1, 2, 3 … by first order** (`ROW_NUMBER()` over the first order date, then order ID; -1 = no e-mail;
  BR-CUS-02, decisions D64 and R05) – easier to read than the e-mail hash used until 2026-12-07. Stable across full
  refreshes because a new customer gets the next number; numbers shift only if an older order is deleted or an
  e-mail changes. The e-mail is used only during the load, so no e-mail address reaches Power BI or GitHub.
- `customer_id` stays as an attribute (has an account: yes/no).

---

## 6. How the sources connect

*To be designed: e.g. product slug ↔ GA4 landing page ↔ GSC page, dates through `dim_date`.*

### Notes collected so far

**GA4 page paths** (`staging.ga4_landing_pages`, checked 2026-10-04): paths are clean – no query strings, no trailing
slash except the home page `/`.

- **Product pages** are `/lifestyle-geschenke-shop/<slug>` – the last part of the path is the WooCommerce `slug`, which
  links GA4 to products.
- **Translated pages** (`/en/…`, `/es/tienda-de-regalos-de-estilo-de-vida/…`) have translated slugs that do not match
  the German `slug`; they need their own mapping or stay unlinked.
- **`/wp-login.php`** (69 sessions) is admin and bot traffic – filter it out in the mart (dropping rows is a business
  rule, not staging).
- Other page types: home page `/`, `/shop`, brand pages `/brand/<brand>`, blog articles (e.g.
  `/reis-wie-in-japan-…`), legal pages (`/impressum`).
- **`(not set)`** (GA4's label for "could not be measured", e.g. a session that started without a page view) is kept
  as a value: 51 landing-page rows, a few sources, mediums and campaigns, 1 country.

**GSC ↔ GA4** (checked 2026-10-04): `staging.gsc_search_performance.page_path` matches
`staging.ga4_landing_pages.landing_page` – for German and translated pages, because both sources use the same
translated paths. Only the link to WooCommerce products (German `slug`) is limited to German pages.
The pages with the most search rows are blog articles (`/reis-wie-in-japan-…`, `/japanischer-donabe-topf-…`), ahead of
product pages.

---

## 7. Known limitations

Checked on 2026-12-01 against the WooCommerce data in staging and live GA4 data (2026-01-01 to 2026-11-30).

**GA4**

- **GA4 is aggregated** – the Data API returns daily totals, so GA4 cannot be joined to single orders or customers.
  The source of a single order comes from WooCommerce order attribution instead (see below).
- **GA4 purchases have no transaction ID or revenue** (`transactions` and `purchaseRevenue` are 0) – revenue comes
  from WooCommerce.
- **GA4 counts fewer purchases than WooCommerce** (25 `purchase` events vs. 28 orders, 2026-01-01 to 2026-11-30;
  10 vs. 17 on 2026-09-25), because visitors who decline cookies or use ad blockers are not tracked. Without a
  transaction ID it cannot be checked whether GA4 counts a purchase twice (e.g. a reloaded thank-you page).
- **No `view_item` events** (and no `view_item_list`) are tracked, so product-level events start with `add_to_cart`.

**Search Console**

- **Search Console hides rare search queries** for privacy – rows grouped by query add up to fewer clicks and
  impressions than the site totals in Search Console (2025-11-30 to 2026-12-17, web: 516 of 1,342 clicks, 19,279 of
  40,550 impressions). Totals therefore come from `gsc_daily_totals` (D130).
- **Search Console delivers some queries twice in different Unicode forms** (see section 3).

**Across sources**

- **Country codes differ between sources** – Search Console `deu` (ISO 3-letter), WooCommerce `DE`, GA4 `Germany`;
  comparing countries needs a mapping. GA4 also offers `countryId` (`DE`) – requesting it in `extract_ga4.py` would
  leave only Search Console to map.

**WooCommerce**

- **Customers have no ID of their own** – 31 of 35 orders are guest orders (33 different e-mail addresses);
  customers are derived from the billing data.
- **Order attribution is incomplete** – 11 of 35 orders have no `_wc_order_attribution_*` fields, so their source
  is unknown. The source is recorded by a WooCommerce script in a cookie and saved with the order; it is missing when
  cookies are declined, an ad blocker or strict browser stops the script, an express payment button skips the
  checkout page, or an order is created by hand. The first order (2025-11) already has attribution, so the feature
  was active from the start. The mart shows these orders as "unknown" instead of dropping them, so channel totals
  still add up to revenue; ROAS from WooCommerce is a **lower bound** (an ad click without consent counts as unknown).
- **Product variations are not extracted** – 11 variable products have no `regular_price`, `sale_price`, `sku` or
  `stock_quantity` on the parent product (see `dim_product`, section 5); order items have their own price.
- **No purchase price** – WooCommerce stores no cost price, so margins cannot be calculated yet; planned: a CSV with
  purchase prices per `product_id` as an additional raw source.
- **Some products have no SKU** (22: 12 simple, 10 variable; every product has a brand) – not needed for the
  analysis, the key is `product_id`.

**Google Ads**

- **Ad cost in GA4 from 2026-11-24** – GA4 was linked to the wrong Ads account before; after the correct link, GA4
  imported 2026-11-24 to 2026-11-30 itself (checked 2026-12-03, matches the Google Ads export to the cent). The CSV in
  `ads-backfill/` is only a reference.
- **Campaign ID on orders only from 2026-12-01** – the Final URL suffix (`utm_campaign={campaignid}`) was set that
  day; earlier ad orders have `utm_campaign = google_cpc` (filled by WooCommerce from the `gclid`) and are mapped by
  hand (order 994525 → campaign `24548357986`).
