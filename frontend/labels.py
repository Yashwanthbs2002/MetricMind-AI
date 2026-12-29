"""Words and icons that several pages share."""

VERDICTS = {
    "business_change": "Business change",
    "data_problem": "Data problem",
    "not_enough_evidence": "Not enough evidence",
}
STATUS = {"pass": "✅ Pass", "warn": "⚠️ Doubtful", "fail": "❌ Fail"}


def readable(name: str) -> str:
    return name.replace("_", " ").capitalize()
