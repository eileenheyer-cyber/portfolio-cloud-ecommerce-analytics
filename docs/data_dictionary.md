# Data Dictionary – Mart

🇩🇪 [Deutsche Version](data_dictionary_de.md)

Describes every table and column in the `mart` schema (star schema for Power BI, stage 1a: sales).

- **Loading:** every table is fully reloaded each night by `mart.usp_load_mart` (full refresh) from the staging views.
- **Key -1:** "unknown" (e.g. a deleted product, an order without an e-mail). This way every fact row finds a partner
  in the dimension.
- **Amounts:** in EUR. "Net" = without VAT.
- **Rule:** points to the business rule (`BR-…`) the column follows.
- **No personal data:** no e-mail addresses, names or addresses in the mart.
- **German values:** month and day names, `Ohne Kategorie`, `Gelöschtes Produkt` and `unbekannt` are stored in German.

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

## mart.dim_category

One row = one product category. The two-level category tree is flattened (main category and subcategory in one row).
Source: `staging.woocommerce_categories`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| category_key | BIGINT | WooCommerce category ID; -1 = no category | 106 | – |
| category_name | NVARCHAR(255) | Category name | Tischelampen | – |
| category_level | NVARCHAR(10) | Level: `main` = main category, `sub` = subcategory | sub | BR-CAT-01 |
| main_category_key | BIGINT | ID of the main category (its own ID for a main category) | 74 | BR-CAT-01 |
| main_category | NVARCHAR(255) | Name of the main category | Leuchten | BR-CAT-01 |
| subcategory | NVARCHAR(255) | Name of the subcategory; empty for a main category | Tischelampen | BR-CAT-01 |
| is_label | BIT | 1 = label (Geschenke, Neuheiten, Uncategorized), 0 = product type. Labels are skipped when choosing a product's main category. | 0 | BR-CAT-02 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.dim_product

One row = one WooCommerce product, drafts included. Source: `staging.woocommerce_products`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| product_key | BIGINT | WooCommerce product ID; -1 = deleted product | 987658 | BR-PRD-01, BR-PRD-04 |
| product_name | NVARCHAR(255) | Product name | Duftwachs 10 Su – Bergamotte und Mandarine | – |
| slug | NVARCHAR(255) | Part of the product URL; links to GA4 and Search Console | lufterfrischer-su-eleven-people | – |
| product_type | NVARCHAR(50) | `simple` = simple product, `variable` = product with variations (e.g. sizes) | simple | – |
| status | NVARCHAR(50) | WooCommerce status: `publish`, `draft`, … | publish | – |
| is_published | BIT | 1 = visible in the shop, 0 = draft or unknown | 1 | BR-PRD-02 |
| sku | NVARCHAR(100) | Article number; not every product has one | EP-WB-10 | BR-PRD-01 |
| brand | NVARCHAR(100) | Brand | | – |
| main_category_key | BIGINT | ID of the main category (refers to `dim_category.category_key`); -1 = no category | 156 | BR-CAT-03 |
| main_category | NVARCHAR(255) | Main category: the one with the most assignments, labels skipped, lowest ID on a tie | Raumdüfte | BR-CAT-03 |
| price | DECIMAL(10,2) | Current price, gross; for variable products the "from" price | 12.00 | BR-PRD-03 |
| regular_price | DECIMAL(10,2) | Regular price, gross; empty for variable products | 12.00 | BR-PRD-03 |
| sale_price | DECIMAL(10,2) | Sale price, gross; empty = not on sale | | BR-PRD-03 |
| stock_quantity | INT | Stock; empty for variable products | 1 | – |
| date_created | DATETIME2 | When the product was created (shop time) | | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.dim_customer

One row = one customer. A customer is one billing e-mail address; the e-mail itself is not in the mart.
Source: `staging.woocommerce_orders`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| customer_key | INT | Customer number as a number, assigned by first order (1 = oldest customer); -1 = unknown. Used for joins. | 4 | BR-CUS-01, BR-CUS-02 |
| customer_number | NVARCHAR(10) | Customer number for display; "unbekannt" for -1 | K00004 | BR-CUS-02 |
| has_account | BIT | 1 = has a shop account, 0 = guest orders only | 0 | BR-CUS-03 |
| country | CHAR(2) | Billing country of the latest order (ISO code) | DE | BR-PRV-01 |
| first_order_date_key | INT | Date of the first sale (completed order); empty = never bought | 20251219 | BR-ORD-02 |
| last_order_date_key | INT | Date of the latest sale; empty = never bought | 20261104 | BR-ORD-02 |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_orders

