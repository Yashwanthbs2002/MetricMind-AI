"""The scenarios of the evaluation are used here on the sample data."""

from datetime import date, timedelta

import numpy as np
import pytest
from sqlalchemy import text

from evals.scenarios import SCENARIOS
from metricmind.data_quality.checks import CheckResult, Period, run_checks
from metricmind.ingestion.sample_data import GAP_DAY, SPIKE_DAY
from metricmind.root_cause.contribution import comparison_periods
from metricmind.root_cause.investigate import investigate
from metricmind.root_cause.verdict import Verdict, decide

QUIET_DAY = Period(date(2017, 7, 26), date(2017, 7, 26))


def test_spike_is_a_business_change_in_the_right_state(sample):
    result = investigate(sample, "orders", Period(SPIKE_DAY, SPIKE_DAY))

    assert result.decision.verdict == Verdict.BUSINESS_CHANGE
    assert (result.main_segment.dimension, result.main_segment.segment) == ("state", "SP")
    assert result.change.change_percent > 100


def test_gap_is_a_data_problem(sample):
    result = investigate(sample, "orders", Period(GAP_DAY, GAP_DAY))

    assert result.decision.verdict == Verdict.DATA_PROBLEM
    assert "missing_hours" in result.decision.reason


def test_quiet_day_is_not_reported(sample):
    result = investigate(sample, "orders", QUIET_DAY)

    assert result.decision.verdict == Verdict.NOT_ENOUGH_EVIDENCE
    assert all(check.status == "pass" for check in result.checks), result.checks


@pytest.mark.parametrize(
    ("fault", "check"),
    [
        ("missing_day", "late_data"),
        ("cut_off_day", "late_data"),
        ("loaded_twice", "duplicate_orders"),
        ("lost_items", "orders_without_items"),
        ("lost_categories", "empty_categories"),
        ("wrong_price_unit", "price_level"),
        ("wrong_state_codes", "unknown_states"),
    ],
)
def test_each_fault_is_found_by_its_check(sample, fault, check):
    scenario = next(item for item in SCENARIOS if item.name == fault)
    scenario.apply(sample, QUIET_DAY, np.random.default_rng(5))

    status = {result.name: result.status for result in run_checks(sample, QUIET_DAY)}

    assert status[check] == "fail"


def test_failed_load_is_reported(sample):
    sample.execute(
        text(
            "INSERT INTO audit.load_runs (table_name, file_name, status, finished_at) "
            "VALUES ('orders', 'orders.csv', 'failed', now())"
        )
    )

    status = {result.name: result.status for result in run_checks(sample, QUIET_DAY)}

    assert status["last_loads"] == "fail"


def test_new_column_is_reported(sample):
    sample.execute(text("ALTER TABLE core.orders ADD COLUMN surprise text"))

    status = {result.name: result.status for result in run_checks(sample, QUIET_DAY)}

    assert status["schema"] != "pass"


@pytest.mark.parametrize(
    ("period", "message"),
    [
        (Period(date(2017, 7, 2), date(2017, 7, 1)), "before the start"),
        (Period(date(2017, 6, 1), date(2017, 7, 20)), "at most 31 days"),
        (Period(date(2017, 1, 10), date(2017, 1, 10)), "not enough history"),
    ],
)
def test_impossible_periods_are_refused(sample, period, message):
    with pytest.raises(ValueError, match=message):
        investigate(sample, "orders", period)


def test_comparison_periods_start_on_the_same_weekday():
    period = Period(date(2018, 5, 21), date(2018, 5, 31))

    others = comparison_periods(period)

    assert {other.start.weekday() for other in others} == {period.start.weekday()}
    assert {other.days for other in others} == {11}
    assert others[0].end < period.start
    assert others[0].start == period.start - timedelta(days=14)


@pytest.mark.parametrize(
    ("unusual", "status", "verdict"),
    [
        (True, "pass", Verdict.BUSINESS_CHANGE),
        (False, "pass", Verdict.NOT_ENOUGH_EVIDENCE),
        (True, "warn", Verdict.NOT_ENOUGH_EVIDENCE),
        (True, "fail", Verdict.DATA_PROBLEM),
        (False, "fail", Verdict.DATA_PROBLEM),
    ],
)
def test_verdict_rules(unusual, status, verdict):
    assert decide(unusual, [CheckResult("c", "late", status, 1, 1, "")]).verdict == verdict
