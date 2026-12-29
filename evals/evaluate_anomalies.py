"""Compare the two anomaly detectors on real days with simulated changes.

Real data has no labels, so known changes are added to the real daily metrics. Thresholds are
chosen on 2017 days and the final numbers come from 2018 days that were not used before.

Run: python -m evals.evaluate_anomalies
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score

from metricmind.anomaly_detection.isolation_forest import IsolationForestDetector, build_features
from metricmind.anomaly_detection.statistical import DEFAULT_THRESHOLD, detect_anomalies
from metricmind.database.connection import get_engine
from metricmind.metrics.kpis import calculate_kpis

RESULT_FILE = Path(__file__).parent / "results" / "anomaly_detection.json"

HISTORY_START, HISTORY_END = "2017-01-05", "2018-08-14"
CHOOSE_DAYS = [("2017-05-01", "2017-11-15")]
TEST_DAYS = [("2018-01-02", "2018-05-18"), ("2018-06-10", "2018-08-14")]  # without the strike

RUNS = 30
DAYS_BETWEEN_CHANGES = 12
FACTORS = {"drop 60%": 0.4, "drop 40%": 0.6, "drop 25%": 0.75, "rise 50%": 1.5, "rise 100%": 2.0}
VOLUME_METRICS = ["orders", "revenue", "new_customers"]


def add_changes(
    kpis: pd.DataFrame, days: pd.DatetimeIndex, rng: np.random.Generator
) -> tuple[pd.DataFrame, pd.Series]:
    """Change about one day in twelve. Return the new metrics and the name of each change."""
    changed = kpis.copy()
    names = pd.Series("", index=kpis.index)
    first = rng.integers(DAYS_BETWEEN_CHANGES)
    for day in days[first::DAYS_BETWEEN_CHANGES]:
        name = rng.choice(list(FACTORS))
        changed.loc[day, VOLUME_METRICS] *= FACTORS[name]
        names[day] = name
    return changed, names


def collect_scores(kpis: pd.DataFrame, periods, forest: IsolationForestDetector, seed: int):
    """Return one table with the scores of both detectors for all runs."""
    rng = np.random.default_rng(seed)
    days = pd.DatetimeIndex(
        np.concatenate([pd.date_range(start, end).values for start, end in periods])
    )
    tables = []
    for _ in range(RUNS):
        changed, names = add_changes(kpis, days, rng)
        tables.append(
            pd.DataFrame(
                {
                    "change": names[days],
                    "statistical": detect_anomalies(changed["orders"])["score"].abs()[days],
                    "isolation_forest": forest.score(build_features(changed))[days],
                }
            )
        )
    return pd.concat(tables)


def best_threshold(scores: pd.Series, truth: pd.Series) -> float:
    """Return the threshold with the highest F1 score."""
    options = np.quantile(scores, np.linspace(0.70, 0.995, 120))
    return float(max(options, key=lambda limit: _f1(truth, scores >= limit)))


def measure(scores: pd.Series, table: pd.DataFrame, threshold: float) -> dict:
    truth = table["change"] != ""
    alarms = scores >= threshold
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, alarms, average="binary", zero_division=0
    )
    return {
        "threshold": round(threshold, 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "roc_auc": round(roc_auc_score(truth, scores), 3),
        "recall_by_change": {
            name: round(float(alarms[table["change"] == name].mean()), 3) for name in FACTORS
        },
    }


def false_alarms_per_month(scores: pd.Series, threshold: float) -> float:
    return round(float((scores >= threshold).mean() * 30), 2)


def _f1(truth, alarms) -> float:
    return precision_recall_fscore_support(truth, alarms, average="binary", zero_division=0)[2]


def main() -> None:
    with get_engine().connect() as connection:
        kpis = calculate_kpis(
            connection,
            pd.Timestamp(HISTORY_START).date(),
            pd.Timestamp(HISTORY_END).date(),
        )
    start, end = CHOOSE_DAYS[0]
    forest = IsolationForestDetector().fit(build_features(kpis).loc[start:end])

    choose = collect_scores(kpis, CHOOSE_DAYS, forest, seed=1)
    test = collect_scores(kpis, TEST_DAYS, forest, seed=2)
    quiet_days = pd.concat([kpis.loc[start:end] for start, end in TEST_DAYS]).index
    untouched = {
        "statistical": detect_anomalies(kpis["orders"])["score"].abs()[quiet_days],
        "isolation_forest": forest.score(build_features(kpis))[quiet_days],
    }

    results = {}
    for name in ("statistical", "isolation_forest"):
        threshold = best_threshold(choose[name], choose["change"] != "")
        results[name] = measure(test[name], test, threshold)
        results[name]["false_alarms_per_30_untouched_days"] = false_alarms_per_month(
            untouched[name], threshold
        )
    in_use = measure(test["statistical"], test, DEFAULT_THRESHOLD)
    in_use["false_alarms_per_30_untouched_days"] = false_alarms_per_month(
        untouched["statistical"], DEFAULT_THRESHOLD
    )
    results["statistical_as_used_in_the_app"] = in_use

    output = {
        "test_days": len(quiet_days),
        "runs": RUNS,
        "changed_days_in_test": int((test["change"] != "").sum()),
        "results": results,
    }
    RESULT_FILE.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
