"""Extract the city centers used by the explorer from the project's Qatar OSM snapshot."""
import argparse
import json
from pathlib import Path

import geopandas as gpd

PLACES = {
    "1676664890": "Doha",
    "1736113516": "Lusail",
    "2189253861": "Al Rayyan",
    "1363470272": "Al Wakrah",
    "1227115978": "Al Khor",
    "3930895157": "Dukhan",
    "1363444750": "Mesaieed",
    "1474049663": "Al Shahaniya",
    "1474146066": "Al Ruwais",
    "2189240942": "Umm Salal Muhammad",
    "1664865661": "Ras Laffan",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    args = parser.parse_args()
    points = gpd.read_file(args.pbf, layer="points", where="place IN ('city','town')").set_index("osm_id")
    places = [
        dict(name=name, osm_id=node, lon=round(points.loc[node].geometry.x, 6),
             lat=round(points.loc[node].geometry.y, 6), kind=points.loc[node]["place"])
        for node, name in PLACES.items()
    ]
    path = Path(__file__).resolve().parents[1] / "data" / "city_centers.json"
    path.write_text(json.dumps(places, indent=2) + "\n")


if __name__ == "__main__":
    main()
