"""The request's "Time Range": used when short enough, else replaced by the default period, and said so."""

from datetime import datetime, timedelta, timezone

import pytest

import run_local
from conftest import START

ADMIN = {"Outlook (Hours)": 24, "Max Outlook (Hours)": 72}
NOW = datetime(2026, 12, 28, 14, 30, 45, tzinfo=timezone.utc)


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


DEFAULT = (utc(2026, 12, 28), utc(2026, 12, 29, 14, 30))


@pytest.mark.parametrize("given", [None, ""])
def test_with_no_range_the_run_covers_the_day_so_far_and_the_next_outlook(engine, given):
    assert engine["run_period"](NOW, ADMIN, given) == DEFAULT + (None,)


def test_a_range_within_the_limit_is_used_as_given(engine):
    got = engine["run_period"](NOW, ADMIN, "2027-01-02T00:00:00Z|2027-01-02T23:59:59Z")
    assert got == (utc(2027, 1, 2), utc(2027, 1, 2, 23, 59, 59), None)
    start, end, note = engine["run_period"](NOW, ADMIN, "2027-01-01T19:00:00-05:00 | 2027-01-05T00:00:00+00:00")
    assert (start, end - start, note) == (utc(2027, 1, 2), timedelta(hours=72), None)     # exactly the limit


@pytest.mark.parametrize("area, end, used", [
    (48, "2027-01-04T00:00:00Z", True),          # exactly the area's limit
    (48, "2027-01-04T00:00:01Z", False),
    (72, "2027-01-04T12:00:00Z", True),          # another area takes the same range
    (200, "2027-01-05T00:00:01Z", False),        # never above the configuration's limit
])
def test_each_request_has_its_own_limit(engine, area, end, used):
    start, stop, note = engine["run_period"](NOW, ADMIN, "2027-01-02T00:00:00Z|" + end, area)
    assert (note is None) == used
    if not used:
        assert (start, stop) == DEFAULT and note["Short"] == "Requested time range not used"


@pytest.mark.parametrize("bad", ["2027-01-02T00:00:00Z", "2027-01-02|2027-01-03", "a|b", 5,
                                 "2027-01-02T00:00:00|2027-01-03T00:00:00",
                                 "2027-01-03T00:00:00Z|2027-01-02T00:00:00Z"])
def test_a_range_that_cannot_be_read_stops_the_run(engine, bad):
    with pytest.raises(ValueError, match="Time Range"):
        engine["run_period"](NOW, ADMIN, bad)


@pytest.mark.parametrize("bad", ["48", 0, True])
def test_a_limit_that_is_not_a_number_stops_the_run(engine, bad):
    with pytest.raises(ValueError, match="Max Outlook"):
        engine["run_period"](NOW, ADMIN, None, bad)


def test_a_run_reports_a_refused_range_and_old_orbits(inputs):
    try:
        run_local.ephemeris_path()
    except FileNotFoundError as err:
        pytest.skip(str(err))
    run = run_local.run(inputs["location"], inputs["satellites"], inputs["config"], inputs["orbits"], START,
                        "2026-12-20T00:00:00Z|2026-12-23T00:00:00Z", 48)
    short = [n["Short"] for n in run["Summary"]["Notes"]]
    assert "Requested time range not used" in short and short[-1] == "What a window means"
    assert run["Summary"]["Start (UTC)"] == "2026-12-14T00:00:00Z"
    later = run_local.run(inputs["location"], inputs["satellites"], inputs["config"], inputs["orbits"], START,
                          "2026-12-20T00:00:00Z|2026-12-21T00:00:00Z")
    assert "Far from the orbit data" in [n["Short"] for n in later["Summary"]["Notes"]]
    assert later["Summary"]["Outlook (Hours)"] == 24 and "Far from the orbit data." in later["Page"]
