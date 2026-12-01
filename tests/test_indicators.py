import pytest

from qatar.config import Config
from qatar.economy import diminishing_gain
from qatar.engine import run_experiment
from qatar.policy import SandboxPolicy


def test_index_response_preserves_room_for_distinct_high_contributions():
    gains = [diminishing_gain(contribution, 50) for contribution in (0, 50, 100, 150)]
    assert gains[0] == 0
    assert gains[1] == pytest.approx(25)
    assert gains[1] - gains[0] > gains[2] - gains[1] > gains[3] - gains[2] > 0
    assert gains[3] < 50


def test_optimistic_technology_run_keeps_both_scores_below_the_old_ceiling():
    settings = Config(scenario="optimistic", ministers=("technologist",))
    old = run_experiment(settings.model_copy(update={"utility_model": "adaptive"}), SandboxPolicy())["runs"][0]
    current = run_experiment(settings, SandboxPolicy())["runs"][0]
    assert old["events"] == current["events"]
    for metric in ("biodiversity", "innovation"):
        assert old["annual"][-1][metric] == 100
        assert current["annual"][0][metric] == old["annual"][0][metric]
        assert 0 < current["annual"][-1][metric] < 100
        assert max(row[metric] for row in current["annual"]) < 100
