-- MetricMind AI: business views, stored metrics and saved investigations.

CREATE SCHEMA analytics;


-- 1. Views that define the business terms once

-- One row per order. An order is "returning" when the same person ordered before.
CREATE VIEW analytics.order_facts AS
SELECT
    o.order_id,
    o.purchased_at,
    o.purchased_at::date AS order_date,
    o.delivered_at,
    c.customer_unique_id,
    c.state,
    CASE
        WHEN row_number() OVER (
            PARTITION BY c.customer_unique_id ORDER BY o.purchased_at, o.order_id
        ) = 1 THEN 'new'
        ELSE 'returning'
    END AS customer_group,
    coalesce(i.item_count, 0) AS item_count,
    i.revenue
FROM core.orders o
JOIN core.customers c USING (customer_id)
LEFT JOIN (
    SELECT order_id, count(*) AS item_count, sum(price) AS revenue
    FROM core.order_items
    GROUP BY order_id
) i USING (order_id);

-- One row per item sold.
CREATE VIEW analytics.item_facts AS
SELECT
    f.order_id,
    f.order_date,
    f.state,
    f.customer_group,
    coalesce(pc.category_name_english, p.category_name, 'unknown') AS category,
    i.product_id AS product,
    i.price
FROM analytics.order_facts f
JOIN core.order_items i USING (order_id)
JOIN core.products p USING (product_id)
LEFT JOIN core.product_categories pc USING (category_name);


-- 2. Stored results

CREATE TABLE analytics.metric_history (
    grain          text NOT NULL CHECK (grain IN ('day', 'week')),
    period_start   date NOT NULL,
    metric         text NOT NULL,
    value          double precision,
    calculated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (grain, metric, period_start)
);

CREATE TABLE analytics.anomalies (
    metric         text NOT NULL,
    metric_date    date NOT NULL,
    value          double precision NOT NULL,
    expected       double precision NOT NULL,
    lower_limit    double precision NOT NULL,
    upper_limit    double precision NOT NULL,
    score          double precision NOT NULL,
    calculated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (metric, metric_date)
);

CREATE TABLE analytics.investigations (
    investigation_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at        timestamptz NOT NULL DEFAULT now(),
    metric            text NOT NULL,
    start_date        date NOT NULL,
    end_date          date NOT NULL CHECK (end_date >= start_date),
    verdict           text NOT NULL,
    result            jsonb NOT NULL,
    report            jsonb,
    analyst_verdict   text,
    analyst_note      text,
    reviewed_at       timestamptz
);
