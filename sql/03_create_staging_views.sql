-- ============================================================
-- STAGING VIEWS
-- Cleaned source data, one view per raw table (1:1).
--
-- Rules for the staging layer:
--   * view name = name of the raw table, in schema staging
--   * only technical transformations: types (text → number/date),
--     '' → NULL, trimming, HTML unescape, merging technical duplicates,
--     URL → path, column names
--   * no joins between sources and no business rules (these belong to the mart)
--   * views are calculated when they are read, nothing is stored
-- ============================================================


-- ############################################################
-- WOOCOMMERCE
-- ############################################################


-- ============================================================
-- STAGING.WOOCOMMERCE_CATEGORIES
-- One row represents one product category
-- (two levels: main categories and their subcategories)
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_categories AS
SELECT

    -- WooCommerce category ID
    category_id,

    -- Category name, HTML unescaped ("Küche &amp; Tisch" → "Küche & Tisch")
    TRIM(REPLACE(name, '&amp;', '&')) AS name,

    -- Part of the category URL
    slug,

    -- Parent category (NULL = main category; raw delivers 0)
    NULLIF(parent_id, 0) AS parent_id,

    -- Level in the category tree
    CASE WHEN parent_id = 0 THEN 'main' ELSE 'sub' END AS category_level

FROM raw.woocommerce_categories;
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_PRODUCT_CATEGORIES
-- One row represents one assignment of a product to a category
-- (a product can belong to several categories)
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_product_categories AS
SELECT

    product_id,
    category_id

FROM raw.woocommerce_product_categories;
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_PRODUCTS
-- One row represents one WooCommerce product
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_products AS
SELECT

    -- WooCommerce product ID
    product_id,

    -- Product information
    TRIM(REPLACE(name, '&amp;', '&')) AS name,   -- HTML unescaped, like the category names
    slug,                          -- part of the product URL, links to GA4 and Search Console
    type,
    status,
    NULLIF(sku, '')   AS sku,      -- '' → NULL (not every product has a SKU)
    NULLIF(brand, '') AS brand,    -- '' → NULL

    -- Pricing information (text → number, '' → NULL)
    CAST(NULLIF(price, '') AS DECIMAL(10,2))         AS price,           -- current price
    CAST(NULLIF(regular_price, '') AS DECIMAL(10,2)) AS regular_price,
    CAST(NULLIF(sale_price, '') AS DECIMAL(10,2))    AS sale_price,

    -- Inventory information
    stock_quantity,
    CAST(loaded_at AS DATE) AS stock_date,       -- day of this stock level (one file per night)

    -- Product dates
    date_created,
    date_modified,

    -- Purchase price, net (text → number; WooCommerce delivers 0 when not filled in → NULL)
    NULLIF(CAST(NULLIF(cost_of_goods_sold, '') AS DECIMAL(12,4)), 0) AS cost_net

FROM raw.woocommerce_products;
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_VARIATIONS
-- One row represents one variation of a variable product
-- (the mart uses it for the purchase price of an order line and the stock per variant)
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_variations AS
SELECT

    -- WooCommerce variation ID (= variation_id in the order lines)
    variation_id,

    -- Variable product the variation belongs to
    parent_id AS product_id,

    -- Variation information
    NULLIF(sku, '') AS sku,                                                        -- '' → NULL
    status,
    UPPER(LEFT(attribute_name, 1)) + SUBSTRING(attribute_name, 2, 100) AS attribute_name,   -- color / Color → Color
    attribute_option,

    -- Pricing information (text → number, '' → NULL)
    CAST(NULLIF(price, '') AS DECIMAL(10,2))         AS price,
    CAST(NULLIF(regular_price, '') AS DECIMAL(10,2)) AS regular_price,
    CAST(NULLIF(sale_price, '') AS DECIMAL(10,2))    AS sale_price,

    -- Purchase price, net (text → number; 0 = not filled in → NULL)
    NULLIF(CAST(NULLIF(cost_of_goods_sold, '') AS DECIMAL(12,4)), 0) AS cost_net,

    -- Inventory information (NULL = managed on the product or not at all)
    stock_quantity,

    -- Variation dates
    date_created,
    date_modified

