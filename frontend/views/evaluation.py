"""Show how well the system works, with the numbers that the evaluation scripts saved."""

import pandas as pd
import streamlit as st
from client import read
from labels import VERDICTS, readable


def show() -> None:
    st.title("Evaluation")
    st.caption("These numbers come from evals/results. The cases are simulated, not real faults.")
    results = read("/evaluations")

    if "verdicts" in results:
        _show_verdicts(results["verdicts"])
    if "anomaly_detection" in results:
        st.header("Anomaly detection")
        st.dataframe(
            _flat_table(results["anomaly_detection"]["results"], "Detector"), hide_index=True
        )
    if "retrieval" in results:
        st.header("Document search")
        st.dataframe(_flat_table(results["retrieval"]["methods"], "Method"), hide_index=True)
    with st.expander("All results"):
        st.json(results)


def _show_verdicts(verdicts: dict) -> None:
    st.header("Verdicts")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Method": label,
                    "Average F1, known fault types": verdicts[name]["known_types"]["average_f1"],
                    "Accuracy, hidden fault types": verdicts[name]["hidden_fault_accuracy"],
                }
                for name, label in (("rules", "Rules"), ("random_forest", "Random Forest"))
            ]
        ),
        hide_index=True,
    )
    matrix = verdicts["rules"]["known_types"]["confusion_matrix"]
    names = [VERDICTS[name] for name in matrix["order"]]
    st.markdown("**Rules: right answer (rows) and given answer (columns)**")
    st.dataframe(pd.DataFrame(matrix["rows_are_truth"], index=names, columns=names))


def _flat_table(rows: dict[str, dict], name: str) -> pd.DataFrame:
    """Keep the plain numbers and leave out nested details."""
    return pd.DataFrame(
        [
            {name: readable(key)}
            | {readable(k): v for k, v in row.items() if isinstance(v, int | float)}
            for key, row in rows.items()
        ]
    )
