-- Monthly revenue by category (USD)
SELECT substr(order_date, 1, 7) AS month, category,
       COUNT(*) AS orders, SUM(quantity) AS units,
       ROUND(SUM(quantity * unit_price_cents) / 100.0, 2) AS revenue_usd
FROM orders GROUP BY month, category ORDER BY month, category;

-- Revenue by customer region
SELECT c.region, ROUND(SUM(o.quantity * o.unit_price_cents) / 100.0, 2) AS revenue_usd
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.region ORDER BY revenue_usd DESC;

-- Pipeline history and rejected records
SELECT * FROM runs ORDER BY run_id DESC;
SELECT run_id, line_number, reason, raw_json FROM rejected_rows ORDER BY run_id, line_number;
