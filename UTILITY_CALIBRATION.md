# Qatar utility calibration · model 2.1

The utility layer uses a versioned [Qatar Open Data snapshot](data/utility_history.json) with source links and retrieval date. It provides a measurable check on demand and a firmer basis for supply assumptions. National GDP, society and project catalogue estimates retain their previous scenario assumptions.

## What the historical check measured

The model used 2019–2021 to fit candidate coefficients and compared predictions with the 2022 and 2023 observations, using observed population. This is a conditional benchmark of three annual equations. It uses no simulated projects and does not check century-scale outcomes. Electricity uses net distribution as a proxy for served demand. Water uses authorized potable-network consumption. Peak measures the highest annual system load.

| Indicator | Legacy mean absolute error | 2.1 evaluation | Last observation carried forward |
| --- | ---: | ---: | ---: |
| Electricity net distribution, TWh | 1.29 | 1.29 | 3.69 |
| Potable-network water, million m³ | 109.27 | 52.40 | 5.06 |
| Annual electricity peak, GW | — | 0.23 | 0.73 |

The candidate fitted electricity rate yielded 1.79 TWh mean absolute error. Version 2.1 retains the previous 17 MWh per resident coefficient based on this comparison. That choice used the evaluation results, so the electricity numbers do not represent an independent test of a selected model. The potable-water equation preserves a population response for scenarios, although the frozen 2021 level fit these two years better. The peak equation used the existing electricity coefficient and an estimated conversion from annual net distribution to peak load. There are only two evaluation years.

To reproduce the table, use `python -m scripts.backtest_utilities --csv outputs/utility-backtest/validation.csv`. The released utility coefficients are refit using the five complete years for the water and peak equations. Exact annual observations, including partial series of later years, are in the snapshot. The refresh command is `python -m scripts.fetch_utility_history --as-of YYYY-MM-DD`. Updating the snapshot changes new model input fingerprints.

## What the simulation does differently

- **Electricity:** Annual net energy and summer peak capacity have separate checks. Overall coverage is the smaller of their ratios. The annual capacity proxy starts from 2023 delivered electricity plus 10% headroom. The peak proxy starts from 2022 reported installed capacity with 98% availability, plus a modeled solar contribution. New solar has a 25% capacity factor and a 15% dependable peak credit used to translate TWh into GW. Storage adds modeled peak capacity only. It uses a conversion of 0.30 GW per catalogue energy unit and still incurs its recorded electrical load. These are scenario coefficients. They do not represent hourly dispatch, planned outages, or actual storage duration.
- **Water:** Potable demand uses the fitted per-resident rate. Supply starts from the sum of 2024 plant contracts, converted from million imperial gallons per day to annual million cubic metres. It applies 93% assumed availability and the observed 2023 delivery fraction. Reclaimed supply starts from reported 2023 use. Reclaimed water can support the agriculture proxy and has a separate demand proxy scaled by population. Direct potable coverage excludes reclaimed water. 2025 gross production provides a separate reference for scale. The model has no reservoir operations, aquifer balance or local distribution network.
- **Projects:** Approvals screen separately for annual energy, peak power and potable water headroom. The resource screens still use the current event and a simple projected-demand path. The ranking gives storage a peak benefit and distinguishes reclaimed-water benefits from potable supply. Project costs, construction dates, operating loads and capacity contributions retain prototype assumptions.
- **Reproduction:** New runs use 2.1. Existing 2.0 share links replay the earlier utility equations with their earlier input fingerprint. For a standalone 2.0 configuration, use `"utility_model": "legacy"`. For a 2.0 configuration manifest with a top-level revision, the command-line runner selects the earlier equations automatically.

Sources are the Qatar Open Data series for [population and electricity](https://www.data.gov.qa/explore/dataset/population-and-electricity-supply-statistics/), [annual peak load](https://www.data.gov.qa/explore/dataset/maximum-and-minimum-system-load-mw/), [installed electricity capacity](https://www.data.gov.qa/explore/dataset/electricity-and-peak-load/), [potable production](https://www.data.gov.qa/explore/dataset/total-annual-water-production-by-year/), [the national water balance](https://www.data.gov.qa/explore/dataset/water-production-abstraction-losses-and-uses/) and [contracted potable capacity](https://www.data.gov.qa/explore/dataset/contracted-capacities-by-independent-power-and-water-producers-ipwp/). The historical observations are credited to KAHRAMAA and the National Planning Council, as recorded on the portal.
