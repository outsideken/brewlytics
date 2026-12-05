# USGS earthquakes, past 30 days

The 480 earthquakes of magnitude 4.5 and above that the USGS reported in
the 30 days to 2026-12-02 20:52 UTC, on a Pacific-centred map with 1,609
volcanoes as context. Together they trace the
Pacific Ring of Fire. Open [USGS_Earthquakes.html](USGS_Earthquakes.html)
in a browser.

This refreshes the 2020 *Brewlytics Python Class 01* script, which drew a
USGS feed as a static matplotlib image. Its two halves are now separate
steps:

```
USGS Feed to Table ──► analytics (filters, thresholds, areas) ──► Bubble Map
       volcanoes ──────────────────────────────────────────────────┘
```

1. **[`source/usgs_feed_to_table.py`](source/usgs_feed_to_table.py)**, a
   brew Python Script, reads a USGS feed into a typed table: one row per
   event with location, magnitude, depth, UTC time, type, PAGER alert,
   tsunami flag, significance, link, and a one-line `detail` for the
   popup.
2. **Analytics** in brew decide what matters. Here a stand-in keeps only
   earthquakes that have a magnitude, and flags every one of magnitude 6.0
   or more (`emphasis = Y`, 13 events).
3. **[`d3_bubble_map.py`](../../d3_bubble_map.py)** draws the map, leaving out
   earthquakes below magnitude 4.5.

## What is filtered out, and why

| filter | where | left out here | why |
|---|---|---|---|
| type is `earthquake` | analytics step (`build_data.py`, `EVENT_TYPES`) | 307 events: 109 quarry blasts, 93 "other events", 68 explosions, 36 ice quakes, 1 landslide | Not earthquakes; most are man-made. |
| has a magnitude | analytics step (`build_data.py`) | 1 earthquake | Its size can't be shown or compared with the cut. |
| magnitude 4.5 and above | the map's `Minimum Size` parameter | 8,892 earthquakes | See below. |

9,680 events in the feed = 307 not earthquakes + 1 without a magnitude +
8,892 below M 4.5 + 480 on the map.

**Why magnitude 4.5.** Small earthquakes happen everywhere, but they are
only *recorded* where seismometers are close together. In this snapshot:

| cut | earthquakes | in Alaska | elsewhere in the US and its borders | rest of the world |
|---|---|---|---|---|
| none | 9,372 | 3,299 | 5,292 | 781 |
| 2.5 | 1,910 | 774 | 357 | 779 |
| 4.5 | 480 | 37 | 13 | 430 |

(By the `place` text: Alaska is a place ending in "Alaska"; "US and its
borders" is any other US state or territory, Mexico or Canada.)

Of the 7,462 earthquakes below M 2.5, all but 2 were in the United States
or just across its borders, and those 2 were one in Connecticut and one
with no place name. Even at 2.5, Alaska's dense network put 774 of the
1,910 there. The USGS catalogue is complete worldwide only from about
magnitude 4.5. At that cut the map shows where the Earth shakes rather than
where the networks are, and only 37 of 480 are in Alaska. 4.5 is also the
cut of the USGS `4.5_*` feeds.

The page says so under its title: *"Showing magnitude 4.5 and above. 8892
USGS-reported earthquakes are below this threshold and not shown on this
map."* (`Minimum Size Note` in `params.json`, whose `{n}` is the count),
then a *Why?* link that opens the reason (`Minimum Size Reason`), so the
header stays one line. The snapshot prints the reason in full. The Map Stats JSON records `Minimum Size` and
`# Below Minimum Size`, and its counts add up: 9,372 rows = 480 mapped + 0
not mapped + 8,892 below the minimum.

Thirty days rather than one gives the Ring of Fire enough quakes to show at
this cut (one day gave 22) without the clutter of the small ones.

The flag (`emphasis`) is a separate, stricter threshold, M 6.0, so that it
picks out the largest few rather than every quake shown.

Four of the 480 lie south of the map's default 60°S edge (Balleny Islands,
Pacific–Antarctic Ridge, west of Macquarie Island); the header says "4 in
polar regions not shown (south of 60°S)". `"Latitude Range": [-70, 90]` would show them.