FROM raw.woocommerce_variations;
GO


-- ============================================================
-- STAGING.TEST_ORDERS
-- Test orders of the shop owner (D138): left out of orders,
-- order lines and refunds, so no mart table counts them.
-- Raw keeps them. Add a new test order here.
-- ============================================================

CREATE OR ALTER VIEW staging.test_orders AS
SELECT order_id
FROM (VALUES
    (CAST(994963 AS BIGINT)),
    (994964),
    (994966),
    (994995)
) AS t (order_id);
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_ORDERS
-- One row represents one WooCommerce order,
-- including the billing data of the customer
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_orders AS
SELECT

    -- WooCommerce order ID
    order_id,

    -- Order status and currency
    status,
    currency,

    -- Order dates
    date_created,
    date_modified,
    date_paid,
    date_completed,

    -- WooCommerce customer account ID (NULL = guest order; raw delivers 0)
    NULLIF(customer_id, 0) AS customer_id,

    -- Payment information
    payment_method,

    -- Financial information (text → number, '' → NULL; total includes tax)
    CAST(NULLIF(discount_total, '') AS DECIMAL(10,2)) AS discount_total,
    CAST(NULLIF(shipping_total, '') AS DECIMAL(10,2)) AS shipping_total,
    CAST(NULLIF(total_tax, '') AS DECIMAL(10,2))      AS total_tax,
    CAST(NULLIF(total, '') AS DECIMAL(10,2))          AS total,

    -- Billing data ('' → NULL; e-mail in lower case, the mart derives customers from it)
    NULLIF(TRIM(billing_first_name), '')     AS billing_first_name,
    NULLIF(TRIM(billing_last_name), '')      AS billing_last_name,
    NULLIF(LOWER(TRIM(billing_email)), '')   AS billing_email,
    NULLIF(TRIM(billing_postcode), '')       AS billing_postcode,
    NULLIF(TRIM(billing_city), '')           AS billing_city,
    NULLIF(TRIM(billing_country), '')        AS billing_country

FROM raw.woocommerce_orders
WHERE order_id NOT IN (SELECT order_id FROM staging.test_orders);
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_ORDER_ITEMS
-- One row represents one product line of an order
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_order_items AS
SELECT

    -- WooCommerce line item ID
    item_id,

    -- Order containing this item
    order_id,

    -- Product that was purchased (NULL = product was deleted; raw delivers 0)
    NULLIF(product_id, 0)   AS product_id,
    NULLIF(variation_id, 0) AS variation_id,   -- NULL = no variation

    -- Product information at the time of purchase
    name,
    NULLIF(sku, '') AS sku,

    -- Number of units purchased
    quantity,

    -- Financial information, net (text → number, '' → NULL)
    -- subtotal = before discount, total = after discount
    CAST(NULLIF(subtotal, '') AS DECIMAL(10,2))     AS subtotal,
    CAST(NULLIF(subtotal_tax, '') AS DECIMAL(10,2)) AS subtotal_tax,
    CAST(NULLIF(total, '') AS DECIMAL(10,2))        AS total,
    CAST(NULLIF(total_tax, '') AS DECIMAL(10,2))    AS total_tax,

    -- Net price per unit, full precision (up to 7 decimals as delivered)
    CAST(NULLIF(price, '') AS DECIMAL(18,8)) AS price,

    -- Purchase price stored by WooCommerce at order time (NULL on older orders; 0 → NULL)
    NULLIF(CAST(NULLIF(cogs_value, '') AS DECIMAL(12,4)), 0) AS cogs_value

