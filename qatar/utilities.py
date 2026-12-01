"""Calibrated annual utility flows and a separate summer adequacy check."""
from functools import lru_cache
import json
from statistics import mean

from .config import DATA

FIT_YEARS = (2019, 2020, 2021)
TEST_YEARS = (2022, 2023)
SOLAR_CAPACITY_FACTOR = .25
SOLAR_PEAK_CREDIT = .15
THERMAL_AVAILABILITY = .98
ELECTRICITY_MWH_PER_RESIDENT = 17
LEGACY_WATER_M3_PER_RESIDENT = 247
ANNUAL_HEADROOM = 1.10
WATER_AVAILABILITY = .93
CUBIC_METRES_PER_IMPERIAL_GALLON = .00454609
STORAGE_EFFECT_GW_PER_TWH_PROXY = .30


@lru_cache(maxsize=1)
def history():
    return json.loads((DATA / "utility_history.json").read_text())["years"]


def fit(rows, years):
    training = [rows[str(year)] for year in years]
    return {
        "energy_per_resident": mean(r["electricity_delivered_gwh"] * 1000 / r["population"] for r in training),
        "potable_per_resident": mean(r["potable_use_mcm"] * 1_000_000 / r["population"] for r in training),
        "peak_per_annual": mean(r["peak_mw"] / r["electricity_delivered_gwh"] for r in training),
    }


@lru_cache(maxsize=1)
def calibration():
    rows = history()
    k = fit(rows, FIT_YEARS + TEST_YEARS)
    last = rows["2023"]
    potable_nameplate = rows["2024"]["contracted_potable_migd"] * CUBIC_METRES_PER_IMPERIAL_GALLON * 365
    return {
        **k,
        "energy_per_resident": ELECTRICITY_MWH_PER_RESIDENT,
        "legacy_energy_twh": last["electricity_delivered_gwh"] / 1000 * ANNUAL_HEADROOM,
        "legacy_potable_mcm": potable_nameplate * WATER_AVAILABILITY * last["potable_use_mcm"] / last["network_input_mcm"],
        "legacy_reuse_mcm": last["reuse_mcm"],
        "legacy_firm_gw": rows["2022"]["installed_mw"] / 1000 * THERMAL_AVAILABILITY,
        "reuse_per_resident": last["reuse_mcm"] * 1_000_000 / last["population"],
    }


def solar_firm(annual_twh):
    return annual_twh * SOLAR_PEAK_CREDIT / (8.76 * SOLAR_CAPACITY_FACTOR)


def demand_efficiency(step):
    return max(.70, 1 - step * .0025)


def demand_levels(population, step, heat, assumptions, energy_rate, potable_rate):
    efficiency = demand_efficiency(step)
    return (
        population * energy_rate * assumptions.energy_demand * efficiency * (1 + .014 * heat),
        population * potable_rate * assumptions.water_demand * efficiency * (1 + .013 * heat),
    )


def peak_demand(annual_energy, heat):
    return annual_energy * calibration()["peak_per_annual"] * (1 + .012 * heat)


def project_firm_capacity(clean, dispatchable, storage):
    return (solar_firm(clean) + dispatchable * calibration()["peak_per_annual"]
            + storage * STORAGE_EFFECT_GW_PER_TWH_PROXY)


def firm_supply(base, assumptions, effects):
    clean = base["clean_energy"] * assumptions.energy_supply + effects.get("clean", 0)
    storage = effects.get("storage_energy", 0)
    return (calibration()["legacy_firm_gw"] * assumptions.energy_supply
            + project_firm_capacity(clean, effects.get("energy", 0) - storage, storage))
