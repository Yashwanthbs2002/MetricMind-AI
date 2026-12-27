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