-- ============================================================
-- MART TABLES
-- Star schema for Power BI (stage 1c: sales, channels, web traffic, ad cost).
--
-- Rules for the mart layer:
--   * tables, filled by mart.usp_load_mart (05) as a full refresh
--   * business rules live here (rule IDs BR-…, catalog kept privately)
--   * no foreign keys: they would block TRUNCATE in the full refresh
--   * key -1 = unknown member (deleted product, missing e-mail, ...)
--
-- The mart holds no data of its own: this script drops and recreates
-- all tables, so a column change only needs a rerun of 04, then 05.
-- ============================================================


-- ============================================================
-- DROP (children first)
-- ============================================================

DROP TABLE IF EXISTS mart.fact_shipping_monthly;
DROP TABLE IF EXISTS mart.fact_ad_spend_daily;
DROP TABLE IF EXISTS mart.fact_web_daily;
DROP TABLE IF EXISTS mart.fact_order_items;
DROP TABLE IF EXISTS mart.fact_orders;
DROP TABLE IF EXISTS mart.dim_customer;
DROP TABLE IF EXISTS mart.dim_product;
DROP TABLE IF EXISTS mart.dim_category;
DROP TABLE IF EXISTS mart.dim_campaign;
DROP TABLE IF EXISTS mart.dim_channel;
DROP TABLE IF EXISTS mart.dim_date;


-- ============================================================
-- MART.DIM_DATE
-- One row represents one calendar day
-- ============================================================

