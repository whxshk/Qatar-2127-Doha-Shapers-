"""Interactive Qatar 2126 landing page, research lab and results."""
import base64
import gzip
from html import escape
import json
import os

import pandas as pd
import streamlit as st

from qatar.assumptions import CONTROLS, PARAMETERS
from qatar.config import Config, MINISTERS, ROOT, START
from qatar.engine import CATALOGUE, MIN_LEAD, MODEL_REVISION, run_experiment
from qatar.objectives import GROUPS, KEYS, SIMPLE, simple_weights
from qatar.policy import AIPolicy, SandboxPolicy
from qatar.results import (METRICS, PALETTE, comparisons, csv_bytes, decision_rows, export_zip, flatten_rows,
                           image_prompt, land_snapshot, model_json, png_map)
from qatar.story import (SCORECARD, VISIONS, chapters, consequences, describe, event_names, milestones, portfolio,
                         readable_summary, shortfall_years, value, vision_name)
from qatar.ui_components import chart, decision_table, labels, map_chart, methodology

TITLE = "Qatar 2126 — The Land We Shape"
NAV = ("Create Your Future", "Explore Results", "Compare Futures", "About the Experiment")
SCENARIOS = {"optimistic": "Optimistic", "moderate": "Moderate", "adverse": "Challenging"}
SCENE_COPY = {
    "optimistic": "Stable trade and faster improvements in renewable technology.",
    "moderate": "A gradual transition with opportunities and setbacks.",
    "adverse": "Stronger shocks and greater climate and resource pressure.",
}
DEFAULTS = {
    "experience": "Explore the Future", "nav": NAV[0], "started": False, "simple_vision": "generalist",
    "simple_years": 100, "simple_scenario": "moderate", "cfg_years": 100, "cfg_ministers": ["generalist"],
    "cfg_budget": 28., "cfg_growth": .9, "cfg_transition": 1.3, "cfg_frequency": 1,
    "cfg_seed": 42, "cfg_repeats": 1, "cfg_scenario": "moderate", "cfg_mode": "sandbox",
    "cfg_name": "Custom", "cfg_export_maps": True,
    **{f"simple_{index}": "Moderate" for index in range(len(SIMPLE))},
    **{f"weight_{key}": 25. for key in KEYS},
    **{f"assume_{key}": round(control.default * 100, 8) if control.percent else control.default
       for key, control in PARAMETERS.items()},
}
CYCLE_LIMIT = 800
AI_LIMIT = 12
PRIORITY = {"Low": 0, "Moderate": 1, "High": 2}
COMPARABLE = ("gdp_per_capita", "wellbeing", "biodiversity", "innovation", "clean_share",
              "energy_security", "water_security", "protected_area", "cash")

st.set_page_config(page_title=TITLE, page_icon="🇶🇦", layout="wide")
st.html((ROOT / "assets/theme.css").read_text())
for key, default in DEFAULTS.items():
    st.session_state[key] = st.session_state.get(key, default)
if pending := st.session_state.pop("pending_nav", None):
    st.session_state.nav = pending


@st.cache_data(show_spinner=False)
def example_result():
    pointer = ROOT / "examples/sample-output.txt"
    if not pointer.exists():
        return None
    with gzip.open(ROOT / "outputs" / pointer.read_text().strip() / "state.json.gz", "rt") as file:
        return json.load(file)


@st.cache_data(show_spinner=False)
def hero_image():
    path = ROOT / "assets/doha-afterglow.webp"
    return base64.b64encode(path.read_bytes()).decode() if path.exists() else ""


def route(destination):
    st.session_state.nav = destination
    if destination == NAV[2]:
        st.session_state.compare_anchor = st.session_state.get("run_select", 0)


def finish(result, maps=True):
    st.session_state.result = result
    for key in ("comparison", "sensitivity", "export_bundle", "run_select", "year_choice", "land_year", "cell_inspector",
                "compare_repetition", "compare_anchor"):
        st.session_state.pop(key, None)
    st.session_state.export_maps = maps
    st.session_state.pending_nav = NAV[1]
    st.rerun()


