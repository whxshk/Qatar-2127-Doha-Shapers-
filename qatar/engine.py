"""Annual simulation and common feasibility constraints for both ministers."""
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json

import numpy as np

from .config import DATA, START, policy_weights_for
from .economy import effects_at, national, project_effects, settle, utility_supply
from .events import event_tape
from .geography import footprint, group_sites, load_land
from .utilities import demand_efficiency, firm_supply, peak_demand, project_firm_capacity

CATALOGUE = json.loads((DATA / "catalogue.json").read_text())
BASE = json.loads((DATA / "baseline.json").read_text())
RESEARCH = json.loads((DATA / "provenance.json").read_text())
MODEL_REVISION = "2.3"
LEGACY_REVISION = "2.0"
UTILITY_MODELS = {MODEL_REVISION: "adaptive_v2", "2.2": "adaptive", "2.1": "calibrated", LEGACY_REVISION: "legacy"}
MIN_LEAD = min(project["duration"] + 1 for project in CATALOGUE.values())
SERVICE_FORECAST_YEARS = 6
RECOVERY_LOAD_LIMIT = .01
UTILITY_BLOCKS = {
    "Projected summer peak electricity headroom is insufficient",
    "Projected annual electricity headroom is insufficient",
    "Projected water headroom is insufficient",
}


def supports_utility_recovery(margins, loads, impacts):
    """Allow small cross-utility loads only when the total relative shortage falls."""
    changes = [impact / max(1e-9, load) for impact, load in zip(impacts, loads)]
    before = sum(max(0., -margin) / max(1e-9, load) for margin, load in zip(margins, loads))
    after = sum(max(0., -margin - impact) / max(1e-9, load)
                for margin, load, impact in zip(margins, loads, impacts))
    return min(changes) >= -RECOVERY_LOAD_LIMIT and after < before - 1e-9


def replay_settings(settings, revision):
    """Restore the equations recorded in a versioned experiment."""
    if revision in UTILITY_MODELS:
        return {**settings, "utility_model": UTILITY_MODELS[revision]}
    return settings


