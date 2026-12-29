"""Turn the evidence into one of three verdicts."""

from dataclasses import dataclass
from enum import StrEnum

from metricmind.data_quality.checks import CheckResult


class Verdict(StrEnum):
    BUSINESS_CHANGE = "business_change"
    DATA_PROBLEM = "data_problem"
    NOT_ENOUGH_EVIDENCE = "not_enough_evidence"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str


def decide(is_unusual: bool, checks: list[CheckResult]) -> Decision:
    """Data checks come first, because nothing calculated from broken data can be trusted."""
    failed = [check.name for check in checks if check.status == "fail"]
    warned = [check.name for check in checks if check.status == "warn"]

    if failed:
        return Decision(Verdict.DATA_PROBLEM, f"Failed data checks: {', '.join(failed)}.")
    if not is_unusual:
        return Decision(Verdict.NOT_ENOUGH_EVIDENCE, "The metric stayed inside its normal range.")
    if warned:
        return Decision(
            Verdict.NOT_ENOUGH_EVIDENCE,
            f"The change is unusual, but some data checks are doubtful: {', '.join(warned)}.",
        )
    return Decision(Verdict.BUSINESS_CHANGE, "The change is unusual and every data check passed.")
