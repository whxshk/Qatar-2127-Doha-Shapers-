"""City-centered presentation of the existing spatial simulation."""
from collections import Counter
from functools import lru_cache
import json
from math import cos, radians

from .config import DATA
from .engine import CATALOGUE
from .results import land_snapshot

RADIUS_KM = 15
COUNTRYSIDE = "Outside mapped city areas"


@lru_cache(maxsize=1)
def city_centers():
    return json.loads((DATA / "city_centers.json").read_text())


@lru_cache(maxsize=1)
def city_grid_positions():
    from pyproj import Transformer

    # The stored EPSG:32639 grid uses integer indices for each cell's southwest corner.
    to_grid = Transformer.from_crs(4326, 32639, always_xy=True)
    projected = (to_grid.transform(place["lon"], place["lat"]) for place in city_centers())
    return tuple((x / 1000 - .5, y / 1000 - .5) for x, y in projected)


def assign_cells(geography, places):
    """Partition cells by nearest listed city center within 15 km, using local distances."""
    locations = {}
    for cell in geography:
        lat, lon = cell["lat"], cell["lon"]
        lon_scale = 111.32 * cos(radians(lat))
        def distance_sq(place):
            return ((place["lat"] - lat) * 111.32) ** 2 + ((place["lon"] - lon) * lon_scale) ** 2
        nearest = min(places, key=distance_sq)
        locations[cell["id"]] = nearest["name"] if distance_sq(nearest) <= RADIUS_KM ** 2 else COUNTRYSIDE
    return locations


def city_snapshot(geography, places, locations, run, year):
    counts = {name: {"area": Counter(), "changed": 0., "projects": [], "building": []}
              for name in [*(place["name"] for place in places), COUNTRYSIDE]}
    uses = land_snapshot(geography, run, year)
    for cell in geography:
        current = counts[locations[cell["id"]]]
        new_use = uses[cell["id"]]
        current["area"][new_use] += cell["area"]
        if new_use != cell["use"]:
            current["changed"] += cell["area"]
    for asset in run["assets"]:
        area = counts[locations[asset["cells"][0]]]
        zone = CATALOGUE[asset["project"]]["sector"]
        if asset["opens"] <= year < asset["retires"]:
            area["projects"].append((asset["title"], asset["opens"], zone))
        elif asset["start"] <= year < asset["opens"]:
            area["building"].append((asset["title"], asset["opens"], zone))
    return counts


def nationwide_snapshot(areas):
    total = {"area": Counter(), "changed": 0., "projects": [], "building": []}
    for area in areas.values():
        total["area"].update(area["area"])
        total["changed"] += area["changed"]
        total["projects"].extend(area["projects"])
        total["building"].extend(area["building"])
    return total
