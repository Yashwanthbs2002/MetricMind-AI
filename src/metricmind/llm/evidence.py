"""Turn an investigation into numbered facts, and check a text against them."""

import re

from pydantic import BaseModel

NUMBER = re.compile(r"(?<![A-Za-z\d])\d+(?:[.,]\d+)*")
EVIDENCE_ID = re.compile(r"\b[ED]\d+\b")
VERDICT_TEXT = {
    "business_change": "Business change",
    "data_problem": "Data problem",
    "not_enough_evidence": "Not enough evidence",
}


class Evidence(BaseModel):
    id: str
    text: str
    source: str | None = None  # the document, when the fact comes from one


def collect_evidence(result: dict, documents: list[dict] | None = None) -> list[Evidence]:
    """Return facts E1, E2... from the investigation and D1, D2... from documents."""
    change, period = result["change"], result["period"]
    name = result["metric"].replace("_", " ")
    texts = [f"The period is {period['start']} to {period['end']}. The metric is {name}."]

    if change["now"] is None or change["before"] is None:
        texts.append(f"There is not enough data to compare {name} with earlier periods.")
    else:
        texts.append(
            f"{name.capitalize()} was {change['now']:,.2f}. The average of the four comparable "
            f"earlier periods was {change['before']:,.2f}. "
            f"That is a change of {change['change_percent']:+.1f}%."
        )
    unusual = ", ".join(change["unusual_days"]) or "none"
    texts.append(f"The anomaly score is {change['score']:.1f}. Unusual days: {unusual}.")
    texts.append(
        f"The verdict is: {VERDICT_TEXT[result['decision']['verdict']]}. "
        f"{result['decision']['reason']}"
    )
    texts += [f"Data check {c['name']} ({c['status']}): {c['message']}" for c in result["checks"]]
    for dimension, segments in result["segments"].items():
        texts += [
            f"{dimension.replace('_', ' ').capitalize()} {s['segment']}: "
            f"{s['before']:,.2f} before, {s['now']:,.2f} now, a change of {s['change']:+,.2f}."
            for s in segments[:3]
        ]

    evidence = [Evidence(id=f"E{n}", text=text) for n, text in enumerate(texts, start=1)]
    evidence += [
        Evidence(id=f"D{n}", text=document["text"], source=document["source"])
        for n, document in enumerate(documents or [], start=1)
    ]
    return evidence


def find_unsupported_numbers(text: str, evidence: str) -> list[str]:
    """Return the numbers in the text that do not appear in the evidence.

    Rounding is allowed: 46 and 46.0 both match 45.98. This proves that a number exists in the
    evidence. It does not prove that the sentence around it is right.
    """
    known = [_to_float(number) for number in NUMBER.findall(evidence)]
    unsupported = []
    for written in NUMBER.findall(EVIDENCE_ID.sub("", text)):
        value = _to_float(written)
        decimals = len(written.split(".")[1]) if "." in written else 0
        tolerance = 0.5 * 10**-decimals + 1e-9
        if not any(abs(value - number) <= tolerance for number in known):
            unsupported.append(written)
    return unsupported


def _to_float(number: str) -> float:
    """Read 1,234.50 as 1234.5. A version-like text such as 1.2.3 keeps its first part."""
    parts = number.replace(",", "").split(".")
    return float(".".join(parts[:2]))
