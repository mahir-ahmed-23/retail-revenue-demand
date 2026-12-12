-- Databricks SQL. The companion notebook defines the retail_transactions view.
-- Count each sale invoice once per product-week, including every line in units.
-- A week containing only credits stays visible with zero sales.
WITH lines AS (
  SELECT
    CAST(DATE_TRUNC('WEEK', order_date) AS DATE) AS week,
    sku, invoice, is_return, units, amount_pence
  FROM retail_transactions
)
SELECT
  week,
  sku,
  SUM(CASE WHEN is_return = 0 THEN units ELSE 0 END) AS units,
  SUM(CASE WHEN is_return = 1 THEN units ELSE 0 END) AS return_units,
  SUM(CASE WHEN is_return = 0 THEN amount_pence ELSE 0 END) AS gross_pence,
  SUM(CASE WHEN is_return = 1 THEN amount_pence ELSE 0 END) AS return_pence,
  COUNT(DISTINCT CASE WHEN is_return = 0 THEN invoice END) AS orders
FROM lines
GROUP BY week, sku
ORDER BY week, sku;
