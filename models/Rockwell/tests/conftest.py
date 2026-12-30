"""Shared fixtures: the brew scripts as libraries, the example's inputs, and a stand-in `brewlytics` module."""

import json
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent.parent          # the workflow folder
sys.path.insert(0, str(HERE))
sys.modules["h3"] = None                                # the same result with or without h3

import run_local  # noqa: E402

FIXTURES = HERE / "tests" / "fixtures"
EXAMPLE = HERE / "examples" / "rassvet"
START = datetime(2026, 12, 14, 22, 40, tzinfo=timezone.utc)      # the example's start
GP_COLUMNS_END = "MEAN_MOTION_DDOT"                                # the last Celestrak GP column in the fixtures


def pytest_configure(config):
    config.addinivalue_line("markers", "reference: exact numbers that depend on the pinned library versions "
                                       "(skipped on the floor job)")


def text_table(path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def engine():
    return run_local.load_script("rockwell.py")


@pytest.fixture(scope="session")
def orbit_store():
    return run_local.load_script("orbit_store.py")


@pytest.fixture(scope="session")
def plot():
    return run_local.load_script("sky_plot.py")


@pytest.fixture(scope="session")
def ephemeris(engine):
    try:
        path = run_local.ephemeris_path()
    except FileNotFoundError as err:
        pytest.skip(str(err))
    return engine["load_ephemeris"](str(path))


@pytest.fixture
def inputs():
    """The RASSVET example's inputs: location, satellites, config, orbits."""
    return dict(location=read_json(EXAMPLE / "location.json"), satellites=read_json(EXAMPLE / "satellites.json"),
                config=read_json(EXAMPLE / "config.json"), orbits=text_table(EXAMPLE / "orbits.csv"))


def brew(script, **given):
    """Run a brew script's body with these inputs, as a stand-in `brewlytics` module supplies them."""
    module = types.ModuleType("brewlytics")
    module.inputs = types.SimpleNamespace(**given)
    module.outputs = types.SimpleNamespace(string=None, table=None, tables=None, resource=None)
    module.__all__ = ["inputs", "outputs"]
    sys.modules["brewlytics"] = module
    try:
        exec(compile((HERE / script).read_text(encoding="utf-8"), script, "exec"), {"__name__": "x"})
    finally:
        sys.modules.pop("brewlytics", None)
    return module.outputs
