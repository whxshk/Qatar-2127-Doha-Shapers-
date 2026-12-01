from collections import Counter

import pytest

from qatar.assumptions import PARAMETERS, Assumptions
from qatar.config import Config, Decision, policy_weights_for
from qatar.economy import project_effects
from qatar.engine import CATALOGUE, World, run_experiment
from qatar.evaluation import catalogue_scores
from qatar.events import event_tape
from qatar.geography import load_land
from qatar.objectives import FAMILIES, KEYS, OBJECTIVES
from qatar.policy import SandboxPolicy, candidate_site


def first_outcome(config):
    return run_experiment(config, SandboxPolicy())["runs"][0]


@pytest.fixture(scope="module")
def neutral():
    return first_outcome(Config(years=25, ministers=("generalist",)))


@pytest.mark.parametrize("objective", KEYS)
def test_each_objective_changes_a_real_portfolio(objective, neutral):
    index = KEYS.index(objective)
    weights = tuple(float(i == index) for i in range(len(KEYS)))
    focused = first_outcome(Config(years=25, ministers=("custom",), policy_weights=weights))
    amounts = lambda run: Counter(asset["project"] for asset in run["assets"])
    assert amounts(focused) != amounts(neutral)
    values = [scores[index] for scores in catalogue_scores().values()]
    assert max(values) > 0 and min(values) < max(values) <= 1


def test_original_family_weights_and_normalization():
    config = Config(custom_weights=(3, 2, 1, 4))
    for minister, primary in zip(("economist", "environmentalist", "technologist", "humanist"), FAMILIES):
        weights = policy_weights_for(minister, config)
        for family in FAMILIES:
            assert sum(weight for item, weight in zip(OBJECTIVES, weights) if item.family == family) == pytest.approx(
                .55 if primary == family else .15)
    weights = policy_weights_for("custom", config)
    assert sum(weight for item, weight in zip(OBJECTIVES, weights) if item.family == "wellbeing") == pytest.approx(.4)
    assert policy_weights_for("generalist", config) == (.05,) * 20
    assert Config(policy_weights=(0.,) * 20).policy_weights == (.05,) * 20


EVENT_CASES = {
    "construction_trend": (.01, "construction"), "recession_frequency": (0, "recession"),
    "recession_severity": (0, "trade"), "temperature": (2, "heat"),
    "coastal_stress": (.4, "coastal_stress"), "extreme_weather": (0, "heatwave"),
    "renewable_progress": (2, "renewables"), "food_price": (1.5, "food_price"),
}
STATE_CASES = {
    "hydro_tax": (.25, "revenue"), "nonhydro_tax": (.08, "revenue"),
    "productivity": (.01, "gdp"), "nonhydro_growth": (.025, "gdp"),
    "investment_return": (.025, "reserve_return"), "migration": (.01, "population"),
    "participation": (.65, "employment"), "housing_demand": (1.4, "access"),
    "health_demand": (1.4, "access"), "education_demand": (1.4, "access"),
    "energy_supply": (.8, "energy"), "energy_demand": (1.2, "energy_use"),
    "recycling": (1.4, "recycling"), "water_demand": (1.2, "water_use"), "farming": (1.5, "food"),
    "protected_minimum": (600, "protected_area"), "risk_tolerance": (1., "cumulative_capex"),
    "long_term": (1., "cumulative_capex"),
}
PROJECT_CASES = {"storage": ("storage", "energy"), "desalination": ("desal", "water"),
                 "restoration": ("habitat", "habitat"), "housing_density": ("housing", "housing"),
                 "transport": ("metro", "transport")}
FEASIBILITY_CASES = {
    "debt_limit": (.15, "lab", "Fiscal rule"),
    "reserve_floor": (1., "lab", "Fiscal rule"),
    "welfare_floor": (95., "finance", "welfare threshold"),
    "clean_floor": (.90, "finance", "Clean electricity"),
    "coastal_limit": (.05, "lab", "Site fails"),
    "max_scale": (1, "lab", "development-intensity"),
    "agriculture_land": (0., "greenhouse", "Agricultural development"),
}
PLAN_CASES = {"asset_life": (.5, "retires"), "maintenance": (1.5, "opex"), "land_cost": (1.5, "cost")}


