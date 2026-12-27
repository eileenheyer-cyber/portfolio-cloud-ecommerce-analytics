-- ============================================================
-- RAW TABLES
-- Data as it comes from the sources, loaded by the Python scripts.
--
-- Rules for the raw layer:
--   * table name = <source>_<object>
--   * column names follow the source fields
--   * values are stored as delivered (no cleaning, no filtering)
--   * no surrogate keys and no foreign keys (these belong to the mart)
--   * the source ID is the primary key where one exists
--   * loaded_at records when a row was loaded
-- ============================================================


-- ############################################################
-- WOOCOMMERCE
-- ############################################################


-- ============================================================
-- RAW.WOOCOMMERCE_ORDERS
-- One row represents one WooCommerce order,
-- including the billing data of the customer
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_orders', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_orders (

        -- WooCommerce order ID
        order_id BIGINT PRIMARY KEY,

        -- Order status, e.g. completed, processing, cancelled
        status NVARCHAR(50),
        currency NVARCHAR(10),

        -- Order dates
        date_created DATETIME2,
        date_modified DATETIME2,
        date_paid DATETIME2,
        date_completed DATETIME2,

        -- WooCommerce customer account ID (0 = guest order)
        customer_id BIGINT,

        -- Payment information
        payment_method NVARCHAR(100),

        -- Financial information (text as delivered by the API, converted in staging)
        discount_total NVARCHAR(20),
        shipping_total NVARCHAR(20),
        total_tax NVARCHAR(20),
        total NVARCHAR(20),

        -- Billing data (customers are derived from it in staging)
        billing_first_name NVARCHAR(100),
        billing_last_name NVARCHAR(100),
        billing_email NVARCHAR(255),
        billing_postcode NVARCHAR(20),
        billing_city NVARCHAR(100),
        billing_country NVARCHAR(10),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_ORDER_ITEMS
-- One row represents one product line of an order
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_order_items', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_order_items (

        -- WooCommerce line item ID
        item_id BIGINT PRIMARY KEY,

        -- Order containing this item
        order_id BIGINT NOT NULL,

        -- Product that was purchased (0 = product was deleted)
        product_id BIGINT,
        variation_id BIGINT,

        -- Product information at the time of purchase
        name NVARCHAR(255),
        sku NVARCHAR(100),

        -- Number of units purchased
        quantity INT,

        -- Financial information (text as delivered by the API, converted in staging)
        subtotal NVARCHAR(20),
        subtotal_tax NVARCHAR(20),
        total NVARCHAR(20),
        total_tax NVARCHAR(20),

        -- Net price per unit, with full precision as delivered (text, converted in staging)
        price NVARCHAR(20),

        -- Purchase price stored by WooCommerce when the order was placed (empty on older orders)
        cogs_value NVARCHAR(20),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;

-- Column added in stage 2 (for a table that already exists)
IF COL_LENGTH('raw.woocommerce_order_items', 'cogs_value') IS NULL
    ALTER TABLE raw.woocommerce_order_items ADD cogs_value NVARCHAR(20);


-- ============================================================
-- RAW.WOOCOMMERCE_ORDER_META
-- One row represents one meta_data entry of an order (key and value).
-- Only the keys selected in extract_orders.py (META_KEYS) reach the lake,
-- currently the order attribution (_wc_order_attribution_*).
-- Staging turns the rows into one row per order with one column per key.
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_order_meta', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_order_meta (

        -- Order the entry belongs to
        order_id BIGINT NOT NULL,

        -- Meta key as delivered, e.g. _wc_order_attribution_utm_source
        meta_key NVARCHAR(100) NOT NULL,

        -- Value as delivered (always text; numbers and dates are converted in staging)
        meta_value NVARCHAR(500),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One value per key and order
        CONSTRAINT PK_woocommerce_order_meta PRIMARY KEY (order_id, meta_key)

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_REFUNDS
-- One row represents one refund (full or partial) of an order;
-- deducted in the month of the refund (BR-ORD-05)
-- No reason text and no refunding user (extract _fields)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_refunds', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_refunds (

        -- WooCommerce refund ID
        refund_id BIGINT PRIMARY KEY,

        -- Order that was refunded (parent_id in the API)
        order_id BIGINT NOT NULL,

        -- When the refund was made (shop time, text as delivered, converted in staging)
        date_created NVARCHAR(30),

        -- Refunded amount, gross (text as delivered)
        amount NVARCHAR(20),

        -- 1 = paid back through the payment provider, 0 = recorded only (paid back another way)
        refunded_payment BIT,

        -- full or partial (_refund_type in meta_data)
        refund_type NVARCHAR(20),

        -- Refunded shipping, net and VAT (empty = no shipping refunded)
        shipping_total NVARCHAR(20),
        shipping_tax NVARCHAR(20),

        -- Purchase price of the refunded goods (negative)
        cogs_value NVARCHAR(20),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_REFUND_ITEMS
