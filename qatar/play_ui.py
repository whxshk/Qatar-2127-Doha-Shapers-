"""Presentation helpers for the public Qatar journey."""
from collections import Counter
from functools import lru_cache
from html import escape
import base64

import plotly.graph_objects as go
import streamlit as st

from .cities import COUNTRYSIDE, assign_cells, city_centers, city_grid_positions, city_snapshot
from .config import ROOT, START
from .engine import CATALOGUE
from .results import PALETTE
from .ui_components import land_use_figure

INK = "#242249"
PAPER = "#fffaf1"
TEAL = "#146e72"
BERRY = "#833c88"


@lru_cache(maxsize=24)
def art_url(name):
    file = ROOT / "assets" / "play" / f"{name}.webp"
    if file.exists():
        return "data:image/webp;base64," + base64.b64encode(file.read_bytes()).decode("ascii")
    return ""


def art(name, *, css_class="", alt=""):
    url = art_url(name)
    return f'<img class="{css_class}" src="{url}" alt="{escape(alt, quote=True)}">' if url else ""


def image_card_styles(slot, names):
    rules = [f'.st-key-{slot} [role="radiogroup"] > div:nth-child({i}) {{ --tile:url("{url}"); }}'
             for i, name in enumerate(names, 1) if (url := art_url(name))]
    if rules:
        st.html("<style>" + "".join(rules) + "</style>")


def section(anchor, heading, intro=""):
    description = f"<p>{escape(intro)}</p>" if intro else ""
    st.html(f'<section class="quest-section" id="{anchor}" tabindex="-1"><h2>{escape(heading)}</h2>{description}</section>')


def frame(fig, *, height=300, x="", y=""):
    fig.update_layout(height=height, paper_bgcolor=PAPER, plot_bgcolor=PAPER, font=dict(color=INK, size=12),
                      margin=dict(l=12, r=12, t=12, b=48), legend=dict(orientation="h", yanchor="top", y=-.16),
                      xaxis_title=x, yaxis_title=y, hoverlabel=dict(bgcolor="white", font_color=INK))
    fig.update_yaxes(gridcolor="#ecddeb")
    return fig


def city_pins(places, values, active):
    x, y = zip(*city_grid_positions())
    return go.Scatter(
        x=x, y=y, mode="markers", name="City centers",
        customdata=[(p["name"], len(values[p["name"]]["projects"]), values[p["name"]]["changed"]) for p in places],
        marker=dict(symbol="diamond", size=[12 if p["name"] == active else 7 for p in places],
                    color=[BERRY if p["name"] == active else INK for p in places],
                    line=dict(width=1.4, color="#fffaf0")),
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} new projects operating<br>%{customdata[2]:.1f} km² changed<extra></extra>",
        showlegend=False,
    )


def project_pins(geography, regions, run, year):
    cells = {cell["id"]: cell for cell in geography}
    x, y, hover, colors, shapes, sizes = [], [], [], [], [], []
    for asset in run["assets"]:
        if not asset["start"] <= year < asset["retires"]:
            continue
        site = asset["cells"][0]
        cell, project = cells[site], CATALOGUE[asset["project"]]
        building = year < asset["opens"]
        label, color = PALETTE[project["use"]]
        status = f"Under construction · opens {asset['opens']}" if building else f"Operating · opened {asset['opens']}"
        x.append(cell["x"])
        y.append(cell["y"])
        hover.append((regions[site], escape(asset["title"]), label, status))
        colors.append(color)
        shapes.append("square" if building else "circle")
        sizes.append(12 if year in (asset["start"], asset["opens"]) else 8)
    return go.Scatter(
        x=x, y=y, mode="markers", name="Simulated projects", customdata=hover,
        marker=dict(symbol=shapes, size=sizes, color=colors, opacity=.94, line=dict(width=1.3, color="#fffaf0")),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} · %{customdata[0]}"
                      "<br>%{customdata[3]}<extra></extra>",
        showlegend=False,
    )


def land_legend(show_cities, show_projects):
    items = [(label, colour, "land") for label, colour in PALETTE.values()]
    if show_cities:
        items.append(("City center", INK, "city"))
    if show_projects:
        items.extend((("Open project", INK, "project"), ("Building site", INK, "site")))
    key = "".join(f'<span><i class="{shape}" style="background:{colour}"></i>{escape(label)}</span>'
                  for label, colour, shape in items)
    st.html(f'<div class="land-legend" aria-label="Land-use map legend">{key}</div>')


@st.cache_data(show_spinner=False, max_entries=8)
def city_regions(geography):
    return assign_cells(geography, city_centers())