One row = one order, **in any status**. Only rows with `is_sale = 1` are sales – measures for revenue and orders
must filter on it. Sources: `staging.woocommerce_orders`, `staging.woocommerce_order_meta`; the line amounts come from
`mart.fact_order_items`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| order_id | BIGINT | WooCommerce order number | 990926 | – |
| order_date_key | INT | Order date = when the order was placed (refers to `dim_date`) | 20251219 | BR-ORD-06 |
| customer_key | INT | Customer (refers to `dim_customer`); -1 = unknown | 4 | BR-CUS-01 |
| status | NVARCHAR(50) | WooCommerce status: `completed`, `processing`, `refunded`, … | completed | – |
| is_sale | BIT | 1 = sale (status `completed` only) | 1 | BR-ORD-02 |
| customer_order_number | INT | Which purchase of the customer this is (1 = first purchase); empty if not a sale | 1 | – |
| source_type | NVARCHAR(50) | Where the visit came from: `typein` (direct), `organic`, `utm`, `referral`, …; empty = no attribution (e.g. cookies declined) | utm | – |
| utm_source | NVARCHAR(255) | UTM source | mailpoet | – |
| utm_medium | NVARCHAR(255) | UTM medium | email | – |
| utm_campaign | NVARCHAR(255) | UTM campaign | | – |
| device_type | NVARCHAR(50) | Device: Desktop, Mobile, Tablet | Mobile | – |
| payment_method | NVARCHAR(100) | Payment method (WooCommerce code, e.g. `ppcp` = PayPal) | ppcp | – |
| item_count | INT | Number of lines in the order | 2 | – |
| quantity | INT | Number of items (pieces) | 3 | – |
| net_revenue | DECIMAL(10,2) | **Net revenue**: without VAT, without shipping, after discount (sum of the lines) | 53.78 | BR-ORD-03 |
| discount_net | DECIMAL(10,2) | Discount, net (sum of the lines) | 0.00 | BR-ORD-03 |
| shipping_charged | DECIMAL(10,2) | Shipping paid by the customer, net – **not** the DHL cost | 4.96 | BR-ORD-03 |
| tax_total | DECIMAL(10,2) | VAT of the order (goods and shipping) | 11.16 | – |
| order_total | DECIMAL(10,2) | Amount paid, gross = net_revenue + shipping_charged + tax_total | 69.90 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## mart.fact_order_items

One row = one product line of an order, **in any status** (`is_sale` as in `fact_orders`).
Source: `staging.woocommerce_order_items`.

| Column | Type | Description | Example | Rule |
|---|---|---|---|---|
| item_id | BIGINT | WooCommerce line item ID | 728 | – |
| order_id | BIGINT | Order (refers to `fact_orders`) | 990917 | – |
| order_date_key | INT | Order date (refers to `dim_date`) | 20251218 | BR-ORD-06 |
| customer_key | INT | Customer (refers to `dim_customer`) | 3 | BR-CUS-01 |
| product_key | BIGINT | Product (refers to `dim_product`); -1 = product was deleted, the line still counts towards revenue | 987666 | BR-PRD-04 |
| variation_id | BIGINT | Variation (e.g. size); empty = no variation | | BR-PRD-03 |
| is_sale | BIT | 1 = belongs to a sale (status `completed`) | 1 | BR-ORD-02 |
| quantity | INT | Number of pieces | 1 | – |
| unit_price_net | DECIMAL(18,8) | Price per piece, net, after discount, full precision | 9.07563000 | – |
| revenue_before_discount | DECIMAL(10,2) | Net revenue before discount | 10.08 | – |
| discount_net | DECIMAL(10,2) | Discount, net = revenue_before_discount − net_revenue | 1.00 | BR-ORD-03 |
| net_revenue | DECIMAL(10,2) | **Net revenue** after discount | 9.08 | BR-ORD-03 |
| tax | DECIMAL(10,2) | VAT of the line | 1.72 | – |
| loaded_at | DATETIME2 | When the row was loaded (UTC) | | – |

---

## Relationships (for Power BI)

| From (many) | To (one) |
|---|---|
| fact_orders.order_date_key | dim_date.date_key |
| fact_orders.customer_key | dim_customer.customer_key |
| fact_order_items.order_date_key | dim_date.date_key |
| fact_order_items.customer_key | dim_customer.customer_key |
| fact_order_items.product_key | dim_product.product_key |
| dim_product.main_category_key | dim_category.category_key |
