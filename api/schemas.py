"""What the API accepts. FastAPI refuses anything else with status 422."""

from datetime import date

from pydantic import BaseModel, Field

from metricmind.agents.assistant import ChatMessage
from metricmind.root_cause.verdict import Verdict


class InvestigationRequest(BaseModel):
    metric: str
    start: date
    end: date


class Review(BaseModel):
    verdict: Verdict
    note: str = Field(default="", max_length=1000)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class AssistantQuestion(Question):
    history: list[ChatMessage] = Field(default=[], max_length=20)