def choose_city_from_map():
    selection = st.session_state.get("city_map")
    points = selection.selection.points if selection else []
    if points and isinstance(location := points[-1].get("customdata"), (list, tuple)):
        if location and location[0] in {COUNTRYSIDE, *(place["name"] for place in city_centers())}:
            st.session_state.city_pick = location[0]


def city_view(result, run):
    section("cities", "Explore Qatar", "Drag the year slider to see projects open, go under construction, or retire. Select a pin to explore its area.")
    geo = result["geography"]
    places = city_centers()
    regions = city_regions(geo)
    final = run["annual"][-1]["year"]
    year = st.slider("Map year", START, final, final, key="land_year")
    baseline = city_snapshot(geo, places, regions, run, START)
    current = city_snapshot(geo, places, regions, run, year)
    if "city_pick" not in st.session_state:
        candidate = max(places, key=lambda place: current[place["name"]]["changed"])
        st.session_state.city_pick = candidate["name"]
    left, right = st.columns([1.16, 1], gap="medium")
    with left:
        with st.container(key="land_map_panel"):
            city_filter, project_filter = st.columns(2)
            show_cities = city_filter.toggle("Show city pins", value=True, key="show_city_pins")
            show_projects = project_filter.toggle("Highlight projects", value=True, key="show_project_pins")
            fig = land_use_figure(geo, run, year)
            if show_cities:
                fig.add_trace(city_pins(places, current, st.session_state.city_pick))
            if show_projects:
                fig.add_trace(project_pins(geo, regions, run, year))
            st.plotly_chart(fig, key="city_map", on_select=choose_city_from_map, selection_mode="points",
                            config={"displayModeBar": False, "scrollZoom": False})
            land_legend(show_cities, show_projects)
        operating = sum(len(area["projects"]) for area in current.values())
        building = sum(len(area["building"]) for area in current.values())
        st.caption(f"{year} across Qatar · {operating} simulated projects open · {building} under construction")
        changes = [
            f"{count} {label}" for field, label in (("opens", "opened"), ("start", "started construction"), ("retires", "retired"))
            if (count := sum(asset[field] == year for asset in run["assets"]))
        ]
        st.caption("This year · " + " · ".join(changes) if changes else "No project openings, construction starts or retirements this year.")
    with right:
        names = [place["name"] for place in places] + [COUNTRYSIDE]
        city = st.selectbox("Choose a city area", names, key="city_pick")
        report, origin = current[city], baseline[city]
        area = report["changed"]
        st.subheader(f"{city} in {year}")
        a, b = st.columns(2)
        a.metric("New projects operating", len(report["projects"]))
        b.metric("Land changed", f"{area:,.1f} km²")
        categories = [use for use in PALETTE if abs(report["area"][use] - origin["area"][use]) > .03]
        if categories:
            names = [PALETTE[use][0] for use in categories]
            differences = [report["area"][use] - origin["area"][use] for use in categories]
            areas = [(origin["area"][use], report["area"][use]) for use in categories]
            land = go.Figure(go.Bar(
                y=names, x=differences, orientation="h", customdata=areas,
                marker_color=[TEAL if change > 0 else "#d08354" for change in differences],
                hovertemplate=f"%{{x:+.1f}} km²<br>2026: %{{customdata[0]:.1f}} km²<br>{year}: %{{customdata[1]:.1f}} km²<extra></extra>",
            ))
            land.update_xaxes(zeroline=True, zerolinecolor="#79598a", gridcolor="#eedfeb")
            st.plotly_chart(frame(land, height=max(225, 95 + 28 * len(categories)), x="Land-use change since 2026 (km²)"),
                            key="city_land_deltas", config={"displayModeBar": False})
        else:
            st.caption(f"Land use here matches the 2026 starting map at the selected year.")
        highlights = sorted(report["projects"], key=lambda project: (-project[1], project[0]))
        if highlights:
            st.markdown("**Recently opened and still operating**")
            for title, opened, sector in highlights[:4]:
                st.write(f"{opened} · {title}")
        if report["building"]:
            st.caption(f"{len(report['building'])} projects were under construction.")
        with st.expander("Read land-use values"):
            st.dataframe([
                {"Land use": label, "2026 area (km²)": round(origin["area"][use], 1),
                 f"{year} area (km²)" if year != START else "Selected area (km²)": round(report["area"][use], 1),
                 "Change (km²)": round(report["area"][use] - origin["area"][use], 1)}
                for use, (label, _) in PALETTE.items()
            ], hide_index=True, width="stretch")
    st.caption("Each square represents a modeled 1 km grid cell. City pins use OpenStreetMap centers and the city totals use nearby "
               "cells within 15 km. Grid sources include Natural Earth, Qatar Open Data / geoBoundaries and © OpenStreetMap "
               "contributors. Use the grid to explore the simulation. Property boundaries, ownership, permits and utility connections "
               "are outside its scope.")


