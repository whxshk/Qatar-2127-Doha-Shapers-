"""Reproduce the short, population-conditioned utility benchmark without network access."""
import argparse
import csv
from pathlib import Path
from statistics import mean

from qatar.utilities import (ELECTRICITY_MWH_PER_RESIDENT, FIT_YEARS, LEGACY_WATER_M3_PER_RESIDENT, TEST_YEARS,
                             fit, history)


def validation_rows(rows):
    k = fit(rows, FIT_YEARS)
    recent = rows[str(FIT_YEARS[-1])]
    for year in TEST_YEARS:
        observed = rows[str(year)]
        pop_m = observed["population"] / 1e6
        electricity = pop_m * ELECTRICITY_MWH_PER_RESIDENT
        cases = (
            ("Electricity net distribution", "TWh", observed["electricity_delivered_gwh"] / 1000,
             electricity, electricity, pop_m * k["energy_per_resident"], recent["electricity_delivered_gwh"] / 1000),
            ("Potable network water use", "million m³", observed["potable_use_mcm"],
             pop_m * LEGACY_WATER_M3_PER_RESIDENT, pop_m * k["potable_per_resident"], None, recent["potable_use_mcm"]),
            ("Annual peak electricity demand", "GW", observed["peak_mw"] / 1000,
             None, electricity * k["peak_per_annual"], None, recent["peak_mw"] / 1000),
        )
        for metric, unit, actual, legacy, upgraded, candidate, carry in cases:
            yield dict(year=year, metric=metric, unit=unit, observed=actual, legacy=legacy, upgraded=upgraded,
                       fitted_electricity_candidate=candidate, carry_forward=carry)


def errors(rows):
    rows = tuple(rows)
    for metric in dict.fromkeys(row["metric"] for row in rows):
        readings = [row for row in rows if row["metric"] == metric]
        yield metric, readings[0]["unit"], {
            method: mean(abs(row[method] - row["observed"]) for row in readings if row[method] is not None)
            for method in ("legacy", "upgraded", "fitted_electricity_candidate", "carry_forward")
            if readings[0][method] is not None
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Write the year-by-year validation rows")
    args = parser.parse_args()
    rows = list(validation_rows(history()))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for metric, unit, metrics in errors(rows):
        print(f"{metric} ({unit}) | " + " | ".join(f"{label}: {value:.3f}" for label, value in metrics.items()))


if __name__ == "__main__":
    main()
