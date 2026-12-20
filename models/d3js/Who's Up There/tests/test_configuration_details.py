"""A run says which configuration made it."""

import json
from pathlib import Path

import pytest

import run_local

HERE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("details, label", [
    ({"Version": "1.0", "Version Date": "2026-12-20"}, " · Configuration 1.0 (2026-12-20)"),
    ({"Version": "1.0"}, " · Configuration 1.0"),
    ({"Version Date": "2026-12-20"}, " · Configuration 2026-12-20"),
    ({"Maintainer": "Workflow owner"}, ""),
    ({}, "")])
def test_the_footer_names_the_configuration(details, label):
    assert run_local.load_script("sky_plot.py")["configuration_label"](details) == label


def test_the_details_must_be_an_object(engine):
    assert engine["configuration_details"]({}) == {}
    with pytest.raises(ValueError, match="Configuration Details"):
        engine["configuration_details"]({"Configuration Details": "1.0"})


@pytest.mark.parametrize("path", ["examples/catalogue/config.json", "examples/rassvet/config.json",
                                  "template/config.json"])
def test_each_committed_config_says_where_it_lives(path):
    details = json.loads((HERE / path).read_text(encoding="utf-8"))["Configuration Details"]
    assert details["Config File"] == "models/d3js/Who's Up There/" + path
    assert set(details) == {"Version", "Version Date", "Change Note", "Maintainer", "Git Repository",
                            "Config File", "Review By"}