def national_charts(run):
    tracks = {
        "Daily life, nature & innovation": (("wellbeing", "Quality of life", "#92417a"), ("biodiversity", "Biodiversity", TEAL),
                                               ("innovation", "Innovation", "#6956aa")),
        "Economy": (("gdp", "Real GDP (QAR bn)", BERRY),),
        "Water & electricity": (("water_security", "Water coverage (%)", "#4075bf"),
                                 ("energy_security", "Electricity coverage (%)", "#ac6229")),
        "Public spending": (("capex", "Construction payments (QAR bn)", BERRY),
                             ("maintenance", "Annual maintenance (QAR bn)", TEAL)),
    }
    calibrated = "energy_peak_security" in run["annual"][0]
    if calibrated:
        tracks["Water & electricity"] = (("water_security", "Potable water coverage (%)", "#4075bf"),
                                             ("energy_annual_security", "Annual electricity coverage (%)", "#ac6229"),
                                             ("energy_peak_security", "Summer peak coverage (%)", BERRY))
        tracks["Summer electricity peak"] = (("electric_peak_gw", "Peak demand", "#ac6229"),
                                                 ("electric_firm_gw", "Estimated dependable supply", TEAL))
    view = st.selectbox("What do you want to track?", tracks, key="data_track")
    annual = run["annual"]
    fig = go.Figure()
    for key, label, color in tracks[view]:
        fig.add_scatter(x=[row["year"] for row in annual], y=[row[key] for row in annual],
                        mode="lines", name=label, line=dict(color=color, width=3), hovertemplate="%{y:,.1f}<extra>%{fullData.name}</extra>")
    if view == "Water & electricity":
        fig.add_hline(y=100, line_dash="dot", line_color="#776682", annotation_text="Demand covered")
    fig.update_layout(hovermode="x unified")
    unit = {"Daily life, nature & innovation": "Model index /100", "Economy": "QAR billion",
            "Water & electricity": "% of demand", "Public spending": "QAR billion"}
    st.plotly_chart(frame(fig, y=unit.get(view, "GW")), key="national_story", config={"displayModeBar": False})
    if calibrated and view in ("Water & electricity", "Summer electricity peak"):
        st.caption("Electricity coverage uses the tighter of annual energy and summer peak supply. "
                   "Potable water coverage excludes reclaimed water.")
    project_activity(run)


def project_activity(run):
    st.subheader("What got built")
    end = run["annual"][-1]["year"]
    interval = 5 if end - START > 30 else 1
    starts = range(START + 1, end + 1, interval)
    periods = [str(year) if interval == 1 else f"{year}–{min(year + interval - 1, end)}" for year in starts]
    construction = Counter(asset["start"] for asset in run["assets"])
    opened = Counter(asset["opens"] for asset in run["assets"])
    fig = go.Figure()
    for counts, label, color in ((construction, "Started construction", "#a3613d"), (opened, "Opened", TEAL)):
        totals = [sum(counts[y] for y in range(year, min(year + interval, end + 1))) for year in starts]
        fig.add_bar(x=periods, y=totals, name=label, marker_color=color,
                    hovertemplate="%{y} %{fullData.name}<extra></extra>")
    fig.update_layout(barmode="group", hovermode="x unified")
    fig.update_xaxes(type="category", nticks=10)
    fig.update_yaxes(rangemode="tozero", tickformat="d")
    st.plotly_chart(frame(fig, height=280, y="Projects"), key="project_activity", config={"displayModeBar": False})
    st.caption(f"{sum(opened.values()):,} projects opened by {end}. A project can start in one period and open in another.")

    reasons = Counter(row["reason"] for row in run["decisions"] if row["status"] == "rejected")
    screened = Counter()
    for row in run["annual"]:
        screened.update(row.get("screened", {}))
    if reasons or screened:
        with st.expander("Why some projects didn’t go ahead"):
            for counts, heading in ((screened, "Screened out during planning"), (reasons, "Rejected after submission")):
                if counts:
                    st.markdown(f"**{heading}**")
                    for reason, count in counts.most_common(4):
                        st.write(f"{count:,} · {reason}")
            if screened:
                st.caption("The totals count planning checks over the whole run. A project type can be checked again in later years.")
