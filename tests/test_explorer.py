import base64
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from qatar.cities import COUNTRYSIDE, assign_cells, city_centers, city_grid_positions, city_snapshot, nationwide_snapshot
from qatar.config import Config, START
from qatar.engine import CATALOGUE, MODEL_REVISION, run_experiment
from qatar.play_ui import city_pins
from qatar.policy import SandboxPolicy
from qatar.results import PALETTE
from qatar.ui_components import MAP_MUTED_LAND, land_use_figure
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
    assert final[COUNTRYSIDE]["area"]
    nationwide = nationwide_snapshot(final)
    assert sum(nationwide["area"].values()) == pytest.approx(sum(cell["area"] for cell in geo))
    assert len(nationwide["projects"]) == run["annual"][-1]["operating"]
    assert nationwide["changed"] == pytest.approx(sum(area["changed"] for area in final.values()))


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


def test_map_cells_switch_from_construction_to_each_land_use():
    categories = [use for use in PALETTE if use not in ("construction", "undeveloped")]
    geo = [dict(id=f"Q-{i:05}", x=i, y=0, municipality="Doha", use="undeveloped")
           for i in range(len(categories))]
    assets = [
        dict(project=next(code for code, project in CATALOGUE.items() if project["use"] == use),
             cells=[cell["id"]], start=2027, opens=2029, retires=2049)
        for cell, use in zip(geo, categories, strict=True)
    ]
    codes = list(PALETTE)
    building = land_use_figure(geo, {"assets": assets}, 2027).data[0]
    opened = land_use_figure(geo, {"assets": assets}, 2029).data[0]
    retired = land_use_figure(geo, {"assets": assets}, 2049).data[0]
    assert list(building.z[0]) == [codes.index("construction")] * len(categories)
    assert list(opened.z[0]) == [codes.index(use) for use in categories]
    assert list(retired.z[0]) == [codes.index("undeveloped")] * len(categories)
    for text, use in zip(opened.text[0], categories, strict=True):
        assert text.endswith(f"{PALETTE[use][0]}<br>2028 · Under construction")
    muted = len(PALETTE)
    for index, use in enumerate(categories):
        filtered = land_use_figure(geo, {"assets": assets}, 2029, land_use=use).data[0]
        expected = [muted] * len(categories)
        expected[index] = codes.index(use)
        assert list(filtered.z[0]) == expected
        assert filtered.colorscale[-1] == (1., MAP_MUTED_LAND)
        assert filtered.text[0][index] == opened.text[0][index]
    filter_before_opening = land_use_figure(geo, {"assets": assets}, 2027, land_use="economy").data[0]
    assert list(filter_before_opening.z[0]) == [muted] * len(categories)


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
