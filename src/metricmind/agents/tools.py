"""The tools the assistant may use. Every one of them only reads."""

import json
from datetime import date
from typing import Literal

from langchain_core.tools import BaseTool, tool
from sqlalchemy import Engine, text

from metricmind.data_quality.checks import Period, run_checks
from metricmind.metrics.definitions import METRICS
from metricmind.metrics.kpis import calculate_kpis
from metricmind.rag.store import DocumentStore
from metricmind.root_cause.investigate import investigate

MetricName = Literal[tuple(METRICS)]
MAX_ROWS = 50
MAX_POINTS = 62


def build_tools(engine: Engine, store: DocumentStore) -> list[BaseTool]:
    """Create the tools for one conversation. The engine must use the read-only account."""

    @tool
    def get_metric_values(
        metric: MetricName, start: date, end: date, grain: Literal["day", "week"] = "day"
    ) -> str:
        """Return the values of one metric for each day or week, both dates included."""
        with engine.connect() as connection:
            series = calculate_kpis(connection, start, end, grain)[metric].dropna()
        if len(series) > MAX_POINTS:
            raise ValueError(f"Too many values. Use weeks, or at most {MAX_POINTS} days.")
        return _to_json(
            {
                "metric": metric,
                "unit": METRICS[metric].unit,
                "values": {f"{day:%Y-%m-%d}": round(value, 2) for day, value in series.items()},
            }
        )

    @tool
    def find_anomalies(metric: MetricName, start: date, end: date) -> str:
        """List the days in a period on which one metric was unusual, most unusual first."""
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT metric_date, value, expected, score FROM analytics.anomalies "
                    "WHERE metric = :metric AND metric_date BETWEEN :start AND :end "
                    "ORDER BY abs(score) DESC LIMIT 20"
                ),
                {"metric": metric, "start": start, "end": end},
            ).all()
        return _to_json(
            [
                {
                    "date": row.metric_date,
                    "value": round(row.value, 2),
                    "expected": round(row.expected, 2),
                    "score": round(row.score, 1),
                }
                for row in rows
            ]
        )

    @tool
    def check_data_quality(start: date, end: date) -> str:
        """Run every data quality check on a period."""
        with engine.connect() as connection:
            checks = run_checks(connection, Period(start, end))
        return _to_json(
            [{"check": c.name, "status": c.status, "message": c.message} for c in checks]
        )

    @tool
    def run_investigation(metric: MetricName, start: date, end: date) -> str:
        """Find out whether a metric really changed in a period of at most 31 days.

        Compares it with earlier periods, checks the data, finds the groups that changed most,
        and returns a verdict: business_change, data_problem or not_enough_evidence.
        """
        with engine.connect() as connection:
            result = investigate(connection, metric, Period(start, end)).to_dict()
        return _to_json(
            {
                "verdict": result["decision"],
                "change": result["change"],
                "group_that_stands_out": result["main_segment"],
                "top_groups": {
                    name: [
                        {key: item[key] for key in ("segment", "before", "now", "change")}
                        for item in found[:3]
                    ]
                    for name, found in result["segments"].items()
                },
                "checks": {c["name"]: c["status"] for c in result["checks"]},
                "problems": [c["message"] for c in result["checks"] if c["status"] != "pass"],
            }
        )

    @tool
    def search_documents(question: str) -> str:
        """Search metric definitions, known events, data guides and the data dictionary."""
        passages = store.search(question)
        return _to_json([{"source": p["source"], "text": p["text"]} for p in passages])

    @tool
    def run_sql(query: str) -> str:
        """Run one PostgreSQL SELECT query. Returns at most 50 rows.

        Useful views: analytics.order_facts (order_id, purchased_at, order_date, delivered_at,
        customer_unique_id, state, customer_group, item_count, revenue) and
        analytics.item_facts (order_id, order_date, state, customer_group, category, product,
        price). Load history: audit.load_runs, audit.rejected_rows.
        """
        query = query.strip().rstrip(";")
        # A clear message for the model. The real protection is the read-only account.
        if ";" in query or not query.lower().startswith(("select", "with")):
            raise ValueError("Only one SELECT query is allowed.")
        with engine.connect() as connection:
            # Without parameters, a % inside the query stays as it is.
            rows = (
                connection.execution_options(no_parameters=True)
                .exec_driver_sql(f"SELECT * FROM ({query}) AS answer LIMIT {MAX_ROWS}")
                .mappings()
            )
            return _to_json([dict(row) for row in rows])

    return [
        get_metric_values,
        find_anomalies,
        check_data_quality,
        run_investigation,
        search_documents,
        run_sql,
    ]


def _to_json(value: object) -> str:
    return json.dumps(value, default=str, ensure_ascii=False)
