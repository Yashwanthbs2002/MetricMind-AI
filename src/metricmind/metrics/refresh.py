"""Recalculate the stored metrics and anomalies. Safe to run again."""

import logging
import math

import pandas as pd
from sqlalchemy import Connection, text

from metricmind.anomaly_detection.statistical import detect_anomalies
from metricmind.database.connection import get_engine
from metricmind.logging_setup import configure_logging
from metricmind.metrics.definitions import FIRST_DEPENDABLE_DAY
from metricmind.metrics.kpis import calculate_kpis, date_limits

logger = logging.getLogger(__name__)


def refresh_metrics(connection: Connection) -> dict[str, int]:
    """Replace the stored results with new ones. Return how many rows each table has."""
    limits = date_limits(connection)
    if limits is None:
        raise ValueError("No orders are loaded. Run python -m metricmind.ingestion.load_data")

    history, anomalies = [], []
    for grain in ("day", "week"):
        kpis = calculate_kpis(connection, *limits, grain)
        for metric, series in kpis.items():
            history += [
                {"grain": grain, "period": day.date(), "metric": metric, "value": _or_none(value)}
                for day, value in series.items()
            ]
            if grain == "day":
                found = detect_anomalies(series.loc[str(FIRST_DEPENDABLE_DAY) :])
                anomalies += _anomaly_rows(metric, found[found["is_anomaly"]])

    connection.execute(text("DELETE FROM analytics.metric_history"))
    connection.execute(text("DELETE FROM analytics.anomalies"))
    connection.execute(
        text(
            "INSERT INTO analytics.metric_history (grain, period_start, metric, value) "
            "VALUES (:grain, :period, :metric, :value)"
        ),
        history,
    )
    if anomalies:
        connection.execute(
            text(
                "INSERT INTO analytics.anomalies "
                "(metric, metric_date, value, expected, lower_limit, upper_limit, score) "
                "VALUES (:metric, :day, :value, :expected, :lower, :upper, :score)"
            ),
            anomalies,
        )
    return {"metric_history": len(history), "anomalies": len(anomalies)}


def _anomaly_rows(metric: str, found: pd.DataFrame) -> list[dict]:
    columns = ["value", "expected", "lower", "upper", "score"]
    return [
        {"metric": metric, "day": day.date(), **row.astype(float).to_dict()}
        for day, row in found[columns].iterrows()
    ]


def _or_none(value: float) -> float | None:
    return None if math.isnan(value) else float(value)


def main() -> None:
    configure_logging()
    with get_engine().begin() as connection:
        counts = refresh_metrics(connection)
    for table, rows in counts.items():
        print(f"analytics.{table}: {rows:,} rows")


if __name__ == "__main__":
    main()
