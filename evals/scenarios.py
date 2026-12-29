"""Cases with a known answer, made by changing real data inside a transaction.

Nothing is ever saved: the caller must roll the transaction back.
Fault types marked as hidden are never used to train or tune anything.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

import numpy as np
from sqlalchemy import Connection, text

from metricmind.data_quality.checks import Period
from metricmind.root_cause.verdict import Verdict

BIG_STATES = ("SP", "RJ", "MG")
BIG_CATEGORIES = ("health_beauty", "watches_gifts", "bed_bath_table", "sports_leisure")


@dataclass(frozen=True)
class Truth:
    verdict: Verdict
    dimension: str | None = None
    segment: str | None = None


@dataclass(frozen=True)
class Scenario:
    name: str
    apply: Callable[[Connection, Period, np.random.Generator], Truth]
    metric: str = "orders"
    hidden: bool = False


# Building blocks. "chosen" is a temporary table with the orders a scenario works on.


def _choose(connection: Connection, period: Period, share: float, condition: str = "true") -> None:
    connection.execute(text("DROP TABLE IF EXISTS chosen"))
    connection.execute(
        text(
            "CREATE TEMP TABLE chosen ON COMMIT DROP AS "
            "SELECT order_id FROM analytics.order_facts f "
            f"WHERE order_date BETWEEN '{period.start}' AND '{period.end}' "
            f"AND ({condition}) AND random() < {share}"
        )
    )


def _delete(connection: Connection) -> None:
    for table in ("order_items", "order_payments", "orders"):
        connection.execute(
            text(f"DELETE FROM core.{table} WHERE order_id IN (SELECT order_id FROM chosen)")
        )


def _copy(connection: Connection, tag: str, new_people: bool, shift: str = "interval '0'") -> None:
    """Copy the chosen orders under new order IDs, for the same people or for new ones."""
    customer = f"'{tag}' || customer_id" if new_people else "customer_id"
    if new_people:
        connection.execute(
            text(
                "INSERT INTO core.customers "
                f"SELECT '{tag}' || c.customer_id, '{tag}' || c.customer_unique_id, "
                "       c.zip_code_prefix, c.city, c.state "
                "FROM core.customers c JOIN core.orders o USING (customer_id) "
                "WHERE o.order_id IN (SELECT order_id FROM chosen)"
            )
        )
    connection.execute(
        text(
            "INSERT INTO core.orders "
            f"SELECT '{tag}' || order_id, {customer}, status, purchased_at + {shift}, approved_at, "
            "       handed_to_carrier_at, delivered_at, estimated_delivery_at "
            "FROM core.orders WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )
    connection.execute(
        text(
            "INSERT INTO core.order_items "
            f"SELECT '{tag}' || order_id, order_item_id, product_id, seller_id, "
            "       price, freight_value "
            "FROM core.order_items WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )
    connection.execute(
        text(
            "INSERT INTO core.order_payments "
            f"SELECT '{tag}' || order_id, payment_sequential, payment_type, "
            "       installments, payment_value "
            "FROM core.order_payments WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )


def _grow(connection: Connection, period: Period, growth: float, condition: str = "true") -> None:
    """Add new orders from new people, at slightly different times."""
    number = 0
    while growth > 0:
        number += 1
        _choose(connection, period, min(growth, 1), f"({condition}) AND order_id NOT LIKE 'new%'")
        # Stay inside the same day, so that the change does not leave the period.
        _copy(connection, f"new{number}-", new_people=True, shift="interval '0'")
        connection.execute(
            text(
                "UPDATE core.orders SET purchased_at = purchased_at::date + least("
                "  greatest(purchased_at::time - time '00:00' "
                "           + (random() - 0.5) * interval '2 hours', interval '0'), "
                "  interval '23 hours 59 minutes') "
                f"WHERE order_id LIKE 'new{number}-%'"
            )
        )
        growth -= 1


# Data faults


def missing_day(connection, period, rng):
    day = period.start + timedelta(days=int(rng.integers(period.days)))
    _choose(connection, Period(day, day), 1)
    _delete(connection)
    return Truth(Verdict.DATA_PROBLEM)


def cut_off_day(connection, period, rng):
    hour = int(rng.integers(6, 15))
    last_day = Period(period.end, period.end)
    _choose(connection, last_day, 1, f"extract(hour FROM purchased_at) >= {hour}")
    _delete(connection)
    return Truth(Verdict.DATA_PROBLEM)


def loaded_twice(connection, period, rng):
    _choose(connection, period, rng.uniform(0.3, 1))
    _copy(connection, "dup-", new_people=False)
    return Truth(Verdict.DATA_PROBLEM)


def lost_items(connection, period, rng):
    _choose(connection, period, rng.uniform(0.2, 0.7))
    connection.execute(
        text("DELETE FROM core.order_items WHERE order_id IN (SELECT order_id FROM chosen)")
    )
    return Truth(Verdict.DATA_PROBLEM)


def lost_categories(connection, period, rng):
    _choose(connection, period, rng.uniform(0.3, 0.9))
    connection.execute(text("INSERT INTO core.products VALUES ('eval-no-category', NULL)"))
    connection.execute(
        text(
            "UPDATE core.order_items SET product_id = 'eval-no-category' "
            "WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )
    return Truth(Verdict.DATA_PROBLEM)


# Hidden data faults


def wrong_price_unit(connection, period, rng):
    factor = rng.choice([0.01, 0.1, 10])
    _choose(connection, period, rng.uniform(0.6, 1))
    connection.execute(
        text(
            f"UPDATE core.order_items SET price = price * {factor} "
            "WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )
    return Truth(Verdict.DATA_PROBLEM)


def wrong_state_codes(connection, period, rng):
    _choose(connection, period, rng.uniform(0.3, 0.9))
    connection.execute(
        text(
            "UPDATE core.customers SET state = 'XX' WHERE customer_id IN "
            "(SELECT customer_id FROM core.orders JOIN chosen USING (order_id))"
        )
    )
    return Truth(Verdict.DATA_PROBLEM)


def lost_time_of_day(connection, period, rng):
    _choose(connection, period, 1)
    connection.execute(
        text(
            "UPDATE core.orders SET purchased_at = date_trunc('day', purchased_at) "
            "WHERE order_id IN (SELECT order_id FROM chosen)"
        )
    )
    return Truth(Verdict.DATA_PROBLEM)


def sent_again_later(connection, period, rng):
    """Copies that arrive hours later, so they do not look identical."""
    _choose(connection, period, rng.uniform(0.3, 1), "extract(hour FROM purchased_at) < 18")
    _copy(connection, "dup-", new_people=False, shift="interval '3 hours'")
    return Truth(Verdict.DATA_PROBLEM)


def random_rows_lost(connection, period, rng):
    """Rows lost evenly at all hours. This looks exactly like a real fall in demand."""
    _choose(connection, period, rng.uniform(0.4, 0.65))
    _delete(connection)
    return Truth(Verdict.DATA_PROBLEM)


# Business changes


def everything_falls(connection, period, rng):
    _choose(connection, period, rng.uniform(0.4, 0.65))
    _delete(connection)
    return Truth(Verdict.BUSINESS_CHANGE)


def everything_rises(connection, period, rng):
    _grow(connection, period, rng.uniform(0.8, 2))
    return Truth(Verdict.BUSINESS_CHANGE)


def state_falls(connection, period, rng):
    state = str(rng.choice(BIG_STATES))
    _choose(connection, period, rng.uniform(0.7, 0.95), f"state = '{state}'")
    _delete(connection)
    return Truth(Verdict.BUSINESS_CHANGE, "state", state)


def state_rises(connection, period, rng):
    state = str(rng.choice(BIG_STATES))
    _grow(connection, period, rng.uniform(2, 4), f"state = '{state}'")
    return Truth(Verdict.BUSINESS_CHANGE, "state", state)


def category_rises(connection, period, rng):
    category = str(rng.choice(BIG_CATEGORIES))
    condition = (
        "EXISTS (SELECT 1 FROM analytics.item_facts i "
        f"WHERE i.order_id = f.order_id AND i.category = '{category}')"
    )
    _grow(connection, period, rng.uniform(4, 8), condition)
    return Truth(Verdict.BUSINESS_CHANGE, "category", category)


def quiet(connection, period, rng):
    return Truth(Verdict.NOT_ENOUGH_EVIDENCE)


SCENARIOS = (
    Scenario("missing_day", missing_day),
    Scenario("cut_off_day", cut_off_day),
    Scenario("loaded_twice", loaded_twice),
    Scenario("lost_items", lost_items, metric="revenue"),
    Scenario("lost_categories", lost_categories, metric="revenue"),
    Scenario("everything_falls", everything_falls),
    Scenario("everything_rises", everything_rises),
    Scenario("state_falls", state_falls),
    Scenario("state_rises", state_rises),
    Scenario("category_rises", category_rises, metric="revenue"),
    Scenario("quiet", quiet),
    Scenario("quiet_revenue", quiet, metric="revenue"),
    Scenario("wrong_price_unit", wrong_price_unit, metric="revenue", hidden=True),
    Scenario("wrong_state_codes", wrong_state_codes, hidden=True),
    Scenario("lost_time_of_day", lost_time_of_day, hidden=True),
    Scenario("sent_again_later", sent_again_later, hidden=True),
    Scenario("random_rows_lost", random_rows_lost, hidden=True),
)
