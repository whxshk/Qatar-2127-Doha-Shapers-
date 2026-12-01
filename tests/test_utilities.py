import gzip
import json

import pytest

from qatar.assumptions import Assumptions
from qatar.config import Config, ROOT
from qatar.economy import utility_supply
from qatar.engine import BASE, CATALOGUE, MODEL_REVISION, run_experiment, supports_utility_recovery
from qatar.policy import SandboxPolicy
from qatar.share import decode_share, encode_share, inputs_key
from qatar.utilities import calibration, firm_supply, history
from scripts.backtest_utilities import errors, validation_rows


def test_snapshot_and_conditional_benchmark():
    official = history()
    assert official["2023"]["electricity_delivered_gwh"] == 50251
    assert official["2024"]["contracted_potable_migd"] == 537.73
    assert official["2025"]["gross_potable_mcm"] == 666
    benchmark = dict((metric, results) for metric, _, results in errors(validation_rows(official)))
    assert benchmark["Electricity net distribution"]["upgraded"] == pytest.approx(1.2905965)
    assert benchmark["Potable network water use"]["upgraded"] == pytest.approx(52.398, abs=.001)
    assert benchmark["Annual peak electricity demand"]["upgraded"] < .25
    assert calibration()["legacy_potable_mcm"] > official["2023"]["potable_use_mcm"]


def test_storage_helps_peak_without_generating_energy():
    assumptions = Assumptions()
    weather = {"renewables": 1}
    normal = utility_supply(BASE, weather, {}, assumptions, calibrated=True)
    store = {"energy": 2, "storage_energy": 2}
    assert utility_supply(BASE, weather, store, assumptions, calibrated=True) == normal
    assert firm_supply(BASE, assumptions, store) > firm_supply(BASE, assumptions, {})


def test_reclaimed_water_stays_separate_from_potable():
    assumptions = Assumptions()
    weather = {"renewables": 1}
    _, _, reuse, potable = utility_supply(BASE, weather, {}, assumptions, calibrated=True)
    _, _, new_reuse, new_potable = utility_supply(BASE, weather, {"recycling": 20}, assumptions, calibrated=True)
    assert new_reuse - reuse == pytest.approx(20)
    assert new_potable == potable


def test_simulation_exposes_both_power_limits_and_input_fingerprint():
    config = Config(years=25, ministers=("generalist",), assumptions={"energy_supply": .8})
    result = run_experiment(config, SandboxPolicy())
    assert result["revision"] == MODEL_REVISION and "utility_history.json" in result["inputs"]
    annual = result["runs"][0]["annual"]
    assert any(row["energy_peak_security"] < row["energy_annual_security"] for row in annual)
    for row in annual:
        assert row["energy_security"] == pytest.approx(min(row["energy_annual_security"], row["energy_peak_security"]))
        assert row["water_security"] == pytest.approx(100 * row["water"] / row["water_use"])


@pytest.mark.parametrize(("revision", "experiment"), (
    ("2.0", "4a42dc2ec7b3d09a"), ("2.1", "8095bd57c8aa1473"), ("2.2", "47bbb25f3c8d263d"),
))
def test_archived_link_replays_a_year_for_year_run(revision, experiment):
    archive = ROOT / "outputs" / experiment / "state.json.gz"
    with gzip.open(archive, "rt") as file:
        stored = json.load(file)
    run = stored["runs"][0]
    token = encode_share(stored, run)
    replay, snapshot = decode_share(token)
    assert snapshot == inputs_key(stored)
    restored = run_experiment(replay, SandboxPolicy())
    assert restored["revision"] == revision
    assert inputs_key(restored) == snapshot
    for actual, expected in zip(restored["runs"][0]["annual"], run["annual"], strict=True):
        assert actual.keys() == expected.keys()
        for key, value in expected.items():
            # Archived macOS results can differ from Linux by a few floating-point bits.
            if isinstance(value, float) or key == "land_area":
                value = pytest.approx(value, rel=1e-12, abs=1e-12)
            assert actual[key] == value, (expected["year"], key)
    assert restored["runs"][0]["decisions"] == run["decisions"]


def test_people_first_plan_recovers_instead_of_stalling():
    run = run_experiment(Config(ministers=("humanist",)), SandboxPolicy())["runs"][0]
    openings = sorted({asset["opens"] for asset in run["assets"]})
    assert openings[-1] >= 2121
    assert max(b - a for a, b in zip(openings, openings[1:])) <= 5
    assert any(asset.get("service_recovery") for asset in run["assets"])
    assert any(row["start_in"] and row["status"] == "approved" for row in run["decisions"])
    assert {"energy", "infrastructure", "innovation", "protected"} <= {
        CATALOGUE[asset["project"]]["use"] for asset in run["assets"]}


def test_recovery_needs_a_net_improvement_and_limits_other_loads():
    margins, loads = (4, -3, -20), (50, 10, 600)
    assert supports_utility_recovery(margins, loads, (0, 1, -.2))
    assert not supports_utility_recovery(margins, loads, (0, 1, -6.1))
    assert not supports_utility_recovery(margins, loads, (-.1, -.01, -.05))
