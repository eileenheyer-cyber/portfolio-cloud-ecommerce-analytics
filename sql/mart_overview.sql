-- ============================================================
-- Mart overview: first 5 rows of every mart table
-- Read only. Each SELECT returns its own result grid.
-- Ordered by the first column (the key), so the result is stable.
-- ============================================================

-- Dimensions
SELECT TOP 5 * FROM mart.dim_campaign          ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_category          ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_channel           ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_cost_category     ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_customer          ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_date              ORDER BY 1;
SELECT TOP 5 * FROM mart.dim_product           ORDER BY 1;

-- Facts
SELECT TOP 5 * FROM mart.fact_ad_spend_daily   ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_landing_page_daily ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_operating_costs  ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_order_items      ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_orders           ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_refunds          ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_search_daily     ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_shipping_monthly ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_stock_daily      ORDER BY 1;
SELECT TOP 5 * FROM mart.fact_web_daily        ORDER BY 1;

-- Row count per mart table
SELECT t.name AS table_name, SUM(p.rows) AS row_count
FROM sys.tables AS t
INNER JOIN sys.schemas AS s    ON t.schema_id = s.schema_id
INNER JOIN sys.partitions AS p ON t.object_id = p.object_id AND p.index_id IN (0, 1)
WHERE s.name = 'mart'
GROUP BY t.name
ORDER BY t.name;
