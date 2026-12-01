# Policy framework and assumptions

Revision 2.0 uses 20 distinct objective scores. Both app modes use the same decision engine. The Public Sandbox ranks the project's normalized score vector against the chosen priorities, then applies shared service, budget, site and resource constraints. The live AI mode receives the same normalized weights and remains subject to the engine's feasibility checks.

## Weights

Every catalogue dimension is divided by its largest absolute coefficient across catalogue projects, producing scores between −1 and 1. Weights sum to 1. Every weight influences ranking. Regional weight also changes how candidate sites are ordered when its normalized share is at least 4.5%, by preferring municipalities with fewer active or committed projects before rotating ties.

The table gives exact preset weight formulas for **each objective** in its original family. The “other visions” column applies to all primary visions outside the matched family.

| Original family | Objectives in family | Matched vision | Weight per objective in matched vision | Weight per objective in other primary visions |
| --- | ---: | --- | --- | --- |
| Economy | 4 | Prosperous | 55% ÷ 4 | 15% ÷ 4 |
| Environment | 5 | Sustainable | 55% ÷ 5 | 15% ÷ 5 |
| Innovation | 2 | Innovative | 55% ÷ 2 | 15% ÷ 2 |
| Wellbeing | 9 | People-first | 55% ÷ 9 | 15% ÷ 9 |

Balanced gives each dimension exactly 5%. Legacy four-weight custom settings divide each family share equally among the family's objectives. If all 20 weights are zero, the setup falls back to equal weights. Simple mode divides each of its eight priorities among the linked objectives, then normalizes. See `qatar/objectives.py` for that mapping.

## Objective mapping

The investment fields are synthetic engineering proxies. The indicator column shows a way to inspect the effects after a run. Sharing an output driver across dimensions does not mean two indicators are independent. The ranking partitions the main output, innovation and equity coefficients across their sibling dimensions. Solar output has separate emissions-displacement and firm-supply contributions, which represent different questions about the same project. Fiscal effects include capital recovery and maintenance, with the tax-yield contribution intentionally smaller than output.

| Objective | Preset family | Scoring driver | Representative top projects | Inspect in results |
| --- | --- | --- | --- | --- |
| Economic growth | Economy | Incremental real output after its diversification and enterprise portions | Trade and logistics hub, Advanced manufacturing | Real GDP and GDP per resident |
| Economic diversification | Economy | Growth outside petrochemicals and logistics concentration | Advanced manufacturing, Business services district | Non-hydrocarbon GDP share |
| Fiscal sustainability | Economy | Conservative tax yield net of project maintenance and capital recovery | Advanced manufacturing, Trade and logistics hub | Debt, arrears and future maintenance |
| Entrepreneurship and private-sector development | Economy | Business, tourism and industry jobs proxy | Advanced manufacturing, Trade and logistics hub | Employment and enterprise-sector assets |
| Healthcare | Wellbeing | Added healthcare capacity | Regional hospital, Primary care network | Health coverage |
| Education and human capital | Wellbeing | Added education capacity | Applied science university, Public schools | Education coverage |
| Housing affordability | Wellbeing | Housing capacity and affordability-designated housing investments | Affordable housing district, Mixed-income housing | Housing coverage |
| Social wellbeing and equitable access | Wellbeing | Equity effects outside the housing, mobility and culture proxies | Metro extension, Public schools | Equitable access proxy |
| Biodiversity and conservation | Environment | Habitat effects and restoration of protected land | Wetland restoration, Desert habitat reserve | Biodiversity and protected area |
| Carbon emissions reduction | Environment | Conventional electricity displaced by incremental renewables, net of electricity demand | Utility solar, Desert habitat reserve | Electricity emissions proxy |
| Climate adaptation and resilience | Environment | Project resilience effects | Drainage improvements, Wetland restoration | Climate resilience |
| Water security | Environment | Net potable and recycled water capacity | Efficient desalination, Water recycling | Water coverage |
| Food security | Wellbeing | Domestic food capacity | Hydroponics cluster, Greenhouse network | Food security and import needs |
| Energy independence and reliability | Environment | Firm supply plus part of renewable output, net of demand | Grid efficiency upgrade, Utility solar | Electricity coverage and renewable share |
| Research and development | Innovation | Research-designated portion of innovation capacity | Applied science university, Applied research laboratory | Innovation and research asset mix |
| Technological advancement | Innovation | Technology deployment portion of innovation capacity | Technology park, Startup incubator | Innovation and deployment asset mix |
| Public transportation and mobility | Wellbeing | Residents served by incremental transport capacity | Metro extension, Electric bus network | Transport access |
| Cultural heritage and national identity | Wellbeing | Arts, libraries and museums as a proxy for cultural provision | Cultural and visitor district, Community arts and libraries | Cultural provision proxy |
| Urban livability and community spaces | Wellbeing | Community and public-realm equity benefits | Affordable housing district, Community arts and libraries | Equitable access and mobility |
| Balanced regional development | Wellbeing | Land footprint outside the most invested municipalities | Desert habitat reserve, Affordable housing district | Asset locations by municipality |

