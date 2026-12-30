"""Every script takes the workflow's request as inputs.list[0] and reads only what it needs from it."""

import json

import pytest

from conftest import brew

LOCATION = {"Name": "SOMEWHERE (h3 Index 872aabcb5ffffff)", "Point": "POINT(-77.49 38.455)", "CC": "US"}


def request(**more):
    """A request as the workflow receives it: the two parts the scripts read, and keys they leave alone."""
    return {"Location": LOCATION, "Satellites": ["RASSVET"], "Distro": ["a recipient"],
            "Validate Requestor": False, **more}


@pytest.mark.parametrize("script", ["rockwell", "orbit_store"])
def test_the_request_may_be_text_or_parsed(script, engine, orbit_store):
    read = {"rockwell": engine, "orbit_store": orbit_store}[script]["read_request"]
    assert read(json.dumps(request()), ["Satellites"]) == request()
    assert read(request(), ["Location", "Satellites"]) == request()


@pytest.mark.parametrize("script", ["rockwell", "orbit_store"])
@pytest.mark.parametrize("raw, message", [
    ("[1, 2]", "must be a JSON object"),
    ('"RASSVET"', "must be a JSON object"),
    ('{"Location": {}}', 'has no "Satellites"'),
    ('{"Satellites": ["RASSVET"]}', 'has no "Location"'),
    ('{"Location": {}, "Satellites": "RASSVET"}', "must be a list"),
    ('{"Location": "Somewhere", "Satellites": []}', 'must be an object'),
    ("not json", "not valid JSON")])
def test_a_bad_request_says_what_is_wrong(script, raw, message, engine, orbit_store):
    read = {"rockwell": engine, "orbit_store": orbit_store}[script]["read_request"]
    with pytest.raises(ValueError, match=message):
        read(raw, ["Location", "Satellites"])


def test_the_store_needs_only_the_satellites(orbit_store):
    assert orbit_store["read_request"]('{"Satellites": [25544]}', ["Satellites"]) == {"Satellites": [25544]}


def test_the_engine_body_takes_the_request(ephemeris, inputs, tmp_path, monkeypatch):
    """The brew body gets Location and Satellites out of one request; the other keys change nothing."""
    import run_local
    monkeypatch.chdir(tmp_path)
    given = dict(string=json.dumps(inputs["config"]), tables=[inputs["orbits"]],
                 resources=[str(run_local.ephemeris_path())])
    # A fixed period: the default one ends a day after the current minute, so two runs could differ.
    asked = dict(Location=inputs["location"], **{"Time Range": "2026-12-14T00:00:00Z|2026-12-14T23:59:59Z"})
    plain = brew("rockwell.py", list=[json.dumps(request(**asked))], **given)
    again = brew("rockwell.py", list=[json.dumps(request(Extra="ignored", **asked))], **given)
    assert json.loads(plain.string)["Rows"] == json.loads(again.string)["Rows"]
    assert json.loads(plain.string)["Provenance"]["Satellites"] == ["RASSVET"]
