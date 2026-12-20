"""The engine's rules and errors, and the brew bodies chained the way brew chains them."""

import json
from datetime import timedelta

import pandas as pd
import pytest

import run_local
from conftest import EXAMPLE, START, brew, text_table


def now_run(engine, ephemeris, inputs, **changes):
    given = {**inputs, **changes}
    return engine["rockwell"](given["location"], given["satellites"], given["config"], given["orbits"],
                                   ephemeris, START)


def test_an_unknown_name_gets_a_did_you_mean(engine, ephemeris, inputs):
    inputs["config"]["Catalogue"]["Groups"][0]["Name"] = "Group Alpha"
    with pytest.raises(ValueError, match="Did you mean 'Group Alpha'"):
        now_run(engine, ephemeris, inputs, satellites=["Group Alfa"])


def test_a_group_with_no_orbits_says_where_to_look(engine, ephemeris, inputs):
    inputs["orbits"] = inputs["orbits"].iloc[0:0]
    with pytest.raises(ValueError, match="has no orbits in the orbit table; the orbit store's run summary"):
        now_run(engine, ephemeris, inputs)


def test_per_satellite_windows_have_a_size_cap(engine, ephemeris, inputs):
    inputs["config"]["Admin"]["Max Satellites For Windows"] = 10
    with pytest.raises(ValueError, match="limited to 10"):
        now_run(engine, ephemeris, inputs)


def test_the_outlook_has_a_limit(engine, ephemeris, inputs):
    inputs["config"]["Admin"]["Outlook (Hours)"] = inputs["config"]["Admin"]["Max Outlook (Hours)"] + 1
    with pytest.raises(ValueError, match="Outlook"):
        now_run(engine, ephemeris, inputs)


@pytest.mark.parametrize("section,key", [("Model", "Fallback Class"), ("Admin", "Max Outlook (Hours)")])
def test_a_missing_rule_is_named(engine, ephemeris, inputs, section, key):
    del inputs["config"][section][key]
    with pytest.raises(ValueError, match=key.replace("(", r"\(").replace(")", r"\)")):
        now_run(engine, ephemeris, inputs)


def test_a_typed_group_runs_with_the_fallback_class(engine, ephemeris, inputs):
    """A name the catalogue lacks is tried as a fetched group and runs with the lowest SECLAB."""
    inputs["config"]["Catalogue"]["Groups"] = []
    inputs["orbits"] = inputs["orbits"].assign(Group="typed-group")
    result = now_run(engine, ephemeris, inputs, satellites=["typed-group"])
    assert result["Summary"]["Rows"]["Status"] == len(inputs["orbits"])


def test_the_store_output_feeds_the_engine_like_a_stored_file(engine, ephemeris, inputs, tmp_path):
    """The engine reads the orbit table as text, or typed the way brew's parquet round trip returns it."""
    first = now_run(engine, ephemeris, inputs)["Tables"]["Windows"]
    typed = inputs["orbits"].copy()
    typed["EPOCH"] = pd.to_datetime(typed["EPOCH"])
    for col in ("MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR"):
        typed[col] = pd.to_numeric(typed[col])
    again = now_run(engine, ephemeris, inputs, orbits=typed)["Tables"]["Windows"]
    pd.testing.assert_frame_equal(first.reset_index(drop=True), again.reset_index(drop=True))


def test_the_brew_bodies_chain(ephemeris, inputs, tmp_path, monkeypatch):
    """The three brew scripts, as brew wires them: store -> engine -> plot, with tables passed as given."""
    monkeypatch.chdir(tmp_path)
    ephemeris_file = run_local.ephemeris_path()
    config = json.dumps(inputs["config"])
    engine_out = brew("rockwell.py", list=[json.dumps({"Location": inputs["location"], "Satellites": inputs["satellites"]})],
                      string=config, tables=[inputs["orbits"]], resources=[str(ephemeris_file)])
    summary = json.loads(engine_out.string)
    assert [len(t) for t in engine_out.tables] == [summary["Rows"][n] for n in
                                                   ("Windows", "Tracks", "Status", "Gaps", "Counts")]
    assert list(engine_out.tables[0].columns[:2]) == ["NORAD ID", "Name"]
    assert list(engine_out.tables[1].columns[:2]) == ["NORAD ID", "Window"]       # Tracks is the second table
    plot_out = brew("sky_plot.py", tables=engine_out.tables[:2], string=engine_out.string)
    assert plot_out.resource.endswith(".html") and " " not in plot_out.resource
    assert plot_out.string == plot_out.resource                                  # the file name, as text
    assert (tmp_path / plot_out.resource).read_text(encoding="utf-8").lower().startswith("<!doctype html>")


def test_the_store_body_returns_what_the_engine_reads(orbit_store, tmp_path, monkeypatch):
    """brew's body on an already-fresh store makes no request and hands back the selected rows."""
    monkeypatch.chdir(tmp_path)
    stored = text_table(EXAMPLE / "orbits.csv")
    path = tmp_path / "store.bin"
    stored.to_csv(path, index=False)
    fresh_now = pd.Timestamp(stored["Fetched (UTC)"].iloc[0]) + timedelta(hours=1)
    config = json.loads((EXAMPLE / "config.json").read_text(encoding="utf-8"))
    result = orbit_store["orbit_store"](["RASSVET"], config, orbit_store["read_store"](str(path)), fresh_now.to_pydatetime(),
                                        get=lambda *a: pytest.fail("a fresh store makes no request"),
                                        sleep=lambda s: None)
    assert len(result["Selected"]) == len(stored) and result["Summary"]["Requests"] == 0