-- One row represents one refunded product line of a refund;
-- returned units (BR-ORD-09)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_refund_items', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_refund_items (

        -- WooCommerce line ID of the refund line
        refund_item_id BIGINT PRIMARY KEY,

        -- Refund containing this line
        refund_id BIGINT NOT NULL,

        -- Order line that was refunded (_refunded_item_id, = item_id in woocommerce_order_items)
        order_item_id NVARCHAR(20),

        -- Product that was refunded
        product_id BIGINT,
        variation_id BIGINT,

        -- Refunded units (negative, as delivered)
        quantity INT,

        -- Refunded amounts, net and VAT (negative, text as delivered)
        total NVARCHAR(20),
        total_tax NVARCHAR(20),

        -- Purchase price of the refunded units (negative)
        cogs_value NVARCHAR(20),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_PRODUCTS
-- One row represents one WooCommerce product
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_products', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_products (

        -- WooCommerce product ID
        product_id BIGINT PRIMARY KEY,

        -- Product information
        name NVARCHAR(255),
        slug NVARCHAR(255),            -- part of the product URL, links to GA4 and Search Console
        type NVARCHAR(50),             -- simple, variable, ...
        status NVARCHAR(50),           -- publish, draft, ...
        sku NVARCHAR(100),
        brand NVARCHAR(100),

        -- Pricing information (text as delivered by the API, converted in staging)
        price NVARCHAR(20),            -- current price
        regular_price NVARCHAR(20),
        sale_price NVARCHAR(20),

        -- Inventory information
        stock_quantity INT,

        -- Product dates
        date_created DATETIME2,
        date_modified DATETIME2,

        -- Purchase price, net (cost_of_goods_sold.total_value; 0 = not filled in, empty for variable products)
        cost_of_goods_sold NVARCHAR(20),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;

-- Column added in stage 2 (for a table that already exists)
IF COL_LENGTH('raw.woocommerce_products', 'cost_of_goods_sold') IS NULL
    ALTER TABLE raw.woocommerce_products ADD cost_of_goods_sold NVARCHAR(20);


-- ============================================================
-- RAW.WOOCOMMERCE_VARIATIONS
-- One row represents one variation of a variable product
-- (e.g. one sock size); variations have their own purchase price
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_variations', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_variations (

        -- WooCommerce variation ID (= variation_id in the order lines)
        variation_id BIGINT PRIMARY KEY,

        -- Variable product the variation belongs to (added by variations.py)
        parent_id BIGINT NOT NULL,

        -- Variation information
        sku NVARCHAR(100),
        status NVARCHAR(50),               -- publish, private, ...
        attribute_name NVARCHAR(100),      -- first attribute, e.g. Größe
        attribute_option NVARCHAR(100),    -- its value, e.g. 41-46

        -- Pricing information (text as delivered by the API, converted in staging)
        price NVARCHAR(20),
        regular_price NVARCHAR(20),
        sale_price NVARCHAR(20),

        -- Purchase price, net (cost_of_goods_sold.total_value; 0 = not filled in)
        cost_of_goods_sold NVARCHAR(20),

        -- Variation dates
        date_created DATETIME2,
        date_modified DATETIME2,

        -- Units in stock (NULL = managed on the product or not at all)
        stock_quantity INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;

-- Added 2026-12-25: stock per variant (D142)
IF COL_LENGTH('raw.woocommerce_variations', 'stock_quantity') IS NULL
    ALTER TABLE raw.woocommerce_variations ADD stock_quantity INT;


