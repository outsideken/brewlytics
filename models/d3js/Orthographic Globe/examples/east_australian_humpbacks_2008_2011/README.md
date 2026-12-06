# East Australian humpback whales, 2008–2011

Humpback whales of breeding stock E1, satellite-tagged in four groups from
2008 to 2010: off eastern Australia as they migrated, and in East
Antarctica as they fed. There are 47 whales, one line each, drawn from
one position a day of the authors' modelled track. Open
[Humpback_Whales_2008_2011.html](Humpback_Whales_2008_2011.html) in a
browser.

This is the fourth example, and the first built with
[`positions_to_lines.py`](../../positions_to_lines.py), the workflow's
step from positions to lines. It is also the first whose colours come from
the data, not from places: the prep reads each whale's tagging group from
a `kind` field. Distance can't tell the groups apart, because whales
tagged off Eden heading south reach the same Antarctic waters as those
tagged there.

Whales tagged migrating south, off Eden and off the Sunshine Coast, head
south, and 11 of the 21 reach south of 60°S. Whales tagged migrating
north, off Evans Head, go up the Queensland coast to about 16°S, off
Cooktown. Two whales' modelled tracks cross the 180° meridian, and one
of them is drawn: Humpback 88718 crosses between one day's position and
the next, at about 65°S. Humpback 96403 crosses within its last day, at
about 69°S, but most of that day's positions are still east of 180°, so
its line ends at 179.8°E.

## What the page shows

* **One line per whale**, labelled *Humpback* and its Movebank id, such as
  *Humpback 88741*.
* **Width:** distance travelled, in km, from day to day. It runs from 40 km
  (Humpback 96401, tracked 4 days in East Antarctica) to 7,490 km (Humpback
  88741, tagged off Eden, tracked 154 days).
* **Colour:** where and when the whale was tagged, and what it was doing,
  as the paper names the four groups:

  | group | whales tagged | lines | dashed | reach south of 60°S |
  |---|---|---|---|---|
  | *Eden 2008, migrating south* | 15 | 15 | 5 | 8 |
  | *Evans Head 2009, migrating north* | 14 | 13 | 9 | 0 |
  | *East Antarctica 2010, feeding* | 14 | 13 | 9 | 13 |
  | *Sunshine Coast 2010, migrating south* | 7 | 6 | 1 | 3 |

  Click a chip to hide or show a group.
* **Dashed:** tracked under 30 days, from its first daily position to its
  last (24 whales). The longest track is Humpback 98100's: 287 days, from
  the Sunshine Coast in October 2010 to July 2011.
* **Dots:** the four tagging areas, each at the mean of its whales'
  tagging positions, named with how many whales were tagged there and when.
  They are landmarks and link to no whale (see below).
* **Year slider:** the whales whose tracks had started by each year, 2008
  to 2010.

Each line's detail gives when the whale was tagged, its age class and sex,
and the days its track covers.

## The data

