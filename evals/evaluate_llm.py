"""Measure the language model parts. This makes real, paid calls to Gemini.

Reports: how often is the model's report accepted by the checks?
Assistant: does it reach the same verdict as the fixed investigation, without wrong numbers?

Run: python -m evals.evaluate_llm
"""

import json
from datetime import date
from pathlib import Path

from metricmind.agents.assistant import ask_assistant
from metricmind.agents.tools import build_tools
from metricmind.config import get_settings
from metricmind.data_quality.checks import Period
from metricmind.database.connection import get_reader_engine
from metricmind.llm.client import get_chat_model
from metricmind.llm.report import write_report
from metricmind.llm.save_report import find_background
from metricmind.rag.store import get_store
from metricmind.root_cause.investigate import investigate

RESULTS = Path(__file__).parent / "results"
RUNS = 3  # the same question can get a different answer, so each one is asked three times

CASES = (
    ("orders", date(2017, 11, 24), date(2017, 11, 24)),
    ("orders", date(2018, 5, 21), date(2018, 5, 31)),
    ("orders", date(2018, 8, 2), date(2018, 8, 2)),
    ("orders", date(2018, 3, 5), date(2018, 3, 11)),
    ("revenue", date(2018, 9, 3), date(2018, 9, 9)),
    ("average_order_value", date(2017, 8, 29), date(2017, 8, 29)),
)


def main() -> None:
    engine = get_reader_engine()
    if engine is None:
        raise SystemExit("DB_READER_PASSWORD is not set. See docs/deployment.md.")
    model, store = get_chat_model(), get_store()
    tools = build_tools(engine, store)

    reports, answers = [], []
    for metric, start, end in CASES:
        with engine.connect() as connection:
            result = investigate(connection, metric, Period(start, end)).to_dict()
        right_verdict = result["decision"]["verdict"]
        question = (
            f"Did {metric.replace('_', ' ')} really change from {start} to {end}, "
            "or is it a data problem?"
        )
        for _ in range(RUNS):
            report = write_report(result, model, find_background(result, store))
            reports.append({"accepted": report.written_by == "language model", "note": report.note})

            answer = ask_assistant(question, model, tools)
            # The verdict that the assistant saw. A person still has to read the answers.
            seen = [s.result for s in answer.steps if s.tool == "run_investigation"]
            answers.append(
                {
                    "question": question,
                    "right_verdict": right_verdict,
                    "found_right_verdict": any(f'"{right_verdict}"' in text for text in seen),
                    "tool_calls": len(answer.steps),
                    "tokens": answer.tokens,
                    "unsupported_numbers": answer.unsupported_numbers,
                    "answer": answer.answer,
                }
            )
            print(".", end="", flush=True)
    print()

    output = {
        "model": get_settings().llm_model,
        "reports": {
            "count": len(reports),
            "accepted_by_the_checks": sum(item["accepted"] for item in reports),
            "notes": sorted({item["note"] for item in reports if item["note"]}),
        },
        "assistant": {
            "count": len(answers),
            "found_right_verdict": sum(item["found_right_verdict"] for item in answers),
            "without_unsupported_numbers": sum(not item["unsupported_numbers"] for item in answers),
            "average_tool_calls": round(sum(a["tool_calls"] for a in answers) / len(answers), 1),
            "average_tokens": round(sum(a["tokens"] for a in answers) / len(answers)),
            "answers": answers,
        },
    }
    (RESULTS / "language_model.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({**output, "assistant": {**output["assistant"], "answers": "..."}}, indent=2))


if __name__ == "__main__":
    main()
