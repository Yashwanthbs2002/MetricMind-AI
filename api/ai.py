"""Endpoints that use the documents and the language model."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException

from api.dependencies import Documents, MainEngine, Model, ReaderEngine
from api.schemas import AssistantQuestion, Question
from metricmind.agents.assistant import AssistantAnswer, ask_assistant
from metricmind.agents.tools import build_tools
from metricmind.llm.report import SavedReport
from metricmind.llm.save_report import create_report
from metricmind.rag.answer import DocumentAnswer, answer_question

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ai"])


@contextmanager
def model_errors() -> Iterator[None]:
    """Turn any failure of the provider into one clear message. The details go to the log."""
    try:
        yield
    except Exception as error:
        logger.exception("The language model failed")
        raise HTTPException(
            502,
            f"The language model did not answer ({type(error).__name__}). "
            "Check GEMINI_API_KEY and the limits of your Gemini account.",
        ) from error


@router.post("/investigations/{investigation_id}/report")
def write_investigation_report(
    investigation_id: int, engine: MainEngine, model: Model, store: Documents
) -> SavedReport:
    """Write the report. Without a Gemini key, a plain report is made from a template."""
    report = create_report(engine, investigation_id, model, store)
    if report is None:
        raise HTTPException(404, "This investigation does not exist.")
    return report


@router.post("/documents/search")
def search_documents(request: Question, store: Documents) -> list[dict]:
    return store.search(request.question)


@router.post("/documents/answer")
def answer_from_documents(request: Question, model: Model, store: Documents) -> DocumentAnswer:
    """Answer from the documents. Without a Gemini key, only the passages are returned."""
    with model_errors():
        return answer_question(request.question, store, model)


@router.post("/assistant")
def assistant(
    request: AssistantQuestion, model: Model, engine: ReaderEngine, store: Documents
) -> AssistantAnswer:
    if model is None:
        raise HTTPException(503, "The assistant needs GEMINI_API_KEY in your .env file.")
    tools = build_tools(engine, store)
    with model_errors():
        return ask_assistant(request.question, model, tools, request.history)
