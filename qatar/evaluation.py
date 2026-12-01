"""Translate catalogue effects into comparable, inspectable policy scores."""
from functools import lru_cache

from .objectives import KEYS

ENTERPRISE = {"startup", "incubator", "logistics", "finance", "manufacturing", "tourism", "tech_park"}
HERITAGE = {"museum", "culture"}
RESEARCH = {"lab", "university", "biotech", "research"}
LIVABLE = {"park", "parks", "walking", "bus", "culture", "housing", "infill"}


def objective_effects(code, project):
    e = project["effects"]
    gdp = e.get("gdp", 0.)
    diverse = gdp * (.45 if code not in {"logistics"} else .12)
    private = e.get("jobs", 0.) if code in ENTERPRISE or project["sector"] == "Economy" else 0.
    innovation = e.get("innovation", 0.)
    research = innovation * (.8 if code in RESEARCH else .2)
    equity = e.get("equity", 0.)
    livability = equity * (.65 if code in LIVABLE else .15)
    clean = e.get("clean", 0.)
    return (
        gdp - diverse, diverse, .185 * gdp - project["opex"] - project["capex"] / project["life"], private,
        e.get("health", 0.), e.get("education", 0.), e.get("housing", 0.), equity - livability,
        e.get("habitat", 0.), .55 * clean - .4 * project["energy_load"], e.get("resilience", 0.),
        e.get("water", 0.) + e.get("recycling", 0.) - project["water_load"], e.get("food", 0.),
        e.get("energy", 0.) + .45 * clean - .6 * project["energy_load"],
        research, innovation - research, e.get("transport", 0.),
        project["cells"] if code in HERITAGE else 0., livability, project["cells"] ** .5,
    )


@lru_cache(maxsize=1)
def catalogue_scores():
    from .engine import CATALOGUE
    raw = {code: objective_effects(code, project) for code, project in CATALOGUE.items()}
    # Each dimension has the same possible magnitude before preference weights.
    scales = [max(abs(values[i]) for values in raw.values()) or 1. for i in range(len(KEYS))]
    return {code: tuple(v / scale for v, scale in zip(values, scales)) for code, values in raw.items()}


def score(code, project, current, weights, concentration, assumptions):
    e = project["effects"]
    weighted = sum(value * weight for value, weight in zip(catalogue_scores()[code], weights))
    power = e.get("energy", 0) + e.get("clean", 0) - project["energy_load"]
    water = e.get("water", 0) + e.get("recycling", 0) - project["water_load"]
    if "energy_peak_security" in current:
        from .utilities import calibration, project_firm_capacity

        peak_factor = calibration()["peak_per_annual"]
        storage = e.get("energy", 0) if code == "storage" else 0
        annual_power = power - storage
        firm = project_firm_capacity(e.get("clean", 0), e.get("energy", 0) - storage, storage)
        firm_equivalent = firm / peak_factor - project["energy_load"]
        service = max(0, 105 - current["energy_annual_security"]) * .004 * annual_power
        service += max(0, 105 - current["energy_peak_security"]) * .004 * firm_equivalent
        service += max(0, 105 - current["water_security"]) * .00024 * (water - e.get("recycling", 0))
        service += max(0, 105 - current["recycling_security"]) * .00012 * e.get("recycling", 0)
    else:
        service = max(0, 105 - current["energy_security"]) * .004 * power
        service += max(0, 105 - current["water_security"]) * .00024 * water
    for key in ("housing", "health", "education", "transport"):
        demand = getattr(assumptions, f"{key}_demand", 1)
        coverage = current[key] / (current["population"] * demand)
        service += max(0, 1.08 - coverage) * .14 * e.get(key, 0)
    if project["use"] == "protected" and current["protected_area"] < assumptions.protected_minimum:
        service += .24 * (1 - current["protected_area"] / assumptions.protected_minimum)
    patience = assumptions.long_term - .5
    caution = .5 - assumptions.risk_tolerance
    cost = (project["capex"] + 3 * project["opex"]) ** (.4 + .35 * caution)
    timing = (project["life"] / 25) ** patience / (1 + (.08 - .12 * patience) * project["duration"])
    return (weighted + service) * timing / cost / (1 + .19 * concentration)
