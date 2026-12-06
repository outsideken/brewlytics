# Tropical cyclones, 2025 season

Every tropical cyclone of the 2025 season worldwide, from IBTrACS: 114
storms, and the 439 towns and cities that came within 100 km of one.
Open [Tropical_Cyclones_2025.html](Tropical_Cyclones_2025.html) in a
browser.

This example shows that the globe and its prep are not about cables. The
same two scripts, unchanged, draw it: it needed only a prep set and a
`params.json`. A small builder, [`source/build_data.py`](source/build_data.py),
turns the IBTrACS rows into one track per storm first, because the source
has one row per position rather than one line per storm.

**Most tracks are provisional.** IBTrACS was last updated on 3 December
2026, which is the `ICOD`. 68 of the 114 tracks are still provisional:
the agencies have not yet issued their reviewed best tracks, so peaks and
positions may change.

## What the page shows

* **Width:** peak wind, the 1-minute sustained wind in knots
  (`USA_WIND`), on a linear scale from 25 kt to 165 kt (Melissa). The 13
  storms with no 1-minute wind are drawn at mid width and faint (see
  [Caveats](#caveats)).
* **Colour:** the region the storm passed within 100 km of. Click a
  region's chip to hide or show it. *At sea* (48 storms) means no 1:10m
  Natural Earth town lies within 100 km of the track, not that the storm
  never touched land: a small island without a listed town counts as sea.
* **Dashed:** the 50 storms that never reached 64 kt, the wind at which a
  storm is a hurricane, a typhoon or a severe cyclone. 51 did.
* **Dots:** the towns within 100 km of a track, faint until pointed at,
  sized by the number of storms that passed them. Pointing at a town
  lights up its storms; pointing at a storm lights up its towns. The most
  visited are Beihai, Vigan and Zhanjiang, 5 storms each.
* **No year slider:** the lines have no `time`, so the slider stays hidden.
  The whole season is one moment on this map.

Each storm's tooltip gives the basin it formed in, its dates, its peak and
Saffir–Simpson category, the countries it passed near, and a link to its
IBTrACS page.

## The data

| file | from |
|---|---|
| `source/ibtracs_2025.csv.gz` | every row of season 2025 in [IBTrACS](https://www.ncei.noaa.gov/products/international-best-track-archive) v04r01, `ibtracs.last3years.list.v04r01.csv`, as updated 3 December 2026: all columns and both header rows, 6,426 positions |
| `source/ne_10m_populated_places_simple.geojson.gz` | [Natural Earth](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/) 1:10m populated places, 7,342 places |
| `source/build_data.py` | builds the prep set's two layers from those snapshots |
| `ibtracs_2025_prep/ibtracs_tracks_2025.geojson` | one LineString per storm, from `build_data.py` |
| `ibtracs_2025_prep/ne_places.geojson` | the places within 100 km of a 2025 position, from `build_data.py` |
| `ibtracs_2025_prep/ibtracs_2025_prep.json` | how [`prep_lines.py`](../../prep_lines.py) reads the two layers: their files and field names |
| `ibtracs_2025_prep/prep_defaults.json` | this prep set's own rules: distances, regions and kinds (see below) |
| `lines.csv`, `points.csv` | the globe's tables, from `prep_lines.py` |

IBTrACS is from NOAA's National Centers for Environmental Information.
Cite it as Knapp, K. R., M. C. Kruk, D. H. Levinson, H. J. Diamond and
C. J. Neumann (2010): The International Best Track Archive for Climate
Stewardship (IBTrACS): unifying tropical cyclone best track data.
*Bulletin of the American Meteorological Society*, 91, 363–376. Natural
Earth is in the public domain.

To rebuild:

```bash
python examples/tropical_cyclones_2025/source/build_data.py                    # -> the two layers in ibtracs_2025_prep/
python prep_lines.py examples/tropical_cyclones_2025/ibtracs_2025_prep        # -> lines.csv, points.csv
python run_local.py examples/tropical_cyclones_2025                            # -> Tropical_Cyclones_2025.html
```

The tests check that each step reproduces the committed files exactly.

### How the builder makes a storm

* **One track per storm**, its positions in time order. Spur rows
  (`TRACK_TYPE` ending `_spur`) are left out: they are alternative
  positions, not the storm's track.
* **Records are joined.** IBTrACS split Rae and Iona into two records
  each, at a hand-over between agencies. A named record that starts within
  12 hours of a same-named one in the same basin ending continues it, so each is one storm.
  Their tooltips say "joined from 2 IBTrACS records".
* **Longitudes run from −180 to 180.** IBTrACS gives some from 0 to 360.
* **Labels are unique**, since the prep joins rows by label: the storm's
  name; the name and basin when two basins used the same name; and for the
  25 unnamed storms, *Unnamed*, the basin and the day it formed.
* **Southern seasons are named for the year they end**, so season 2025
  runs from September 2024 to December 2025.
* **Places** keep only the fields the prep reads. Natural Earth's codes
  that are not ISO 3166-1 alpha-3 are mapped (`CODES`: Somaliland is
  Somalia, Kosovo is XKX), and country names are the current common
  English ones (`NAMES`), as in the cables example.

### Regions and kinds

This prep set has its own [`prep_defaults.json`](ibtracs_2025_prep/prep_defaults.json):

* **Near Km and Fallback Km are both 100**: a storm is linked to a town
  when its track passes within 100 km.
* **Regions** follow storm basins rather than continents: Americas, East
  Asia, Southeast Asia, South Asia & Arabia, Africa & Indian Ocean,
  Australia & Pacific, Europe. Region rules place Russia's Far East in
  East Asia, Hawaii in Australia & Pacific, Réunion and Mayotte in Africa
  & Indian Ocean, and the French Caribbean and Guiana in the Americas.
* **Kinds** are taken in that order: a storm is the first region in the
  list that it passed near. Melissa (Jamaica, Cuba) is Americas; a storm
  that passed the Philippines and then China is Southeast Asia. Gabrielle,
  which reached Portugal and Spain, is the only Europe storm.

## Caveats

* **Peak wind is the 1-minute wind.** IBTrACS's `USA_WIND` is the
  1-minute sustained wind from the US agencies (NHC, CPHC, JTWC). Other
  agencies use 10-minute winds, which run lower, so a storm's peak here
  may differ from the one its own agency reports.
* **13 storms have no peak.** 10 North Indian, 2 South Indian and 1
  Western Pacific storm have no `USA_WIND`. All but one (Kanto) are
  unnamed, most of them depressions that lasted a day or two. They are drawn at mid width and faint, and are not
  dashed, since their peak is unknown.
* **Track time is not used.** Each storm is drawn whole. A season slider
  or month colouring would need `time` per storm; the dates are in the
  tooltip.

## What it showed

The second dataset found two bugs in the globe, both now fixed and tested:

* **The year slider showed with no `time`.** Its `display` rule overrode
  the `hidden` attribute. The page now has
  `[hidden] { display: none !important; }`.
* **The width key went past the data.** It rounded its values to one
  significant figure, so a largest storm of 165 kt showed as 200 kt. The
  cables example's log scale had hidden this. The key now stays within
  the data. Since the stork example, a linear key steps evenly: 50, 100
  and 150 kt.
