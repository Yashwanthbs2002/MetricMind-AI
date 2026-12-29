"""Write and save the report of a saved investigation."""

import json
from datetime import date

from langchain_core.language_models import BaseChatModel
from sqlalchemy import Engine, text

from metricmind.llm.report import SavedReport, write_report
from metricmind.metrics.definitions import get_metric
from metricmind.rag.store import DocumentStore


def create_report(
    engine: Engine, investigation_id: int, model: BaseChatModel | None, store: DocumentStore
) -> SavedReport | None:
    """Return the new report, or None when the investigation does not exist."""
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT result FROM analytics.investigations WHERE investigation_id = :id"),
            {"id": investigation_id},
        ).scalar_one_or_none()
    if result is None:
        return None

    # The database connection is closed here, because the model can take many seconds.
    report = write_report(result, model, find_background(result, store))
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE analytics.investigations SET report = CAST(:report AS jsonb) "
                "WHERE investigation_id = :id"
            ),
            {"report": json.dumps(report.model_dump()), "id": investigation_id},
        )
    return report


def find_background(result: dict, store: DocumentStore) -> list[dict]:
    """Search the documents for known events on these dates and for the metric's definition."""
    start, end = result["period"]["start"], result["period"]["end"]
    questions = (
        f"known event between {_long_date(start)} and {_long_date(end)}",
        f"definition of {get_metric(result['metric']).label}",
    )
    passages = [passage for question in questions for passage in store.search(question, limit=2)]
    return list({passage["id"]: passage for passage in passages}.values())


def _long_date(iso_date: str) -> str:
    return f"{date.fromisoformat(iso_date):%d %B %Y}".lstrip("0")
