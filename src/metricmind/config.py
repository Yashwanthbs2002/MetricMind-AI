"""Application settings, loaded from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    gemini_api_key: SecretStr | None = None
    llm_model: str = "gemini-3.8-flash"

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "metricmind"
    db_user: str = "metricmind_app"
    db_password: SecretStr | None = None

    # A second database account that can only read. The assistant's SQL tool uses it.
    db_reader_user: str = "metricmind_reader"
    db_reader_password: SecretStr | None = None

    # Optional: load the source tables from another database in place of CSV files.
    source_database_url: SecretStr | None = None

    # People must enter this key before they use a feature that costs money.
    app_access_key: SecretStr | None = None
    # Not "localhost": Windows first tries another address for it, which costs two seconds.
    api_url: str = "http://127.0.0.1:8000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
