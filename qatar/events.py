"""Paired, reproducible exogenous scenario draws."""
import numpy as np

from .config import START

SEVERITY = {"optimistic": .7, "moderate": 1., "adverse": 1.5}


def event_tape(config, repetition):
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, repetition]))
    severity = SEVERITY[config.scenario]
    for step in range(1, config.years + 1):
        recession = rng.random() < .075 * severity
        flood = rng.random() < min(.35, (.015 + step * .0011) * severity)
        heat = rng.random() < min(.5, (.04 + step * .0022) * severity)
        yield {
            "year": START + step,
            "recession": bool(recession), "flood": bool(flood), "heatwave": bool(heat),
            "hydrocarbon_price": round(float(np.clip(rng.normal(1, .10 * severity), .62, 1.42)), 5),
            "trade": round(float(rng.normal(0, .008 * severity) - .026 * recession), 5),
            "migration": round(float(rng.normal(0, .003 * severity) - .006 * recession), 5),
            "food_price": round(float(max(.65, rng.normal(1, .10 * severity) + .19 * recession)), 5),
            "construction": round(float(max(.75, rng.normal(1, .06 * severity) + .12 * recession)), 5),
            "renewables": round(float(1 + step * .004 / severity), 5),
            "heat": round(float(step * .023 * severity + .7 * heat), 5),
            "productivity": round(float(rng.normal(.001 / severity, .004 * severity)), 5),
        }
