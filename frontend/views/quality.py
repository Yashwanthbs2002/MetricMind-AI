"""Check the data of a period and see the load history."""

from datetime import date

import pandas as pd
import streamlit as st
from client import read
from labels import STATUS, readable


def show() -> None:
    st.title("Data quality")
    dates = st.date_input("Period, at most 31 days", (date(2018, 8, 1), date(2018, 8, 7)))
    if len(dates) < 2:
        st.info("Choose an end date.")
        return
    checks = pd.DataFrame(read("/data-quality", start=str(dates[0]), end=str(dates[1])))
    failed = int((checks["status"] == "fail").sum())
    if failed:
        st.error(f"{failed} of {len(checks)} checks failed. Do not trust these days yet.")
    else:
        st.success(f"No check failed ({len(checks)} checks).")
    st.dataframe(
        pd.DataFrame(
            {
                "Check": checks["name"].map(readable),
                "Kind of problem": checks["kind"].map(readable),
                "Result": checks["status"].map(STATUS),
                "Details": checks["message"],
            }
        ),
        hide_index=True,
    )

    st.subheader("Load history")
    loads = pd.DataFrame(read("/loads"))
    if loads.empty:
        st.write("Nothing has been loaded yet.")
    else:
        st.dataframe(loads, hide_index=True)
