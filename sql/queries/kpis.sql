-- One row per day or week with every metric.
-- Parameters: grain ('day' or 'week'), start (included), end (not included).
-- Days without orders are kept, because a missing day is exactly what we want to see.

WITH periods AS (
    SELECT generate_series(
        date_trunc(:grain, CAST(:start AS timestamp)),
        CAST(:end AS timestamp) - interval '1 day',
        CAST('1 ' || :grain AS interval)
    )::date AS period_start
),
placed AS (
    SELECT
        date_trunc(:grain, purchased_at)::date AS period_start,
        count(*) AS orders,
        coalesce(sum(revenue), 0) AS revenue,
        count(revenue) AS orders_with_items,
        count(*) FILTER (WHERE customer_group = 'new') AS new_customers
    FROM analytics.order_facts
    WHERE purchased_at >= CAST(:start AS timestamp) AND purchased_at < CAST(:end AS timestamp)
    GROUP BY 1
),
delivered AS (
    SELECT
        date_trunc(:grain, delivered_at)::date AS period_start,
        avg(extract(epoch FROM delivered_at - purchased_at)) / 86400 AS delivery_days
    FROM core.orders
    WHERE delivered_at >= CAST(:start AS timestamp) AND delivered_at < CAST(:end AS timestamp)
    GROUP BY 1
)
SELECT
    period_start,
    coalesce(orders, 0)::float AS orders,
    coalesce(revenue, 0)::float AS revenue,
    (revenue / nullif(orders_with_items, 0))::float AS average_order_value,
    coalesce(new_customers, 0)::float AS new_customers,
    delivery_days::float AS delivery_days
FROM periods
LEFT JOIN placed USING (period_start)
LEFT JOIN delivered USING (period_start)
ORDER BY period_start;
