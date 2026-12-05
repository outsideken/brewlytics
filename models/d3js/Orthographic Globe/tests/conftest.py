"""Shared fixtures: run the brew script through run_local.py's stand-in module."""

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent.parent          # the workflow folder
sys.path.insert(0, str(HERE))

import run_local  # noqa: E402

PARAMS = {'Map Title': 'Test globe', 'Map Filename': 'test globe'}


def read(folder, name='lines.csv'):
    return pd.read_csv(Path(folder) / name, dtype=str, keep_default_na=False)


@pytest.fixture
def template_lines():
    """A fresh copy of the template lines table."""
    return read(HERE / 'template')


@pytest.fixture
def template_tables():
    """Fresh copies of the template's lines and points tables."""
    return [read(HERE / 'template', 'lines.csv'), read(HERE / 'template', 'points.csv')]


@pytest.fixture
def run(tmp_path):
    """Run the script on tables; return (outputs, stats dict, page text)."""
    def _run(tables, params=None):
        tables = tables if isinstance(tables, list) else [tables]
        out = run_local.run(tables, params or PARAMS, (), tmp_path)
        page = (tmp_path / out.resource).read_text(encoding='utf-8')
        return out, json.loads(out.string), page
    return _run


def page_data(page):
    """The data embedded in a page."""
    return json.loads(re.search(r'<script id="map-data" type="application/json">(.*?)</script>',
                                page, re.DOTALL).group(1))
