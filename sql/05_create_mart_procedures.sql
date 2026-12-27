-- ============================================================
-- MART PROCEDURES
-- mart.usp_load_mart: full refresh of all mart tables
-- from the staging views. Started by Data Factory after the
-- raw loads. One transaction: Power BI never sees half a load.
-- ============================================================

CREATE OR ALTER PROCEDURE mart.usp_load_mart
AS
BEGIN

    SET NOCOUNT ON;
    SET XACT_ABORT ON;  -- any error rolls back everything

    BEGIN TRANSACTION;


    -- ========================================================
    -- DIM_DATE: 2025-01-01 to the end of next year
    -- ========================================================

    TRUNCATE TABLE mart.dim_date;

    WITH numbers AS (
        SELECT TOP (DATEDIFF(DAY, '2025-01-01', DATEFROMPARTS(YEAR(GETDATE()) + 1, 12, 31)) + 1)
               ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS n
        FROM sys.all_objects a CROSS JOIN sys.all_objects b
    ),
    days AS (
        SELECT DATEADD(DAY, n, CAST('2025-01-01' AS DATE)) AS d
        FROM numbers
    )
    INSERT INTO mart.dim_date
        (date_key, [date], [year], [quarter], [month], month_name, year_month,
         iso_week, day_of_week, day_name, is_weekend)
    SELECT
        CAST(CONVERT(CHAR(8), d, 112) AS INT),
        d,
        YEAR(d),
        DATEPART(QUARTER, d),
        MONTH(d),
        FORMAT(d, 'MMMM', 'de-DE'),
        FORMAT(d, 'yyyy-MM'),
        DATEPART(ISO_WEEK, d),
        DATEDIFF(DAY, '1900-01-01', d) % 7 + 1,        -- 1900-01-01 was a Monday
        FORMAT(d, 'dddd', 'de-DE'),
        CASE WHEN DATEDIFF(DAY, '1900-01-01', d) % 7 >= 5 THEN 1 ELSE 0 END
    FROM days;


    -- ========================================================
    -- DIM_CHANNEL: GA4 default channel groups (BR-MKT-07)
    -- ========================================================

    TRUNCATE TABLE mart.dim_channel;

    INSERT INTO mart.dim_channel (channel_key, channel, is_paid)
    VALUES
        ( 1, N'Direct',           0),
        ( 2, N'Organic Search',   0),
        ( 3, N'Paid Search',      1),
        ( 4, N'Email',            0),
        ( 5, N'Referral',         0),
        ( 6, N'Organic Social',   0),
        ( 7, N'Cross-network',    1),
        ( 8, N'Organic Shopping', 0),
        ( 9, N'AI Assistant',     0),
        (-1, N'Unassigned',       0);


    -- ========================================================
    -- DIM_FUNNEL_STEP: purchase funnel steps in order (D111)
    -- ========================================================

    TRUNCATE TABLE mart.dim_funnel_step;

    INSERT INTO mart.dim_funnel_step (funnel_step_key, funnel_step, source, ga4_event_name)
    VALUES
        (1, N'Visit',            N'GA4 sessions',       N'session_start'),
        (2, N'Add to cart',      N'GA4 sessions',       N'add_to_cart'),
        (3, N'Checkout started', N'GA4 sessions',       N'begin_checkout'),
        (4, N'Order',            N'WooCommerce orders', NULL);


    -- ========================================================
    -- DIM_CAMPAIGN: Google Ads campaigns from the ad cost data
    -- ========================================================

    TRUNCATE TABLE mart.dim_campaign;

    -- Run time = days with impressions (actual delivery, D123).
    -- Status: running if the last impression is at most 2 days old (GA4 delay)
    ;WITH runs AS (
        SELECT campaign_id,
               MAX(campaign_name) AS campaign_name,
               MIN(CASE WHEN ad_impressions > 0 THEN report_date END) AS first_active_date,
               MAX(CASE WHEN ad_impressions > 0 THEN report_date END) AS last_active_date,
               COUNT(DISTINCT CASE WHEN ad_impressions > 0 THEN report_date END) AS active_days
        FROM staging.ga4_google_ads_daily
        WHERE campaign_id IS NOT NULL
        GROUP BY campaign_id
    )
    INSERT INTO mart.dim_campaign
        (campaign_key, campaign_name, first_active_date, last_active_date,
         active_days, inactive_days, campaign_status)
    SELECT campaign_id, campaign_name, first_active_date, last_active_date, active_days,
           COALESCE(DATEDIFF(DAY, first_active_date, last_active_date) + 1 - active_days, 0),
           CASE
               WHEN last_active_date IS NULL THEN N'never delivered'
               WHEN last_active_date >= DATEADD(DAY, -2, CAST(SYSUTCDATETIME() AS DATE)) THEN N'running'
               ELSE N'ended'
           END
    FROM runs;

    INSERT INTO mart.dim_campaign
        (campaign_key, campaign_name, first_active_date, last_active_date,
         active_days, inactive_days, campaign_status)
    VALUES (-1, N'Keine Kampagne', NULL, NULL, 0, 0, N'n/a');       -- unknown member


    -- ========================================================
    -- DIM_CATEGORY: flattened tree (BR-CAT-01, BR-CAT-02)
    -- ========================================================

    TRUNCATE TABLE mart.dim_category;

    INSERT INTO mart.dim_category
        (category_key, category_name, category_level,
         main_category_key, main_category)
    SELECT
        c.category_id,
        c.name,
        c.category_level,
        COALESCE(m.category_id, c.category_id),
        COALESCE(m.name, c.name)
    FROM staging.woocommerce_categories AS c
    LEFT JOIN staging.woocommerce_categories AS m
        ON m.category_id = c.parent_id
    WHERE COALESCE(m.name, c.name) NOT IN ('Geschenke', 'Neuheiten', 'Uncategorized');   -- labels, not product types (BR-CAT-02)

    INSERT INTO mart.dim_category                              -- unknown member
    VALUES (-1, N'Ohne Kategorie', 'main', -1, N'Ohne Kategorie', SYSUTCDATETIME());


    -- ========================================================
    -- DIM_PRODUCT: main category = most assignments,
    -- labels skipped (not in dim_category), tie → lowest ID (BR-CAT-03)
    -- ========================================================

    TRUNCATE TABLE mart.dim_product;

    WITH main_counts AS (
        SELECT
            pc.product_id,
            dc.main_category_key,
            dc.main_category,
            COUNT(*) AS assignments
        FROM staging.woocommerce_product_categories AS pc
        JOIN mart.dim_category AS dc
            ON dc.category_key = pc.category_id
        GROUP BY pc.product_id, dc.main_category_key, dc.main_category
    ),
    main_pick AS (
        SELECT
            product_id, main_category_key, main_category,
            ROW_NUMBER() OVER (PARTITION BY product_id
                               ORDER BY assignments DESC, main_category_key) AS rn
        FROM main_counts
    ),
    names AS (                                          -- short name for reports (BR-PRD-05)
        SELECT
            product_id,
            CASE WHEN CHARINDEX(N' – ', name) > 0                     -- text before the first " – "
                 THEN LEFT(name, CHARINDEX(N' – ', name) - 1)
                 ELSE name END AS short_name,
            CASE WHEN brand IS NOT NULL AND name LIKE N'% – ' + brand -- full name without the brand at the end
                 THEN LEFT(name, LEN(name) - LEN(N' – ' + brand))
                 ELSE name END AS name_without_brand
        FROM staging.woocommerce_products
    ),
    names_unique AS (                                   -- two products with the same short name keep the longer one
        SELECT
            product_id,
            CASE WHEN COUNT(*) OVER (PARTITION BY short_name) > 1
                 THEN name_without_brand ELSE short_name END AS product_name
        FROM names
    )
    INSERT INTO mart.dim_product
        (product_key, product_name, brand, main_category, is_in_shop, created_date)
    SELECT
        p.product_id,
        n.product_name,
        p.brand,
        COALESCE(mp.main_category, N'Ohne Kategorie'),
        CASE WHEN p.status = 'publish' THEN 1 ELSE 0 END,
        CAST(p.date_created AS DATE)
    FROM staging.woocommerce_products AS p
    JOIN names_unique AS n
        ON n.product_id = p.product_id
    LEFT JOIN main_pick AS mp
        ON mp.product_id = p.product_id
       AND mp.rn = 1;

    INSERT INTO mart.dim_product                               -- unknown member (BR-PRD-04)
        (product_key, product_name, main_category, is_in_shop)
    VALUES (-1, N'Gelöschtes Produkt', N'Ohne Kategorie', 0);


    -- ========================================================
    -- Orders with customer key (used by dim_customer and facts)
    -- ========================================================

    -- Customer number by first order (BR-CUS-02); e-mail stays in tempdb
    IF OBJECT_ID('tempdb..#customers') IS NOT NULL DROP TABLE #customers;

    SELECT
        billing_email,
        CAST(ROW_NUMBER() OVER (ORDER BY MIN(date_created), MIN(order_id)) AS INT) AS customer_key
    INTO #customers
    FROM staging.woocommerce_orders
    WHERE billing_email IS NOT NULL
    GROUP BY billing_email;

    IF OBJECT_ID('tempdb..#orders') IS NOT NULL DROP TABLE #orders;

    SELECT
        o.*,
        COALESCE(c.customer_key, -1) AS customer_key,         -- -1 = no e-mail
        CAST(CONVERT(CHAR(8), o.date_created, 112) AS INT) AS order_date_key,
        CAST(CONVERT(CHAR(8), o.date_completed, 112) AS INT) AS completed_date_key,
        -- Status flags, status as WooCommerce shows it at this load (BR-ORD-02, BR-ORD-09)
        CASE WHEN o.status IN ('completed', 'processing', 'on-hold', 'refunded')
             THEN 1 ELSE 0 END AS is_sale,                          -- has revenue
        CASE WHEN o.status IN ('completed', 'processing', 'on-hold', 'refunded', 'cancelled')
             THEN 1 ELSE 0 END AS is_valid_order,                   -- counts as an order (D110)
        CASE WHEN o.status IN ('completed', 'refunded')
             THEN 1 ELSE 0 END AS is_shipped,                       -- refunded = shipped (no date kept)

        -- Order attribution → GA4 channel group (BR-MKT-07)
        CASE
            WHEN m.source_type = 'typein'                     THEN 1   -- Direct
            WHEN m.source_type = 'organic'                    THEN 2   -- Organic Search
            WHEN m.utm_medium IN ('cpc', 'ppc', 'paidsearch') THEN 3   -- Paid Search
            WHEN m.utm_medium = 'email'                       THEN 4   -- Email
            WHEN m.source_type = 'referral'                   THEN 5   -- Referral
            ELSE -1                                                    -- Unassigned
        END AS channel_key,

        -- Google Ads campaign: ID in utm_campaign since 2026-12-01,
        -- one earlier order mapped by hand (BR-MKT-04)
        CASE
            WHEN o.order_id = 994525                       THEN 24548357986
            WHEN m.utm_medium IN ('cpc', 'ppc', 'paidsearch')
             AND TRY_CAST(m.utm_campaign AS BIGINT) IS NOT NULL THEN TRY_CAST(m.utm_campaign AS BIGINT)
            ELSE -1
        END AS campaign_key,

        -- Booked without VAT by mistake → amounts are gross, German VAT 19 % (BR-ORD-07);
        -- EU countries shipped to so far – extend the list for new EU countries
        CASE WHEN COALESCE(o.total_tax, 0) = 0 AND o.total > 0 AND o.billing_country IN ('DE', 'AT')
             THEN 1 ELSE 0 END AS is_vat_corrected,

        m.source_type, m.utm_source, m.utm_medium, m.utm_campaign, m.device_type, m.payment_fee
    INTO #orders
    FROM staging.woocommerce_orders AS o
    LEFT JOIN #customers AS c
        ON c.billing_email = o.billing_email
    LEFT JOIN staging.woocommerce_order_meta AS m
        ON m.order_id = o.order_id;


    -- ========================================================
    -- DIM_CUSTOMER (BR-CUS-01 to 03, BR-PRV-01)
    -- ========================================================

    TRUNCATE TABLE mart.dim_customer;

    WITH latest AS (
        SELECT
            customer_key,
            billing_country,
            ROW_NUMBER() OVER (PARTITION BY customer_key ORDER BY date_created DESC) AS rn
        FROM #orders
    ),
    first_sale AS (
        SELECT
            customer_key,
            channel_key,
            ROW_NUMBER() OVER (PARTITION BY customer_key ORDER BY date_created, order_id) AS rn
        FROM #orders
        WHERE is_sale = 1
    )
    INSERT INTO mart.dim_customer
        (customer_key, has_account, country, first_purchase_date, is_repeat_customer, acquisition_channel)
    SELECT
        o.customer_key,
        MAX(CASE WHEN o.customer_id IS NOT NULL THEN 1 ELSE 0 END),
        MAX(l.billing_country),
        MIN(CASE WHEN o.is_sale = 1 THEN CAST(o.date_created AS DATE) END),
        CASE WHEN SUM(o.is_sale) > 1 THEN 1 ELSE 0 END,
        MAX(ch.channel)
    FROM #orders AS o
    JOIN latest AS l
        ON l.customer_key = o.customer_key
       AND l.rn = 1
    LEFT JOIN first_sale AS fs
        ON fs.customer_key = o.customer_key
       AND fs.rn = 1
    LEFT JOIN mart.dim_channel AS ch
        ON ch.channel_key = fs.channel_key
    GROUP BY o.customer_key;

    IF NOT EXISTS (SELECT 1 FROM mart.dim_customer WHERE customer_key = -1)
        INSERT INTO mart.dim_customer (customer_key, has_account, is_repeat_customer)
        VALUES (-1, 0, 0);                                     -- unknown member


    -- ========================================================
    -- FACT_ORDER_ITEMS: net amounts (BR-ORD-03);
    -- VAT-corrected orders: gross ÷ 1.19 (BR-ORD-07);
    -- cost = variation cost, else product cost, else NULL (BR-CST-01/02/06)
    -- ========================================================

    TRUNCATE TABLE mart.fact_order_items;

    INSERT INTO mart.fact_order_items
        (item_id, order_id, order_date_key, customer_key, product_key, variation_key, channel_key, campaign_key,
         is_sale, is_shipped, quantity, discount_net, net_revenue, tax, is_vat_corrected, cogs_net, gross_margin)
    SELECT
        i.item_id,
        i.order_id,
        o.order_date_key,
        o.customer_key,
        COALESCE(i.product_id, -1),
        COALESCE(i.variation_id, 0),
        o.channel_key,
        COALESCE(dc.campaign_key, -1),                          -- campaign not in the ad data → -1, as in fact_orders
        o.is_sale,
        o.is_shipped,
        i.quantity,
        a.before_discount - a.net,
        a.net,
        CASE WHEN o.is_vat_corrected = 1 THEN COALESCE(i.total, 0) - a.net
             ELSE COALESCE(i.total_tax, 0) END,
        o.is_vat_corrected,
        c.cogs,
        a.net - c.cogs                                          -- NULL when the cost is missing
    FROM staging.woocommerce_order_items AS i
    JOIN #orders AS o
        ON o.order_id = i.order_id
    LEFT JOIN staging.woocommerce_variations AS sv              -- cost lookup only, no dimension
        ON sv.variation_id = i.variation_id
    LEFT JOIN staging.woocommerce_products AS sp
        ON sp.product_id = i.product_id
    LEFT JOIN mart.dim_campaign AS dc
        ON dc.campaign_key = o.campaign_key
    CROSS APPLY (SELECT CASE WHEN o.is_vat_corrected = 1 THEN 1.19 ELSE 1 END AS factor) AS v
    CROSS APPLY (SELECT ROUND(COALESCE(i.subtotal, 0) / v.factor, 2) AS before_discount,
                        ROUND(COALESCE(i.total, 0) / v.factor, 2)    AS net) AS a
    CROSS APPLY (SELECT ROUND(COALESCE(sv.cost_net, sp.cost_net) * i.quantity, 2) AS cogs) AS c;


    -- ========================================================
    -- FACT_ORDERS: one row per order, amounts from the lines
    -- ========================================================

    TRUNCATE TABLE mart.fact_orders;

    WITH lines AS (
        SELECT
            order_id,
            COUNT(*)                 AS item_count,
            SUM(quantity)            AS quantity,
            SUM(net_revenue)         AS net_revenue,
            SUM(discount_net)        AS discount_net
        FROM mart.fact_order_items
        GROUP BY order_id
    )
    INSERT INTO mart.fact_orders
        (order_id, order_date_key, completed_date_key, customer_key, channel_key, campaign_key, status, is_sale,
         is_valid_order, is_shipped, customer_order_number, utm_source, email_campaign, device_type,
         payment_method, item_count, quantity, net_revenue, discount_net, shipping_charged,
         tax_total, order_total, is_vat_corrected, payment_fee)
    SELECT
        o.order_id,
        o.order_date_key,
        o.completed_date_key,
        o.customer_key,
        o.channel_key,
        COALESCE(dc.campaign_key, -1),          -- campaign not in the ad data → -1
        o.status,
        o.is_sale,
        o.is_valid_order,
        o.is_shipped,
        CASE WHEN o.is_sale = 1 THEN
            ROW_NUMBER() OVER (PARTITION BY o.customer_key, o.is_sale
                               ORDER BY o.date_created, o.order_id)
        END,
        o.utm_source,
        CASE WHEN o.channel_key = 4 THEN o.utm_campaign END,     -- newsletter name; ad campaign is in campaign_key
        o.device_type,
        CASE                                                        -- readable payment method (BR-ORD-08)
            WHEN o.payment_method IN ('ppcp', 'wpg_paypal_checkout', 'mollie_wc_gateway_paypal') THEN N'PayPal'
            WHEN o.payment_method = 'woocommerce_payments'        THEN N'Karte'
            WHEN o.payment_method IN ('woocommerce_payments_klarna', 'stripe_klarna') THEN N'Klarna'
            WHEN o.payment_method = 'stripe_applepay'             THEN N'Apple Pay'
            ELSE o.payment_method                                   -- new code: kept, check warns
        END,
        COALESCE(l.item_count, 0),
        COALESCE(l.quantity, 0),
        COALESCE(l.net_revenue, 0),
        COALESCE(l.discount_net, 0),
        sh.shipping_net,
        CASE WHEN o.is_vat_corrected = 1                       -- VAT = paid − net goods − net shipping
             THEN COALESCE(o.total, 0) - COALESCE(l.net_revenue, 0) - sh.shipping_net
             ELSE COALESCE(o.total_tax, 0) END,
        COALESCE(o.total, 0),
        o.is_vat_corrected,
        o.payment_fee                                           -- also kept on refunds (BR-CST-13)
    FROM #orders AS o
    LEFT JOIN lines AS l
        ON l.order_id = o.order_id
    LEFT JOIN mart.dim_campaign AS dc
        ON dc.campaign_key = o.campaign_key
    CROSS APPLY (SELECT ROUND(COALESCE(o.shipping_total, 0)
                              / CASE WHEN o.is_vat_corrected = 1 THEN 1.19 ELSE 1 END, 2) AS shipping_net) AS sh;


    -- ========================================================
    -- FACT_REFUNDS: one row per refund part (BR-ORD-05, BR-ORD-09)
    --   product:  refunded line, net (sales returns); cost of returned goods = refunded
    --             units × cost per unit of the order line, so a
    --             return cancels the cost of its sale
    --   shipping: refunded shipping (not revenue, BR-ORD-03)
    --   other:    amount on no line or shipping, converted to net
    --             with the order's net share (check unallocated_refund)
    -- VAT-corrected orders: gross ÷ 1.19 as for sales (BR-ORD-07).
    -- WooCommerce's own refund cost stays in staging only.
    -- ========================================================

    TRUNCATE TABLE mart.fact_refunds;

    IF OBJECT_ID('tempdb..#refunds') IS NOT NULL DROP TABLE #refunds;

    SELECT
        r.*,
        CAST(CONVERT(CHAR(8), r.date_created, 112) AS INT) AS refund_date_key,
        o.order_date_key, o.customer_key, o.channel_key,
        o.is_sale, o.is_shipped, o.is_vat_corrected,
        CASE WHEN o.is_vat_corrected = 1 THEN 1.19 ELSE 1 END AS vat_factor,
        COALESCE((f.net_revenue + f.shipping_charged) / NULLIF(f.order_total, 0), 1) AS net_share,
        COALESCE(r.amount, 0)
            - COALESCE((SELECT SUM(COALESCE(ri.total, 0) + COALESCE(ri.total_tax, 0))
                        FROM staging.woocommerce_refund_items AS ri
                        WHERE ri.refund_id = r.refund_id), 0)
            - COALESCE(r.shipping_total, 0) - COALESCE(r.shipping_tax, 0) AS unallocated_gross
    INTO #refunds
    FROM staging.woocommerce_refunds AS r
    JOIN #orders AS o                                           -- refund without order: check refund_count
        ON o.order_id = r.order_id
    LEFT JOIN mart.fact_orders AS f
        ON f.order_id = r.order_id;

    INSERT INTO mart.fact_refunds
        (refund_id, line_type, refund_item_id, order_id, item_id, refund_date_key, order_date_key,
         customer_key, channel_key, product_key, variation_key, refund_type, is_revenue_deduction,
         is_return, is_payment_refunded, quantity, net_refund, tax, cogs_net)

    -- Product lines
    SELECT
        r.refund_id, N'product', ri.refund_item_id, r.order_id, ri.order_item_id,
        r.refund_date_key, r.order_date_key, r.customer_key, r.channel_key,
        COALESCE(ri.product_id, -1),
        COALESCE(ri.variation_id, 0),
        r.refund_type, r.is_sale, r.is_shipped, r.refunded_payment,
        COALESCE(ri.quantity, 0),
        n.net,
        CASE WHEN r.is_vat_corrected = 1 THEN COALESCE(ri.total, 0) - n.net
             ELSE COALESCE(ri.total_tax, 0) END,
        ROUND(oi.cogs_net * ri.quantity / NULLIF(oi.quantity, 0), 2)
    FROM #refunds AS r
    JOIN staging.woocommerce_refund_items AS ri
        ON ri.refund_id = r.refund_id
    LEFT JOIN mart.fact_order_items AS oi
        ON oi.item_id = ri.order_item_id
    CROSS APPLY (SELECT ROUND(COALESCE(ri.total, 0) / r.vat_factor, 2) AS net) AS n

    UNION ALL

    -- Refunded shipping
    SELECT
        r.refund_id, N'shipping', 0, r.order_id, NULL,
        r.refund_date_key, r.order_date_key, r.customer_key, r.channel_key, -1, 0,
        r.refund_type, r.is_sale, r.is_shipped, r.refunded_payment,
        0,
        n.net,
        r.shipping_total + COALESCE(r.shipping_tax, 0) - n.net,
        NULL
    FROM #refunds AS r
    CROSS APPLY (SELECT ROUND(r.shipping_total / r.vat_factor, 2) AS net) AS n
    WHERE r.shipping_total <> 0

    UNION ALL

    -- Amount on no line or shipping
    SELECT
        r.refund_id, N'other', 0, r.order_id, NULL,
        r.refund_date_key, r.order_date_key, r.customer_key, r.channel_key, -1, 0,
        r.refund_type, r.is_sale, r.is_shipped, r.refunded_payment,
        0,
        n.net,
        r.unallocated_gross - n.net,
        NULL
    FROM #refunds AS r
    CROSS APPLY (SELECT ROUND(r.unallocated_gross * r.net_share, 2) AS net) AS n
    WHERE ABS(r.unallocated_gross) >= 0.01;


    -- ========================================================
    -- FACT_WEB_DAILY: GA4 sessions per day and channel
    -- (staging is per day × channel × source × medium × campaign)
    -- ========================================================

    TRUNCATE TABLE mart.fact_web_daily;

    INSERT INTO mart.fact_web_daily
        (date_key, channel_key, sessions, engaged_sessions, new_users, page_views)
    SELECT
        CAST(CONVERT(CHAR(8), t.report_date, 112) AS INT),
        COALESCE(ch.channel_key, -1),                          -- unknown GA4 group → Unassigned
        SUM(t.sessions),
        SUM(t.engaged_sessions),
        SUM(t.new_users),
        SUM(t.screen_page_views)
    FROM staging.ga4_daily_traffic AS t
    LEFT JOIN mart.dim_channel AS ch
        ON ch.channel = t.session_default_channel_group
    GROUP BY CAST(CONVERT(CHAR(8), t.report_date, 112) AS INT), COALESCE(ch.channel_key, -1);


    -- ========================================================
    -- FACT_AD_SPEND_DAILY: Google Ads cost per day and campaign
    -- ========================================================

    TRUNCATE TABLE mart.fact_ad_spend_daily;

    INSERT INTO mart.fact_ad_spend_daily
        (date_key, campaign_key, ad_cost, ad_clicks, ad_impressions)
    SELECT
        CAST(CONVERT(CHAR(8), report_date, 112) AS INT),
        COALESCE(campaign_id, -1),
        SUM(ad_cost),
        SUM(ad_clicks),
        SUM(ad_impressions)
    FROM staging.ga4_google_ads_daily
    GROUP BY CAST(CONVERT(CHAR(8), report_date, 112) AS INT), COALESCE(campaign_id, -1);


    -- ========================================================
    -- FACT_SEARCH_DAILY: Search Console site totals per day and
    -- search type; days without impressions have no row
    -- ========================================================

    TRUNCATE TABLE mart.fact_search_daily;

    INSERT INTO mart.fact_search_daily
        (date_key, search_type, clicks, impressions, avg_position, weighted_position)
    SELECT
        CAST(CONVERT(CHAR(8), report_date, 112) AS INT),
        search_type,
        clicks,
        impressions,
        position,
        position * impressions
    FROM staging.gsc_daily_totals
    WHERE impressions > 0;


    -- ========================================================
    -- FACT_LANDING_PAGE_DAILY: GA4 visits and WooCommerce sales
    -- per day and first page of the visit. Both sources are brought to
    -- the same path (no domain, no query string, no trailing slash).
    -- Orders without a saved first page count as (not set).
    -- ========================================================

    TRUNCATE TABLE mart.fact_landing_page_daily;

    WITH visits_and_sales AS (
        SELECT
            CAST(CONVERT(CHAR(8), report_date, 112) AS INT) AS date_key,
            landing_page AS page,
            sessions,
            engaged_sessions,
            0 AS sales_orders,
            CAST(0 AS DECIMAL(10,2)) AS net_revenue
        FROM staging.ga4_landing_pages

        UNION ALL

        SELECT
            o.order_date_key,
            CASE WHEN m.session_entry LIKE 'http%'             -- https://luandla.de/... → /...
                 THEN SUBSTRING(m.session_entry, CHARINDEX('/', m.session_entry + '/', 9), 400)
                 ELSE LEFT(m.session_entry, 400) END,
            0, 0, 1, o.net_revenue
        FROM mart.fact_orders AS o
        LEFT JOIN staging.woocommerce_order_meta AS m
            ON m.order_id = o.order_id
        WHERE o.is_sale = 1
    )
    INSERT INTO mart.fact_landing_page_daily
        (date_key, landing_page, is_shop_page, sessions, engaged_sessions, sales_orders, net_revenue)
    SELECT
        v.date_key,
        p.landing_page,
        CASE WHEN p.landing_page = N'(not set)' OR p.landing_page LIKE '/wp-%' THEN 0 ELSE 1 END,
        SUM(v.sessions),
        SUM(v.engaged_sessions),
        SUM(v.sales_orders),
        SUM(v.net_revenue)
    FROM visits_and_sales AS v
    CROSS APPLY (SELECT LEFT(v.page, CHARINDEX('?', v.page + '?') - 1) AS path) AS a
    CROSS APPLY (SELECT CASE
            WHEN COALESCE(a.path, '') IN ('', '(not set)') THEN N'(not set)'
            WHEN a.path LIKE '/checkout/order-pay/%' THEN N'/checkout/order-pay'    -- without the order number
            WHEN LEN(a.path) > 1 AND RIGHT(a.path, 1) = '/' THEN LEFT(a.path, LEN(a.path) - 1)
            ELSE a.path END AS landing_page) AS p
    GROUP BY v.date_key, p.landing_page;


    -- ========================================================
    -- FACT_FUNNEL_DAILY: sessions per funnel step from GA4 and
    -- valid orders from WooCommerce, per day and channel (D111).
    -- From 2026-01-26: before that day add_to_cart and
    -- begin_checkout were not tracked, the funnel would be wrong.
    -- ========================================================

    TRUNCATE TABLE mart.fact_funnel_daily;

    DECLARE @funnel_start_key INT = 20260126;

    WITH steps AS (
        SELECT                                              -- steps 1–3: GA4 sessions with the event
            CAST(CONVERT(CHAR(8), f.report_date, 112) AS INT) AS date_key,
            COALESCE(ch.channel_key, -1) AS channel_key,    -- unknown GA4 group → Unassigned
            fs.funnel_step_key,
            f.sessions AS step_count
        FROM staging.ga4_funnel_sessions AS f
        INNER JOIN mart.dim_funnel_step AS fs
            ON f.event_name = fs.ga4_event_name
        LEFT JOIN mart.dim_channel AS ch
            ON f.session_default_channel_group = ch.channel

        UNION ALL

        SELECT                                              -- step 4: valid orders by order date (D110)
            order_date_key,
            channel_key,
            4,
            1
        FROM mart.fact_orders
        WHERE is_valid_order = 1
    )
    INSERT INTO mart.fact_funnel_daily (date_key, channel_key, funnel_step_key, step_count)
    SELECT date_key, channel_key, funnel_step_key, SUM(step_count)
    FROM steps
    WHERE date_key >= @funnel_start_key
    GROUP BY date_key, channel_key, funnel_step_key;


    -- ========================================================
    -- FACT_SHIPPING_MONTHLY: DHL cost by drop-off month vs.
    -- shipping paid by customers by order month (BR-CST-08/09/10)
    -- ========================================================

    TRUNCATE TABLE mart.fact_shipping_monthly;

    WITH dhl AS (                                       -- DHL per drop-off month
        SELECT YEAR(dropoff_date) * 10000 + MONTH(dropoff_date) * 100 + 1 AS month_key,
               SUM(CAST(is_parcel AS INT)) AS parcels,
               SUM(net_amount) AS dhl_cost_net,
               ROUND(SUM(vat_amount), 2) AS dhl_vat
        FROM staging.dhl_parcels
        GROUP BY YEAR(dropoff_date) * 10000 + MONTH(dropoff_date) * 100 + 1
    ),
    orders AS (                                         -- shipped orders per order month (BR-ORD-09)
        SELECT order_date_key / 100 * 100 + 1 AS month_key,
               COUNT(*) AS shipped_orders,
               SUM(shipping_charged) AS customer_paid_shipping_net
        FROM mart.fact_orders
        WHERE is_shipped = 1
        GROUP BY order_date_key / 100 * 100 + 1
    )
    INSERT INTO mart.fact_shipping_monthly
        (month_key, parcels, dhl_cost_net, dhl_vat, shipped_orders, customer_paid_shipping_net, shop_paid_shipping_net)
    SELECT
        COALESCE(d.month_key, o.month_key),
        COALESCE(d.parcels, 0),
        d.dhl_cost_net,                                 -- NULL when no invoice yet
        d.dhl_vat,
        COALESCE(o.shipped_orders, 0),
        COALESCE(o.customer_paid_shipping_net, 0),
        d.dhl_cost_net - COALESCE(o.customer_paid_shipping_net, 0)   -- NULL when no invoice yet
    FROM dhl AS d
    FULL JOIN orders AS o
        ON o.month_key = d.month_key;


    -- ========================================================
    -- DIM_COST_CATEGORY, FACT_OPERATING_COSTS (D131): a cost is
    -- split evenly over spread_months, starting in the invoice
    -- month; the last month takes the rounding difference
    -- ========================================================

    TRUNCATE TABLE mart.dim_cost_category;

    INSERT INTO mart.dim_cost_category (cost_category_key, cost_category, source_category)
    VALUES
        ( 1, N'Software',       N'software'),
        ( 2, N'Verpackung',     N'packaging'),
        ( 3, N'Ausstattung',    N'equipment'),
        ( 4, N'Sonstiges',      N'other'),
        (-1, N'Ohne Kategorie', N'unknown');

    TRUNCATE TABLE mart.fact_operating_costs;

    INSERT INTO mart.fact_operating_costs
        (document_id, month_key, cost_category_key, supplier, invoice_date_key, spread_months, net_cost)
    SELECT
        c.document_id,
        d.date_key,
        COALESCE(cc.cost_category_key, -1),
        c.supplier,
        CAST(CONVERT(CHAR(8), c.invoice_date, 112) AS INT),
        c.spread_months,
        CASE WHEN DATEDIFF(MONTH, c.invoice_date, d.[date]) = c.spread_months - 1
             THEN c.net_amount - m.share * (c.spread_months - 1)
             ELSE m.share END
    FROM staging.operating_costs AS c
    CROSS APPLY (SELECT CAST(ROUND(c.net_amount / c.spread_months, 2) AS DECIMAL(10,2)) AS share) AS m
    JOIN mart.dim_date AS d                                     -- first day of every month covered
        ON DAY(d.[date]) = 1
       AND DATEDIFF(MONTH, c.invoice_date, d.[date]) BETWEEN 0 AND c.spread_months - 1
    LEFT JOIN mart.dim_cost_category AS cc
        ON cc.source_category = c.category;


    -- ========================================================
    -- FACT_EMAIL_CAMPAIGNS (D134): one row per newsletter from
    -- the MailPoet CSV, GA4 Email sessions or Email orders;
    -- matched on the utm_campaign slug. Newsletters without a slug
    -- (mailpoet-<id>) stay in raw only: no visits or orders can be
    -- matched to them (D135)
    -- ========================================================

    TRUNCATE TABLE mart.fact_email_campaigns;

    WITH web AS (
        SELECT LOWER(TRIM(session_campaign_name)) AS campaign, SUM(sessions) AS sessions
        FROM staging.ga4_daily_traffic
        WHERE session_default_channel_group = N'Email'
          AND session_campaign_name NOT LIKE N'(%'          -- (not set), (direct): no newsletter name
        GROUP BY LOWER(TRIM(session_campaign_name))
    ),
    orders AS (
        SELECT LOWER(TRIM(email_campaign)) AS campaign,
               SUM(CAST(is_valid_order AS INT)) AS valid_orders,
               SUM(CAST(is_sale AS INT)) AS sales_orders,
               SUM(CASE WHEN is_sale = 1 THEN net_revenue ELSE 0 END) AS net_revenue
        FROM mart.fact_orders
        WHERE email_campaign IS NOT NULL
        GROUP BY LOWER(TRIM(email_campaign))
    ),
    newsletters AS (
        SELECT * FROM staging.email_campaigns
        WHERE campaign NOT LIKE 'mailpoet-%'
    ),
    campaigns AS (
        SELECT campaign FROM newsletters
        UNION SELECT campaign FROM web
        UNION SELECT campaign FROM orders
    )
    INSERT INTO mart.fact_email_campaigns
        (campaign, send_date_key, sent, tracked, opened, clicked, sessions, valid_orders, sales_orders, net_revenue)
    SELECT
        n.campaign,
        CAST(CONVERT(CHAR(8), e.send_date, 112) AS INT),
        e.sent,
        e.tracked,
        e.opened,
        e.clicked,
        COALESCE(w.sessions, 0),
        COALESCE(o.valid_orders, 0),
        COALESCE(o.sales_orders, 0),
        COALESCE(o.net_revenue, 0)
    FROM campaigns AS n
    LEFT JOIN newsletters AS e
        ON e.campaign = n.campaign
    LEFT JOIN web AS w
        ON w.campaign = n.campaign
    LEFT JOIN orders AS o
        ON o.campaign = n.campaign;


    -- ========================================================
    -- FACT_STOCK_DAILY (D141): the only table that keeps its
    -- history. Replaces the day of the latest product file,
    -- all earlier days stay. Variants have their own rows (D142)
    -- ========================================================

    DELETE FROM mart.fact_stock_daily
    WHERE date_key IN (SELECT CAST(CONVERT(CHAR(8), stock_date, 112) AS INT)
                       FROM staging.woocommerce_products);

    INSERT INTO mart.fact_stock_daily
        (date_key, product_key, variation_key, variant, stock_quantity, unit_cost, price)

    -- Simple products
    SELECT
        CAST(CONVERT(CHAR(8), p.stock_date, 112) AS INT),
        p.product_id, 0, NULL, p.stock_quantity, p.cost_net, p.price
    FROM staging.woocommerce_products AS p
    WHERE p.type = 'simple'
      AND p.status = 'publish'

    UNION ALL

    -- Products whose variants share one stock number; the cost is kept on the variants
    SELECT
        CAST(CONVERT(CHAR(8), p.stock_date, 112) AS INT),
        p.product_id, 0, NULL, p.stock_quantity, v.cost_net, p.price
    FROM staging.woocommerce_products AS p
    OUTER APPLY (SELECT AVG(sv.cost_net) AS cost_net
                 FROM staging.woocommerce_variations AS sv
                 WHERE sv.product_id = p.product_id AND sv.status = 'publish') AS v
    WHERE p.type = 'variable'
      AND p.status = 'publish'
      AND p.stock_quantity IS NOT NULL

    UNION ALL

    -- Variants with their own stock
    SELECT
        CAST(CONVERT(CHAR(8), p.stock_date, 112) AS INT),
        p.product_id, sv.variation_id, sv.attribute_option, sv.stock_quantity, sv.cost_net, sv.price
    FROM staging.woocommerce_variations AS sv
    JOIN staging.woocommerce_products AS p
        ON p.product_id = sv.product_id
    WHERE sv.status = 'publish'
      AND p.status = 'publish'
      AND sv.stock_quantity IS NOT NULL;

    -- Days since the last weekly load, from the daily files (D146).
    -- Only days that are missing completely: known days are never changed
    INSERT INTO mart.fact_stock_daily
        (date_key, product_key, variation_key, variant, stock_quantity, unit_cost, price)
    SELECT
        d.date_key, h.product_id, h.variation_id, h.variant, h.stock_quantity, h.unit_cost, h.price
    FROM raw.woocommerce_stock_history AS h
    CROSS APPLY (SELECT CAST(CONVERT(CHAR(8), h.stock_date, 112) AS INT) AS date_key) AS d
    WHERE NOT EXISTS (SELECT 1 FROM mart.fact_stock_daily AS f WHERE f.date_key = d.date_key);


    COMMIT TRANSACTION;

