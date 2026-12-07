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
    -- DIM_CATEGORY: flattened tree (BR-CAT-01, BR-CAT-02)
    -- ========================================================

    TRUNCATE TABLE mart.dim_category;

    INSERT INTO mart.dim_category
        (category_key, category_name, category_level,
         main_category_key, main_category, subcategory, is_label)
    SELECT
        c.category_id,
        c.name,
        c.category_level,
        COALESCE(m.category_id, c.category_id),
        COALESCE(m.name, c.name),
        CASE WHEN c.category_level = 'sub' THEN c.name END,
        CASE WHEN COALESCE(m.name, c.name) IN ('Geschenke', 'Neuheiten', 'Uncategorized')
             THEN 1 ELSE 0 END
    FROM staging.woocommerce_categories AS c
    LEFT JOIN staging.woocommerce_categories AS m
        ON m.category_id = c.parent_id;

    INSERT INTO mart.dim_category                              -- unknown member
    VALUES (-1, N'Ohne Kategorie', 'main', -1, N'Ohne Kategorie', NULL, 0, SYSUTCDATETIME());


    -- ========================================================
    -- DIM_PRODUCT: main category = most assignments,
    -- labels skipped, tie → lowest ID (BR-CAT-03)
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
        WHERE dc.is_label = 0
        GROUP BY pc.product_id, dc.main_category_key, dc.main_category
    ),
    main_pick AS (
        SELECT
            product_id, main_category_key, main_category,
            ROW_NUMBER() OVER (PARTITION BY product_id
                               ORDER BY assignments DESC, main_category_key) AS rn
        FROM main_counts
    )
    INSERT INTO mart.dim_product
        (product_key, product_name, slug, product_type, status, is_published, sku, brand,
         main_category_key, main_category, price, regular_price, sale_price,
         stock_quantity, date_created)
    SELECT
        p.product_id,
        p.name,
        p.slug,
        p.type,
        p.status,
        CASE WHEN p.status = 'publish' THEN 1 ELSE 0 END,
        p.sku,
        p.brand,
        COALESCE(mp.main_category_key, -1),
        COALESCE(mp.main_category, N'Ohne Kategorie'),
        p.price,
        p.regular_price,
        p.sale_price,
        p.stock_quantity,
        p.date_created
    FROM staging.woocommerce_products AS p
    LEFT JOIN main_pick AS mp
        ON mp.product_id = p.product_id
       AND mp.rn = 1;

    INSERT INTO mart.dim_product                               -- unknown member (BR-PRD-04)
        (product_key, product_name, is_published, main_category_key, main_category)
    VALUES (-1, N'Gelöschtes Produkt', 0, -1, N'Ohne Kategorie');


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
        CASE WHEN o.status = 'completed' THEN 1 ELSE 0 END AS is_sale   -- BR-ORD-02
    INTO #orders
    FROM staging.woocommerce_orders AS o
    LEFT JOIN #customers AS c
        ON c.billing_email = o.billing_email;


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
    )
    INSERT INTO mart.dim_customer
        (customer_key, customer_number, has_account, country, first_order_date_key, last_order_date_key)
    SELECT
        o.customer_key,
        CASE WHEN o.customer_key = -1 THEN N'unbekannt'
             ELSE 'K' + FORMAT(o.customer_key, '00000') END,  -- K00001
        MAX(CASE WHEN o.customer_id IS NOT NULL THEN 1 ELSE 0 END),
        MAX(l.billing_country),
        MIN(CASE WHEN o.is_sale = 1 THEN o.order_date_key END),
        MAX(CASE WHEN o.is_sale = 1 THEN o.order_date_key END)
    FROM #orders AS o
    JOIN latest AS l
        ON l.customer_key = o.customer_key
       AND l.rn = 1
    GROUP BY o.customer_key;

    IF NOT EXISTS (SELECT 1 FROM mart.dim_customer WHERE customer_key = -1)
        INSERT INTO mart.dim_customer (customer_key, customer_number, has_account)   -- unknown member
        VALUES (-1, N'unbekannt', 0);


    -- ========================================================
    -- FACT_ORDER_ITEMS: net amounts (BR-ORD-03)
    -- ========================================================

    TRUNCATE TABLE mart.fact_order_items;

    INSERT INTO mart.fact_order_items
        (item_id, order_id, order_date_key, customer_key, product_key, variation_id,
         is_sale, quantity, unit_price_net, revenue_before_discount, discount_net,
         net_revenue, tax)
    SELECT
        i.item_id,
        i.order_id,
        o.order_date_key,
        o.customer_key,
        COALESCE(i.product_id, -1),
        i.variation_id,
        o.is_sale,
        i.quantity,
        i.price,
        COALESCE(i.subtotal, 0),
        COALESCE(i.subtotal, 0) - COALESCE(i.total, 0),
        COALESCE(i.total, 0),
        COALESCE(i.total_tax, 0)
    FROM staging.woocommerce_order_items AS i
    JOIN #orders AS o
        ON o.order_id = i.order_id;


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
        (order_id, order_date_key, customer_key, status, is_sale, customer_order_number,
         source_type, utm_source, utm_medium, utm_campaign, device_type, payment_method,
         item_count, quantity, net_revenue, discount_net, shipping_charged, tax_total, order_total)
    SELECT
        o.order_id,
        o.order_date_key,
        o.customer_key,
        o.status,
        o.is_sale,
        CASE WHEN o.is_sale = 1 THEN
            ROW_NUMBER() OVER (PARTITION BY o.customer_key, o.is_sale
                               ORDER BY o.date_created, o.order_id)
        END,
        m.source_type,
        m.utm_source,
        m.utm_medium,
        m.utm_campaign,
        m.device_type,
        o.payment_method,
        COALESCE(l.item_count, 0),
        COALESCE(l.quantity, 0),
        COALESCE(l.net_revenue, 0),
        COALESCE(l.discount_net, 0),
        COALESCE(o.shipping_total, 0),
        COALESCE(o.total_tax, 0),
        COALESCE(o.total, 0)
    FROM #orders AS o
    LEFT JOIN lines AS l
        ON l.order_id = o.order_id
    LEFT JOIN staging.woocommerce_order_meta AS m
        ON m.order_id = o.order_id;


    COMMIT TRANSACTION;

END;
GO


-- ============================================================
-- Run once and check the row counts
-- ============================================================

EXEC mart.usp_load_mart;

SELECT 'dim_date' AS table_name, COUNT(*) AS row_count FROM mart.dim_date
UNION ALL SELECT 'dim_category', COUNT(*) FROM mart.dim_category
UNION ALL SELECT 'dim_product', COUNT(*) FROM mart.dim_product
UNION ALL SELECT 'dim_customer', COUNT(*) FROM mart.dim_customer
UNION ALL SELECT 'fact_orders', COUNT(*) FROM mart.fact_orders
UNION ALL SELECT 'fact_order_items', COUNT(*) FROM mart.fact_order_items;

-- Check: net revenue of completed orders
SELECT COUNT(*) AS sales, SUM(net_revenue) AS net_revenue
FROM mart.fact_orders
WHERE is_sale = 1;