FROM raw.woocommerce_order_items
WHERE order_id NOT IN (SELECT order_id FROM staging.test_orders);
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_ORDER_META
-- One row represents one order with its attribution
-- (where the buyer came from)
--
-- Raw has one row per order and meta key; this view turns the
-- rows into one column per key (pivot) and removes the prefix
-- _wc_order_attribution_. Orders without attribution
-- (e.g. cookies declined) have no row here.
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_order_meta AS
SELECT

    -- Order the attribution belongs to
    order_id,

    -- Source of the visit: organic, typein (direct), utm, referral, ...
    MAX(CASE WHEN meta_key = '_wc_order_attribution_source_type'         THEN NULLIF(meta_value, '') END) AS source_type,

    -- UTM parameters (non-breaking space → space, trimmed, '' → NULL)
    MAX(CASE WHEN meta_key = '_wc_order_attribution_utm_source'          THEN NULLIF(TRIM(REPLACE(meta_value, NCHAR(160), ' ')), '') END) AS utm_source,
    MAX(CASE WHEN meta_key = '_wc_order_attribution_utm_medium'          THEN NULLIF(TRIM(REPLACE(meta_value, NCHAR(160), ' ')), '') END) AS utm_medium,
    MAX(CASE WHEN meta_key = '_wc_order_attribution_utm_campaign'        THEN NULLIF(TRIM(REPLACE(meta_value, NCHAR(160), ' ')), '') END) AS utm_campaign,
    MAX(CASE WHEN meta_key = '_wc_order_attribution_utm_source_platform' THEN NULLIF(TRIM(REPLACE(meta_value, NCHAR(160), ' ')), '') END) AS utm_source_platform,

    -- Page the visitor came from (full URL as delivered)
    MAX(CASE WHEN meta_key = '_wc_order_attribution_referrer'            THEN NULLIF(meta_value, '') END) AS referrer,

    -- Device of the visit: Desktop, Mobile, Tablet
    MAX(CASE WHEN meta_key = '_wc_order_attribution_device_type'         THEN NULLIF(meta_value, '') END) AS device_type,

    -- First page of the session (full URL without query string, cut in extract_orders.py)
    MAX(CASE WHEN meta_key = '_wc_order_attribution_session_entry'       THEN NULLIF(meta_value, '') END) AS session_entry,

    -- Number of visits up to this order, pages viewed in the ordering session (text → number)
    CAST(MAX(CASE WHEN meta_key = '_wc_order_attribution_session_count'  THEN NULLIF(meta_value, '') END) AS INT) AS session_count,
    CAST(MAX(CASE WHEN meta_key = '_wc_order_attribution_session_pages'  THEN NULLIF(meta_value, '') END) AS INT) AS session_pages,

    -- Start of the ordering session (text YYYY-MM-DD hh:mm:ss → DATETIME2)
    CAST(MAX(CASE WHEN meta_key = '_wc_order_attribution_session_start_time' THEN NULLIF(meta_value, '') END) AS DATETIME2(0)) AS session_start_time,

    -- Fee of the payment provider in EUR, one key per plugin (text → number, '' → NULL)
    CAST(COALESCE(
        MAX(CASE WHEN meta_key = '_paypal_fee'            THEN NULLIF(meta_value, '') END),
        MAX(CASE WHEN meta_key = '_stripe_fee'            THEN NULLIF(meta_value, '') END),
        MAX(CASE WHEN meta_key = '_wcpay_transaction_fee' THEN NULLIF(meta_value, '') END)
    ) AS DECIMAL(10,2)) AS payment_fee

