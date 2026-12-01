import base64
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from qatar.cities import COUNTRYSIDE, assign_cells, city_map_data, city_snapshot
from qatar.config import Config, START
from qatar.engine import MODEL_REVISION, run_experiment
from qatar.policy import SandboxPolicy
from qatar.share import PARAM, decode_share, encode_share, inputs_key, share_url


@pytest.fixture(scope="module")
def example():
    settings = Config(years=25, ministers=("custom", "generalist"), scenario="adverse", repeats=2,
                      policy_weights=(0, 0, 0, 0, 1) + (0,) * 15, minister_name="Qatar 2051")
    return run_experiment(settings, SandboxPolicy())


def test_city_projection_matches_grid_and_asset_totals(example):
    geo = example["geography"]
    places, boundary = city_map_data()
    assert len(places) == 11
    assert "Doha" in [place["name"] for place in places]
    assert boundary["type"] == "FeatureCollection"
    lookup = assign_cells(geo, places)
    assert len(lookup) == len(geo) and COUNTRYSIDE in lookup.values()
    run = example["runs"][0]
    origin = city_snapshot(geo, places, lookup, run, START)
    assert all(place["changed"] == 0 and not place["projects"] for place in origin.values())
    final = city_snapshot(geo, places, lookup, run, 2051)
    assert sum(len(area["projects"]) for area in final.values()) == run["annual"][-1]["operating"]
    assert sum(sum(area["area"].values()) for area in final.values()) == pytest.approx(sum(cell["area"] for cell in geo))
    assert any(area["changed"] > 0 for area in final.values())


def test_custom_share_link_recreates_selected_repetition(example):
    selected = example["runs"][2]
    token = encode_share(example, selected)
    url = share_url("https://qatar.test/sandbox/?private=example#result", token)
    assert parse_qs(urlsplit(url).query) == {PARAM: [token]}
    config, key = decode_share(token)
    assert key == inputs_key(example)
    assert config.mode == "sandbox" and config.ministers == ("custom",) and config.repeats == 2
    reproduced = run_experiment(config, SandboxPolicy())["runs"][-1]
    assert reproduced == selected


@pytest.mark.parametrize("bad", ("uneven!", "a" * 4097,
                                  {"mode": "ai"}, {"repeats": 6}, {"ministers": ["custom", "generalist"]}))
def test_unsafe_or_excessive_replay_settings_are_rejected(bad):
    if isinstance(bad, dict):
        raw = json.dumps([MODEL_REVISION, "a" * 16, bad]).encode()
        bad = base64.urlsafe_b64encode(raw).decode()
    with pytest.raises(ValueError, match="invalid"):
        decode_share(bad)