-- ============================================================
-- RAW.WOOCOMMERCE_STOCK_HISTORY
-- One row represents one product or variant on one of the last
-- days, collected by stock_history.py from the daily files (D146)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_stock_history', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_stock_history (

        -- Day of the product file
        stock_date DATE NOT NULL,

        -- WooCommerce product ID and variation ID (0 = no variant)
        product_id BIGINT NOT NULL,
        variation_id BIGINT NOT NULL,

        -- Name of the variant, e.g. 41-46
        variant NVARCHAR(100),

        -- Units in stock (NULL = not managed in WooCommerce)
        stock_quantity INT,

        -- Purchase price, net, and selling price of that day, incl. VAT
        unit_cost DECIMAL(12,4),
        price DECIMAL(10,2),

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        PRIMARY KEY (stock_date, product_id, variation_id)

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_CATEGORIES
-- One row represents one product category
-- (main categories and subcategories in one table)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_categories', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_categories (

        -- WooCommerce category ID
        category_id BIGINT PRIMARY KEY,

        -- Category information (name as delivered, e.g. "Küche &amp; Tisch")
        name NVARCHAR(255),
        slug NVARCHAR(255),

        -- Parent category (0 = main category)
        parent_id BIGINT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- RAW.WOOCOMMERCE_PRODUCT_CATEGORIES
-- One row represents one assignment of a product to a category
-- (a product can belong to several categories)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.woocommerce_product_categories', 'U') IS NULL
BEGIN

    CREATE TABLE raw.woocommerce_product_categories (

        product_id BIGINT NOT NULL,
        category_id BIGINT NOT NULL,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- Every assignment may exist only once
        CONSTRAINT PK_woocommerce_product_categories
            PRIMARY KEY (product_id, category_id)

    );

END;


-- ############################################################
-- GOOGLE ANALYTICS 4 (Data API, aggregated reports)
-- Text dimensions contain "(not set)" instead of empty values.
-- ############################################################


-- ============================================================
-- RAW.GA4_DAILY_TRAFFIC
-- One row represents one day per channel, source, medium
-- and campaign
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_daily_traffic', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_daily_traffic (

        -- Day of the traffic (text as delivered, e.g. 20260315, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- Traffic origin (GA4 dimensions)
        session_default_channel_group NVARCHAR(100) NOT NULL,
        session_source NVARCHAR(100) NOT NULL,
        session_medium NVARCHAR(100) NOT NULL,
        session_campaign_name NVARCHAR(100) NOT NULL,

        -- Traffic metrics (GA4 metrics)
        sessions INT,
        total_users INT,
        new_users INT,
        engaged_sessions INT,
        screen_page_views INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day, channel, source, medium and campaign
        CONSTRAINT PK_ga4_daily_traffic
            PRIMARY KEY (report_date, session_default_channel_group,
                         session_source, session_medium, session_campaign_name)

    );

END;


-- ============================================================
-- RAW.GA4_DAILY_EVENTS
-- One row represents one day per event name
-- (e.g. page_view, add_to_cart, begin_checkout, purchase)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_daily_events', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_daily_events (

        -- Day of the events (text as delivered, e.g. 20260315, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- GA4 event name
        event_name NVARCHAR(100) NOT NULL,

        -- How often the event happened
        event_count INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day and event
        CONSTRAINT PK_ga4_daily_events
            PRIMARY KEY (report_date, event_name)

    );

END;


-- ============================================================
-- RAW.GA4_LANDING_PAGES
-- One row represents one day per landing page
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_landing_pages', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_landing_pages (

        -- Day of the sessions (text as delivered, e.g. 20260315, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- First page of a session (path only, e.g. /japanischer-donabe-topf-...)
        landing_page NVARCHAR(400) NOT NULL,

        -- Session metrics
        sessions INT,
        engaged_sessions INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day and landing page
        CONSTRAINT PK_ga4_landing_pages
            PRIMARY KEY (report_date, landing_page)

    );

END;


-- ============================================================
-- RAW.GA4_PAGE_EVENTS
-- One row represents one day per page and event name
-- (e.g. page views and add-to-cart clicks per product page)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_page_events', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_page_events (

        -- Day of the events (text as delivered, e.g. 20260315, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- Page on which the event happened (path only)
        page_path NVARCHAR(300) NOT NULL,

        -- GA4 event name
        event_name NVARCHAR(100) NOT NULL,

        -- How often the event happened
        event_count INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day, page and event
        CONSTRAINT PK_ga4_page_events
            PRIMARY KEY (report_date, page_path, event_name)

    );

END;


-- ============================================================
-- RAW.GA4_AUDIENCE
-- One row represents one day per device category and country
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_audience', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_audience (

        -- Day of the sessions (text as delivered, e.g. 20260315, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- Visitor characteristics
        device_category NVARCHAR(50) NOT NULL,     -- desktop, mobile, tablet
        country NVARCHAR(100) NOT NULL,            -- country name, e.g. Germany

        -- Audience metrics
        sessions INT,
        total_users INT,
        engaged_sessions INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day, device and country
        CONSTRAINT PK_ga4_audience
            PRIMARY KEY (report_date, device_category, country)

    );

