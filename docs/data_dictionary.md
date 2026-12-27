# Data Dictionary – Raw, Mart and Data Quality

🇩🇪 [Deutsche Version](data_dictionary_de.md)

Describes every table and column in the `mart` schema (star schema for the Streamlit app, stage 1c: sales, refunds, channels, web traffic, ad cost; shipping cost) and in the `dq`
schema (results of the data quality checks, [below](#schema-dq--data-quality)). First, a short overview of the raw
tables ([source overview](#raw-layer--source-overview)).

- **Loading:** every table is fully reloaded once a week (Sunday, D145) by `mart.usp_load_mart` (full refresh) from the staging views. Only `fact_stock_daily` keeps its history (D141).
- **Key -1:** "unknown" (e.g. a deleted product, an order without an e-mail). This way every fact row finds a partner
  in the dimension.
- **Amounts:** in EUR. "Net" = without VAT. Amounts and order numbers in the examples are invented.
- **Rule:** points to the business rule (`BR-…`) the column follows.
- **Names and values:** column names in lower case English `snake_case` (`net_revenue`). Codes stay as the source
  delivers them (`completed`, `organic`); labels for readers are written normally (PayPal, Organic Search); names from
  the shop (products, brands, categories) are never changed.
- **No personal data:** no e-mail addresses, names or addresses in the mart.
- **Language of labels:** German, like the shop – product and category names, month and day names, the unknown
  members (`Ohne Kategorie`, `Gelöschtes Produkt`, `Keine Kampagne`) and the payment method `Karte`. Exception: GA4
  channel names stay English (Organic Search, Unassigned), the industry standard used in GA4 itself. Brand names
  (PayPal, Klarna, Apple Pay) are not translated.

---

## Raw layer – source overview

The raw tables hold the data as the sources deliver it (columns commented in `sql/02_create_raw_tables.sql`). With every
load each table is emptied and reloaded from the latest file (full refresh); the staging views
(`sql/03_create_staging_views.sql`) clean them. This overview says where each table comes from and what to know about
it – the columns themselves are described for the mart only. Rows: as of 2026-12-11.

| Raw table | Source → file in the lake (`raw/…`) | One row = | Key | Rows | Things to know |
|---|---|---|---|---|---|
| **WooCommerce** (REST API, Function App) | | | | | |
| woocommerce_orders | `woocommerce/orders_<date>.json` | one order, any status | order_id | 42 | **Personal data** (billing name, e-mail, city, postcode) – only in raw and staging, not in the mart (BR-PRV-01). Amounts as text, `''` instead of empty |
| woocommerce_order_items | same file | one product line of an order | item_id | 74 | Amounts as text; purchase price (`cogs_value`) empty on older orders |
| woocommerce_order_meta | same file | one meta entry of an order (key + value) | order_id, meta_key | 281 | Selected keys only: order attribution and payment fees; staging turns them into one row per order. Orders without attribution have no rows (→ Unassigned) |
| woocommerce_products | `woocommerce/products_<date>.json` | one product, drafts included | product_id | 67 | Names with HTML codes (`&amp;`); prices as text; purchase price 0 = not filled in |
| woocommerce_product_categories | same file | one assignment product → category | product_id, category_id | 175 | A product can be in several categories |
| woocommerce_variations | `woocommerce/variations_<date>.json` | one variation of a variable product | variation_id | 26 | Own price and purchase price per variation |
| woocommerce_refunds | `woocommerce/refunds/refunds_<date>.json` | one refund (full or partial) | refund_id | 3 | Amount positive, shipping and cost negative (staging makes all positive); no reason text, no refunding user (data minimization) |
| woocommerce_refund_items | same file | one refunded product line | refund_item_id | 4 | Quantities and amounts negative; `order_item_id` links to the refunded order line |
| woocommerce_stock_history | `woocommerce/stock_history/stock_history.json` | one product or variant on one of the last 14 days | stock_date, product_id, variation_id | 798 | Built by `extract/stock_history.py` from the daily product files (D146); always the same file name |
| woocommerce_categories | `woocommerce/categories_<date>.json` | one category (main and sub) | category_id | 30 | Names with HTML codes; includes the labels Geschenke, Neuheiten, Uncategorized |
| **GA4** (Data API, Function App) | | | | | |
| ga4_daily_traffic | `ga4/daily_traffic_<date>.json` | one day per channel, source, medium, campaign | report_date + 4 columns | 503 | Date as text (`20261211`); GA4 is always about 2 days behind |
| ga4_daily_events | `ga4/daily_events_<date>.json` | one day per event | report_date, event_name | 1,761 | as above |
| ga4_landing_pages | `ga4/landing_pages_<date>.json` | one day per landing page | report_date, landing_page | 1,062 | as above |
| ga4_page_events | `ga4/page_events_<date>.json` | one day per page and event | report_date, page_path, event_name | 6,941 | Paths with and without a trailing slash; staging merges them |
| ga4_audience | `ga4/audience_<date>.json` | one day per device and country | report_date, device_category, country | 592 | as above |
| ga4_google_ads_daily | `ga4/google_ads_daily_<date>.json` | one day per Google Ads campaign | report_date, campaign_id | 15 | Imported from Google Ads into GA4 (link); cost with 6 decimals; campaign ID as text |
| ga4_funnel_sessions | `ga4/funnel_sessions_<date>.json` | one day per channel and funnel event (`session_start`, `add_to_cart`, `begin_checkout`) | report_date, session_default_channel_group, event_name | – | `sessions` counts each session once per event, however often it fired (D111); event counts kept for comparison |
| **Search Console** (API, Function App) | | | | | |
| gsc_search_performance | `gsc/search_performance_<date>.json` | one day per query, page, country, device, search type | none | 23,226 | Some queries come twice in different Unicode forms → no key possible, staging merges them. Full URLs, staging turns them into paths. A few days delay |
| gsc_daily_totals | `gsc/daily_totals_<date>.json` | one day per search type | report_date, search_type | 1,532 | Site totals with **all** searches. `gsc_search_performance` leaves out rare queries (more than half of the web clicks), so use it for queries and pages, never for totals |
| **DHL** (invoice PDFs, by hand) | | | | | |
| dhl_parcels | PDFs on the Mac → `scripts/dhl_invoices.py` → `dhl/dhl_parcels.csv` (always the same file, monthly) | one parcel, monthly flat fee or late charge | none | 41 | Already cleaned by the script; no personal data; `is_parcel` 0 = flat fee or late charge |
| **Operating costs** (accounting register, by hand) | | | | | |
| operating_costs | Register on the Mac → `scripts/operating_costs.py` → `costs/operating_costs.csv` (always the same file) | one checked cost invoice or one cost without invoice | document_id | – | Software, packaging, equipment, other. Without goods, DHL, ads and payment fees (already in the mart). May be empty |
| **Newsletters** (MailPoet statistics, own endpoint) | | | | | |
| email_campaigns | own read-only WordPress endpoint (`wordpress/email_stats_endpoint.php`) → `function_app/extract/mailpoet.py` → `email/email_campaigns.csv` (always the same file) | one newsletter with its totals (sent, tracked, opened, clicked) | campaign | – | Key = `utm_campaign` slug of the newsletter links, `mailpoet-<id>` without a slug. Totals only, no subscriber data (BR-PRV-01, D134). May be empty |

---

## mart.dim_date

One row = one calendar day, from 2025-01-01 to the end of next year.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Date as a number YYYYMMDD – the key for all date fields in the facts | 20251218 | – |
| date | DATE | Date | 2025-12-18 | – |
| year | SMALLINT | Year | 2025 | – |
| quarter | TINYINT | Quarter (1–4) | 4 | – |
| month | TINYINT | Month (1–12) | 12 | – |
| month_name | NVARCHAR(20) | Month name, German | Dezember | – |
| year_month | CHAR(7) | Year and month (sorts correctly as text) | 2025-12 | – |
| iso_week | TINYINT | Calendar week according to ISO 8601 | 51 | – |
| day_of_week | TINYINT | Weekday, 1 = Monday … 7 = Sunday | 4 | – |
| day_name | NVARCHAR(20) | Weekday, German | Donnerstag | – |
| is_weekend | BIT | 1 = Saturday or Sunday | 0 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | 2026-12-07 20:30 | – |

---

## mart.dim_channel

One row = one marketing channel. Named like GA4's default channel groups, so orders (WooCommerce) and visits (GA4)
can be compared per channel. A fixed list of 10 rows, created by the load procedure.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| channel_key | INT | Fixed number; -1 = Unassigned | 2 | BR-MKT-07 |
| channel | NVARCHAR(50) | Channel name as in GA4 (see below) | Organic Search | BR-MKT-07 |
| is_paid | BIT | 1 = paid advertising | 0 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

**The channels**

| Key | Channel | Meaning | Example | Orders | Visits |
|---|---|---|---|---|---|
| -1 | Unassigned | **Source unknown**: WooCommerce or GA4 did not record where the customer came from (e.g. cookies declined). Not a real channel. | – | ✓ | ✓ |
| 1 | Direct | Typed the address, bookmark, or link without a source | luandla.de typed in | ✓ | ✓ |
| 2 | Organic Search | Unpaid result in a search engine | Google search | ✓ | ✓ |
| 3 | Paid Search | Paid search ad | Google Ads search campaign | ✓ | ✓ |
| 4 | Email | Link in an email | MailPoet newsletter | ✓ | ✓ |
| 5 | Referral | Link on another website (not search, social, ad or email) | Blog post, gift guide, partner shop | ✓ | ✓ |
| 6 | Organic Social | Unpaid post on a social network | Instagram, Pinterest | – | ✓ |
| 7 | Cross-network | Google Ads campaign across several networks (Performance Max) | PMax campaign | – | ✓ |
| 8 | Organic Shopping | Free product listing in Google Shopping | Google Shopping tab | – | ✓ |
| 9 | AI Assistant | Link from an AI chat | ChatGPT, Perplexity | – | ✓ |

**How an order gets its channel** (from WooCommerce order attribution): `typein` → Direct · `organic` → Organic
Search · utm_medium `cpc`/`ppc` → Paid Search · utm_medium `email` → Email · `referral` → Referral · no attribution
or anything else → Unassigned.

**Limits**
- **Orders reach only 6 of the 10 channels.** An order from Instagram, Google Shopping or an AI chat lands in
  Unassigned, while GA4 counts the visit correctly.
- **Cross-network orders** carry no campaign ID and land in another channel (see ROAS under `fact_ad_spend_daily`).
- **Unassigned orders** have no attribution at all and cannot be fixed afterwards.

---

## mart.dim_campaign

One row = one Google Ads campaign. Source: `staging.ga4_google_ads_daily`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| campaign_key | BIGINT | Campaign ID from Google Ads; -1 = no campaign | 12345678901 | BR-MKT-04 |
| campaign_name | NVARCHAR(255) | Campaign name from Google Ads | PMax Weihnachten DE 11/2026 | – |
| first_active_date | DATE | First day with ad impressions (actual run time, not the planned start); NULL = never delivered | 2026-11-24 | D123 |
| last_active_date | DATE | Last day with ad impressions so far | 2026-12-15 | D123 |
| active_days | INT | Days with impressions; pauses are not counted | 21 | D123 |
| inactive_days | INT | Days without impressions between the first and last active day (pause, outage); the reason is not in the data | 1 | D123 |
| campaign_status | NVARCHAR(20) | `running` = last impression at most 2 days ago (GA4 delay), `ended`, `never delivered`; `n/a` for -1. Set at each load | ended | D123 |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

---

## mart.dim_category

One row = one product category. The two-level category tree is flattened: every row carries its main category; a subcategory's own name is in `category_name` (level `sub`).
Product types only: the labels Geschenke (with its 7 subcategories), Neuheiten and Uncategorized are not loaded
(BR-CAT-02). 21 rows: 7 main and 13 subcategories plus -1. Source: `staging.woocommerce_categories`.
**Not linked to the sales tables:** products carry their main category as a column (`dim_product.main_category`); this table
is kept for future facts at category level (e.g. targets or category page views per category).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| category_key | BIGINT | WooCommerce category ID; -1 = no category | 106 | – |
| category_name | NVARCHAR(255) | Category name | Tischelampen | – |
| category_level | NVARCHAR(10) | Level: `main` = main category, `sub` = subcategory | sub | BR-CAT-01 |
| main_category_key | BIGINT | ID of the main category (its own ID for a main category) | 74 | BR-CAT-01 |
| main_category | NVARCHAR(255) | Name of the main category | Leuchten | BR-CAT-01 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.dim_product

One row = one WooCommerce product, drafts included. Source: `staging.woocommerce_products`. Only attributes for
analysis: prices and stock are not here because they only show today's state (the prices paid are in
`fact_order_items`). The main category is a column (star schema), not a link to `dim_category`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| product_key | BIGINT | WooCommerce product ID; -1 = deleted product | 987658 | BR-PRD-01, BR-PRD-04 |
| product_name | NVARCHAR(255) | Short name for reports: shop name up to the first " – " (without scent description and brand); if two products would get the same name, both keep the full name without the brand | Duftwachs 10 Su | BR-PRD-05 |
| brand | NVARCHAR(100) | Brand; empty only on the deleted product | Eleven People | – |
| main_category | NVARCHAR(255) | Main category: the one with the most assignments, labels skipped, lowest ID on a tie; Ohne Kategorie = none | Raumdüfte | BR-CAT-03 |
| is_in_shop | BIT | 1 = published, customers can see and buy it; 0 = draft or deleted. Today's state, used as a filter (e.g. "products in the shop without sales") | 1 | BR-PRD-02 |
| created_date | DATE | Day the product was created in WooCommerce (can be before it went live) | 2025-11-25 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.dim_customer

One row = one customer. A customer is one billing e-mail address; the e-mail itself is not in the mart.
Source: `staging.woocommerce_orders`. Only attributes for filtering and grouping: number of purchases and last purchase
are calculated in the app (from `fact_orders`), because they depend on the period looked at.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| customer_key | INT | Customer number as a number, assigned by first order (1 = oldest customer); -1 = unknown. Used for joins. | 4 | BR-CUS-01, BR-CUS-02 |
| has_account | BIT | 1 = has a shop account, 0 = guest orders only | 0 | BR-CUS-03 |
| country | CHAR(2) | Billing country of the latest order (ISO code) | DE | BR-PRV-01 |
| first_purchase_date | DATE | Day of the first purchase (completed order), basis for cohorts; empty = never bought | 2025-12-19 | BR-ORD-02 |
| is_repeat_customer | BIT | 1 = more than one purchase (today's state) | 1 | – |
| acquisition_channel | NVARCHAR(50) | Channel of the first sale (name from `dim_channel`); empty = never bought | Unassigned | BR-MKT-07 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_orders

One row = one order, **in any status**. Three flags select the orders a measure needs: `is_sale` (revenue),
`is_valid_order` (order counts, cancellation and return rates) and `is_shipped` (shipping, returns). Refunds are
deducted separately ([fact_refunds](#martfact_refunds)); a refunded order keeps its revenue in its order month. Sources: `staging.woocommerce_orders`, `staging.woocommerce_order_meta`; the line amounts come from
`mart.fact_order_items`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| order_id | BIGINT | WooCommerce order number | 100001 | – |
| order_date_key | INT | Order date = when the order was placed (refers to `dim_date`) | 20251219 | BR-ORD-06 |
| completed_date_key | INT | Date completed = shipping day since 2026-12-08 (before: set by hand, on average 22 days later); empty = not completed | 20260105 | BR-ORD-02 |
| customer_key | INT | Customer (refers to `dim_customer`); -1 = unknown | 4 | BR-CUS-01 |
| channel_key | INT | Channel (refers to `dim_channel`); -1 = Unassigned | 2 | BR-MKT-07 |
| campaign_key | BIGINT | Google Ads campaign (refers to `dim_campaign`): campaign ID from `utm_campaign` (since 2026-12-01), one earlier order mapped by hand; -1 = no campaign | 12345678901 | BR-MKT-04 |
| status | NVARCHAR(50) | WooCommerce status: `completed`, `processing`, `refunded`, … | completed | – |
| is_sale | BIT | 1 = order with revenue: status `completed`, `processing`, `on-hold` or `refunded` | 1 | BR-ORD-02 |
| is_valid_order | BIT | 1 = counts as an order: `is_sale` or `cancelled` (not `failed`, `pending`) | 1 | BR-ORD-02, D110 |
| is_shipped | BIT | 1 = shipped: `completed` or `refunded` (WooCommerce keeps no shipping date on refunded orders) | 1 | BR-ORD-09 |
| customer_order_number | INT | Which purchase of the customer this is (1 = first purchase); empty if not a sale | 1 | – |
| utm_source | NVARCHAR(255) | UTM source | mailpoet | – |
| email_campaign | NVARCHAR(255) | Newsletter name from `utm_campaign`, only for the Email channel; other channels NULL (the Google Ads campaign is in `campaign_key`) | Willkommen bei Luandla – hier ist dein Geschenk | – |
| device_type | NVARCHAR(50) | Device: Desktop, Mobile, Tablet | Mobile | – |
| payment_method | NVARCHAR(100) | Payment method, readable: PayPal, Karte, Klarna, Apple Pay; a new plugin code stays as it is and the check `unmapped_payment_method` warns | PayPal | BR-ORD-08 |
| item_count | INT | Number of lines in the order | 2 | – |
| quantity | INT | Number of items (pieces) | 3 | – |
| net_revenue | DECIMAL(10,2) | **Net revenue**: without VAT, without shipping, after discount (sum of the lines) | 100.00 | BR-ORD-03 |
| discount_net | DECIMAL(10,2) | Discount, net (sum of the lines). Coupon discounts only, spread over the lines by WooCommerce in proportion to their price; reduced sale prices are not included (the price itself is lower) | 10.00 | BR-ORD-03 |
| shipping_charged | DECIMAL(10,2) | Shipping paid by the customer, net – **not** the DHL cost | 5.00 | BR-ORD-03 |
| tax_total | DECIMAL(10,2) | VAT of the order (goods and shipping) | 19.95 | – |
| order_total | DECIMAL(10,2) | Amount paid, gross = net_revenue + shipping_charged + tax_total | 124.95 | – |
| is_vat_corrected | BIT | 1 = booked without VAT by mistake in WooCommerce; net and VAT amounts recalculated (gross ÷ 1.19) | 0 | BR-ORD-07 |
| payment_fee | DECIMAL(10,2) | Fee of the payment provider (PayPal, Stripe, WooPayments) as stored on the order, no VAT; kept on refunds; NULL = not stored | 4.00 | BR-CST-13 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_order_items

One row = one product line of an order, **in any status** (`is_sale` as in `fact_orders`).
Source: `staging.woocommerce_order_items`; purchase price from `staging.woocommerce_variations` or `staging.woocommerce_products` (lookup only, no dimension of its own).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| item_id | BIGINT | WooCommerce line item ID | 728 | – |
| order_id | BIGINT | Order (refers to `fact_orders`) | 100001 | – |
| order_date_key | INT | Order date (refers to `dim_date`) | 20251218 | BR-ORD-06 |
| customer_key | INT | Customer (refers to `dim_customer`) | 3 | BR-CUS-01 |
| product_key | BIGINT | Product (refers to `dim_product`); -1 = product was deleted, the line still counts towards revenue | 987666 | BR-PRD-04 |
| variation_key | BIGINT | Variant (e.g. size); 0 = no variant | 993964 | D142 |
| channel_key | INT | Channel of the order (refers to `dim_channel`), same value as in `fact_orders` | 3 | BR-MKT-07 |
| campaign_key | BIGINT | Google Ads campaign of the order (refers to `dim_campaign`), same value as in `fact_orders`; -1 = no campaign | 12345678901 | BR-MKT-04 |
| is_sale | BIT | as in `fact_orders` | 1 | BR-ORD-02 |
| is_shipped | BIT | as in `fact_orders` | 1 | BR-ORD-09 |
| quantity | INT | Number of pieces | 1 | – |
| discount_net | DECIMAL(10,2) | Discount, net; net_revenue + discount_net = revenue before discount. Coupon discounts only, spread over the lines by WooCommerce in proportion to their price; reduced sale prices are not included (the price itself is lower) | 10.00 | BR-ORD-03 |
| net_revenue | DECIMAL(10,2) | **Net revenue** after discount | 100.00 | BR-ORD-03 |
| tax | DECIMAL(10,2) | VAT of the line | 19.00 | – |
| is_vat_corrected | BIT | as in `fact_orders` | 0 | BR-ORD-07 |
| cogs_net | DECIMAL(10,2) | Purchase cost, net = cost per unit (variation, otherwise product, from WooCommerce) × quantity; empty = no cost entered or product deleted | 60.00 | BR-CST-01, BR-CST-02, BR-CST-03 |
| gross_margin | DECIMAL(10,2) | Gross margin, net = net_revenue − cogs_net; empty when the cost is missing | 40.00 | BR-CST-06 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_refunds

One row = one **part of a refund**: a refunded product line (`product`), the refunded shipping (`shipping`) or an
amount on no line (`other`). A refund with two products has two rows. Sources: `staging.woocommerce_refunds`,
`staging.woocommerce_refund_items`; keys and flags from the order, cost from `mart.fact_order_items`.

**Why the order's keys are copied:** refunds need their own links to the dimensions (date, customer, channel,
product), so one slicer filters sales and sales returns at the same time. Linking `fact_refunds` → `fact_orders` on
`order_id` would be a fact-to-fact relationship (D125). Plain order details without a dimension (status, VAT
correction) stay in `fact_orders` only.

All amounts are net of VAT; "gross sales" means before returns, not incl. VAT.

| Accounting line | Calculation in the mart |
|---|---|
| Gross sales | `net_revenue` of `fact_order_items` with `is_sale = 1`, by order date |
| − Sales returns and allowances | `net_refund` of `fact_refunds` with `is_revenue_deduction = 1` and `line_type <> 'shipping'`, by refund date (shipping is not revenue) |
| **= Net sales** | |
| Cost of goods sold (COGS) | `cogs_net` of `fact_order_items` with `is_sale = 1` |
| − Cost of returned goods (back to stock) | `cogs_net` of the same `fact_refunds` rows |
| **= Net COGS** | |
| **Gross margin** | net sales − net COGS (no margin column is stored) |

- **Returns:** rows with `is_return = 1`; number of refunds = `COUNT(DISTINCT refund_id)`, orders with a return =
  `COUNT(DISTINCT order_id)`, returned units = `SUM(quantity)`.
- **Two views:** by `refund_date_key` (period of the return, as in accounting) or by `order_date_key` (how good the
  orders of a month were).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| refund_id | BIGINT | WooCommerce refund ID | 200001 | – |
| line_type | NVARCHAR(10) | `product`, `shipping` or `other` (amount on no line, net estimated with the order's net share; check `unallocated_refund`) | product | BR-ORD-05 |
| refund_item_id | BIGINT | WooCommerce refund line ID; 0 = shipping or other | 917 | – |
| order_id | BIGINT | Refunded order (refers to `fact_orders`) | 100002 | – |
| item_id | BIGINT | Refunded order line (refers to `fact_order_items`); empty = shipping or other | 898 | – |
| refund_date_key | INT | Date of the refund = the month it is deducted (refers to `dim_date`) | 20261124 | BR-ORD-05 |
| order_date_key | INT | Date the order was placed (refers to `dim_date`) | 20261117 | BR-ORD-06 |
| customer_key | INT | Customer of the order (refers to `dim_customer`) | 26 | BR-CUS-01 |
| channel_key | INT | Channel of the order (refers to `dim_channel`) | 1 | BR-MKT-07 |
| product_key | BIGINT | Product (refers to `dim_product`); -1 = deleted product, shipping or other | 987683 | BR-PRD-04 |
| variation_key | BIGINT | Variant (e.g. size); 0 = no variant | 993964 | D142 |
| refund_type | NVARCHAR(20) | `full` or `partial` (as WooCommerce stores it) | full | – |
| is_revenue_deduction | BIT | 1 = the order has revenue (`is_sale`), so the refund is deducted; 0 = e.g. cancelled order, nothing to deduct | 1 | BR-ORD-05 |
| is_return | BIT | 1 = the order was shipped (`completed` or `refunded`), so the refund is a return | 1 | BR-ORD-09 |
| is_payment_refunded | BIT | 1 = paid back through the payment provider, 0 = refunded by hand | 0 | – |
| quantity | INT | Returned units; 0 for shipping and other | 3 | BR-ORD-09 |
| net_refund | DECIMAL(10,2) | Refunded amount, net (positive) | 100.00 | BR-ORD-05 |
| tax | DECIMAL(10,2) | VAT on the refunded amount; net_refund + tax = amount paid back | 19.00 | – |
| cogs_net | DECIMAL(10,2) | Cost of returned goods (back to stock), net = refunded units × cost per unit of the order line; empty = shipping, other or no cost known | 60.00 | BR-CST-03 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_web_daily

One row = one day per channel (GA4 sessions). Source: `staging.ga4_daily_traffic`, summed from
day × channel × source × medium × campaign to day × channel. For the conversion rate: sum orders from `fact_orders` and
sessions from here **separately** per day and channel, then divide – never join the two facts directly.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day (refers to `dim_date`) | 20261206 | – |
| channel_key | INT | GA4 channel group (refers to `dim_channel`); unknown name → -1 | 7 | BR-MKT-07 |
| sessions | INT | Sessions (visits) | 15 | – |
| engaged_sessions | INT | Sessions with interaction (≥ 10 s, ≥ 2 pages or an event) | 14 | – |
| new_users | INT | First-time visitors | 13 | – |
| page_views | INT | Page views | 35 | – |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

**Note:** orders without a source land on *Unassigned* in the shop, but GA4 often counts the same sessions as Direct
or Organic Search. The overall conversion rate is reliable, per channel it is only approximate.

---

## mart.fact_ad_spend_daily

One row = one day per Google Ads campaign. Source: `staging.ga4_google_ads_daily`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day (refers to `dim_date`) | 20261206 | – |
| campaign_key | BIGINT | Campaign (refers to `dim_campaign`) | 12345678901 | – |
| ad_cost | DECIMAL(18,6) | Ad cost in EUR, all decimals as delivered | 5.000000 | BR-MKT-03 |
| ad_clicks | INT | Clicks on the ad | 23 | – |
| ad_impressions | INT | How often the ad was shown | 1015 | – |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

**ROAS** = net revenue of orders with this `campaign_key` (from `fact_orders`) ÷ sum of `ad_cost`. A lower bound:
orders via *Cross-network* without a campaign ID are missing.

---

## mart.fact_search_daily

One row = one day per Google search type: clicks and impressions in the unpaid Google results (Search Console). Source:
`staging.gsc_daily_totals`. Days without impressions have no row. No link to `dim_channel`: the numbers are searches,
not sessions or orders.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day (refers to `dim_date`) | 20261206 | – |
| search_type | NVARCHAR(20) | Google search type: `web`, `image` (also `video`, `news` if they ever have impressions) | web | – |
| clicks | INT | Clicks from Google search to the shop | 4 | – |
| impressions | INT | How often the shop appeared in the results | 120 | – |
| avg_position | FLOAT | Average position of this day, 1 = top; never sum or average it | 10.2 | – |
| weighted_position | FLOAT | avg_position × impressions, only for calculating the average over several days | 1224.0 | – |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

**Average position of a period** = sum of `weighted_position` ÷ sum of `impressions`. **Search CTR** = sum of `clicks` ÷
sum of `impressions`. Filter on one `search_type`: web is at about position 10, image at about 43, so a mix says nothing.

---

## mart.fact_landing_page_daily

One row = one day per landing page (first page of a visit): visits from GA4, sales from WooCommerce. Sources:
`staging.ga4_landing_pages` and the first page saved with each order (`session_entry`), both as the same path.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day of the visit or of the order (refers to `dim_date`) | 20261206 | – |
| landing_page | NVARCHAR(400) | Path without domain, query string and trailing slash; `(not set)` = unknown | /brand/example | – |
| is_shop_page | BIT | 0 = WordPress login or unknown page; filter on 1 when comparing pages | 1 | – |
| sessions | INT | Visits that started on this page (GA4) | 12 | – |
| engaged_sessions | INT | Of these, engaged visits (GA4) | 11 | – |
| sales_orders | INT | Sales whose visit started on this page | 1 | BR-ORD-02 |
| net_revenue | DECIMAL(10,2) | Net sales of these orders, before sales returns | 100.00 | BR-ORD-02 |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

**Conversion per page** = sum of `sales_orders` ÷ sum of `sessions`, from 2026-01-08 (first day with GA4 data). It is only a
guide: GA4 counts only visitors who accepted cookies, and sales per page are few. Orders without a saved first page are
in `(not set)`, so totals over all pages match `fact_orders`.

---

## mart.dim_funnel_step

One row = one step of the purchase funnel. Fixed values, set in `mart.usp_load_mart` (D111, D133).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| funnel_step_key | INT | Fixed number = order of the steps; sort the funnel by this | 2 | – |
| funnel_step | NVARCHAR(50) | Label: Visit, Add to cart, Checkout started, Order | Add to cart | – |
| source | NVARCHAR(50) | What is counted: `GA4 sessions` or `WooCommerce orders` | GA4 sessions | D111 |
| ga4_event_name | NVARCHAR(100) | GA4 event behind the step; NULL for the order step | add_to_cart | – |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

---

## mart.fact_funnel_daily

One row = one day per channel and funnel step. Sources: `staging.ga4_funnel_sessions` (steps 1–3: sessions in which the
event happened at least once) and `fact_orders` (step 4: valid orders by order date, D110). Starts on **2026-01-26**, the
first day `add_to_cart` and `begin_checkout` were tracked (D133).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day of the session or of the order (refers to `dim_date`) | 20261206 | – |
| channel_key | INT | GA4 channel group or order attribution (refers to `dim_channel`); unknown → -1 | 2 | BR-MKT-07 |
| funnel_step_key | INT | Funnel step (refers to `dim_funnel_step`) | 3 | – |
| step_count | INT | Sessions with the step (GA4) or valid orders (WooCommerce) | 4 | D110, D111 |
| loaded_at | DATETIME2 | Load time (UTC) | | – |

**Funnel chart:** `dim_funnel_step[funnel_step]` as the category, sorted by `funnel_step_key`, and the sum of
`step_count` as the value. Steps 1–3 are sessions, step 4 is orders: GA4 counts only visitors who accepted cookies,
WooCommerce counts every order, so the last step is too high compared with the others, and on single days or channels
orders can exceed checkout sessions. Use it for trends over time (D111).

---

## mart.fact_shipping_monthly

One row = one month: DHL cost compared with the shipping paid by customers. Sources: `staging.dhl_parcels` (DHL
invoices, one row per parcel, flat fee or late charge) and `mart.fact_orders`. Nothing is estimated; there is no cost
per order yet (BR-CST-08).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| month_key | INT | First day of the month (refers to `dim_date`) | 20261101 | – |
| parcels | INT | DHL parcels by drop-off month, return labels included | 9 | BR-CST-09, BR-CST-12 |
| dhl_cost_net | DECIMAL(10,2) | All DHL costs of the month, net: parcels with surcharges, monthly flat fee, late charges; empty = no invoice yet | 50.00 | BR-CST-07, BR-CST-09, BR-CST-10 |
| dhl_vat | DECIMAL(10,2) | VAT on the DHL costs, sum rounded to cents | 9.50 | BR-CST-15 |
| shipped_orders | INT | Shipped orders (`is_shipped = 1`: completed or refunded) by order month | 9 | BR-CST-08, BR-ORD-09 |
| customer_paid_shipping_net | DECIMAL(10,2) | Shipping paid by customers, net (sum of `shipping_charged`) | 20.00 | BR-CST-08 |
| shop_paid_shipping_net | DECIMAL(10,2) | Part of the DHL cost paid by the shop (free shipping, flat fee, return labels) = dhl_cost_net − customer_paid_shipping_net; empty = no invoice yet | 30.00 | BR-CST-08 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

The sum of `dhl_vat` can differ by one cent from the VAT on the invoices, because every month is rounded on its own.

---

## mart.dim_cost_category

One row = one category of operating costs.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| cost_category_key | INT | Fixed number; -1 = unknown | 1 | – |
| cost_category | NVARCHAR(50) | Label for reports: Software, Verpackung, Ausstattung, Sonstiges | Software | – |
| source_category | NVARCHAR(20) | Name in staging | software | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_operating_costs

One row = one cost document per month it covers. A yearly subscription has 12 rows, everything else one row in the
invoice month (packaging: month of purchase). Source: `staging.operating_costs`. Months in the future can have rows
(rest of a subscription).

**Not in here, because the mart already has them:** goods (`cogs_net`), DHL (`fact_shipping_monthly`), ads
(`fact_ad_spend_daily`), payment fees (`fact_orders.payment_fee`).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| document_id | NVARCHAR(20) | Document in the accounting register; `MANUAL-…` = cost without invoice | LU-2025-000001 | – |
| month_key | INT | First day of the month the cost counts for (refers to `dim_date`) | 20251201 | BR-CST-18 |
| cost_category_key | INT | Category (refers to `dim_cost_category`) | 1 | – |
| supplier | NVARCHAR(100) | Supplier | – | – |
| invoice_date_key | INT | Invoice date (no relationship, for reference) | 20251202 | – |
| spread_months | INT | Number of months the cost is spread over | 12 | BR-CST-18 |
| net_cost | DECIMAL(10,2) | Share of this month in EUR, net; the last month takes the rounding difference | 10.00 | BR-CST-18 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_email_campaigns

One row = one newsletter with its email funnel: sent → opened → clicked (MailPoet) → visits (GA4) → orders
(WooCommerce). Matched on the `utm_campaign` slug of the newsletter links (D134). A newsletter that has visits or orders
but is not in the MailPoet CSV yet still gets a row, with `sent`, `tracked`, `opened`, `clicked` empty (warning
`email_campaign_not_in_csv`).

**Read with care:** only `tracked` recipients can be measured, so open and click rate = `opened` or `clicked` ÷ `tracked`
(empty if `tracked` is 0), and with few tracked recipients the rates mean nothing. Newsletters
without a slug (`mailpoet-<id>`) are left out of this table and stay in `raw.email_campaigns` only, because no visits or orders
can be matched to them (D135). Give every newsletter a `utm_campaign` slug, or it will not appear here. `opened` is too high (Apple Mail opens every mail by itself), so `clicked` is the reliable email
step. `sessions` counts only visitors who accepted cookies, so it can be lower than `clicked`. Orders count every order,
consent or not (as in `fact_funnel_daily`).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| campaign | NVARCHAR(255) | `utm_campaign` slug of the newsletter, lower case; newsletters without a slug are left out | letzte-chance-weihnachten | D134, D135 |
| send_date_key | INT | Send date (refers to `dim_date`); empty = not in the MailPoet CSV | 20261220 | – |
| sent | INT | Recipients (MailPoet); empty = no MailPoet totals | 1204 | – |
| tracked | INT | Recipients whose email was sent with tracking (MailPoet); base for the rates | 950 | D134 |
| opened | INT | Unique opens (MailPoet), too high because of Apple Mail | 480 | – |
| clicked | INT | Unique clicks (MailPoet) | 31 | – |
| sessions | INT | GA4 sessions in the Email channel with this campaign name | 24 | – |
| valid_orders | INT | Orders that count (`is_valid_order`) with this `email_campaign` | 3 | D110 |
| sales_orders | INT | Orders with revenue (`is_sale`) | 3 | BR-ORD-02 |
| net_revenue | DECIMAL(10,2) | Net revenue of these sales in EUR, before sales returns | 100.00 | BR-ORD-03 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_stock_daily

One row = one product or variant in the shop on one day (D141, D142). **The only mart table that keeps its history:** each
load replaces the current day only. Starts on 2026-12-02; 2026-12-03 and 2026-12-04 are missing (no product file).
Variants (sock size, pot colour) are recorded since 2026-12-25; variants that share one stock number are one row
(`variation_key` 0).
The load runs once a week; it adds the days in between from the daily files in the lake (`raw.woocommerce_stock_history`, D146).

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| date_key | INT | Day of the product file (refers to `dim_date`) | 20261225 | D141 |
| product_key | BIGINT | Product (refers to `dim_product`) | 987682 | – |
| variation_key | BIGINT | WooCommerce variation ID; 0 = no variant | 993964 | D142 |
| variant | NVARCHAR(100) | Name of the variant; empty = no variant | 36-40 | D142 |
| stock_quantity | INT | Units in stock; empty = stock not managed in WooCommerce | 2 | – |
| unit_cost | DECIMAL(12,4) | Purchase price per unit on that day, net; empty = not filled in | 20.0000 | BR-CST-01 |
| price | DECIMAL(10,2) | Selling price of the day incl. VAT (sale price if on sale) | 39.00 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

**Read with care:** more units than the day before = delivery, return or manual correction; the table cannot tell them apart.

---

## Relationships

| From (many) | To (one) |
|---|---|
| fact_orders.order_date_key | dim_date.date_key |
| fact_orders.customer_key | dim_customer.customer_key |
| fact_orders.channel_key | dim_channel.channel_key |
| fact_orders.campaign_key | dim_campaign.campaign_key |
| fact_order_items.order_date_key | dim_date.date_key |
| fact_order_items.customer_key | dim_customer.customer_key |
| fact_order_items.product_key | dim_product.product_key |
| fact_order_items.channel_key | dim_channel.channel_key |
| fact_order_items.campaign_key | dim_campaign.campaign_key |
| fact_refunds.refund_date_key | dim_date.date_key (active) |
| fact_refunds.order_date_key | dim_date.date_key (inactive, for the order view) |
| fact_refunds.customer_key | dim_customer.customer_key |
| fact_refunds.channel_key | dim_channel.channel_key |
| fact_refunds.product_key | dim_product.product_key |
| fact_web_daily.date_key | dim_date.date_key |
| fact_web_daily.channel_key | dim_channel.channel_key |
| fact_ad_spend_daily.date_key | dim_date.date_key |
| fact_ad_spend_daily.campaign_key | dim_campaign.campaign_key |
| fact_search_daily.date_key | dim_date.date_key |
| fact_landing_page_daily.date_key | dim_date.date_key |
| fact_funnel_daily.date_key | dim_date.date_key |
| fact_funnel_daily.channel_key | dim_channel.channel_key |
| fact_funnel_daily.funnel_step_key | dim_funnel_step.funnel_step_key |
| fact_shipping_monthly.month_key | dim_date.date_key |
| fact_operating_costs.month_key | dim_date.date_key |
| fact_operating_costs.cost_category_key | dim_cost_category.cost_category_key |
| fact_email_campaigns.send_date_key | dim_date.date_key |
| fact_stock_daily.date_key | dim_date.date_key |
| fact_stock_daily.product_key | dim_product.product_key |

---

## Schema dq – Data quality

With every load `dq.usp_run_checks` checks the data twice: after the raw tables are loaded (`stage = raw`, before the
mart load) and after the mart load (`stage = mart`). If an `error`-level check fails, the Data Factory pipeline
stops; after `check_raw` the mart is then not reloaded and keeps the previous day's state.
Script: `sql/06_create_quality_checks.sql`.

### dq.check_results

One row = one check in one run (57 raw and 42 mart per night).

| Column | Type | Description | Example |
|---|---|---|---|
| result_id | BIGINT | Sequential number | 1 |
| run_id | NVARCHAR(100) | Data Factory run ID – links the result to the run in *Monitor* | 8ef2ace2-… |
| stage | NVARCHAR(10) | `raw` = after the raw load, `mart` = after the mart load | raw |
| check_name | NVARCHAR(100) | Name of the check (see below) | row_count_drop |
| object_name | NVARCHAR(200) | Table, view or column checked | raw.woocommerce_orders |
| severity | NVARCHAR(10) | Severity on failure: `error` (pipeline stops) or `warning` (recorded only) | error |
| status | NVARCHAR(10) | Result: `ok`, `warning` or `error` | ok |
| actual_value | DECIMAL(18,2) | Measured value | 0.00 |
| threshold | DECIMAL(18,2) | Limit | 10.00 |
| details | NVARCHAR(400) | Explanation in words | % fewer rows than last run (39 -> 40) |
| checked_at | DATETIME2 | When the check ran (UTC) | 2026-12-08 18:52 |

### dq.row_count_history

One row = the row count of one raw table in one run. The basis for the comparison with the next run.

| Column | Type | Description | Example |
|---|---|---|---|
| history_id | BIGINT | Sequential number | 1 |
| run_id | NVARCHAR(100) | Data Factory run ID | 8ef2ace2-… |
| object_name | NVARCHAR(200) | Raw table | raw.woocommerce_orders |
| row_count | INT | Number of rows | 40 |
| last_loaded_at | DATETIME2 | Newest `loaded_at` of the table (UTC) | 2026-12-08 18:47 |
| counted_at | DATETIME2 | When the rows were counted (UTC) | 2026-12-08 18:52 |

### Checks

| check_name | Stage | Checks | Severity | Threshold |
|---|---|---|---|---|
| empty_table | raw | Raw table is not empty | error | ≥ 1 row |
| table_freshness | raw | Raw table was loaded recently | error | ≤ 30 hours |
| row_count_drop | raw | Row count has not dropped sharply since the last run | error | ≤ 10 % fewer |
| source_freshness | raw | Newest day in GA4 and Search Console | warning | GA4 ≤ 3 days, GSC ≤ 5 days |
| duplicate_keys | raw | No duplicate keys in `staging.gsc_search_performance` (the only source without a primary key) | error | 0 |
| order_count | mart | Number of orders: staging = mart | error | 0 difference |
| order_total | mart | Total amount paid: staging = mart | error | ≤ 0.01 EUR |
| net_revenue | mart | Sum of the lines: staging = mart (VAT-corrected lines: net + VAT) | error | ≤ 0.01 EUR |
| refund_count | mart | Number of refunds: staging = mart (a refund whose order is missing would drop out) | error | 0 difference |
| refund_total | mart | Total amount paid back: staging = mart (net + tax) | error | ≤ 0.01 EUR |
| unallocated_refund | mart | Refund parts on no line or shipping (`line_type = other`, net estimated) | warning | 0 |
| order_balance | mart | Per order: net revenue + shipping + VAT = amount paid | warning | ≤ 0.05 EUR (VAT is rounded per line) |
| sessions | mart | Total GA4 sessions: staging = mart | error | 0 difference |
| ad_cost | mart | Total ad cost: staging = mart | error | ≤ 0.01 EUR |
| search_totals | mart | Search Console clicks and impressions: staging = mart | error | 0 difference |
| landing_page_sessions | mart | GA4 sessions per landing page: staging = mart | error | 0 difference |
| landing_page_sales | mart | Sales and net sales per landing page = `fact_orders` | error | 0 orders, 0.01 EUR |
| funnel_steps | mart | Funnel from 2026-01-26: GA4 sessions per step = staging, orders = valid orders in `fact_orders` | error | 0 difference |
| operating_costs | mart | Total operating costs: staging = mart | error | ≤ 0.01 EUR |
| no_operating_costs | mart | No cost rows at all (profit would look too high) | warning | ≥ 1 row |
| unmapped_cost_category | mart | Cost rows without a known category | warning | 0 |
| email_orders | mart | Valid orders per newsletter add up to the valid email orders in `fact_orders` | error | 0 difference |
| email_campaign_not_in_csv | mart | Newsletters with visits or orders but no MailPoet totals (extract failed, or the newsletter links have no or another `utm_campaign`) | warning | 0 |
| paid_order_without_campaign | mart | Paid Search orders without a known campaign (missing from ROAS) | warning | 0 |
| unmapped_channel | mart | GA4 channel groups missing in `dim_channel` (land on Unassigned) | warning | 0 |
| unmapped_payment_method | mart | Orders with a payment method code that has no readable name (new payment plugin) | warning | 0 |
| vat_free_order | mart | Orders without VAT that the correction rule does not cover (new country or real tax exemption?) | warning | 0 |
| orphan_keys | mart | Every fact row has its partner (product, customer, channel, campaign, day, order; refunds: product) – the mart has no foreign keys | error | 0 |
| missing_cost | mart | Sold lines (of existing products) without a purchase price – enter it in WooCommerce | warning | 0 |
| stock_units | mart | Units in stock on the latest day: staging = mart | error | 0 difference |
| stock_without_cost | mart | Products in stock without a purchase price (missing in the stock value) – enter it in WooCommerce | warning | 0 |
| missing_payment_fee | mart | Paid orders (completed or refunded) without a payment fee – look it up at the provider | warning | 0 |
| parcels_vs_orders | mart | Latest month with a DHL invoice: more orders shipped up to the last invoiced drop-off than parcels (order missing on the invoice?); a month invoiced only in part is no false alarm; older months are no longer checked | warning | 0 |
| unknown_member | mart | Fact rows on key -1: order without e-mail (warns); lines of deleted products are only counted (expected, BR-PRD-04) | warning | 0 (customer); product: counted only |

Not checked because primary keys already prevent it: duplicate or empty keys in 20 of 22 raw tables and in all mart
tables.
