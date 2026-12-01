"""Plain-language presentation derived from saved simulation outputs."""
from collections import Counter

from .config import START
from .engine import CATALOGUE

VISIONS = {
    "economist": ("Prosperous Qatar", "Build a diverse economy with more room for new businesses.", "↗", "#966023"),
    "environmentalist": ("Sustainable Qatar", "Protect ecosystems and build for a hotter, more uncertain world.", "✳", "#416a51"),
    "technologist": ("Innovative Qatar", "Make research, science and invention part of daily life.", "⌘", "#62549b"),
    "humanist": ("People-first Qatar", "Put healthcare, education and everyday life first.", "✦", "#375e7b"),
    "generalist": ("Balanced Qatar", "Give all 20 national priorities an equal share of your attention.", "◇", "#8a304f"),
    "custom": ("My Own Qatar", "Mix your own priorities and see what changes.", "≋", "#565e66"),
}
EVENT_NAMES = {"recession": "Global recession", "flood": "Coastal flooding", "heatwave": "Extreme heat"}
SCORECARD = (
    ("Real GDP per person", "gdp_per_capita", "k QAR per person", "Annual real output per resident.", "#9b6227"),
    ("Quality of life", "wellbeing", "/100", "A combined score for services, resources and equitable access.", "#8a304f"),
    ("Biodiversity proxy", "biodiversity", "/100", "Modeled habitat condition based on projects, protection, and climate pressure.", "#477457"),
    ("Innovation capacity", "innovation", "/100", "Modeled research and technology capacity.", "#69599b"),
    ("Resource security", "resource", "% of demand", "Coverage of the tighter resource, electricity or water.", "#366c74"),
    ("Infrastructure access", "access", "/100", "Coverage across housing, health, education and transport.", "#3f6380"),
    ("Public debt", "debt_share", "% of GDP", "Debt relative to annual national output.", "#785246"),
)


def vision_name(run):
    return run.get("minister_name") if run.get("minister_name") not in (None, "Custom") else VISIONS[run["minister"]][0]


def value(row, key):
    if key == "resource":
        return min(row["energy_security"], row["water_security"])
    if key == "debt_share":
        return 100 * row["debt"] / row["gdp"]
    if key == "access" and key not in row:
        return 100 * sum(share * min(1, row[field] / row["population"]) for share, field in
                         ((.29, "housing"), (.25, "health"), (.24, "education"), (.22, "transport")))
    return row[key]


def event_names(event):
    return [label for key, label in EVENT_NAMES.items() if event.get(key)]


def shortfall_years(run, key):
    return sum(row[key] < 100 for row in run["annual"][1:])


def chapters(run):
    last = run["annual"][-1]["year"]
    years = {row["year"]: row for row in run["annual"]}
    for begin in range(START, last, 25):
        end = min(begin + 25, last)
        old, new = years[begin], years[end]
        builds = [item for item in run["assets"] if begin < item["opens"] <= end]
        major = Counter(item["project"] for item in builds)
        events = Counter(label for event in run["events"] if begin < event["year"] <= end for label in event_names(event))
        change = max(("GDP per person", "gdp_per_capita"), ("Quality of life", "wellbeing"), ("Biodiversity", "biodiversity"),
                     key=lambda metric: abs(new[metric[1]] - old[metric[1]]) / max(1, old[metric[1]]))
        label, metric = change
        lead = CATALOGUE[major.most_common(1)[0][0]]["name"] if major else None
        yield dict(begin=begin, end=end, highlight=lead or "Existing infrastructure carried this period",
                   builds=len(builds), events=events, metric=label, change=new[metric] - old[metric])


def milestones(run):
    annual = run["annual"]
    first = annual[0]["year"]
    final = annual[-1]["year"]
    marked = {first, final, *(chapter["end"] for chapter in chapters(run))}
    if run["assets"]:
        marked.update((min(item["opens"] for item in run["assets"]),
                       max(run["assets"], key=lambda item: item["cost"])["opens"]))
    before, after = min(zip(annual, annual[1:]), key=lambda pair: pair[1]["wellbeing"] - pair[0]["wellbeing"])
    marked.add(after["year"])
    return sorted(marked)


def portfolio(run):
    return Counter(item["project"] for item in run["assets"])


def describe(run):
    start, end = run["annual"][0], run["annual"][-1]
    projects = portfolio(run)
    if projects:
        largest, count = projects.most_common(1)[0]
        project_name = CATALOGUE[largest]["name"].lower()
        lead = f"Your most frequent build was {project_name}, with {count} in the portfolio."
    else:
        lead = "Your Qatar relied on the infrastructure it started with."
    economy = (end["gdp_per_capita"] / start["gdp_per_capita"] - 1) * 100
    life = end["wellbeing"] - start["wellbeing"]
    output = (f"Economic output per person was {abs(economy):.0f}% {'higher' if economy > 0 else 'lower'}."
              if abs(economy) >= .5 else "Economic output per person stayed close to its starting level.")
    wellbeing = (f"The quality-of-life score {'rose' if life > 0 else 'fell'} by {abs(life):.1f} points."
                 if abs(life) >= .05 else "The quality-of-life score stayed close to its starting level.")
    return f"{lead} {output} {wellbeing}"


def consequences(run):
    first, last = run["annual"][0], run["annual"][-1]
    rejections = Counter(row["reason"] for row in run["decisions"] if row["status"] == "rejected")
    power, water = (shortfall_years(run, key) for key in ("energy_security", "water_security"))
    retired = sum(asset["retires"] <= last["year"] for asset in run["assets"])
    unfinished = []
    for key, label in (("energy_security", "Electricity supply"), ("water_security", "Water supply")):
        if last[key] < 100:
            unfinished.append(f"{label} covered {last[key]:.0f}% of final demand.")
    if last["arrears"]:
        unfinished.append(f"QAR {last['arrears']:,.1f} bn remained unpaid.")
    unfinished.append(f"Remaining maintenance obligations totalled QAR {last['future_maintenance']:,.1f} bn.")
    if last["building"] or last["scheduled"]:
        unfinished.append(f"{last['building']} projects were building and {last['scheduled']} were scheduled.")
    trade = [f"The portfolio used QAR {last['cumulative_capex']:,.1f} bn of capital."]
    if last["biodiversity"] < first["biodiversity"]:
        trade.append(f"Biodiversity fell {first['biodiversity'] - last['biodiversity']:.1f} points.")
    if last["wellbeing"] < first["wellbeing"]:
        trade.append(f"Quality of life fell {first['wellbeing'] - last['wellbeing']:.1f} points.")
    worked = f"{len(run['assets'])} projects commissioned by the horizon. {last['operating']} were still operating."
    if not run["assets"]:
        worked = "The model commissioned no new projects."
    issues = f"Electricity fell short in {power} years and water in {water}. {retired} assets reached end of life."
    issues += " The model tracks rejection and retirement. It has no project cancellation process after approval."
    if rejections:
        reason, number = rejections.most_common(1)[0]
        issues += f" The most frequent rejection was “{reason}” ({number})."
    return {"What worked": worked, "What went wrong": issues,
            "What you sacrificed": " ".join(trade), "What remains unfinished": " ".join(unfinished)}


def readable_summary(run):
    final = run["annual"][-1]["year"]
    text = [f"Your Qatar in {final} — {vision_name(run)}", "", describe(run), ""]
    for title, paragraph in consequences(run).items():
        text += [title, paragraph, ""]
    text.append("Independent exploratory simulation. Results depend on experimental assumptions.")
    return "\n".join(text)
