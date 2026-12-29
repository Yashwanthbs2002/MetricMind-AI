"""Isolation Forest for daily metrics.

The model builds many random trees. A day that is easy to separate from the others needs
few splits, so it gets a high score. It looks at several features together, which the
statistical method does not.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from metricmind.anomaly_detection.statistical import detect_anomalies

FEATURE_METRICS = ("orders", "revenue", "average_order_value", "new_customers")


def build_features(kpis: pd.DataFrame) -> pd.DataFrame:
    """Turn daily metrics into features that do not depend on growth or the weekday."""
    features = {}
    for metric in FEATURE_METRICS:
        result = detect_anomalies(kpis[metric])
        error = np.log1p(result["value"]) - np.log1p(result["expected"])
        features[f"{metric}_error"] = error
        features[f"{metric}_change"] = error - error.shift(1)
    return pd.DataFrame(features)


class IsolationForestDetector:
    def __init__(self, random_state: int = 42) -> None:
        self.model = IsolationForest(n_estimators=300, random_state=random_state)

    def fit(self, features: pd.DataFrame) -> "IsolationForestDetector":
        self.model.fit(features.dropna())
        return self

    def score(self, features: pd.DataFrame) -> pd.Series:
        """Return a score for each day. A higher score means more unusual."""
        # A day with no orders has no average order value. Zero means "as expected" there,
        # and the orders feature already shows the problem.
        complete = features.fillna(0)
        return pd.Series(-self.model.score_samples(complete), index=features.index)
