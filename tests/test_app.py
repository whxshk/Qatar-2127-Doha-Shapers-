import json

from qatar.config import ROOT
from qatar.share import PARAM, encode_share
from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


def test_map_filter_all_restores_the_map_at_the_selected_year():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=35).run()
    by_label(app.button, "See an example future").click().run()

    def map_traces():
        return next(traces for chart in app.get("plotly_chart")
                    if (traces := json.loads(chart.proto.spec)["data"])[0]["type"] == "heatmap")

    filters = by_label(app.button_group, "Land use")
    assert filters.value == "all"
    by_label(app.slider, "Map year").set_value(2028).run()
    full_map = map_traces()[0]
    by_label(app.slider, "Map year").set_value(2126).run()
    by_label(app.button_group, "Land use").set_value("construction").run()
    assert any("No cells with this land use in 2126." == caption.value for caption in app.caption)
    by_label(app.slider, "Map year").set_value(2028).run()
    assert by_label(app.button_group, "Land use").value == "construction"
    assert not any("No cells with this land use" in caption.value for caption in app.caption)
    filtered = map_traces()
    assert [trace["type"] for trace in filtered] == ["heatmap", "scatter"]
    by_label(app.toggle, "Show city pins").set_value(False).run()
    assert map_traces() == filtered[:1]
    by_label(app.button_group, "Land use").set_value("all").run()
    assert by_label(app.slider, "Map year").value == 2028
    assert map_traces() == [full_map]
    assert full_map["z"] != filtered[0]["z"]
    by_label(app.selectbox, "Choose a city area").select("All").run()
    assert any(heading.value == "All Qatar in 2028" for heading in app.subheader)
    annual = app.session_state.result["runs"][0]["annual"]
    building = next(row["building"] for row in annual if row["year"] == 2028)
    assert building > 0
    assert any(caption.value == f"{building} projects were under construction." for caption in app.caption)
    by_label(app.slider, "Map year").set_value(2126).run()
    assert by_label(app.selectbox, "Choose a city area").value == "All"
    assert any(heading.value == "All Qatar in 2126" for heading in app.subheader)
    assert by_label(app.metric, "New projects operating").value == str(annual[-1]["operating"])
    by_label(app.selectbox, "Choose a city area").select("Doha").run()
    assert any(heading.value == "Doha in 2126" for heading in app.subheader)
    assert not app.exception


def test_public_journey_and_paired_comparison():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=35).run()
    assert not app.exception
    assert not app.number_input
    by_label(app.button, "Create Your Future").click().run()
    by_label(app.radio, "Choose your vision").set_value("environmentalist")
    by_label(app.button, "Continue").click().run()
    by_label(app.radio, "Time horizon").set_value(25)
    by_label(app.button, "Continue").click().run()
    by_label(app.radio, "Global scenario").set_value("adverse")
    by_label(app.button, "Back").click().run()
    assert by_label(app.radio, "Time horizon").value == 25
    by_label(app.button, "Continue").click().run()
    assert by_label(app.radio, "Global scenario").value == "adverse"
    by_label(app.button, "Shape My Qatar").click().run()
    assert not app.exception
    assert app.session_state.nav == "Explore Results"
    assert app.session_state.result["runs"][0]["annual"][-1]["year"] == 2051
    assert len(app.get("plotly_chart")) >= 3
    by_label(app.slider, "Map year").set_value(2026).run()
    by_label(app.selectbox, "Choose a city area").select("Lusail").run()
    by_label(app.selectbox, "What do you want to track?").select("Water & electricity").run()
    by_label(app.selectbox, "What do you want to track?").select("Summer electricity peak").run()
    by_label(app.toggle, "Show city pins").set_value(False).run()
    assert [control.label for control in app.toggle if control.label in ("Show city pins", "Highlight projects")] == ["Show city pins"]
    assert any(heading.value == "What got built" for heading in app.subheader)
    assert by_label(app.selectbox, "Choose a city area").value == "Lusail"
    assert not app.exception
    by_label(app.button, "Prepare full experiment archive").click().run()
    assert app.session_state.export_bundle[:2] == b"PK"
    result = app.session_state.result
    token = encode_share(result, result["runs"][0])
    other_tab = AppTest.from_file(ROOT / "app.py", default_timeout=35)
    other_tab.query_params[PARAM] = token
    other_tab.run()
    assert not other_tab.exception
    assert other_tab.session_state.nav == "Explore Results"
    assert other_tab.session_state.result["runs"][0]["annual"] == result["runs"][0]["annual"]
    by_label(app.button, "Compare with Balanced Qatar").click().run()
    by_label(app.button, "Run the paired futures").click().run()
    assert not app.exception
    runs = app.session_state.comparison["runs"]
    assert {r["minister"] for r in runs} == {"environmentalist", "generalist"}
    assert runs[0]["events"] == runs[1]["events"]
    by_label(app.number_input, "Alternative value").set_value(14.).run()
    by_label(app.button, "Run sensitivity test").click().run()
    assert not app.exception
    assert len(app.session_state.sensitivity[-1]) == 4
    by_label(app.button_group, "Primary navigation").set_value("About the Experiment").run()
    assert not app.exception


def test_research_lab_save_reset_and_run():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=35).run()
    by_label(app.button, "Open Research Lab").click().run()
    assert not app.exception
    by_label(app.slider, "Duration (years)").set_value(10)
    by_label(app.multiselect, "Comparison group").set_value(["custom", "economist"])
    by_label(app.slider, "Carbon emissions reduction").set_value(82.)
    by_label(app.text_input, "Custom minister name").set_value("Solar Doha")
    by_label(app.number_input, "Annual development budget (QAR bn)").set_value(14.)
    by_label(app.button, "Save custom minister for this session").click().run()
    assert app.session_state.saved_profiles["Solar Doha"]["emissions"] == 82.
    by_label(app.button, "Reset economy & public finances").click().run()
    assert app.session_state.cfg_budget == 28.
    by_label(app.number_input, "Annual development budget (QAR bn)").set_value(20.)
    by_label(app.button, "Run research experiment").click().run()
    assert not app.exception
    result = app.session_state.result
    assert result["config"]["budget"] == 20.
    assert result["runs"][0]["minister_name"] == "Solar Doha"
    assert len(result["runs"][0]["weights"]) == 20


def test_all_low_simple_priorities_become_balanced():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=35).run()
    by_label(app.button, "Create Your Future").click().run()
    by_label(app.radio, "Choose your vision").set_value("custom").run()
    assert len(app.select_slider) == 8
    for control in app.select_slider:
        control.set_value("Low")
    by_label(app.button, "Continue").click().run()
    by_label(app.radio, "Time horizon").set_value(25)
    by_label(app.button, "Continue").click().run()
    by_label(app.button, "Shape My Qatar").click().run()
    assert not app.exception
    assert tuple(app.session_state.result["runs"][0]["weights"]) == (.05,) * 20
