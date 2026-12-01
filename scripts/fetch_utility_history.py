"""Refresh the official Qatar utility observations used by the backtest."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SOURCES = {
    "electricity": "population-and-electricity-supply-statistics",
    "peak": "maximum-and-minimum-system-load-mw",
    "installed": "electricity-and-peak-load",
    "water_production": "total-annual-water-production-by-year",
    "water_balance": "water-production-abstraction-losses-and-uses",
    "water_capacity": "contracted-capacities-by-independent-power-and-water-producers-ipwp",
}
FIELDS = {
    "electricity": {"Population": "population", "Electricity Net Distribution in Gigawatt Hours, Injected Generation Minus Real Losses": "electricity_delivered_gwh",
                    "Total Energy Generation Including All Auxiliary Consumption in Gigawatt Hours": "electricity_generated_gwh"},
    "water_balance": {"System volume input (primarily desalinated water) [1]": "network_input_mcm",
                      "Authorised consumption [3]=[1]-[2]": "potable_use_mcm",
                      "Total reuse of treated sewage water [9]=[10]+[11]+[12]": "reuse_mcm"},
}
BASE_URL = "https://www.data.gov.qa"


def fetch(dataset):
    rows = []
    while True:
        url = f"{BASE_URL}/api/explore/v2.1/catalog/datasets/{dataset}/records?" + urlencode(
            {"limit": 100, "offset": len(rows), "order_by": "year"})
        with urlopen(Request(url, headers={"User-Agent": "Qatar2126/2.1"}), timeout=25) as response:
            payload = json.load(response)
        if not payload["results"]:
            raise ValueError(f"Incomplete download for {dataset}")
        rows.extend(payload["results"])
        if len(rows) >= payload["total_count"]:
            return rows


def observations(datasets):
    years = {}

    def put(year, name, value):
        if value is not None and 2018 <= int(year) <= 2026:
            row = years.setdefault(int(year), {})
            number = float(value)
            if name in row and row[name] != number:
                raise ValueError(f"Conflicting {year} observations for {name}")
            row[name] = number

    for family, records in datasets.items():
        if family == "water_capacity":
            for year in sorted({r["year"] for r in records}):
                plants = [r for r in records if r["year"] == year]
                if len({r["independent_power_and_water_producer"] for r in plants}) != len(plants):
                    raise ValueError(f"Duplicate contracted plant for {year}")
                put(year, "contracted_potable_migd",
                    round(sum(r["contracted_water_capacity_in_million_imperial_gallons_per_day"] for r in plants), 3))
            continue
        for r in records:
            year = r["year"]
            if family in FIELDS:
                field = "indicator" if family == "electricity" else "item"
                if name := FIELDS[family].get(r[field]):
                    put(year, name, r["value"])
            else:
                source, target = {"peak": ("maximum_load_in_megawatts", "peak_mw"),
                                  "installed": ("installed_capacity_mw", "installed_mw"),
                                  "water_production": ("production_mm3", "gross_potable_mcm")}[family]
                put(year, target, r[source])
    return {str(year): years[year] for year in sorted(years)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "utility_history.json")
    parser.add_argument("--as-of", required=True, help="Snapshot retrieval date, YYYY-MM-DD")
    args = parser.parse_args()
    data = observations({family: fetch(dataset) for family, dataset in SOURCES.items()})
    payload = {"retrieved": args.as_of, "sources": {k: f"{BASE_URL}/explore/dataset/{v}/" for k, v in SOURCES.items()},
               "years": data}
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
