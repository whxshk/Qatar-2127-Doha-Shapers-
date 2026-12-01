import math

import pytest
from pydantic import ValidationError

from qatar.config import Config, Decision, MINISTERS, weights_for
from qatar.economy import effects_at
from qatar.engine import CATALOGUE, World, run_experiment
from qatar.events import event_tape
from qatar.geography import footprint, load_land
from qatar.policy import SandboxPolicy, candidate_site
from qatar.results import land_snapshot


@pytest.fixture(scope="module")
def paired():
    return run_experiment(Config(years=24, repeats=2), SandboxPolicy())


def test_baseline_geography_and_catalogue():
    land = load_land()
    assert 11_000 < len(land) < 13_000
    assert 10_900 < sum(c.area for c in land.values()) < 11_700
    assert len({(c.x, c.y) for c in land.values()}) == len(land)
    assert len({c.municipality for c in land.values()}) == 8
    assert all(0 < c.area <= 1 and 50 < c.lon < 53 and 24 < c.lat < 27 and 0 <= c.flood <= 1 for c in land.values())
    assert any(c.status == "requires assessment" for c in land.values())
    assert any(c.status == "protected" for c in land.values())
    assert len(CATALOGUE) >= 25
    for project in CATALOGUE.values():
        assert project["capex"] > 0 and project["opex"] > 0
        assert project["life"] > 0 and project["duration"] > 0 and project["cells"] > 0
        assert project["energy_load"] >= 0 and project["water_load"] >= 0
        assert 0 < project["capacity_uncertainty"][0] < project["capacity_uncertainty"][1]


def test_conservation_and_welfare_outcomes(paired):
    for run in paired["runs"]:
        for prev, row in zip(run["annual"], run["annual"][1:]):
            total = (prev["cash"] + prev["escrow"] + row["operating_balance"] + row["borrowing"]
                     + row["unpaid"] - row["debt_repaid"] - row["arrears_paid"] - row["capex"])
            assert row["cash"] + row["escrow"] == pytest.approx(total, abs=1e-7)
            assert row["escrow"] == pytest.approx(prev["escrow"] - row["capex"] + row["committed"])
            assert row["debt"] == pytest.approx(prev["debt"] + row["borrowing"] - row["debt_repaid"])
            assert row["arrears"] == pytest.approx(prev["arrears"] + row["unpaid"] - row["arrears_paid"])
            assert row["population"] > 0 and row["cash"] >= 0
            assert row["gdp_per_capita"] == pytest.approx(row["gdp"] / row["population"])
            assert row["water_use"] > 0 and row["energy_use"] > 0
            assert 0 <= row["wellbeing"] <= 100
            assert all(math.isfinite(v) for v in row.values() if isinstance(v, (int, float)))
            assert row["committed"] <= paired["config"]["budget"] + 1e-6


def test_land_nonoverlap_and_protection(paired):
    land = load_land()
    for run in paired["runs"]:
        used = {}
        for asset in run["assets"]:
            assert all(land[c].status == "scenario-screened" for c in asset["cells"])
            for cell in asset["cells"]:
                assert used.get(cell, 0) <= asset["start"]
                used[cell] = asset["retires"]
        final = land_snapshot(paired["geography"], run, 2050)
        assert all(final[c.id] == "protected" for c in land.values() if c.use == "protected")
        assert sum(run["annual"][-1]["land_area"].values()) == pytest.approx(sum(c.area for c in land.values()))


@pytest.mark.parametrize("key", ["energy_use", "water_use"])
def test_scarcity_rejects_additional_demand(key):
    world = World(load_land(), Config(years=20, assumptions={"energy_supply": 1.15}), "economist", 0)
    event = list(event_tape(world.config, 0))[0]
    current = {**world.state, "year": 2027, "essential": 150, "revenue": 230}
    current[key] *= 4
    code = "finance"
    cell = candidate_site(world, CATALOGUE[code], CATALOGUE[code]["cells"], 1)
    plan, reason = world.plan(Decision(project=code, cell=cell, rationale="Test"), current, event, 50)
    assert plan is None
    assert ("water" if key == "water_use" else "electricity") in reason


def test_construction_timeline_maintenance_and_retirement():
    config = Config(years=62, ministers=("economist",), assumptions={"energy_supply": 1.15})
    world = World(load_land(), config, "economist", 0)
    cell = candidate_site(world, CATALOGUE["lab"], 1, 1)

    class OneDecision(SandboxPolicy):
        def choose(self, world, state, event, budget):
            if state["year"] == 2027:
                yield Decision(project="lab", cell=cell, rationale="Test", start_in=2)

    for event in event_tape(config, 0):
        world.advance(event, OneDecision())
    asset, = world.assets
    report = {row["year"]: row for row in world.history}
    assert asset["start"] == 2030 and asset["opens"] == 2033
    assert report[2027]["escrow"] == pytest.approx(asset["cost"])
    assert report[2029]["capex"] == 0
    assert sum(report[y]["capex"] for y in range(2030, 2033)) == pytest.approx(asset["cost"])
    assert report[2032]["maintenance"] == 0 and report[2032]["escrow"] == pytest.approx(0)
    assert report[2033]["maintenance"] == CATALOGUE["lab"]["opex"]
    assert effects_at([asset], CATALOGUE, 2034)["innovation"] < effects_at([asset], CATALOGUE, 2033)["innovation"]
    assert report[asset["retires"]]["maintenance"] == 0
    assert cell not in world.occupancy


def test_paired_events_and_starting_conditions(paired):
    for offset in (0, 4):
        runs = paired["runs"][offset:offset + 4]
        assert all(run["events"] == runs[0]["events"] for run in runs)
        assert all(run["annual"][0] == runs[0]["annual"][0] for run in runs)
        assert len({tuple(d["project"] for d in run["decisions"]) for run in runs}) == 4
    assert paired["runs"][0]["events"] != paired["runs"][4]["events"]


def test_protected_footprint_is_rejected():
    world = World(load_land(), Config(years=30), "humanist", 0)
    cell = next(c for c in world.land.values() if c.status == "protected")
    result, reason = footprint(world.land, {}, cell.id, 2, CATALOGUE["housing"], world.coordinates)
    assert not result and "protected" in reason.lower()


def test_novel_proposal_requires_known_analogue():
    world = World(load_land(), Config(years=30), "humanist", 0)
    proposal = Decision(project="novel", novel_title="New design", cell="Q-00001", rationale="Testing")
    asset, reason = world.plan(proposal, world.state, {}, 28)
    assert asset is None and "analogue" in reason


def test_reproducible_custom_and_weights():
    config = Config(years=10, ministers=("custom", "generalist"), custom_weights=(2, 1, 0, 1))
    assert run_experiment(config, SandboxPolicy()) == run_experiment(config, SandboxPolicy())
    assert Config.model_validate_json(config.model_dump_json()) == config
    assert weights_for("custom", config) == (.5, .25, 0, .25)
    assert weights_for("generalist", config) == (.25,) * 4
    for i, minister in enumerate(MINISTERS[:4]):
        assert weights_for(minister, config)[i] == .55
    with pytest.raises(ValidationError):
        Config(custom_weights=(0, 0, 0, 0))


def test_zero_capital_no_approvals():
    run, = run_experiment(Config(years=10, budget=0, ministers=("economist",)), SandboxPolicy())["runs"]
    assert not run["assets"]
    assert run["annual"][-1]["cumulative_capex"] == 0