## Scenario controls

The Research Lab displays the supported ranges, defaults, units and explanation for every option. Percentages are stored as fractions. A multiplier of 1 preserves the baseline relationship. Imported legacy settings expand to these defaults and are re-evaluated with the current engine.

| Controls | Where changes take effect |
| --- | --- |
| Tax shares, productivity, trend growth, real reserve return, debt and reserve limits | Annual GDP and public accounts. Project approvals protect the cash reserve and apply a financing gate four percentage points below the borrowing ceiling. |
| Construction trend, development costs, recession frequency and severity | Annual cost tape, capital commitments, trade, migration, food prices and recession debt interest. |
| Migration, participation and service demand | Population, employment, housing feedback and access. The welfare gate reserves eligible approvals for service-enhancing projects below the configured threshold. |
| Warming, coastal stress, extreme weather, restoration | Event tape, drought or water exposure proxy, biodiversity, and site feasibility. The protected-area goal boosts conservation projects while the country is below target. |
| Clean-share threshold and coastal exposure ceiling | Approval rules for additional electricity loads and mapped site exposure. |
| Legacy supply, demand, renewables, storage, desalination, recycling, food productivity and prices | Flow accounts, affordability and projected utility headroom. |
| Housing capacity, scale, lifespan, maintenance and mobility | Land use, operating service, retirements, costs and long-run liabilities. |
| Agricultural land allowance | Caps farm-project allocation across active and committed screened cells. |
| Risk tolerance and long-term investment orientation | Project scoring and size selection. Higher risk tolerance reduces the cost penalty and favors larger scale. Longer orientation favors longer useful life and reduces emphasis on rapid opening. |

Electricity emissions are a partial proxy. The engine takes electricity served by the conventional part of the mix and multiplies it by 0.4 Mt CO₂e per TWh. Cultural provision is the output-adjusted footprint of operational museum and cultural projects. Infrastructure access is the weighted housing, healthcare, education and transport coverage index. Resource security uses the lower of electricity and water coverage. Debt share is outstanding debt divided by real GDP.

## Unsupported or represented through proxies

- Sea-level rise is represented by a dimensionless coastal stress pathway. Elevation, meters of sea-level rise and engineering flood defenses are outside the spatial model.
- Groundwater extraction needs an aquifer, recharge and withdrawal model. The Research Lab does not offer a groundwater control.
- Emissions cover modeled electricity generation only. The clean-share approval rule is a proxy for a broader climate constraint.
- Heritage and identity use modeled cultural facilities. Parcel-level archaeology, cultural impact and statutory heritage zones are outside the map.
- Housing capacity is a density and affordability proxy. The model has no rent, house prices or construction regulation by parcel.
- Municipality-level allocation supports regional comparison. Population and service flows remain national, so the engine does not measure regional or household inequality.
- Asset approvals, construction, operation and retirements are observable. There is no automatic cancellation, refinancing market, legacy infrastructure retirement or forced replacement.
- The exploration cut-off requires new projects to open by the final year. It does not imply an economy would stop investing in that year.
