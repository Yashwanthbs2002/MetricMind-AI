-- MetricMind AI: tables for clean data (core) and load history (audit).

CREATE SCHEMA core;
CREATE SCHEMA audit;


-- 1. Tables that do not depend on any other table

CREATE TABLE core.product_categories (
    category_name          text PRIMARY KEY,
    category_name_english  text
);

CREATE TABLE core.customers (
    customer_id         text PRIMARY KEY,
    customer_unique_id  text NOT NULL,
    zip_code_prefix     text NOT NULL CHECK (zip_code_prefix ~ '^[0-9]{5}$'),
    city                text NOT NULL,
    state               text NOT NULL CHECK (state ~ '^[A-Z]{2}$')
);

CREATE TABLE core.sellers (
    seller_id        text PRIMARY KEY,
    zip_code_prefix  text NOT NULL CHECK (zip_code_prefix ~ '^[0-9]{5}$'),
    city             text NOT NULL,
    state            text NOT NULL CHECK (state ~ '^[A-Z]{2}$')
);


-- 2. Tables that point to the tables above

CREATE TABLE core.products (
    product_id     text PRIMARY KEY,
    category_name  text REFERENCES core.product_categories (category_name)
);

CREATE TABLE core.orders (
    order_id               text PRIMARY KEY,
    customer_id            text NOT NULL REFERENCES core.customers (customer_id),
    status                 text NOT NULL CHECK (status IN (
                               'created', 'approved', 'invoiced', 'processing',
                               'shipped', 'delivered', 'canceled', 'unavailable'
                           )),
    purchased_at           timestamp NOT NULL,
    approved_at            timestamp,
    handed_to_carrier_at   timestamp,
    delivered_at           timestamp,
    estimated_delivery_at  timestamp NOT NULL
);


-- 3. Tables that point to orders

CREATE TABLE core.order_items (
    order_id       text NOT NULL REFERENCES core.orders (order_id),
    order_item_id  integer NOT NULL CHECK (order_item_id > 0),
    product_id     text NOT NULL REFERENCES core.products (product_id),
    seller_id      text NOT NULL REFERENCES core.sellers (seller_id),
    price          numeric(10, 2) NOT NULL CHECK (price >= 0),
    freight_value  numeric(10, 2) NOT NULL CHECK (freight_value >= 0),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE core.order_payments (
    order_id            text NOT NULL REFERENCES core.orders (order_id),
    payment_sequential  integer NOT NULL CHECK (payment_sequential > 0),
    payment_type        text NOT NULL,
    installments        integer NOT NULL CHECK (installments >= 0),
    payment_value       numeric(10, 2) NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential)
);


-- 4. Load history

CREATE TABLE audit.load_runs (
    load_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name     text NOT NULL,
    file_name      text NOT NULL,
    started_at     timestamptz NOT NULL DEFAULT now(),
    finished_at    timestamptz,
    status         text NOT NULL DEFAULT 'running'
                       CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_read      integer,
    rows_loaded    integer,
    rows_rejected  integer,
    error_message  text
);

CREATE TABLE audit.rejected_rows (
    rejected_row_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    load_id          bigint NOT NULL REFERENCES audit.load_runs (load_id),
    line_number      integer NOT NULL,
    reason           text NOT NULL,
    row_data         jsonb NOT NULL
);


-- 5. Indexes for searches and joins we already know we need

CREATE INDEX orders_purchased_at_idx ON core.orders (purchased_at);
CREATE INDEX orders_customer_id_idx ON core.orders (customer_id);
CREATE INDEX customers_unique_id_idx ON core.customers (customer_unique_id);
CREATE INDEX order_items_product_id_idx ON core.order_items (product_id);