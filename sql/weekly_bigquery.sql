-- GoogleSQL. Load the seven columns of transactions.csv.gz with explicit types.
-- Rebuild week from the order date. ISO weeks begin on Monday.
-- Distinct orders apply within each product-week only.
WITH lines AS (
  SELECT
    DATE_TRUNC(order_date, ISOWEEK) AS week,
    sku, invoice, is_return, units, amount_pence
  FROM retail.transactions
)
SELECT
  week,
  sku,
  SUM(IF(is_return = 0, units, 0)) AS units,
  SUM(IF(is_return = 1, units, 0)) AS return_units,
  SUM(IF(is_return = 0, amount_pence, 0)) AS gross_pence,
  SUM(IF(is_return = 1, amount_pence, 0)) AS return_pence,
  COUNT(DISTINCT IF(is_return = 0, invoice, NULL)) AS orders
FROM lines
GROUP BY week, sku
ORDER BY week, sku;
