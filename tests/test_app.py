from qatar.config import ROOT
from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


def test_public_streamlit_experiment_and_views():
    app = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    assert not app.exception
    by_label(app.slider, "Duration (years after 2026)").set_value(10)
    by_label(app.multiselect, "Ministers").set_value(["economist", "environmentalist"])
    by_label(app.button, "Run Experiment").click().run()
    assert not app.exception
    assert len(app.session_state.result["runs"]) == 2
    for page in ("Live Simulation", "Qatar Through Time", "National Dashboard", "Compare Ministers",
                 "Decision Archive", "Qatar in 2126", "Methodology and Transparency"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
    app.sidebar.radio[0].set_value("Qatar Through Time").run()
    by_label(app.slider, "Saved simulation year").set_value(2026).run()
    by_label(app.selectbox, "Cell ID").select("Q-00001").run()
    assert not app.exception
