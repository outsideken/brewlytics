"""The orbit store, with a faked Celestrak: nothing here touches the network."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from conftest import EXAMPLE, FIXTURES, GP_COLUMNS_END, text_table

NOW = datetime(2026, 12, 14, 22, 40, tzinfo=timezone.utc)
CATALOGUE = {"Groups": [
    {"Name": "Named", "Class": "Sparse Comms", "SECLAB": "UNCLASSIFIED",
     "Source": {"Celestrak Group": "TAG", "Query": "NAME=EXAMPLE"}},
    {"Name": "Plain", "Class": "Generic", "SECLAB": "UNCLASSIFIED", "Source": {"Celestrak Group": "plain"}},
    {"Name": "Listed", "Class": "Generic", "SECLAB": "UNCLASSIFIED", "NORAD": [25544, 20580]},
]}
RULES = {"Max Age (Hours)": 12, "Retention (Days)": 14, "Pause (Seconds)": 5, "Timeout (Seconds)": 60,
         "User Agent": "test-agent", "GP URL": "https://celestrak.example/gp.php",
         "SATCAT URL": "https://celestrak.example/satcat.php"}
CONFIG = {"Orbits": RULES, "Catalogue": CATALOGUE}


class FakeCelestrak:
    """Answers the queries the tests make: a 46-satellite group, one ID, and what an unknown group gets."""

    def __init__(self, store):
        orbits = text_table(EXAMPLE / "orbits.csv")
        self.group = orbits[orbits.columns[:orbits.columns.get_loc(GP_COLUMNS_END) + 1]]
        self.group_dates = text_table(FIXTURES / "rassvet_satcat.csv")
        self.iss = text_table(FIXTURES / "iss_gp.csv")
        self.mode = None
        self.calls = []

    def __call__(self, url, agent, timeout):
        self.calls.append(url)
        assert agent == "test-agent"
        if self.mode == "403":
            raise self.error("Celestrak answered HTTP 403; not retried.", stop=True)
        gp = "gp.php" in url
        query = url.split("?")[1].replace("&FORMAT=csv", "")
        if query == "NAME=EXAMPLE":
            return (self.group if gp else self.group_dates).to_csv(index=False)
        if query == "CATNR=25544":
            return self.iss.to_csv(index=False) if gp else "OBJECT_NAME,NORAD_CAT_ID,LAUNCH_DATE\nX,25544,1998-11-20\n"
        if query == "GROUP=nosuchgroup":
            return "No GP data found"
        raise self.error("Celestrak has no current data for this query (HTTP 404)")


@pytest.fixture
def celestrak(orbit_store):
    fake = FakeCelestrak(orbit_store)
    fake.error = orbit_store["FetchError"]
    return fake


@pytest.fixture
def run(orbit_store, celestrak):
    sleeps = []

    def _run(satellites, store=None, now=NOW, config=CONFIG, get=None):
        sleeps.clear()
        celestrak.calls.clear()
        store = orbit_store["read_store"](None) if store is None else store
        result = orbit_store["orbit_store"](satellites, config, store, now, get=get or celestrak, sleep=sleeps.append)
        result["Sleeps"] = list(sleeps)
        return result
    return _run


def actions(result):
    return [(q["Query"], q["Action"]) for q in result["Summary"]["Queries"]]


def test_first_run_fetches_each_query_with_pauses_and_joins_launch_dates(run, celestrak):
    result = run(["Named", 25544])
    assert len(celestrak.calls) == 4 and result["Sleeps"] == [5.0] * 3       # a table and its dates per query
    assert actions(result) == [("NAME=EXAMPLE", "Fetched"), ("CATNR=25544", "Fetched")]
    chosen = result["Selected"]
    assert len(chosen) == 47 and result["Summary"]["Store Rows"] == 47
    group = chosen[chosen.Group == "TAG"].set_index("NORAD_CAT_ID")["LAUNCH_DATE"]
    assert (group == text_table(EXAMPLE / "orbits.csv").set_index("NORAD_CAT_ID")["LAUNCH_DATE"]).all()
    assert list(chosen.columns[-3:]) == ["Group", "Fetched (UTC)", "LAUNCH_DATE"]


def test_fresh_rows_are_reused_and_old_ones_fetched_again(run, celestrak):
    store = run(["Named", 25544])["Store"]
    again = run(["Named", "Listed"], store, NOW + timedelta(hours=1))
    assert [a for _, a in actions(again)][0] == "Reused"
    assert ("CATNR=25544", "Reused") in actions(again)
    assert [c for c in celestrak.calls if "25544" in c] == []                 # nothing asked for again
    old = run(["Named"], store, NOW + timedelta(hours=13))
    assert len(celestrak.calls) == 2 and actions(old) == [("NAME=EXAMPLE", "Fetched")]


def test_the_store_file_round_trips(run, orbit_store, tmp_path):
    store = run(["Named", 25544])["Store"]
    path = tmp_path / "stored.bin"                                            # brew renames resources
    store.to_csv(path, index=False)
    back = orbit_store["read_store"](str(path))
    pd.testing.assert_frame_equal(back, store.astype(str).reset_index(drop=True), check_dtype=False)
    empty, header_only = tmp_path / "empty.bin", tmp_path / "header.bin"
    empty.write_text("")
    header_only.write_text("NORAD_CAT_ID,Group,Fetched (UTC)\n")
    assert len(orbit_store["read_store"](str(empty))) == 0 == len(orbit_store["read_store"](str(header_only)))
    assert len(orbit_store["read_store"](None)) == 0


def test_a_store_brew_saved_from_a_table_still_loads(run, orbit_store, tmp_path):
    """brew puts each column's type on its name when it converts a table to CSV."""
    path = tmp_path / "store.csv"
    run(["RASSVET"])["Store"].to_csv(path, index=False)
    plain = orbit_store["read_store"](str(path))
    header, rows = path.read_text(encoding="utf-8").split("\n", 1)
    path.write_text(",".join(name + "{string}" for name in header.split(",")) + "\n" + rows, encoding="utf-8")
    assert orbit_store["read_store"](str(path)).equals(plain)


