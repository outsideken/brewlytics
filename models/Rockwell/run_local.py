"""Run the Rockwell scripts locally, on a folder of inputs.

brew chains three Python Scripts: ``orbit_store.py`` (keeps the orbits),
``rockwell.py`` (finds the passes) and ``sky_plot.py`` (draws them). This
runs the last two on the orbit table you give it, with the same code brew runs.
The scripts are loaded as libraries, so the run can start at a fixed time and
the sample page is the same every time. h3 is switched off, so the prediction is
made at the point itself whether or not h3 is installed. The plot is given the
repository's basemap.

A data folder holds:

* ``location.json``: ``{"Name": ..., "Point": "POINT(lon lat)"}``;
* ``satellites.json``: a list of catalogue group names, NORAD IDs and
  Celestrak group names;
* ``config.json``: the model's configuration; a local run reads Model, Admin,
  Catalogue and the optional ``Configuration Details``;
* ``orbits.csv``: the orbit store's output table (Celestrak GP columns plus
  Group, Fetched (UTC) and LAUNCH_DATE);
* ``params.json`` (optional): ``{"Start (UTC)": "2026-12-14T22:40:00Z"}``, the
  execution time (default now), and optionally ``"Time Range"`` as in the request.

The JPL ephemeris (``de440s.bsp``, about 33 MB, public domain) is read from the
path in the environment variable ROCKWELL_EPHEMERIS, or from
``~/.skyfield-data/de440s.bsp``. Get it from
https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp

The page is written into the data folder unless ``--out`` says otherwise.

    python run_local.py                      # the minimal starter data in template/
    python run_local.py examples/<name>      # one of the worked examples
    python run_local.py my_data --out web    # your own folder
"""

import argparse
import json
import os
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
EPHEMERIS_DEFAULT = Path.home() / ".skyfield-data" / "de440s.bsp"
FLAGS = {"rockwell.py": "ROCKWELL_LIBRARY", "sky_plot.py": "SKY_PLOT_LIBRARY",
         "orbit_store.py": "ORBIT_STORE_LIBRARY"}


def load_script(name: str) -> dict:
    """A brew script's functions, without running its brew body."""
    sys.modules.setdefault("brewlytics", types.SimpleNamespace(inputs=None, outputs=None))
    names = {"__name__": Path(name).stem, FLAGS[name]: True}
    exec(compile((HERE / name).read_text(encoding="utf-8"), name, "exec"), names)
    return names


def ephemeris_path() -> Path:
    path = Path(os.environ.get("ROCKWELL_EPHEMERIS") or EPHEMERIS_DEFAULT).expanduser()
    if not path.is_file():
        raise FileNotFoundError("The JPL ephemeris is not at %s. Download de440s.bsp from "
                                "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp "
                                "and put it there, or set ROCKWELL_EPHEMERIS." % path)
    return path


def read_json(folder: Path, name: str, default=None):
    path = folder / name
    if not path.exists():
        if default is None:
            raise FileNotFoundError("%s has no %s" % (folder, name))
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def run(location: dict, satellites: list, config: dict, orbits: pd.DataFrame, now: datetime = None,
        time_range: str = None) -> dict:
    """The engine and the plot on these inputs: {"Tables", "Summary", "Page", "Page Name"}."""
    sys.modules["h3"] = None                       # the same page with or without h3
    engine, plot = load_script("rockwell.py"), load_script("sky_plot.py")
    result = engine["rockwell"](location, satellites, config, orbits,
                                     engine["load_ephemeris"](str(ephemeris_path())),
                                     now or datetime.now(timezone.utc), time_range)
    tables, summary = result["Tables"], result["Summary"]
    return {"Tables": tables, "Summary": summary,
            "Page": plot["sky_plot_html"](tables["Windows"], tables["Tracks"], summary,
                                          json.loads((HERE / "basemap" / "natural_earth.json").read_text(encoding="utf-8"))),
            "Page Name": plot["page_name"](summary)}


def run_folder(folder, out_dir=None) -> dict:
    """Run on a data folder; writes the page and returns run()'s result plus the page's path."""
    folder = Path(folder).resolve()
    params = read_json(folder, "params.json", {})
    start = params.get("Start (UTC)")
    now = datetime.fromisoformat(start.replace("Z", "+00:00")) if start else None
    result = run(read_json(folder, "location.json"), read_json(folder, "satellites.json"),
                 read_json(folder, "config.json"),
                 pd.read_csv(folder / "orbits.csv", dtype=str, keep_default_na=False), now,
                 params.get("Time Range"))
    out = Path(out_dir) if out_dir else folder
    out.mkdir(parents=True, exist_ok=True)
    result["Path"] = out / result["Page Name"]
    result["Path"].write_text(result["Page"], encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", nargs="?", default=str(HERE / "template"),
                        help="folder with the input files (default: template/)")
    parser.add_argument("--out", help="where to write the page (default: the data folder)")
    args = parser.parse_args()
    result = run_folder(args.folder, args.out)
    print("--- run summary ---")
    print(json.dumps({k: result["Summary"][k] for k in ("Start (UTC)", "Rows", "Mask Angles (Degrees)")}, indent=2))
    print("page:", result["Path"])


if __name__ == "__main__":
    main()
