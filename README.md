# Qatar 2126 — The Land We Shape

**One country. Different priorities. A hundred years of consequences.**

Qatar 2126 is an independent exploratory thought experiment. It does not represent an official government forecast or an endorsed national development plan. Four policy profiles begin with identical geography and national conditions and experience the same scenario within each repetition. The Python engine runs annual fiscal, resource, spatial and social feedbacks. Streamlit provides the experiment controls, saved-year maps, national indicators, comparison, decision archive and export.

## Explore the app

- **Play the simulation** offers a guided, illustrated three-step run. Pick one of six visions, choose 25, 50 or 100 years, then select a world.
- **Research Lab** exposes 20 policy weights and scenario settings in collapsible groups. Save custom profiles in the session, or export settings JSON for later use. Import legacy or current JSON here.
- **Explore Results** is one scrollable story with illustrated chapters, an interactive land-use map with optional city pins, live plots and optional technical detail. A public sandbox link replays the selected run on a matching model and data version. Each city view aggregates nearby modeled cells around a public OpenStreetMap center.
- **Compare Futures** runs paired policies and one-at-a-time sensitivity tests. It retains the shared baseline, crisis events and seed.

The hero and chapter scenes are [illustrative ImageGen artwork](assets/play/README.md). Maps, charts, investment records and narrative outcomes use the simulation.

## Run locally

Run from the repository root with Python 3.12 or 3.14.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py --years 10 --minister all --seed 42 --mode sandbox
python main.py --years 100 --minister all --seed 42 --mode sandbox
python -m pytest
streamlit run app.py
```

`--minister all` selects the four primary ministers. Include Generalist and Custom explicitly when wanted.

```sh
python main.py --years 10 --minister economist environmentalist technologist humanist generalist custom --seed 42 --mode sandbox
python main.py --years 30 --minister custom --weights 30 25 15 30 --scenario adverse --frequency 5 --repeats 3
python main.py --config examples/moderate-century.json
python -m scripts.sensitivity
```

See `python main.py --help` for all controls. Output directories are named for experiment IDs. Each includes annual and comparative CSV, a decision archive, maps and prompts, provenance, a narrative report, and gzip-compressed complete JSON. Inspect the full state with `gzip -dc outputs/<id>/state.json.gz`. The public Streamlit mode requires no API key. Use **Explore a completed century run** to inspect the bundled genuine result.

## Live model experiment

Export the credential and model identifier in the shell. Use a tool-calling model and explicitly set its ID. This example schedules two attempts with the Economist.

```sh
export QATAR_AI_PROVIDER=openai
export QATAR_AI_MODEL='<tool-calling-model-id>'
# Set OPENAI_API_KEY securely outside version control.
python main.py --mode ai --minister economist --years 10 --frequency 5 --max-ai-calls 2
```

Use `QATAR_AI_PROVIDER=gemini` with `GEMINI_API_KEY`, or `compatible` with an HTTPS API base URL in `QATAR_AI_BASE_URL` and key in `QATAR_AI_API_KEY`. Live execution is disabled in Streamlit by default. A private instance can set `QATAR_STREAMLIT_AI=true` and the model/provider credentials. The public app caps sandbox runs at 800 annual cycles and the opt-in AI interface at 12 calls per experiment. Keep the opt-in off on public hosting. The CLI checks that its call budget covers every scheduled decision before starting. A live failure is recorded in the audit and results in no policy decision for the failed cycle.

## Publish with GitHub and Streamlit Community Cloud

1. From this prepared checkout, confirm that `git remote -v` points to `https://github.com/whxshk/Qatar-2127-Doha-Shapers-.git`. Authenticate via GitHub CLI or an existing credential helper with repository write access, then run `git push -u origin main`.
2. Sign into [Streamlit Community Cloud](https://share.streamlit.io/) with your GitHub account. Select **Create app**, then **Yup, I have an app**.
3. Enter repository `whxshk/Qatar-2127-Doha-Shapers-`, branch `main`, and main file `app.py`. In **Advanced settings**, choose Python 3.12. Public sandbox deployment requires no secrets.
4. Select **Deploy**, open the actual URL assigned by Streamlit, run a ten-year rule-based experiment, and verify the saved-year map, comparison and downloads. [Streamlit deployment documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app)

The app caches only the immutable example and grid. Visitors' working results and generated download archives are stored in their Streamlit session and can be exported without permanent server storage.

## Repository layout

| Path | Purpose |
| --- | --- |
| `main.py`, `app.py` | CLI and Streamlit entry points |
| `qatar/` | Configuration, policy, geography, scenario, national engine and reporting modules |
| `data/` | Initial conditions, catalogue, geography, data provenance and source fingerprints |
| `scripts/` | Data acquisition, catalogue generation and sensitivity analysis |
| `tests/` | Engine, data, export, API contract and Streamlit integration tests |
| `examples/`, `outputs/` | Reproducible settings and genuine run artifacts |
| `METHODOLOGY.md`, `DATA_LICENSES.md` | Equations, limitations, data rights and attribution |

To refresh the geographic data, run `python scripts/prepare_data.py --cache .cache/geography`. Use `--offline` when all input files already exist. The OpenStreetMap source is a rolling snapshot and future downloads may change results. Published experiments use the checked-in grid and record its hash. To edit the project catalogue, update and run `python scripts/build_catalogue.py`.

For interpreting an experiment, see [methodology](METHODOLOGY.md), [policy weights and supported assumptions](POLICY_FRAMEWORK.md), [the simulation audit](SIMULATION_AUDIT.md), [sources](data/provenance.json), and [data licensing](DATA_LICENSES.md).

The [revision 2.0 century report](outputs/4a42dc2ec7b3d09a/report.md) and [controlled sensitivity results](outputs/redesign-audit/report.md) accompany the redesigned app. The [original 1.1 century archive](outputs/c056f3bc3b06ef85/report.md) and [verification record](outputs/verification.md) remain available.

The [utility calibration and benchmark](UTILITY_CALIBRATION.md) documents the official historical data and demand checks for model 2.1.
