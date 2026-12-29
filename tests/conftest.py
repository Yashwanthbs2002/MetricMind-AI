"""Shared test setup. Everything uses the metricmind_test database, never the real one."""

import pytest
from sqlalchemy import Engine, create_engine, text

from metricmind.config import get_settings
from metricmind.database.connection import build_url
from metricmind.database.create_tables import SCHEMA_FILES, create_tables
from metricmind.ingestion.load_data import load_folder
from metricmind.ingestion.sample_data import write_sample_files
from metricmind.metrics.refresh import refresh_metrics

SCHEMAS = ", ".join([*SCHEMA_FILES, "audit"])


def make_empty_database() -> Engine:
    engine = create_engine(build_url(get_settings()).set(database="metricmind_test"))
    with engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMAS} CASCADE"))
    create_tables(engine)
    return engine


@pytest.fixture
def engine():
    """An empty database, new for each test."""
    engine = make_empty_database()
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def sample_engine(tmp_path_factory):
    """A database with the invented sample data, shared by the tests of one file."""
    if get_settings().db_password is None:
        pytest.skip("DB_PASSWORD is not set")
    folder = tmp_path_factory.mktemp("sample")
    write_sample_files(folder)
    engine = make_empty_database()
    load_folder(engine, folder)
    with engine.begin() as connection:
        connection.execute(text("ANALYZE"))
        refresh_metrics(connection)
    yield engine
    engine.dispose()


@pytest.fixture
def sample(sample_engine):
    """A connection to the sample data. Every change is undone after the test."""
    with sample_engine.connect() as connection:
        yield connection
        connection.rollback()
