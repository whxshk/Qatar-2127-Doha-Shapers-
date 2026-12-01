"""National flows, annual accounts and observed indicators."""
from collections import defaultdict

from .utilities import (ELECTRICITY_MWH_PER_RESIDENT, LEGACY_WATER_M3_PER_RESIDENT, calibration,
                        demand_levels, firm_supply, peak_demand)


def clip(value, low=0, high=100):
    return max(low, min(high, value))


def diminishing_gain(contribution, room):
    """Convert positive model contributions to index points with diminishing returns."""
    gain = max(0., contribution)
    return room * (gain / (room + gain)) if room > 0 else 0.


def project_effects(project, code, assumptions):
    effects = project["effects"].copy()
    if assumptions is not None:
        for key, factor in (("recycling", assumptions.recycling), ("housing", assumptions.housing_density),
                            ("transport", assumptions.transport)):
            if key in effects:
                effects[key] *= factor
        if code == "desal":
            effects["water"] *= assumptions.desalination
        if code == "storage":
            effects["energy"] *= assumptions.storage
        if project["use"] == "protected" and effects.get("habitat", 0) > 0:
            effects["habitat"] *= assumptions.restoration
    return effects


def utility_supply(base, event, effects, assumptions, *, calibrated=False):
    clean = (base["clean_energy"] * assumptions.energy_supply + effects.get("clean", 0)) * event["renewables"]
    energy = (base["energy"] - base["clean_energy"]) * assumptions.energy_supply + clean + effects.get("energy", 0)
    recycling = base["recycling"] * assumptions.recycling + effects.get("recycling", 0)
    if calibrated:
        k = calibration()
        energy += (k["legacy_energy_twh"] - base["energy"]) * assumptions.energy_supply - effects.get("storage_energy", 0)
        recycling += (k["legacy_reuse_mcm"] - base["recycling"]) * assumptions.recycling
        return clean, energy, recycling, k["legacy_potable_mcm"] + effects.get("water", 0)
    return clean, energy, recycling, base["water"] + recycling + effects.get("water", 0)


def effects_at(assets, catalogue, year, assumptions=None, *, calibrated=False):
    effects = defaultdict(float)
    for asset in assets:
        if not asset["opens"] <= year < asset["retires"]:
            continue
        project = catalogue[asset["project"]]
        scale = asset["scale"] * asset["yield"] * (1 - project["depreciation"]) ** (year - asset["opens"])
        effects_for_asset = asset.get("effects")
        if effects_for_asset is None:
            effects_for_asset = project_effects(project, asset["project"], assumptions)
        for key, value in effects_for_asset.items():
            effects[key] += value * scale
        effects["habitat_gain"] += max(0., effects_for_asset.get("habitat", 0.)) * scale
        if calibrated and asset["project"] == "storage":
            effects["storage_energy"] += effects_for_asset["energy"] * scale
        effects["energy_load"] += project["energy_load"] * asset["scale"]
        effects["water_load"] += project["water_load"] * asset["scale"]
        effects["maintenance"] += asset.get("opex", project["opex"] * asset["scale"])
        if asset["project"] in {"museum", "culture"}:
            effects["cultural_capacity"] += project["cells"] * scale
    return effects


