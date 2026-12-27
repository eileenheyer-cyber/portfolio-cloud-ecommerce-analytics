-- ============================================================
-- MART TABLES
-- Star schema for Power BI (stage 1c: sales, refunds, channels, web traffic, ad cost, funnel, email).
--
-- Rules for the mart layer:
--   * tables, filled by mart.usp_load_mart (05) as a full refresh
--   * business rules live here (rule IDs BR-…, catalog kept privately)
--   * no foreign keys: they would block TRUNCATE in the full refresh
--   * key -1 = unknown member (deleted product, missing e-mail, ...)
--
-- The mart holds no data of its own: this script drops and recreates
-- all tables, so a column change only needs a rerun of 04, then 05.
-- Only exception: mart.fact_stock_daily keeps its history and is never
-- dropped here (D141).
-- ============================================================


-- ============================================================
-- DROP (children first)
-- ============================================================

DROP TABLE IF EXISTS mart.fact_refund_items;   -- replaced by fact_refunds (2026-12-17)
DROP TABLE IF EXISTS mart.fact_refunds;
DROP TABLE IF EXISTS mart.fact_funnel_daily;
DROP TABLE IF EXISTS mart.fact_email_campaigns;
DROP TABLE IF EXISTS mart.fact_operating_costs;
DROP TABLE IF EXISTS mart.fact_shipping_monthly;
DROP TABLE IF EXISTS mart.fact_search_daily;
DROP TABLE IF EXISTS mart.fact_landing_page_daily;
DROP TABLE IF EXISTS mart.fact_ad_spend_daily;
DROP TABLE IF EXISTS mart.fact_web_daily;
DROP TABLE IF EXISTS mart.fact_order_items;
DROP TABLE IF EXISTS mart.fact_orders;
DROP TABLE IF EXISTS mart.dim_customer;
DROP TABLE IF EXISTS mart.dim_product;
DROP TABLE IF EXISTS mart.dim_category;
DROP TABLE IF EXISTS mart.dim_campaign;
DROP TABLE IF EXISTS mart.dim_channel;
DROP TABLE IF EXISTS mart.dim_cost_category;
DROP TABLE IF EXISTS mart.dim_funnel_step;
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

        -- Actual run time: days with ad impressions (no planned dates in GA4, D123)
        first_active_date DATE NULL,       -- first day with impressions; NULL = never delivered
        last_active_date DATE NULL,        -- last day with impressions so far
        active_days INT NOT NULL,          -- days with impressions (gaps not counted)
        inactive_days INT NOT NULL,        -- days without impressions between first and last day (pauses, outages)
        campaign_status NVARCHAR(20) NOT NULL, -- running / ended / never delivered / n/a (set at load time)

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
        brand NVARCHAR(100) NULL,
        main_category NVARCHAR(255) NOT NULL,  -- star schema: category as a column, no link to dim_category (BR-CAT-03)

        -- Status today, as a filter (BR-PRD-02)
        is_in_shop BIT NOT NULL,           -- 1 = published, customers can see and buy it

        created_date DATE NULL,            -- created in WooCommerce (can be before it went live)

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

        has_account BIT NOT NULL,          -- BR-CUS-03
        country CHAR(2) NULL,              -- billing country of the latest order

        -- Purchase behaviour (completed orders only; counts and last purchase are measures in Power BI)
        first_purchase_date DATE NULL,             -- first sale, basis for cohorts; NULL = never bought
        is_repeat_customer BIT NOT NULL,           -- 1 = more than one sale (today's state)
        acquisition_channel NVARCHAR(50) NULL,     -- channel of the first sale

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_ORDERS
-- One row represents one order (all statuses; is_sale marks orders with revenue)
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
        is_sale BIT NOT NULL,              -- revenue: completed, processing, on-hold, refunded (BR-ORD-02)
        is_valid_order BIT NOT NULL,       -- order counts: is_sale or cancelled (BR-ORD-02, D110)
        is_shipped BIT NOT NULL,           -- completed or refunded (BR-ORD-09)
        customer_order_number INT NULL,    -- 1 = first sale of this customer

        -- Attribution (the channel is in channel_key)
        utm_source NVARCHAR(255) NULL,     -- e.g. google, mailpoet
        email_campaign NVARCHAR(255) NULL, -- newsletter name, Email channel only
        device_type NVARCHAR(50) NULL,
        payment_method NVARCHAR(100) NULL, -- readable name: PayPal, Karte, Klarna, Apple Pay (BR-ORD-08)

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
        variation_key BIGINT NOT NULL DEFAULT 0,   -- sold variant (e.g. sock size), 0 = no variant (D142)
        channel_key INT NOT NULL,          -- channel of the order (BR-MKT-07)
        campaign_key BIGINT NOT NULL,      -- campaign of the order, -1 = no campaign (BR-MKT-04)

        is_sale BIT NOT NULL,              -- as in fact_orders (BR-ORD-02)
        is_shipped BIT NOT NULL,           -- as in fact_orders (BR-ORD-09)

        -- Amounts in EUR, net
        quantity INT NOT NULL,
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
-- MART.FACT_REFUNDS
-- One row represents one part of a refund: a refunded product
-- line, the refunded shipping, or an amount on no line ("other").
-- Deducted from revenue in the refund month (BR-ORD-05);
-- a refund on a shipped order is a return (BR-ORD-09).
-- Revenue deduction = net of product and other rows (shipping is
-- not revenue, BR-ORD-03). Number of refunds = COUNT(DISTINCT refund_id).
-- ============================================================

IF OBJECT_ID('mart.fact_refunds', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_refunds (

        refund_id BIGINT NOT NULL,
        line_type NVARCHAR(10) NOT NULL,   -- product, shipping or other
        refund_item_id BIGINT NOT NULL,    -- WooCommerce refund line; 0 = shipping or other
        order_id BIGINT NOT NULL,
        item_id BIGINT NULL,               -- refunded order line (fact_order_items); NULL = shipping or other

        -- Keys
        refund_date_key INT NOT NULL,      -- date of the refund: the month it is deducted (BR-ORD-05)
        order_date_key INT NOT NULL,       -- date the order was placed
        customer_key INT NOT NULL,
        channel_key INT NOT NULL,          -- channel of the order
        product_key BIGINT NOT NULL,       -- -1 = deleted product or no product (shipping, other)
        variation_key BIGINT NOT NULL DEFAULT 0,   -- refunded variant, 0 = no variant (D142)

        -- Status
        refund_type NVARCHAR(20) NULL,     -- full or partial
        is_revenue_deduction BIT NOT NULL, -- 1 = order has revenue (is_sale); 0 = e.g. cancelled, nothing to deduct
        is_return BIT NOT NULL,            -- 1 = order was shipped (BR-ORD-09)
        is_payment_refunded BIT NULL,      -- 1 = paid back through the payment provider, 0 = by hand

        -- Amounts in EUR, positive = refunded; net + tax = amount paid back
        quantity INT NOT NULL,             -- returned units (0 for shipping and other)
        net_refund DECIMAL(10,2) NOT NULL,
        tax DECIMAL(10,2) NOT NULL,

        -- Cost of returned goods (back to stock), net (accounting: reduces COGS):
        -- refunded units × cost per unit of the order line (BR-CST-03); NULL = no cost known
        cogs_net DECIMAL(10,2) NULL,

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_refunds PRIMARY KEY (refund_id, line_type, refund_item_id)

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
-- MART.FACT_SEARCH_DAILY
-- One row represents one day per Google search type
-- (Search Console site totals, unpaid search results only)
-- ============================================================

IF OBJECT_ID('mart.fact_search_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_search_daily (

        date_key INT NOT NULL,
        search_type NVARCHAR(20) NOT NULL, -- web, image, ...; positions differ a lot, so filter on one type

        clicks INT NOT NULL,
        impressions INT NOT NULL,
        avg_position FLOAT NOT NULL,       -- of this day, 1 = top; never sum or average it
        weighted_position FLOAT NOT NULL,  -- avg_position × impressions; period average = SUM ÷ SUM(impressions) (D60)

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_search_daily PRIMARY KEY (date_key, search_type)

    );

END;


-- ============================================================
-- MART.FACT_LANDING_PAGE_DAILY
-- One row represents one day per landing page (first page of a
-- visit): visits from GA4, sales from WooCommerce by order date
-- ============================================================

IF OBJECT_ID('mart.fact_landing_page_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_landing_page_daily (

        date_key INT NOT NULL,
        landing_page NVARCHAR(400) NOT NULL,  -- path without domain, e.g. /brand/taith; (not set) = unknown
        is_shop_page BIT NOT NULL,            -- 0 = WordPress login or unknown page: leave out when comparing pages

        sessions INT NOT NULL,                -- GA4, only visitors who accepted cookies
        engaged_sessions INT NOT NULL,
        sales_orders INT NOT NULL,            -- sales only (BR-ORD-02)
        net_revenue DECIMAL(10,2) NOT NULL,   -- net sales before sales returns

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_landing_page_daily PRIMARY KEY (date_key, landing_page)

    );

END;


-- ============================================================
-- MART.DIM_FUNNEL_STEP
-- One row represents one step of the purchase funnel (D111):
-- visit → add to cart → checkout started from GA4, order from WooCommerce
-- ============================================================

IF OBJECT_ID('mart.dim_funnel_step', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_funnel_step (

        funnel_step_key INT PRIMARY KEY,   -- fixed numbers = order of the steps (sort by this)
        funnel_step NVARCHAR(50) NOT NULL, -- label for reports
        source NVARCHAR(50) NOT NULL,      -- what is counted: GA4 sessions or WooCommerce orders
        ga4_event_name NVARCHAR(100) NULL, -- GA4 event behind the step; NULL = WooCommerce

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_FUNNEL_DAILY
-- One row represents one day per channel and funnel step.
-- Starts 2026-01-26, the first day all GA4 steps were tracked.
-- GA4 steps count consenting visitors only, the order step counts
-- every order: on single days orders can exceed checkout sessions
-- ============================================================

IF OBJECT_ID('mart.fact_funnel_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_funnel_daily (

        date_key INT NOT NULL,
        channel_key INT NOT NULL,          -- GA4 channel group / order attribution → dim_channel (BR-MKT-07)
        funnel_step_key INT NOT NULL,      -- → dim_funnel_step

        step_count INT NOT NULL,           -- sessions with the step (GA4) or valid orders (WooCommerce, D110)

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_funnel_daily PRIMARY KEY (date_key, channel_key, funnel_step_key)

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

        shipped_orders INT NOT NULL,                -- completed or refunded orders by order month (BR-ORD-09)
        customer_paid_shipping_net DECIMAL(10,2) NOT NULL, -- part of the shipping paid by customers
        shop_paid_shipping_net DECIMAL(10,2) NULL,  -- DHL cost - customer part; NULL = no invoice yet

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_shipping_monthly PRIMARY KEY (month_key)

    );

END;


-- Check: twelve mart tables should be listed
SELECT name
FROM sys.tables
WHERE schema_id = SCHEMA_ID('mart')
ORDER BY name;


-- ============================================================
-- MART.DIM_COST_CATEGORY
-- One row represents one category of operating costs
-- ============================================================

IF OBJECT_ID('mart.dim_cost_category', 'U') IS NULL
BEGIN

    CREATE TABLE mart.dim_cost_category (

        cost_category_key INT PRIMARY KEY,     -- fixed numbers, -1 = unknown
        cost_category NVARCHAR(50) NOT NULL,   -- German label for reports
        source_category NVARCHAR(20) NOT NULL, -- name in staging

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_OPERATING_COSTS
-- One row represents one cost document per month it covers:
-- a yearly subscription has 12 rows, everything else one (D131).
-- Not in here: goods (COGS), DHL, ads, payment fees
-- ============================================================

IF OBJECT_ID('mart.fact_operating_costs', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_operating_costs (

        document_id NVARCHAR(20) NOT NULL,     -- document in the accounting register; MANUAL-… = no invoice
        month_key INT NOT NULL,                -- first day of the month the cost counts for (refers to dim_date)
        cost_category_key INT NOT NULL,

        supplier NVARCHAR(100) NOT NULL,
        invoice_date_key INT NOT NULL,
        spread_months INT NOT NULL,            -- 12 = yearly subscription, 1 = month of the invoice

        net_cost DECIMAL(10,2) NOT NULL,       -- EUR, share of this month

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_operating_costs PRIMARY KEY (document_id, month_key)

    );

END;


-- ============================================================
-- MART.FACT_EMAIL_CAMPAIGNS
-- One row represents one newsletter (utm_campaign slug) with its
-- email funnel: sent → opened → clicked (MailPoet
-- endpoint) → visits (GA4) → orders (WooCommerce), D134.
-- Totals only, no subscriber data (BR-PRV-01)
-- ============================================================

IF OBJECT_ID('mart.fact_email_campaigns', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_email_campaigns (

        campaign NVARCHAR(255) PRIMARY KEY,    -- utm_campaign slug, lower case; mailpoet-<id> = no slug
        send_date_key INT NULL,                -- refers to dim_date; NULL = not in the MailPoet CSV

        -- MailPoet totals; NULL = newsletter not in the MailPoet CSV
        sent INT NULL,                         -- recipients
        tracked INT NULL,                      -- recipients sent with tracking: base for open and click rate
        opened INT NULL,                       -- unique opens (too high: Apple Mail opens every mail)
        clicked INT NULL,                      -- unique clicks: the reliable email step

        -- From the shop side
        sessions INT NOT NULL,                 -- GA4 sessions, Email channel (consenting visitors only)
        valid_orders INT NOT NULL,             -- orders that count (D110)
        sales_orders INT NOT NULL,             -- orders with revenue (BR-ORD-02)
        net_revenue DECIMAL(10,2) NOT NULL,    -- EUR, net revenue of the sales, before sales returns

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- MART.FACT_STOCK_DAILY
-- One row represents one product or variant in the shop on one day:
-- stock, cost and price of that day (D141, D142).
-- Variants that share one stock number are one row (variation_key 0).
-- Raw only holds the latest product file, so this table collects
-- the history: usp_load_mart replaces the current day only.
-- Lost days can be reloaded from the lake: function_app/extract/stock_history.py
-- ============================================================

IF OBJECT_ID('mart.fact_stock_daily', 'U') IS NULL
BEGIN

    CREATE TABLE mart.fact_stock_daily (

        date_key INT NOT NULL,                 -- refers to dim_date
        product_key BIGINT NOT NULL,           -- refers to dim_product
        variation_key BIGINT NOT NULL DEFAULT 0,   -- WooCommerce variation ID, 0 = no variant
        variant NVARCHAR(100) NULL,            -- e.g. 36-40, Schwarz; NULL = no variant

        stock_quantity INT NULL,               -- units in stock; NULL = stock not managed in WooCommerce
        unit_cost DECIMAL(12,4) NULL,          -- EUR net; NULL = not filled in
        price DECIMAL(10,2) NULL,              -- EUR incl. VAT, price of the day (sale price if on sale)

        loaded_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_fact_stock_daily PRIMARY KEY (date_key, product_key, variation_key)

    );

END;