class World:
    def __init__(self, land, config, minister, repetition):
        self.land = land
        self.config = config
        self.calibrated = config.utility_model != "legacy"
        self.adaptive = config.utility_model in ("adaptive", "adaptive_v2")
        self.screened = Counter()
        self.minister = minister
        self.repetition = repetition
        self.weights = policy_weights_for(minister, config)
        self.assumptions = config.assumptions
        self.sites = group_sites(land)
        self.coordinates = {(cell.x, cell.y): cell for cell in land.values()}
        self.farm_limit = int(sum(map(len, self.sites.values())) * self.assumptions.agriculture_land)
        self.initial_protected = sum(cell.area for cell in land.values() if cell.use == "protected")
        self.base_uses = Counter()
        for cell in land.values():
            self.base_uses[cell.use] += cell.area
        self.occupancy, self.assets, self.decisions, self.audits = {}, [], [], []
        self.effect_forecast = {}
        first_event = dict(year=START, heat=0., heatwave=False, flood=False, recession=False, trade=0., migration=0.,
                           productivity=0., hydrocarbon_price=1., renewables=1., food_price=1., construction=1.)
        self.state = national(dict(population=BASE["population"], productive_base=BASE["nonhydro_gdp"]),
                              first_event, BASE, effects_at([], CATALOGUE, START), config,
                              self.initial_protected, self.initial_protected)
        self.state.update(cash=BASE["reserves"], debt=BASE["debt"], arrears=0., escrow=0., capex=0.,
                          revenue=0., maintenance=0., committed=0., cumulative_capex=0., net_financial_assets=BASE["reserves"]-BASE["debt"],
                          future_maintenance=0., land_area=dict(self.base_uses), building=0, scheduled=0, operating=0, debt_share=100 * BASE["debt"] / self.state["gdp"],
                          decision_status="Starting conditions", shock_recession=False, shock_flood=False, shock_heatwave=False)
        self.history = [deepcopy(self.state)]

    def progress_assets(self, year, escrow):
        capex = 0.
        for asset in self.assets:
            if asset["retires"] == year:
                for cell in asset["cells"]:
                    del self.occupancy[cell]
            if asset["start"] <= year < asset["opens"]:
                payment = asset["remaining"] if year == asset["opens"] - 1 else asset["cost"] / asset["duration"]
                asset["remaining"] -= payment
                capex += payment
        return capex, max(0., escrow - capex)

    def spatial_totals(self, year):
        uses = self.base_uses.copy()
        for asset in self.assets:
            if asset["opens"] <= year < asset["retires"]:
                for cell_id in asset["cells"]:
                    cell = self.land[cell_id]
                    uses[cell.use] -= cell.area
                    uses[CATALOGUE[asset["project"]]["use"]] += cell.area
        return dict(uses)

    def projected_effects(self, year):
        if year not in self.effect_forecast:
            self.effect_forecast[year] = effects_at(self.assets, CATALOGUE, year, self.assumptions, calibrated=self.calibrated)
        return self.effect_forecast[year]

    def plan(self, decision, current, event, budget):
        a = self.assumptions
        code = decision.analogue if decision.project == "novel" else decision.project
        if code not in CATALOGUE:
            return None, "Feasibility review requires a recognised catalogue analogue"
        project = CATALOGUE[code]
        if decision.scale > a.max_scale:
            return None, "Proposed scale exceeds the development-intensity limit"
        duration = project["duration"] + decision.scale - 1
        lifespan = max(1, round(project["life"] * a.asset_life))
        opex = project["opex"] * decision.scale * a.maintenance
        start = current["year"] + 1 + decision.start_in
        if start + duration > START + self.config.years:
            return None, "Commissioning would occur beyond the experiment horizon"
        cells, reason = footprint(self.land, self.occupancy, decision.cell, project["cells"] * decision.scale,
                                  project, self.coordinates, exposure=event.get("coastal_stress", 0.),
                                  coastal_limit=a.coastal_limit)
        if reason:
            return None, reason
        if project["use"] == "agriculture":
            existing = sum(len(asset["cells"]) for asset in self.assets if asset["retires"] > current["year"]
                           and CATALOGUE[asset["project"]]["use"] == "agriculture")
            if existing + len(cells) > self.farm_limit:
                return None, "Agricultural development exceeds the configured land allowance"
        cost = project["capex"] * decision.scale * event["construction"] * a.land_cost
        cost *= 1 + .11 * (decision.project == "novel")
        if cost > budget + 1e-9:
            return None, "Capital exceeds the available development envelope"
        if (current["arrears"] > 0 or current["debt"] > current["gdp"] * max(0, a.debt_limit - .04)
                or current["cash"] - cost < current["essential"] * a.reserve_floor - 1e-9):
            return None, "Fiscal rule protects essential services and the reserve floor"
        e = project_effects(project, code, a)
        if current["wellbeing"] < a.welfare_floor and not any(
            e.get(key, 0) > 0 for key in ("health", "housing", "education", "equity", "food", "water",
                                         "recycling", "transport", "resilience", "energy", "clean")
        ):
            return None, "The welfare threshold prioritises projects that directly improve essential services"
        storage = e.get("energy", 0) if self.calibrated and code == "storage" else 0
        dispatchable = e.get("energy", 0) - storage
        delta_energy = (dispatchable + e.get("clean", 0) * event["renewables"]) * .88 - project["energy_load"]
        delta_water = (e.get("water", 0) + (0 if self.calibrated else e.get("recycling", 0))) * .88 - project["water_load"]
        if self.calibrated:
            delta_firm = (.88 * project_firm_capacity(e.get("clean", 0), dispatchable, storage)
                          - peak_demand(project["energy_load"], event["heat"]))
        if current["clean_share"] / 100 < a.clean_floor and delta_energy < 0:
            return None, "Clean electricity share is below the threshold for additional firm demand"
        observed = self.projected_effects(current["year"])
        opens = start + duration
        service_years = min(SERVICE_FORECAST_YEARS, lifespan) if self.adaptive else lifespan
        service_recovery = False
        for year in range(opens, opens + service_years):
            # Maintain minimum service at observed demand and forecast committed supply/loads.
            # Only provisioning that improves a scarce resource may proceed in a shortfall.
            active = self.projected_effects(year)
            _, supply, _, water_supply = utility_supply(BASE, event, active, a, calibrated=self.calibrated)
            forecast_years = min(SERVICE_FORECAST_YEARS, year - current["year"])
            growth = (1 + max(0., self.config.population_growth + a.migration)) ** forecast_years
            if self.calibrated:
                step = current["year"] - START
                growth *= demand_efficiency(step + forecast_years) / demand_efficiency(step)
            projected_demand = active["energy_load"] + (current["energy_use"] - observed["energy_load"]) * growth
            power = supply - projected_demand
            base_water_demand = (current["water_use"] - observed["water_load"]) * growth
            water = water_supply - active["water_load"] - base_water_demand
            block = ""
            if self.calibrated and delta_firm < 0:
                peak_margin = firm_supply(BASE, a, active) - peak_demand(projected_demand, event["heat"])
                if peak_margin + delta_firm * decision.scale < 0:
                    block = "Projected summer peak electricity headroom is insufficient"
            if not block and delta_energy < 0 and power + delta_energy * decision.scale < 0:
                block = ("Projected annual electricity headroom is insufficient" if self.calibrated
                         else "Projected firm electricity headroom is insufficient")
            if not block and delta_water < 0 and water + delta_water * decision.scale < 0:
                block = "Projected water headroom is insufficient"
            if block:
                if not self.adaptive:
                    return None, block
                peak = peak_demand(projected_demand, event["heat"])
                peak_margin = firm_supply(BASE, a, active) - peak
                projected_water = active["water_load"] + base_water_demand
                impacts = tuple(delta * decision.scale for delta in (delta_energy, delta_firm, delta_water))
                if not supports_utility_recovery((power, peak_margin, water), (projected_demand, peak, projected_water), impacts):
                    return None, block
                service_recovery = True
        annual_service = sum(asset["opex"] for asset in self.assets if asset["retires"] > start + duration)
        if annual_service + opex > max(.3, current["revenue"] * .16):
            return None, "New operating obligations exceed the recurrent spending limit"
        asset = dict(project=code, title=decision.novel_title or project["name"], cells=cells, cost=cost,
                     remaining=cost, scale=decision.scale, start=start, opens=start + duration,
                     duration=duration, retires=start + duration + lifespan, opex=opex, effects=e)
        if service_recovery:
            asset["service_recovery"] = True
        return asset, ""

    def apply(self, decision, current, event, budget):
        asset, reason = self.plan(decision, current, event, budget)
        row = dict(year=current["year"], minister=self.minister, repetition=self.repetition + 1,
                   **decision.model_dump(), status="rejected", reason=reason, cost=None, asset_id=None)
        code = decision.analogue if decision.project == "novel" else decision.project
        if code in CATALOGUE:
            row["cost"] = CATALOGUE[code]["capex"] * decision.scale * event["construction"] * self.assumptions.land_cost * (
                1 + .11 * (decision.project == "novel"))
        if asset:
            key = int(hashlib.sha256(f"{asset['project']}:{decision.cell}".encode()).hexdigest()[:8], 16)
            rng = np.random.default_rng(np.random.SeedSequence([self.config.seed, self.repetition, current["year"], key]))
            asset["yield"] = float(rng.uniform(*CATALOGUE[asset["project"]]["capacity_uncertainty"]))
            asset["id"] = len(self.assets) + 1
            self.assets.append(asset)
            self.effect_forecast.clear()
            self.occupancy.update({cell_id: asset["id"] for cell_id in asset["cells"]})
            current["cash"] -= asset["cost"]
            current["escrow"] += asset["cost"]
            current["committed"] += asset["cost"]
            budget -= asset["cost"]
            approval = ("Reduces the projected utility shortfall with a small additional load"
                        if asset.get("service_recovery") else "Feasibility and commitments accepted")
            row.update(status="approved", reason=approval, asset_id=asset["id"])
        self.decisions.append(row)
        return max(0., budget)

    def advance(self, event, policy):
        a = self.assumptions
        previous = self.state
        year = event["year"]
        capex, escrow = self.progress_assets(year, previous["escrow"])
        land_area = self.spatial_totals(year)
        effects = effects_at(self.assets, CATALOGUE, year, a, calibrated=self.calibrated)
        current = national(previous, event, BASE, effects, self.config,
                           land_area.get("protected", 0.), self.initial_protected)
        current.update(settle(previous, current, effects["maintenance"], event, a))
        current.update(escrow=escrow, capex=capex, committed=0.,
                       cumulative_capex=previous["cumulative_capex"] + capex, land_area=land_area)
        budget = min(self.config.budget * min(self.config.frequency, START + self.config.years - year + 1),
                     max(0., current["cash"] - current["essential"] * a.reserve_floor))
        decision_status = "No decision scheduled"
        self.screened.clear()
        if (year - START - 1) % self.config.frequency == 0:
            if year + MIN_LEAD > START + self.config.years:
                decision_status = "Too late to complete a new project before the final year."
            else:
                before = len(self.decisions)
                for decision in policy.choose(self, current, event, budget):
                    budget = self.apply(decision, current, event, budget)
                if len(self.decisions) > before:
                    decision_status = "Proposals assessed"
                elif self.screened:
                    decision_status = "No candidates passed planning checks"
                else:
                    decision_status = "No proposals submitted"
        if self.screened:
            current["screened"] = dict(self.screened)
        current.update(
            decision_status=decision_status, debt_share=100 * current["debt"] / current["gdp"],
            shock_recession=event["recession"], shock_flood=event["flood"], shock_heatwave=event["heatwave"],
            net_financial_assets=current["cash"] + current["escrow"] - current["debt"] - current["arrears"],
            future_maintenance=sum(a["opex"]
                                   * max(0, a["retires"] - max(year + 1, a["opens"])) for a in self.assets),
            building=sum(a["start"] <= year < a["opens"] for a in self.assets),
            scheduled=sum(year < a["start"] for a in self.assets),
            operating=sum(a["opens"] <= year < a["retires"] for a in self.assets))
        self.state = current
        self.effect_forecast.clear()
        self.history.append(current)