FROM raw.woocommerce_order_meta
GROUP BY order_id;
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_REFUNDS
-- One row represents one refund (full or partial) of an order
--
-- WooCommerce delivers the refund amount positive but the
-- shipping and cost values negative; here all values are
-- positive "refunded" amounts.
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_refunds AS
SELECT

    -- WooCommerce refund ID and the refunded order
    refund_id,
    order_id,

    -- Refund date (text → date and time; shop time like the order dates)
    TRY_CAST(NULLIF(date_created, '') AS DATETIME2(0)) AS date_created,

    -- Amount paid back, gross incl. tax and shipping
    CAST(NULLIF(amount, '') AS DECIMAL(10,2)) AS amount,

    -- 1 = paid back through the payment provider, 0 = refunded by hand
    refunded_payment,

    -- full or partial (as WooCommerce stores it)
    NULLIF(refund_type, '') AS refund_type,

    -- Refunded shipping, net and tax (negative in raw → positive; NULL = no shipping refunded)
    -CAST(NULLIF(shipping_total, '') AS DECIMAL(10,2)) AS shipping_total,
    -CAST(NULLIF(shipping_tax, '') AS DECIMAL(10,2))   AS shipping_tax,

    -- Purchase cost taken back by WooCommerce (negative in raw → positive; 0 → NULL)
    NULLIF(-CAST(NULLIF(cogs_value, '') AS DECIMAL(12,4)), 0) AS cogs_value

FROM raw.woocommerce_refunds
WHERE order_id NOT IN (SELECT order_id FROM staging.test_orders);
GO


-- ============================================================
-- STAGING.WOOCOMMERCE_REFUND_ITEMS
-- One row represents one refunded product line of a refund
--
-- WooCommerce delivers quantities and amounts negative;
-- here they are positive "refunded" values.
-- ============================================================

CREATE OR ALTER VIEW staging.woocommerce_refund_items AS
SELECT

    -- WooCommerce refund line ID and its refund
    refund_item_id,
    refund_id,

    -- Order line that was refunded (_refunded_item_id; text → number)
    TRY_CAST(NULLIF(order_item_id, '') AS BIGINT) AS order_item_id,

    -- Product (NULL = product was deleted; raw delivers 0)
    NULLIF(product_id, 0)   AS product_id,
    NULLIF(variation_id, 0) AS variation_id,   -- NULL = no variation

    -- Refunded units (negative in raw → positive)
    -quantity AS quantity,

    -- Refunded amount of the line, net and tax (negative in raw → positive)
    -CAST(NULLIF(total, '') AS DECIMAL(10,2))     AS total,
    -CAST(NULLIF(total_tax, '') AS DECIMAL(10,2)) AS total_tax,

    -- Purchase cost taken back by WooCommerce (only on newer refunds; 0 → NULL)
    NULLIF(-CAST(NULLIF(cogs_value, '') AS DECIMAL(12,4)), 0) AS cogs_value

FROM raw.woocommerce_refund_items
WHERE refund_id NOT IN (
    SELECT refund_id FROM raw.woocommerce_refunds
    WHERE order_id IN (SELECT order_id FROM staging.test_orders)
);
GO




-- ############################################################
-- GOOGLE ANALYTICS 4
-- report_date: text YYYYMMDD → DATE (style 112).
-- "(not set)" is kept: GA4's label for "could not be measured",
-- not an empty value.
-- ############################################################


-- ============================================================
-- STAGING.GA4_DAILY_TRAFFIC
-- One row represents one day per channel, source, medium
-- and campaign
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_daily_traffic AS
SELECT

    -- Day of the traffic
    CONVERT(date, report_date, 112) AS report_date,

    -- Traffic origin
    session_default_channel_group,
    session_source,
    session_medium,
    session_campaign_name,

    -- Traffic metrics
    sessions,
    total_users,
    new_users,
    engaged_sessions,
    screen_page_views

FROM raw.ga4_daily_traffic;
GO


-- ============================================================
-- STAGING.GA4_DAILY_EVENTS
-- One row represents one day per event name
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_daily_events AS
SELECT

    -- Day of the events
    CONVERT(date, report_date, 112) AS report_date,

    -- GA4 event name and how often it happened
    event_name,
    event_count

FROM raw.ga4_daily_events;
GO


-- ============================================================
-- STAGING.GA4_LANDING_PAGES
-- One row represents one day per landing page
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_landing_pages AS
SELECT

    -- Day of the sessions
    CONVERT(date, report_date, 112) AS report_date,

    -- First page of a session (path only)
    landing_page,

    -- Session metrics
    sessions,
    engaged_sessions

FROM raw.ga4_landing_pages;
GO


