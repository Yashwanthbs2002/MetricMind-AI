import pytest
from pydantic import ValidationError

from metricmind.config import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_defaults_are_used_when_nothing_is_set():
    settings = Settings(_env_file=None)

    assert settings.log_level == "INFO"
    assert settings.gemini_api_key is None


def test_environment_variable_overrides_default(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    assert Settings(_env_file=None).log_level == "DEBUG"


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_api_key_is_hidden_when_printed(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")

    settings = Settings(_env_file=None)

    assert "not-a-real-key" not in str(settings)
    assert settings.gemini_api_key.get_secret_value() == "not-a-real-key"