def test_every_editable_assumption_has_wiring_coverage():
    assert set(PARAMETERS) == (EVENT_CASES.keys() | STATE_CASES.keys() | PROJECT_CASES.keys()
                               | FEASIBILITY_CASES.keys() | PLAN_CASES.keys())


@pytest.mark.parametrize("setting", EVENT_CASES)
def test_tape_responds_to_each_shock_setting(setting):
    changed, field = EVENT_CASES[setting]
    config = Config()
    varied = Config(assumptions={setting: changed})
    assert [event[field] for event in event_tape(config, 0)] != [event[field] for event in event_tape(varied, 0)]


@pytest.mark.parametrize("setting", STATE_CASES)
def test_annual_state_responds_to_each_macro_setting(setting, neutral):
    changed, field = STATE_CASES[setting]
    common = {}
    if setting == "protected_minimum":
        # Isolate land policy from the otherwise binding summer power constraint.
        common = {"energy_supply": 1.15}
        neutral = first_outcome(Config(years=25, ministers=("generalist",), assumptions=common))
    varied = first_outcome(Config(years=25, ministers=("generalist",), assumptions={**common, setting: changed}))
    assert [year.get(field) for year in neutral["annual"]] != [year.get(field) for year in varied["annual"]]


@pytest.mark.parametrize("setting", PROJECT_CASES)
def test_project_output_responds_to_each_capacity_setting(setting):
    code, field = PROJECT_CASES[setting]
    project = CATALOGUE[code]
    changed = project_effects(project, code, Assumptions(**{setting: 1.5}))
    assert changed[field] == pytest.approx(project["effects"][field] * 1.5)


def decision_context(code, scale=1, **assumptions):
    world = World(load_land(), Config(years=60, assumptions=assumptions), "economist", 0)
    baseline = World(load_land(), Config(years=60), "economist", 0)
    event = next(event_tape(baseline.config, 0))
    cell = candidate_site(baseline, CATALOGUE[code], CATALOGUE[code]["cells"] * scale, 1)
    return world, event, Decision(project=code, cell=cell, scale=scale, rationale="Probe approval")


@pytest.mark.parametrize("setting", FEASIBILITY_CASES)
def test_approval_responds_to_each_feasibility_setting(setting):
    changed, code, expected = FEASIBILITY_CASES[setting]
    world, event, decision = decision_context(code, scale=2 if setting == "max_scale" else 1, **{setting: changed})
    if setting == "coastal_limit":
        site = next(cell for cell in load_land().values()
                    if cell.status == "scenario-screened" and .05 < cell.flood < .53 and cell.access == "road corridor")
        decision = decision.model_copy(update={"cell": site.id})
    state = {**world.state, "year": 2027, "cash": 180. if setting == "reserve_floor" else 300.,
             "essential": 190., "revenue": 225.}
    if setting == "welfare_floor":
        state["wellbeing"] = 85.
    project, reason = world.plan(decision, state, event, 50.)
    assert project is None and expected.lower() in reason.lower()


@pytest.mark.parametrize("setting", PLAN_CASES)
def test_plan_updates_capital_retirement_and_maintenance(setting):
    changed, field = PLAN_CASES[setting]
    original, event, decision = decision_context("lab", energy_supply=1.15)
    altered, _, _ = decision_context("lab", energy_supply=1.15, **{setting: changed})
    current = {**original.state, "year": 2027, "essential": 140, "revenue": 220}
    a, _ = original.plan(decision, current, event, 50)
    b, _ = altered.plan(decision, current, event, 50)
    assert a[field] != b[field]


def test_terminal_commissioning_explanation_and_liability():
    run = first_outcome(Config(years=100, ministers=("economist",)))
    final = run["annual"][-1]
    assert final["decision_status"] == "Too late to complete a new project before the final year."
    assert final["capex"] == 0 and final["operating"] > 0 and final["future_maintenance"] > 0
    assert any(asset["retires"] < final["year"] for asset in run["assets"])
