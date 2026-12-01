"""Compare the expanded assumptions one at a time and record the outcomes."""
import argparse
from collections import Counter
from pathlib import Path

from qatar.config import Config, ROOT
from qatar.engine import run_experiment
from qatar.policy import SandboxPolicy
from qatar.results import csv_bytes
from qatar.story import shortfall_years

CASES = {
    "Moderate baseline": {},
    "Additional annual productivity +1 pp": {"assumptions": {"productivity": .01}},
    "Food import prices ×1.5": {"assumptions": {"food_price": 1.5}},
    "Annual population growth 2%": {"population_growth": .02},
    "Maintenance costs ×1.5": {"assumptions": {"maintenance": 1.5}},
    "Non-hydrocarbon tax share 5%": {"assumptions": {"nonhydro_tax": .05}},
    "Legacy electricity supply ×0.85": {"assumptions": {"energy_supply": .85}},
}


def summarize(result, case):
    for run in result["runs"]:
        final = run["annual"][-1]
        use = Counter(asset["project"] for asset in run["assets"])
        yield dict(case=case, experiment=result["id"], minister=run["minister"], final_gdp=final["gdp"],
                   final_qol=final["wellbeing"], peak_qol=max(row["wellbeing"] for row in run["annual"]),
                   final_biodiversity=final["biodiversity"], final_population=final["population"],
                   power_shortfall_years=shortfall_years(run, "energy_security"),
                   water_shortfall_years=shortfall_years(run, "water_security"),
                   peak_arrears=max(row["arrears"] for row in run["annual"]),
                   arrears_years=sum(row["arrears"] > 0 for row in run["annual"]),
                   cumulative_capex=final["cumulative_capex"], final_maintenance=final["maintenance"],
                   future_maintenance=final["future_maintenance"], retired=len(run["assets"]) - final["operating"],
                   approved=len(run["assets"]), investment_mix=dict(use))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "redesign-audit")
    destination = parser.parse_args().output
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for name, changes in CASES.items():
        config = Config(ministers=("economist",), **changes)
        result = run_experiment(config, SandboxPolicy())
        records.extend(summarize(result, name))
    (destination / "one-at-a-time.csv").write_bytes(csv_bytes(records))
    text = [
        "# Revision 2.0 — controlled sensitivity",
        "",
        "Seven 100-year Economist runs use the moderate scenario and seed 42. Each alternative changes one parameter. The rows report simulated outcomes.",
        "",
        "| Case | Real GDP (QAR bn) | Quality of life | Water shortfall years | Electricity shortfall years | Peak arrears (QAR bn) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in records:
        text.append(f"| {row['case']} | {row['final_gdp']:,.1f} | {row['final_qol']:.1f} | "
                    f"{row['water_shortfall_years']} | {row['power_shortfall_years']} | {row['peak_arrears']:,.1f} |")
    text += ["", "The CSV adds peak wellbeing, final population and biodiversity, maintenance, retirements and project mixes.", ""]
    (destination / "report.md").write_text("\n".join(text))


if __name__ == "__main__":
    main()
