"""Data quality checks for a period.

Each check compares the period with the 28 days before it, so the limits follow the data's
own normal behaviour. A check returns "pass", "warn" or "fail" and the numbers behind it.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

import pandas as pd
from sqlalchemy import Connection, inspect, text

Status = Literal["pass", "warn", "fail"]

BASELINE_DAYS = 28

# If orders arrive at random, an empty time that usually has 12 orders is very unlikely.
SMALLEST_GAP_ORDERS = 12

BRAZIL_STATES = (
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
    "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
)  # fmt: skip

EXPECTED_COLUMNS = {
    "customers": {"customer_id", "customer_unique_id", "zip_code_prefix", "city", "state"},
    "orders": {
        "order_id", "customer_id", "status", "purchased_at", "approved_at",
        "handed_to_carrier_at", "delivered_at", "estimated_delivery_at",
    },
    "order_items": {
        "order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value",
    },
    "products": {"product_id", "category_name"},
}  # fmt: skip


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # included

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def baseline(self) -> "Period":
        return Period(self.start - timedelta(days=BASELINE_DAYS), self.start - timedelta(days=1))

    def sql_values(self) -> dict[str, date]:
        return {"start": self.start, "end": self.end}


@dataclass(frozen=True)
class CheckResult:
    name: str
    kind: str  # missing, late, duplicate, null, schema or value
    status: Status
    observed: float
    limit: float
    message: str


def run_checks(connection: Connection, period: Period) -> list[CheckResult]:
    return [check(connection, period) for check in CHECKS]


def check_missing_hours(connection: Connection, period: Period) -> CheckResult:
    gaps = [gap for gap in _empty_stretches(connection, period) if not gap.reaches_end]
    worst = max(gaps, key=lambda gap: gap.usual_orders, default=None)
    if worst is None:
        return CheckResult("missing_hours", "missing", "pass", 0, 10, "No suspicious gaps.")
    message = (
        f"The largest gap starts at {worst.start:%Y-%m-%d %H:%M} and lasts {worst.hours} hours. "
        f"It usually holds {worst.share:.1%} of the orders of a period this long."
    )
    return _result("missing_hours", "missing", worst.share * 100, 5, 10, message)


def check_late_data(connection: Connection, period: Period) -> CheckResult:
    gaps = [gap for gap in _empty_stretches(connection, period) if gap.reaches_end]
    if not gaps:
        message = "Data continues until the end of the period."
        return CheckResult("late_data", "late", "pass", 0, 10, message)
    message = (
        f"There are no orders from {gaps[0].start:%Y-%m-%d %H:%M} to the end of the period. "
        f"This time usually holds {gaps[0].share:.1%} of the orders of a period this long."
    )
    return _result("late_data", "late", gaps[0].share * 100, 5, 10, message)


def check_orders_without_items(connection: Connection, period: Period) -> CheckResult:
    now, before = _share(connection, period, "analytics.order_facts", "item_count = 0")
    message = f"{now:.1%} of orders have no items, compared with {before:.1%} before."
    return _result(
        "orders_without_items", "missing", now * 100, before * 100 + 4, before * 100 + 8, message
    )


def check_duplicate_orders(connection: Connection, period: Period) -> CheckResult:
    """Count orders that repeat the same person, hour and value under another order ID."""
    share = connection.execute(
        text(
            "SELECT coalesce(avg((copy_number > 1)::int), 0)::float FROM ("
            "  SELECT row_number() OVER ("
            "    PARTITION BY customer_unique_id, date_trunc('hour', purchased_at), revenue"
            "  ) AS copy_number"
            "  FROM analytics.order_facts WHERE order_date BETWEEN :start AND :end"
            ") numbered"
        ),
        period.sql_values(),
    ).scalar_one()
    message = f"{share:.1%} of orders look like copies: same person, same hour and same value."
    return _result("duplicate_orders", "duplicate", share * 100, 1, 2, message)


def check_empty_categories(connection: Connection, period: Period) -> CheckResult:
    now, before = _share(connection, period, "analytics.item_facts", "category = 'unknown'")
    message = f"{now:.1%} of items have no product category, compared with {before:.1%} before."
    return _result(
        "empty_categories", "null", now * 100, before * 100 + 5, before * 100 + 10, message
    )


def check_missing_payments(connection: Connection, period: Period) -> CheckResult:
    now, before = _share(
        connection,
        period,
        "analytics.order_facts f",
        "NOT EXISTS (SELECT 1 FROM core.order_payments p WHERE p.order_id = f.order_id)",
    )
    message = f"{now:.1%} of orders have no payment, compared with {before:.1%} before."
    return _result(
        "missing_payments", "missing", now * 100, before * 100 + 2, before * 100 + 5, message
    )


def check_unknown_states(connection: Connection, period: Period) -> CheckResult:
    known = ", ".join(f"'{state}'" for state in BRAZIL_STATES)
    now, _ = _share(connection, period, "analytics.order_facts", f"state NOT IN ({known})")
    message = f"{now:.1%} of orders come from a state code that does not exist."
    return _result("unknown_states", "value", now * 100, 0.5, 1, message)


def check_price_level(connection: Connection, period: Period) -> CheckResult:
    """Find prices that changed scale, such as cents loaded as whole reais."""
    now, before = _median_price(connection, period), _median_price(connection, period.baseline())
    if not now or not before:
        return CheckResult("price_level", "value", "pass", 1, 2, "Not enough prices to compare.")
    ratio = max(now / before, before / now)
    message = f"The median item price is {now:,.2f} BRL, compared with {before:,.2f} BRL before."
    return _result("price_level", "value", ratio, 1.6, 2, message)


def check_last_loads(connection: Connection, period: Period) -> CheckResult:
    """Look at the newest load of each table: did it finish, and how much was rejected?"""
    loads = connection.execute(
        text(
            "SELECT DISTINCT ON (table_name) table_name, status, "
            "       coalesce(rows_rejected::float / nullif(rows_read, 0), 0) AS rejected "
            "FROM audit.load_runs ORDER BY table_name, load_id DESC"
        )
    ).all()
    unfinished = [load.table_name for load in loads if load.status != "succeeded"]
    if unfinished:
        message = f"The newest load did not succeed for: {', '.join(unfinished)}."
        return CheckResult("last_loads", "late", "fail", 100, 5, message)
    worst = max((load.rejected for load in loads), default=0)
    message = f"All newest loads succeeded. The highest share of rejected rows is {worst:.1%}."
    return _result("last_loads", "missing", worst * 100, 1, 5, message)


def check_schema(connection: Connection, period: Period) -> CheckResult:
    """Compare the columns in the database with the columns this program was written for."""
    problems = []
    inspector = inspect(connection)
    for table, expected in EXPECTED_COLUMNS.items():
        actual = {column["name"] for column in inspector.get_columns(table, schema="core")}
        problems += [f"{table}.{column} is missing" for column in sorted(expected - actual)]
        problems += [f"{table}.{column} is new" for column in sorted(actual - expected)]
    message = "; ".join(problems) or "All tables have the expected columns."
    return _result("schema", "schema", len(problems), 1, 1, message)


CHECKS: tuple[Callable[[Connection, Period], CheckResult], ...] = (
    check_missing_hours,
    check_late_data,
    check_orders_without_items,
    check_duplicate_orders,
    check_empty_categories,
    check_missing_payments,
    check_unknown_states,
    check_price_level,
    check_last_loads,
    check_schema,
)


def _result(
    name: str, kind: str, observed: float, warn_at: float, fail_at: float, message: str
) -> CheckResult:
    status: Status = "fail" if observed >= fail_at else "warn" if observed >= warn_at else "pass"
    return CheckResult(name, kind, status, round(float(observed), 2), round(fail_at, 2), message)


def _share(
    connection: Connection, period: Period, source: str, condition: str
) -> tuple[float, float]:
    """Return the share of rows that match the condition: in the period, and before it."""
    now, before = connection.execute(
        text(
            f"SELECT avg(({condition})::int) FILTER (WHERE order_date >= :start)::float, "
            f"       avg(({condition})::int) FILTER (WHERE order_date < :start)::float "
            f"FROM {source} WHERE order_date BETWEEN :baseline_start AND :end"
        ),
        {**period.sql_values(), "baseline_start": period.baseline().start},
    ).one()
    return now or 0.0, before or 0.0


def _median_price(connection: Connection, period: Period) -> float | None:
    return connection.execute(
        text(
            "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY i.price)::float "
            "FROM core.order_items i JOIN core.orders o USING (order_id) "
            "WHERE o.purchased_at::date BETWEEN :start AND :end"
        ),
        period.sql_values(),
    ).scalar_one()


@dataclass(frozen=True)
class _Gap:
    start: datetime
    hours: int
    usual_orders: float
    share: float  # usual orders in the gap, as a share of the usual orders in the period
    reaches_end: bool


def _empty_stretches(connection: Connection, period: Period) -> list[_Gap]:
    """Find runs of hours without orders that are too long to be chance.

    An empty hour at night is normal and an empty afternoon is not, so each hour counts by the
    orders it had on average in the 28 days before.
    """
    usual = _hourly_orders(connection, period.baseline())
    usual = usual.groupby(usual.index.hour).mean()
    orders = _hourly_orders(connection, period)
    empty = orders == 0
    run_number = (empty != empty.shift()).cumsum()

    gaps = []
    for _, run in orders[empty].groupby(run_number[empty]):
        usual_orders = float(usual[run.index.hour].sum())
        if usual_orders >= SMALLEST_GAP_ORDERS:
            gaps.append(
                _Gap(
                    start=run.index[0],
                    hours=len(run),
                    usual_orders=usual_orders,
                    share=usual_orders / (usual.sum() * period.days),
                    reaches_end=run.index[-1] == orders.index[-1],
                )
            )
    return gaps


def _hourly_orders(connection: Connection, period: Period) -> pd.Series:
    rows = connection.execute(
        text(
            "SELECT date_trunc('hour', purchased_at) AS hour, count(*) AS orders "
            "FROM core.orders WHERE purchased_at::date BETWEEN :start AND :end GROUP BY 1"
        ),
        period.sql_values(),
    ).all()
    hours = pd.date_range(
        datetime.combine(period.start, time()), periods=period.days * 24, freq="h"
    )
    return pd.Series({row.hour: row.orders for row in rows}, dtype=float).reindex(
        hours, fill_value=0
    )
