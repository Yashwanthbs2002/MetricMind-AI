import pytest
from fake_model import FakeModel

from metricmind.llm.evidence import collect_evidence, find_unsupported_numbers
from metricmind.llm.report import Report, Statement, find_problems, write_report

RESULT = {
    "metric": "orders",
    "period": {"start": "2017-11-24", "end": "2017-11-24"},
    "change": {
        "before": 180.25,
        "now": 1176.0,
        "change_percent": 552.4,
        "score": 7.3,
        "unusual_days": ["2017-11-24"],
        "is_unusual": True,
    },
    "checks": [{"name": "late_data", "status": "pass", "message": "Data continues."}],
    "segments": {
        "state": [{"segment": "SP", "before": 80.0, "now": 500.0, "change": 420.0}],
    },
    "main_segment": {"dimension": "state", "segment": "SP"},
    "decision": {"verdict": "business_change", "reason": "Every data check passed."},
}


def make_report(text: str, evidence: str = "E2") -> Report:
    statement = Statement(text=text, evidence=[evidence])
    return Report(
        headline="Orders rose",
        summary=statement,
        findings=[statement],
        recommendations=[statement],
        limitations=[],
    )


GOOD = make_report("Orders rose from about 180 to 1,176, which is 552.4% more.")


def test_good_report_is_accepted():
    saved = write_report(RESULT, FakeModel(GOOD))

    assert saved.written_by == "language model"
    assert saved.report == GOOD


def test_invented_number_gets_one_more_chance():
    model = FakeModel(make_report("Orders rose to 1,300."), GOOD)

    saved = write_report(RESULT, model)

    assert saved.written_by == "language model"
    assert "1,300" in model.requests[1][-1].content


@pytest.mark.parametrize(
    "bad_report",
    [make_report("Orders rose to 1,300."), make_report("Orders rose.", evidence="E99")],
)
def test_template_replaces_a_report_that_stays_wrong(bad_report):
    saved = write_report(RESULT, FakeModel(bad_report, bad_report))

    assert saved.written_by == "template"
    assert "refused" in saved.note


def test_template_is_used_when_the_provider_fails():
    saved = write_report(RESULT, FakeModel(TimeoutError()))

    assert saved.written_by == "template"
    assert "TimeoutError" in saved.note


def test_template_passes_its_own_checks():
    saved = write_report(RESULT, model=None)

    assert find_problems(saved.report, saved.evidence) == []
    assert "SP" in saved.report.findings[-1].text


def test_documents_become_evidence_with_a_source():
    evidence = collect_evidence(RESULT, [{"text": "Black Friday", "source": "events.md"}])

    assert (evidence[-1].id, evidence[-1].source) == ("D1", "events.md")


@pytest.mark.parametrize(
    ("text", "unsupported"),
    [
        ("Orders were 1,176.", []),
        ("Orders rose by 552%.", []),  # rounding is allowed
        ("Orders rose by 552.9%.", ["552.9"]),
        ("See E2 and D14.", []),  # evidence IDs are not numbers
        ("Orders doubled 2 times.", ["2"]),
    ],
)
def test_numbers_are_compared_with_the_evidence(text, unsupported):
    assert find_unsupported_numbers(text, "1176.0 orders, +552.4%") == unsupported
