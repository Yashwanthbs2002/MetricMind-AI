"""Write an investigation report.

The language model only explains. The verdict and every number come from the investigation,
and code checks the report before anyone sees it. If the model is missing, fails, or keeps
inventing numbers, a plain report is built from the same evidence.
"""

import logging
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from metricmind.llm.evidence import (
    EVIDENCE_ID,
    VERDICT_TEXT,
    Evidence,
    collect_evidence,
    find_unsupported_numbers,
)
from metricmind.llm.prompts import load_prompt

logger = logging.getLogger(__name__)

ATTEMPTS = 2

NEXT_STEPS = {
    "business_change": "Ask the team that owns the most affected group what changed on these days.",
    "data_problem": "Fix or reload the affected data, then run this investigation again.",
    "not_enough_evidence": "Do not act yet. Check again when more days are available.",
}


class Statement(BaseModel):
    text: str = Field(description="One or two short sentences in simple business language.")
    evidence: list[str] = Field(description="IDs of the facts that support it, such as E2 or D1.")


class Report(BaseModel):
    headline: str = Field(description="One sentence that says what happened.")
    summary: Statement
    findings: list[Statement] = Field(min_length=1, max_length=6)
    recommendations: list[Statement] = Field(min_length=1, max_length=4)
    limitations: list[str] = Field(description="What the evidence cannot show.", max_length=4)


class SavedReport(BaseModel):
    written_by: Literal["language model", "template"]
    note: str | None = None
    verdict: str
    report: Report
    evidence: list[Evidence]


def write_report(
    result: dict, model: BaseChatModel | None, documents: list[dict] | None = None
) -> SavedReport:
    """Return a checked report. It never raises an error because of the language model."""
    evidence = collect_evidence(result, documents)
    note = "No language model is configured."
    if model is not None:
        try:
            report, problems = _ask_model(model, evidence)
            if not problems:
                return _saved("language model", None, result, report, evidence)
            note = f"The model's report was refused: {'; '.join(problems)}"
        except Exception as error:
            # A provider can fail in many ways, and the user still needs a report.
            logger.exception("The language model failed")
            note = f"The language model failed ({type(error).__name__})."
    return _saved("template", note, result, template_report(result, evidence), evidence)


def find_problems(report: Report, evidence: list[Evidence]) -> list[str]:
    """Check that the report only uses facts it was given."""
    known_ids = {item.id for item in evidence}
    statements = [report.summary, *report.findings, *report.recommendations]
    text = " ".join([report.headline, *report.limitations, *(item.text for item in statements)])

    problems = []
    numbers = find_unsupported_numbers(text, " ".join(item.text for item in evidence))
    if numbers:
        problems.append(f"numbers that are not in the evidence: {', '.join(numbers)}")
    used_ids = {i for item in statements for i in item.evidence} | set(EVIDENCE_ID.findall(text))
    if used_ids - known_ids:
        problems.append(f"unknown evidence: {', '.join(sorted(used_ids - known_ids))}")
    if any(not item.evidence for item in [report.summary, *report.findings]):
        problems.append("a finding has no evidence")
    return problems


def template_report(result: dict, evidence: list[Evidence]) -> Report:
    """Build a correct but plain report without a language model."""
    verdict = result["decision"]["verdict"]
    facts = {item.id: item.text for item in evidence}
    findings = [Statement(text=facts["E3"], evidence=["E3"])]
    findings += [
        Statement(text=item.text, evidence=[item.id])
        for item in evidence
        if item.text.startswith("Data check") and "(pass)" not in item.text
    ][:4]
    segment = result.get("main_segment")
    if segment:
        text = (
            f"The group that stands out is {segment['dimension'].replace('_', ' ')} "
            f"{segment['segment']}."
        )
        ids = [
            item.id
            for item in evidence
            if f" {segment['segment']}: " in item.text and item.id.startswith("E")
        ]
        findings.append(Statement(text=text, evidence=ids or ["E3"]))
    return Report(
        headline=f"{VERDICT_TEXT[verdict]}: {result['metric'].replace('_', ' ')}",
        summary=Statement(text=facts["E2"], evidence=["E2"]),
        findings=findings,
        recommendations=[Statement(text=NEXT_STEPS[verdict], evidence=["E4"])],
        limitations=["The data shows what changed. It cannot prove why it changed."],
    )


def _ask_model(model: BaseChatModel, evidence: list[Evidence]) -> tuple[Report, list[str]]:
    writer = model.with_structured_output(Report, method="json_schema")
    facts = "\n".join(
        f"{item.id}: {item.text}" + (f" (document: {item.source})" if item.source else "")
        for item in evidence
    )
    messages = [
        SystemMessage(load_prompt("report")),
        HumanMessage(f"<evidence>\n{facts}\n</evidence>\n\nWrite the report."),
    ]
    for attempt in range(ATTEMPTS):
        report = Report.model_validate(writer.invoke(messages))
        problems = find_problems(report, evidence)
        if not problems:
            break
        logger.warning("Report attempt %s was refused: %s", attempt + 1, problems)
        messages.append(
            HumanMessage(f"Your report was refused: {'; '.join(problems)}. Write it again.")
        )
    return report, problems


def _saved(written_by, note, result, report, evidence) -> SavedReport:
    return SavedReport(
        written_by=written_by,
        note=note,
        verdict=result["decision"]["verdict"],
        report=report,
        evidence=evidence,
    )
