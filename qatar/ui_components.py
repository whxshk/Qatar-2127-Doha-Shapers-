"""Reusable Streamlit charts and evidence inspection."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .config import ROOT, START
from .engine import CATALOGUE, RESEARCH
from .results import METRICS, PALETTE, land_snapshot, model_json
from .story import vision_name

MAP_WATER = "#e9ede7"
MAP_INK = "#57534b"
MAP_MUTED_LAND = "#cbd2c9"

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


def land_use_figure(geo, run, year, *, land_use=None):
    uses = land_snapshot(geo, run, year)
    previous = land_snapshot(geo, run, year - 1) if year > START else uses
    left, right = min(c["x"] for c in geo), max(c["x"] for c in geo)
    bottom, top = min(c["y"] for c in geo), max(c["y"] for c in geo)
    codes = {code: i for i, code in enumerate(PALETTE)}
    colors = [color for _, color in PALETTE.values()]
    muted_code = len(colors)
    if land_use is not None:
        colors.append(MAP_MUTED_LAND)
    z = np.full((top - bottom + 1, right - left + 1), np.nan)
    text = np.full(z.shape, "", dtype=object)
    for cell in geo:
        row, col = cell["y"] - bottom, cell["x"] - left
        use = uses[cell["id"]]
        prior_use = previous[cell["id"]]
        z[row, col] = codes[use] if land_use is None or use == land_use else muted_code
        text[row, col] = f"{cell['id']} · {cell['municipality']}<br>{PALETTE[use][0]}"
        if prior_use != use:
            text[row, col] += f"<br>{year - 1} · {PALETTE[prior_use][0]}"
    scale = [(position / len(colors), color) for i, color in enumerate(colors) for position in (i, i + 1)]
    fig = go.Figure(go.Heatmap(z=z, x=list(range(left, right + 1)), y=list(range(bottom, top + 1)),
                             text=text, hovertemplate="%{text}<extra></extra>", hoverongaps=False,
                             zmin=-.5, zmax=len(colors) - .5, colorscale=scale, zsmooth=False, showscale=False))
    fig.update_yaxes(range=[bottom - 4, top + 4], scaleanchor="x", scaleratio=1, visible=False)
    fig.update_xaxes(range=[left - 4, right + 7], constrain="range", visible=False)
    fig.update_layout(height=490, margin=dict(l=12, r=12, t=18, b=16), plot_bgcolor=MAP_WATER,
                      paper_bgcolor=MAP_WATER, hoverlabel=dict(bgcolor="#fffaf1", font_color=MAP_INK))
    fig.add_annotation(x=left + 2, y=top - 7, ax=0, ay=21, text="N", showarrow=True, arrowhead=2,
                       arrowsize=1, arrowcolor=MAP_INK, font=dict(color=MAP_INK, size=11))
    scale_y = bottom + 5
    fig.add_shape(type="line", x0=left, x1=left + 20, y0=scale_y, y1=scale_y,
                  line=dict(color=MAP_INK, width=2))
    fig.add_annotation(x=left + 10, y=scale_y + 2, text="20 km", showarrow=False, yanchor="bottom",
                       font=dict(color=MAP_INK, size=10), bgcolor=MAP_WATER)
    return fig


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
