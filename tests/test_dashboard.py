"""Open every page of the dashboard, connected to the API and the sample data."""

from urllib.parse import urlsplit

import client as dashboard_client
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.dependencies import database, get_store
from api.main import app
from metricmind.data_quality.checks import Period
from metricmind.ingestion.sample_data import SPIKE_DAY
from metricmind.root_cause.investigate import investigate, save_investigation


@pytest.fixture
def api(sample_engine, monkeypatch):
    def test_database():
        with sample_engine.begin() as connection:
            yield connection

    app.dependency_overrides = {database: test_database, get_store: lambda: None}
    api = TestClient(app)

    def request(method, url, timeout, **options):
        return api.request(method, urlsplit(url).path, **options)

    monkeypatch.setattr(dashboard_client.httpx, "request", request)
    dashboard_client.read.clear()
    yield api
    app.dependency_overrides = {}


def open_page(name: str) -> AppTest:
    def page(name):
        import importlib

        importlib.import_module(f"views.{name}").show()

    return AppTest.from_function(page, args=(name,), default_timeout=30).run()


@pytest.mark.parametrize(
    ("page", "title"),
    [
        ("overview", "Business metrics"),
        ("investigate", "Investigate a change"),
        ("quality", "Data quality"),
        ("ask", "Assistant"),
        ("evaluation", "Evaluation"),
    ],
)
def test_page_opens(api, page, title):
    result = open_page(page)

    assert not result.exception
    assert result.title[0].value == title


def test_saved_investigation_is_shown(api, sample_engine):
    with sample_engine.begin() as connection:
        found = investigate(connection, "orders", Period(SPIKE_DAY, SPIKE_DAY))
        save_investigation(connection, found)

    result = open_page("investigate")

    assert not result.exception
    assert result.header[0].value == "Business change"