-- ============================================================
-- STAGING.GA4_PAGE_EVENTS
-- One row represents one day per page and event name
-- (/page/ and /page are the same page: merged into one row)
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_page_events AS
SELECT

    -- Day of the events
    CONVERT(date, e.report_date, 112) AS report_date,

    -- Page on which the event happened (path only, without trailing slash)
    p.page_path,

    -- GA4 event name and how often it happened, merged
    e.event_name,
    SUM(e.event_count) AS event_count

FROM raw.ga4_page_events AS e

    -- Remove the trailing slash (the home page stays /),
    -- so paths match staging.gsc_search_performance
    CROSS APPLY (SELECT CASE WHEN LEN(e.page_path) > 1 AND RIGHT(e.page_path, 1) = '/'
                             THEN LEFT(e.page_path, LEN(e.page_path) - 1)
                             ELSE e.page_path
                        END AS page_path) AS p

GROUP BY
    e.report_date,
    p.page_path,
    e.event_name;
GO


-- ============================================================
-- STAGING.GA4_AUDIENCE
-- One row represents one day per device category and country
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_audience AS
SELECT

    -- Day of the sessions
    CONVERT(date, report_date, 112) AS report_date,

    -- Visitor characteristics
    device_category,
    country,

    -- Audience metrics
    sessions,
    total_users,
    engaged_sessions

FROM raw.ga4_audience;
GO


-- ============================================================
-- STAGING.GA4_GOOGLE_ADS_DAILY
-- One row represents one day per Google Ads campaign
-- (cost is kept with all decimals; rounding belongs in the report)
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_google_ads_daily AS
SELECT

    -- Day of the ad activity
    CONVERT(date, report_date, 112) AS report_date,

    -- Google Ads campaign (ID as number: joins to the campaign ID
    -- in the WooCommerce order attribution; "(not set)" → NULL)
    CAST(NULLIF(campaign_id, '(not set)') AS BIGINT) AS campaign_id,
    campaign_name,

    -- Ad metrics (cost in EUR)
    ad_cost,
    ad_clicks,
    ad_impressions

FROM raw.ga4_google_ads_daily;
GO


-- ============================================================
-- STAGING.GA4_FUNNEL_SESSIONS
-- One row represents one day per channel and funnel event
-- ============================================================

CREATE OR ALTER VIEW staging.ga4_funnel_sessions AS
SELECT

    -- Day of the sessions
    CONVERT(date, report_date, 112) AS report_date,

    -- Traffic origin and funnel event
    session_default_channel_group,
    event_name,

    -- Sessions with the event (each session once) and how often it fired
    sessions,
    event_count

FROM raw.ga4_funnel_sessions;
GO



-- ############################################################
-- GOOGLE SEARCH CONSOLE
-- ############################################################


-- ============================================================
-- STAGING.GSC_SEARCH_PERFORMANCE
-- One row represents one day per search query, page, country,
-- device and search type
--
-- Raw has no unique key: Google delivers some queries twice in
-- different Unicode forms, which Data Factory already normalized
-- to the same text. GROUP BY merges these rows (4 pairs as of
-- 2026-10-04), so this view has a unique key again.
-- ============================================================

CREATE OR ALTER VIEW staging.gsc_search_performance AS
SELECT

    -- Day of the searches (text YYYY-MM-DD → DATE, style 23)
    CONVERT(date, g.report_date, 23) AS report_date,

    -- What was searched and which page was shown
    g.query,
    g.page,                        -- full URL as delivered
    p.page_path,                   -- path only, comparable to GA4 paths

    -- Who searched
    g.country,
    g.device,
    g.search_type,

    -- Search metrics, merged
    SUM(g.clicks)      AS clicks,
    SUM(g.impressions) AS impressions,

    -- CTR recalculated from the sums (CTRs cannot be added up)
    CAST(SUM(g.clicks) AS FLOAT) / NULLIF(SUM(g.impressions), 0) AS ctr,

    -- Average position weighted by impressions (as Google calculates it)
    SUM(g.position * g.impressions) / NULLIF(SUM(g.impressions), 0) AS position

