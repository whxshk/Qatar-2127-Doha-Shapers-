"""Data-backed narrative, maps and downloadable experiment records."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw

from .config import DATA
from .engine import CATALOGUE, RESEARCH

PALETTE = {
    "undeveloped": ("Undeveloped or unmapped", "#d8c4a4"), "protected": ("Protected landscape", "#47785c"),
    "residential": ("Residential", "#9f4257"), "economy": ("Economic development", "#664d49"),
    "agriculture": ("Agriculture", "#8b9d5a"), "energy": ("Energy", "#c58a2e"),
    "innovation": ("Innovation", "#7269a0"), "infrastructure": ("Public infrastructure", "#355e7b"),
    "construction": ("Under construction", "#db7b59"),
}
METRICS = {
    "gdp": ("Real GDP", "QAR bn"), "gdp_per_capita": ("GDP per capita", "QAR thousand"),
    "population": ("Population", "million"), "employment": ("Employment", "million jobs"),
    "cash": ("Uncommitted reserves", "QAR bn"), "debt": ("Public debt", "QAR bn"),
    "arrears": ("Unpaid obligations", "QAR bn"), "net_financial_assets": ("Net financial assets", "QAR bn"),
    "diversification": ("Non-hydrocarbon share of GDP", "%"),
    "energy_security": ("Electricity supply / demand", "%"), "water_security": ("Water supply / demand", "%"),
    "clean_share": ("Renewable electricity share", "%"), "food_security": ("Food security", "/100"),
    "housing": ("Housing capacity", "million residents"), "health": ("Healthcare capacity", "million residents"),
    "education": ("Education capacity", "million residents"), "innovation": ("Innovation", "/100"),
    "biodiversity": ("Biodiversity", "/100"), "protected_area": ("Protected land", "km²"),
    "resilience": ("Climate resilience", "/100"), "wellbeing": ("Quality of life", "/100"),
    "equity": ("Equitable access proxy", "/100"),
}
CORE = ("gdp", "population", "wellbeing", "biodiversity", "innovation", "energy_security", "water_security")


def model_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def land_snapshot(geography, run, year):
    altered = {}
    for asset in run["assets"]:
        if asset["start"] <= year < asset["retires"]:
            use = "construction" if year < asset["opens"] else CATALOGUE[asset["project"]]["use"]
            altered.update({cell: use for cell in asset["cells"]})
    return {cell["id"]: altered.get(cell["id"], cell["use"]) for cell in geography}


def png_map(geography, run, year):
    uses = land_snapshot(geography, run, year)
    xs, ys = [c["x"] for c in geography], [c["y"] for c in geography]
    left, top = min(xs), max(ys)
    multiplier = 4
    width = (max(xs) - left + 1) * multiplier
    height = (top - min(ys) + 1) * multiplier
    image = Image.new("RGB", (width + 215, height + 65), "#f5f0e7")
    draw = ImageDraw.Draw(image)
    draw.text((14, 13), f"QATAR 2126  |  {run['minister'].title()}  |  {year}", fill="#25283b", font_size=15)
    for cell in geography:
        x, y = 14 + (cell["x"] - left) * multiplier, 45 + (top - cell["y"]) * multiplier
        draw.rectangle((x, y, x + multiplier - 1, y + multiplier - 1), fill=PALETTE[uses[cell["id"]]][1])
    for i, (label, colour) in enumerate(PALETTE.values()):
        x, y = width + 29, 55 + i * 23
        draw.rectangle((x, y, x + 11, y + 11), fill=colour)
        draw.text((x + 17, y), label, fill="#25283b", font_size=12)
    draw.text((14, height + 47), "Natural Earth · Qatar Open Data / geoBoundaries · © OpenStreetMap contributors",
              fill="#25283b", font_size=11)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def decision_rows(run):
    final = run["annual"][-1]["year"]
    assets = {asset["id"]: asset for asset in run["assets"]}
    for decision in run["decisions"]:
        row = dict(decision)
        asset = assets.get(row["asset_id"])
        if asset:
            code = asset["project"]
            project = CATALOGUE[code]
            row.update(asset=asset["title"], begins=asset["start"], opens=asset["opens"], retires=asset["retires"],
                       allocated_cells=" ".join(asset["cells"]),
                       eventual_status="retired" if final >= asset["retires"] else "operational at horizon",
                       realized_capacity_factor=asset["yield"],
                       opening_effects=json.dumps({key: round(value * asset["yield"] * asset["scale"], 4)
                                                   for key, value in asset.get("effects", project["effects"]).items()}))
        yield row


def flatten_rows(result):
    for run in result["runs"]:
        for annual in run["annual"]:
            row = dict(minister=run["minister"], repetition=run["repetition"], **annual)
            land = row.pop("land_area")
            if "screened" in row:
                row["screened"] = json.dumps(row["screened"], sort_keys=True)
            row.update({f"land_{use}_km2": area for use, area in land.items()})
            yield row


def comparisons(result):
    for run in result["runs"]:
        first, final = run["annual"][0], run["annual"][-1]
        land = final["land_area"]
        decisions = Counter(row["status"] for row in run["decisions"])
        major = Counter()
        for asset in run["assets"]:
            major[asset["title"]] += asset["cost"]
        yield dict(minister=run["minister"], repetition=run["repetition"], year=final["year"],
                   **{key: final[key] for key in METRICS},
                   **{f"change_{key}": final[key] - first[key] for key in METRICS},
                   approved=decisions["approved"], rejected=decisions["rejected"],
                   cumulative_capex=final["cumulative_capex"],
                   cumulative_maintenance=sum(state["maintenance"] for state in run["annual"]),
                   cumulative_energy=sum(state["energy_use"] for state in run["annual"][1:]),
                   cumulative_water=sum(state["water_use"] for state in run["annual"][1:]),
                   final_energy_use=final["energy_use"], final_water_use=final["water_use"],
                   final_food_imports=final["food_imports"], future_maintenance=final["future_maintenance"],
                   major_investments="; ".join(name for name, _ in major.most_common(4)),
                   **{f"land_{key}_km2": area for key, area in land.items()},
                   **{f"change_land_{key}_km2": land.get(key, 0) - first["land_area"].get(key, 0)
                      for key in sorted(first["land_area"].keys() | land.keys())})


def csv_bytes(rows):
    rows = list(rows)
    if not rows:
        return b""
    columns = list(dict.fromkeys(key for row in rows for key in row))
    file = io.StringIO()
    writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return file.getvalue().encode()


def top_assets(run, active_only=False):
    groups = Counter()
    final = run["annual"][-1]["year"]
    for asset in run["assets"]:
        if not active_only or asset["opens"] <= final < asset["retires"]:
            groups[asset["title"]] += asset["cost"]
    return groups.most_common(4)


def image_prompt(result, run):
    final = run["annual"][-1]
    cell_index = {cell["id"]: cell for cell in result["geography"]}
    active = Counter((asset["title"], cell_index[asset["cells"][0]]["municipality"])
                     for asset in run["assets"] if asset["opens"] <= final["year"] < asset["retires"])
    scenes = ", ".join(f"{name} in {town} ({count} commissioned projects)" for (name, town), count in active.most_common(6))
    uses = ", ".join(f"{PALETTE[use][0].lower()} {area:,.0f} km²"
                     for use, area in sorted(final["land_area"].items(), key=lambda item: -item[1]) if area >= 1)
    return (f"Create a clearly labeled artistic interpretation of the {run['minister'].title()} policy run in "
            f"simulated Qatar, {final['year']}. Use a layered aerial landscape showing the following "
            f"approximate land-use balance: {uses}. Foreground commissioned model assets where applicable: "
            f"{scenes or 'no new model assets remaining operational at the horizon'}. "
            f"The modeled population is {final['population']:.2f} million, renewable electricity is "
            f"{final['clean_share']:.1f}% of production and protected land is {final['protected_area']:.0f} km². "
            "Use these only as context for relative composition. Use the grid map as a spatial reference. "
            "Avoid inventing buildings, coast protection or landscape changes absent from the experiment. "
            "Include the title 'Artistic interpretation of simulation results'.")


def narrative(result):
    cfg = result["config"]
    first = result["runs"][0]["annual"][0]
    lines = ["# Qatar 2126 — Experiment report", "",
             f"Experiment `{result['id']}` used the {result['provider']['type']} under the {cfg['scenario']} scenario "
             f"with seed {cfg['seed']} and {cfg['repeats']} paired repetition(s).",
             "", "This independent exploratory thought experiment does not represent an official forecast or an endorsed development plan.",
             "", f"The common {first['year']} baseline has {first['population']:.2f} million residents, "
             f"QAR {first['gdp']:,.1f} billion in real GDP and {first['protected_area']:,.1f} km² classified as protected.", ""]
    comparison = list(comparisons(result))
    lines += ["| Minister | Repeat | GDP QAR bn | Quality of life | Biodiversity | Innovation | Capex QAR bn |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in comparison:
        lines.append(f"| {row['minister'].title()} | {row['repetition']} | {row['gdp']:,.1f} | {row['wellbeing']:.1f} | "
                     f"{row['biodiversity']:.1f} | {row['innovation']:.1f} | {row['cumulative_capex']:,.1f} |")
    for run, row in zip(result["runs"], comparison):
        final = run["annual"][-1]
        rejects = Counter(d["reason"] for d in run["decisions"] if d["status"] == "rejected")
        largest = ", ".join(f"{name} (QAR {cost:.1f} bn)" for name, cost in top_assets(run)) or "none"
        uses = ", ".join(f"{PALETTE[k][0]} {v:,.1f} km²" for k, v in sorted(final["land_area"].items()) if v > 1e-6)
        shifts = list(zip(run["annual"], run["annual"][1:]))
        before, after = min(shifts, key=lambda pair: pair[1]["wellbeing"] - pair[0]["wellbeing"])
        peak = max(run["annual"], key=lambda value: value["capex"])
        constraints = [f"{label} coverage below demand" for label in ("energy", "water") if final[label + "_security"] < 100]
        constraints.extend(f"{label} capacity below population" for label in ("housing", "health", "education")
                           if final[label] < final["population"])
        if final["arrears"] > 0:
            constraints.append(f"QAR {final['arrears']:.1f} bn of unpaid obligations")
        lines += ["", f"## {run['minister'].title()} · repetition {run['repetition']}", "",
                  f"By {final['year']}, real GDP reached QAR {final['gdp']:,.1f} bn and non-hydrocarbon activity "
                  f"accounted for {final['diversification']:.1f}%. Population reached {final['population']:.2f} million "
                  f"and modeled employment reached {final['employment']:.2f} million. Quality of life was "
                  f"{final['wellbeing']:.1f}/100 and modeled fairness of access was {final['equity']:.1f}/100.",
                  "", f"The portfolio approved {row['approved']} projects with {row['rejected']} rejected proposals. "
                  f"Largest commitments by type were {largest}. It had {final['operating']} operational assets at the horizon "
                  f"with QAR {final['future_maintenance']:.1f} bn in remaining modeled operating obligations.",
                  "", f"Land use by area was {uses}. Biodiversity was {final['biodiversity']:.1f}/100 and climate "
                  f"resilience was {final['resilience']:.1f}/100. Food imports totaled {final['food_imports']:.2f} million "
                  f"tonnes in the final year and renewable electricity supplied {final['clean_share']:.1f}% of modeled production.",
                  "", f"The weakest annual quality-of-life change occurred in {after['year']} "
                  f"({after['wellbeing'] - before['wellbeing']:+.1f} points). "
                  f"Peak construction spending was QAR {peak['capex']:.1f} bn in {peak['year']}. "
                  f"Rejections most often involved {', '.join(f'{reason} ({count})' for reason, count in rejects.most_common(2)) or 'no recorded rejection'}. "
                  f"Final unresolved service or fiscal pressures were {', '.join(constraints) or 'none under these model thresholds'}.",
                  ""]
    if len(comparison) > 1:
        lines += ["## Differences across runs", ""]
        for key in ("gdp", "wellbeing", "biodiversity", "innovation", "cumulative_capex"):
            hi, lo = max(comparison, key=lambda r: r[key]), min(comparison, key=lambda r: r[key])
            label = METRICS.get(key, ("Cumulative capital expenditure", "QAR bn"))[0]
            lines.append(f"- {label} ranged from {lo[key]:,.1f} ({lo['minister'].title()}, repeat {lo['repetition']}) "
                         f"to {hi[key]:,.1f} ({hi['minister'].title()}, repeat {hi['repetition']}).")
    lines += ["", "The simulation exposes trade-offs under its assumptions. It does not estimate policy effects from empirical evidence.",
              "For units, indicator definitions, model limitations and evaluation notes, see METHODOLOGY.md.", ""]
    return "\n".join(lines)


def export_parts(result, include_maps=True):
    yield "configuration.json", model_json({key: result[key] for key in ("id", "config", "provider", "inputs", "revision")})
    yield "annual.csv", csv_bytes(flatten_rows(result))
    yield "comparison.csv", csv_bytes(comparisons(result))
    yield "decisions.csv", csv_bytes(row for run in result["runs"] for row in decision_rows(run))
    yield "provenance.json", model_json(RESEARCH)
    if "utility_history.json" in result["inputs"]:
        yield "utility_history.json", (DATA / "utility_history.json").read_bytes()
    yield "state.json", model_json(result)
    yield "report.md", narrative(result).encode()
    root = Path(__file__).resolve().parents[1]
    for name in ("METHODOLOGY.md", "DATA_LICENSES.md", "POLICY_FRAMEWORK.md", "SIMULATION_AUDIT.md", "UTILITY_CALIBRATION.md"):
        source = root / name
        if source.exists():
            yield name, source.read_bytes()
    for run in result["runs"]:
        label = f"{run['minister']}-{run['repetition']}"
        yield f"prompts/{label}.txt", image_prompt(result, run).encode()
        if include_maps:
            for yearspec, row in (("initial", run["annual"][0]), ("final", run["annual"][-1])):
                yield f"maps/{label}-{yearspec}.png", png_map(result["geography"], run, row["year"])


def export_zip(result, include_maps=True):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for path, content in export_parts(result, include_maps=include_maps):
            archive.writestr(path, content)
    return buffer.getvalue()


def save_outputs(result, output):
    directory = Path(output) / result["id"]
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in export_parts(result):
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if path == "state.json":
            target.with_suffix(".json.gz").write_bytes(gzip.compress(content, mtime=0))
        else:
            target.write_bytes(content)
    return directory