END;


-- ============================================================
-- RAW.GA4_GOOGLE_ADS_DAILY
-- One row represents one day per Google Ads campaign
-- (cost, clicks and impressions imported into GA4 through the
-- GA4 ↔ Google Ads link; Performance Max has no finer level)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_google_ads_daily', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_google_ads_daily (

        -- Day of the ad activity (text as delivered, e.g. 20261201, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- Google Ads campaign (ID as text as delivered, converted to BIGINT in staging;
        -- the ID links ad cost to WooCommerce orders through the order attribution)
        campaign_id NVARCHAR(20) NOT NULL,
        campaign_name NVARCHAR(100),

        -- Ad metrics (cost in EUR with up to 6 decimals, as delivered)
        ad_cost DECIMAL(18, 6),
        ad_clicks INT,
        ad_impressions INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day and campaign
        CONSTRAINT PK_ga4_google_ads_daily
            PRIMARY KEY (report_date, campaign_id)

    );

END;


-- ============================================================
-- RAW.GA4_FUNNEL_SESSIONS
-- One row represents one day per channel and funnel event
-- (session_start, add_to_cart, begin_checkout): how many sessions
-- had the event at least once (D111)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.ga4_funnel_sessions', 'U') IS NULL
BEGIN

    CREATE TABLE raw.ga4_funnel_sessions (

        -- Day of the sessions (text as delivered, e.g. 20261201, converted in staging)
        report_date NVARCHAR(8) NOT NULL,

        -- Traffic origin and funnel event (GA4 dimensions)
        session_default_channel_group NVARCHAR(100) NOT NULL,
        event_name NVARCHAR(100) NOT NULL,

        -- Sessions with the event (each session once) and how often it fired
        sessions INT,
        event_count INT,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        -- One row per day, channel and event
        CONSTRAINT PK_ga4_funnel_sessions
            PRIMARY KEY (report_date, session_default_channel_group, event_name)

    );

END;


-- ############################################################
-- GOOGLE SEARCH CONSOLE
--
-- Why two tables with the same metrics (clicks, impressions,
-- ctr, position)? One row means something different in each:
--   gsc_search_performance = one search query on one page
--                            -> WHAT people searched for
--   gsc_daily_totals       = the whole website on one day
--                            -> HOW MANY clicks there were
-- Google hides rare search queries in the first table, so its
-- clicks add up to less than the real total. Never sum it to
-- get totals: use gsc_daily_totals for that (D130).
-- ############################################################


-- ============================================================
-- RAW.GSC_SEARCH_PERFORMANCE
-- One row represents one day per search query, page, country,
-- device and search type
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.gsc_search_performance', 'U') IS NULL
BEGIN

    CREATE TABLE raw.gsc_search_performance (

        -- Day of the searches (text as delivered, e.g. 2026-03-15, converted in staging)
        report_date NVARCHAR(10) NOT NULL,

        -- What was searched and which page was shown
        query NVARCHAR(300) NOT NULL,
        page NVARCHAR(500) NOT NULL,           -- full URL as delivered, e.g. https://luandla.de/...

        -- Who searched
        country NVARCHAR(3) NOT NULL,          -- ISO 3166-1 alpha-3 in lower case, e.g. deu
        device NVARCHAR(20) NOT NULL,          -- DESKTOP, MOBILE, TABLET

        -- Google search type, e.g. web, image, video
        search_type NVARCHAR(20) NOT NULL,

        -- Search metrics, as delivered by the API
        clicks INT,
        impressions INT,
        ctr FLOAT,                             -- clicks / impressions
        position FLOAT,                        -- average position, 1 = top

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

        -- No unique key: Google delivers some queries twice in different Unicode
        -- forms (e.g. "é" as one character and as "e" + accent). Data Factory
        -- normalizes them to the same text, so they would collide.
        -- Staging normalizes the queries and merges these rows.

    );

END;


-- ============================================================
-- RAW.GSC_DAILY_TOTALS
-- One row represents one day per search type: Google's own totals
-- for the whole site. raw.gsc_search_performance cannot give them,
-- because Google leaves out rare search queries there (D130)
-- ============================================================

