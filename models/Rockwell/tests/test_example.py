"""The RASSVET example: its numbers, its committed sample page, and the reusable files' neutrality."""

import json
import re

import pytest

import run_local
from conftest import EXAMPLE, HERE, START

EXPECTED = dict(windows=51, satellites=28, tracks=398, mask=[25], gaps=28,
                status={"Windows": 28, "Below Min Altitude": 18},
                below=dict(count=18, of=46, lowest=301, highest=353),
                page="Sky_Plot_Washington_Monument_2026-12-14.html")


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    try:
        run_local.ephemeris_path()
    except FileNotFoundError as err:
        pytest.skip(str(err))
    return run_local.run_folder(EXAMPLE, tmp_path_factory.mktemp("rassvet"))


@pytest.mark.reference
def test_the_example_numbers(result):
    tables, summary = result["Tables"], result["Summary"]
    assert len(tables["Windows"]) == EXPECTED["windows"]
    assert tables["Windows"]["NORAD ID"].nunique() == EXPECTED["satellites"]
    assert len(tables["Tracks"]) == EXPECTED["tracks"] and len(tables["Gaps"]) == EXPECTED["gaps"]
    assert tables["Status"]["Status"].value_counts().to_dict() == EXPECTED["status"]
    assert summary["Mask Angles (Degrees)"] == EXPECTED["mask"]
    (left_out,) = summary["Left Out"]
    assert (left_out["Reason"], left_out["Count"], left_out["Of"]) == ("Below Min Altitude", 18, 46)
    assert (left_out["Lowest (km)"], left_out["Highest (km)"]) == (EXPECTED["below"]["lowest"], EXPECTED["below"]["highest"])


def test_the_run_says_its_limits_are_not_checked_and_the_page_shows_it(result):
    """The example's 25 degree mask has no source, so the run carries that as a note, first, then the page shows it."""
    first = result["Summary"]["Notes"][0]
    assert first["Short"] == "RASSVET: limits not checked" and "minimum elevation of 25°" in first["Text"]
    assert "RASSVET: limits not checked" in result["Page"]


def test_a_groups_own_notes_are_under_its_limits_note(result):
    """One RASSVET line; the No. 23 disagreement keeps its title and its source, which is not the limits'."""
    notes = result["Summary"]["Notes"]
    # the sample's oldest orbit is 3.3 days before the end of its period, so it warns about that too
    assert [n["Short"] for n in notes] == ["RASSVET: limits not checked", "Far from the orbit data",
                                           "What a window means"]
    limits, (caveat,) = notes[0], notes[0]["Caveats"]
    assert "Source" not in limits and "No. 23" not in limits["Text"]
    assert caveat["Short"] == "No. 23: sources disagree" and caveat["Source"]["Title"] == "KeepTrack, 10 December 2026"
    plain = re.search(r'<div id="plain">.*?(?=<div id="app" hidden>)', result["Page"], re.S).group()
    before, after = plain.split("<b>No. 23: sources disagree.</b>")
    assert "KeepTrack, 10 December 2026</a>" not in before.split("<b>RASSVET: limits not checked.</b>")[1]
    assert "KeepTrack, 10 December 2026</a>" in after


def test_the_timeline_comes_first_with_and_without_scripts(result):
    page = result["Page"]
    assert page.index("Sky plot shows") < page.index('id="clock"')
    assert page.index('id="clock"') < page.index('<svg id="sky"') < page.index('<svg id="strip"') < page.index('<div id="side">')
    assert page.index('<svg id="plain-strip"') < page.index("<table>")


def test_every_run_says_what_a_window_means_and_the_page_shows_it(result):
    """The last note is the same for every run: a window is geometry, not beam or imaging coverage."""
    last = result["Summary"]["Notes"][-1]
    assert last["Short"] == "What a window means"
    assert "meets its group's in-view rules" in last["Text"] and "sun conditions" in last["Text"]
    assert "above the minimum elevation" not in last["Text"] and "orbit alone" not in last["Text"]   # not the whole test
    assert "does not show beam, swath or imaging coverage" in last["Text"]
    assert "What a window means" in result["Page"]


