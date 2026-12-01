# Data and attribution

- Made with Natural Earth. The national boundary and coastline are public domain. See [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/).
- Municipality polygons are from the Qatar Open Data Portal via geoBoundaries gbOpen and are provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The preprocessing associates each model cell with an original or nearest municipal polygon. Cite [geoBoundaries](https://www.geoboundaries.org/) and the [State of Qatar Open Data Portal](https://www.data.gov.qa/).
- © OpenStreetMap contributors. The model's geographic database `data/grid.csv.gz`, and geographic baseline included in state exports, are provided under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) with upstream attribution. The checked-in grid is the machine-readable derivative used to create the maps. The OSM input was distributed by [OpenStreetMap France](https://download.openstreetmap.fr/extracts/asia/). See [OpenStreetMap copyright and attribution](https://www.openstreetmap.org/copyright). Maps also include the OSM attribution.
- The software LICENSE applies to the original code. Observed and synthetic sources and their limitations are itemized in `data/provenance.json`. Exact input hashes are in `data/source_manifest.json`.

## City explorer

The included `data/city_centers.json` contains 11 city and town nodes from the same OpenStreetMap Qatar extract used for the grid. Source node IDs include [Doha](https://www.openstreetmap.org/node/1676664890), [Lusail](https://www.openstreetmap.org/node/1736113516) and [Al Wakrah](https://www.openstreetmap.org/node/1363470272). © OpenStreetMap contributors, licensed under ODbL. Reproduce the curated extraction with `python scripts/prepare_cities.py path/to/qatar.osm.pbf`.

The explorer assigns each modeled grid cell to the nearest listed center within 15 km, using a local latitude/longitude distance approximation. Cells farther away are kept in a separate outside-city group. These areas are analytical groupings. Project counts use the first cell in each project footprint and do not estimate real-world city totals.

## Utility history

`data/utility_history.json` records observations published by KAHRAMAA and the National Planning Council on the State of Qatar Open Data portal. Its source URLs and retrieval date are recorded in the snapshot. See [utility calibration](UTILITY_CALIBRATION.md) for credits, interpretation and the download procedure.
