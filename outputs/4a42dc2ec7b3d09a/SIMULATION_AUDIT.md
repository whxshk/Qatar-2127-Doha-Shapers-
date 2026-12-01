# Simulation audit

The original century archive is preserved as `outputs/c056f3bc3b06ef85`. This allows the published 1.1 results to be inspected alongside the current 2.0 model.

## What happened to the Economist in 2126?

The archived run has **51 operating assets, zero scheduled or building assets and QAR 0.0 billion in annual capital payments**. It also has QAR 12.059 billion in annual maintenance and QAR 164.009 billion in future maintenance. The last approved project was recorded in 2118. The record contains rejected proposals through 2121 and no proposals for the final year. Eighty projects had reached the end of their modeled life.

The 1.1 engine explicitly required projects to open by the end of the run. The weighted policy also filtered commissioning dates before emitting a proposal. Capital invoices are spread across construction years and stop before opening. These rules explain the empty final ledger and zero final-year capital payments. The filters are not concealing 2126 approvals. Annual decisions were scheduled, and the model still had screened land and public cash. Across the archived Economist run, projected electricity and water headroom were the two most frequent rejection reasons.

Revision 2.0 records the annual decision status, distinguishes the end-of-run commissioning limit from an unscheduled decision, and shows maintenance beside capital spending. Retired sites are released. A policy can make a later investment that replaces capacity, but replacement is not automatic.

## Scale and interpretation

In the archived moderate case, the Economist's GDP rose from QAR 815 billion to QAR 2,318 billion in 100 years, an implied average real growth rate of roughly 1.05% per year. That is the outcome of the assumed productivity, population, sector transition and capacity formulas. The model has not been fitted against a long historical time series.

The archived quality-of-life peaks were 90.6 for the Economist, 94.3 for the Environmentalist, 91.1 for the Technologist and 96.5 for the Humanist. This index combines separate 100% coverage limits and can compress differences near saturation. Biodiversity and innovation can reach their upper bounds.

Controlled tests and observed results from revision 2.0 are recorded in the release audit outputs.

The five matched revision 2.0 portfolios differed in their investment mixes. In the moderate seed-42 century, GDP ranged from QAR 1,814.1 billion (People-first) to QAR 2,369.7 billion (Sustainable). Sustainable reached 100 on biodiversity and innovation, so those indices cannot distinguish larger improvements at that boundary. The Moderate Economist ended with 51 electricity and 56 water shortfall years. Changing growth to 2% increased these to 89 and 92 years.

Reducing only the non-hydrocarbon tax share from 18.5% to 5% generated a peak QAR 6,834.0 billion of arrears. This severe 100-year accumulation demonstrates the financing constraint and also highlights a limit of the model, which has no restructuring or fiscal policy response. Adding one percentage point of annual productivity growth more than doubled final GDP under the same seed. The maintenance-cost sensitivity changed maintenance liabilities even when GDP and output-based scores were unchanged.

A one-weight-at-a-time test showed that each of the 20 objectives changes the approved portfolio relative to equal weights. Separate tests exercise each of the 41 editable assumptions through event tapes, annual indicators, plant and infrastructure output, or approval rules. These demonstrate model wiring under controlled test conditions. They do not establish that every parameter must affect every run.

- [Paired 100-year results](outputs/4a42dc2ec7b3d09a/report.md)
- [Controlled sensitivity table](outputs/redesign-audit/report.md)
