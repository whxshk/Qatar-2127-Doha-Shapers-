"""Paired, reproducible exogenous scenario draws."""
import numpy as np

from .config import START

SEVERITY = {"optimistic": .7, "moderate": 1., "adverse": 1.5}


def event_tape(config, repetition):
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, repetition]))
    severity = SEVERITY[config.scenario]
    a = config.assumptions
    for step in range(1, config.years + 1):
        recession = rng.random() < min(.95, .075 * severity * a.recession_frequency)
        flood = rng.random() < min(.35, (.015 + step * .0011 + a.coastal_stress * step * .001) * severity * a.extreme_weather)
        heat = rng.random() < min(.5, (.04 + step * .0022) * severity * a.extreme_weather)
        yield {
            "year": START + step,
            "coastal_stress": round(a.coastal_stress * step / 100, 5),
            "recession": bool(recession), "flood": bool(flood), "heatwave": bool(heat),
            "hydrocarbon_price": round(float(np.clip(rng.normal(1, .10 * severity), .62, 1.42)), 5),
            "trade": round(float(rng.normal(0, .008 * severity) - .026 * recession * a.recession_severity), 5),
            "migration": round(float(rng.normal(0, .003 * severity) - .006 * recession * a.recession_severity), 5),
            "food_price": round(float(max(.65, rng.normal(1, .10 * severity) + .19 * recession * a.recession_severity) * a.food_price), 5),
            "construction": round(float(max(.75, rng.normal(1, .06 * severity) + .12 * recession * a.recession_severity) * (1 + a.construction_trend) ** step), 5),
            "renewables": round(float(1 + step * .004 * a.renewable_progress / severity), 5),
            "heat": round(float((step * .023 * severity + .7 * heat) * a.temperature), 5),
            "productivity": round(float(rng.normal(.001 / severity, .004 * severity)), 5),
        }
