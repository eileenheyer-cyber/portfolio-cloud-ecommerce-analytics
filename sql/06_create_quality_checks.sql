-- ============================================================
-- DATA QUALITY CHECKS
-- dq.usp_run_checks runs after the loads and records every
-- result in dq.check_results. An error-level failure ends the
-- procedure with an error, so the Data Factory run fails:
--   @stage = 'raw'  : after the raw loads, before the mart load
--                     (an error stops the mart load → the mart keeps
--                     the previous day's state)
--   @stage = 'mart' : after the mart load
--
-- Not checked here because constraints already enforce it:
--   duplicate / NULL keys in raw (13 of 15 tables have a primary key)
--   duplicate / NULL keys in the mart (primary keys in 04)
-- ============================================================


-- ============================================================
-- SCHEMA
-- ============================================================

IF SCHEMA_ID('dq') IS NULL
    EXEC('CREATE SCHEMA dq');
GO


-- ============================================================
-- DQ.CHECK_RESULTS
-- One row represents one check of one run
-- ============================================================

IF OBJECT_ID('dq.check_results', 'U') IS NULL
BEGIN

    CREATE TABLE dq.check_results (

        result_id BIGINT IDENTITY PRIMARY KEY,
        run_id NVARCHAR(100) NOT NULL,         -- Data Factory run ID
        stage NVARCHAR(10) NOT NULL,           -- raw, mart
        check_name NVARCHAR(100) NOT NULL,
        object_name NVARCHAR(200) NOT NULL,    -- table or view checked
        severity NVARCHAR(10) NOT NULL,        -- error, warning
        status NVARCHAR(10) NOT NULL,          -- ok, warning, error
        actual_value DECIMAL(18,2) NULL,
        threshold DECIMAL(18,2) NULL,
        details NVARCHAR(400) NULL,
        checked_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;


-- ============================================================
-- DQ.ROW_COUNT_HISTORY
-- One row represents the row count of one raw table in one run
-- ============================================================

IF OBJECT_ID('dq.row_count_history', 'U') IS NULL
BEGIN

    CREATE TABLE dq.row_count_history (

        history_id BIGINT IDENTITY PRIMARY KEY,
        run_id NVARCHAR(100) NOT NULL,
        object_name NVARCHAR(200) NOT NULL,
        row_count INT NOT NULL,
        last_loaded_at DATETIME2 NULL,         -- MAX(loaded_at) of the table
        counted_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()

    );

END;
GO


-- ============================================================
-- DQ.USP_RUN_CHECKS
-- ============================================================

CREATE OR ALTER PROCEDURE dq.usp_run_checks
    @stage NVARCHAR(10),                      -- raw, mart
    @run_id NVARCHAR(100) = NULL               -- Data Factory passes @pipeline().RunId
AS
BEGIN

    SET NOCOUNT ON;

    -- Thresholds (change here)
    DECLARE @max_drop_pct     DECIMAL(5,2) = 10;   -- fewer rows than last run → error
    DECLARE @max_age_hours    INT = 30;            -- raw table older → error
    DECLARE @ga4_max_lag_days INT = 3;             -- newest GA4 day older → warning (normal: 2)
    DECLARE @gsc_max_lag_days INT = 5;             -- newest GSC day older → warning (normal: 3)
    DECLARE @tolerance        DECIMAL(5,2) = 0.01; -- totals: staging vs. mart, in EUR
    DECLARE @order_tolerance  DECIMAL(5,2) = 0.05; -- per order: tax is rounded per line

    DECLARE @today DATE = CAST(SYSUTCDATETIME() AS DATE);
    SET @run_id = COALESCE(@run_id, CONVERT(NVARCHAR(100), NEWID()));

    CREATE TABLE #results (
        check_name NVARCHAR(100), object_name NVARCHAR(200), severity NVARCHAR(10),
        failed BIT, actual_value DECIMAL(18,2), threshold DECIMAL(18,2), details NVARCHAR(400)
    );


    -- ########################################################
    -- STAGE RAW
    -- ########################################################

    IF @stage = 'raw'
    BEGIN

        -- Row count and last load time of every raw table
        CREATE TABLE #counts (object_name NVARCHAR(200), row_count INT, last_loaded_at DATETIME2);

        INSERT INTO #counts
                  SELECT 'raw.woocommerce_orders',             COUNT(*), MAX(loaded_at) FROM raw.woocommerce_orders
        UNION ALL SELECT 'raw.woocommerce_order_items',        COUNT(*), MAX(loaded_at) FROM raw.woocommerce_order_items
        UNION ALL SELECT 'raw.woocommerce_order_meta',         COUNT(*), MAX(loaded_at) FROM raw.woocommerce_order_meta
        UNION ALL SELECT 'raw.woocommerce_products',           COUNT(*), MAX(loaded_at) FROM raw.woocommerce_products
        UNION ALL SELECT 'raw.woocommerce_variations',         COUNT(*), MAX(loaded_at) FROM raw.woocommerce_variations
        UNION ALL SELECT 'raw.woocommerce_categories',         COUNT(*), MAX(loaded_at) FROM raw.woocommerce_categories
        UNION ALL SELECT 'raw.woocommerce_product_categories', COUNT(*), MAX(loaded_at) FROM raw.woocommerce_product_categories
        UNION ALL SELECT 'raw.woocommerce_refunds',            COUNT(*), MAX(loaded_at) FROM raw.woocommerce_refunds
        UNION ALL SELECT 'raw.woocommerce_refund_items',       COUNT(*), MAX(loaded_at) FROM raw.woocommerce_refund_items
        UNION ALL SELECT 'raw.ga4_daily_traffic',              COUNT(*), MAX(loaded_at) FROM raw.ga4_daily_traffic
        UNION ALL SELECT 'raw.ga4_daily_events',               COUNT(*), MAX(loaded_at) FROM raw.ga4_daily_events
        UNION ALL SELECT 'raw.ga4_landing_pages',              COUNT(*), MAX(loaded_at) FROM raw.ga4_landing_pages
        UNION ALL SELECT 'raw.ga4_page_events',                COUNT(*), MAX(loaded_at) FROM raw.ga4_page_events
        UNION ALL SELECT 'raw.ga4_audience',                   COUNT(*), MAX(loaded_at) FROM raw.ga4_audience
        UNION ALL SELECT 'raw.ga4_google_ads_daily',           COUNT(*), MAX(loaded_at) FROM raw.ga4_google_ads_daily
        UNION ALL SELECT 'raw.ga4_funnel_sessions',            COUNT(*), MAX(loaded_at) FROM raw.ga4_funnel_sessions
        UNION ALL SELECT 'raw.gsc_search_performance',         COUNT(*), MAX(loaded_at) FROM raw.gsc_search_performance
        UNION ALL SELECT 'raw.gsc_daily_totals',               COUNT(*), MAX(loaded_at) FROM raw.gsc_daily_totals
        UNION ALL SELECT 'raw.dhl_parcels',                    COUNT(*), MAX(loaded_at) FROM raw.dhl_parcels;

        -- raw.operating_costs is left out on purpose: it holds only checked invoices and may be
        -- empty or shrink; that must not stop the mart (warning no_operating_costs instead)
        -- raw.woocommerce_stock_history is left out too: a failed step only leaves days empty (D146)
        -- raw.email_campaigns is left out too: its extract may fail without stopping
        -- the run (warning email_campaign_not_in_csv shows missing ones)

        -- Empty table (e.g. a copy step failed after emptying it)
        INSERT INTO #results
        SELECT 'empty_table', object_name, 'error',
               CASE WHEN row_count = 0 THEN 1 ELSE 0 END,
               row_count, 1, 'rows in the table'
        FROM #counts;

        -- Table freshness: loaded within the last @max_age_hours
        INSERT INTO #results
        SELECT 'table_freshness', object_name, 'error',
               CASE WHEN last_loaded_at IS NULL
                      OR DATEDIFF(HOUR, last_loaded_at, SYSUTCDATETIME()) > @max_age_hours
                    THEN 1 ELSE 0 END,
               DATEDIFF(HOUR, last_loaded_at, SYSUTCDATETIME()), @max_age_hours,
               'hours since the last load'
        FROM #counts;

        -- Unexpected drop compared with the previous run
        INSERT INTO #results
        SELECT 'row_count_drop', c.object_name, 'error',
               CASE WHEN p.row_count > 0
                     AND (p.row_count - c.row_count) * 100.0 / p.row_count > @max_drop_pct
                    THEN 1 ELSE 0 END,
               CASE WHEN p.row_count > 0 THEN (p.row_count - c.row_count) * 100.0 / p.row_count END,
               @max_drop_pct,
               CASE WHEN p.row_count IS NULL THEN 'no previous run'
                    ELSE CONCAT('% fewer rows than last run (', p.row_count, ' -> ', c.row_count, ')') END
        FROM #counts AS c
        OUTER APPLY (SELECT TOP 1 h.row_count
                     FROM dq.row_count_history AS h
                     WHERE h.object_name = c.object_name
                     ORDER BY h.counted_at DESC) AS p;

        -- Source freshness: newest day in the reports
        INSERT INTO #results
        SELECT 'source_freshness', 'staging.ga4_daily_traffic', 'warning',
               CASE WHEN DATEDIFF(DAY, MAX(report_date), @today) > @ga4_max_lag_days THEN 1 ELSE 0 END,
               DATEDIFF(DAY, MAX(report_date), @today), @ga4_max_lag_days,
               'days since the newest GA4 day'
        FROM staging.ga4_daily_traffic;

        INSERT INTO #results
        SELECT 'source_freshness', 'staging.gsc_search_performance', 'warning',
               CASE WHEN DATEDIFF(DAY, MAX(report_date), @today) > @gsc_max_lag_days THEN 1 ELSE 0 END,
               DATEDIFF(DAY, MAX(report_date), @today), @gsc_max_lag_days,
               'days since the newest Search Console day'
        FROM staging.gsc_search_performance;

        -- Duplicate grain in the only raw source without a primary key
        INSERT INTO #results
        SELECT 'duplicate_keys', 'staging.gsc_search_performance', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'key combinations that occur more than once'
        FROM (SELECT report_date, query, page, country, device, search_type
              FROM staging.gsc_search_performance
              GROUP BY report_date, query, page, country, device, search_type
              HAVING COUNT(*) > 1) AS d;

        -- Keep the counts for the next run's comparison
        INSERT INTO dq.row_count_history (run_id, object_name, row_count, last_loaded_at)
        SELECT @run_id, object_name, row_count, last_loaded_at
        FROM #counts;

    END;


    -- ########################################################
    -- STAGE MART
    -- ########################################################

    IF @stage = 'mart'
    BEGIN

        -- Reconciliation: orders, staging = mart
        INSERT INTO #results
        SELECT 'order_count', 'mart.fact_orders', 'error',
               CASE WHEN s.n <> m.n THEN 1 ELSE 0 END, m.n - s.n, 0,
               CONCAT('staging ', s.n, ', mart ', m.n)
        FROM (SELECT COUNT(*) AS n FROM staging.woocommerce_orders) AS s
        CROSS JOIN (SELECT COUNT(*) AS n FROM mart.fact_orders) AS m;

        -- Reconciliation: amount paid, staging = mart
        INSERT INTO #results
        SELECT 'order_total', 'mart.fact_orders', 'error',
               CASE WHEN ABS(s.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - s.v, @tolerance,
               CONCAT('staging ', s.v, ' EUR, mart ', m.v, ' EUR')
        FROM (SELECT COALESCE(SUM(total), 0) AS v FROM staging.woocommerce_orders) AS s
        CROSS JOIN (SELECT COALESCE(SUM(order_total), 0) AS v FROM mart.fact_orders) AS m;

        -- Reconciliation: line totals, staging = mart
        -- (VAT-corrected lines: staging holds gross = mart net + tax, BR-ORD-07)
        INSERT INTO #results
        SELECT 'net_revenue', 'mart.fact_order_items', 'error',
               CASE WHEN ABS(s.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - s.v, @tolerance,
               CONCAT('staging ', s.v, ' EUR, mart ', m.v, ' EUR')
        FROM (SELECT COALESCE(SUM(total), 0) AS v FROM staging.woocommerce_order_items) AS s
        CROSS JOIN (SELECT COALESCE(SUM(net_revenue + CASE WHEN is_vat_corrected = 1 THEN tax ELSE 0 END), 0) AS v
                    FROM mart.fact_order_items) AS m;

        -- Reconciliation: refunds, staging = mart (a refund whose order is missing would drop out)
        INSERT INTO #results
        SELECT 'refund_count', 'mart.fact_refunds', 'error',
               CASE WHEN s.n <> m.n THEN 1 ELSE 0 END, m.n - s.n, 0,
               CONCAT('staging ', s.n, ', mart ', m.n)
        FROM (SELECT COUNT(*) AS n FROM staging.woocommerce_refunds) AS s
        CROSS JOIN (SELECT COUNT(DISTINCT refund_id) AS n FROM mart.fact_refunds) AS m;

        INSERT INTO #results
        SELECT 'refund_total', 'mart.fact_refunds', 'error',
               CASE WHEN ABS(s.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - s.v, @tolerance,
               CONCAT('staging ', s.v, ' EUR, mart ', m.v, ' EUR')
        FROM (SELECT COALESCE(SUM(amount), 0) AS v FROM staging.woocommerce_refunds) AS s
        CROSS JOIN (SELECT COALESCE(SUM(net_refund + tax), 0) AS v FROM mart.fact_refunds) AS m;

        -- Refund amount not covered by its lines and shipping (converted with the order's net share, BR-ORD-05)
        INSERT INTO #results
        SELECT 'unallocated_refund', 'mart.fact_refunds', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'refund parts on no line or shipping (net estimated with the order''s net share)'
        FROM mart.fact_refunds
        WHERE line_type = N'other';

                -- Per order: net revenue + shipping + tax = amount paid (fees would break it)
        INSERT INTO #results
        SELECT 'order_balance', 'mart.fact_orders', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'orders where net_revenue + shipping_charged + tax_total <> order_total'
        FROM mart.fact_orders
        WHERE ABS(net_revenue + shipping_charged + tax_total - order_total) > @order_tolerance;

        -- Reconciliation: GA4 sessions and ad cost, staging = mart
        INSERT INTO #results
        SELECT 'sessions', 'mart.fact_web_daily', 'error',
               CASE WHEN s.v <> m.v THEN 1 ELSE 0 END, m.v - s.v, 0,
               CONCAT('staging ', s.v, ', mart ', m.v)
        FROM (SELECT COALESCE(SUM(sessions), 0) AS v FROM staging.ga4_daily_traffic) AS s
        CROSS JOIN (SELECT COALESCE(SUM(sessions), 0) AS v FROM mart.fact_web_daily) AS m;

        INSERT INTO #results
        SELECT 'ad_cost', 'mart.fact_ad_spend_daily', 'error',
               CASE WHEN ABS(s.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - s.v, @tolerance,
               CONCAT('staging ', CAST(s.v AS DECIMAL(10,2)), ' EUR, mart ', CAST(m.v AS DECIMAL(10,2)), ' EUR')
        FROM (SELECT COALESCE(SUM(ad_cost), 0) AS v FROM staging.ga4_google_ads_daily) AS s
        CROSS JOIN (SELECT COALESCE(SUM(ad_cost), 0) AS v FROM mart.fact_ad_spend_daily) AS m;

        -- Reconciliation: funnel from 2026-01-26, GA4 sessions = staging, orders = valid orders
        INSERT INTO #results
        SELECT 'funnel_steps', 'mart.fact_funnel_daily', 'error',
               CASE WHEN s.v <> m.v OR o.v <> m.o THEN 1 ELSE 0 END, ABS(m.v - s.v) + ABS(m.o - o.v), 0,
               CONCAT('GA4 sessions: staging ', s.v, ', mart ', m.v, '; orders: fact_orders ', o.v, ', mart ', m.o)
        FROM (SELECT COALESCE(SUM(f.sessions), 0) AS v
              FROM staging.ga4_funnel_sessions AS f
              INNER JOIN mart.dim_funnel_step AS fs ON f.event_name = fs.ga4_event_name
              WHERE f.report_date >= '2026-01-26') AS s
        CROSS JOIN (SELECT COUNT(*) AS v FROM mart.fact_orders
                    WHERE is_valid_order = 1 AND order_date_key >= 20260126) AS o
        CROSS JOIN (SELECT COALESCE(SUM(CASE WHEN funnel_step_key < 4 THEN step_count END), 0) AS v,
                           COALESCE(SUM(CASE WHEN funnel_step_key = 4 THEN step_count END), 0) AS o
                    FROM mart.fact_funnel_daily) AS m;

        -- Reconciliation: Search Console clicks and impressions, staging = mart
        INSERT INTO #results
        SELECT 'search_totals', 'mart.fact_search_daily', 'error',
               CASE WHEN s.c <> m.c OR s.i <> m.i THEN 1 ELSE 0 END, ABS(m.c - s.c) + ABS(m.i - s.i), 0,
               CONCAT('clicks: staging ', s.c, ', mart ', m.c, '; impressions: staging ', s.i, ', mart ', m.i)
        FROM (SELECT COALESCE(SUM(clicks), 0) AS c, COALESCE(SUM(impressions), 0) AS i FROM staging.gsc_daily_totals) AS s
        CROSS JOIN (SELECT COALESCE(SUM(clicks), 0) AS c, COALESCE(SUM(impressions), 0) AS i FROM mart.fact_search_daily) AS m;

        -- Reconciliation: landing pages, GA4 sessions = staging and sales = fact_orders
        INSERT INTO #results
        SELECT 'landing_page_sessions', 'mart.fact_landing_page_daily', 'error',
               CASE WHEN s.v <> m.v THEN 1 ELSE 0 END, m.v - s.v, 0,
               CONCAT('staging ', s.v, ', mart ', m.v)
        FROM (SELECT COALESCE(SUM(sessions), 0) AS v FROM staging.ga4_landing_pages) AS s
        CROSS JOIN (SELECT COALESCE(SUM(sessions), 0) AS v FROM mart.fact_landing_page_daily) AS m;

        INSERT INTO #results
        SELECT 'landing_page_sales', 'mart.fact_landing_page_daily', 'error',
               CASE WHEN o.n <> m.n OR ABS(o.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - o.v, @tolerance,
               CONCAT('fact_orders ', o.n, ' sales, ', o.v, ' EUR; landing pages ', m.n, ' sales, ', m.v, ' EUR')
        FROM (SELECT COUNT(*) AS n, COALESCE(SUM(net_revenue), 0) AS v FROM mart.fact_orders WHERE is_sale = 1) AS o
        CROSS JOIN (SELECT COALESCE(SUM(sales_orders), 0) AS n, COALESCE(SUM(net_revenue), 0) AS v
                    FROM mart.fact_landing_page_daily) AS m;

        -- Reconciliation: operating costs, staging = mart (a month outside dim_date would drop out)
        INSERT INTO #results
        SELECT 'operating_costs', 'mart.fact_operating_costs', 'error',
               CASE WHEN ABS(s.v - m.v) > @tolerance THEN 1 ELSE 0 END, m.v - s.v, @tolerance,
               CONCAT('staging ', s.v, ' EUR, mart ', m.v, ' EUR')
        FROM (SELECT COALESCE(SUM(net_amount), 0) AS v FROM staging.operating_costs) AS s
        CROSS JOIN (SELECT COALESCE(SUM(net_cost), 0) AS v FROM mart.fact_operating_costs) AS m;

        -- No operating costs at all: the profit would look too high
        INSERT INTO #results
        SELECT 'no_operating_costs', 'mart.fact_operating_costs', 'warning',
               CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END, COUNT(*), 1,
               'cost rows (0 = no checked invoices uploaded by scripts/operating_costs.py)'
        FROM mart.fact_operating_costs;

        -- Cost categories missing in dim_cost_category
        INSERT INTO #results
        SELECT 'unmapped_cost_category', 'mart.fact_operating_costs', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'cost rows without a known category'
        FROM mart.fact_operating_costs
        WHERE cost_category_key = -1;

        -- Reconciliation: email orders, fact_orders = fact_email_campaigns
        INSERT INTO #results
        SELECT 'email_orders', 'mart.fact_email_campaigns', 'error',
               CASE WHEN o.v <> m.v THEN 1 ELSE 0 END, m.v - o.v, 0,
               CONCAT('fact_orders ', o.v, ' valid email orders, email campaigns ', m.v)
        FROM (SELECT COUNT(*) AS v FROM mart.fact_orders
              WHERE email_campaign IS NOT NULL AND is_valid_order = 1) AS o
        CROSS JOIN (SELECT COALESCE(SUM(valid_orders), 0) AS v FROM mart.fact_email_campaigns) AS m;

        -- Newsletters with visits or orders but no MailPoet totals: MailPoet
        -- extract failed, or the newsletter links have no or another utm_campaign
        INSERT INTO #results
        SELECT 'email_campaign_not_in_csv', 'mart.fact_email_campaigns', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               LEFT(CONCAT('newsletters without MailPoet totals: ', STRING_AGG(campaign, ', ')), 400)
        FROM mart.fact_email_campaigns
        WHERE sent IS NULL;

        -- Paid orders without a known campaign (ROAS would miss them, BR-MKT-04)
        INSERT INTO #results
        SELECT 'paid_order_without_campaign', 'mart.fact_orders', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'Paid Search orders with campaign_key -1'
        FROM mart.fact_orders
        WHERE channel_key = 3 AND campaign_key = -1;

        -- GA4 channel groups that are not in dim_channel (land on Unassigned)
        INSERT INTO #results
        SELECT 'unmapped_channel', 'staging.ga4_daily_traffic', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'GA4 channel groups missing in dim_channel'
        FROM (SELECT DISTINCT session_default_channel_group FROM staging.ga4_daily_traffic) AS t
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_channel AS d WHERE d.channel = t.session_default_channel_group);

        -- Payment methods without a readable name (new plugin code, BR-ORD-08)
        INSERT INTO #results
        SELECT 'unmapped_payment_method', 'mart.fact_orders.payment_method', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'orders with a payment method code that has no readable name'
        FROM mart.fact_orders
        WHERE payment_method NOT IN (N'PayPal', N'Karte', N'Klarna', N'Apple Pay');

        -- Orders without VAT that the correction rule did not cover (BR-ORD-07)
        INSERT INTO #results
        SELECT 'vat_free_order', 'mart.fact_orders', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0,
               'orders with VAT 0 that are not VAT-corrected (new country or real tax exemption?)'
        FROM mart.fact_orders
        WHERE tax_total = 0 AND order_total > 0 AND is_vat_corrected = 0;

        -- Orphan keys (the mart has no foreign keys)
        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_order_items.product_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'lines without a product in dim_product'
        FROM mart.fact_order_items AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_product AS d WHERE d.product_key = f.product_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_order_items.channel_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'lines without a channel in dim_channel'
        FROM mart.fact_order_items AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_channel AS d WHERE d.channel_key = f.channel_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_order_items.campaign_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'lines without a campaign in dim_campaign'
        FROM mart.fact_order_items AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_campaign AS d WHERE d.campaign_key = f.campaign_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_landing_page_daily.date_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'landing page rows without a day in dim_date'
        FROM mart.fact_landing_page_daily AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_date AS d WHERE d.date_key = f.date_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_search_daily.date_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'search rows without a day in dim_date'
        FROM mart.fact_search_daily AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_date AS d WHERE d.date_key = f.date_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_orders.customer_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'orders without a customer in dim_customer'
        FROM mart.fact_orders AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_customer AS d WHERE d.customer_key = f.customer_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_orders.channel_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'orders without a channel in dim_channel'
        FROM mart.fact_orders AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_channel AS d WHERE d.channel_key = f.channel_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_orders.campaign_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'orders without a campaign in dim_campaign'
        FROM mart.fact_orders AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_campaign AS d WHERE d.campaign_key = f.campaign_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_web_daily.date_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'web rows without a day in dim_date'
        FROM mart.fact_web_daily AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_date AS d WHERE d.date_key = f.date_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_ad_spend_daily.campaign_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'ad cost rows without a campaign in dim_campaign'
        FROM mart.fact_ad_spend_daily AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_campaign AS d WHERE d.campaign_key = f.campaign_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_orders.order_date_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'orders without a day in dim_date'
        FROM mart.fact_orders AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_date AS d WHERE d.date_key = f.order_date_key);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_order_items.order_id', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'lines without an order in fact_orders'
        FROM mart.fact_order_items AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.fact_orders AS o WHERE o.order_id = f.order_id);

        INSERT INTO #results
        SELECT 'orphan_keys', 'mart.fact_refunds.product_key', 'error',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'refund rows without a product in dim_product'
        FROM mart.fact_refunds AS f
        WHERE NOT EXISTS (SELECT 1 FROM mart.dim_product AS d WHERE d.product_key = f.product_key);

                -- Unknown members: lines on key -1 (deleted product, order without e-mail)
        INSERT INTO #results
        SELECT 'unknown_member', 'mart.fact_order_items.product_key', 'warning',
               0, COUNT(*), 0, 'lines of deleted products (BR-PRD-04), counted only'   -- expected, never fails
        FROM mart.fact_order_items WHERE product_key = -1;

        -- Purchase cost: sold lines of existing products without a WooCommerce cost (BR-CST-06)
        INSERT INTO #results
        SELECT 'missing_cost', 'mart.fact_order_items.cogs_net', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'sold lines without purchase price (enter it in WooCommerce)'
        FROM mart.fact_order_items
        WHERE is_sale = 1 AND product_key <> -1 AND cogs_net IS NULL;

        -- Stock: units of the latest day, staging = mart (D141)
        INSERT INTO #results
        SELECT 'stock_units', 'mart.fact_stock_daily', 'error',
               CASE WHEN s.v <> m.v THEN 1 ELSE 0 END, m.v - s.v, 0,
               CONCAT('staging ', s.v, ' vs. mart ', m.v, ' units on the latest day')
        FROM (SELECT (SELECT COALESCE(SUM(stock_quantity), 0) FROM staging.woocommerce_products
                      WHERE status = 'publish')
                   + (SELECT COALESCE(SUM(sv.stock_quantity), 0) FROM staging.woocommerce_variations AS sv
                      JOIN staging.woocommerce_products AS p ON p.product_id = sv.product_id
                      WHERE sv.status = 'publish' AND p.status = 'publish') AS v) AS s
        CROSS JOIN (SELECT COALESCE(SUM(stock_quantity), 0) AS v FROM mart.fact_stock_daily
                    WHERE date_key = (SELECT MAX(date_key) FROM mart.fact_stock_daily)) AS m;

        -- Stock: products in stock without a purchase price are missing in the stock value
        INSERT INTO #results
        SELECT 'stock_without_cost', 'mart.fact_stock_daily.unit_cost', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'products or variants in stock without purchase price (enter it in WooCommerce)'
        FROM mart.fact_stock_daily
        WHERE date_key = (SELECT MAX(date_key) FROM mart.fact_stock_daily)
          AND stock_quantity > 0 AND unit_cost IS NULL;

        -- Payment fee: paid orders without a stored fee (BR-CST-13)
        INSERT INTO #results
        SELECT 'missing_payment_fee', 'mart.fact_orders.payment_fee', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'paid orders without payment fee (look it up at the provider)'
        FROM mart.fact_orders
        WHERE status IN ('completed', 'refunded') AND order_total > 0 AND payment_fee IS NULL;

        -- Shipping: fewer DHL parcels than orders in the latest invoiced month (BR-CST-11).
        -- A month can be invoiced only in part: count only orders shipped up to the
        -- last invoiced drop-off (shipped = date completed; refunded orders: order date)
        ;WITH latest AS (
            SELECT MAX(month_key) AS month_key
            FROM mart.fact_shipping_monthly
            WHERE dhl_cost_net IS NOT NULL
        ), invoiced AS (
            SELECT CAST(CONVERT(CHAR(8), MAX(p.dropoff_date), 112) AS INT) AS last_dropoff_key,
                   COUNT(*) AS parcels
            FROM staging.dhl_parcels p
            CROSS JOIN latest l
            WHERE p.is_parcel = 1
              AND CAST(CONVERT(CHAR(8), DATEFROMPARTS(YEAR(p.dropoff_date), MONTH(p.dropoff_date), 1), 112) AS INT) = l.month_key
        ), orders AS (
            SELECT COUNT(*) AS shipped_orders
            FROM mart.fact_orders o
            CROSS JOIN latest l
            CROSS JOIN invoiced i
            WHERE o.is_shipped = 1
              AND o.order_date_key / 100 = l.month_key / 100
              AND COALESCE(o.completed_date_key, o.order_date_key) <= i.last_dropoff_key
        )
        INSERT INTO #results
        SELECT 'parcels_vs_orders', 'mart.fact_shipping_monthly', 'warning',
               CASE WHEN o.shipped_orders > i.parcels THEN 1 ELSE 0 END,
               CASE WHEN o.shipped_orders > i.parcels THEN o.shipped_orders - i.parcels ELSE 0 END, 0,
               'latest invoiced month: more orders shipped up to the last drop-off than DHL parcels (order missing on the invoice?)'
        FROM invoiced i CROSS JOIN orders o;

        INSERT INTO #results
        SELECT 'unknown_member', 'mart.fact_orders.customer_key', 'warning',
               CASE WHEN COUNT(*) > 0 THEN 1 ELSE 0 END, COUNT(*), 0, 'orders with customer_key -1'
        FROM mart.fact_orders WHERE customer_key = -1;

    END;


    -- ########################################################
    -- SAVE RESULTS, FAIL ON ERRORS
    -- ########################################################

    INSERT INTO dq.check_results
        (run_id, stage, check_name, object_name, severity, status, actual_value, threshold, details)
    SELECT @run_id, @stage, check_name, object_name, severity,
           CASE WHEN failed = 1 THEN severity ELSE 'ok' END,
           actual_value, threshold, details
    FROM #results;

    DECLARE @errors NVARCHAR(2000) =
        (SELECT STRING_AGG(CONCAT(check_name, ' (', object_name, ')'), '; ')
         FROM #results WHERE failed = 1 AND severity = 'error');

    IF @errors IS NOT NULL
    BEGIN
        DECLARE @message NVARCHAR(2048) = CONCAT('Data quality check failed: ', @errors);
        THROW 50001, @message, 1;
    END;

END;
GO


-- ============================================================
-- PERMISSIONS
-- Data Factory runs the procedures with its managed identity
-- ============================================================

GRANT EXECUTE ON SCHEMA::dq   TO [adf-luandla-analytics];
GRANT EXECUTE ON SCHEMA::mart TO [adf-luandla-analytics];
GO


-- ============================================================
-- Test run: both stages, then the latest results
-- ============================================================

EXEC dq.usp_run_checks @stage = 'raw';
EXEC dq.usp_run_checks @stage = 'mart';

SELECT stage, check_name, object_name, status, actual_value, threshold, details
FROM dq.check_results
WHERE checked_at >= DATEADD(MINUTE, -5, SYSUTCDATETIME())
ORDER BY stage DESC, status DESC, check_name, object_name;
