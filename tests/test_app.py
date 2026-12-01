from qatar.config import ROOT
from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


def test_public_journey_and_paired_comparison():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=35).run()
    assert not app.exception
    assert not app.number_input
    by_label(app.button, "Create Your Future").click().run()
    by_label(app.radio, "Choose your vision").set_value("environmentalist")
    by_label(app.button_group, "Time horizon").set_value(25)
    by_label(app.button, "Shape My Qatar").click().run()
    assert not app.exception
    assert app.session_state.nav == "Explore Results"
    assert app.session_state.result["runs"][0]["annual"][-1]["year"] == 2051
    for tab in ("Journey through time", "Explore the land", "Trade-offs", "Decisions & data", "Share & download"):
        by_label(app.button_group, "Inspect results").set_value(tab).run()
        assert not app.exception, tab
        if tab == "Explore the land":
            by_label(app.slider, "Saved simulation year").set_value(2026).run()
            by_label(app.selectbox, "Cell ID").select("Q-00001").run()
            assert not app.exception
        if tab == "Share & download":
            by_label(app.button, "Prepare full experiment archive").click().run()
            assert app.session_state.export_bundle[:2] == b"PK"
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
    by_label(app.button_group, "Experience mode").set_value("Research Lab").run()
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
    by_label(app.button_group, "Time horizon").set_value(25)
    by_label(app.button, "Shape My Qatar").click().run()
    assert not app.exception
    assert tuple(app.session_state.result["runs"][0]["weights"]) == (.05,) * 20
