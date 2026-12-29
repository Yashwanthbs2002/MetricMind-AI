"""Plotly charts with one shared style."""

import pandas as pd
import plotly.graph_objects as go

BLUE, RED, GRAY = "#257de0", "#ec4647", "#8a8a8a"
TEXT, GRID = "#666666", "#ececec"
MAX_BARS = 10


def history_chart(history: pd.DataFrame, anomalies: pd.DataFrame, unit: str) -> go.Figure:
    """Draw one metric over time, and mark the unusual days."""
    figure = go.Figure(
        go.Scatter(
            x=history["date"],
            y=history["value"],
            name="Value",
            mode="lines",
            line={"color": BLUE, "width": 2},
            hovertemplate="%{y:,.1f}<extra>Value</extra>",
        )
    )
    if not anomalies.empty:
        figure.add_scatter(
            x=anomalies["date"],
            y=anomalies["value"],
            name="Unusual day",
            mode="markers",
            marker={
                "color": RED,
                "size": 10,
                "symbol": "diamond",
                "line": {"color": "white", "width": 2},
            },
            customdata=anomalies[["expected", "score"]],
            hovertemplate="expected %{customdata[0]:,.1f}, score %{customdata[1]:.1f}"
            "<extra>Unusual day</extra>",
        )
    _style(figure, height=360)
    figure.update_layout(hovermode="x unified", yaxis_title=unit)
    figure.update_yaxes(rangemode="tozero")
    return figure


def segment_chart(segments: list[dict], unit: str) -> go.Figure:
    """Compare groups by how much they changed, the largest change first."""
    table = pd.DataFrame(segments).head(MAX_BARS)
    table["name"] = table["segment"].str.slice(0, 24)
    figure = go.Figure(
        go.Bar(
            x=table["change"],
            y=table["name"],
            orientation="h",
            marker={"color": BLUE, "cornerradius": 4},
            text=[f"{value:+,.0f}" for value in table["change"]],
            textposition="outside",
            cliponaxis=False,
            customdata=table[["before", "now"]],
            hovertemplate="%{customdata[0]:,.1f} before, %{customdata[1]:,.1f} now"
            "<extra>%{y}</extra>",
        )
    )
    _style(figure, height=90 + 34 * len(table))
    figure.update_layout(xaxis_title=f"Change in {unit}", bargap=0.35)
    figure.update_xaxes(zeroline=True, zerolinecolor=GRAY, automargin=True)
    figure.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return figure


def _style(figure: go.Figure, height: int) -> None:
    figure.update_layout(
        height=height,
        margin={"l": 10, "r": 40, "t": 30, "b": 10},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": TEXT},
        legend={"orientation": "h", "y": 1.12, "x": 0},
    )
    figure.update_xaxes(gridcolor=GRID)
    figure.update_yaxes(gridcolor=GRID)
