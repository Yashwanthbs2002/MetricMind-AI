"""Investigate one change, read the report and review the verdict."""

from datetime import date

import pandas as pd
import streamlit as st
from charts import segment_chart
from client import call, read
from labels import STATUS, VERDICTS, readable

EXAMPLE = (date(2017, 11, 24), date(2017, 11, 24))


def show() -> None:
    st.title("Investigate a change")
    metrics = {metric["name"]: metric for metric in read("/metrics")}

    with st.form("new_investigation"):
        left, right = st.columns(2)
        name = left.selectbox("Metric", list(metrics), format_func=lambda n: metrics[n]["label"])
        dates = right.date_input("Period, at most 31 days", EXAMPLE)
        started = st.form_submit_button("Investigate", type="primary")
    if started:
        if len(dates) < 2:
            st.warning("Choose an end date.")
            return
        with st.spinner("Comparing periods and checking the data..."):
            created = call(
                "POST",
                "/investigations",
                json={"metric": name, "start": str(dates[0]), "end": str(dates[1])},
            )
        st.session_state["investigation"] = created["investigation_id"]

    saved = call("GET", "/investigations")
    if not saved:
        st.info("Choose a metric and a period. The example is Black Friday 2017.")
        return
    ids = [item["investigation_id"] for item in saved]
    names = {
        item[
            "investigation_id"
        ]: f"#{item['investigation_id']} {metrics[item['metric']]['label']}, "
        f"{item['start_date']} to {item['end_date']}: {VERDICTS[item['verdict']]}"
        for item in saved
    }
    if st.session_state.get("investigation") not in ids:
        st.session_state["investigation"] = ids[0]
    chosen = st.selectbox("Saved investigations", ids, format_func=names.get, key="investigation")
    _show_investigation(call("GET", f"/investigations/{chosen}"), metrics)


def _show_investigation(item: dict, metrics: dict) -> None:
    result, unit = item["result"], metrics[item["metric"]]["unit"]
    change = result["change"]

    st.header(VERDICTS[item["verdict"]])
    st.write(result["decision"]["reason"])
    columns = st.columns(4)
    columns[0].metric(f"Now ({unit})", _number(change["now"]))
    columns[1].metric("Usual", _number(change["before"]))
    percent = change["change_percent"]
    columns[2].metric("Change", "unknown" if percent is None else f"{percent:+.1f}%")
    columns[3].metric("Anomaly score", f"{change['score']:.1f}", help="3 or more is unusual.")

    causes, checks, report, review = st.tabs(["Groups", "Data checks", "Report", "Your review"])
    with causes:
        _show_groups(result, unit, metrics[item["metric"]]["dimensions"])
    with checks:
        st.dataframe(
            pd.DataFrame(
                {
                    "Check": [readable(check["name"]) for check in result["checks"]],
                    "Result": [STATUS[check["status"]] for check in result["checks"]],
                    "Details": [check["message"] for check in result["checks"]],
                }
            ),
            hide_index=True,
        )
    with report:
        _show_report(item)
    with review:
        _show_review(item)


def _show_groups(result: dict, unit: str, dimensions: list[str]) -> None:
    leader = result["main_segment"]
    if leader:
        st.write(
            f"**{readable(leader['dimension'])} {leader['segment']}** changed differently "
            "from the rest."
        )
    elif result["segments"]:
        st.write("No single group stands out. The change is broad.")
    else:
        st.write("This metric is an average, so it cannot be split into groups that add up.")
    st.caption("Groups are ordered by how much they differ from the general trend.")
    for dimension in dimensions:
        segments = result["segments"].get(dimension)
        if segments:
            st.subheader(readable(dimension))
            st.plotly_chart(segment_chart(segments, unit), width="stretch", key=dimension)


def _show_report(item: dict) -> None:
    if st.button("Write the report" if item["report"] is None else "Write it again"):
        with st.spinner("Writing and checking the report..."):
            call("POST", f"/investigations/{item['investigation_id']}/report")
        st.rerun()
    saved = item["report"]
    if saved is None:
        return

    if saved["written_by"] == "template":
        st.info(f"This report comes from a template. {saved['note']}")
    else:
        st.caption("Written by a language model. Every number was checked against the evidence.")
    report = saved["report"]
    st.subheader(report["headline"])
    _show_statement(report["summary"])
    for title in ("findings", "recommendations"):
        st.markdown(f"**{readable(title)}**")
        for statement in report[title]:
            _show_statement(statement, "- ")
    st.markdown("**Limitations**")
    for text in report["limitations"]:
        st.markdown(f"- {text}")
    with st.expander("Evidence"):
        for fact in saved["evidence"]:
            source = f" ({fact['source']})" if fact["source"] else ""
            st.markdown(f"**{fact['id']}**{source}: {fact['text']}")


def _show_statement(statement: dict, prefix: str = "") -> None:
    sources = f" [{', '.join(statement['evidence'])}]" if statement["evidence"] else ""
    st.markdown(f"{prefix}{statement['text']}{sources}")


def _show_review(item: dict) -> None:
    if item["reviewed_at"]:
        st.write(f"Your verdict: **{VERDICTS[item['analyst_verdict']]}**")
    options = list(VERDICTS)
    current = item["analyst_verdict"] or item["verdict"]
    with st.form("review"):
        verdict = st.radio(
            "What do you think?", options, options.index(current), format_func=VERDICTS.get
        )
        note = st.text_area("Note", item["analyst_note"] or "", max_chars=1000)
        if st.form_submit_button("Save review"):
            path = f"/investigations/{item['investigation_id']}/review"
            call("PUT", path, json={"verdict": verdict, "note": note})
            st.rerun()


def _number(value: float | None) -> str:
    return "unknown" if value is None else f"{value:,.1f}"
