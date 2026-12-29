"""Find which groups explain a change."""

from dataclasses import dataclass
from datetime import timedelta

import pandas as pd
from sqlalchemy import Connection

from metricmind.data_quality.checks import Period
from metricmind.metrics.definitions import get_metric
from metricmind.metrics.kpis import segment_totals

COMPARISON_PERIODS = 4


@dataclass(frozen=True)
class SegmentChange:
    dimension: str
    segment: str
    before: float  # average of the comparison periods
    now: float
    change: float
    contribution: float  # share of the total change that this segment explains
    usual_share: float  # share of the metric that this segment normally has
    # What this segment added or removed beyond the general trend, as a share of the usual
    # total. If every segment moved by the same percentage, this is zero for all of them.
    own_effect: float


def comparison_periods(period: Period) -> list[Period]:
    """Return the four earlier periods of the same length that start on the same weekday."""
    step = -(-period.days // 7) * 7  # the length, rounded up to whole weeks
    return [
        Period(period.start - timedelta(days=step * n), period.end - timedelta(days=step * n))
        for n in range(1, COMPARISON_PERIODS + 1)
    ]


def explain_change(
    connection: Connection, metric_name: str, period: Period
) -> dict[str, list[SegmentChange]]:
    """For each dimension, return its segments. The largest effect of its own comes first."""
    return {
        dimension: _explain_dimension(connection, metric_name, dimension, period)
        for dimension in get_metric(metric_name).dimensions
    }


def _explain_dimension(
    connection: Connection, metric_name: str, dimension: str, period: Period
) -> list[SegmentChange]:
    periods = [period, *comparison_periods(period)]
    totals = segment_totals(
        connection, metric_name, dimension, [(item.start, item.end) for item in periods]
    )
    table = pd.DataFrame({"now": totals[1], "before": totals.drop(columns=1).mean(axis=1)})
    table["change"] = table["now"] - table["before"]
    total_change, total_before = table["change"].sum(), table["before"].sum()
    if total_change == 0 or total_before == 0:
        return []

    growth = table["now"].sum() / total_before
    segments = [
        SegmentChange(
            dimension=dimension,
            segment=str(name),
            before=round(float(row["before"]), 2),
            now=round(float(row["now"]), 2),
            change=round(float(row["change"]), 2),
            contribution=round(float(row["change"] / total_change), 4),
            usual_share=round(float(row["before"] / total_before), 4),
            own_effect=round(float(row["now"] - row["before"] * growth) / total_before, 4),
        )
        for name, row in table.iterrows()
    ]
    return sorted(segments, key=lambda segment: abs(segment.own_effect), reverse=True)
