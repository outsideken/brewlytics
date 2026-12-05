# Bubble Map

A brewlytics workflow that turns a table of located points into an
interactive [d3.js](https://d3js.org/) map: one self-contained `.html` page
that anyone can download and open in a browser.

It is named for its method: d3's
[bubble map](https://observablehq.com/@d3/bubble-map), points on a map sized
by value, drawn with `d3.geoPath`. It was first published here as *Point Map*.

Each point is a circle on a world basemap. Its **area** shows a value, its
**colour** shows a kind, and a **ring and label** show that an earlier step
flagged it. Three optional layers add **reference points** (small grey
triangles), **areas of interest** (dashed outlines, each with a count of
the points inside) and **reference lines** (thin lines under the points). The largest point shown gets a bold label.

On the page you can:

* zoom and pan the map, with circles that keep their size, and drag
  sideways to spin the world round, past the 180th meridian;
* hover a point for its details, or click it to pin them; its time lights
  up on the time bar;
* click a chip to hide or show a kind or a layer;
* hover the time bar, when points have times, for the count in each block
  of time, and drag across it to show one window; the points outside
  the block you're on fade, to show where that burst happened;
* open the table view, which lists what's on the map.
* switch between light and dark; the page starts in the computer's own
  setting. The tab shows a small icon in the `Point Colour`, built into the
  page.
* **Download data** (arrow icon, top right): the points shown (after any chip, time-bar or filter
  choice) as CSV, headed by the title, ICOD and stats;
* **Snapshot** (camera icon, top right): a PNG of the page as it looks now: title, stats, note, key,
  the map at its current spin and zoom, the time bar and the sources.

The instructions sit behind *How to use* under the map.

## In brew

```
points table  ──┐
context table ──┼─► Python Script (d3_bubble_map.py) ──► Map (HTML page)
areas table   ──┤                                   ├─► Map Stats (JSON)
lines table   ──┤                                   │
parameters    ──┘                                   └─► Map Table
```

Paste [`d3_bubble_map.py`](d3_bubble_map.py) into a **Python Script**
functional. It needs `pandas` and `shapely`; it has not yet been run in brew,
so check that brew has `shapely` before you rely on it. The page
loads d3, topojson-client and the basemap from a CDN.

**Points table:** one row per point. Other columns pass through to the
tooltip if the Schema lists them.

| column | | what |
|---|---|---|
| `label` | required | the point's name |
| `longitude`, `latitude` | required | WGS-84 decimal degrees; unusable rows are left off and counted by reason |
| `size` | optional | the value the circle's area shows; blank = smallest circle |
| `time` | optional | year, `YYYY-MM`, `YYYY-MM-DD` or ISO date-time (converted to UTC); adds the time bar |
| `kind` | optional | category for the colour |
| `emphasis` | optional | `Y` to ring and label the point: whatever an earlier analytic flagged |
| `detail`, `source` | optional | tooltip text, and an absolute http(s) link |
| `short` | optional | a shorter name for the map label; the popup and table keep `label` |
| `shade` | optional | a number (e.g. depth) whose class, set by `Shade`, colours the circle |

**Context table** (optional): `label`, `longitude`, `latitude`, and optional
`detail`, `source`. **Areas table** (optional): `label` and `wkt`, a
`POLYGON` or `MULTIPOLYGON` with longitude first. **Lines table**
(optional): `label` and `wkt`, a `LINESTRING` or `MULTILINESTRING`, drawn
as thin lines under the points (boundaries, routes, faults).

**Parameters** (JSON, merged; one string or one per parameter):

| parameter | default | what |
|---|---|---|
| `Map Title` | required | page title; it can state the finding: `{n}` becomes the number of points on the map and `{largest}` the largest point's label (the stats line then leaves the count out) |
| `Page Title` | Map Title's first line | the name in the browser tab and bookmarks; keep it short, as tabs cut long names off. `{n}` and `{largest}` work as in Map Title |
| `Map Filename` | required | output file; spaces become `_`, extension forced to `.html` |
| `Data Sources` | none | `{"label": "url"}` links under the title |
| `Table Roles` | `["points", "context", "areas", "lines"]` | what each wired table is, in wiring order |
| `Schema` | default names | which of your columns fills each field, per table, plus `tooltip` columns |
| `Size Label` | `Size` | what `size` measures |
| `Size Scale` | `area` | `area`: area grows with the value. `exponential`: area grows with `Size Base`^value, for values that are already logarithms |
| `Size Base` | `2` | base for `exponential` |
| `Highlight Largest` | `true` | a bold label on the largest point shown, placed before any other label |
| `Point Colour` | `#e31a1c` | colour of points without a kind |
| `Kind Colours` | none | `{"kind": "#rrggbb"}`; other kinds take ColorBrewer Dark2 |
| `Context Label` | `Context` | legend name of the context layer |
| `Basemap` | `land-10m` | `land` or `countries` (with borders) and the finest scale to sharpen to as the reader zooms in: `land-10m`, `land-50m`, `land-110m`, `countries-10m`, `countries-50m`, `countries-110m`; or `none`. The page opens on 1:110m and loads 1:50m and 1:10m only when zoomed in that far |
| `Projection` | `Equirectangular` | or `Equal Earth`, `Natural Earth` |
| `Latitude Range` | `[-60, 90]` | `[south, north]`: the band of latitudes shown; the default leaves out Antarctica, `[-90, 90]` shows the whole globe. Points outside are counted, and the header says "*n* in polar regions not shown" |
| `Minimum Size` | none | points with a smaller `size` are left off and counted; points without a size are kept |
| `Minimum Size Note` | none | why the filter, shown under the title after "Showing *size* *n* and above." `{n}` in the note becomes the count left out; without `{n}` the page adds "*n* smaller points are below this threshold and not shown on this map." first |
| `Minimum Size Reason` | none | the longer why, behind a *Why?* link after the note, so the header stays short; the snapshot prints it in full |
| `Point Noun` | `point` | what a point is, for counts on the page: `"site"` or `["person", "people"]` |
| `Center Longitude` | `0` | the longitude in the middle of the map when the page opens; `150` keeps the Pacific in one piece |
| `Flag Label` | none | what a flag means, e.g. `M 6.0+`; shown with the flagged count |
| `Shade` | none | colour classes for `shade`: `{"label", "unit", "breaks", "colours", "names"}`, one more colour than breaks; colour then shows the class instead of the kind, with a key above the map. An optional `"dark"` list, one colour per class, is used in dark mode |
| `Lines Label` | `Lines` | name of the lines layer's chip |
| `ICOD` | none | information cut-off date: when the data were current, e.g. when the feed was pulled. Shown first in the header, and in both downloads |
| `Glossary` | none | `{"term": "explanation"}`: a term in a popup's `detail` or tooltip column names becomes a dotted link that opens a second popup with the explanation, so popups stay short |

A Schema maps your column names:

```json
{"points":  {"label": "name", "size": "value", "kind": "type"},
 "context": {"label": "Name", "longitude": "Longitude", "latitude": "Latitude", "detail": "Type"},
 "areas":   {"wkt": "geometry"},
 "tooltip": ["owner", "status"]}
```

A string names a column; `{"value": "text"}`, `true` or a number is a
constant for every row. Brew's type suffixes are ignored, so `Name` finds
`Name{string}`.

**Outputs**

* **Map** (`outputs.resource`): the page.
* **Map Stats** (`outputs.string`): rows read and mapped, rows not mapped by
  reason, points by kind, the first and last time, the size range, the
  largest point, context points, points in each area, and the parameters.
* **Map Table** (`outputs.table`): one row per kind with its count, flagged
  count, size range, and first and last time.

## Say what you filtered

A filter changes what the reader sees, so the page says it: `Minimum Size`
puts a line under the title with the cut, how many points it left out, and
the `Minimum Size Note`. The Map Stats JSON records the same, and its counts
add up: rows = mapped + not mapped (bad coordinates) + below the minimum.

## Analytics go before the map

The map draws what it is given. Thresholds, areas of interest and alerts
belong in the steps before it, which mark rows with `emphasis` (and can drop
rows, or set `kind`). The same areas table can feed both an analytic and
the map, which then shows each area with its count.

Areas are tested on longitude and latitude as plane coordinates, so give an
area that crosses the 180th meridian as two polygons.

## Run it locally

```bash
pip install -r requirements.txt
python run_local.py                          # template/ -> template/bubble_map.html
python run_local.py examples/usgs_earthquakes
python run_local.py my_folder --out web      # your own points.csv (+ context.csv, areas.csv) and params.json
python -m pytest tests
```

`run_local.py` supplies a stand-in `brewlytics` module, so the script runs
unchanged. It wires `points.csv`, then `context.csv`, `areas.csv` and
`lines.csv` if they exist.

## Examples

| example | what |
|---|---|
| [usgs_earthquakes](examples/usgs_earthquakes/) | 30 days of the USGS earthquake feed, M 4.5 and above, Pacific-centred, shaded by depth, with NOAA's volcano list as context and the PB2002 plate boundaries as lines |

## Not yet

* **Touch devices.** Hover drives the linked views: a quake's time on the
  time bar, and fading the map to one block of time. Tapping pins a point,
  but the time-bar readout and fading have no touch equivalent yet.
* **Areas across the 180th meridian** must be given as two polygons.
