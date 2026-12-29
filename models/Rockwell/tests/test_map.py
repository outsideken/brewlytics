"""The Map view: the ground under each satellite comes from the engine; tiles are asked for only on demand."""

import math
import re

import numpy as np
import pytest

import run_local


def test_the_ground_under_a_position(engine):
    equator, pole = np.array([[0.0, 7000.0, 0.0]]), np.array([[0.0, 0.0, 7000.0]])
    lat, lon = engine["sub_points"](equator)
    assert (lat[0], lon[0]) == (0.0, 90.0) and engine["sub_points"](pole)[0][0] == 90.0
    lat, _ = engine["sub_points"](np.array([[4000.0, 0.0, 4000.0]]))
    assert 45.0 < lat[0] < 45.3                                    # geodetic, a little above the geocentric 45


@pytest.fixture(scope="module")
def run():
    try:
        run_local.ephemeris_path()
    except FileNotFoundError as err:
        pytest.skip(str(err))
    return run_local.run_folder(run_local.HERE / "examples" / "rassvet", None)


def test_every_track_point_has_the_ground_under_it(run):
    tracks = run["Tables"]["Tracks"]
    assert tracks["Latitude (Degrees)"].abs().max() < 90 and tracks["Longitude (Degrees)"].abs().max() <= 180
    # above a 25 degree mask at about 500 km, a satellite is within roughly 1000 km of the place
    lat, lon = np.radians(tracks["Latitude (Degrees)"]), np.radians(tracks["Longitude (Degrees)"])
    here, east = math.radians(38.8895), math.radians(-77.0353)
    km = 6371 * np.arccos(np.clip(np.sin(here) * np.sin(lat) + math.cos(here) * np.cos(lat) * np.cos(lon - east), -1, 1))
    assert km.max() < 1000


def test_the_page_names_the_tile_server_only_inside_the_map_builder(run):
    page = run["Page"]
    assert re.findall(r"tile\.openstreetmap\.org", page) == ["tile.openstreetmap.org"]
    assert page.index("function buildMap()") < page.index("tile.openstreetmap.org") < page.index("function under(p, t)")
    assert "© OpenStreetMap contributors" in page and '<svg id="map"' in page


def test_the_tab_names_the_area_and_the_page_can_save_a_picture(run):
    page = run["Page"]
    assert "<title>Rockwell Washington Monument</title>" in page
    assert 'id="snapshot"' in page and "async function snapshot()" in page


def test_cutting_to_a_box_keeps_only_what_is_inside(plot):
    square = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
    cut = plot["cut_ring"](square, (5, -5, 20, 5))
    assert {tuple(p) for p in cut} == {(5, 0), (10, 0), (10, 5), (5, 5)}
    assert plot["cut_ring"](square, (20, 20, 30, 30)) == []
    line = [[0, 0], [1, 0], [2, 0], [9, 0], [10, 0]]
    assert plot["cut_line"](line, (1.5, -1, 2.5, 1)) == [[[1, 0], [2, 0], [9, 0]]]


def test_the_area_is_followed_across_the_date_line(plot):
    island = [[-179.5, -1.0], [-179.0, -1.0], [-179.0, 1.0], [-179.5, -1.0]]
    basemap = {"land": [island], "lakes": [], "borders": [], "states": [], "places": [["East", -179.2, 0.0]]}
    area = plot["area_basemap"](basemap, 0.0, 179.5, 300.0)
    assert area["land"] and all(179.5 < x < 181.5 for x, _ in area["land"][0])
    assert area["places"] == [["East", -179.2, 0.0]]


def test_the_example_page_draws_its_own_map(run):
    data = run["Page"]
    assert '"basemap": {"land": [[[' in data and '["Washington, D.C.", -77.01, 38.9]' in data
    assert len(data) < 600_000                       # only the area goes into the page, not the world


@pytest.mark.parametrize("lat", [0.0, 38.9, 60.0, 78.22, -70.0])
def test_the_cut_reaches_the_corners_of_the_map(plot, lat):
    half = 1450.0
    west, south, east, north = plot["view_box"](lat, 15.65, half)
    # the corners as the page draws them: `half` either way in Web Mercator, at the scale of the place
    across = half / (6371 * math.cos(math.radians(lat)))
    middle = math.asinh(math.tan(math.radians(lat)))
    for up in (-across, across):
        corner = max(-89.0, min(89.0, math.degrees(math.atan(math.sinh(middle + up)))))
        assert south - 1e-9 <= corner <= north + 1e-9
    assert east - 15.65 >= min(180.0, math.degrees(across)) and 15.65 - west >= min(180.0, math.degrees(across))
