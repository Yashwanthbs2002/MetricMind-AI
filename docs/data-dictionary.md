# Data dictionary

## core.orders

One row per order.

| Column | Meaning | Can be empty? |
| --- | --- | --- |
| order_id | Identifies the order | No |
| customer_id | Links to core.customers; new for every order | No |
| status | Current state, such as delivered or canceled | No |
| purchased_at | When the customer placed the order; time zone not stated | No |
| approved_at | When the payment was approved | Yes |
| handed_to_carrier_at | When the parcel went to the delivery company | Yes |
| delivered_at | When the customer received it | Yes, if not delivered |
| estimated_delivery_at | Delivery date promised to the customer | No |

## core.order_items

One row per item in an order.

| Column | Meaning | Can be empty? |
| --- | --- | --- |
| order_id | Links to core.orders | No |
| order_item_id | Item number within the order: 1, 2, 3 | No |
| product_id | Links to core.products | No |
| seller_id | Links to core.sellers | No |
| price | Item price in Brazilian reais, without freight | No |
| freight_value | Delivery cost for this item in Brazilian reais | No |

## core.order_payments

One row per payment. An order can be paid in several parts.

| Column | Meaning | Can be empty? |
| --- | --- | --- |
| order_id | Links to core.orders | No |
| payment_sequential | Payment number within the order | No |
| payment_type | Such as credit_card or boleto | No |
| installments | Number of monthly parts | No |
| payment_value | Amount in Brazilian reais, with freight | No |

## core.customers

One row per customer ID, which means one row per order.

| Column | Meaning | Can be empty? |
| --- | --- | --- |
| customer_id | Identifies the customer for one order | No |
| customer_unique_id | Identifies the person over all orders | No |
| zip_code_prefix | First five digits of the postal code, stored as text | No |
| city, state | Where the customer lives; the state is a two-letter code | No |

## core.products, core.product_categories and core.sellers

A product has an ID and a category name in Portuguese, which can be empty. The table
product_categories holds the English name of each category; two categories have none. A seller
has an ID, a postal code, a city and a state.

## analytics.order_facts

A view with one row per order.

| Column | Meaning |
| --- | --- |
| order_date | The date of purchased_at |
| customer_group | "new" for a person's first order in the data, otherwise "returning" |
| item_count | Number of items; 0 when the order has none |
| revenue | Sum of item prices; empty when the order has no items |

## analytics.item_facts

A view with one row per item sold: order, date, state, customer group, category (English name,
or the Portuguese one, or "unknown"), product and price.

## analytics.metric_history, analytics.anomalies and analytics.investigations

Stored results. metric_history has one value per metric and day or week. anomalies has the
unusual days with the expected value, the limits and the score. investigations has each
investigation with its evidence, its report and the analyst's own verdict and note.

## audit.load_runs and audit.rejected_rows

load_runs has one row per file and load: start, end, status, rows read, loaded and rejected.
rejected_rows has each refused row with its line number, all reasons and the original values.
