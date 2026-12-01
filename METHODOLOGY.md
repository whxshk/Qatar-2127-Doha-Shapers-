# Model methodology

Qatar 2126 is an independent exploratory thought experiment. It does not represent an official government forecast or an endorsed national development plan. Its question is how different definitions of progress change the use of the same land under the same modeled constraints.

## Geography and evidence

The checked-in grid contains 11,465 cells and approximately 11,141 km² of clipped land in UTM zone 39N (EPSG:32639). Full cells are 1 × 1 km. Coastal fragments larger than 0.01 km² are retained for reporting. Developments require contiguous cells with at least 0.95 km² of land each. The material area difference from the UN national reference reflects the cartographic source and its coastline representation. This is a model grid, unsuitable for surveying.

The Natural Earth outline and coastline, Qatar Open Data municipality polygons via geoBoundaries, and the OpenStreetMap France Qatar extract underpin the grid. OpenStreetMap polygons provide proxies for developed, agricultural and protected cells, and mapped main roads provide a 4.2 km proximity proxy for logistics access. Multiple overlapping polygons can inflate classified coverage. The scenario screen also uses coast distance, cell area and an explicit synthetic inland rule for remote opportunities. Coast exposure is `clamp(0.86 − 0.13 × coast_distance_km, 0.05, 0.86)`. Habitat sensitivity is 1 in mapped conservation cells and elsewhere declines as distance from the coast increases. The model blocks development on mapped protected cells, existing land use and all land requiring assessment. It also blocks overlapping commitments and unsuitable anchor sites. These rules provide experimental screening. Legal approvals, parcel ownership, utility connections and protection coverage require separate empirical work.

The source registry gives provenance, date, units, confidence and limitations. The source manifest fingerprints the input snapshots. National figures use an estimated 2026 starting state informed by historical population and GDP references. Financial balances, utility capacities, costs and engineering effects are scenario assumptions. Data rights and attribution are documented in DATA_LICENSES.md.

## Time, units and construction

2026 is a shared initial snapshot. The 100 annual transitions run from 2027 through 2126. Financial quantities are in billions of constant 2026 QAR, except GDP per capita in thousands of QAR. Population, employment and service capacities are in millions. Electricity is in TWh/year, water in million m³/year and food in million tonnes/year.

Each decision specifies a catalogue type, an anchor site, a scale between 1 and 3, and a start delay. The model reserves cash and a connected footprint when it approves the proposal. A project starts in the following year plus any requested delay. Construction takes the catalogue duration plus scale minus one year. Cash moves into escrow at approval and leaves in equal construction instalments. Scope and budget are fixed at approval. A seeded 0.88–1.12 productivity multiplier applies to every commissioned asset, followed by 0.9% annual capacity depreciation. Recurring maintenance and consumption start at commissioning, and retirement releases the footprint. A retired simulated reserve returns to the baseline classification. Major legacy capacities are held structurally constant, and individual pre-2026 assets and their replacement are outside this prototype.

The asset portfolio carries undiscounted remaining recurrent obligations. Commissioning beyond the experiment end is disallowed. Project replacement can occur through later investment decisions at available sites. Novel projects use all engineering parameters of a recognized analogue plus an 11% capital contingency. Projects without a recognized analogue are rejected.

## National equations

The implementation in `qatar/economy.py`, `qatar/engine.py`, `qatar/events.py` and `qatar/policy.py` is the executable specification. Key relationships and units follow.

| Quantity | Annual relationship |
| --- | --- |
| Population | Previous population × (1 + clipped net growth). Net growth includes 0.4% natural increase, trend migration, the scenario migration shock, 0.015 percentage points per prior wellbeing point above 72, and a penalty for prior housing shortfall. |
| Hydrocarbon value added | Initial value × (1 − transition rate) raised to the years since 2026 × current energy price factor. |
| Non-hydrocarbon value added | Trend productive base plus operational project contributions, multiplied by the smaller of 1 and utility supply-to-demand ratios. Trend growth adds 1.2%, 48% of population growth, trade and productivity shocks, and a small bounded innovation effect. |
| GDP, GDP per capita and diversification | Sector sum, GDP divided by population after unit conversion, and the non-hydrocarbon share of GDP. |
| Employment | Population × (0.58 + bounded trade shock) plus project jobs, with a ceiling of 66% of residents. |
| Electricity and water demand | Population × per-person requirement × autonomous efficiency × heat pressure, plus full loads from commissioned assets. Baseline requirements are 17 MWh and 247 m³ per modeled resident per year. Demand intensity declines 0.25 percentage points per year to 70% of the baseline. |
| Electricity supply | Legacy electricity less baseline renewables, plus renewable capacity scaled by the current technology factor, plus the reliable supply-equivalent contribution of grid and storage investments. |
| Water supply | Baseline supply excluding recycling, plus recycling and new supply, reduced in flood years by 5.5% × (1 − resilience/100). |
| Housing, healthcare, education and transport | Baseline capacities plus depreciated operational capacity. Accessibility saturates when capacity meets total population. |
| Food | Demand is 0.74 tonnes per resident. Local output is constrained by the water coverage ratio. Imports cover the residual need subject to a price-based affordability factor. |
| Revenue | 52% of hydrocarbon and 18.5% of non-hydrocarbon modeled value added. |
| Essential cost | QAR 58 bn plus 27 bn per million residents plus 9 bn per million tonnes of residual food import need times the current food price index. |
| Finance | Senior obligations are essential cost, 3.2% debt interest (4.0% in recession), and operating maintenance. Deficits draw reserves and then debt within a 72%-of-GDP financing limit. Unfunded obligations accrue as arrears. Surpluses pay down arrears and repay up to 15% of remaining surplus as principal. Net financial assets equal cash plus escrow less debt and arrears. |
| Capital approval | Gross commitments are limited by the configured annual envelope times the decision interval, truncated at the run horizon and constrained by uncommitted cash. Approved capital is moved to escrow. Debt above 68% of GDP, arrears, insufficient modeled power/water headroom, a cash floor of 25% of essential annual costs, and incremental recurrent obligations above the operating limit can block new projects. Approval uses observed demand and known commitments rather than the future event tape. |

