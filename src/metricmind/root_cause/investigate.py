"""Run one full investigation: measure, check the data, explain, decide."""

import json
import math
from dataclasses import asdict, dataclass
from datetime import timedelta

import pandas as pd
from sqlalchemy import Connection, text

from metricmind.anomaly_detection.statistical import (
    DEFAULT_THRESHOLD,
    WARM_UP_DAYS,
    detect_anomalies,
)
from metricmind.data_quality.checks import CheckResult, Period, run_checks
from metricmind.metrics.definitions import FIRST_DEPENDABLE_DAY, get_metric
from metricmind.metrics.kpis import calculate_kpis, date_limits
from metricmind.root_cause.contribution import (
    SegmentChange,
    comparison_periods,
    explain_change,
)
from metricmind.root_cause.verdict import Decision, decide

MAX_PERIOD_DAYS = 31
UNUSUAL_SCORE = DEFAULT_THRESHOLD
TOP_SEGMENTS = 5

# A group stands out when its own effect moved the total by at least this much.
MAIN_SEGMENT_EFFECT = 0.10
HISTORY_DAYS = WARM_UP_DAYS + 70


@dataclass(frozen=True)
class MetricChange:
    before: float | None  # average of the four comparison periods
    now: float | None
    change_percent: float | None
    score: float  # distance from normal; see anomaly_detection/statistical.py
    unusual_days: list[str]
    is_unusual: bool


@dataclass(frozen=True)
class Investigation:
    metric: str
    period: Period
    change: MetricChange
    checks: list[CheckResult]
    segments: dict[str, list[SegmentChange]]
    main_segment: SegmentChange | None  # the group that stands out, if one does
    decision: Decision

    def to_dict(self) -> dict:
        return json.loads(json.dumps(asdict(self), default=str))


def investigate(connection: Connection, metric_name: str, period: Period) -> Investigation:
    metric = get_metric(metric_name)
    _validate(connection, period)

    change = measure_change(connection, metric_name, period)
    checks = run_checks(connection, period)
    segments = {
        dimension: found[:TOP_SEGMENTS]
        for dimension, found in explain_change(connection, metric.name, period).items()
    }
    return Investigation(
        metric=metric.name,
        period=period,
        change=change,
        checks=checks,
        segments=segments,
        main_segment=find_main_segment(segments),
        decision=decide(change.is_unusual, checks),
    )


def measure_change(connection: Connection, metric_name: str, period: Period) -> MetricChange:
    """Compare the period with earlier ones, and score how unusual it is."""
    others = comparison_periods(period)
    first_day = min(period.start - timedelta(days=HISTORY_DAYS), others[-1].start)
    daily = calculate_kpis(connection, first_day, period.end)

    now = _period_value(daily, metric_name, period)
    earlier = [_period_value(daily, metric_name, other) for other in others]
    known = [value for value in earlier if value is not None]
    before = sum(known) / len(known) if known else None
    percent = (now / before - 1) * 100 if before and now is not None else None

    result = detect_anomalies(
        daily.loc[str(FIRST_DEPENDABLE_DAY) :, metric_name], threshold=UNUSUAL_SCORE
    )
    result = result.loc[str(period.start) : str(period.end)]
    score = _period_score(result["score"].dropna().tolist())
    unusual_days = [f"{day:%Y-%m-%d}" for day in result.index[result["is_anomaly"]]]

    return MetricChange(
        before=_rounded(before),
        now=_rounded(now),
        change_percent=_rounded(percent, 1),
        score=round(score, 1),
        unusual_days=unusual_days,
        is_unusual=abs(score) >= UNUSUAL_SCORE or bool(unusual_days),
    )


def save_investigation(connection: Connection, investigation: Investigation) -> int:
    return connection.execute(
        text(
            "INSERT INTO analytics.investigations "
            "(metric, start_date, end_date, verdict, result) "
            "VALUES (:metric, :start, :end, :verdict, CAST(:result AS jsonb)) "
            "RETURNING investigation_id"
        ),
        {
            "metric": investigation.metric,
            **investigation.period.sql_values(),
            "verdict": investigation.decision.verdict,
            "result": json.dumps(investigation.to_dict()),
        },
    ).scalar_one()


def find_main_segment(segments: dict[str, list[SegmentChange]]) -> SegmentChange | None:
    """Return the group that changed far more than its size explains, if there is one."""
    leaders = [found[0] for found in segments.values() if found]
    leader = max(leaders, key=lambda segment: abs(segment.own_effect), default=None)
    return leader if leader and abs(leader.own_effect) >= MAIN_SEGMENT_EFFECT else None


def _period_score(scores: list[float]) -> float:
    """Combine the daily scores. A small change that lasts many days also becomes unusual.

    Dividing by the square root of n would be right for independent days. Real days are not
    independent, so the divisor is larger and the score grows more slowly.
    """
    if not scores:
        return 0.0
    return sum(scores) / len(scores) ** 0.75


def _period_value(daily: pd.DataFrame, metric_name: str, period: Period) -> float | None:
    """Calculate the metric over a whole period from its daily values."""
    days = daily.loc[str(period.start) : str(period.end)]
    if metric_name == "average_order_value":
        orders_with_items = (days["revenue"] / days["average_order_value"]).sum()
        value = days["revenue"].sum() / orders_with_items if orders_with_items else None
    elif metric_name == "delivery_days":
        value = days["delivery_days"].mean()
    else:
        value = days[metric_name].sum()
    return None if value is None or math.isnan(value) else float(value)


def _rounded(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _validate(connection: Connection, period: Period) -> None:
    if period.end < period.start:
        raise ValueError("The end date is before the start date.")
    if period.days > MAX_PERIOD_DAYS:
        raise ValueError(f"Choose a period of at most {MAX_PERIOD_DAYS} days.")
    limits = date_limits(connection)
    if limits is None:
        raise ValueError("No orders are loaded.")
    earliest = max(limits[0], FIRST_DEPENDABLE_DAY) + timedelta(days=WARM_UP_DAYS)
    if period.start < earliest:
        raise ValueError(f"There is not enough history before {earliest}.")