IF OBJECT_ID('mart.dim_date', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_date (

        date_key INT PRIMARY KEY,          -- YYYYMMDD
        [date] DATE NOT NULL,

        -- Calendar
        [year] SMALLINT NOT NULL,
        [quarter] TINYINT NOT NULL,
        [month] TINYINT NOT NULL,
        month_name NVARCHAR(20) NOT NULL,  -- German, e.g. Dezember
        year_month CHAR(7) NOT NULL,       -- YYYY-MM
        iso_week TINYINT NOT NULL,
        day_of_week TINYINT NOT NULL,      -- 1 = Monday ... 7 = Sunday
        day_name NVARCHAR(20) NOT NULL,    -- German, e.g. Montag
        is_weekend BIT NOT NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.DIM_CHANNEL
-- One row represents one marketing channel, named like GA4's
-- default channel groups, so orders and GA4 visits can be compared
-- ============================================================

IF OBJECT_ID('mart.dim_channel', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_channel (

        channel_key INT PRIMARY KEY,       -- fixed numbers, -1 = Unassigned
        channel NVARCHAR(50) NOT NULL,     -- GA4 channel group name
        is_paid BIT NOT NULL,              -- 1 = paid advertising

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.DIM_CAMPAIGN
-- One row represents one Google Ads campaign
-- ============================================================

IF OBJECT_ID('mart.dim_campaign', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_campaign (

        campaign_key BIGINT PRIMARY KEY,   -- Google Ads campaign ID; -1 = no campaign
        campaign_name NVARCHAR(255) NOT NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.DIM_CATEGORY
-- One row represents one product category (flattened tree)
-- ============================================================

IF OBJECT_ID('mart.dim_category', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_category (

        category_key BIGINT PRIMARY KEY,   -- WooCommerce category ID
        category_name NVARCHAR(255) NOT NULL,
        category_level NVARCHAR(10) NOT NULL,  -- main, sub

        -- Flattened tree (BR-CAT-01)
        main_category_key BIGINT NOT NULL,
        main_category NVARCHAR(255) NOT NULL,
        subcategory NVARCHAR(255) NULL,    -- NULL for a main category
                                           -- labels (Geschenke, Neuheiten, Uncategorized) are not loaded (BR-CAT-02)

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.DIM_PRODUCT
-- One row represents one WooCommerce product
-- ============================================================

IF OBJECT_ID('mart.dim_product', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_product (

        product_key BIGINT PRIMARY KEY,    -- WooCommerce product ID (BR-PRD-01)

        -- Product information
        product_name NVARCHAR(255) NOT NULL,
        slug NVARCHAR(255) NULL,           -- links to GA4 and Search Console
        product_type NVARCHAR(50) NULL,    -- simple, variable, ...
        status NVARCHAR(50) NULL,
        is_published BIT NOT NULL,         -- BR-PRD-02
        sku NVARCHAR(100) NULL,
        brand NVARCHAR(100) NULL,

        -- Main category (BR-CAT-03)
        main_category_key BIGINT NOT NULL,
        main_category NVARCHAR(255) NOT NULL,

        -- Current prices, gross (variable products: "from" price, BR-PRD-03)
        price DECIMAL(10,2) NULL,
        regular_price DECIMAL(10,2) NULL,
        sale_price DECIMAL(10,2) NULL,

        stock_quantity INT NULL,
        date_created DATETIME2 NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.DIM_CUSTOMER
-- One row represents one customer (= one billing e-mail, BR-CUS-01)
-- No e-mail, names or addresses (BR-PRV-01)
-- ============================================================

IF OBJECT_ID('mart.dim_customer', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_customer (

        customer_key INT PRIMARY KEY,      -- 1, 2, 3 ... by first order (BR-CUS-02)
        customer_number NVARCHAR(10) NOT NULL,  -- display: K00001

        has_account BIT NOT NULL,          -- BR-CUS-03
        country CHAR(2) NULL,              -- billing country of the latest order

        -- First and latest completed order (NULL = never bought)
        first_order_date_key INT NULL,
        last_order_date_key INT NULL,

        -- Purchase behaviour (completed orders only)
        order_count INT NOT NULL,                  -- number of sales
        is_repeat_customer BIT NOT NULL,           -- 1 = more than one sale
        acquisition_channel NVARCHAR(50) NULL,     -- channel of the first sale

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_ORDERS
-- One row represents one order (all statuses; is_sale marks sales)
-- ============================================================

IF OBJECT_ID('mart.fact_orders', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_orders (

        order_id BIGINT PRIMARY KEY,

        -- Keys
        order_date_key INT NOT NULL,       -- date placed (BR-ORD-06)
        completed_date_key INT NULL,       -- date completed = shipped since 2026-12-08 (BR-ORD-02)
        customer_key INT NOT NULL,
        channel_key INT NOT NULL,          -- -1 = Unassigned
        campaign_key BIGINT NOT NULL,      -- Google Ads campaign, -1 = none (BR-MKT-04)

        -- Status
        status NVARCHAR(50) NOT NULL,
        is_sale BIT NOT NULL,              -- completed only (BR-ORD-02)
        customer_order_number INT NULL,    -- 1 = first sale of this customer

        -- Attribution
        source_type NVARCHAR(50) NULL,
        utm_source NVARCHAR(255) NULL,
        utm_medium NVARCHAR(255) NULL,
        utm_campaign NVARCHAR(255) NULL,
        device_type NVARCHAR(50) NULL,
        payment_method NVARCHAR(100) NULL,

        -- Amounts in EUR
        item_count INT NOT NULL,
        quantity INT NOT NULL,
        net_revenue DECIMAL(10,2) NOT NULL,    -- net, after discount, no shipping (BR-ORD-03)
        discount_net DECIMAL(10,2) NOT NULL,
        shipping_charged DECIMAL(10,2) NOT NULL,   -- charged to the customer, net
        tax_total DECIMAL(10,2) NOT NULL,
        order_total DECIMAL(10,2) NOT NULL,    -- gross, as paid
        is_vat_corrected BIT NOT NULL,         -- 1 = booked without VAT by mistake, net recalculated (BR-ORD-07)
        payment_fee DECIMAL(10,2) NULL,        -- charged by PayPal/Stripe/WooPayments, no VAT; NULL = not stored (BR-CST-13)

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_ORDER_ITEMS
-- One row represents one product line of an order
-- ============================================================

IF OBJECT_ID('mart.fact_order_items', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_order_items (

        item_id BIGINT PRIMARY KEY,
        order_id BIGINT NOT NULL,

        -- Keys
        order_date_key INT NOT NULL,
        customer_key INT NOT NULL,
        product_key BIGINT NOT NULL,       -- -1 = deleted product (BR-PRD-04)
        variation_id BIGINT NULL,
        item_name NVARCHAR(255) NULL,      -- product name at the time of purchase

        is_sale BIT NOT NULL,

        -- Amounts in EUR, net
        quantity INT NOT NULL,
        unit_price_net DECIMAL(18,8) NULL,
        revenue_before_discount DECIMAL(10,2) NOT NULL,
        discount_net DECIMAL(10,2) NOT NULL,
        net_revenue DECIMAL(10,2) NOT NULL,
        tax DECIMAL(10,2) NOT NULL,
        is_vat_corrected BIT NOT NULL,     -- as in fact_orders (BR-ORD-07)

        -- Purchase cost and margin, net (NULL = no cost in WooCommerce, BR-CST-02/06)
        cogs_net DECIMAL(10,2) NULL,       -- cost per unit × quantity (BR-CST-01/03)
        gross_margin DECIMAL(10,2) NULL,   -- net_revenue − cogs_net

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_WEB_DAILY
-- One row represents one day per channel (GA4 sessions)
-- ============================================================

IF OBJECT_ID('mart.fact_web_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_web_daily (

        date_key INT NOT NULL,
        channel_key INT NOT NULL,          -- GA4 channel group → dim_channel (BR-MKT-07)

        sessions INT NOT NULL,
        engaged_sessions INT NOT NULL,
        total_users INT NOT NULL,          -- per day; not additive across days
        new_users INT NOT NULL,
        page_views INT NOT NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_web_daily PRIMARY KEY (date_key, channel_key)

    );

END;


-- ============================================================
-- MART.FACT_AD_SPEND_DAILY
-- One row represents one day per Google Ads campaign
-- ============================================================

IF OBJECT_ID('mart.fact_ad_spend_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_ad_spend_daily (

        date_key INT NOT NULL,
        campaign_key BIGINT NOT NULL,

        ad_cost DECIMAL(18,6) NOT NULL,    -- EUR, all decimals as delivered
        ad_clicks INT NOT NULL,
        ad_impressions INT NOT NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_ad_spend_daily PRIMARY KEY (date_key, campaign_key)

    );

END;


-- ============================================================
-- MART.FACT_SHIPPING_MONTHLY
-- One row represents one month: DHL cost vs. shipping paid by
-- customers (BR-CST-08); orders by order month
-- ============================================================

IF OBJECT_ID('mart.fact_shipping_monthly', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_shipping_monthly (

        month_key INT NOT NULL,                     -- first day of the month, e.g. 20261101 (refers to dim_date)

        parcels INT NOT NULL,                       -- DHL parcels by drop-off month
        dhl_cost_net DECIMAL(10,2) NULL,            -- all DHL costs incl. flat fee; NULL = no invoice yet (BR-CST-10)
        dhl_vat DECIMAL(10,2) NULL,                 -- sum rounded to cents (BR-CST-15)

        shipped_orders INT NOT NULL,                -- sales by order month
        shipping_revenue_net DECIMAL(10,2) NOT NULL,-- shipping paid by customers, net
        shipping_result DECIMAL(10,2) NULL,         -- revenue - DHL cost; NULL = no invoice yet

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_shipping_monthly PRIMARY KEY (month_key)

    );

END;


-- Check: eleven mart tables should be listed
SELECT name
FROM sys.tables
WHERE schema_id = SCHEMA_ID('mart')
ORDER BY name;
