"""Statistical anomaly detection for a daily metric.

For each day, the expected value uses only earlier days:

    expected = recent level x usual effect of this weekday

The score says how many "normal distances" the real value is away from the expected one.

Two choices matter:
- Medians are used in place of averages, because one extreme day barely moves a median.
- The work is done on logarithms, so "half" and "double" are equally far from normal.
  Without them, a drop could never be further than -100%, while a rise has no limit.
"""

import numpy as np
import pandas as pd

LEVEL_DAYS = 28
WEEKDAY_WEEKS = 8
SPREAD_DAYS = 56
SMALLEST_SPREAD = 0.05  # about 5%, so a very calm period does not make tiny changes alarming
MAD_TO_STANDARD_DEVIATION = 1.4826
DEFAULT_THRESHOLD = 3.0

# Days needed before the first score: level, weekday effect, usual error, then spread.
WARM_UP_DAYS = 21 + 21 + 28 + 28


def detect_anomalies(series: pd.Series, threshold: float = DEFAULT_THRESHOLD) -> pd.DataFrame:
    """Return value, expected, lower, upper, score and is_anomaly for each day.

    The series needs one value per day, without gaps in the dates. The first days
    have no score, because there is not enough history yet.
    """
    log_value = np.log1p(series)

    level = log_value.shift(1).rolling(LEVEL_DAYS, min_periods=LEVEL_DAYS * 3 // 4).median()
    difference = log_value - level
    weekday_effect = difference.groupby(difference.index.day_of_week).transform(
        lambda values: values.shift(1).rolling(WEEKDAY_WEEKS, min_periods=3).median()
    )
    log_expected = level + weekday_effect

    # The level is a few days behind a growing metric. This corrects the usual delay.
    error = log_value - log_expected
    log_expected += error.shift(1).rolling(SPREAD_DAYS, min_periods=28).median()

    error = log_value - log_expected
    distance = error.abs().shift(1).rolling(SPREAD_DAYS, min_periods=28).median()
    spread = (distance * MAD_TO_STANDARD_DEVIATION).clip(lower=SMALLEST_SPREAD)
    score = error / spread

    return pd.DataFrame(
        {
            "value": series,
            "expected": np.expm1(log_expected),
            "lower": np.expm1(log_expected - threshold * spread).clip(lower=0),
            "upper": np.expm1(log_expected + threshold * spread),
            "spread": spread,
            "score": score,
            "is_anomaly": score.abs() >= threshold,
        }
    )
