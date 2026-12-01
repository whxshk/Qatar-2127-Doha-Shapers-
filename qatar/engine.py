"""Annual simulation and common feasibility constraints for both ministers."""
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json

import numpy as np

from .config import DATA, START, weights_for
from .economy import effects_at, national, settle
from .events import event_tape
from .geography import footprint, group_sites, load_land

CATALOGUE = json.loads((DATA / "catalogue.json").read_text())
BASE = json.loads((DATA / "baseline.json").read_text())
RESEARCH = json.loads((DATA / "provenance.json").read_text())
MODEL_REVISION = "1.1"


class World:
    def __init__(self, land, config, minister, repetition):
        self.land = land
        self.config = config
        self.minister = minister
        self.repetition = repetition
        self.weights = weights_for(minister, config)
        self.sites = group_sites(land)
        self.coordinates = {(cell.x, cell.y): cell for cell in land.values()}
        self.initial_protected = sum(cell.area for cell in land.values() if cell.use == "protected")
        self.base_uses = Counter()
        for cell in land.values():
            self.base_uses[cell.use] += cell.area
        self.occupancy, self.assets, self.decisions, self.audits = {}, [], [], []
        first_event = dict(year=START, heat=0., heatwave=False, flood=False, recession=False, trade=0., migration=0.,
                           productivity=0., hydrocarbon_price=1., renewables=1., food_price=1., construction=1.)
        self.state = national(dict(population=BASE["population"], productive_base=BASE["nonhydro_gdp"]),
                              first_event, BASE, effects_at([], CATALOGUE, START), config,
                              self.initial_protected, self.initial_protected)
        self.state.update(cash=BASE["reserves"], debt=BASE["debt"], arrears=0., escrow=0., capex=0.,
                          revenue=0., maintenance=0., committed=0., cumulative_capex=0., net_financial_assets=BASE["reserves"]-BASE["debt"],
                          future_maintenance=0., land_area=dict(self.base_uses), building=0, scheduled=0, operating=0)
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

    def plan(self, decision, current, event, budget):
        code = decision.analogue if decision.project == "novel" else decision.project
        if code not in CATALOGUE:
            return None, "Feasibility review requires a recognised catalogue analogue"
        project = CATALOGUE[code]
        duration = project["duration"] + decision.scale - 1
        start = current["year"] + 1 + decision.start_in
        if start + duration > START + self.config.years:
            return None, "Commissioning would occur beyond the experiment horizon"
        cells, reason = footprint(self.land, self.occupancy, decision.cell, project["cells"] * decision.scale,
                                  project, self.coordinates)
        if reason:
            return None, reason
        cost = project["capex"] * decision.scale * event["construction"]
        cost *= 1 + .11 * (decision.project == "novel")
        if cost > budget + 1e-9:
            return None, "Capital exceeds the available development envelope"
        if (current["arrears"] > 0 or current["debt"] > current["gdp"] * .68
                or current["cash"] - cost < current["essential"] * .25 - 1e-9):
            return None, "Fiscal rule protects essential services and the reserve floor"
        e = project["effects"]
        observed = effects_at(self.assets, CATALOGUE, current["year"])
        for year in range(start + duration, start + duration + project["life"]):
            # Maintain minimum service at observed demand and forecast committed supply/loads.
            # Only provisioning that improves a scarce resource may proceed in a shortfall.
            active = effects_at(self.assets, CATALOGUE, year)
            delta_energy = (e.get("energy", 0) + e.get("clean", 0) * event["renewables"]) * .88 - project["energy_load"]
            delta_water = (e.get("water", 0) + e.get("recycling", 0)) * .88 - project["water_load"]
            growth = (1 + max(0., self.config.population_growth)) ** min(6, year - current["year"])
            power = (BASE["energy"] - BASE["clean_energy"] + (BASE["clean_energy"] + active["clean"]) * event["renewables"]
                     + active["energy"] - active["energy_load"] - (current["energy_use"] - observed["energy_load"]) * growth)
            water = (BASE["water"] + BASE["recycling"] + active["water"] + active["recycling"]
                     - active["water_load"] - (current["water_use"] - observed["water_load"]) * growth)
            if delta_energy < 0 and power + delta_energy * decision.scale < 0:
                return None, "Projected firm electricity headroom is insufficient"
            if delta_water < 0 and water + delta_water * decision.scale < 0:
                return None, "Projected water headroom is insufficient"
        annual_service = sum(CATALOGUE[a["project"]]["opex"] * a["scale"]
                             for a in self.assets if a["retires"] > start + duration)
        if annual_service + project["opex"] * decision.scale > max(.3, current["revenue"] * .16):
            return None, "New operating obligations exceed the recurrent spending limit"
        asset = dict(project=code, title=decision.novel_title or project["name"], cells=cells, cost=cost,
                     remaining=cost, scale=decision.scale, start=start, opens=start + duration,
                     duration=duration, retires=start + duration + project["life"])
        return asset, ""

    def apply(self, decision, current, event, budget):
        asset, reason = self.plan(decision, current, event, budget)
        row = dict(year=current["year"], minister=self.minister, repetition=self.repetition + 1,
                   **decision.model_dump(), status="rejected", reason=reason, cost=None, asset_id=None)
        code = decision.analogue if decision.project == "novel" else decision.project
        if code in CATALOGUE:
            row["cost"] = CATALOGUE[code]["capex"] * decision.scale * event["construction"] * (
                1 + .11 * (decision.project == "novel"))
        if asset:
            key = int(hashlib.sha256(f"{asset['project']}:{decision.cell}".encode()).hexdigest()[:8], 16)
            rng = np.random.default_rng(np.random.SeedSequence([self.config.seed, self.repetition, current["year"], key]))
            asset["yield"] = float(rng.uniform(*CATALOGUE[asset["project"]]["capacity_uncertainty"]))
            asset["id"] = len(self.assets) + 1
            self.assets.append(asset)
            self.occupancy.update({cell_id: asset["id"] for cell_id in asset["cells"]})
            current["cash"] -= asset["cost"]
            current["escrow"] += asset["cost"]
            current["committed"] += asset["cost"]
            budget -= asset["cost"]
            row.update(status="approved", reason="Feasibility and commitments accepted", asset_id=asset["id"])
        self.decisions.append(row)
        return max(0., budget)

    def advance(self, event, policy):
        previous = self.state
        year = event["year"]
        capex, escrow = self.progress_assets(year, previous["escrow"])
        land_area = self.spatial_totals(year)
        effects = effects_at(self.assets, CATALOGUE, year)
        current = national(previous, event, BASE, effects, self.config,
                           land_area.get("protected", 0.), self.initial_protected)
        current.update(settle(previous, current, effects["maintenance"], event))
        current.update(escrow=escrow, capex=capex, committed=0.,
                       cumulative_capex=previous["cumulative_capex"] + capex, land_area=land_area)
        budget = min(self.config.budget * min(self.config.frequency, START + self.config.years - year + 1),
                     max(0., current["cash"] - current["essential"] * .25))
        if (year - START - 1) % self.config.frequency == 0:
            for decision in policy.choose(self, current, event, budget):
                budget = self.apply(decision, current, event, budget)
        current.update(
            net_financial_assets=current["cash"] + current["escrow"] - current["debt"] - current["arrears"],
            future_maintenance=sum(CATALOGUE[a["project"]]["opex"] * a["scale"]
                                   * max(0, a["retires"] - max(year + 1, a["opens"])) for a in self.assets),
            building=sum(a["start"] <= year < a["opens"] for a in self.assets),
            scheduled=sum(year < a["start"] for a in self.assets),
            operating=sum(a["opens"] <= year < a["retires"] for a in self.assets))
        self.state = current
        self.history.append(current)


def run_experiment(config, policy, callback=None):
    land = load_land()
    config_json = config.model_dump(mode="json")
    provider = policy.metadata()
    inputs = {file: hashlib.sha256((DATA / file).read_bytes()).hexdigest()
              for file in ("baseline.json", "catalogue.json", "grid.csv.gz", "provenance.json")}
    identity = dict(config=config_json, provider=provider, inputs=inputs, revision=MODEL_REVISION)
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
                                       assets=world.assets, ai_audit=world.audits))
    return result
