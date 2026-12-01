"""Run paired sensitivity cases and summarize seed- and assumption-driven variation."""
import argparse
import gzip
from pathlib import Path
from statistics import mean

from qatar.config import Config, ROOT
from qatar.engine import MODEL_REVISION, run_experiment
from qatar.policy import SandboxPolicy
from qatar.results import comparisons, csv_bytes, decision_rows, flatten_rows, model_json

CASES = {
    "moderate": {},
    "optimistic": {"scenario": "optimistic"},
    "adverse": {"scenario": "adverse"},
    "rapid_transition": {"transition": .035},
    "higher_population_growth": {"population_growth": .02},
    "lower_capital_envelope": {"budget": 14.},
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "sensitivity")
    args = parser.parse_args()
    destination = args.output
    destination.mkdir(parents=True, exist_ok=True)
    rows, details, stamps, series, proposals, events = [], [], {}, [], [], []
    for case, changes in CASES.items():
        config = Config(repeats=2, **changes)
        result = run_experiment(config, SandboxPolicy())
        stamps[case] = config.model_dump(mode="json")
        stamps["inputs"] = result["inputs"]
        series.extend(dict(case=case, experiment=result["id"], **row) for row in flatten_rows(result))
        for row, run in zip(comparisons(result), result["runs"]):
            proposals.extend(dict(case=case, experiment=result["id"], **decision)
                             for decision in decision_rows(run))
            if run["minister"] == config.ministers[0]:
                events.extend(dict(case=case, repetition=run["repetition"], **event) for event in run["events"])
            rows.append(dict(case=case, experiment=result["id"], **row))
            annual = run["annual"][1:]
            details.append(dict(case=case, minister=run["minister"], repetition=run["repetition"],
                                energy_shortfall_years=sum(x["energy_security"] < 100 for x in annual),
                                water_shortfall_years=sum(x["water_security"] < 100 for x in annual),
                                biodiversity_floor_years=sum(x["biodiversity"] <= 0 for x in annual),
                                biodiversity_ceiling_years=sum(x["biodiversity"] >= 100 for x in annual),
                                innovation_ceiling_years=sum(x["innovation"] >= 100 for x in annual),
                                any_arrears_years=sum(x["arrears"] > 0 for x in annual),
                                final_reserve_gdp_ratio=annual[-1]["cash"] / annual[-1]["gdp"]))
        print(f"{case}: {len(result['runs'])} completed runs", flush=True)
    report = [
        "# Qatar 2126 — Sensitivity results", "",
        "Six 100-year cases used seed 42 and two paired event repetitions per case. "
        "Each ran all four primary ministers with the rule-based policy. Values below are means across the eight "
        "minister-by-repetition outcomes in each case. Only one input group differs from moderate in each case.",
        "", "| Case | GDP QAR bn | Population (m) | Wellbeing | Biodiversity | Capex QAR bn |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for case in CASES:
        selected = [row for row in rows if row["case"] == case]
        values = [f"{mean(row[key] for row in selected):,.1f}" for key in
                  ("gdp", "population", "wellbeing", "biodiversity", "cumulative_capex")]
        report.append(f"| {case.replace('_', ' ').title()} | {' | '.join(values)} |")
    reserve = max(details, key=lambda row: row["final_reserve_gdp_ratio"])
    bio = max(details, key=lambda row: row["biodiversity_ceiling_years"])
    short = max(details, key=lambda row: row["water_shortfall_years"])
    power = max(details, key=lambda row: row["energy_shortfall_years"])
    arrears = max(details, key=lambda row: row["any_arrears_years"])
    describe = lambda row: f"{row['case'].replace('_', ' ')}, {row['minister'].title()}, repetition {row['repetition']}"
    report += ["", "## Model stress points", "",
               f"- Final uncommitted reserves reached **{reserve['final_reserve_gdp_ratio']:.1f} times annual GDP** "
               f"({describe(reserve)}). A fixed real capital envelope and the model's limited spending channels let "
               "fiscal surpluses compound. Reserve balances at this scale have little interpretation as policy estimates.",
               f"- Biodiversity reached its score ceiling for **{bio['biodiversity_ceiling_years']} years** "
               f"({describe(bio)}). The index has limited discrimination near saturation.",
               f"- A run experienced **{short['water_shortfall_years']} years** of water shortfall ({describe(short)}). "
               f"The largest electricity shortfall count was **{power['energy_shortfall_years']} simulated years** ({describe(power)}). "
               "The simplified utility model penalizes national production and access and lacks network-level rationing.",
               f"- The worst case had **{arrears['any_arrears_years']} years** with fiscal arrears ({describe(arrears)}). "
               "These are model stress outcomes under synthetic assumptions.",
               "", "Two repetitions illustrate sensitivity and do not estimate statistical confidence intervals.", ""]
    (destination / "comparison.csv").write_bytes(csv_bytes(rows))
    (destination / "annual.csv.gz").write_bytes(gzip.compress(csv_bytes(series), mtime=0))
    (destination / "decisions.csv.gz").write_bytes(gzip.compress(csv_bytes(proposals), mtime=0))
    (destination / "paired-events.csv").write_bytes(csv_bytes(events))
    (destination / "stress-indicators.csv").write_bytes(csv_bytes(details))
    (destination / "configurations.json").write_bytes(model_json(dict(revision=MODEL_REVISION, **stamps)))
    (destination / "report.md").write_text("\n".join(report))


if __name__ == "__main__":
    main()
