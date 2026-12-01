"""Streamlit entry point for the public Qatar 2126 sandbox."""
import gzip
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from qatar.config import Config, MINISTERS, OBJECTIVES, ROOT, START
from qatar.engine import CATALOGUE, RESEARCH, run_experiment
from qatar.policy import AIPolicy, SandboxPolicy
from qatar.results import (METRICS, PALETTE, comparisons, csv_bytes, decision_rows, export_zip, flatten_rows,
                           image_prompt, land_snapshot, model_json, narrative, png_map)

TITLE = "QATAR 2126 — The Land We Shape"
PAGES = ("Experiment Lab", "Live Simulation", "Qatar Through Time", "National Dashboard", "Compare Ministers",
         "Decision Archive", "Qatar in 2126", "Methodology and Transparency")
LIMIT = 800
AI_LIMIT = 12
CURVES = ("#8f3452", "#51745b", "#436887", "#ad7037", "#736293", "#537078")
DEFAULTS = dict(years=100, ministers=list(MINISTERS[:4]), scenario="moderate", budget=28., growth=.9,
                transition=1.3, frequency=1, seed=42, repeats=1,
                mode="Public Sandbox", **{f"weight_{key}": 25 for key in OBJECTIVES})
st.set_page_config(page_title=TITLE, page_icon="🇶🇦", layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] { background: #f8f4ec; }
[data-testid="stMainBlockContainer"] { padding-top: 2.6rem; max-width: 1330px; }
[data-testid="stSidebar"] { border-right: 1px solid #e2d7c5; }
.q-title { background:#242a3c; color:#faf4e8; border-radius:14px; padding:clamp(1.35rem,4vw,3rem);
  border-bottom:6px solid #893651; position:relative; overflow:hidden; margin-bottom:1.1rem; }
.q-title h1 { color:#faf4e8; font-size:clamp(1.85rem,4vw,3.4rem); font-family:Georgia,serif;
  font-weight:500; line-height:1.08; position:relative; margin:0; padding:0; z-index:1; }
.q-title p { color:#e3d6c4; margin:.8rem 0 0; font-size:1.05rem; position:relative; z-index:1; }
.q-title::after { content:""; position:absolute; width:310px;height:310px;right:-85px;top:-85px;
  border-radius:50%; border:1px solid #b9947570; box-shadow:0 0 0 24px #b9947526,0 0 0 50px #b994751a,
  0 0 0 77px #b9947512; }
[data-testid="stMetric"] { background:#fffcf6; padding:.85rem 1rem; border:1px solid #e6dacc; border-radius:9px; }
</style>
<div class="q-title"><h1>QATAR 2126 — The Land We Shape</h1>
<p>One country. Different priorities. A hundred years of consequences.</p></div>
""", unsafe_allow_html=True)
st.caption("Independent exploratory thought experiment. No official forecast or endorsed national development plan.")


def set_defaults(example=False):
    defaults = DEFAULTS | ({"years": 50, "scenario": "adverse", "frequency": 5} if example else {})
    for key, value in defaults.items():
        st.session_state["cfg_" + key] = value


for key, value in DEFAULTS.items():
    state_key = "cfg_" + key
    st.session_state[state_key] = st.session_state.get(state_key, value)


def labels(run):
    return f"{run['minister'].title()} · run {run['repetition']}"


@st.cache_data(show_spinner=False)
def read_example():
    pointer = ROOT / "examples" / "sample-output.txt"
    if not pointer.is_file():
        return None
    path = ROOT / "outputs" / pointer.read_text().strip() / "state.json.gz"
    with gzip.open(path, "rt") as file:
        return json.load(file)


def mode_enabled():
    return os.environ.get("QATAR_STREAMLIT_AI", "").lower() in {"true", "1", "yes"}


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


def live_slots():
    progress = st.progress(0, text="Preparing the 2026 baseline")
    headline, summary, log = st.empty(), st.empty(), st.empty()
    return progress, headline, summary, log


def execute(config):
    policy = AIPolicy(max_calls=AI_LIMIT) if config.mode == "ai" else SandboxPolicy()
    progress, headline, summary, log = live_slots()
    completed = 0
    maximum = config.years * len(config.ministers) * config.repeats
    latest = []

    def update(minister, repetition, state, decisions):
        nonlocal completed, latest
        completed += 1
        if decisions:
            latest = decisions
        if completed == 1 or completed % max(1, maximum // 80) == 0 or completed == maximum:
            progress.progress(completed / maximum, text=f"{completed:,} of {maximum:,} simulated years processed")
            headline.markdown(f"**{minister.title()} · run {repetition + 1} · {state['year']}**")
            summary.caption(f"GDP QAR {state['gdp']:,.0f} bn · {state['population']:.2f} million residents · "
                            f"{state['operating']} assets operating · {state['building']} under construction")
            with log.container():
                decision_table(latest[-5:])
        if state["year"] == START + config.years:
            latest = []

    st.session_state.result = run_experiment(config, policy, update)
    st.session_state.pop("bundle", None)
    st.success(f"Experiment {st.session_state.result['id']} completed. Explore its saved results in the sidebar.")


def lab():
    st.header("Experiment Lab")
    st.write("Give different ministers the same starting country and external events. Change the policy priorities, then compare the paths they take.")
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.subheader("Experiment design")
        st.slider("Duration (years after 2026)", 10, 100, key="cfg_years")
        st.multiselect("Ministers", MINISTERS, format_func=str.title, key="cfg_ministers")
        st.selectbox("Scenario", ("optimistic", "moderate", "adverse"), format_func=str.title, key="cfg_scenario")
        a, b = st.columns(2)
        a.number_input("Development budget (QAR bn/year)", 0., 120., step=1., key="cfg_budget")
        b.selectbox("Decision cycle (years)", (1, 5, 10), key="cfg_frequency")
        a.number_input("Random seed", 0, 2**32 - 1, key="cfg_seed")
        b.number_input("Paired repetitions", 1, 5, key="cfg_repeats")
    with right:
        st.subheader("Baseline and priorities")
        st.slider("Underlying population growth (%)", -2., 3.5, step=.1, key="cfg_growth")
        st.slider("Annual hydrocarbon transition rate (%)", 0., 5.5, step=.1, key="cfg_transition")
        st.selectbox("Simulation mode", ("Public Sandbox", "Autonomous AI Experiment"), key="cfg_mode")
        if st.session_state.cfg_mode == "Public Sandbox":
            st.caption("Uses a transparent, rule-based investment policy. No API key is needed.")
        else:
            st.caption("Uses a configured language model API. Paid execution is disabled on public instances by default.")
        with st.expander("Custom Minister objective weights", expanded="custom" in st.session_state.cfg_ministers):
            st.caption("Select Custom to use these weights. Primary profiles use 55% for their priority and 15% each elsewhere.")
            weight_cols = st.columns(2)
            names = ("Economy", "Environment", "Technology and innovation", "Human wellbeing")
            weights = [weight_cols[i % 2].slider(names[i], 0, 100, key=f"cfg_weight_{key}")
                       for i, key in enumerate(OBJECTIVES)]
            if sum(weights):
                st.caption("Normalised: " + " · ".join(f"{name} {value/sum(weights):.0%}" for name, value in zip(names, weights)))
    cfg = {key: st.session_state["cfg_" + key] for key in DEFAULTS}
    cycles = cfg["years"] * len(cfg["ministers"]) * cfg["repeats"]
    decisions = ((cfg["years"] - 1) // cfg["frequency"] + 1) * len(cfg["ministers"]) * cfg["repeats"]
    is_ai = cfg["mode"] == "Autonomous AI Experiment"
    st.info(f"{cycles:,} annual simulation cycles · {decisions:,} scheduled ministerial decisions · "
            f"2026–{START + cfg['years']}")
    unavailable = not cycles or cycles > LIMIT or not sum(weights) or (is_ai and (not mode_enabled() or decisions > AI_LIMIT))
    if cycles > LIMIT:
        st.warning(f"Public runs are limited to {LIMIT} annual cycles. Reduce duration, ministers or repetitions.")
    if is_ai and (not mode_enabled() or decisions > AI_LIMIT):
        st.warning(f"AI runs require the local opt-in setting and allow up to {AI_LIMIT} API calls per run.")
    buttons = st.columns([1, 1, 1, 2])
    run = buttons[0].button("Run Experiment", type="primary", disabled=unavailable)
    buttons[1].button("Reset Configuration", on_click=set_defaults)
    buttons[2].button("Load Example Experiment", on_click=set_defaults, args=(True,))
    if buttons[3].button("Open Completed Century Run"):
        example = read_example()
        if example:
            st.session_state.result = example
            st.session_state.pop("bundle", None)
            st.success("Loaded the saved four-minister run. Browse its results in the sidebar.")
        else:
            st.warning("The packaged example file is unavailable. Run your configuration to explore results.")
    if run:
        try:
            config = Config(years=cfg["years"], ministers=cfg["ministers"], scenario=cfg["scenario"], budget=cfg["budget"],
                            population_growth=cfg["growth"] / 100, transition=cfg["transition"] / 100,
                            frequency=cfg["frequency"], seed=cfg["seed"], repeats=cfg["repeats"],
                            mode="ai" if is_ai else "sandbox", custom_weights=weights)
            execute(config)
        except ValueError as exc:
            st.error(str(exc))


def select_run(result, key):
    runs = result["runs"]
    index = st.selectbox("Minister and repetition", range(len(runs)), format_func=lambda i: labels(runs[i]), key=key)
    return runs[index]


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
    fig.update_layout(height=555, margin=dict(l=0, r=0, t=2, b=2), plot_bgcolor="#eee7db", paper_bgcolor="#eee7db")
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False, "scrollZoom": True})


def maps(result):
    st.header("Qatar Through Time")
    run = select_run(result, "map_run")
    final = run["annual"][-1]["year"]
    year = st.slider("Saved simulation year", START, final, final)
    geo = result["geography"]
    left, right = st.columns([1.65, 1], gap="large")
    with left:
        map_chart(geo, run, year, "explorer_map")
        st.caption("Made with Natural Earth and Qatar Open Data / geoBoundaries · © OpenStreetMap contributors")
        st.download_button("Download this map (PNG)", png_map(geo, run, year), f"qatar-{year}.png", "image/png")
    with right:
        st.subheader("Land-use legend")
        st.markdown("<br>".join(f'<span style="color:{color}">■</span> {name}' for name, color in PALETTE.values()),
                    unsafe_allow_html=True)
        st.subheader("Inspect a cell")
        st.caption("Hover on the grid for a cell ID, then search for it here. History includes commitments through the displayed year.")
        index = {c["id"]: c for c in geo}
        cell_id = st.selectbox("Cell ID", sorted(index), placeholder="Search by cell ID", index=None)
        if cell_id:
            cell = index[cell_id]
            st.write(f"**{cell_id} · {cell['municipality']}**")
            use = land_snapshot(geo, run, year)[cell_id]
            st.write(dict(use=PALETTE[use][0], initial_status=cell["status"], area_km2=cell["area"],
                          access=cell["access"], utility_connections="unverified",
                          ownership=cell["ownership"], latitude=cell["lat"],
                          longitude=cell["lon"], exposure_proxy=cell["flood"], habitat_sensitivity=cell["sensitivity"],
                          source=cell["evidence"]))
            approvals = {entry["asset_id"]: entry["year"] for entry in run["decisions"] if entry["status"] == "approved"}
            rows = []
            for asset in run["assets"]:
                if cell_id in asset["cells"] and approvals[asset["id"]] <= year:
                    status = ("retired" if year >= asset["retires"] else "operating" if year >= asset["opens"]
                              else "building" if year >= asset["start"] else "scheduled")
                    rows.append(dict(project=asset["title"], committed=approvals[asset["id"]], status=status))
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.caption("No development history through this year.")


def chart(runs, metric, key):
    title, unit = METRICS[metric]
    fig = go.Figure()
    for i, run in enumerate(runs):
        fig.add_scatter(x=[row["year"] for row in run["annual"]], y=[row[metric] for row in run["annual"]],
                        name=labels(run), mode="lines", line=dict(color=CURVES[i % len(CURVES)], width=2.3))
    fig.update_layout(yaxis_title=f"{title} ({unit})", hovermode="x unified", height=350,
                      plot_bgcolor="#fffcf6", paper_bgcolor="#f8f4ec",
                      legend=dict(orientation="h", y=-.24), margin=dict(l=8, r=8, t=16, b=10))
    fig.update_yaxes(gridcolor="#eee3d5")
    st.plotly_chart(fig, width="stretch", key=key)


def dashboard(result):
    st.header("National Dashboard")
    run = select_run(result, "dashboard_run")
    options = {row["year"]: row for row in run["annual"]}
    year = st.select_slider("Show snapshot for year", options=list(options), value=max(options))
    row = options[year]
    for offset in range(0, len(METRICS), 4):
        for col, (key, (title, unit)) in zip(st.columns(4), list(METRICS.items())[offset:offset + 4]):
            col.metric(title, f"{row[key]:,.1f}{unit}" if unit in ("%", "/100") else f"{row[key]:,.1f} {unit}")
    metric = st.selectbox("Annual indicator", list(METRICS), format_func=lambda key: METRICS[key][0])
    chart([run], metric, "national_chart")
    st.caption("Scores ending in /100 are composites or index proxies. Supply-to-demand ratios can exceed 100%. Full definitions are in Methodology and Transparency.")
    st.download_button("Download all annual statistics", csv_bytes(flatten_rows(result)), "annual.csv", "text/csv")


def compare(result):
    st.header("Compare Ministers")
    options = list(range(len(result["runs"])))
    chosen = st.multiselect("Runs to compare", options, default=options[:min(len(options), 4)],
                            format_func=lambda i: labels(result["runs"][i]))
    if not chosen:
        st.info("Select at least one run to compare results.")
        return
    runs = [result["runs"][i] for i in chosen]
    metric = st.selectbox("Compare over time", list(METRICS), format_func=lambda key: METRICS[key][0])
    chart(runs, metric, "compare_chart")
    start = runs[0]["annual"][0]
    st.caption(f"Shared 2026 starting point · GDP QAR {start['gdp']:,.0f} bn · "
               f"{start['population']:.2f} million residents · {start['protected_area']:.1f} km² protected")
    rows = list(comparisons({**result, "runs": runs}))
    frame = pd.DataFrame(rows)
    fields = ["minister", "repetition", "gdp", "wellbeing", "diversification", "innovation", "biodiversity",
              "cumulative_capex", "cumulative_maintenance", "future_maintenance", "final_energy_use", "final_water_use",
              "major_investments"]
    st.dataframe(frame[fields], width="stretch", hide_index=True)
    st.dataframe(frame[["minister", "repetition", *[name for name in frame if name.startswith("change_land_")]]]
                 .fillna(0), width="stretch", hide_index=True)
    st.download_button("Download comparison table", csv_bytes(rows), "comparison.csv", "text/csv")
    for first in range(0, len(runs), 2):
        for col, run in zip(st.columns(2), runs[first:first + 2]):
            with col:
                year = run["annual"][-1]["year"]
                st.subheader(f"{labels(run)} · {year}")
                st.image(png_map(result["geography"], run, year), width="stretch")


def archive(result):
    st.header("Decision Archive")
    run = select_run(result, "archive_run")
    filters = st.columns([2, 1])
    text = filters[0].text_input("Search project, site or rationale").casefold()
    status = filters[1].selectbox("Validation status", ("all", "approved", "rejected"))
    locations = {c["id"]: c["municipality"] for c in result["geography"]}
    rows = [{**row, "municipality": locations.get(row.get("cell"), "")} for row in decision_rows(run)]
    decision_table([row for row in rows if (status == "all" or row["status"] == status) and
                    (not text or text in (str(row) + CATALOGUE.get(row["project"], {}).get("name", "")).casefold())])
    st.download_button("Download decision archive", csv_bytes(rows), "decisions.csv", "text/csv")
    if run["ai_audit"]:
        summary = [{k: audit.get(k) for k in ("year", "status", "errors", "usage", "response_model")}
                   for audit in run["ai_audit"]]
        st.subheader("Language model audit")
        for audit in summary:
            audit["errors"] = json.dumps(audit["errors"], ensure_ascii=False)
            audit["usage"] = json.dumps(audit["usage"], ensure_ascii=False)
        st.dataframe(summary, hide_index=True)
        st.download_button("Download complete AI request and response audit", model_json(run["ai_audit"]),
                           "ai-audit.json", "application/json")


def horizon(result):
    st.header(f"Qatar in {result['runs'][0]['annual'][-1]['year']}")
    report = narrative(result)
    st.download_button("Download final report", report, "report.md", "text/markdown")
    st.markdown(report.split("\n", 2)[-1])
    run = select_run(result, "report_run")
    prompt = image_prompt(result, run)
    st.subheader("Image-generation prompt")
    st.caption("For an artistic interpretation of the simulated result.")
    st.text_area("Prompt grounded in the saved experiment", prompt, height=160)
    st.download_button("Download prompt", prompt, "image-prompt.txt", "text/plain")
    if st.button("Prepare complete export"):
        st.session_state.bundle = export_zip(result)
    if "bundle" in st.session_state:
        st.download_button("Download experiment bundle", st.session_state.bundle, f"qatar-{result['id']}.zip",
                           "application/zip")


def live(result):
    st.header("Live Simulation")
    st.caption("Actual execution progress and decisions appear in Experiment Lab while a run is in progress.")
    run = select_run(result, "live_run")
    annual = {row["year"]: row for row in run["annual"]}
    year = st.select_slider("Review simulated year", options=list(annual), value=max(annual))
    row = annual[year]
    st.progress(1., text=f"Run complete · {len(annual)-1} simulated years")
    st.write(f"**{year}** · {row['operating']} assets operating · {row['building']} building · {row['scheduled']} scheduled")
    st.write(f"GDP QAR {row['gdp']:,.1f} bn · annual capex QAR {row['capex']:,.1f} bn · "
             f"quality of life {row['wellbeing']:.1f}/100")
    decision_table([entry for entry in decision_rows(run) if entry["year"] == year])
    if failures := [entry for entry in run["ai_audit"] if entry["status"] != "ok"]:
        st.warning(f"{len(failures)} AI cycles failed or contained invalid proposals. See the Decision Archive for the audit.")


def methodology():
    st.header("Methodology and Transparency")
    st.markdown((ROOT / "METHODOLOGY.md").read_text())
    st.subheader("Data provenance")
    st.dataframe(pd.DataFrame(RESEARCH), width="stretch", hide_index=True,
                 column_config={"url": st.column_config.LinkColumn("Source")})
    st.download_button("Download provenance", model_json(RESEARCH), "provenance.json", "application/json")
    with st.expander("Investment catalogue engineering parameters"):
        st.dataframe(pd.DataFrame.from_dict(CATALOGUE, orient="index"), width="stretch")


page = st.sidebar.radio("Explore", PAGES, label_visibility="collapsed")
result = st.session_state.get("result")
if result:
    st.sidebar.caption(f"Experiment {result['id']} · {result['provider']['type']}")
if page == PAGES[0]:
    lab()
elif page == PAGES[-1]:
    methodology()
elif not result:
    st.info("Run an experiment or open the completed century run in Experiment Lab.")
else:
    dict(zip(PAGES[1:-1], (live, maps, dashboard, compare, archive, horizon)))[page](result)