def national(previous, event, base, effects, config, protected, initial_protected):
    step = event["year"] - base["year"]
    e = effects
    a = config.assumptions
    population = previous["population"]
    if step:
        migration = (config.population_growth - .004 + event["migration"] + a.migration
                     + (previous["wellbeing"] - 72) * .00015
                     - max(0, 1 - previous["housing"] / (population * a.housing_demand)) * .045)
        population *= 1 + clip(.004 + migration, -.04, .045)
    calibrated = config.utility_model != "legacy"
    k = calibration() if calibrated else None
    electric_base, water_base = demand_levels(population, step, event["heat"], a,
                                              k["energy_per_resident"] if k else ELECTRICITY_MWH_PER_RESIDENT,
                                              k["potable_per_resident"] if k else LEGACY_WATER_M3_PER_RESIDENT)
    electric_use, water_use = electric_base + e["energy_load"], water_base + e["water_load"]
    clean, energy, recycling, water = utility_supply(base, event, effects, a, calibrated=calibrated)
    resilience = clip(base["resilience"] + e["resilience"] - .12 * event["heat"] - 2.5 * event["flood"])
    if event["flood"]:
        water *= 1 - (.055 + .2 * event.get("coastal_stress", 0.)) * (1 - resilience / 100)
    energy_ratio, water_ratio = energy / electric_use, water / water_use
    utility_detail = {}
    farm_water_coverage = water_ratio
    if calibrated:
        peak = peak_demand(electric_use, event["heat"])
        firm = firm_supply(base, a, effects)
        reuse_demand = k["reuse_per_resident"] * population
        reuse_ratio = recycling / reuse_demand
        utility_detail = dict(energy_annual_security=energy_ratio * 100, energy_peak_security=100 * firm / peak,
                              electric_peak_gw=peak, electric_firm_gw=firm,
                              recycling_use=reuse_demand, recycling_security=reuse_ratio * 100)
        energy_ratio = min(energy_ratio, firm / peak)
        # Reclaimed water can support the agricultural proxy without becoming potable supply.
        farm_water_coverage = max(water_ratio, reuse_ratio)
    food_use = population * .74
    domestic_food = (base["food"] + e["food"]) * a.farming * min(1., farm_water_coverage)
    import_need = max(0., food_use - domestic_food)
    food_security = clip(100 * (min(food_use, domestic_food) + import_need * clip(.9 / event["food_price"], 0, 1)) / food_use)
    housing = base["housing"] + e["housing"]
    health = base["health"] + e["health"]
    education = base["education"] + e["education"]
    transport = base["transport"] + e["transport"]
    inherited_innovation = base["innovation"] * .998 ** step
    if config.utility_model == "adaptive_v2":
        innovation = clip(inherited_innovation + diminishing_gain(e["innovation"], 100 - inherited_innovation)
                          + min(0., e["innovation"]))
        protection = .009 * (protected - initial_protected)
        restoration = e["habitat_gain"] + max(0., protection)
        damage = e["habitat"] - e["habitat_gain"] + min(0., protection)
        biodiversity = clip(base["biodiversity"] + diminishing_gain(restoration, 100 - base["biodiversity"])
                            + damage - .19 * step - .95 * event["heat"] - 1.1 * event["flood"])
    else:
        innovation = clip(inherited_innovation + e["innovation"])
        biodiversity = clip(base["biodiversity"] + e["habitat"] + .009 * (protected - initial_protected)
                            - .19 * step - .95 * event["heat"] - 1.1 * event["flood"])
    hydro = base["hydro_gdp"] * (1 - config.transition) ** step * event["hydrocarbon_price"]
    productive_base = previous["productive_base"]
    if step:
        productive_base *= 1 + clip(a.nonhydro_growth + a.productivity + .48 * (population / previous["population"] - 1)
                                    + event["trade"] + event["productivity"]
                                    + (innovation - 45) * .00012, -.09, .06)
    nonhydro = (productive_base + e["gdp"]) * min(1., energy_ratio, water_ratio)
    gdp = hydro + nonhydro
    employment = min(population * min(.95, a.participation + .08), max(0, population * (a.participation + clip(event["trade"], -.08, .04)) + e["jobs"]))
    access = .29 * min(1, housing / (population * a.housing_demand)) + .25 * min(1, health / (population * a.health_demand))
    access += .24 * min(1, education / (population * a.education_demand)) + .22 * min(1, transport / population)
    equity = clip(62 + e["equity"] - 24 * max(0, 1 - housing / (population * a.housing_demand)))
    wellbeing = clip(43 * access + .12 * min(100, energy_ratio * 100) + .12 * min(100, water_ratio * 100)
                     + .12 * food_security + .14 * equity + .07 * resilience)
    return dict(year=event["year"], population=population, employment=employment, gdp=gdp,
                hydro_gdp=hydro, nonhydro_gdp=nonhydro, productive_base=productive_base,
                gdp_per_capita=gdp / population, diversification=100 * nonhydro / gdp,
                energy=energy, energy_use=electric_use, clean_share=100 * clean / energy,
                energy_security=energy_ratio * 100, water=water, water_use=water_use, recycling=recycling,
                water_security=water_ratio * 100, food=domestic_food, food_imports=import_need,
                food_security=food_security, housing=housing, health=health, education=education,
                transport=transport, innovation=innovation, biodiversity=biodiversity,
                resilience=resilience, wellbeing=wellbeing, equity=equity, protected_area=protected,
                access=access * 100, debt_share=0., cultural_capacity=e["cultural_capacity"],
                electricity_emissions=.4 * min(max(0., electric_use - clean), max(0., energy - clean)), **utility_detail)


def settle(previous, current, maintenance, event, assumptions):
    """Pay senior recurrent obligations, record unpaid balances and protect construction escrow."""
    cash, debt, arrears = (previous[key] for key in ("cash", "debt", "arrears"))
    revenue = assumptions.hydro_tax * current["hydro_gdp"] + assumptions.nonhydro_tax * current["nonhydro_gdp"]
    reserve_return = cash * assumptions.investment_return
    interest = debt * (.032 + .008 * event["recession"] * assumptions.recession_severity)
    essential = 58 + 27 * current["population"] + 9 * current["food_imports"] * event["food_price"]
    expense = essential + interest + maintenance
    net = revenue + reserve_return - expense
    borrowing = repayment = arrears_paid = unpaid = 0.
    if net < -cash:
        borrowing = min(-cash - net, max(0, assumptions.debt_limit * current["gdp"] - debt))
        unpaid = max(0, -(cash + borrowing + net))
    elif net > 0:
        arrears_paid = min(arrears, net)
        repayment = min(debt, .15 * (net - arrears_paid))
    return dict(cash=max(0, cash + net + borrowing + unpaid - repayment - arrears_paid),
                debt=debt + borrowing - repayment, arrears=arrears + unpaid - arrears_paid,
                revenue=revenue, reserve_return=reserve_return, essential=essential, interest=interest, maintenance=maintenance,
                borrowing=borrowing, debt_repaid=repayment, arrears_paid=arrears_paid, unpaid=unpaid,
                operating_balance=net)
