"""The MetricMind API.

Run: uvicorn api.main:app --reload
Documentation of every endpoint: http://localhost:8000/docs
"""

import logging
import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError

from api import ai, monitoring
from api.dependencies import Database
from metricmind.config import get_settings
from metricmind.logging_setup import configure_logging

configure_logging()
logger = logging.getLogger("api")

app = FastAPI(title="MetricMind AI", version="1.0.0")
app.include_router(monitoring.router)
app.include_router(ai.router)


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Give each request an ID, so that a user's error can be found in the log."""
    request_id = uuid4().hex[:8]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("%s %s failed [%s]", request.method, request.url.path, request_id)
        response = JSONResponse(
            {"detail": f"Something went wrong. Request ID: {request_id}"}, status_code=500
        )
    logger.info(
        "%s %s %s %.0f ms [%s]",
        request.method,
        request.url.path,
        response.status_code,
        (time.perf_counter() - started) * 1000,
        request_id,
    )
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(ValueError)
def wrong_value(request: Request, error: ValueError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.exception_handler(OperationalError)
def database_down(request: Request, error: OperationalError) -> JSONResponse:
    logger.error("The database is not available: %s", error.orig)
    return JSONResponse({"detail": "The database is not available."}, status_code=503)


@app.exception_handler(ProgrammingError)
def tables_missing(request: Request, error: ProgrammingError) -> JSONResponse:
    logger.error("A query failed: %s", error.orig)
    detail = "A query failed. Check that python -m metricmind.database.create_tables was run."
    return JSONResponse({"detail": detail}, status_code=500)


@app.get("/health", tags=["system"])
def health(connection: Database) -> dict:
    connection.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "language_model": settings.gemini_api_key is not None,
        "assistant": settings.gemini_api_key is not None
        and settings.db_reader_password is not None,
    }
