"""Local time: an optional IANA Time Zone on the Location, shown beside UTC by a button on the page."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import EXAMPLE, START

NODE = shutil.which("node")


def page_with(plot, engine, ephemeris, inputs, zone):
    if zone is None:
        inputs["location"].pop("Time Zone", None)
    else:
        inputs["location"]["Time Zone"] = zone
    result = engine["rockwell"](inputs["location"], inputs["satellites"], inputs["config"], inputs["orbits"],
                                     ephemeris, START)
    return plot["sky_plot_html"](result["Tables"]["Windows"], result["Tables"]["Tracks"], result["Summary"])


def zone_in(page):
    return json.loads(page.split("const D = ")[1].split(", NS =")[0])["zone"]


def test_the_zone_reaches_the_page(plot, engine, ephemeris, inputs):
    assert zone_in(page_with(plot, engine, ephemeris, inputs, "America/New_York")) == "America/New_York"


def test_without_a_zone_the_page_has_none(plot, engine, ephemeris, inputs):
    assert zone_in(page_with(plot, engine, ephemeris, inputs, None)) is None


@pytest.mark.parametrize("bad", ["Mars/Olympus_Mons", "", "  ", 5, "../etc/passwd"])
def test_a_zone_the_runtime_does_not_know_stops_the_run(engine, ephemeris, inputs, bad):
    inputs["location"]["Time Zone"] = bad
    with pytest.raises(ValueError, match="Time Zone"):
        engine["rockwell"](inputs["location"], inputs["satellites"], inputs["config"], inputs["orbits"],
                                ephemeris, START)


def test_the_example_page_carries_its_zone(plot):
    page = next(EXAMPLE.glob("Sky_Plot_*.html")).read_text(encoding="utf-8")
    assert zone_in(page) == "America/New_York"


def helpers(page):
    return re.search(r"// time helpers begin\n(.*?)// time helpers end", page, re.S).group(1)


def run_helpers(page, zone, start, seconds, local=True):
    """Run the page's own time helpers in node and return (stamp, hhmm, zone name) for each offset."""
    script = ("const D = %s; const T0 = Date.parse(D.start);\n%s\nlocal = %s;\n"
              "console.log(JSON.stringify(%s.map(s => [stamp(s), hhmm(s), zname(s)])));"
              % (json.dumps({"start": start, "zone": zone}), helpers(page), "true" if local else "false",
                 json.dumps(seconds)))
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.fixture(scope="module")
def page():
    return next(EXAMPLE.glob("Sky_Plot_*.html")).read_text(encoding="utf-8")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_local_times_follow_the_zone_and_daylight_saving(page):
    winter = run_helpers(page, "America/New_York", "2026-12-14T22:40:00Z", [0, 3600])
    assert winter == [["Mon 14 Dec, 17:40", "17:40", "EST"], ["Mon 14 Dec, 18:40", "18:40", "EST"]]
    summer = run_helpers(page, "America/New_York", "2026-07-01T03:30:00Z", [0])
    assert summer == [["Tue 30 Jun, 23:30", "23:30", "EDT"]]                      # the date moves back, too
    spring = run_helpers(page, "America/New_York", "2026-03-08T06:30:00Z", [0, 3 * 3600])
    assert [r[2] for r in spring] == ["EST", "EDT"]                            # the clock changes inside a run
    half_hour = run_helpers(page, "Asia/Kolkata", "2026-12-14T22:40:00Z", [0])
    assert half_hour[0][:2] == ["Tue 15 Dec, 04:10", "04:10"]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize("zone, start, expected", [
    ("America/New_York", "2026-12-14T22:40:00Z", "UTC\u22125"),
    ("America/New_York", "2026-07-01T03:30:00Z", "UTC\u22124"),
    ("Asia/Kolkata", "2026-12-14T22:40:00Z", "UTC+5:30"),
    ("Europe/London", "2026-12-14T22:40:00Z", "UTC+0"),
])
def test_the_offset_from_utc_is_that_of_the_moment(page, zone, start, expected):
    script = ("const D = %s; const T0 = Date.parse(D.start);\n%s\nconsole.log(offset(0));"
              % (json.dumps({"start": start, "zone": zone}), helpers(page)))
    assert subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout.strip() == expected


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_utc_is_unchanged_and_an_unknown_zone_falls_back_to_it(page):
    utc = run_helpers(page, "America/New_York", "2026-12-14T22:40:00Z", [0], local=False)
    assert utc == [["Mon 14 Dec, 22:40", "22:40", "UTC"]]
    script = ("const D = {start: '2026-12-14T22:40:00Z', zone: 'Mars/Olympus_Mons'}; const T0 = Date.parse(D.start);\n"
              + helpers(page) + "\nconsole.log(JSON.stringify(ZONE));")
    assert subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout.strip() == "null"


def test_the_switch_has_fixed_labels_and_the_zone_name_is_only_a_tooltip(page):
    """UTC | Local never changes width: the zone's name is not in the button text."""
    assert '>UTC</button>' in page and '>Local</button>' in page
    assert 'Show " + ZONE' not in page and "Show UTC" not in page
    assert 'choices[1].title = "Local time at the place (" + ZONE' in page


def test_a_page_without_a_zone_keeps_the_switch_hidden(plot, engine, ephemeris, inputs):
    page = page_with(plot, engine, ephemeris, inputs, None)
    assert 'id="zone" class="seg" role="group" aria-label="Time shown" hidden>' in page
    assert ".seg[hidden] { display:none; }" in page          # a display rule must not un-hide it
