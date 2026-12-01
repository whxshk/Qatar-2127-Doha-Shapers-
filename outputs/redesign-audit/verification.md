# Redesign verification

- Python 3.12 and 3.14 each passed all 89 automated tests.
- The CLI completed the four-profile 10-year run (seed 42, `c9602f61adfad5fc`).
- The CLI completed the five-profile 100-year run (seed 42, `4a42dc2ec7b3d09a`).
- The seven one-at-a-time sensitivity runs completed under the moderate scenario and seed 42. See [the table](report.md).
- Browser checks covered the landing page at 1280 px, the guided 25-year Sustainable run and scorecard at 362 px, and the Research Lab controls. Both viewports matched the document width during inspection.
- Streamlit integration tests covered the Simple and Advanced forms, custom profiles, reset, results navigation, map year and cell inspection, paired comparison, sensitivity testing and archive generation.
- The public experiments used the rule-based policy. The live provider contract was tested through recorded-style mock responses.
