"""Measure the verdicts and the root cause ranking on cases with a known answer.

Two ways to decide are compared: the written rules, and a Random Forest that learns from the
same evidence. The forest trains on 2017 cases. Both are measured on 2018 cases, which include
fault types that were hidden until this test.

Run: python -m evals.evaluate_verdicts
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sqlalchemy import text

from evals.scenarios import SCENARIOS, Scenario
from metricmind.data_quality.checks import Period
from metricmind.database.connection import get_engine
from metricmind.root_cause.contribution import explain_change
from metricmind.root_cause.investigate import Investigation, investigate
from metricmind.root_cause.verdict import Verdict

RESULTS = Path(__file__).parent / "results"

TRAIN_DATES = (date(2017, 5, 1), date(2017, 12, 31))
TEST_DATES = (date(2018, 1, 2), date(2018, 8, 14))
KNOWN_EVENTS = (
    Period(date(2017, 11, 16), date(2017, 12, 4)),  # Black Friday
    Period(date(2018, 5, 19), date(2018, 6, 10)),  # truck drivers' strike
)
PERIOD_LENGTHS = (1, 3, 7)
CASES_PER_SCENARIO = 12
LABELS = [str(verdict) for verdict in Verdict]


def pick_period(rng: np.random.Generator, limits: tuple[date, date], length: int) -> Period:
    """Pick a random period that does not touch a known event."""
    while True:
        latest = (limits[1] - limits[0]).days - length
        start = limits[0] + timedelta(days=int(rng.integers(latest)))
        period = Period(start, start + timedelta(days=length - 1))
        if not any(p.start <= period.end and period.start <= p.end for p in KNOWN_EVENTS):
            return period


def evidence_as_numbers(result: Investigation) -> dict[str, float]:
    """The facts that a verdict may use, in the form that a model needs."""
    numbers = {
        "score": result.change.score,
        "size_of_score": abs(result.change.score),
        "change_percent": result.change.change_percent or 0.0,
        "days": result.period.days,
    }
    # The distance to each check's own limit: 1 or more means that the check failed.
    numbers |= {
        f"check_{check.name}": check.observed / check.limit if check.limit else 0.0
        for check in result.checks
    }
    return numbers


def run_case(scenario: Scenario, split: str, number: int) -> dict:
    """Change the data, investigate, and roll everything back."""
    seed = [2026, SCENARIOS.index(scenario), split == "test", number]
    rng = np.random.default_rng(seed)
    limits = TRAIN_DATES if split == "train" else TEST_DATES
    period = pick_period(rng, limits, PERIOD_LENGTHS[number % len(PERIOD_LENGTHS)])

    with get_engine().connect() as connection:
        connection.execute(text(f"SELECT setseed({rng.random():.6f})"))
        truth = scenario.apply(connection, period, rng)
        result = investigate(connection, scenario.metric, period)
        rank = None
        if truth.segment:
            found = explain_change(connection, scenario.metric, period)[truth.dimension]
            names = [segment.segment for segment in found]
            rank = names.index(truth.segment) + 1 if truth.segment in names else 999
        connection.rollback()

    return {
        "scenario": scenario.name,
        "hidden": scenario.hidden,
        "split": split,
        "start": period.start,
        "truth": str(truth.verdict),
        "rules": str(result.decision.verdict),
        "rank": rank,
        **evidence_as_numbers(result),
    }


def _run_job(job: tuple[int, str, int]) -> dict:
    index, split, number = job
    return run_case(SCENARIOS[index], split, number)


def collect_cases() -> pd.DataFrame:
    jobs = [
        (index, split, number)
        for index, scenario in enumerate(SCENARIOS)
        for split in ("train", "test")
        for number in range(CASES_PER_SCENARIO)
        if not (scenario.hidden and split == "train")
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        return pd.DataFrame(pool.map(_run_job, jobs))


def score_verdicts(truth: pd.Series, answer: pd.Series) -> dict:
    precision, recall, f1, count = precision_recall_fscore_support(
        truth, answer, labels=LABELS, average=None, zero_division=0
    )
    return {
        "cases": len(truth),
        "accuracy": round(float((truth == answer).mean()), 3),
        "average_f1": round(f1_score(truth, answer, labels=LABELS, average="macro"), 3),
        "by_verdict": {
            label: {
                "precision": round(precision[i], 3),
                "recall": round(recall[i], 3),
                "f1": round(f1[i], 3),
                "cases": int(count[i]),
            }
            for i, label in enumerate(LABELS)
        },
        "confusion_matrix": {
            "order": LABELS,
            "rows_are_truth": confusion_matrix(truth, answer, labels=LABELS).tolist(),
        },
    }


def summarise(cases: pd.DataFrame) -> dict:
    train, test = cases[cases["split"] == "train"], cases[cases["split"] == "test"].copy()
    facts = list(evidence_columns(cases))
    forest = RandomForestClassifier(
        n_estimators=400, min_samples_leaf=2, class_weight="balanced", random_state=42
    ).fit(train[facts], train["truth"])
    test["forest"] = forest.predict(test[facts])
    probabilities = pd.DataFrame(
        forest.predict_proba(test[facts]), columns=forest.classes_, index=test.index
    )[sorted(LABELS)]

    known, hidden = test[~test["hidden"]], test[test["hidden"]]
    ranked = test[test["rank"].notna()]
    importance = pd.Series(forest.feature_importances_, facts).sort_values(ascending=False)
    return {
        "note": "All cases are simulated changes to real data. Real faults may be harder.",
        "rules": {
            "known_types": score_verdicts(known["truth"], known["rules"]),
            "hidden_fault_accuracy": round(float((hidden["truth"] == hidden["rules"]).mean()), 3),
        },
        "random_forest": {
            "known_types": score_verdicts(known["truth"], known["forest"]),
            "hidden_fault_accuracy": round(float((hidden["truth"] == hidden["forest"]).mean()), 3),
            "roc_auc_known_types": round(
                roc_auc_score(
                    known["truth"],
                    probabilities.loc[known.index],
                    multi_class="ovr",
                    labels=sorted(LABELS),
                ),
                3,
            ),
            "most_used_facts": importance.head(6).round(3).to_dict(),
        },
        "accuracy_by_scenario": {
            name: {
                "cases": len(group),
                "rules": round(float((group["truth"] == group["rules"]).mean()), 2),
                "random_forest": round(float((group["truth"] == group["forest"]).mean()), 2),
            }
            for name, group in test.groupby("scenario", sort=False)
        },
        "root_cause": {
            "cases": len(ranked),
            "correct_group_first": round(float((ranked["rank"] == 1).mean()), 3),
            "correct_group_in_top_3": round(float((ranked["rank"] <= 3).mean()), 3),
        },
    }


def evidence_columns(cases: pd.DataFrame) -> list[str]:
    not_facts = {"scenario", "hidden", "split", "start", "truth", "rules", "rank"}
    return [column for column in cases.columns if column not in not_facts]


def main() -> None:
    cases_file = RESULTS / "verdict_cases.csv"
    if "--reuse" in sys.argv:
        cases = pd.read_csv(cases_file)
    else:
        cases = collect_cases()
        cases.to_csv(cases_file, index=False)
    output = summarise(cases)
    (RESULTS / "verdicts.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
