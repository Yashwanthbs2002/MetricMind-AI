import pytest
from fake_model import FakeModel, calls, says
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.dependencies import database, language_model, reader_engine
from api.main import app
from metricmind.config import Settings
from metricmind.database.connection import get_engine
from metricmind.rag.store import get_store

SPIKE = {"metric": "orders", "start": "2017-08-20", "end": "2017-08-20"}


class NoDocuments:
    def search(self, question, limit=5):
        return []


@pytest.fixture
def client(sample_engine):
    def test_database():
        with sample_engine.begin() as connection:
            yield connection

    app.dependency_overrides = {
        database: test_database,
        get_engine: lambda: sample_engine,
        reader_engine: lambda: sample_engine,
        get_store: NoDocuments,
        language_model: lambda: None,
    }
    yield TestClient(app)
    app.dependency_overrides = {}


def test_health(client):
    response = client.get("/health")

    assert response.json()["status"] == "ok"
    assert response.headers["X-Request-ID"]


def test_history_and_anomalies(client):
    history = client.get("/metrics/orders/history", params={"start": "2017-08-20"}).json()
    anomalies = client.get("/anomalies", params={"metric": "orders"}).json()

    assert history[0]["date"] == "2017-08-20"
    assert "2017-08-20" in [item["date"] for item in anomalies]


def test_investigation_from_start_to_review(client):
    created = client.post("/investigations", json=SPIKE)
    number = created.json()["investigation_id"]
    assert created.status_code == 201
    assert created.json()["verdict"] == "business_change"

    report = client.post(f"/investigations/{number}/report").json()
    assert report["written_by"] == "template"

    review = {"verdict": "data_problem", "note": "The shop ran a test."}
    client.put(f"/investigations/{number}/review", json=review)
    saved = client.get(f"/investigations/{number}").json()
    assert (saved["analyst_verdict"], saved["analyst_note"]) == tuple(review.values())
    assert saved["verdict"] == "business_change"  # the system's own answer is kept
    assert saved["report"]["report"]["headline"]


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("GET", "/metrics/profit/history", None, 422),
        ("GET", "/data-quality?start=2017-01-01&end=2017-12-31", None, 422),
        ("POST", "/investigations", {**SPIKE, "start": "yesterday"}, 422),
        ("POST", "/investigations", {**SPIKE, "metric": "profit"}, 422),
        ("GET", "/investigations/999999", None, 404),
        ("PUT", "/investigations/999999/review", {"verdict": "data_problem"}, 404),
        ("POST", "/investigations/999999/report", None, 404),
        ("POST", "/assistant", {"question": "Hello?"}, 503),
    ],
)
def test_errors_have_a_status_and_a_message(client, method, path, body, status):
    response = client.request(method, path, json=body)

    assert response.status_code == status
    assert response.json()["detail"]


def test_assistant_answers(client):
    model = FakeModel(
        calls("check_data_quality", start="2017-09-10", end="2017-09-10"), says("No.")
    )
    app.dependency_overrides[language_model] = lambda: model

    answer = client.post("/assistant", json={"question": "Can I trust this day?"}).json()

    assert answer["answer"] == "No."
    assert "missing_hours" in answer["steps"][0]["result"]


def test_failing_model_gives_a_clear_error(client):
    app.dependency_overrides[language_model] = lambda: FakeModel(TimeoutError("secret detail"))

    response = client.post("/assistant", json={"question": "Hello?"})

    assert response.status_code == 502
    assert "secret detail" not in response.text


@pytest.mark.parametrize(
    ("settings", "sent_key", "status"),
    [
        ({"gemini_api_key": "g", "app_access_key": "right"}, "wrong", 401),
        ({"gemini_api_key": "g", "app_access_key": "right"}, None, 401),
        ({"gemini_api_key": "g", "app_access_key": None}, "right", 503),
    ],
)
def test_ai_features_need_the_access_key(client, monkeypatch, settings, sent_key, status):
    del app.dependency_overrides[language_model]
    monkeypatch.setattr("api.dependencies.get_settings", lambda: Settings(**settings))
    headers = {"X-API-Key": sent_key} if sent_key else {}

    response = client.post("/documents/answer", json={"question": "What is AOV?"}, headers=headers)

    assert response.status_code == status


def test_database_that_is_down_gives_503(client):
    def broken_database():
        with create_engine("postgresql+psycopg://localhost:1/none").connect() as connection:
            yield connection.execute(text("SELECT 1"))

    app.dependency_overrides[database] = broken_database

    assert client.get("/health").status_code == 503