| file | from |
|---|---|
| `source/reference-data.csv` | the reference file of [Australia's east coast humpback whales](https://doi.org/10.5441/001/1.294) on the Movebank Data Repository, as downloaded: one row per tag deployment, 50 whales |
| `source/positions_modelled.csv.gz` | the same package's state-space model positions (13,311 of its 30,388 rows), in the four columns the builder reads |
| `source/cut_snapshot.py` | cuts `positions_modelled.csv.gz` from the downloaded positions file (8 MB) |
| `source/positions_to_lines.json` | how [`positions_to_lines.py`](../../positions_to_lines.py) reads the positions |
| `source/build_data.py` | builds the prep set's two layers: runs `positions_to_lines.py`, then adds each whale's tagging group and detail |
| `movebank_humpbacks_2008_2011_prep/humpbacks_2008_2011.csv` | the lines, with WKT, from `build_data.py` |
| `movebank_humpbacks_2008_2011_prep/tagging_areas.geojson` | the four tagging areas, from `build_data.py` |
| `movebank_humpbacks_2008_2011_prep/movebank_humpbacks_2008_2011_prep.json` | how [`prep_lines.py`](../../prep_lines.py) reads the two layers, with `kind` mapped to the tagging group |
| `movebank_humpbacks_2008_2011_prep/prep_defaults.json` | this prep set's rules (see below) |
| `lines.csv`, `points.csv` | the globe's tables, from `prep_lines.py` |

The package is CC0. Cite it as Andrews-Goff V, Gales N, Childerhouse S,
Laverick S, Polanowski A, Double M. 2023. Data from: Australia's east
coast humpback whales: satellite tag derived movements on breeding
grounds, feeding grounds and along the northern and southern migration.
Movebank Data Repository. https://doi.org/10.5441/001/1.294. The paper
that describes it, with the four tagging groups and the model, is
Andrews-Goff et al. (2023), *Biodiversity Data Journal* 11: e114729,
https://doi.org/10.3897/BDJ.11.e114729 (CC BY 4.0).

`ICOD` is 27 July 2011, the last modelled position.

To rebuild:

```bash
python examples/east_australian_humpbacks_2008_2011/source/cut_snapshot.py positions.csv            # only with the downloaded file
python examples/east_australian_humpbacks_2008_2011/source/build_data.py                            # -> the two layers
python prep_lines.py examples/east_australian_humpbacks_2008_2011/movebank_humpbacks_2008_2011_prep # -> lines.csv, points.csv
python run_local.py examples/east_australian_humpbacks_2008_2011                                    # -> Humpback_Whales_2008_2011.html
```

The tests check that the last three steps reproduce the committed files
exactly.

### How a whale becomes a line

* **The modelled positions only.** The package holds two sets of
  positions: the raw Argos fixes, and the authors' estimates from a
  correlated random walk state-space model (aniMotum's `fit_ssm`), one at
  each observed time, for the 48 tracks with more than five fixes. The
  model removes the worst Argos errors, so its track is the one drawn.
* **One position a day** (`positions_to_lines.py`): the median of the
  day's modelled positions.
* **One line per whale**, from its first day to its last. No whale was
  tracked for a year, so there is no split by year.
* **Three tagged whales have no line.** Humpback 53359 (Sunshine Coast)
  and Humpback 88752 (Evans Head) have two raw fixes each and no modelled
  track. Humpback 96404 (East Antarctica) has a modelled track on one day
  only.
* **The tagging group comes from the tagging date** (`GROUPS` in
  `build_data.py`): October–November 2008 is Eden, June 2009 Evans Head,
  February–March 2010 East Antarctica, October 2010 the Sunshine Coast.
  The builder stops if a deployment fits no group, or more than one.

### Why the tagging areas link to no whale

The prep links a point to the lines that pass within `Near Km` of it, but
here distance can't tell the whales tagged at a place from those that
passed it. Nine whales' daily positions never come within 100 km of where
they were tagged: a day's median is taken after hours of travel. Two of
them stay over 200 km away, and so does the calf, whose track starts two
months after it was tagged. And whales heading north from Evans Head pass
the Sunshine Coast. So this prep set's
[`prep_defaults.json`](movebank_humpbacks_2008_2011_prep/prep_defaults.json)
sets `Near Km` and `Fallback Km` to 0, and the colour key is the way to
pick out a group. It has no corridor rules, because every whale's kind
comes from the data.

## Caveats

* **Distances are from daily positions**, so they leave out the turns
  within a day. They are a guide, not a measure.
* **Tracks end when tags stop.** A short line is a short tag life, not a
  short journey; most tags lasted weeks, not a full migration.
* **A gap in a track is drawn straight.** Days with no position are
  joined by a great circle. Humpback 98100 has no position from 1 December
  2010 to 1 July 2011, 212 days, and that one segment is 1,532 km of its
  6,826 km.
* **The calf, Humpback 98109,** was tagged in East Antarctica on 21
  February 2010, but its modelled track covers only 16 to 27 April 2010.

## What it showed

The fourth dataset needed two new pieces, and both are now in the
workflow, not in this example:

* a step from positions to lines, `positions_to_lines.py`, which the
  storks' builder did by hand;
* a `kind` field in the prep, for groups that the data name but places
  can't tell apart.

It also brought the first tracks across the 180° meridian. A daily median
there would average 179.9° and -179.9° to 0°, so `positions_to_lines.py`
takes a day's longitudes round its first. The median can still fall on
one side, as Humpback 96403's last day does. The globe draws a crossing
between days the short way round, because d3 joins positions by great
circles.
