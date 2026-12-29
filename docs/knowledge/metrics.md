# Metric definitions

Every metric is defined once, in `src/metricmind/metrics/definitions.py`, and calculated by
`sql/queries/kpis.sql`. Daily and weekly values use the same query.

## Revenue

Revenue is the sum of item prices, without freight, by the date the customer placed the order.
The currency is the Brazilian real (BRL). Orders that are canceled later still count, because
their status can change weeks after the purchase and past revenue would keep moving.

## Orders

Orders is the number of orders placed on a date. It includes orders that were canceled later
and orders that have no items. For this reason it can be higher than the number of orders you
get when you join orders with items. On 24 November 2017 there were 1,176 orders, and 1,166 of
them had items.

## New customers

New customers is the number of people who placed their first order in this dataset on a date.
A person is identified by `customer_unique_id`. The column `customer_id` must not be used for
this, because Olist creates a new one for every order.

## Average order value

Average order value (AOV) is revenue divided by the number of orders that have at least one
item. Orders without items are left out, because they have no value to average.

## Delivery time

Delivery time is the average number of days between purchase and delivery, by the date of
delivery. Lower is better. Recent purchases that are still on their way are not included.

## Metrics that are not available

Conversion rate is not available, because the data has no website visits. Customer acquisition
cost is not available, because the data has no marketing spend. Customer retention is not
monitored, because only about 3% of the people in the data ordered more than once.

## Weekly values

A week starts on Monday. The first and last week of the data can be incomplete, so compare
them with care.
