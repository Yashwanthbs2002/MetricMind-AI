"""How the metrics develop, and which days were unusual."""

import pandas as pd
import streamlit as st
from charts import history_chart
from client import read

from metricmind.metrics.definitions import LAST_DEPENDABLE_DAY

DAYS_SHOWN = 180


def show() -> None:
    st.title("Business metrics")
    metrics = {metric["name"]: metric for metric in read("/metrics")}
    histories = {name: _history(name, "day") for name in metrics}
    if histories["orders"].empty:
        st.info("No metrics are stored yet. Run: python -m metricmind.metrics.refresh")
        return

    all_days = histories["orders"]["date"]
    first, last = all_days.min().date(), all_days.max().date()
    shown_until = min(last, LAST_DEPENDABLE_DAY)
    left, middle, right = st.columns(3)
    name = left.selectbox("Metric", list(metrics), format_func=lambda n: metrics[n]["label"])
    grain = middle.segmented_control(
        "Show", ["day", "week"], default="day", format_func={"day": "Days", "week": "Weeks"}.get
    )
    chosen = right.date_input(
        "Period",
        (max(first, shown_until - pd.Timedelta(days=DAYS_SHOWN)), shown_until),
        min_value=first,
        max_value=last,
    )
    if len(chosen) < 2:
        st.info("Choose an end date.")
        return
    start, end = chosen

    _show_tiles(metrics, histories, end)

    metric = metrics[name]
    history = histories[name] if grain != "week" else _history(name, "week")
    history = history[history["date"].between(str(start), str(end))]
    anomalies = pd.DataFrame(
        read("/anomalies", metric=name, start=str(start), end=str(end)) if grain != "week" else []
    )
    st.subheader(metric["label"])
    st.caption(metric["definition"])
    st.plotly_chart(history_chart(history, anomalies, metric["unit"]), width="stretch")

    st.subheader("Unusual days")
    if grain == "week":
        st.caption("Unusual days are detected on daily values. Choose Days to see them.")
    elif anomalies.empty:
        st.write("No unusual days in this period.")
    else:
        st.dataframe(
            anomalies.sort_values("score", key=abs, ascending=False)[
                ["date", "value", "expected", "lower_limit", "upper_limit", "score"]
            ].round(1),
            hide_index=True,
        )
    with st.expander("Show the values as a table"):
        st.dataframe(history, hide_index=True)


def _show_tiles(metrics: dict, histories: dict[str, pd.DataFrame], end) -> None:
    """Compare the last 7 days of the chosen period with the 7 days before them."""
    st.caption(
        f"Daily averages of the 7 days up to {end:%d %b %Y}, compared with the 7 days before"
    )
    for column, (name, metric) in zip(st.columns(len(metrics)), metrics.items(), strict=True):
        values = histories[name].set_index("date")["value"].loc[: str(end)]
        now, before = values.iloc[-7:].mean(), values.iloc[-14:-7].mean()
        column.metric(
            metric["label"],
            "no data" if pd.isna(now) else f"{now:,.1f}",
            f"{now / before - 1:+.1%}" if now >= 0 and before > 0 else None,
            delta_color="inverse" if name == "delivery_days" else "normal",
        )


def _history(name: str, grain: str) -> pd.DataFrame:
    table = pd.DataFrame(read(f"/metrics/{name}/history", grain=grain), columns=["date", "value"])
    table["date"] = pd.to_datetime(table["date"])
    return table