def test_a_block_keeps_stored_rows_and_sends_no_more_requests(run, celestrak):
    store = run(["Named", 25544])["Store"]
    celestrak.mode = "403"
    blocked = run(["Named", 25544], store, NOW + timedelta(hours=20))
    assert actions(blocked) == [("NAME=EXAMPLE", "Failed"), ("CATNR=25544", "Skipped")]
    assert len(celestrak.calls) == 1 and len(blocked["Selected"]) == 47        # the stored rows are still used


def test_an_unknown_group_reports_celestraks_words_and_the_run_goes_on(run):
    result = run(["nosuchgroup", 25544])
    assert actions(result) == [("GROUP=nosuchgroup", "Failed"), ("CATNR=25544", "Fetched")]
    assert "No GP data found" in result["Summary"]["Queries"][0]["Message"]


def test_a_missing_decayed_id_is_a_failed_query_not_an_error(run, orbit_store):
    result = run([99999])
    assert actions(result) == [("CATNR=99999", "Failed")] and len(result["Selected"]) == 0
    assert orbit_store["problems"](result["Summary"])[0].startswith("CATNR=99999")


@pytest.mark.parametrize("satellite", ["a&b=1", "x y", "../up", "name;drop"])
def test_names_that_could_alter_the_web_address_are_refused(run, satellite):
    with pytest.raises(ValueError, match="not a catalogue group"):
        run([satellite])


def test_the_orbit_rules_are_checked(run):
    too_soon = {**CONFIG, "Orbits": {**RULES, "Max Age (Hours)": 1}}
    with pytest.raises(ValueError, match="at least 2"):
        run(["Named"], config=too_soon)
    missing = {**CONFIG, "Orbits": {k: v for k, v in RULES.items() if k != "GP URL"}}
    with pytest.raises(ValueError, match="GP URL"):
        run(["Named"], config=missing)
    with pytest.raises(ValueError, match="no 'Orbits' section"):
        run(["Named"], config={"Catalogue": CATALOGUE})


def test_satellites_become_the_queries_to_keep_fresh(orbit_store):
    units = orbit_store["satellite_units"](["named", "Plain", "Listed", 25544, "Some-Group", "named"], CATALOGUE)
    assert [(u["Kind"], u.get("Group"), u.get("Query"), u.get("NORAD")) for u in units] == [
        ("group", "TAG", "NAME=EXAMPLE", None), ("group", "plain", "GROUP=plain", None),
        ("id", None, None, 25544), ("id", None, None, 20580),
        ("group", "some-group", "GROUP=some-group", None)]        # each once, in order; typed names lower-cased


def test_unused_rows_are_dropped_after_the_retention_time(run):
    store = run(["Named"])["Store"]
    later = run([25544], store, NOW + timedelta(days=15))
    assert later["Summary"]["Pruned Rows"] == 46 and len(later["Store"]) == 1