## Indicator definitions

| Indicator | Definition |
| --- | --- |
| Energy and water security | Simulated supply divided by demand × 100. A reading below 100% signals a service shortfall. |
| Renewable share | Renewable electricity divided by total modeled electricity supply × 100. |
| Food security | The share of food needs met by domestic supply and affordable imports. Imports are discounted by up to the reciprocal of the price index times 0.9. |
| Equity | Bounded score beginning at 62, increased by access-oriented investments and reduced by housing shortfall. It measures modeled capacity and does not measure income or spatial inequality. |
| Innovation | Bounded proxy formed from decaying baseline and the sum of operational research/innovation capacity contributions. |
| Biodiversity | Bounded baseline plus project effects and newly protected area, minus time, heat and flood pressures. It measures no individual species. |
| Climate resilience | Bounded baseline plus project resilience contributions, reduced by heat and flood events. |
| Quality of life | 43% access to housing (29% of access), healthcare (25%), education (24%) and transport (22%); 12% each capped energy, capped water and food security; 14% equity; 7% resilience. All components are normalized to 0–100. |
| Protected land | Area currently classified as protected across the baseline and commissioned restoration/reserve projects. |

## Experimental design and limitations

Economist, Environmentalist, Technologist and Humanist use 55% weight for their primary objective and 15% each for the other three. Generalist uses equal weights. Custom weights are normalized. Sandbox scoring divides weighted catalogue effects plus common service pressure incentives by a cost, lead-time and portfolio concentration penalty. The candidate selector rotates across municipalities. It is a greedy portfolio heuristic that can miss viable alternatives.

The paired event tape is indexed by the seed and repetition. It contains probabilistic recession, extreme heat and flood indicators, plus hydrocarbon price, trade, migration, food price, construction cost, renewables, heat and productivity. Optimistic, moderate and adverse settings vary shock intensity and climate trends. The minister receives only the current event and completed simulation history, even though the runner generates the tape in advance. A real language model can still carry knowledge from training. The system instructs it to use the 2026 evidence and simulated past. Literal removal of outside knowledge is outside the capabilities of a prompt.

AI mode calls an explicitly configured OpenAI-compatible provider supporting function tools. The archive preserves the requested model, request body, provider response, usage, rejected proposals and errors. Failed model calls advance the same engine without a substitute policy decision. Exact live replay requires the saved response archive and may vary if the provider is invoked again.

Macro behavior, welfare, biodiversity and climate are stylized. Demand can exceed supply, composite scores can hit ceilings, and the simple model can produce outsized fiscal balances over a century. The investment weights and cost curves are research settings. GDP is a simulated productivity path whose variation can be dominated by trend growth and resource capacity. Individual infrastructure graphs, utility network operation, empirical enforcement, detailed demographics, distributional outcomes and an out-of-sample historical calibration are outside this implementation. See the saved sensitivity report for observed limitations in the executed runs.

## Reproduce

Run `python main.py --config examples/moderate-century.json --mode sandbox`. Use `python -m scripts.sensitivity` for paired alternate assumptions. Pin the Python environment and retain the configuration and input fingerprints when comparing runs. See README.md for installation and deployment.

## Revision 2.0

The national-flow equations above describe the original baseline and the default values carried forward. The current [policy framework](POLICY_FRAMEWORK.md) documents the 20-priority ranking, editable terms, added proxies and which parts of the model they change. The [simulation audit](SIMULATION_AUDIT.md) distinguishes original archived results from current experiments and explains the final-year commissioning rule. The legacy 1.1 archive retains its historical four-weight results.

## Utility model 2.1

The [utility calibration and benchmark](UTILITY_CALIBRATION.md) supersede the older utility flow assumptions above for new runs. They document historical accuracy checks, the annual-versus-peak electricity distinction, the potable-versus-reclaimed water distinction, and the capacity proxies still in use. Version 2.0 links continue to replay against their original equations.

## Project planning in 2.2

The public policy checks feasibility before submitting a project, tries smaller scales, and can delay construction so that already committed utility projects open in time. The engine tests utility headroom for up to six operating years at commissioning. After that, continuing service depends on later investment and the projected retirement of existing assets.

A capacity project may proceed during a shortage if it reduces the sum of relative annual power, peak power and potable-water shortfalls. During this check its added load on any one service is capped at 1% of projected demand. This is a scenario rule for breaking power–water deadlocks. Budget, land, clean electricity and other approval rules still apply. Planning screens and submitted rejections are recorded separately. Existing 2.0 and 2.1 links keep their original behavior.

## Biodiversity and innovation in 2.3

The previous model added project contributions directly to index values and clipped the result at 100. In the seed-42 optimistic technology run, that hid differences in 42 biodiversity years and 49 innovation years. The new response converts a positive contribution `x` to `H × x / (H + x)` points, where `H` is the gap between the reference level and 100. Half that gap is recovered when contributions equal the gap. Innovation uses the remaining inherited capacity as its reference. Biodiversity groups positive habitat effects with the protected-area contribution and subtracts habitat damage and climate pressure separately. Its reference is the starting biodiversity proxy. Project effects, the response curve and the initial index values are scenario assumptions without historical calibration. The existing GDP growth equation uses the revised innovation index, so GDP can change along with it. Versions 2.0 through 2.2 remain available for replay.
