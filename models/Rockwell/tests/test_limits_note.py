"""Every run says where a group's limits come from, or that nobody has checked them."""

import pytest

MODEL = {"Default Min Elevation (Degrees)": 10, "Max Observer Sun Elevation (Degrees)": -6,
         "Classes": {"Sparse": {"Outputs": ["Windows"]}, "Dense": {"Outputs": ["Counts"]}}}


def note(engine, group):
    return engine["limits_note"](dict({"Name": "G", "Class": "Sparse"}, **group), MODEL)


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


@pytest.mark.parametrize("group", [
    {}, {"Min Sun Elevation (Degrees)": 15}, {"Visible To Eye?": True}, {"Min Elevation (Degrees)": 25},
    {"Max Off-Nadir (Degrees)": 30}, {"Incidence Range (Degrees)": [29, 46]}])
def test_the_default_is_named_exactly_when_the_engine_applies_it(engine, group):
    applied = not ({"Min Elevation (Degrees)", "Incidence Range (Degrees)"} & set(group)) \
        and engine["elevation_band"](group, 10)["Min"] == 10
    assert ("default minimum elevation of 10°" in note(engine, group)["Text"]) == applied


def test_a_sun_only_group_names_the_default_mask_it_draws(engine):
    group = {"Name": "G", "Class": "Sparse", "Min Sun Elevation (Degrees)": 15}
    assert engine["mask_angles"]([group], MODEL) == [10]
    assert "the model's default minimum elevation of 10° and the sun at least 15°" in note(engine, group)["Text"]


def test_a_naked_eye_group_names_the_naked_eye_rules(engine):
    text = note(engine, {"Visible To Eye?": True})["Text"]
    assert "a sunlit satellite and the sun no higher than -6° at the place" in text


def test_a_counted_class_does_not_claim_a_sun_rule_it_does_not_apply(engine):
    text = note(engine, {"Class": "Dense", "Min Sun Elevation (Degrees)": 15, "Visible To Eye?": True})["Text"]
    assert "sun" not in text


def test_a_minimum_elevation_replaces_the_upper_incidence_angle(engine):
    text = note(engine, {"Min Elevation (Degrees)": 5, "Incidence Range (Degrees)": [29, 46]})["Text"]
    assert "an incidence angle of at least 29°" in text and "46°" not in text