IF OBJECT_ID('raw.gsc_daily_totals', 'U') IS NULL
BEGIN

    CREATE TABLE raw.gsc_daily_totals (

        -- Day of the searches (text as delivered, e.g. 2026-03-15, converted in staging)
        report_date NVARCHAR(10) NOT NULL,

        -- Google search type, e.g. web, image, video
        search_type NVARCHAR(20) NOT NULL,

        -- Search metrics, as delivered by the API
        clicks INT,
        impressions INT,
        ctr FLOAT,                             -- clicks / impressions
        position FLOAT,                        -- average position, 1 = top

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_gsc_daily_totals PRIMARY KEY (report_date, search_type)

    );

END;


-- ############################################################
-- DHL
-- ############################################################


-- ============================================================
-- RAW.DHL_PARCELS
-- One row represents one parcel (base price + all surcharges),
-- one monthly flat fee or one late charge, from the CSV written on the Mac by
-- scripts/dhl_invoices.py; no address, IBAN, customer number
-- or tracking number (BR-PRV-01)
-- ============================================================

-- Create the table only if it does not already exist
IF OBJECT_ID('raw.dhl_parcels', 'U') IS NULL
BEGIN

    CREATE TABLE raw.dhl_parcels (

        -- Invoice the parcel was billed on
        invoice_number NVARCHAR(20) NOT NULL,

        -- Day the parcel was handed to DHL; flat fee: invoice date (BR-CST-07/09)
        dropoff_date DATE NOT NULL,

        -- DHL product, e.g. DHL PAKET (GK) 1 kg, DHL RETOURE Online, Monatspauschale Tarif S
        product NVARCHAR(100) NOT NULL,

        -- 1 = parcel, 0 = flat fee or late charge (e.g. Sperrgut billed on a later invoice)
        is_parcel BIT NOT NULL,

        -- Cost in EUR: net incl. all surcharges, VAT exact to 4 decimals (BR-CST-15)
        net_amount DECIMAL(18, 2) NOT NULL,
        vat_amount DECIMAL(18, 4) NOT NULL,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

        -- No primary key: two identical parcels on one day give identical rows;
        -- the CSV is reloaded in full on every run (DELETE before copy)

    );

END;


-- ############################################################
-- OPERATING COSTS
-- ############################################################


-- ============================================================
-- RAW.OPERATING_COSTS
-- One row represents one checked cost invoice or one cost without
-- an invoice, from the CSV written on the Mac by
-- scripts/operating_costs.py; no bank data, no address.
-- Goods, DHL, ads and payment fees are not in here (D131)
-- ============================================================

IF OBJECT_ID('raw.operating_costs', 'U') IS NULL
BEGIN

    CREATE TABLE raw.operating_costs (

        -- Document in the accounting register, or MANUAL-<entry> (no invoice)
        document_id NVARCHAR(20) PRIMARY KEY,

        invoice_date DATE NOT NULL,
        supplier NVARCHAR(100) NOT NULL,
        invoice_number NVARCHAR(50) NULL,

        -- software, packaging, equipment, other
        category NVARCHAR(20) NOT NULL,

        -- Cost in EUR
        net_amount DECIMAL(18, 2) NOT NULL,
        vat_amount DECIMAL(18, 2) NOT NULL,

        -- Months the cost covers: 12 = yearly subscription, 1 = month of the invoice only
        spread_months INT NOT NULL,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ############################################################
-- EMAIL CAMPAIGNS
-- ############################################################


-- ============================================================
-- RAW.EMAIL_CAMPAIGNS
-- One row represents one MailPoet newsletter with its totals,
-- from the CSV written by the Function App (extract/mailpoet.py).
-- Totals only, no subscriber data (BR-PRV-01, D134)
-- ============================================================

IF OBJECT_ID('raw.email_campaigns', 'U') IS NULL
BEGIN

    CREATE TABLE raw.email_campaigns (

        -- utm_campaign slug of the newsletter links (lower case),
        -- mailpoet-<id> for newsletters without a slug
        campaign NVARCHAR(255) PRIMARY KEY,

        send_date DATE NOT NULL,

        -- Totals from MailPoet: recipients, recipients sent with tracking
        -- (only these can be measured), unique opens, unique clicks
        sent INT NOT NULL,
        tracked INT NOT NULL,
        opened INT NOT NULL,
        clicked INT NOT NULL,

        -- When the row was loaded
        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- CHECK
-- All raw tables with their number of columns
-- ============================================================

SELECT
    t.name AS table_name,
    COUNT(c.column_id) AS number_of_columns
FROM sys.tables AS t
JOIN sys.columns AS c
    ON c.object_id = t.object_id
WHERE SCHEMA_NAME(t.schema_id) = 'raw'
GROUP BY t.name
ORDER BY t.name;
