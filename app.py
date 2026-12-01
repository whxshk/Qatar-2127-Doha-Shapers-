"""Interactive Qatar 2126 landing page, research lab and results."""
import gzip
from html import escape
import json
import os

import pandas as pd
import streamlit as st

from qatar.assumptions import CONTROLS, PARAMETERS
from qatar.config import Config, MINISTERS, ROOT, START
from qatar.engine import CATALOGUE, MIN_LEAD, MODEL_REVISION, replay_settings, run_experiment
from qatar.objectives import GROUPS, KEYS, SIMPLE, simple_weights
from qatar.policy import AIPolicy, SandboxPolicy
from qatar.play_ui import art, city_view, image_card_styles, national_charts, section
from qatar.share import PARAM, decode_share, encode_share, inputs_key, share_url
from qatar.results import (METRICS, PALETTE, comparisons, csv_bytes, decision_rows, export_zip, flatten_rows,
                           image_prompt, model_json, png_map)
from qatar.story import (SCORECARD, VISIONS, chapters, describe, event_names, milestones, portfolio,
                         readable_summary, shortfall_years, value, vision_name)
from qatar.ui_components import chart, decision_table, labels, methodology

TITLE = "Qatar 2126 — The Land We Shape"
NAV = ("Create Your Future", "Explore Results", "Compare Futures", "About the Experiment")
SCENARIOS = {"optimistic": "Optimistic", "moderate": "Moderate", "adverse": "Challenging"}
SCENE_COPY = {
    "optimistic": "Stable trade and faster improvements in renewable technology.",
    "moderate": "A gradual transition with opportunities and setbacks.",
    "adverse": "Stronger shocks and greater climate and resource pressure.",
}
DEFAULTS = {
    "experience": "Explore the Future", "nav": NAV[0], "play_step": 0, "simple_vision": "generalist",
    "simple_years": 100, "simple_scenario": "moderate", "cfg_years": 100, "cfg_ministers": ["generalist"],
    "cfg_budget": 28., "cfg_growth": .9, "cfg_transition": 1.3, "cfg_frequency": 1,
    "cfg_seed": 42, "cfg_repeats": 1, "cfg_scenario": "moderate", "cfg_mode": "sandbox",
    "cfg_name": "Custom", "cfg_export_maps": True, "cfg_utility": "adaptive_v2",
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
st.html((ROOT / "assets/play.css").read_text())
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


def route(destination):
    st.session_state.nav = destination
    if destination == NAV[2]:
        st.session_state.compare_anchor = st.session_state.get("run_select", 0)


def finish(result, maps=True):
    if PARAM in st.query_params and not st.session_state.get("replaying_link"):
        del st.query_params[PARAM]
    st.session_state.pop("replaying_link", None)
    st.session_state.scroll_anchor = "future-top"
    st.session_state.result = result
    for key in ("comparison", "sensitivity", "export_bundle", "run_select", "year_choice", "land_year", "land_filter",
                "city_pick", "city_map", "show_city_pins",
                "compare_repetition", "compare_anchor"):
        st.session_state.pop(key, None)
    st.session_state.export_maps = maps
    st.session_state.pending_nav = NAV[1]
    st.rerun()


def perform(config, maps=True, *, replay=None):
    st.session_state.retry_config = config
    st.session_state.retry_maps = maps
    st.session_state.retry_replay = replay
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
        if replay is not None:
            if inputs_key(result) != replay:
                raise ValueError("The data version for this shared Qatar has changed.")
            result["runs"] = result["runs"][-1:]
            st.session_state.replaying_link = True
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


def game_scroll(anchor):
    if st.session_state.get("scroll_anchor") != anchor:
        return
    del st.session_state.scroll_anchor
    st.html(f"""<script>
      (() => {{ function go() {{const node = document.getElementById({json.dumps(anchor)});
        if (node) {{ node.scrollIntoView({{block:"start",behavior:"instant"}}); node.focus({{preventScroll:true}}); }} }}
        requestAnimationFrame(() => requestAnimationFrame(go)); }})();
    </script>""", unsafe_allow_javascript=True)


def pick_step(step):
    st.session_state.play_step = step
    if step:
        st.session_state.scroll_anchor = "build-qatar"


def open_experience(experience):
    st.session_state.experience = experience
    st.session_state.nav = NAV[0]
    st.session_state.play_step = 0


def landing():
    step = st.session_state.play_step
    if step == 0:
        st.html(f"""
        <section class="quest-hero">{art("hero")}
          <div class="quest-mark">Qatar 2126 · The Land We Shape</div>
          <h1>Build your <em>Qatar.</em></h1>
          <p>You decide what gets built, what gets protected, and what comes first.
          The simulation moves Qatar forward year by year so you can see what your choices change.</p>
        </section>
        """)
        play, research = st.columns([1.15, 1], gap="medium")
        with play:
            st.html('<section class="quest-mode"><h2>Play the simulation</h2>'
                    '<p>Pick a vision, fast-forward time, and discover the Qatar you shaped.</p></section>')
            st.button("Create Your Future", type="primary", key="start_journey", on_click=pick_step, args=(1,))
        with research:
            st.html('<section class="quest-mode research"><h2>Experimental Research Lab</h2>'
                    '<p>Change assumptions, tune 20 policy priorities, and compare controlled runs.</p></section>')
            st.button("Open Research Lab", on_click=open_experience, args=("Research Lab",))
        st.caption("A playable simulation of possible futures. The artwork is illustrative and the outcomes depend on your choices.")
        if not st.session_state.get("result") and st.button("See an example future"):
            open_example()
        return
    names = ("Choose a vision", "Set the year", "Pick a world")
    title = ("What comes first?", "How far will you go?", "What world will you build in?")[step - 1]
    intro = (
        "Every vision builds something different. Pick the Qatar you want to play.",
        "More years mean more time for your choices to compound.",
        "Decide what kind of outside world Qatar will have to deal with.",
    )[step - 1]
    trail = "".join(f'<span class="{"active" if i == step else "done" if i < step else ""}">{i}. {name}</span>'
                    for i, name in enumerate(names, 1))
    st.html(f'<div class="quest-trail" aria-label="Build steps">{trail}</div>'
            f'<section class="quest-step" id="build-qatar" tabindex="-1"><small>Step {step} of 3</small>'
            f'<h1>{title}</h1><p>{intro}</p></section>')
    game_scroll("build-qatar")
    if step == 1:
        image_card_styles("simple_vision", MINISTERS)
        vision = st.radio("Choose your vision", MINISTERS, key="simple_vision", horizontal=True, label_visibility="collapsed",
                          format_func=lambda code: f"**{VISIONS[code][0]}**  \n{VISIONS[code][1]}")
        if vision == "custom":
            with st.expander("Mix your priorities", expanded=True):
                st.caption("Give each priority a little attention or a lot.")
                cols = st.columns(2)
                for i, (label, _) in enumerate(SIMPLE):
                    cols[i % 2].select_slider(label, tuple(PRIORITY), key=f"simple_{i}")
    elif step == 2:
        horizon = {25: "See the first wave of changes.", 50: "Watch new districts and industries mature.",
                   100: "See how a century of choices adds up."}
        image_card_styles("simple_years", [f"year{span}" for span in horizon])
        years = st.radio("Time horizon", list(horizon), horizontal=True, key="simple_years", label_visibility="collapsed",
                         format_func=lambda span: f"**{span} years · {START + span}**  \n{horizon[span]}")
        st.html(f'<div class="quest-year"><p>Start in {START} · land in</p><strong>{START + years}</strong></div>')
    else:
        image_card_styles("simple_scenario", SCENARIOS)
        st.radio("Global scenario", list(SCENARIOS), key="simple_scenario", horizontal=True, label_visibility="collapsed",
                 format_func=lambda key: f"**{SCENARIOS[key]}**  \n{SCENE_COPY[key]}")
    picked = st.session_state
    st.html(f'<div class="quest-confirm"><b>My Qatar</b><span>{VISIONS[picked.simple_vision][0]}</span>'
            f'<span>{START + picked.simple_years}</span><span>{SCENARIOS[picked.simple_scenario]} world</span></div>')
    back, next_step = st.columns([1, 2])
    back.button("Back", on_click=pick_step, args=(step - 1,))
    with next_step:
        if step != 3:
            st.button("Continue", type="primary", width="stretch", on_click=pick_step, args=(step + 1,))
        elif st.button("Shape My Qatar", type="primary", width="stretch"):
            weights = (simple_weights([PRIORITY[picked[f"simple_{i}"]] for i in range(len(SIMPLE))])
                       if picked.simple_vision == "custom" else None)
            perform(Config(years=picked.simple_years, ministers=(picked.simple_vision,),
                           scenario=picked.simple_scenario, policy_weights=weights))


def reset_controls(keys):
    for key in keys:
        st.session_state[key] = DEFAULTS[key]


def collect_lab_config():
    s = st.session_state
    params = {key: (s[f"assume_{key}"] / 100 if control.percent else s[f"assume_{key}"])
              for key, control in PARAMETERS.items()}
    return Config(years=s.cfg_years, ministers=s.cfg_ministers, seed=s.cfg_seed, mode=s.cfg_mode,
                  scenario=s.cfg_scenario, budget=s.cfg_budget, utility_model=s.cfg_utility, population_growth=s.cfg_growth / 100,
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
        config = Config.model_validate(replay_settings(raw.get("config", raw), raw.get("revision")))
        values = dict(cfg_years=max(10, config.years), cfg_ministers=list(config.ministers), cfg_seed=config.seed,
                      cfg_mode=config.mode if live_available() else "sandbox", cfg_scenario=config.scenario,
                      cfg_budget=config.budget, cfg_growth=config.population_growth * 100,
                      cfg_transition=config.transition * 100, cfg_frequency=config.frequency, cfg_repeats=min(5, config.repeats),
                      cfg_name=config.minister_name, cfg_utility=config.utility_model)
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
        st.selectbox("Model version", ("adaptive_v2", "adaptive", "calibrated", "legacy"), key="cfg_utility",
                     format_func=lambda model: {"adaptive_v2": "2.3 · Diminishing returns for biodiversity and innovation",
                                                "adaptive": "2.2 · Utility planning and project scheduling",
                                                "calibrated": "2.1 · Qatar Open Data demand and peak screening",
                                                "legacy": "2.0 · Original annual utility model"}[model])
        st.checkbox("Include maps in data exports", key="cfg_export_maps")
        st.button("Reset experiment design", on_click=reset_controls,
                  args=(("cfg_years", "cfg_seed", "cfg_repeats", "cfg_scenario", "cfg_frequency", "cfg_mode",
                         "cfg_ministers", "cfg_utility", "cfg_export_maps"),))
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
    for title, key, unit, definition, color in SCORECARD[:4]:
        before, after = value(first, key), value(last, key)
        ceiling = " · model ceiling reached" if unit == "/100" and after == 100 else ""
        cards.append(f'<article class="quest-stat" style="--accent:{color}" title="{escape(definition, quote=True)}"><b>{title}</b>'
                     f'<strong>{after:,.1f}</strong><span>{unit} · {after - before:+,.1f} since 2026{ceiling}</span></article>')
    st.html('<div class="quest-stats">' + "".join(cards) + "</div>")
    st.caption("GDP per person is simulated economic output. The other cards are model indices built from scenario assumptions.")


def timeline(run):
    section("journey", "Journey through time", "Follow the projects, turning points and surprises in your run.")
    panels = []
    for index, chapter in enumerate(chapters(run)):
        events = ", ".join(f"{count} {name.lower()} {'event' if count == 1 else 'events'}"
                           for name, count in chapter["events"].most_common())
        extra = f"<p>{escape(events)}.</p>" if events else ""
        panels.append(f'<article class="quest-chapter">{art(f"chapter{index + 1}")}'
                      f'<div><small>{chapter["begin"]}–{chapter["end"]}</small><b>{escape(chapter["highlight"])}</b>'
                      f'<p>{chapter["builds"]} projects opened. {chapter["metric"]} changed by {chapter["change"]:+,.1f}.</p>'
                      f'{extra}</div></article>')
    st.html('<div class="quest-chapters">' + "".join(panels) + "</div>")
    st.caption("The chapter artwork sets the scene. The dates and milestones come from your run.")
    with st.expander("Look up a specific year"):
        year_detail(run)


def year_detail(run):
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


def results_archive(run):
    section("decisions", "See what your choices did", "Explore how Qatar changed, then see which projects got built.")
    national_charts(run)
    with st.expander("Open the full decision log"):
        year = st.selectbox("Decision year", [None, *(row["year"] for row in run["annual"][1:])],
                            format_func=lambda value: str(value) if value else "All years")
        status = st.selectbox("Decision status", ("All", "approved", "rejected"))
        rows = list(decision_rows(run))
        shown = [row for row in rows if (year is None or row["year"] == year) and (status == "All" or row["status"] == status)]
        if year is not None and not shown:
            selected = next(state for state in run["annual"] if state["year"] == year)
            if selected.get("decision_status"):
                st.caption(selected["decision_status"])
        decision_table(shown)
        st.download_button("Download decisions CSV", csv_bytes(rows), "decisions.csv", "text/csv")
    if run["ai_audit"]:
        with st.expander("AI provider and technical logs"):
            st.write([{key: audit.get(key) for key in ("year", "status", "errors", "usage", "response_model")}
                      for audit in run["ai_audit"]])
            st.download_button("Download request and response logs", model_json(run["ai_audit"]), "ai-audit.json", "application/json")


def downloads(result, run):
    section("share", "Share your Qatar", "Send someone your future so they can explore the same simulation.")
    token = encode_share(result, run)
    if token:
        link = share_url(st.context.url, token)
        st.html(f"""
        <div class="quest-share">
          <input id="qatar-share-url" aria-label="Your Qatar link" readonly value="{escape(link, quote=True)}">
          <button id="qatar-share-copy" type="button">Copy link</button>
          <small id="qatar-share-feedback" role="status"></small>
        </div>
        <script>
        (() => {{
          const button = document.getElementById("qatar-share-copy");
          const field = document.getElementById("qatar-share-url");
          const feedback = document.getElementById("qatar-share-feedback");
          if (!button || !field || !feedback) return;
          button.onclick = async () => {{
            try {{
              await navigator.clipboard.writeText(field.value);
              feedback.textContent = "Link copied.";
            }} catch {{
              field.focus(); field.select();
              feedback.textContent = document.execCommand("copy") ? "Link copied." : "Link selected. Copy it to share.";
            }}
          }};
        }})();
        </script>
        """, unsafe_allow_javascript=True)
        st.caption("The link recreates this run on the same version of Qatar 2126.")
    else:
        st.caption("Share links are available for public simulations made with this model revision.")
    first, second = st.columns(2)
    first.download_button("Download my story", readable_summary(run), "your-qatar.txt", "text/plain", width="stretch")
    second.download_button("Download yearly data", csv_bytes(flatten_rows({**result, "runs": [run]})),
                           "qatar-annual.csv", "text/csv", width="stretch")
    with st.expander("More downloads and settings"):
        config = json.dumps(replay_settings(result["config"], result["revision"]), ensure_ascii=False, indent=2)
        st.download_button("Download experiment settings", config, "qatar-config.json", "application/json")
        st.code(image_prompt(result, run), language=None, wrap_lines=True)
        if st.button("Prepare full experiment archive"):
            st.session_state.export_bundle = export_zip(result, include_maps=st.session_state.get("export_maps", True))
        if bundle := st.session_state.get("export_bundle"):
            st.download_button("Download full experiment archive", bundle, f"qatar-{result['id']}.zip", "application/zip")


def wins_and_challenges(run):
    section("challenges", "Big wins, hard parts", "What got better, and what your Qatar is still working on.")
    first, last = run["annual"][0], run["annual"][-1]
    wins, challenges = st.columns(2)
    with wins:
        st.markdown("### What improved")
        for key, title in (("wellbeing", "Quality of life"), ("biodiversity", "Biodiversity"), ("innovation", "Innovation")):
            change = last[key] - first[key]
            if change > .05:
                st.write(f"• {title} gained {change:.1f} points.")
        st.write(f"• {last['operating']} of the projects you built were running in {last['year']}.")
    with challenges:
        st.markdown("### What was harder")
        problems = [(last[key] - first[key], label) for key, label in (("wellbeing", "Quality of life"),
                    ("biodiversity", "Biodiversity"), ("innovation", "Innovation")) if last[key] < first[key] - .05]
        for change, label in sorted(problems):
            st.write(f"• {label} fell {abs(change):.1f} points.")
        power, water = (shortfall_years(run, key) for key in ("energy_security", "water_security"))
        if power or water:
            st.write(f"• Electricity fell short in {power} years and water in {water} years.")
        st.write(f"• QAR {last['future_maintenance']:,.1f} billion remained to keep projects running in future years.")


def results(result):
    if not result:
        st.title("Explore Results")
        st.write("Create a vision for Qatar to see what it builds, protects and changes.")
        st.button("Create your first future", on_click=open_experience, args=("Explore the Future",), type="primary")
        if st.button("Open the completed example"):
            open_example()
        return
    run = selected_run(result)
    last = run["annual"][-1]
    mode = "Simulation complete" if result["config"]["mode"] == "sandbox" else "AI research run complete"
    st.html(f'<section class="quest-result" id="future-top" tabindex="-1">{art(run["minister"], css_class="quest-result-art")}'
            f'<div class="quest-mark">{mode}</div><h1>Your Qatar in {last["year"]}</h1><p>{escape(vision_name(run))}</p></section>')
    game_scroll("future-top")
    st.write(describe(run))
    st.html('<nav class="quest-links" aria-label="Jump to a section">'
            '<a href="#overview">What changed</a><a href="#journey">Journey</a><a href="#cities">Cities</a>'
            '<a href="#challenges">Wins &amp; challenges</a><a href="#decisions">Charts &amp; decisions</a>'
            '<a href="#share">Share</a></nav>'
            """<script>
            (() => {
              const links = document.querySelector(".quest-links");
              if (!links) return;
              links.onclick = event => {
                const link = event.target.closest("a");
                if (!link) return;
                const section = document.getElementById(link.hash.slice(1));
                if (!section) return;
                event.preventDefault();
                section.focus({preventScroll:true});
                const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
                section.scrollIntoView({block:"start",behavior:reduced ? "instant" : "smooth"});
              };
            })();
            </script>""", unsafe_allow_javascript=True)
    section("overview", "What changed?")
    scorecard(run)
    timeline(run)
    city_view(result, run)
    wins_and_challenges(run)
    results_archive(run)
    downloads(result, run)
    left, right = st.columns(2)
    left.button("Build another Qatar", on_click=open_experience, args=("Explore the Future",))
    right.button("Compare with Balanced Qatar", on_click=route, args=(NAV[2],), type="primary")


def paired_run(result, other):
    original = selected_run_for_pair(result)
    config = Config.model_validate({**replay_settings(result["config"], result["revision"]), "mode": "sandbox", "repeats": 1,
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
        config = Config.model_validate({**replay_settings(result["config"], result["revision"]), "mode": "sandbox"})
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
    with st.expander("Utility data and historical benchmark"):
        st.markdown((ROOT / "UTILITY_CALIBRATION.md").read_text())
    with st.expander("Simulation audit"):
        st.markdown((ROOT / "SIMULATION_AUDIT.md").read_text())


token = st.query_params.get(PARAM)
if token and token != st.session_state.get("read_share"):
    st.session_state.read_share = token
    try:
        linked_config, dataset = decode_share(token)
    except ValueError as exc:
        st.warning(str(exc))
    else:
        st.caption("Opening a shared Qatar")
        perform(linked_config, replay=dataset)

result = st.session_state.get("result")
if st.session_state.nav != NAV[0] or st.session_state.experience == "Research Lab" or st.session_state.play_step:
    st.html('<div class="quest-brand">The Land We Shape · Qatar 2126</div>')
if st.session_state.nav != NAV[0] or st.session_state.experience == "Research Lab" or result:
    st.segmented_control("Primary navigation", NAV, key="nav", required=True, label_visibility="collapsed")
if st.session_state.nav == NAV[0]:
    if st.session_state.get("retry_config") is not None:
        if st.button("Retry last experiment"):
            perform(st.session_state.retry_config, st.session_state.retry_maps, replay=st.session_state.get("retry_replay"))
    if st.session_state.experience == "Research Lab":
        st.button("Back to the playable simulation", on_click=open_experience, args=("Explore the Future",))
        lab()
    else:
        landing()
elif st.session_state.nav == NAV[1]:
    results(result)
elif st.session_state.nav == NAV[2]:
    compare_view(result)
else:
    about()