END;
GO


-- ============================================================
-- Run once and check the row counts
-- ============================================================

EXEC mart.usp_load_mart;

SELECT 'dim_date' AS table_name, COUNT(*) AS row_count FROM mart.dim_date
UNION ALL SELECT 'dim_channel', COUNT(*) FROM mart.dim_channel
UNION ALL SELECT 'dim_campaign', COUNT(*) FROM mart.dim_campaign
UNION ALL SELECT 'dim_category', COUNT(*) FROM mart.dim_category
UNION ALL SELECT 'dim_product', COUNT(*) FROM mart.dim_product
UNION ALL SELECT 'dim_customer', COUNT(*) FROM mart.dim_customer
UNION ALL SELECT 'fact_orders', COUNT(*) FROM mart.fact_orders
UNION ALL SELECT 'fact_order_items', COUNT(*) FROM mart.fact_order_items
UNION ALL SELECT 'fact_refunds', COUNT(*) FROM mart.fact_refunds
UNION ALL SELECT 'fact_web_daily', COUNT(*) FROM mart.fact_web_daily
UNION ALL SELECT 'fact_ad_spend_daily', COUNT(*) FROM mart.fact_ad_spend_daily
UNION ALL SELECT 'fact_search_daily', COUNT(*) FROM mart.fact_search_daily
UNION ALL SELECT 'fact_landing_page_daily', COUNT(*) FROM mart.fact_landing_page_daily
UNION ALL SELECT 'dim_funnel_step', COUNT(*) FROM mart.dim_funnel_step
UNION ALL SELECT 'fact_funnel_daily', COUNT(*) FROM mart.fact_funnel_daily
UNION ALL SELECT 'fact_shipping_monthly', COUNT(*) FROM mart.fact_shipping_monthly
UNION ALL SELECT 'dim_cost_category', COUNT(*) FROM mart.dim_cost_category
UNION ALL SELECT 'fact_operating_costs', COUNT(*) FROM mart.fact_operating_costs
UNION ALL SELECT 'fact_email_campaigns', COUNT(*) FROM mart.fact_email_campaigns
UNION ALL SELECT 'fact_stock_daily', COUNT(*) FROM mart.fact_stock_daily;

-- Check: net revenue of sales, refunds deducted (BR-ORD-02, BR-ORD-05)
SELECT COUNT(*) AS sales, SUM(net_revenue) AS net_revenue,
       (SELECT SUM(net_refund) FROM mart.fact_refunds
        WHERE is_revenue_deduction = 1 AND line_type <> N'shipping') AS net_refunds
FROM mart.fact_orders
WHERE is_sale = 1;
