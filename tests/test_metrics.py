from datetime import date

import pytest
from sqlalchemy import text

from metricmind.metrics.definitions import METRICS
from metricmind.metrics.kpis import calculate_kpis, segment_totals

START, END = date(2017, 6, 5), date(2017, 6, 18)  # two full weeks


def test_daily_values_match_simple_counts(sample):
    day = calculate_kpis(sample, START, START).iloc[0]

    orders, revenue = sample.execute(
        text(
            "SELECT count(DISTINCT order_id), sum(price) "
            "FROM core.orders JOIN core.order_items USING (order_id) "
            "WHERE purchased_at::date = :day"
        ),
        {"day": START},
    ).one()
    assert day["orders"] == orders
    assert day["revenue"] == pytest.approx(float(revenue))
    assert day["average_order_value"] == pytest.approx(float(revenue) / orders)


def test_weeks_are_the_sum_of_their_days(sample):
    days = calculate_kpis(sample, START, END)
    weeks = calculate_kpis(sample, START, END, "week")

    assert len(days) == 14
    assert weeks["orders"].tolist() == [days["orders"][:7].sum(), days["orders"][7:].sum()]


def test_day_without_orders_is_zero_and_not_missing(sample):
    sample.execute(
        text(
            "CREATE TEMP TABLE gone ON COMMIT DROP AS "
            "SELECT order_id FROM core.orders WHERE purchased_at::date = :day"
        ),
        {"day": START},
    )
    for table in ("order_items", "order_payments", "orders"):
        sample.execute(
            text(f"DELETE FROM core.{table} WHERE order_id IN (SELECT order_id FROM gone)")
        )

    kpis = calculate_kpis(sample, START, END)

    assert len(kpis) == 14
    assert kpis["orders"].iloc[0] == 0


@pytest.mark.parametrize("metric", [name for name, m in METRICS.items() if m.dimensions])
def test_groups_add_up_to_the_total(sample, metric):
    total = calculate_kpis(sample, START, END)[metric].sum()

    for dimension in METRICS[metric].dimensions:
        groups = segment_totals(sample, metric, dimension, [(START, END)])
        assert groups[1].sum() == pytest.approx(total), dimension


def test_unknown_group_is_refused(sample):
    with pytest.raises(ValueError, match="cannot be split"):
        segment_totals(sample, "orders", "state; DROP TABLE core.orders", [(START, END)])
