"""Immutable initial geography and deterministic allocation over projected grid cells."""
import csv
import gzip
from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType

from .config import DATA


@dataclass(frozen=True, slots=True)
class Cell:
    id: str
    x: int
    y: int
    lon: float
    lat: float
    area: float
    municipality: str
    use: str
    status: str
    access: str
    sensitivity: float
    flood: float
    ownership: str
    evidence: str


@lru_cache(maxsize=1)
def load_land():
    with gzip.open(DATA / "grid.csv.gz", "rt", newline="") as file:
        reader = csv.DictReader(file)
        cells = [
            Cell(row["id"], int(row["x"]), int(row["y"]), float(row["lon"]), float(row["lat"]),
                 float(row["area"]), row["municipality"], row["use"], row["status"], row["access"],
                 float(row["sensitivity"]), float(row["flood"]), row["ownership"], row["evidence"])
            for row in reader
        ]
    return MappingProxyType({cell.id: cell for cell in cells})


def group_sites(land):
    sites = {}
    for cell in land.values():
        if cell.status == "scenario-screened":
            sites.setdefault(cell.municipality, []).append(cell)
    return sites


def footprint(land, occupancy, location, count, project, coordinate_index, *, exposure=0., coastal_limit=1.):
    anchor = land.get(location)
    if anchor is None:
        return (), "Unknown site"
    if anchor.status != "scenario-screened":
        return (), "Site is protected, developed or requires further assessment"
    if location in occupancy:
        return (), "Site already allocated"

    def suitable(cell):
        return (cell and cell.id not in occupancy and cell.status == "scenario-screened"
                and cell.municipality == anchor.municipality and cell.area >= .95
                and cell.flood + exposure <= min(project["max_flood"], coastal_limit)
                and (not project["road"] or cell.access == "road corridor"))

    if not suitable(anchor):
        return (), "Site fails access, area or flood requirements"
    selected = [anchor]
    seen = {anchor.id}
    for cell in selected:
        if len(selected) == count:
            return tuple(item.id for item in selected), ""
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            neighbor = coordinate_index.get((cell.x + dx, cell.y + dy))
            if suitable(neighbor) and neighbor.id not in seen:
                selected.append(neighbor)
                seen.add(neighbor.id)
                if len(selected) == count:
                    return tuple(item.id for item in selected), ""
    return (), "Insufficient contiguous eligible land in the municipality"
