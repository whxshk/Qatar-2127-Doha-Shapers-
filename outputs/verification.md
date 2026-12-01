# Local verification

Verification was run on 1 December 2026.

| Check | Actual result |
| --- | --- |
| `pip install -r requirements.txt` | Installed with Python 3.12.13 |
| `python -m pytest -q` | 23 passed on Python 3.12.13 |
| `python -m pytest -q` | 23 passed on Python 3.14.6 |
| Ten-year required CLI command, seed 42, four primary ministers | Completed, experiment `1b3aae55908e44a3` |
| Ten-year CLI run, seed 42, all six profiles | Completed, experiment `10524f989e2dc55a` |
| 100-year CLI run, seed 42, four primary ministers | Completed, experiment `c056f3bc3b06ef85` |
| Six sensitivity cases, two repetitions, four ministers | 48 completed century runs |
| `streamlit run app.py` | Local health endpoint returned `ok`. A browser loaded the saved century result and rendered its 2126 land-use map. Streamlit integration tests covered a fresh run and all result views. |
| Live AI CLI check | Exited at credential validation. Provider approval, schema rejection and outage behavior were tested through simulated provider transports. |

See the experiment directories for data and maps. All executed experiments used the rule-based sandbox.
