import base64
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from qatar.cities import COUNTRYSIDE, assign_cells, city_centers, city_grid_positions, city_snapshot
from qatar.config import Config, START
from qatar.engine import MODEL_REVISION, run_experiment
from qatar.play_ui import city_pins, project_pins
from qatar.policy import SandboxPolicy
from qatar.results import PALETTE
from qatar.ui_components import land_use_figure
from qatar.share import PARAM, decode_share, encode_share, inputs_key, share_url


@pytest.fixture(scope="module")
def example():
    settings = Config(years=25, ministers=("custom", "generalist"), scenario="adverse", repeats=2,
                      policy_weights=(0, 0, 0, 0, 1) + (0,) * 15, minister_name="Qatar 2051")
    return run_experiment(settings, SandboxPolicy())


def test_city_projection_matches_grid_and_asset_totals(example):
    geo = example["geography"]
    places = city_centers()
    assert len(places) == 11
    assert "Doha" in [place["name"] for place in places]
    lookup = assign_cells(geo, places)
    assert len(lookup) == len(geo) and COUNTRYSIDE in lookup.values()
    run = example["runs"][0]
    origin = city_snapshot(geo, places, lookup, run, START)
    assert all(place["changed"] == 0 and not place["projects"] for place in origin.values())
    final = city_snapshot(geo, places, lookup, run, 2051)
    assert sum(len(area["projects"]) for area in final.values()) == run["annual"][-1]["operating"]
    assert sum(sum(area["area"].values()) for area in final.values()) == pytest.approx(sum(cell["area"] for cell in geo))
    assert any(area["changed"] > 0 for area in final.values())


def test_land_map_uses_saved_year_and_aligns_city_centers(example):
    geo, run = example["geography"], example["runs"][0]
    asset = next(asset for asset in run["assets"] if asset["opens"] <= 2051 < asset["retires"])
    cell = next(cell for cell in geo if cell["id"] == asset["cells"][0])
    baseline = land_use_figure(geo, run, START)
    final = land_use_figure(geo, run, 2051)
    heatmap = final.data[0]
    x, y = heatmap.x.index(cell["x"]), heatmap.y.index(cell["y"])
    assert heatmap.type == "heatmap"
    assert heatmap.z[y][x] != baseline.data[0].z[y][x]
    assert list(PALETTE.values())[int(heatmap.z[y][x])][0] in heatmap.text[y][x]
    assert final.layout.yaxis.scaleanchor == "x"
    for (px, py), place in zip(city_grid_positions(), city_centers()):
        nearest = min(geo, key=lambda row: (row["lat"] - place["lat"]) ** 2 + (row["lon"] - place["lon"]) ** 2)
        assert abs(px - nearest["x"]) < 2 and abs(py - nearest["y"]) < 2


def test_city_pin_names_stay_in_the_hover_details(example):
    geo, run = example["geography"], example["runs"][0]
    places = city_centers()
    snapshot = city_snapshot(geo, places, assign_cells(geo, places), run, 2051)
    pins = city_pins(places, snapshot, "Doha")
    assert pins.mode == "markers"
    assert pins.text is None
    assert {item[0] for item in pins.customdata} == {place["name"] for place in places}


def test_project_markers_follow_their_construction_and_opening_years(example):
    geo, run = example["geography"], example["runs"][0]
    regions = assign_cells(geo, city_centers())
    asset = run["assets"][0]
    single = {"assets": [asset]}
    assert not project_pins(geo, regions, single, asset["start"] - 1).x
    building = project_pins(geo, regions, single, asset["start"])
    opened = project_pins(geo, regions, single, asset["opens"])
    assert building.marker.symbol == ("square",)
    assert opened.marker.symbol == ("circle",)
    assert opened.x == building.x and opened.y == building.y
    assert opened.customdata[0][3] == f"Operating · opened {asset['opens']}"
    assert not project_pins(geo, regions, single, asset["retires"]).x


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
