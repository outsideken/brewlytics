# Orthographic Globe

A brewlytics workflow that turns a table of lines into an interactive
[d3.js](https://d3js.org/) globe: one self-contained `.html` page that
anyone can download and open in a browser.

It is named for its method: d3's orthographic projection
([`d3.geoOrthographic`](https://d3js.org/d3-geo/azimuthal#geoOrthographic)),
drawn with `d3.geoPath` and turned with `d3.drag`.

Each line is drawn on a globe the reader can turn:

* its **width** shows a value;
* its **colour** shows its kind, such as a route or an operator, or else
  when it started, earliest pale to latest dark;
* a **dashed** line is one not yet in use.

An optional points layer adds places such as stations, ports or junctions.
Dots are sized by a value when the points have one.

On the page you can:

* drag to turn the globe, and scroll or pinch to zoom; coastlines sharpen
  as you zoom in;
* hover over a line for its details, or click it to keep them. Every row
  with the same label lights up together, with the points it meets;
* hover over or click a point for its details; its lines light up;
* click a chip to hide or show the lines, the points, or one kind of line;
* move the **year slider** to show only the lines that had started by
  that year. The count beside the slider follows;
* switch between light and dark; the page starts in the computer's own
  setting;
* **Snapshot** (camera icon, top right): a PNG of the page as it looks now:
  title, stats, note, the key for what is shown, the globe and the sources.
  Zoomed in, it adds the view's centre, zoom and number of lines in view,
  lists only the kinds in view (counted in view), and draws a scale bar,
  true at the centre;
* **Download** (arrow icon, top right) the lines shown as CSV, headed by
  the title, ICOD and note.

The instructions sit behind *How to use* under the globe.

## In brew

```
lines table           ──┐
points table          ──┼─► Python Script (d3_orthographic_globe.py) ──► Globe (HTML page)
parameters (resource) ──┘                                    ├─► Map Stats (JSON)
                                                             └─► Map Table
```

Paste [`d3_orthographic_globe.py`](d3_orthographic_globe.py) into a **Python Script**
functional. It needs `pandas` and `shapely`. The page loads d3,
topojson-client and the basemap from a CDN.

**Lines table:** one row per line, or per part of a line.

| column | | what |
|---|---|---|
| `label` | required | the line's name; rows with the same label are one line |
| `wkt` | required | a `LINESTRING` or `MULTILINESTRING`, longitude first, in degrees |
| `size` | optional | the value the width shows; blank = mid width and faint, so an unknown value doesn't read as a small one |
| `time` | optional | when the line started: year, `YYYY-MM`, `YYYY-MM-DD` or ISO date-time; adds the year slider, and sets the colour when there are no kinds |
| `kind` | optional | a group the line belongs to; each kind gets a colour and a chip |
| `dashed` | optional | `Y` to dash the line, e.g. planned |
| `detail`, `source` | optional | tooltip text, and an absolute http(s) link |

**Points table** (optional): `label`, `longitude`, `latitude`, and optional
`size` (the dot's area), `detail`, `source`, and `lines`: the labels of the
lines that meet at the point, separated by `;`. With `lines`, pointing at a
point lights up its lines and pointing at a line lights up its points. Dots
are drawn faint until then.

**Parameters** (JSON): a JSON file wired as the script's resource
(`inputs.resources[0]`), such as the example's `params.json`. String inputs
(`inputs.list`) work too, one string or one per parameter, and are merged
after the resource, so a key given there wins.

| parameter | default | what |
|---|---|---|
| `Map Title` | required | page title; `{n}` becomes the number of lines (distinct labels), `{largest}` the label of the widest. A line break starts a subtitle |
| `Page Title` | Map Title's first line | the name in the browser tab |
| `Map Filename` | required | output file; spaces become `_`, extension forced to `.html` |
| `ICOD` | none | information cut-off date: when the data were current. Shown first in the header and in the download |
| `Note` | none | one line under the title, e.g. how old the data are and what that leaves out |
| `Data Sources` | none | `{"label": "url"}` links under the globe |
| `Table Roles` | `["lines", "points"]` | what each wired table is, in wiring order |
| `Schema` | default names | which of your columns fills each field, per table, plus `tooltip` columns: `{"lines": [...], "points": [...]}`, or a list for the lines |
| `Width Label`, `Width Unit` | `Size`, none | what `size` measures and its unit |
| `Width Scale` | `linear` | or `log`, for values that span several orders of magnitude; every size must then be above 0 |
| `Colour By` | `kind`, else `time`, else `none` | what sets the colour; `none` draws every line in Line Colour |
| `Kind Label` | `Kind` | what `kind` is, for the key |
| `Kind Colours` | ColorBrewer Dark2 | a list, taken by the kinds from most lines to fewest, or `{"kind": "colour"}`; kinds left over are grey |
| `Time Label` | `Started` | what `time` is, for the colour key |
| `Time Colours` | ColorBrewer YlGnBu | colours from earliest to latest: a list, or `{"colours": [...], "dark": [...]}` |
| `Line Colour` | `#2171b5` | the colour of lines when there are no kinds or times |
| `Dashed Label` | `Dashed` | what a dashed line means |
| `Lines Label`, `Points Label` | `Lines`, `Points` | the layers' names on the page |
| `Line Noun` | `line` | what a line is, for counts: `"route"` or `["route", "routes"]` |
| `Center Longitude`, `Center Latitude` | `0`, `20` | the point facing the reader when the page opens |
| `Basemap` | `land-10m` | `land` or `countries` (with borders) and the finest scale: `-10m`, `-50m` or `-110m`; or `none`. The page opens on 1:110m and loads 1:50m (zoom 1.5×) and 1:10m (3×) only when zoomed in that far |

A string in the Schema names a column; `{"value": "text"}`, `true` or a
number is a constant for every row. Brew's type suffixes are ignored, so
`name` finds `name{string}`.

**Outputs**

* **Globe** (`outputs.resource`): the page.
* **Map Stats** (`outputs.string`): rows, lines and parts, dashed lines,
  lines without a time or size, the lines of each kind, the first and last
  year, the size range, the widest line, points mapped and not mapped, the
  point–line links and any whose line label was not found, and the
  parameters.
* **Map Table** (`outputs.table`): one row per line: parts, size, time,
  kind, dashed.

## Date the data

A globe of infrastructure looks current whether it is or not. Set `ICOD`
to when the data were current, and say in `Note` what that leaves out.
The header and the download both carry them.

## Prepare the tables

[`prep_lines.py`](prep_lines.py) turns line and point data from another
source (GeoJSON or CSV) into the two tables, from a JSON config. It joins
a line's parts, links each point to the lines that pass within `Near Km`,
gives each point a region from its country's ISO 3166-1 alpha-3 code and
each line a kind (from a `kind` field when the data have one, else from
the regions it meets), and writes `lines.csv` and
`points.csv` in the globe's own column names. Points need a country code;
the country name beside it is only for display.

[`prep_defaults.json`](prep_defaults.json) holds the rules: distances,
regions (lists of country codes), region rules and the ordered kind
(corridor) rules.

Each dataset is a **prep set**: one folder or zip, named after its data
(`my_routes_2024_prep/` or `my_routes_2024_prep.zip`), holding

* its config, `my_routes_2024_prep.json`: the file names, the source's
  field names, and any defaults it overrides;
* the lines and points files the config names;
* optionally its own `prep_defaults.json`.

Newer data needs a new prep set, not new code:

```bash
python prep_lines.py examples/submarine_cables_2018/greg_cables_2018_prep         # a folder: writes lines.csv, points.csv beside it
python prep_lines.py --pack examples/submarine_cables_2018/greg_cables_2018_prep  # -> greg_cables_2018_prep.zip
python prep_lines.py greg_cables_2018_prep.zip                                     # a zip works the same
```

`--pack` zips the config, the two data files and a copy of the defaults, so
a zip is one file to upload and records the rules it was prepared with.
Zips are built, not committed.

**In brew**, the prep is its own Python Script, ahead of the globe:

```
prep set zip (resource) ──► Python Script (prep_lines.py) ──► lines, points tables ──► Python Script (d3_orthographic_globe.py) ◄── params.json (resource)
                                                         └──► Prep Stats (JSON)
```

Paste [`prep_lines.py`](prep_lines.py) into a Python Script functional and
wire the zip as its resource. It sets `outputs.tables` to `[lines,
points]`, in the order the globe's `Table Roles` expects, and
`outputs.string` to Prep Stats: counts, lines of each kind, countries with
no region, and the config used. The same file runs locally from the
command line.

## Tracks from positions

When the data are positions (an animal, a vessel or a vehicle at a time
and place), [`positions_to_lines.py`](positions_to_lines.py) turns them
into lines first: one per track, or one per track per year (a year can
start in any month, e.g. July–June). It can keep only some rows (one
sensor, or a model's positions), thin each track to one position a day,
drop short lines and dash those tracked for only a few days. It measures
each line's great-circle km and writes the globe's own column names, so
its table can go straight to the globe, or into a prep set as a CSV of
lines. A day that crosses the 180° meridian keeps its place there, and a
line that crosses it is drawn the short way round.

```bash
python positions_to_lines.py positions.csv.gz config.json lines.csv
```

**In brew**, paste it into a Python Script functional, wire the positions
table as its table and the config as one JSON string in its list.
`outputs.table` is the lines; `outputs.string` is Line Stats, with the
config used.

## Run it locally

```bash
pip install -r requirements.txt
python run_local.py                                  # template/ -> template/orthographic_globe.html
python run_local.py examples/submarine_cables_2018
python -m pytest tests
```

`run_local.py` supplies a stand-in `brewlytics` module, so the script runs
unchanged. It wires `lines.csv`, then `points.csv` if it exists.

## Examples

| example | what |
|---|---|
| [submarine_cables_2018](examples/submarine_cables_2018/) | 265 submarine internet cables and 701 landing stations from Greg's Cable Map, as of April 2018; the station layer is heavily corrected, with every change logged |
| [tropical_cyclones_2025](examples/tropical_cyclones_2025/) | 114 tropical cyclones of the 2025 season worldwide from IBTrACS, with the 439 towns within 100 km of a track; the same scripts, unchanged, with its own prep set and regions |
| [white_storks_1991_2017](examples/white_storks_1991_2017/) | 142 migration years of 88 wild white storks from the Max Planck Institute's satellite tracking (Movebank), coloured by flyway into Africa, with the six bottlenecks they cross |
| [east_australian_humpbacks_2008_2011](examples/east_australian_humpbacks_2008_2011/) | 47 humpback whales satellite-tagged off eastern Australia and in East Antarctica (Movebank), one line each from `positions_to_lines.py`, coloured by tagging group from a `kind` field; one track crosses 180° |

## Not yet

* **A table view** of the lines.
* **Flat projections.** The globe shows one hemisphere at a time.
* **Points over time.** The year slider filters lines only.
