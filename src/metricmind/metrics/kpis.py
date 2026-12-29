"""Calculate metrics from the database."""

from datetime import date, timedelta
from functools import lru_cache
from typing import Literal

import pandas as pd
from sqlalchemy import Connection, text

from metricmind.config import PROJECT_ROOT
from metricmind.metrics.definitions import METRICS, get_metric

Grain = Literal["day", "week"]


@lru_cache
def _kpi_sql() -> str:
    return (PROJECT_ROOT / "sql" / "queries" / "kpis.sql").read_text(encoding="utf-8")


def date_limits(connection: Connection) -> tuple[date, date] | None:
    """Return the first and last order date, or None when no data is loaded."""
    row = connection.execute(
        text("SELECT min(purchased_at)::date, max(purchased_at)::date FROM core.orders")
    ).one()
    return None if row[0] is None else (row[0], row[1])


def calculate_kpis(
    connection: Connection, start: date, end: date, grain: Grain = "day"
) -> pd.DataFrame:
    """Return one row per day or week from start to end (both included), one column per metric."""
    rows = connection.execute(
        text(_kpi_sql()),
        {"grain": grain, "start": start, "end": end + timedelta(days=1)},
    ).mappings()
    table = pd.DataFrame(rows, columns=["period_start", *_columns()])
    table["period_start"] = pd.to_datetime(table["period_start"])
    return table.set_index("period_start").astype(float)


def segment_totals(
    connection: Connection, metric_name: str, dimension: str, periods: list[tuple[date, date]]
) -> pd.DataFrame:
    """Return one row per segment, such as each state, and one column per period."""
    metric = get_metric(metric_name)
    if dimension not in metric.dimensions:
        raise ValueError(f"{metric.label} cannot be split by '{dimension}'")

    # Both names were checked against our own definitions, so they are safe in the SQL text.
    if metric_name == "revenue":
        value, source = "sum(price)", "analytics.item_facts"
    elif metric_name == "orders":
        value, source = "count(*)", "analytics.order_facts"
    else:
        value, source = "count(*) FILTER (WHERE customer_group = 'new')", "analytics.order_facts"

    rows = connection.execute(
        text(
            f"SELECT number, {dimension} AS segment, ({value})::float AS value "
            f"FROM {source} "
            f"JOIN unnest(CAST(:starts AS date[]), CAST(:ends AS date[])) "
            f"     WITH ORDINALITY AS period (first_day, last_day, number) "
            f"  ON order_date BETWEEN first_day AND last_day "
            f"GROUP BY 1, 2"
        ),
        {"starts": [start for start, _ in periods], "ends": [end for _, end in periods]},
    ).all()
    table = pd.DataFrame(
        0.0, index=sorted({row.segment for row in rows}), columns=range(1, len(periods) + 1)
    )
    for row in rows:
        table.loc[row.segment, row.number] = row.value
    return table


def _columns() -> tuple[str, ...]:
    return ("orders", "revenue", "average_order_value", "new_customers", "delivery_days")


assert set(_columns()) == set(METRICS)
