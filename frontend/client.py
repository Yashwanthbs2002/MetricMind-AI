"""Calls to the MetricMind API. The dashboard never talks to the database itself."""

import httpx
import streamlit as st

from metricmind.config import get_settings

TIMEOUT = httpx.Timeout(90)  # a report or an answer can need several model calls


class ApiError(RuntimeError):
    """An error with a message that can be shown to the user."""


def call(method: str, path: str, **options) -> dict | list:
    key = st.session_state.get("access_key")
    headers = {"X-API-Key": key} if key else {}
    try:
        response = httpx.request(
            method, get_settings().api_url + path, headers=headers, timeout=TIMEOUT, **options
        )
    except httpx.TimeoutException as error:
        raise ApiError("The API took too long to answer. Try again.") from error
    except httpx.TransportError as error:
        raise ApiError("The API is not running. Start it with: uvicorn api.main:app") from error
    if response.is_error:
        raise ApiError(_message(response))
    return response.json()


@st.cache_data(ttl=60, show_spinner=False)
def read(path: str, **parameters) -> dict | list:
    """Read data that may be up to one minute old."""
    return call("GET", path, params=parameters)


def _message(response: httpx.Response) -> str:
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError):
        return f"The API answered with status {response.status_code}."
    if isinstance(detail, list):  # FastAPI's list of wrong fields
        return "; ".join(f"{item['loc'][-1]}: {item['msg']}" for item in detail)
    return detail
