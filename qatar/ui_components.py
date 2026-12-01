"""Reusable Streamlit charts and evidence inspection."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .config import ROOT
from .engine import CATALOGUE, RESEARCH
from .results import METRICS, PALETTE, land_snapshot, model_json
from .story import vision_name

CURVES = ("#8f3452", "#51745b", "#436887", "#ad7037", "#736293", "#537078")


def labels(run):
    return f"{vision_name(run)} · run {run['repetition']}"


def decision_table(rows):
    frame = pd.DataFrame(rows)
    if frame.empty:
        st.caption("No proposals recorded.")
        return
    if "project" in frame:
        frame["project"] = frame["project"].map(lambda code: CATALOGUE.get(code, {}).get("name", code))
    visible = [key for key in ("year", "project", "cell", "municipality", "status", "cost", "reason", "rationale",
                               "allocated_cells", "begins", "opens", "retires", "eventual_status", "opening_effects") if key in frame]
    st.dataframe(frame[visible], width="stretch", hide_index=True,
                 column_config={"cost": st.column_config.NumberColumn("Cost · QAR bn", format="%.2f")})


def map_chart(geo, run, year, key):
    uses = land_snapshot(geo, run, year)
    left, right = min(c["x"] for c in geo), max(c["x"] for c in geo)
    bottom, top = min(c["y"] for c in geo), max(c["y"] for c in geo)
    codes = {code: i for i, code in enumerate(PALETTE)}
    z = np.full((top - bottom + 1, right - left + 1), np.nan)
    text = np.full(z.shape, "", dtype=object)
    for cell in geo:
        row, col = cell["y"] - bottom, cell["x"] - left
        use = uses[cell["id"]]
        z[row, col] = codes[use]
        text[row, col] = f"{cell['id']} · {cell['municipality']}<br>{PALETTE[use][0]}"
    scale = [(position / len(PALETTE), colour) for i, (_, colour) in enumerate(PALETTE.values()) for position in (i, i + 1)]
    fig = go.Figure(go.Heatmap(z=z, x=list(range(left, right + 1)), y=list(range(bottom, top + 1)),
                             text=text, hovertemplate="%{text}<extra></extra>", hoverongaps=False,
                             zmin=-.5, zmax=len(PALETTE) - .5, colorscale=scale, showscale=False))
    fig.update_yaxes(scaleanchor="x", scaleratio=1, visible=False)
    fig.update_xaxes(visible=False)
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=2, b=2), plot_bgcolor="#eee7db", paper_bgcolor="#eee7db")
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False, "scrollZoom": False})


def chart(runs, metric, key):
    title, unit = METRICS[metric]
    fig = go.Figure()
    for i, run in enumerate(runs):
        fig.add_scatter(x=[row["year"] for row in run["annual"]], y=[row[metric] for row in run["annual"]],
                        name=labels(run), mode="lines", line=dict(color=CURVES[i % len(CURVES)], width=2.3))
    fig.update_layout(yaxis_title=f"{title} ({unit})", hovermode="x unified", height=350,
                      plot_bgcolor="#fffcf6", paper_bgcolor="#f8f4ec",
                      legend=dict(orientation="h", y=-.26), margin=dict(l=8, r=8, t=16, b=10))
    fig.update_yaxes(gridcolor="#eee3d5")
    st.plotly_chart(fig, width="stretch", key=key)


def methodology():
    st.markdown((ROOT / "METHODOLOGY.md").read_text())
    st.subheader("Data provenance")
    st.dataframe(pd.DataFrame(RESEARCH), width="stretch", hide_index=True,
                 column_config={"url": st.column_config.LinkColumn("Source")})
    st.download_button("Download provenance", model_json(RESEARCH), "provenance.json", "application/json")
    with st.expander("Investment catalogue engineering parameters"):
        st.dataframe(pd.DataFrame.from_dict(CATALOGUE, orient="index"), width="stretch")