## The data

| file | from |
|---|---|
| `points.csv` | the feed script's table, with its `detail` (depth, magnitude type and, where the USGS issued one, its [PAGER](https://earthquake.usgs.gov/data/pager/background.php) impact alert; 69 of the 480 shown have one): earthquakes with a magnitude, plus the analytics step's `emphasis` |
| `context.csv` | the volcano list: name, place and one line of detail, ending with the volcano's most recent significant eruption where NOAA records one (279 of 1,609) |
| `source/usgs_all_month.geojson.gz` | the [USGS "all earthquakes, past 30 days" feed](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php), saved 2026-12-02, gzipped |
| `lines.csv` | the 241 plate-boundary segments of PB2002, each named for its two plates, 65 marked subduction |
| `source/pb2002_boundaries.json`, `source/pb2002_plate_names.json` | [PB2002 plate boundaries](https://github.com/fraxen/tectonicplates): Peter Bird, *An updated digital model of plate boundaries*, G³ 4(3) 1027, 2003, [doi:10.1029/2001GC000252](https://doi.org/10.1029/2001GC000252); converted by Hugo Ahlenius, Nordpil; [Open Data Commons Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/) |
| `source/noaa_volcanoes.json` | [NOAA NCEI Volcano Locations](https://www.ngdc.noaa.gov/hazard/volcano.shtml), saved 2026-12-02, trimmed to the fields used |
| `source/noaa_significant_eruptions.json` | [NOAA NCEI Significant Volcanic Eruptions](https://www.ngdc.noaa.gov/hazel/view/hazards/volcano/event-search) (903 dated eruptions), saved 2026-12-02, trimmed to the fields used |

The USGS and NOAA data are US government works in the public domain. The plate boundaries are under the Open Data Commons Attribution License: credit Peter Bird, and Hugo Ahlenius, Nordpil, as the page's sources line does.

**Volcano eruption dates.** NOAA's volcano list gives only a coarse code for
the last eruption (`D1` = 1964 or later). Each volcano's tooltip adds its most
recent eruption from NOAA's *significant* eruptions database: the date, VEI
and toll, e.g. *Whakaari/White Island: 9 Dec 2019 (VEI 2): 22 deaths, 25
injuries*. That database lists eruptions that caused deaths, damage or a
tsunami, so a volcano may have erupted less harmfully since.

`python source/build_data.py` rebuilds the three CSVs from the saved files,
and the tests check that it reproduces them exactly.

## Parameters

[`params.json`](params.json) maps the feed's columns (`title`, `magnitude`,
`type`, `url`) to the map's fields and sets:

* `Size Scale` `exponential` with `Size Base` 2.83. Magnitude is already a
  logarithm, so a linear area would make an M7 barely bigger than an M5.
  2.83 is 4^0.75, the scaling the 2020 script used. Areas are in true
  proportion to 2.83^magnitude.
* `Minimum Size` 4.5, `Minimum Size Note` and `Minimum Size Reason`, as above.
* `ICOD` `2026-12-02T20:52:09Z`, the time the USGS generated the feed: the
  information cut-off date. In brew the feed script sets it from the feed
  it read, so a live run shows its own time (see *In brew*).
* `Feed` `all_month`, read by the feed script; the map ignores it.
* `Table Roles` `["points", "context", "lines"]`, read by the map; the
  feed script passes it on unread. With both in one JSON, it configures
  the whole model.
* `Lines Label` `Plate Boundaries`.
* `Page Title` `USGS Earthquakes`: the name in the browser tab, short
  because tabs cut long names off.
* `Center Longitude` 150, so the Pacific opens in one piece; drag sideways
  to spin the map.
* `Shade` colours each quake by depth, in the USGS classes: shallow under
  70 km (dark red), intermediate 70-300 km, deep 300 km and more (pale).
  Its `dark` colours, a step lighter on the same ColorBrewer Reds ramp,
  keep shallow and intermediate apart on the dark map.
  Shallow quakes shake the surface hardest; the deep ones trace the plates
  diving under Fiji-Tonga, Indonesia and South America. Of the 480: 347
  shallow, 107 intermediate, 26 deep.
* `Flag Label` `M 6.0+`, so the header says what the 13 flags are.
* `short` is the feed script's `short_title`: `M 6.8 · Lospalos, Timor Leste`
  for `M 6.8 - 105 km NE of Lospalos, Timor Leste`, so more labels fit. The
  popup keeps the full title.
* `Point Noun` `earthquake`, so the page counts earthquakes, not points.
* `kind` is the constant `Earthquakes` (the analytics step has already
  dropped the other event types), so the chip reads `Earthquakes (480)`.
* `tooltip`: `sig`, `status` and `felt`.
* `Glossary`: short explanations of the terms in the popups (depth, the
  magnitude types `mb`, `mww`, `mwr`, `mw`, `ml`, `md`, the USGS impact
  alert, `sig`, `status`, `felt`, `VEI`, last significant eruption). Each
  shows as a dotted link that opens a second popup, so the first stays
  short.

## In brew

```
configuration JSON ──► USGS Feed to Table ──table──► (analytics) ──► Bubble Map  (1st table)
                                          └─string───────────────► Bubble Map  (List input)
volcanoes ──► CSV to Table ───────────────────────────────────────► Bubble Map  (2nd table)
plate boundaries ──► CSV to Table ────────────────────────────────► Bubble Map  (3rd table)
```

* Give the feed script the whole of `params.json` as its configuration.
  It reads only `Feed` and `Feed URL`. Its string output is that same
  configuration with `ICOD` set to the time the USGS generated the feed,
  plus a `Feed Stats` entry (counts, events by type, magnitude range).
  Wire that string into the Bubble Map's List input, so the page's ICOD is
  always the time of the data it shows. The map ignores `Feed`, `Feed URL`
  and `Feed Stats`; its Map Stats echoes them, which records the feed the
  page came from.
* The volcano and plate-boundary tables are `context.csv` and `lines.csv`,
  uploaded and read with CSV to Table. They are snapshots and don't
  update with the feed.
* `Map Title` says "past 30 days" and "4.5+": change it with `Feed` or
  `Minimum Size`.
* Set the feed script's `Feed` parameter to `all_month` to match this
  example, or another feed: `all_hour` up to `all_month`, `2.5_week`,
  `4.5_month` and so on. With a `4.5_*` feed the magnitude filter happens
  at the source, so the map can't count what was left out; use an `all_*`
  feed when you want the page to say how many.
* Drop non-earthquakes and events without a magnitude before the map with
  filters on `type` and `magnitude`.
* The feed script already gives the popup's `detail`. The one column the
  analytics step adds is `emphasis` (`Y` for the quakes to flag). Without
  it the map still draws, with no rings; drop `Flag Label` then, or the
  header names a flag nothing sets.
* Wire your own volcano table as the context table with a Schema such as
  `{"context": {"label": "Name", "longitude": "Longitude", "latitude": "Latitude", "detail": "Type"}}`.

## Ideas for the analytics step

* **Quakes near long-dormant volcanoes.** NOAA's list codes 289 volcanoes as
  active since 1964 and 1,320 as not. A shallow quake near one of the 1,320
  may deserve an alert. In this snapshot, 8 shallow M 4.5+ quakes fell within
  25 km of one. But the list's codes can be out of date: Bárðarbunga
  (Iceland), coded 1900-1963, erupted in 2014-15. Such an alert needs a
  current eruption record, such as the Smithsonian's Global Volcanism
  Program.
* **Areas of interest** belong in a fork of this example: the map's areas
  layer draws them and counts the quakes inside.
