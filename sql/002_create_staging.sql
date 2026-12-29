-- MetricMind AI: incoming rows as plain text, before they are checked.
-- line_number starts at 2, because line 1 of each CSV file holds the column names.

CREATE SCHEMA staging;

CREATE TABLE staging.product_categories (
    line_number                    integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    product_category_name          text,
    product_category_name_english  text,
    reject_reason                  text
);

CREATE TABLE staging.customers (
    line_number               integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    customer_id               text,
    customer_unique_id        text,
    customer_zip_code_prefix  text,
    customer_city             text,
    customer_state            text,
    reject_reason             text
);

CREATE TABLE staging.sellers (
    line_number             integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    seller_id               text,
    seller_zip_code_prefix  text,
    seller_city             text,
    seller_state            text,
    reject_reason           text
);

CREATE TABLE staging.products (
    line_number                 integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    product_id                  text,
    product_category_name       text,
    product_name_lenght         text,
    product_description_lenght  text,
    product_photos_qty          text,
    product_weight_g            text,
    product_length_cm           text,
    product_height_cm           text,
    product_width_cm            text,
    reject_reason               text
);

CREATE TABLE staging.orders (
    line_number                    integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    order_id                       text,
    customer_id                    text,
    order_status                   text,
    order_purchase_timestamp       text,
    order_approved_at              text,
    order_delivered_carrier_date   text,
    order_delivered_customer_date  text,
    order_estimated_delivery_date  text,
    reject_reason                  text
);

CREATE TABLE staging.order_items (
    line_number          integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    order_id             text,
    order_item_id        text,
    product_id           text,
    seller_id            text,
    shipping_limit_date  text,
    price                text,
    freight_value        text,
    reject_reason        text
);

CREATE TABLE staging.order_payments (
    line_number           integer GENERATED ALWAYS AS IDENTITY (START WITH 2),
    order_id              text,
    payment_sequential    text,
    payment_type          text,
    payment_installments  text,
    payment_value         text,
    reject_reason         text
);
