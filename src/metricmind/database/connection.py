"""Connection to the PostgreSQL database."""

from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine

from metricmind.config import Settings, get_settings


def build_url(settings: Settings) -> URL:
    if settings.db_password is None:
        raise ValueError("DB_PASSWORD is not set. Add it to your .env file.")

    return URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )


@lru_cache
def get_engine() -> Engine:
    return create_engine(build_url(get_settings()), pool_pre_ping=True)


@lru_cache
def get_reader_engine() -> Engine | None:
    """Return a connection that can only read, or None when it is not set up."""
    settings = get_settings()
    if settings.db_reader_password is None:
        return None
    url = build_url(settings).set(
        username=settings.db_reader_user,
        password=settings.db_reader_password.get_secret_value(),
    )
    return create_engine(url, pool_pre_ping=True)