FROM raw.gsc_search_performance AS g

    -- URL → path: remove the domain (https://luandla.de/... → /...)
    CROSS APPLY (SELECT SUBSTRING(g.page, CHARINDEX('/', g.page, 9), 500) AS path_and_query) AS a

    -- Cut off the query string (?orderby=... sorts the same page)
    CROSS APPLY (SELECT CASE WHEN CHARINDEX('?', a.path_and_query) > 0
                             THEN LEFT(a.path_and_query, CHARINDEX('?', a.path_and_query) - 1)
                             ELSE a.path_and_query
                        END AS path) AS b

    -- Remove the trailing slash (the home page stays /),
    -- the same way as in staging.ga4_page_events
    CROSS APPLY (SELECT CASE WHEN LEN(b.path) > 1 AND RIGHT(b.path, 1) = '/'
                             THEN LEFT(b.path, LEN(b.path) - 1)
                             ELSE b.path
                        END AS page_path) AS p

GROUP BY
    g.report_date,
    g.query,
    g.page,
    p.page_path,
    g.country,
    g.device,
    g.search_type;
GO


-- ============================================================
-- STAGING.GSC_DAILY_TOTALS
-- One row represents one day per search type (site totals,
-- rare search queries included)
-- ============================================================

CREATE OR ALTER VIEW staging.gsc_daily_totals AS
SELECT

    -- Day of the searches (text YYYY-MM-DD → DATE, style 23)
    CONVERT(date, report_date, 23) AS report_date,
    search_type,

    -- Search metrics
    clicks,
    impressions,
    ctr,

    -- A day without impressions has no position (API sends 0)
    CASE WHEN impressions > 0 THEN position END AS position

FROM raw.gsc_daily_totals;
GO


-- ############################################################
-- DHL
-- ############################################################


-- ============================================================
-- STAGING.DHL_PARCELS
-- One row represents one parcel, one monthly flat fee
-- or one late charge from the DHL invoices
-- (already cleaned by scripts/dhl_invoices.py on the Mac)
-- ============================================================

CREATE OR ALTER VIEW staging.dhl_parcels AS
SELECT

    -- Invoice the parcel was billed on
    invoice_number,

    -- Day the parcel was handed to DHL; flat fee: invoice date
    dropoff_date,

    -- DHL product
    TRIM(product) AS product,

    -- 1 = parcel, 0 = flat fee or late charge
    is_parcel,

    -- Cost in EUR, net and VAT (4 decimals, rounded only in sums)
    net_amount,
    vat_amount

FROM raw.dhl_parcels;
GO


-- ############################################################
-- OPERATING COSTS
-- ############################################################


-- ============================================================
-- STAGING.OPERATING_COSTS
-- One row represents one cost invoice or one cost without invoice
-- (already cleaned by scripts/operating_costs.py on the Mac)
-- ============================================================

CREATE OR ALTER VIEW staging.operating_costs AS
SELECT

    document_id,
    invoice_date,
    TRIM(supplier) AS supplier,
    NULLIF(TRIM(invoice_number), '') AS invoice_number,
    LOWER(TRIM(category)) AS category,

    -- Cost in EUR
    net_amount,
    vat_amount,

    -- Months the cost is spread over
    spread_months

FROM raw.operating_costs;
GO


-- ############################################################
-- EMAIL CAMPAIGNS
-- ############################################################


-- ============================================================
-- STAGING.EMAIL_CAMPAIGNS
-- One row represents one MailPoet newsletter with its totals
-- (already checked by extract/mailpoet.py)
-- ============================================================

CREATE OR ALTER VIEW staging.email_campaigns AS
SELECT

    LOWER(TRIM(campaign)) AS campaign,
    send_date,

    -- Totals from MailPoet (tracked = recipients that can be measured)
    sent,
    tracked,
    opened,
    clicked

FROM raw.email_campaigns;
GO
