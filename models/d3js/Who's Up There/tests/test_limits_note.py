"""Every run says where a group's limits come from, or that nobody has checked them."""

import pytest

DEFAULT = 10


def note(engine, group):
    return engine["limits_note"](dict({"Name": "G"}, **group), DEFAULT)


def test_an_unsourced_limit_says_it_has_not_been_checked(engine):
    n = note(engine, {"Min Elevation (Degrees)": 25})
    assert n["Short"] == "G: limits not checked"
    assert "a minimum elevation of 25°" in n["Text"] and "have not been checked against a source" in n["Text"]
    assert "Source" not in n


def test_a_sourced_limit_carries_its_source_and_makes_no_claim_it_is_unchecked(engine):
    source = {"Title": "Operator filing", "URL": "https://example.org/filing"}
    n = note(engine, {"Min Elevation (Degrees)": 25, "Limits Source": source})
    assert n["Source"] == source and n["Short"] == "G: limits"
    assert "not been checked" not in n["Text"] and "not checked" not in n["Short"]


@pytest.mark.parametrize("group, words", [
    ({}, "the model's default minimum elevation of 10°"),
    ({"Max Off-Nadir (Degrees)": 30}, "a viewing angle of at most 30° off-nadir"),
    ({"Incidence Range (Degrees)": [29, 46]}, "an incidence angle of 29° to 46°"),
    ({"Min Sun Elevation (Degrees)": 15}, "the sun at least 15° above the horizon"),
    ({"Max Off-Nadir (Degrees)": 30, "Min Sun Elevation (Degrees)": 15},
     "a viewing angle of at most 30° off-nadir and the sun at least 15° above the horizon"),
    ({"Min Elevation (Degrees)": 5, "Max Off-Nadir (Degrees)": 45, "Min Sun Elevation (Degrees)": -6},
     "a minimum elevation of 5°, a viewing angle of at most 45° off-nadir and the sun at least -6° above the horizon"),
])
def test_the_note_names_every_limit_the_group_uses(engine, group, words):
    assert words in note(engine, group)["Text"]


@pytest.mark.parametrize("bad", [
    "https://example.org", {"Title": "No address"}, {"URL": "https://example.org"},
    {"Title": "Not the web", "URL": "file:///etc/hosts"}, {"Title": 5, "URL": "https://example.org"}])
def test_a_malformed_limits_source_stops_the_run(engine, bad):
    with pytest.raises(ValueError, match="Limits Source"):
        engine["check_limits_source"]({"Name": "G", "Limits Source": bad})


def test_a_well_formed_limits_source_passes(engine):
    engine["check_limits_source"]({"Name": "G", "Limits Source": {"Title": "T", "URL": "http://example.org/x"}})
    engine["check_limits_source"]({"Name": "G"})
