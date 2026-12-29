"""The business metrics. Each one is defined here once and calculated in sql/queries/kpis.sql."""

from dataclasses import dataclass
from datetime import date

# Before and after these days Olist has only scattered orders, which say nothing about "normal".
FIRST_DEPENDABLE_DAY = date(2017, 1, 5)
LAST_DEPENDABLE_DAY = date(2018, 8, 21)


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    unit: str
    definition: str
    dimensions: tuple[str, ...]  # empty when parts of the metric do not add up to the total


METRICS = {
    metric.name: metric
    for metric in (
        Metric(
            name="revenue",
            label="Revenue",
            unit="BRL",
            definition="Sum of item prices, without freight, by the date the order was placed.",
            dimensions=("state", "category", "product", "customer_group"),
        ),
        Metric(
            name="orders",
            label="Orders",
            unit="orders",
            definition="Number of orders placed, including orders canceled later.",
            dimensions=("state", "customer_group"),
        ),
        Metric(
            name="new_customers",
            label="New customers",
            unit="customers",
            definition="Number of people who placed their first order in this data.",
            dimensions=("state",),
        ),
        Metric(
            name="average_order_value",
            label="Average order value",
            unit="BRL",
            definition="Revenue divided by the number of orders that have at least one item.",
            dimensions=(),
        ),
        Metric(
            name="delivery_days",
            label="Delivery time",
            unit="days",
            definition="Average days from purchase to delivery, by the date of delivery.",
            dimensions=(),
        ),
    )
}


def get_metric(name: str) -> Metric:
    if name not in METRICS:
        raise ValueError(f"Unknown metric '{name}'. Choose one of: {', '.join(METRICS)}")
    return METRICS[name]
