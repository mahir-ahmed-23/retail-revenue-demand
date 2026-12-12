-- GoogleSQL · observed events on 31 January 2021, using the source date.
-- One session is a (user_pseudo_id, ga_session_id) pair, including sessions
-- with no session_start row on the selected date. Never join to UCI sales.
WITH raw_events AS (
  SELECT
    user_pseudo_id AS visitor_id,
    (
      SELECT IF(COUNT(DISTINCT p.value.int_value) = 1, MAX(p.value.int_value), NULL)
      FROM UNNEST(event_params) AS p
      WHERE p.key = 'ga_session_id'
    ) AS session_id,
    event_timestamp AS event_us,
    event_name,
    ecommerce.transaction_id AS transaction_id
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_20210131`
  WHERE event_date = '20210131'
),
-- Common session logic begins here. See check_ga4.py for the Parquet adapter.
events AS (
  SELECT
    visitor_id, session_id, event_us, event_name,
    CASE
      WHEN LOWER(TRIM(transaction_id)) NOT IN ('', '(not set)', '<other>', 'null')
      THEN TRIM(transaction_id)
    END AS order_id
  FROM raw_events
  WHERE LOWER(TRIM(visitor_id)) NOT IN ('', '(not set)', '<other>', 'null')
    AND session_id > 0 AND event_us > 0
),
views AS (
  SELECT
    visitor_id, session_id,
    MIN(CASE WHEN event_name = 'view_item' THEN event_us END) AS view_us,
    SUM(CASE WHEN event_name = 'purchase' THEN 1 ELSE 0 END) AS purchases
  FROM events
  GROUP BY visitor_id, session_id
),
carts AS (
  SELECT v.visitor_id, v.session_id, MIN(e.event_us) AS cart_us
  FROM views AS v
  JOIN events AS e USING (visitor_id, session_id)
  WHERE e.event_name = 'add_to_cart' AND e.event_us > v.view_us
  GROUP BY v.visitor_id, v.session_id
),
checkouts AS (
  SELECT c.visitor_id, c.session_id, MIN(e.event_us) AS checkout_us
  FROM carts AS c
  JOIN events AS e USING (visitor_id, session_id)
  WHERE e.event_name = 'begin_checkout' AND e.event_us > c.cart_us
  GROUP BY c.visitor_id, c.session_id
),
completed AS (
  SELECT c.visitor_id, c.session_id, MIN(e.event_us) AS purchase_us
  FROM checkouts AS c
  JOIN events AS e USING (visitor_id, session_id)
  WHERE e.event_name = 'purchase' AND e.event_us > c.checkout_us
  GROUP BY c.visitor_id, c.session_id
),
-- Audit duplicate purchase IDs separately from the ordered session funnel.
-- Missing IDs cannot identify orders. Several purchases in the same session
-- still represent only one session that reached a purchase.
audit AS (
  SELECT
    COUNT(*) AS valid_events,
    COUNT(DISTINCT visitor_id) AS observed_visitor_ids,
    COUNT(CASE WHEN event_name = 'purchase' THEN 1 END) AS purchase_events,
    COUNT(CASE WHEN event_name = 'purchase' AND order_id IS NULL THEN 1 END)
      AS purchase_events_missing_id,
    COUNT(DISTINCT CASE WHEN event_name = 'purchase' THEN order_id END)
      AS identifiable_order_ids,
    COUNT(CASE WHEN event_name = 'purchase' THEN order_id END)
      - COUNT(DISTINCT CASE WHEN event_name = 'purchase' THEN order_id END)
      AS repeated_purchase_ids_beyond_first
  FROM events
)
SELECT
  (SELECT COUNT(*) FROM raw_events) AS source_events,
  audit.*,
  (SELECT COUNT(*) FROM views) AS sessions,
  (SELECT COUNT(*) FROM views WHERE purchases > 0) AS purchase_sessions_any_path,
  (SELECT COUNT(*) FROM views WHERE view_us IS NOT NULL) AS product_view,
  (SELECT COUNT(*) FROM carts) AS add_to_cart,
  (SELECT COUNT(*) FROM checkouts) AS begin_checkout,
  (SELECT COUNT(*) FROM completed) AS purchase
FROM audit;