def run_experiment(config, policy, callback=None):
    land = load_land()
    config_json = config.model_dump(mode="json")
    provider = policy.metadata()
    files = ["baseline.json", "catalogue.json", "grid.csv.gz", "provenance.json"]
    revision = next(revision for revision, model in UTILITY_MODELS.items() if model == config.utility_model)
    if config.utility_model != "legacy":
        files.append("utility_history.json")
    else:
        config_json.pop("utility_model")
    inputs = {file: hashlib.sha256((DATA / file).read_bytes()).hexdigest() for file in files}
    identity = dict(config=config_json, provider=provider, inputs=inputs, revision=revision)
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    if config.mode == "ai":
        from uuid import uuid4
        fingerprint += "-" + uuid4().hex[:8]
    result = dict(id=fingerprint, **identity, geography=[asdict(cell) for cell in land.values()], runs=[])
    for repeat in range(config.repeats):
        tape = list(event_tape(config, repeat))
        for minister in config.ministers:
            world = World(land, config, minister, repeat)
            for event in tape:
                first = len(world.decisions)
                world.advance(event, policy)
                if callback:
                    callback(minister, repeat, world.state, world.decisions[first:])
            result["runs"].append(dict(minister=minister, repetition=repeat + 1, weights=world.weights,
                                       events=tape, annual=world.history, decisions=world.decisions,
                                       assets=world.assets, ai_audit=world.audits,
                                       minister_name=config.minister_name if minister == "custom" else None))
    return result
