"""Endpoints that work without a language model."""

import json
from dataclasses import asdict
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text

from api.dependencies import Database
from api.schemas import InvestigationRequest, Review
from metricmind.config import PROJECT_ROOT
from metricmind.data_quality.checks import Period, run_checks
from metricmind.metrics.definitions import METRICS, get_metric
from metricmind.root_cause.investigate import MAX_PERIOD_DAYS, investigate, save_investigation

router = APIRouter(tags=["monitoring"])

INVESTIGATION_COLUMNS = (
    "investigation_id, created_at, metric, start_date, end_date, verdict, "
    "analyst_verdict, analyst_note, reviewed_at"
)


@router.get("/metrics")
def list_metrics() -> list[dict]:
    return [asdict(metric) for metric in METRICS.values()]


@router.get("/metrics/{name}/history")
def metric_history(
    name: str,
    connection: Database,
    grain: Literal["day", "week"] = "day",
    start: date = date.min,
    end: date = date.max,
) -> list[dict]:
    get_metric(name)
    return _rows(
        connection,
        "SELECT period_start AS date, value FROM analytics.metric_history "
        "WHERE metric = :name AND grain = :grain AND period_start BETWEEN :start AND :end "
        "ORDER BY period_start",
        name=name,
        grain=grain,
        start=start,
        end=end,
    )


@router.get("/anomalies")
def list_anomalies(
    connection: Database,
    metric: str | None = None,
    start: date = date.min,
    end: date = date.max,
) -> list[dict]:
    return _rows(
        connection,
        "SELECT metric, metric_date AS date, value, expected, lower_limit, upper_limit, score "
        "FROM analytics.anomalies "
        "WHERE metric_date BETWEEN :start AND :end "
        "  AND (CAST(:metric AS text) IS NULL OR metric = :metric) "
        "ORDER BY metric_date, metric",
        metric=metric,
        start=start,
        end=end,
    )


@router.get("/data-quality")
def data_quality(connection: Database, start: date, end: date) -> list[dict]:
    period = Period(start, end)
    if not 1 <= period.days <= MAX_PERIOD_DAYS:
        raise ValueError(f"Choose a period of 1 to {MAX_PERIOD_DAYS} days.")
    return [asdict(check) for check in run_checks(connection, period)]


@router.get("/loads")
def list_loads(connection: Database, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[dict]:
    return _rows(
        connection, "SELECT * FROM audit.load_runs ORDER BY load_id DESC LIMIT :limit", limit=limit
    )


@router.post("/investigations", status_code=201)
def create_investigation(request: InvestigationRequest, connection: Database) -> dict:
    result = investigate(connection, request.metric, Period(request.start, request.end))
    return _find_investigation(connection, save_investigation(connection, result))


@router.get("/investigations")
def list_investigations(
    connection: Database, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> list[dict]:
    return _rows(
        connection,
        f"SELECT {INVESTIGATION_COLUMNS} FROM analytics.investigations "
        "ORDER BY investigation_id DESC LIMIT :limit",
        limit=limit,
    )


@router.get("/investigations/{investigation_id}")
def read_investigation(investigation_id: int, connection: Database) -> dict:
    return _find_investigation(connection, investigation_id)


@router.put("/investigations/{investigation_id}/review")
def review_investigation(investigation_id: int, review: Review, connection: Database) -> dict:
    connection.execute(
        text(
            "UPDATE analytics.investigations "
            "SET analyst_verdict = :verdict, analyst_note = :note, reviewed_at = now() "
            "WHERE investigation_id = :id"
        ),
        {"verdict": review.verdict, "note": review.note, "id": investigation_id},
    )
    return _find_investigation(connection, investigation_id)


@router.get("/evaluations")
def evaluations() -> dict[str, dict]:
    """Return the saved evaluation results, exactly as the evaluation scripts wrote them."""
    files = sorted((PROJECT_ROOT / "evals" / "results").glob("*.json"))
    return {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in files}


def _find_investigation(connection: Database, investigation_id: int) -> dict:
    rows = _rows(
        connection,
        f"SELECT {INVESTIGATION_COLUMNS}, result, report FROM analytics.investigations "
        "WHERE investigation_id = :id",
        id=investigation_id,
    )
    if not rows:
        raise HTTPException(404, "This investigation does not exist.")
    return rows[0]


def _rows(connection: Database, sql: str, **values: object) -> list[dict]:
    return [dict(row) for row in connection.execute(text(sql), values).mappings()]
