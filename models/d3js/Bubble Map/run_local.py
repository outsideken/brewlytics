"""Run d3_bubble_map.py locally, unchanged, with a stand-in `brewlytics` module.

The stand-in plays the brew model around the Python Script functional:

* ``inputs.tables``: ``points.csv`` from the data folder, then ``context.csv``,
  ``areas.csv`` and ``lines.csv`` if the folder has them, as CSV to Table functionals would
  supply them (every value as text).
* ``inputs.list``: the folder's ``params.json`` as one JSON string, the whole
  model configuration in one parameter. ``Table Roles`` is filled in from the
  files found, unless params.json sets it.

The page is written into the data folder unless ``--out`` says otherwise.

    python run_local.py                    # the minimal starter data in template/
    python run_local.py examples/<name>    # one of the worked examples
    python run_local.py my_data --out web  # your own points/params
"""

import argparse
import json
import os
import sys
import types
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / 'd3_bubble_map.py'
ROLES = ['points', 'context', 'areas', 'lines']   # one CSV per role: points.csv, context.csv, areas.csv, lines.csv


def fake_brewlytics(tables, params, resources=()):
    """Return a module with brew's ``inputs`` / ``outputs`` shape."""
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(list=[json.dumps(params)],
                                       tables=list(tables), resources=list(resources))
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    return mod


def read_params(folder):
    """Read the folder's ``params.json`` (the model configuration); ``{}`` if there is none."""
    path = Path(folder) / 'params.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def read_table(path):
    """Read a CSV as text, the way CSV to Table supplies it."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def run(tables, params, resources=(), out_dir='.'):
    """Execute the brew script in ``out_dir`` and return its ``outputs``."""
    mod = fake_brewlytics(tables, params, resources)
    sys.modules['brewlytics'] = mod
    cwd = os.getcwd()
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    os.chdir(out_dir)
    try:
        exec(compile(SCRIPT.read_text(encoding='utf-8'), str(SCRIPT), 'exec'), {'__name__': '__main__'})
    finally:
        os.chdir(cwd)
        sys.modules.pop('brewlytics', None)
    return mod.outputs


def run_folder(folder, out_dir=None):
    """Run the script on a data folder holding points.csv, params.json and optional context.csv / areas.csv."""
    folder = Path(folder).resolve()
    found = [role for role in ROLES if (folder / ('%s.csv' % role)).exists()]
    params = read_params(folder)
    params.setdefault('Table Roles', found)
    tables = [read_table(folder / ('%s.csv' % role)) for role in params['Table Roles']]
    return run(tables, params, (), out_dir or folder)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('folder', nargs='?', default=str(HERE / 'template'),
                    help='folder with points.csv and params.json (default: template/)')
    ap.add_argument('--out', help='where to write the page (default: the data folder)')
    args = ap.parse_args()
    out = run_folder(args.folder, args.out)
    print('\n--- outputs.string (Map Stats JSON) ---\n' + out.string)
    print('\n--- outputs.table (Map Table) ---')
    print(out.table.to_string(index=False))
    print('\n--- outputs.resource ---\n' + out.resource)


if __name__ == '__main__':
    main()