def test_the_page_reads_without_scripts(result):
    """A mail preview runs no script: the passes and the notes must be in the HTML itself."""
    plain = re.search(r'<div id="plain">.*?(?=<div id="app" hidden>)', result["Page"], re.S).group()
    assert "RASSVET over Washington Monument" in plain and "open it in your browser" in plain
    assert plain.count("<tr><td>") == len(result["Tables"]["Windows"])
    assert "No. 23" in plain and "What a window means." in plain and "does not show beam, swath or imaging coverage" in plain
    assert "<script" not in plain
    assert result["Page"].rstrip().split("\n")[-2] == '$("plain").remove(); $("app").hidden = false;'


def test_the_plain_version_escapes_its_text(plot):
    data = {"start": "2026-12-14T22:40:00Z", "length": 3600.0, "title": "<b> & co", "source": "s",
            "passes": [], "notes": [{"short": "<i>", "text": "a < b", "source": {"URL": "javascript:alert(1)"},
                                                   "caveats": [{"short": "c", "text": "t", "source": {"URL": "javascript:alert(2)"}}]}]}
    plain = plot["plain_html"](data)
    assert "&lt;b&gt; &amp; co" in plain and "a &lt; b" in plain and "javascript:" not in plain
    assert "No individual passes are listed" in plain


def test_the_plain_version_dates_an_end_after_midnight_and_counts_one_hour(plot):
    across = {"name": "A", "start": 3000.0, "end": 4200.0, "peak": 30.0}     # 23:50 to 00:10
    data = {"start": "2026-12-14T23:00:00Z", "length": 3600.0, "title": "t", "source": "s",
            "passes": [across], "notes": []}
    plain = plot["plain_html"](data)
    assert "<td>12-14 23:50</td><td>12-15 00:10</td>" in plain
    assert "1 hour from 2026-12-14 23:00 UTC" in plain


def test_the_engine_tables_come_in_the_order_the_plot_reads(result):
    summary, tables = result["Summary"], result["Tables"]
    assert {name: len(t) for name, t in tables.items()} == summary["Rows"]
    assert list(tables["Tracks"].columns[:2]) == ["NORAD ID", "Window"]


def test_every_window_lies_inside_the_outlook(result):
    windows, summary = result["Tables"]["Windows"], result["Summary"]
    assert len(windows) > 0
    assert windows["Start (UTC)"].min() >= summary["Start (UTC)"]
    assert windows["End (UTC)"].max() <= summary["End (UTC)"]
    assert (windows["Start (UTC)"] < windows["End (UTC)"]).all()


@pytest.mark.reference
def test_committed_sample_page_is_current(result):
    """The page in the example folder is what the scripts write today."""
    assert result["Page Name"] == EXPECTED["page"]
    committed = (EXAMPLE / EXPECTED["page"]).read_text(encoding="utf-8")
    assert committed == result["Page"], "rerun: python run_local.py examples/rassvet"


def test_the_page_carries_its_data_and_the_logo(result):
    page = result["Page"]
    assert "<svg" in page and 'class="logo"' in page
    data = json.loads(page.split("const D = ")[1].split(", NS =")[0])
    assert data


## The scripts and the template carry no example's names (the method is the lesson; the data is interchangeable).
EXAMPLE_WORDS = re.compile(r"rassvet|starlink|iridium|oneweb|qianfan|guowang|worldview|firms|sentinel|goes-?\d",
                           re.IGNORECASE)


@pytest.mark.parametrize("name", ["rockwell.py", "orbit_store.py", "sky_plot.py", "run_local.py",
                                  "template/config.json", "template/location.json", "template/satellites.json"])
def test_reusable_files_are_dataset_agnostic(name):
    hits = sorted({m.group(0).lower() for m in EXAMPLE_WORDS.finditer((HERE / name).read_text(encoding="utf-8"))})
    assert not hits, "example-specific words in %s: %s" % (name, hits)


@pytest.mark.parametrize("path", sorted((HERE / "examples").glob("*/config.json")) + [HERE / "template/config.json"],
                         ids=lambda p: p.parent.name)
def test_every_config_is_valid_and_holds_only_placeholder_resource_ids(path, engine):
    config = json.loads(path.read_text(encoding="utf-8"))
    model, admin = engine["check_model"](config["Model"]), engine["check_admin"](config["Admin"])
    assert engine["check_catalogue"](config["Catalogue"], model, admin)
    assert all(v.startswith("replace-with-") for v in config["Storage"].values()), config["Storage"]
