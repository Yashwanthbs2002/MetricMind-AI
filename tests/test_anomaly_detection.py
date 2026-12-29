import numpy as np
import pandas as pd
import pytest

from metricmind.anomaly_detection.statistical import WARM_UP_DAYS, detect_anomalies


@pytest.fixture
def calm_series():
    """200 days around 100, with quieter weekends and a little noise."""
    days = pd.date_range("2017-01-02", periods=200)
    noise = np.random.default_rng(1).normal(1, 0.05, 200)
    return pd.Series(np.where(days.day_of_week >= 5, 70, 100) * noise, index=days)


def test_calm_days_and_weekends_are_normal(calm_series):
    assert detect_anomalies(calm_series)["is_anomaly"].sum() <= 2


@pytest.mark.parametrize("factor", [0.4, 2.5])
def test_drop_and_rise_are_found(calm_series, factor):
    calm_series.iloc[150] *= factor

    result = detect_anomalies(calm_series).iloc[150]

    assert result["is_anomaly"]
    assert (result["score"] > 0) == (factor > 1)


def test_score_does_not_use_later_days(calm_series):
    before = detect_anomalies(calm_series).iloc[:150]
    calm_series.iloc[150:] = 0

    pd.testing.assert_frame_equal(detect_anomalies(calm_series).iloc[:150], before)


def test_first_days_have_no_score(calm_series):
    scores = detect_anomalies(calm_series)["score"]

    assert scores.iloc[: WARM_UP_DAYS - 1].isna().all()
    assert scores.iloc[WARM_UP_DAYS:].notna().all()