def perform(config, maps=True):
    st.session_state.retry_config = config
    st.session_state.retry_maps = maps
    ui = st.status("Growing your Qatar", expanded=True, state="running")
    total = config.years * len(config.ministers) * config.repeats
    with ui:
        st.caption("Each year updates the country, tests investment proposals and checks which projects can open.")
        bar = st.progress(0.)
        current_year, highlight = st.empty(), st.empty()
    notes = []
    latest = []
    processed = 0

    def update(minister, repeat, state, decisions):
        nonlocal processed, latest
        processed += 1
        approved = [row for row in decisions if row["status"] == "approved"]
        events = [label for field, label in (("shock_recession", "Global recession"), ("shock_flood", "Coastal flooding"),
                                             ("shock_heatwave", "Extreme heat")) if state.get(field)]
        for row in approved[:2]:
            code = row.get("analogue") or row["project"]
            latest.append(f"{state['year']} · Approved {CATALOGUE[code]['name'].lower()}")
        latest.extend(f"{state['year']} · {event}" for event in events)
        notes.append((f"{state['year']} · {VISIONS[minister][0]} · {len(approved)} approvals · {len(decisions)} proposals",
                      repeat + 1))
        begin = START + ((state["year"] - START - 1) // 25) * 25
        end = min(START + config.years, begin + 25)
        if processed == 1 or processed % max(1, total // 30) == 0 or processed == total:
            bar.progress(processed / total)
            current_year.markdown(f"### {state['year']} · {VISIONS[minister][0]}\n\nChapter {begin}–{end}")
            highlight.markdown("\n\n".join(latest[-3:]) or "Updating national conditions and preparing investments.")

    try:
        policy = AIPolicy(max_calls=AI_LIMIT) if config.mode == "ai" else SandboxPolicy()
        result = run_experiment(config, policy, update)
    except Exception as exc:
        ui.update(label="The simulation could not finish", state="error", expanded=True)
        st.error("Your settings are still available. Try again or adjust the experiment.")
        with st.expander("Technical details"):
            st.write(type(exc).__name__, str(exc))
            st.write([entry[0] for entry in notes[-10:]])
        return
    ui.update(label="Your future is ready", state="complete", expanded=False)
    st.session_state.pop("retry_config", None)
    finish(result, maps)


def open_example():
    result = example_result()
    if result:
        finish(result)


def landing():
    art = hero_image()
    media = f'<img src="data:image/webp;base64,{art}" alt="">' if art else ""
    phase = " is-running" if st.session_state.started else ""
    st.html(f"""
    <section class="futures-hero{phase}">{media}<div class="futures-veil"></div>
      <div class="edition">QATAR 2126</div>
      <h1>The Land We Shape</h1>
      <p>One country. Different priorities. A hundred years of consequences.</p>
    </section>
    """)
    if not st.session_state.started:
        if st.button("Create Your Future", type="primary", key="start_journey"):
            st.session_state.started = True
            st.rerun()
        st.markdown("Imagine inheriting Qatar as it exists today. You have a century to invest, build, protect and transform the country. Choose what matters most to you and discover how your decisions could shape its future.")
        st.caption("An independent exploratory simulation. The future depends on the assumptions you choose.")
        return
    st.caption("An independent exploratory simulation. The future depends on the assumptions you choose.")
    st.subheader("1. Choose your vision")
    vision = st.radio("Choose your vision", MINISTERS, key="simple_vision", horizontal=True, label_visibility="collapsed",
                      format_func=lambda code: f"**{VISIONS[code][2]}  {VISIONS[code][0]}**  \n{VISIONS[code][1]}")
    weights = None
    if vision == "custom":
        st.caption("Set each priority to low, moderate or high. An all-low selection gives each objective equal weight.")
        weights = simple_weights([PRIORITY[st.select_slider(label, tuple(PRIORITY), key=f"simple_{i}")]
                                 for i, (label, _) in enumerate(SIMPLE)])
    st.subheader("2. How far into the future?")
    years = st.segmented_control("Time horizon", (25, 50, 100), format_func=lambda years: f"{years} years",
                                 key="simple_years", label_visibility="collapsed", required=True)
    st.html(f'<div class="year-pair">2026 <span>to</span> <strong>{START + years}</strong></div>')
    st.subheader("3. What kind of world?")
    scenario = st.radio("Global scenario", list(SCENARIOS), key="simple_scenario", label_visibility="collapsed",
                        format_func=lambda key: f"**{SCENARIOS[key]}** · {SCENE_COPY[key]}")
    if st.button("Shape My Qatar", type="primary", width="stretch"):
        perform(Config(years=years, ministers=(vision,), scenario=scenario, policy_weights=weights))
    if not st.session_state.get("result"):
        if st.button("Explore a completed century run"):
            open_example()


def reset_controls(keys):
    for key in keys:
        st.session_state[key] = DEFAULTS[key]


def collect_lab_config():
    s = st.session_state
    params = {key: (s[f"assume_{key}"] / 100 if control.percent else s[f"assume_{key}"])
              for key, control in PARAMETERS.items()}
    return Config(years=s.cfg_years, ministers=s.cfg_ministers, seed=s.cfg_seed, mode=s.cfg_mode,
                  scenario=s.cfg_scenario, budget=s.cfg_budget, population_growth=s.cfg_growth / 100,
                  transition=s.cfg_transition / 100, frequency=s.cfg_frequency, repeats=s.cfg_repeats,
                  policy_weights=tuple(s[f"weight_{key}"] for key in KEYS),
                  assumptions=params, minister_name=s.cfg_name.strip() or "Custom")


def advanced_number(control):
    mul = 100 if control.percent else 1
    key = "assume_" + control.key
    label = control.label + (" (%)" if control.percent else "")
    low, high = (round(control.low * mul, 8), round(control.high * mul, 8))
    if control.key == "max_scale":
        st.number_input(label, int(low), int(high), step=int(control.step), key=key, help=control.help)
    else:
        st.number_input(label, float(low), float(high), step=float(control.step), key=key, help=control.help)


def save_profile():
    name = st.session_state.cfg_name.strip() or "Custom"
    registry = st.session_state.setdefault("saved_profiles", {})
    registry[name] = {key: st.session_state[f"weight_{key}"] for key in KEYS}


def load_profile():
    name = st.session_state.saved_profile
    if name in st.session_state.saved_profiles:
        st.session_state.cfg_name = name
        for key, value in st.session_state.saved_profiles[name].items():
            st.session_state[f"weight_{key}"] = value


def load_uploaded_config():
    try:
        uploaded = st.session_state.cfg_upload
        if uploaded is None:
            return
        if uploaded.size > 200_000:
            raise ValueError("Choose a configuration file under 200 KB.")
        raw = json.loads(uploaded.getvalue())
        if not isinstance(raw, dict):
            raise ValueError("Choose a JSON experiment configuration.")
        config = Config.model_validate(raw.get("config", raw))
        values = dict(cfg_years=max(10, config.years), cfg_ministers=list(config.ministers), cfg_seed=config.seed,
                      cfg_mode=config.mode if live_available() else "sandbox", cfg_scenario=config.scenario,
                      cfg_budget=config.budget, cfg_growth=config.population_growth * 100,
                      cfg_transition=config.transition * 100, cfg_frequency=config.frequency, cfg_repeats=min(5, config.repeats),
                      cfg_name=config.minister_name)
        from qatar.config import policy_weights_for
        values.update({f"weight_{key}": weight * 100 for key, weight in zip(KEYS, policy_weights_for("custom", config))})
        for key, control in PARAMETERS.items():
            actual = getattr(config.assumptions, key)
            values[f"assume_{key}"] = round(actual * 100, 8) if control.percent else actual
        st.session_state.update(values)
        st.session_state.cfg_upload_status = "Configuration loaded within Research Lab limits."
    except (ValueError, TypeError) as exc:
        st.session_state.cfg_upload_status = f"Could not load settings. {exc}"


def live_available():
    return os.getenv("QATAR_STREAMLIT_AI", "").lower() in {"1", "true", "yes"}


def lab():
    st.title("Research Lab")
    st.write("Change the assumptions, choose policy weights and run paired experiments from the same starting conditions.")
    st.caption("Geography and historical references are listed with provenance. The editable settings are experimental assumptions.")
    with st.expander("Experiment design", expanded=True):
        a, b, c = st.columns(3)
        a.slider("Duration (years)", 10, 100, key="cfg_years")
        b.number_input("Random seed", 0, 2**32 - 1, key="cfg_seed", help="Use the same seed to give each vision the same sequence of external shocks.")
        c.number_input("Paired repetitions", 1, 5, key="cfg_repeats")
        a.selectbox("Global scenario", list(SCENARIOS), format_func=SCENARIOS.get, key="cfg_scenario")
        b.selectbox("Decision interval (years)", (1, 5, 10), key="cfg_frequency")
        modes = ("sandbox", "ai") if live_available() else ("sandbox",)
        c.selectbox("Decision engine", modes, key="cfg_mode",
                    format_func=lambda mode: {"sandbox": "Public Sandbox", "ai": "AI Research Experiment"}[mode])
        st.multiselect("Comparison group", MINISTERS, format_func=lambda code: VISIONS[code][0], key="cfg_ministers")
        st.checkbox("Include maps in data exports", key="cfg_export_maps")
        st.button("Reset experiment design", on_click=reset_controls,
                  args=(("cfg_years", "cfg_seed", "cfg_repeats", "cfg_scenario", "cfg_frequency", "cfg_mode",
                         "cfg_ministers", "cfg_export_maps"),))
    for group, controls in CONTROLS.items():
        extra = ()
        with st.expander(group):
            if group == "Economy & public finances":
                first, second = st.columns(2)
                first.number_input("Annual development budget (QAR bn)", 0., 120., step=1., key="cfg_budget")
                second.number_input("Annual hydrocarbon transition (%)", 0., 5.5, step=.1, key="cfg_transition",
                                    help="Year-on-year reduction in hydrocarbon output before price changes.")
                extra = ("cfg_budget", "cfg_transition")
            elif group == "Population & society":
                st.number_input("Underlying annual population growth (%)", -2., 3.5, step=.1, key="cfg_growth")
                extra = ("cfg_growth",)
            cells = st.columns(2)
            for i, control in enumerate(controls):
                with cells[i % 2]:
                    advanced_number(control)
            st.button(f"Reset {group.lower()}", on_click=reset_controls,
                      args=(tuple("assume_" + control.key for control in controls) + extra,))
    with st.expander("Ministerial priorities"):
        st.caption("Choose My Own Qatar in the comparison group to use these weights. Any edits here affect only that profile.")
        for group, objectives in GROUPS.items():
            st.markdown(f"**{group}**")
            cols = st.columns(2)
            for index, objective in enumerate(objectives):
                cols[index % 2].slider(objective.label, 0., 100., key=f"weight_{objective.id}", help=objective.measure)
        st.text_input("Custom minister name", key="cfg_name", max_chars=40)
        st.button("Save custom minister for this session", on_click=save_profile)
        if registry := st.session_state.get("saved_profiles"):
            st.selectbox("Saved ministers", ["Choose a profile", *registry], key="saved_profile", on_change=load_profile)
        st.button("Reset ministerial priorities", on_click=reset_controls,
                  args=(("cfg_name", *("weight_" + key for key in KEYS)),))
    with st.expander("Reproduce a configuration"):
        st.file_uploader("Import a configuration JSON", type="json", key="cfg_upload", on_change=load_uploaded_config)
        if status := st.session_state.get("cfg_upload_status"):
            st.caption(status)
        st.caption("Compare Futures can vary one assumption while holding profiles, seed and scenario fixed.")
    s = st.session_state
    cycles = s.cfg_years * len(s.cfg_ministers) * s.cfg_repeats
    calls = len(range(START + 1, START + s.cfg_years - MIN_LEAD + 1, s.cfg_frequency)) * len(s.cfg_ministers) * s.cfg_repeats
    st.caption(f"{cycles:,} simulated minister-years · up to {calls:,} decision rounds")
    blocked = not cycles or cycles > CYCLE_LIMIT or (s.cfg_mode == "ai" and calls > AI_LIMIT)
    if blocked:
        st.warning(f"Select at least one vision. A run can use up to {CYCLE_LIMIT} minister-years or {AI_LIMIT} live decision rounds.")
    if s.cfg_ministers:
        config = collect_lab_config()
        st.download_button("Export settings JSON", config.model_dump_json(indent=2), "qatar-settings.json", "application/json")
        if st.button("Run research experiment", type="primary", disabled=blocked):
            perform(config, s.cfg_export_maps)


def selected_run(result):
    runs = result["runs"]
    if len(runs) == 1:
        return runs[0]
    index = st.selectbox("Vision and repetition", range(len(runs)), format_func=lambda i: labels(runs[i]), key="run_select")
    return runs[index]


def scorecard(run):
    first, last = run["annual"][0], run["annual"][-1]
    cards = []
    for title, key, unit, definition, color in SCORECARD:
        a, b = value(first, key), value(last, key)
        bar = f'<meter min="0" max="100" value="{b:.1f}" aria-label="{title}"></meter>' if unit == "/100" else ""
        cards.append(f'<article class="score-card" style="--accent:{color}"><b>{title}</b>'
                     f'<div class="score-value">{b:,.1f}</div><small>{unit} · 2026 baseline {a:,.1f}</small>'
                     f'{bar}<small>{definition}</small></article>')
    st.html('<div class="score-grid">' + "".join(cards) + "</div>")


def timeline(run):
    st.subheader("How your country evolved")
    for chapter in chapters(run):
        events = ", ".join(f"{count} {name.lower()} {'event' if count == 1 else 'events'}"
                           for name, count in chapter["events"].most_common()) or "No recession, flood or heatwave flags"
        st.html(f'<div class="chapter"><b>{chapter["begin"]}–{chapter["end"]} · {escape(chapter["highlight"])}</b>'
                f'<div>{chapter["builds"]} projects opened. {chapter["metric"]} changed by {chapter["change"]:+,.1f}. '
                f'{escape(events)}.</div></div>')
    states = {row["year"]: row for row in run["annual"]}
    year = st.select_slider("Travel to a simulated year", options=list(states), value=max(states), key="year_choice")
    shortcuts = st.selectbox("Jump to a milestone", [None, *milestones(run)], format_func=lambda y: str(y) if y else "Choose a milestone")
    if shortcuts is not None:
        year = shortcuts
    current = states[year]
    st.markdown(f"### {year}")
    cols = st.columns(3)
    cols[0].metric("Population", f"{current['population']:.2f}m")
    cols[1].metric("Quality of life", f"{current['wellbeing']:.1f}/100")
    cols[2].metric("Operating projects", str(current["operating"]))
    events = next((event_names(event) for event in run["events"] if event["year"] == year), [])
    st.write(" · ".join(events) if events else "No recession, flood or heatwave flag this year.")
    opened = [asset["title"] for asset in run["assets"] if asset["opens"] == year]
    approved = [asset["title"] for row in run["decisions"] if row["year"] == year and row["status"] == "approved"
                for asset in run["assets"] if asset["id"] == row["asset_id"]]
    if opened:
        st.write("Opened this year · " + ", ".join(opened[:8]))
    if approved:
        st.write("Approved this year · " + ", ".join(approved[:8]))
    status = current.get("decision_status")
    if status is None and year + MIN_LEAD > max(states):
        status = "Too late to complete a new project before the final year."
    if status:
        st.caption(status)
    st.caption(f"Capital paid this year QAR {current['capex']:,.1f} bn · Annual maintenance QAR {current['maintenance']:,.1f} bn")


def map_legend():
    entries = [f'<span><i style="background:{colour}"></i>{escape(label)}</span>'
               for label, colour in PALETTE.values()]
    st.html('<div class="map-legend" aria-label="Map legend">' + "".join(entries) + "</div>")


def land_view(result, run):
    st.subheader("Explore the land")
    geo, first, last = result["geography"], run["annual"][0], run["annual"][-1]
    before, after = st.columns(2)
    before.image(png_map(geo, run, first["year"]), caption=f'{first["year"]} · Starting land use')
    after.image(png_map(geo, run, last["year"]), caption=f'{last["year"]} · Final land use')
    st.caption("Boundary and mapped features from Natural Earth, Qatar Open Data / geoBoundaries and © OpenStreetMap contributors.")
    year = st.slider("Saved simulation year", START, last["year"], last["year"], key="land_year")
    map_legend()
    cells, facts = st.columns([1.2, 1], gap="medium")
    with cells:
        map_chart(geo, run, year, "main_grid")
    with facts:
        states = {row["year"]: row for row in run["annual"]}
        by_use = states[year]["land_area"]
        st.dataframe([{"Land use": PALETTE[use][0], "Area (km²)": round(area, 1),
                       "Change since 2026 (km²)": round(area - first["land_area"].get(use, 0.), 1)}
                      for use, area in by_use.items() if area > .01], hide_index=True)
        index = {cell["id"]: cell for cell in geo}
        cell_id = st.selectbox("Cell ID", index, index=None, placeholder="Find an ID shown on the map", key="cell_inspector")
        if cell_id:
            cell = index[cell_id]
            use = land_snapshot(geo, run, year)[cell_id]
            st.markdown(f"**{cell_id} · {escape(cell['municipality'])}**")
            st.write(f"{PALETTE[use][0]} · {cell['area']:.2f} km² · {cell['evidence']}")
            st.caption(f"Starting status {cell['status']} · Access {cell['access']} · Exposure proxy {cell['flood']:.2f}")
            for asset in run["assets"]:
                approved = asset["start"] - 1
                if cell_id in asset["cells"]:
                    row = next((row for row in run["decisions"] if row["asset_id"] == asset["id"]), None)
                    if row:
                        approved = row["year"]
                    if approved <= year:
                        status = ("retired" if year >= asset["retires"] else "operating" if year >= asset["opens"]
                                  else "under construction" if year >= asset["start"] else "scheduled")
                        st.write(f"{asset['title']} · {status} · approved {approved}")
    st.download_button("Download this year’s map", png_map(geo, run, year), f"qatar-{year}.png", "image/png")


def results_archive(result, run):
    st.subheader("Decisions and national data")
    state = pd.DataFrame(run["annual"]).drop(columns=["land_area"])
    columns = [key for key in ("year", "gdp", "population", "wellbeing", "biodiversity", "innovation", "energy_security",
                               "water_security", "electricity_emissions", "cultural_capacity", "debt_share", "capex", "maintenance",
                               "future_maintenance", "decision_status") if key in state]
    st.dataframe(state[columns], hide_index=True)
    year = st.selectbox("Decision year", [None, *(row["year"] for row in run["annual"][1:])],
                        format_func=lambda i: str(i) if i else "All years")
    status = st.selectbox("Decision status", ("All", "approved", "rejected"))
    rows = list(decision_rows(run))
    shown = [row for row in rows if (year is None or row["year"] == year) and (status == "All" or row["status"] == status)]
    if year is not None and not shown:
        selected = next(state for state in run["annual"] if state["year"] == year)
        if selected.get("decision_status"):
            st.caption(selected["decision_status"])
    decision_table(shown)
    st.download_button("Download all decisions for this run", csv_bytes(rows), "decisions.csv", "text/csv")
    if run["ai_audit"]:
        with st.expander("AI provider and technical logs"):
            st.write([{key: audit.get(key) for key in ("year", "status", "errors", "usage", "response_model")}
                      for audit in run["ai_audit"]])
            st.download_button("Download request and response logs", model_json(run["ai_audit"]), "ai-audit.json", "application/json")


def downloads(result, run):
    st.subheader("Take this future with you")
    st.download_button("Download readable summary", readable_summary(run), "your-qatar.txt", "text/plain")
    st.download_button("Download annual simulation data", csv_bytes(flatten_rows(result)), "qatar-annual.csv", "text/csv")
    with st.expander("Share this experiment"):
        st.caption("Copy the configuration using the code block’s copy control, or download it for the Research Lab. It contains no API credentials.")
        config = json.dumps(result["config"], ensure_ascii=False, indent=2)
        st.code(config, language="json")
        st.download_button("Download experiment configuration", config, "qatar-config.json", "application/json")
        if result["revision"] != MODEL_REVISION:
            st.caption("This archive used an older engine revision. Re-running the configuration uses the current model.")
    with st.expander("Create an artistic visualisation"):
        st.caption("This prompt describes the recorded outcome. An image made from it is an artistic interpretation.")
        st.code(image_prompt(result, run), language=None, wrap_lines=True)
    if st.button("Prepare full experiment archive"):
        st.session_state.export_bundle = export_zip(result, include_maps=st.session_state.get("export_maps", True))
    if bundle := st.session_state.get("export_bundle"):
        st.download_button("Download full experiment archive", bundle, f"qatar-{result['id']}.zip", "application/zip")


def results(result):
    if not result:
        st.title("Explore Results")
        st.write("Create a vision for Qatar to see the places, projects and turning points it produced.")
        st.button("Create your first future", on_click=route, args=(NAV[0],), type="primary")
        if st.button("Open the completed example"):
            open_example()
        return
    run = selected_run(result)
    last = run["annual"][-1]
    st.caption("Public Sandbox · rule-based simulation" if result["config"]["mode"] == "sandbox"
               else "AI Research Experiment · language-model decisions, subject to engine feasibility")
    st.title(f"Your Qatar in {last['year']}")
    st.subheader(vision_name(run))
    st.write(describe(run))
    remaining = consequences(run)["What remains unfinished"]
    st.caption(remaining)
    left, right = st.columns(2)
    left.button("Try a different vision", on_click=route, args=(NAV[0],))
    right.button("Compare with Balanced Qatar", on_click=route, args=(NAV[2],), type="primary")
    sections = ("Scorecard", "Journey through time", "Explore the land", "Trade-offs", "Decisions & data", "Share & download")
    section = st.segmented_control("Inspect results", sections, default=sections[0], required=True, label_visibility="collapsed")
    if section == sections[0]:
        scorecard(run)
        st.caption(f"{last['operating']} projects operating · QAR {last['cumulative_capex']:,.1f} bn capital invested · "
                   f"{last['protected_area']:,.1f} km² tracked as protected")
    elif section == sections[1]:
        timeline(run)
    elif section == sections[2]:
        land_view(result, run)
    elif section == sections[3]:
        for title, paragraph in consequences(run).items():
            st.subheader(title)
            st.write(paragraph)
    elif section == sections[4]:
        results_archive(result, run)
    else:
        downloads(result, run)


def paired_run(result, other):
    original = selected_run_for_pair(result)
    config = Config.model_validate({**result["config"], "mode": "sandbox", "repeats": 1,
                                    "ministers": tuple(dict.fromkeys((original, other)))})
    with st.spinner("Running both futures under the same external events…"):
        st.session_state.comparison = run_experiment(config, SandboxPolicy())


def selected_run_for_pair(result):
    index = st.session_state.get("compare_anchor", 0)
    return result["runs"][min(index, len(result["runs"]) - 1)]["minister"]


def sensitivity_view(result):
    with st.expander("Test one assumption"):
        st.caption("Rerun the current profiles twice under the same seed, changing one setting. Both runs use the Public Sandbox.")
        options = ["budget", "population_growth", "transition", *PARAMETERS]
        titles = {"budget": "Annual budget (QAR bn)", "population_growth": "Underlying population growth (%)",
                  "transition": "Annual hydrocarbon transition (%)"}
        key = st.selectbox("Assumption to vary", options, format_func=lambda k: titles[k] if k in titles else PARAMETERS[k].label,
                           key="sensitivity_key")
        config = Config.model_validate({**result["config"], "mode": "sandbox"})
        if key in titles:
            low, high = {"budget": (0., 120.), "population_growth": (-2., 3.5), "transition": (0., 5.5)}[key]
            factor = 1 if key == "budget" else 100
            prior = getattr(config, key)
        else:
            control = PARAMETERS[key]
            factor = 100 if control.percent else 1
            low, high, prior = control.low * factor, control.high * factor, getattr(config.assumptions, key)
        st.caption(f"Current value {prior * factor:g}")
        input_key = f"sense_{result['id']}_{key}"
        if key == "max_scale":
            change = st.number_input("Alternative value", int(low), int(high), value=int(prior), step=1, key=input_key)
        else:
            change = st.number_input("Alternative value", float(low), float(high),
                                     value=float(min(high, max(low, prior * factor))), step=.1, key=input_key)
        blocked = config.years * len(config.ministers) * config.repeats * 2 > CYCLE_LIMIT
        if blocked:
            st.caption("Use a shorter experiment or fewer visions to stay within the sensitivity run limit.")
        if st.button("Run sensitivity test", disabled=blocked or abs(change / factor - prior) < 1e-9):
            raw = config.model_dump()
            target = raw if key in titles else raw["assumptions"]
            target[key] = round(change) if key == "max_scale" else change / factor
            alternate = Config.model_validate(raw)
            stages = []
            with st.spinner("Running the baseline and the alternative assumption…"):
                for label, settings in (("Original assumption", config), ("Alternative assumption", alternate)):
                    for row in comparisons(run_experiment(settings, SandboxPolicy())):
                        stages.append({"Case": label, "Vision": VISIONS[row["minister"]][0],
                                       "Run": row["repetition"], "GDP per person (k QAR)": row["gdp_per_capita"],
                                       "Quality of life": row["wellbeing"], "Biodiversity": row["biodiversity"],
                                       "Capital investment (QAR bn)": row["cumulative_capex"]})
            st.session_state.sensitivity = (key, prior * factor, change, stages)
        if saved := st.session_state.get("sensitivity"):
            saved_key, baseline, alternative, stages = saved
            if saved_key == key:
                st.caption(f"Saved test · {baseline:g} vs {alternative:g}")
                st.dataframe(stages, hide_index=True)
                st.download_button("Download sensitivity results", csv_bytes(stages), "sensitivity.csv", "text/csv")


def compare_view(result):
    st.title("Compare Futures")
    if not result:
        st.write("Run an experiment first, or open the paired century example.")
        if st.button("Open the paired century example"):
            open_example()
        return
    st.write("See how different priorities changed the same country under the same external events.")
    eligible = result["config"]["mode"] == "sandbox"
    if eligible:
        with st.expander("Run a new paired comparison", expanded=len(result["runs"]) == 1 and not st.session_state.get("comparison")):
            st.selectbox("Starting vision", range(len(result["runs"])), format_func=lambda i: labels(result["runs"][i]),
                         key="compare_anchor")
            starting = selected_run_for_pair(result)
            choices = [code for code in MINISTERS if code != starting]
            default = choices.index("generalist") if "generalist" in choices else 0
            other = st.selectbox("Compare against", choices, index=default, format_func=lambda code: VISIONS[code][0])
            st.caption("Both policies are replayed in repetition 1 using the current engine and the original scenario settings.")
            if st.button("Run the paired futures", type="primary"):
                paired_run(result, other)
    source = st.session_state.get("comparison", result)
    repetitions = sorted({run["repetition"] for run in source["runs"]})
    repetition = st.selectbox("Paired repetition", repetitions, key="compare_repetition")
    allowed = [run for run in source["runs"] if run["repetition"] == repetition]
    if len(allowed) < 2:
        st.info("This experiment contains one vision. Run a paired comparison to explore two outcomes.")
        return
    choices = st.multiselect("Futures to show", range(len(allowed)), default=list(range(len(allowed))),
                             format_func=lambda i: vision_name(allowed[i]), key=f"future_pair_{source['id']}_{repetition}")
    runs = [allowed[i] for i in choices]
    if not runs:
        st.caption("Choose at least one future.")
        return
    if any(run["annual"][0] != runs[0]["annual"][0] or run["events"] != runs[0]["events"] for run in runs):
        st.warning("The selected records do not share a baseline and event tape.")
        return
    start = runs[0]["annual"][0]
    st.caption(f"Shared starting point · {start['population']:.2f}m residents · QAR {start['gdp']:,.1f} bn real GDP · {start['protected_area']:,.1f} km² protected")
    metric = st.selectbox("Compare an outcome", COMPARABLE, format_func=lambda key: METRICS[key][0])
    chart(runs, metric, "futures_line")
    summaries = []
    for run in runs:
        last = run["annual"][-1]
        most = portfolio(run).most_common(2)
        summaries.append({"Vision": vision_name(run), "GDP per resident (k QAR)": round(last["gdp_per_capita"], 1),
                          "Quality of life": round(last["wellbeing"], 1), "Biodiversity": round(last["biodiversity"], 1),
                          "Resilience": round(last["resilience"], 1), "Electricity demand (TWh)": round(last["energy_use"], 1),
                          "Water demand (million m³)": round(last["water_use"], 1),
                          "Electricity shortfall years": shortfall_years(run, "energy_security"),
                          "Water shortfall years": shortfall_years(run, "water_security"),
                          "Future maintenance (QAR bn)": round(last["future_maintenance"], 1),
                          "Principal investments": ", ".join(f"{CATALOGUE[code]['name']} ({n})" for code, n in most)})
    st.dataframe(summaries, hide_index=True)
    if len(runs) >= 2:
        lead, peer = summaries[:2]
        gap = lead["GDP per resident (k QAR)"] - peer["GDP per resident (k QAR)"]
        wellbeing = lead["Quality of life"] - peer["Quality of life"]
        st.write(f"Compared with {peer['Vision']}, {lead['Vision']} ended {gap:+.1f} thousand QAR per resident "
                 f"and {wellbeing:+.1f} quality-of-life points apart. The project mixes and service shortfalls above "
                 "show how each portfolio used the shared opportunities.")
    with st.expander("Compare final land use"):
        for start_at in range(0, len(runs), 2):
            for cell, run in zip(st.columns(2), runs[start_at:start_at + 2]):
                cell.image(png_map(source["geography"], run, run["annual"][-1]["year"]), caption=vision_name(run))
        land = [{"Vision": vision_name(run), **{PALETTE[key][0]: round(area, 1)
                  for key, area in run["annual"][-1]["land_area"].items()}} for run in runs]
        st.dataframe(land, hide_index=True)
    st.download_button("Download comparison data", csv_bytes(comparisons({**source, "runs": runs})),
                       "qatar-comparison.csv", "text/csv")
    sensitivity_view(source)


def about():
    st.title("About the Experiment")
    st.write("Qatar 2126 explores how different priorities can change a country over time. It is an independent editorial and research simulation.")
    st.markdown("**Public Sandbox** uses transparent mathematical rules to score projects. **AI Research Experiment** can use an explicitly configured language-model provider through the same feasibility checks. Public paid API access is off by default.")
    st.info("Independent exploratory simulation. Results depend on experimental assumptions and carry no official endorsement.")
    with st.expander("Model assumptions, sources and indicator definitions"):
        methodology()
        st.markdown((ROOT / "POLICY_FRAMEWORK.md").read_text())
    with st.expander("Simulation audit"):
        st.markdown((ROOT / "SIMULATION_AUDIT.md").read_text())


st.html('<div class="futures-brand">THE LAND WE SHAPE / QATAR 2126</div>')
st.segmented_control("Primary navigation", NAV, key="nav", required=True, label_visibility="collapsed")
st.segmented_control("Experience mode", ("Explore the Future", "Research Lab"), key="experience", required=True)
result = st.session_state.get("result")
if st.session_state.nav == NAV[0]:
    if st.session_state.get("retry_config") is not None:
        if st.button("Retry last experiment"):
            perform(st.session_state.retry_config, st.session_state.retry_maps)
    if st.session_state.experience == "Research Lab":
        lab()
    else:
        landing()
elif st.session_state.nav == NAV[1]:
    results(result)
elif st.session_state.nav == NAV[2]:
    compare_view(result)
else:
    about()
