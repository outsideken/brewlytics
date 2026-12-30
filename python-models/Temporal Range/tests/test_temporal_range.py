"""Runs the script as brew does, with a stand-in ``brewlytics`` module."""
import runpy
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "temporal_range.py"


def run(text, monkeypatch):
    brew = types.ModuleType("brewlytics")
    brew.inputs = types.SimpleNamespace(string=text)
    brew.outputs = types.SimpleNamespace()
    brew.__all__ = ["inputs", "outputs"]
    monkeypatch.setitem(sys.modules, "brewlytics", brew)
    return runpy.run_path(str(SCRIPT)), brew.outputs


@pytest.fixture
def temporal_range(monkeypatch):
    return run(None, monkeypatch)[0]["temporal_range"]


# Early on 1 January, so "yesterday" is in another year.
NOW = datetime(2027, 1, 1, 0, 30, tzinfo=timezone.utc)


def day(first, last=None):
    return "%sT00:00:00Z|%sT23:59:59Z" % (first, last or first)


@pytest.mark.parametrize("text, expected", [
    ("yesterday", day("2026-12-31")),
    ("today", day("2027-01-01")),
    ("tomorrow", day("2027-01-02")),
    ("  Tomorrow \n", day("2027-01-02")),
    ("2027-03-05", day("2027-03-05")),
    ("2027-03-05 to 2027-03-07", day("2027-03-05", "2027-03-07")),
    ("2027-03-05  TO  2027-03-07", day("2027-03-05", "2027-03-07")),
    ("yesterday to tomorrow", day("2026-12-31", "2027-01-02")),
    ("2027-03-05T06:00:00Z|2027-03-05T18:00:00Z", "2027-03-05T06:00:00Z|2027-03-05T18:00:00Z"),
    ("2027-03-05T06:00:00+02:00 | 2027-03-05T18:00:00+02:00", "2027-03-05T04:00:00Z|2027-03-05T16:00:00Z"),
    ("PT6H", "2027-01-01T00:30:00Z|2027-01-01T06:30:00Z"),
    ("-PT30M", "2027-01-01T00:00:00Z|2027-01-01T00:30:00Z"),
    ("-pt1h", "2026-12-31T23:30:00Z|2027-01-01T00:30:00Z"),
    ("P3D", "2027-01-01T00:30:00Z|2027-01-04T00:30:00Z"),
])
def test_accepted(temporal_range, text, expected):
    assert temporal_range(text, NOW) == expected


@pytest.mark.parametrize("text", [None, "", "   ", "\n"])
def test_blank_is_today(temporal_range, text):
    assert temporal_range(text, NOW) == day("2027-01-01")


@pytest.mark.parametrize("text", [
    "tomorow",
    "next week",
    "2027-02-30",
    "05/03/2027",
    "2027-03-05 to",
    "2027-03-05 to 2027-03-06 to 2027-03-07",
    "2027-03-05T06:00:00|2027-03-05T18:00:00",
    "2027-03-05T06:00:00Z",
    "a|b|c",
    "P",
    "PT",
    "P1M",
    "P1W",
    "PT45S",
    "P1DT12H",
    "PT1H30M",
    "PT1.5H",
    "6h",
    "tomorrow for PT12H",
    "P999999999999D",
])
def test_refused(temporal_range, text):
    with pytest.raises(ValueError, match="is not a temporal range"):
        temporal_range(text, NOW)


@pytest.mark.parametrize("text", [
    "2027-03-07 to 2027-03-05",
    "2027-03-05T18:00:00Z|2027-03-05T06:00:00Z",
])
def test_backwards_is_refused(temporal_range, text):
    with pytest.raises(ValueError, match="ends before it starts"):
        temporal_range(text, NOW)


@pytest.mark.parametrize("text", ["PT0M", "P0D"])
def test_no_time_is_refused(temporal_range, text):
    with pytest.raises(ValueError, match="of no time"):
        temporal_range(text, NOW)


def test_past_the_calendar_is_refused(temporal_range):
    with pytest.raises(ValueError, match="past the calendar"):
        temporal_range("P999999999D", NOW)


def test_the_docstring_gives_this_files_own_url():
    path = SCRIPT.relative_to(SCRIPT.parents[2]).as_posix()
    url = "https://raw.githubusercontent.com/outsideken/brewlytics/refs/heads/main/" + quote(path)
    assert "\n%s\n" % url in SCRIPT.read_text(encoding="utf-8")


def test_the_script_writes_its_output(monkeypatch):
    assert run("2027-03-05", monkeypatch)[1].string == day("2027-03-05")
    before = datetime.now(timezone.utc).date()
    blank = run(None, monkeypatch)[1].string
    after = datetime.now(timezone.utc).date()
    assert blank in (day(before.isoformat()), day(after.isoformat()))
