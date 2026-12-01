"""Acquire and transform open source layers into the checked-in 1 km grid."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "ne-countries.zip": "https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_countries.zip",
    "ne-coast.zip": "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip",
    "qatar.osm.pbf": "https://download.openstreetmap.fr/extracts/asia/qatar.osm.pbf",
    "municipalities.geojson": "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/QAT/ADM1/geoBoundaries-QAT-ADM1_simplified.geojson",
}
CRS = 32639


def acquire(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = cache / name
        if not path.exists():
            with urlopen(Request(url, headers={"User-Agent": "Qatar2126/1.0"}), timeout=90) as response:
                path.write_bytes(response.read())


def cover(grid, osm):
    osm = osm.copy()
    osm["use"] = osm.landuse.map({"industrial": "economy", "commercial": "economy", "retail": "economy",
                                  "residential": "residential", "farmland": "agriculture",
                                  "farmyard": "agriculture", "orchard": "agriculture", "military": "infrastructure"})
    osm.loc[osm.aeroway.isin(["aerodrome", "terminal"]) | osm.military.notna(), "use"] = "infrastructure"
    osm.loc[osm.boundary.eq("protected_area") | osm.leisure.eq("nature_reserve"), "use"] = "protected"
    osm = osm[osm.use.notna()].reset_index(drop=True)
    osm.geometry = osm.geometry.make_valid()
    covered = grid.sjoin(osm[["use", "geometry"]], predicate="intersects")
    right = osm.geometry.iloc[covered.index_right.to_numpy()].array
    covered["fraction"] = shapely.area(shapely.intersection(covered.geometry.array, right)) / covered.geometry.area
    scores = covered.groupby([covered.index, "use"]).fraction.sum().unstack(fill_value=0).reindex(grid.index, fill_value=0)
    winner = scores.idxmax(axis=1).where(scores.max(axis=1) >= .07, "undeveloped")
    return winner.mask(scores.get("protected", pd.Series(0., index=grid.index)) >= .005, "protected")


def preprocess(cache):
    boundary = gpd.read_file(cache / "ne-countries.zip", where="ADM0_A3 = 'QAT'").to_crs(CRS)
    shape = boundary.geometry.union_all()
    west, south, east, north = shape.bounds
    x, y = np.meshgrid(np.arange(int(west) // 1000, int(east) // 1000 + 1),
                       np.arange(int(south) // 1000, int(north) // 1000 + 1))
    x, y = x.ravel(), y.ravel()
    grid = gpd.GeoDataFrame({"x": x, "y": y}, crs=CRS, geometry=shapely.box(x*1000, y*1000, x*1000+1000, y*1000+1000))
    grid.geometry = grid.geometry.intersection(shape)
    grid = grid[grid.geometry.area > 10000].reset_index(drop=True)
    points = grid.geometry.representative_point()
    gps = points.to_crs(4326)
    municipality = gpd.read_file(cache / "municipalities.geojson").to_crs(CRS)
    labelled = gpd.GeoDataFrame(geometry=points).sjoin_nearest(municipality[["shapeName", "geometry"]])
    grid["municipality"] = labelled[~labelled.index.duplicated(keep="first")].shapeName
    coast = gpd.read_file(cache / "ne-coast.zip", bbox=(50.1, 24.0, 52.3, 26.7)).to_crs(CRS)
    distance = points.distance(coast.geometry.union_all()) / 1000
    osm = gpd.read_file(cache / "qatar.osm.pbf", layer="multipolygons",
                        columns=["landuse", "aeroway", "military", "boundary", "leisure"]).to_crs(CRS)
    roads = gpd.read_file(cache / "qatar.osm.pbf", layer="lines", columns=["highway"]).to_crs(CRS)
    roads = roads[roads.highway.isin(["motorway", "trunk", "primary", "secondary", "tertiary"])]
    nearest = gpd.GeoDataFrame(geometry=points).sjoin_nearest(roads[["geometry"]], max_distance=4200)
    grid["access"] = np.where(grid.index.isin(nearest.index), "road corridor", "unverified")
    grid["use"] = cover(grid, osm)
    grid["flood"] = np.clip(.86 - .13 * distance, .05, .86)
    grid["sensitivity"] = np.where(grid.use.eq("protected"), 1, np.clip(.25 + .09 * (4 - distance), .16, .72))
    grid["ownership"] = "unknown"
    grid["evidence"] = np.where(grid.use.eq("undeveloped"), "no qualifying OSM cover detected", "OSM cover proxy")
    grid["status"] = np.select(
        [grid.use.eq("protected"), grid.use.ne("undeveloped"), (grid.flood <= .55) &
         (grid.geometry.area >= 950000) & ((grid.access == "road corridor") | (((grid.x // 12 + grid.y // 12) % 5) == 0))],
        ["protected", "existing use", "scenario-screened"], default="requires assessment")
    grid["area"] = grid.geometry.area / 1e6
    grid["lon"], grid["lat"] = gps.x, gps.y
    grid["id"] = [f"Q-{i:05d}" for i in range(len(grid))]
    cols = "id x y lon lat area municipality use status access sensitivity flood ownership evidence".split()
    csv_text = grid[cols].to_csv(index=False, float_format="%.6f")
    (ROOT / "data/grid.csv.gz").write_bytes(gzip.compress(csv_text.encode(), mtime=0))
    boundary.to_crs(4326)[["geometry"]].to_file(ROOT / "data/qatar_boundary.geojson", driver="GeoJSON")
    manifest = {name: {"url": url, "sha256": hashlib.sha256((cache / name).read_bytes()).hexdigest()}
                for name, url in SOURCES.items()}
    (ROOT / "data/source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{len(grid):,} cells, {grid.area.sum()/1e6:,.1f} km²")
    print(grid.groupby(["use", "status"]).size().to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.offline:
        acquire(args.cache)
    preprocess(args.cache)
