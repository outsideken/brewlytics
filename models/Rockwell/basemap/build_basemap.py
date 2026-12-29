"""Make the Map View's basemap from Natural Earth (public domain).

    python basemap/build_basemap.py FOLDER

FOLDER holds these files from github.com/nvkelso/natural-earth-vector, tag
v5.1.2, folder geojson. They are not kept in this repo. The result,
basemap/natural_earth.json, is: the plot script cuts each page's area out of it.
"""

import json
import sys
from pathlib import Path

LINES = {"borders": "ne_50m_admin_0_boundary_lines_land", "states": "ne_50m_admin_1_states_provinces_lines"}
AREAS = {"land": "ne_50m_land", "lakes": "ne_50m_lakes"}
PLACES = "ne_50m_populated_places_simple"


def features(folder: Path, name: str) -> list:
    return json.loads((folder / (name + ".geojson")).read_text(encoding="utf-8"))["features"]


def thin(points: list) -> list:
    """Positions to two decimals (about 1 km, well under a pixel on the map), without repeats."""
    out = []
    for lon, lat, *_ in points:
        p = [round(lon, 2), round(lat, 2)]
        if not out or p != out[-1]:
            out.append(p)
    return out


def paths(geometry: dict) -> list:
    """Every ring or line of a geometry, each as a list of positions."""
    kind, c = geometry["type"], geometry["coordinates"]
    if kind == "LineString":
        return [c]
    if kind in ("MultiLineString", "Polygon"):
        return list(c)
    if kind == "MultiPolygon":
        return [ring for polygon in c for ring in polygon]
    raise ValueError("Unexpected geometry: " + kind)


def build(folder: Path) -> dict:
    out = {"source": "Natural Earth 5.1.2, 1:50m (public domain)"}
    for key, name in {**AREAS, **LINES}.items():
        shortest = 4 if key in AREAS else 2                 # a ring needs four positions, a line two
        out[key] = [t for f in features(folder, name) for p in paths(f["geometry"])
                    if len(t := thin(p)) >= shortest]
    # the most important places first, so the page can name those and stop when the map is full
    ranked = sorted((f["properties"]["scalerank"], -f["properties"]["pop_max"], f["properties"]["name"],
                     f["geometry"]["coordinates"]) for f in features(folder, PLACES))
    out["places"] = [[" ".join(name.split()), round(c[0], 2), round(c[1], 2)] for _, _, name, c in ranked]
    return out


if __name__ == "__main__":
    target = Path(__file__).with_name("natural_earth.json")
    target.write_text(json.dumps(build(Path(sys.argv[1])), ensure_ascii=False, separators=(",", ":")) + "\n",
                      encoding="utf-8")
    print("%s: %.1f MB" % (target.name, target.stat().st_size / 1e6))
