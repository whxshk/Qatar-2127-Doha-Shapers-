"""Scenario parameters with shared validation, controls and documentation metadata."""
from dataclasses import dataclass

from pydantic import ConfigDict, create_model, Field


@dataclass(frozen=True)
class Control:
    key: str
    label: str
    default: float
    low: float
    high: float
    step: float
    help: str
    percent: bool = False

    def field(self):
        return Field(self.default, ge=self.low, le=self.high, description=self.help)


def pct(key, label, initial, low, high, step, help):
    return Control(key, label, initial / 100, low / 100, high / 100, step, help, True)


def factor(key, label, initial, low, high, step, help):
    return Control(key, label, initial, low, high, step, help)


CONTROLS = {
    "Economy & public finances": (
        pct("hydro_tax", "Hydrocarbon revenue capture", 52, 0, 75, 1, "Share of hydrocarbon output collected as public revenue."),
        pct("nonhydro_tax", "Other public revenue capture", 18.5, 0, 45, .5, "Share of other output collected as public revenue."),
        pct("productivity", "Additional annual productivity growth", 0, -2, 3, .1, "Added to non-hydrocarbon growth each year."),
        pct("nonhydro_growth", "Underlying annual non-hydrocarbon growth", 1.2, -1, 4, .1, "Trend growth before population, productivity, trade and innovation."),
        pct("investment_return", "Annual real reserve return", 0, -5, 6, .25, "Yield or loss on opening uncommitted reserves, credited separately from taxes."),
        pct("debt_limit", "New borrowing limit as share of GDP", 72, 15, 95, 1, "Ceiling for newly issued debt. Existing debt can exceed it."),
        pct("reserve_floor", "Essential spending held in reserve", 25, 5, 100, 5, "Share of annual essential expenses protected when committing capital."),
        pct("construction_trend", "Annual real construction cost change", 0, -2, 3, .1, "Compounds the real cost of new commitments after 2026."),
        factor("recession_frequency", "Recession frequency (× scenario)", 1, 0, 3, .1, "Multiplies the chance of recession in the selected global scenario."),
        factor("recession_severity", "Recession severity (× scenario)", 1, 0, 3, .1, "Scales recession shocks to trade, migration, food costs, construction and debt interest."),
    ),
    "Population & society": (
        pct("migration", "Additional annual net migration", 0, -2, 2, .1, "Adds to the population transition before the annual growth bounds."),
        pct("participation", "Baseline employment share", 58, 35, 75, 1, "Share of residents employed before trade and project effects."),
        factor("housing_demand", "Housing demand per resident (× baseline)", 1, .7, 1.5, .05, "Scales required housing capacity and associated migration feedback."),
        factor("health_demand", "Healthcare demand per resident (× baseline)", 1, .7, 1.5, .05, "Scales required healthcare capacity in the access indicator."),
        factor("education_demand", "Education demand per resident (× baseline)", 1, .7, 1.5, .05, "Scales required education capacity in the access indicator."),
        factor("welfare_floor", "Quality-of-life protection threshold (/100)", 0, 0, 95, 5, "Below this score, approvals must directly improve services, resources or resilience."),
    ),
    "Climate & nature": (
        factor("temperature", "Warming rate (× scenario)", 1, 0, 3, .1, "Scales the long-run warming trend and heatwave temperature increment."),
        factor("coastal_stress", "Additional century-end coastal stress", 0, 0, .5, .025, "Dimensionless exposure increase, applied gradually to flooding and siting. No sea-level model in metres."),
        factor("extreme_weather", "Extreme weather frequency (× scenario)", 1, 0, 3, .1, "Scales the probability of heatwaves and coastal floods."),
        factor("restoration", "Restoration effectiveness (× catalogue)", 1, .3, 2, .1, "Scales positive conservation effects from investments expanding protected land."),
        factor("protected_minimum", "Protected land goal (km²)", 0, 0, 650, 25, "Adds a conservation priority while current protected land falls below this goal."),
        pct("clean_floor", "Minimum clean electricity share for new loads", 0, 0, 95, 5, "Below the target, reject projects that increase net firm electricity demand."),
        factor("coastal_limit", "Maximum permitted site exposure", 1, .05, 1, .05, "Additional ceiling on the model's dimensionless exposure score."),
    ),
    "Energy, water & food": (
        factor("renewable_progress", "Renewable innovation (× scenario)", 1, 0, 3, .1, "Scales technology-driven annual improvement in renewable electricity output."),
        factor("energy_supply", "Legacy electricity supply (× baseline)", 1, .6, 1.5, .05, "Scales starting conventional and clean electricity capacity."),
        factor("energy_demand", "Electricity demand (× baseline)", 1, .6, 1.5, .05, "Scales underlying annual electricity demand per resident."),
        factor("storage", "Grid storage effectiveness (× catalogue)", 1, .3, 2, .1, "Scales the firm supply effect of grid storage projects."),
        factor("desalination", "Desalination effectiveness (× catalogue)", 1, .5, 1.7, .05, "Scales water output from efficient desalination projects."),
        factor("recycling", "Water recycling capacity (× baseline)", 1, .5, 1.7, .05, "Scales existing and project-based recycled water output."),
        factor("water_demand", "Water demand (× baseline)", 1, .6, 1.5, .05, "Scales underlying annual water demand per resident."),
        factor("farming", "Domestic food productivity (× baseline)", 1, .5, 1.7, .05, "Scales domestic food output, including modeled project production."),
        factor("food_price", "Food import prices (× scenario)", 1, .5, 3, .1, "Scales annual food import cost and affects affordable imports."),
    ),
    "Land & infrastructure": (
        factor("housing_density", "Residents served per housing project (× catalogue)", 1, .5, 2, .1, "Housing service capacity proxy. The land grid keeps its original resolution."),
        factor("max_scale", "Maximum size of an investment", 3, 1, 3, 1, "Largest allowed project scale. Each scale multiplies the modeled footprint and capital cost."),
        factor("asset_life", "New infrastructure lifespan (× catalogue)", 1, .5, 1.5, .05, "Changes the time until retirement and the maintenance term of new assets."),
        factor("maintenance", "Annual maintenance cost (× catalogue)", 1, .3, 2, .1, "Scales expenses and remaining liabilities for new commissioned projects."),
        factor("transport", "Mobility capacity (× catalogue)", 1, .5, 2, .1, "Scales additional transport access provided by projects."),
        factor("land_cost", "Development cost (× catalogue)", 1, .5, 2, .1, "Scales upfront project capital costs before annual construction conditions."),
        pct("agriculture_land", "Agriculture share of eligible development land", 100, 0, 100, 5, "Ceiling on farmland cells as a share of all screened sites, across active and committed projects."),
    ),
    "Investment strategy": (
        pct("risk_tolerance", "Investment risk tolerance", 50, 0, 100, 5, "Higher tolerance favours larger projects and eases the upfront-cost penalty."),
        pct("long_term", "Long-term investment orientation", 50, 0, 100, 5, "Higher values put more weight on project life relative to near-term delivery."),
    ),
}
PARAMETERS = {control.key: control for controls in CONTROLS.values() for control in controls}
Assumptions = create_model(
    "Assumptions",
    __config__=ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False),
    **{key: (int if key == "max_scale" else float, control.field()) for key, control in PARAMETERS.items()},
)
