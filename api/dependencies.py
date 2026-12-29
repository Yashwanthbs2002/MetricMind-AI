"""What the endpoints need: database connections, the document store and the language model."""

import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from langchain_core.language_models import BaseChatModel
from sqlalchemy import Connection, Engine

from metricmind.config import get_settings
from metricmind.database.connection import get_engine, get_reader_engine
from metricmind.llm.client import get_chat_model
from metricmind.rag.store import DocumentStore, get_store


def database() -> Iterator[Connection]:
    """Open a transaction. It is saved when the endpoint succeeds and undone when it fails."""
    with get_engine().begin() as connection:
        yield connection


def reader_engine() -> Engine:
    engine = get_reader_engine()
    if engine is None:
        raise HTTPException(503, "The assistant needs DB_READER_PASSWORD. See docs/deployment.md.")
    return engine


def language_model(x_api_key: Annotated[str | None, Header()] = None) -> BaseChatModel | None:
    """Return the language model, or None when no Gemini key is set.

    Every call to the model costs money, so the caller must know the access key.
    """
    settings = get_settings()
    if settings.gemini_api_key is None:
        return None
    if settings.app_access_key is None:
        raise HTTPException(503, "Set APP_ACCESS_KEY in .env before you use the AI features.")
    expected = settings.app_access_key.get_secret_value()
    # compare_digest takes the same time for every wrong key, so it gives no hints.
    if not secrets.compare_digest((x_api_key or "").encode(), expected.encode()):
        raise HTTPException(401, "The access key is missing or wrong.")
    return get_chat_model()


Database = Annotated[Connection, Depends(database)]
MainEngine = Annotated[Engine, Depends(get_engine)]
ReaderEngine = Annotated[Engine, Depends(reader_engine)]
Model = Annotated[BaseChatModel | None, Depends(language_model)]
Documents = Annotated[DocumentStore, Depends(get_store)]
