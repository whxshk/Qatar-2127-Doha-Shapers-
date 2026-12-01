"""National flows, annual accounts and observed indicators."""
from collections import defaultdict


def clip(value, low=0, high=100):
    return max(low, min(high, value))


def effects_at(assets, catalogue, year):
    effects = defaultdict(float)
    for asset in assets:
        if not asset["opens"] <= year < asset["retires"]:
            continue
        project = catalogue[asset["project"]]
        scale = asset["scale"] * asset["yield"] * (1 - project["depreciation"]) ** (year - asset["opens"])
        for key, value in project["effects"].items():
            effects[key] += value * scale
        effects["energy_load"] += project["energy_load"] * asset["scale"]
        effects["water_load"] += project["water_load"] * asset["scale"]
        effects["maintenance"] += project["opex"] * asset["scale"]
    return effects


def national(previous, event, base, effects, config, protected, initial_protected):
    step = event["year"] - base["year"]
    e = effects
    population = previous["population"]
    if step:
        migration = (config.population_growth - .004 + event["migration"]
                     + (previous["wellbeing"] - 72) * .00015
                     - max(0, 1 - previous["housing"] / population) * .045)
        population *= 1 + clip(.004 + migration, -.04, .045)
    efficiency = max(.70, 1 - step * .0025)
    electric_use = population * 17 * efficiency * (1 + .014 * event["heat"]) + e["energy_load"]
    water_use = population * 247 * efficiency * (1 + .013 * event["heat"]) + e["water_load"]
    clean = (base["clean_energy"] + e["clean"]) * event["renewables"]
    energy = base["energy"] - base["clean_energy"] + clean + e["energy"]
    recycling = base["recycling"] + e["recycling"]
    water = base["water"] + recycling + e["water"]
    resilience = clip(base["resilience"] + e["resilience"] - .12 * event["heat"] - 2.5 * event["flood"])
    if event["flood"]:
        water *= 1 - .055 * (1 - resilience / 100)
    energy_ratio, water_ratio = energy / electric_use, water / water_use
    food_use = population * .74
    domestic_food = (base["food"] + e["food"]) * min(1., water_ratio)
    import_need = max(0., food_use - domestic_food)
    food_security = clip(100 * (min(food_use, domestic_food) + import_need * clip(.9 / event["food_price"], 0, 1)) / food_use)
    housing = base["housing"] + e["housing"]
    health = base["health"] + e["health"]
    education = base["education"] + e["education"]
    transport = base["transport"] + e["transport"]
    innovation = clip(base["innovation"] * .998 ** step + e["innovation"])
    biodiversity = clip(base["biodiversity"] + e["habitat"] + .009 * (protected - initial_protected)
                        - .19 * step - .95 * event["heat"] - 1.1 * event["flood"])
    hydro = base["hydro_gdp"] * (1 - config.transition) ** step * event["hydrocarbon_price"]
    productive_base = previous["productive_base"]
    if step:
        productive_base *= 1 + clip(.012 + .48 * (population / previous["population"] - 1)
                                    + event["trade"] + event["productivity"]
                                    + (innovation - 45) * .00012, -.09, .06)
    nonhydro = (productive_base + e["gdp"]) * min(1., energy_ratio, water_ratio)
    gdp = hydro + nonhydro
    employment = min(population * .66, max(0, population * (.58 + clip(event["trade"], -.08, .04)) + e["jobs"]))
    access = .29 * min(1, housing / population) + .25 * min(1, health / population)
    access += .24 * min(1, education / population) + .22 * min(1, transport / population)
    equity = clip(62 + e["equity"] - 24 * max(0, 1 - housing / population))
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
                resilience=resilience, wellbeing=wellbeing, equity=equity, protected_area=protected)


def settle(previous, current, maintenance, event):
    """Pay senior recurrent obligations, record unpaid balances and protect construction escrow."""
    cash, debt, arrears = (previous[key] for key in ("cash", "debt", "arrears"))
    revenue = .52 * current["hydro_gdp"] + .185 * current["nonhydro_gdp"]
    interest = debt * (.032 + .008 * event["recession"])
    essential = 58 + 27 * current["population"] + 9 * current["food_imports"] * event["food_price"]
    expense = essential + interest + maintenance
    net = revenue - expense
    borrowing = repayment = arrears_paid = unpaid = 0.
    if net < -cash:
        borrowing = min(-cash - net, max(0, .72 * current["gdp"] - debt))
        unpaid = max(0, -(cash + borrowing + net))
    elif net > 0:
        arrears_paid = min(arrears, net)
        repayment = min(debt, .15 * (net - arrears_paid))
    return dict(cash=max(0, cash + net + borrowing + unpaid - repayment - arrears_paid),
                debt=debt + borrowing - repayment, arrears=arrears + unpaid - arrears_paid,
                revenue=revenue, essential=essential, interest=interest, maintenance=maintenance,
                borrowing=borrowing, debt_repaid=repayment, arrears_paid=arrears_paid, unpaid=unpaid,
                operating_balance=net)
