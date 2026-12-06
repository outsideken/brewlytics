# White stork migration, 1991–2017

Wild white storks from the Max Planck Institute's long-term satellite
tracking: 142 migration years of 88 storks, each drawn from one position a
day, with the six bottlenecks where storks cross into Africa. Open
[White_Storks_1991_2017.html](White_Storks_1991_2017.html) in a browser.

This is the third example. Like the 2025 cyclones, it is drawn by the same
two scripts, unchanged, from a prep set and a `params.json`. A builder,
[`source/build_data.py`](source/build_data.py), turns the tracking fixes
into one line per stork per year first.

Two flyways show at once. Storks from eastern Germany, Poland and Russia go
east of the Mediterranean, over the Bosporus and down the Levant, many as
far as South Africa. Storks from Switzerland and Belgium go west, over
Gibraltar. No stork-year here crossed at both.

## What the page shows

* **One line per stork per migration year**, July to June, labelled with
  the stork's nickname and the years, such as *Prinzesschen, 2004–2005*.
  A stork without a nickname is *Stork* and its Movebank id. Prinzesschen,
  tracked from 1994 to 2006, has 9 years here.
* **Width:** distance flown that year, in km, from day to day. It runs from
  1,005 km to 27,408 km (Prinzesschen, 2004–2005: Germany to South Africa
  and back).
* **Colour:** the flyway, from the bottlenecks the stork passed within
  100 km of. *East, by the Bosporus and the Levant* (86); *West, by
  Gibraltar* (8); *Neither* (48). Click a chip to hide or show one.
* **Dashed:** a part year, tracked on fewer than 183 days, because the tag
  was fitted or stopped partway through or the stork died (77).
* **Dots:** the bottlenecks, sized by the stork-years that passed them.
  Pointing at one lights up its storks; pointing at a stork lights up its
  bottlenecks.
* **Year slider:** the stork-years that had started by each year, 1993 to
  2015.

*Neither* (48) is mostly two groups. The 14 stork-years of storks tagged
in South Africa never cross the Mediterranean; 12 of them are part years.
Of the other 34, 25 are part years: the tag stopped, or the year was
spent in Africa or Europe, before the stork reached a bottleneck. The 9
full years left:

* six wintered in Spain and never crossed: Donna (Belgium) three years,
  Jonas two, and one other German stork;
* Annamarie (2007–2008) and Sophia (2001–2002) went east into Africa, but
  no daily position fell within 100 km of a bottleneck;
* one juvenile from Saxony-Anhalt crossed Türkiye between the Bosporus
  and the Belen Pass, more than 100 km from either, and went on to Oman
  and Yemen.

So *Neither* means that no position came near a bottleneck, not that the
stork stayed in Europe.

## The data

| file | from |
|---|---|
| `source/reference-data.csv` | the reference file of [MPIAB Argos white stork tracking (1991-2017)](https://doi.org/10.5441/001/1.k29d81dh) on the Movebank Data Repository, as downloaded: one row per tag deployment, 214 deployments on 209 storks |
| `source/positions_visible.csv.gz` | the same package's Argos (222,661) and GPS (79,264) positions, less the ones Movebank flags as outliers: 181,017, in the six columns the builder reads |
| `source/cut_snapshot.py` | cuts `positions_visible.csv.gz` from the two downloaded position files, which are too large to commit (51 MB and 12 MB) |
| `source/build_data.py` | builds the prep set's two layers from the snapshot |
| `movebank_storks_1991_2017_prep/storks_1991_2017.geojson` | one LineString per stork per migration year, from `build_data.py` |
| `movebank_storks_1991_2017_prep/bottlenecks.geojson` | the six bottlenecks, from `build_data.py` |
| `movebank_storks_1991_2017_prep/movebank_storks_1991_2017_prep.json` | how [`prep_lines.py`](../../prep_lines.py) reads the two layers |
| `movebank_storks_1991_2017_prep/prep_defaults.json` | this prep set's rules: distances, regions and flyways (see below) |
| `lines.csv`, `points.csv` | the globe's tables, from `prep_lines.py` |

The package is CC0. Cite it as Berthold P, Kaatz C, Kaatz M, Querner U,
van den Bossche W, Chernetsov N, Fiedler W, Wikelski M. 2022. Data from:
Study "MPIAB Argos white stork tracking (1991-2017)". Movebank Data
Repository. https://doi.org/10.5441/001/1.k29d81dh. The study is
described in Berthold et al. (2002, 2004), *Journal of Ornithology*. The
bottlenecks' coordinates are Wikipedia's, one page each (in
`build_data.py`).

`ICOD` is 21 January 2017, the last position in the data. The package was
published on 26 December 2022.

To rebuild:

```bash
python examples/white_storks_1991_2017/source/cut_snapshot.py argos.csv gps.csv          # only with the downloaded files
python examples/white_storks_1991_2017/source/build_data.py                              # -> the two layers
python prep_lines.py examples/white_storks_1991_2017/movebank_storks_1991_2017_prep      # -> lines.csv, points.csv
python run_local.py examples/white_storks_1991_2017                                      # -> White_Storks_1991_2017.html
```

The tests check that the last three steps reproduce the committed files
exactly. Cutting the snapshot twice gives the same bytes.

### How the builder makes a stork-year

* **Wild storks only.** The reference data's `manipulation-type` marks 81
  deployments that are not plain wild birds, and they are left out: 33
  given hormone treatments (all those tagged in Spain), 36 raised or kept
  in a care centre, and 12 in a translocation experiment. That leaves 133
  deployments on 128 storks.
* **Outliers are left out**: the positions Movebank does not show
  (`visible` false), mostly poor Argos fixes.
* **One position a day**: the median of the day's fixes, from GPS when the
  day has any, else Argos. An Argos fix can be kilometres out; the median
  steadies it, and one a day keeps the page small.
* **Migration years run July to June**, so one autumn and the next spring
  are one line.
* **A year is kept when the stork flew at least 1,000 km in it** (`MIN_KM`),
  so it migrated. 142 of 217 stork-years qualify.
* **Labels are unique**: a nickname is used alone only when one stork has
  it. Several of Prinzesschen's young are *Prinzesschenjunges* (her young),
  so they get their id too.
* **Tagging sites** are shown without their ringing station, and five are
  fixed (`SITE_FIXES`): *M??cka* and *M_ckern* lost their umlauts (Mücka,
  Möckern); *Polen* is German for Poland; *Israel, Israel* is Israel; and
  *Sachsen-Anhalt* is a state (Saxony-Anhalt).

Each line's detail gives when, at what age and where the stork was tagged,
the days tracked and by which sensor, and the date it died if that was
the year. When two tags tracked a stork in one year, the detail names
the tag behind most of its days.

### Bottlenecks and flyways

This prep set has its own
[`prep_defaults.json`](movebank_storks_1991_2017_prep/prep_defaults.json):

* **Near Km and Fallback Km are both 100**: a stork-year is linked to a
  bottleneck when a daily position is within 100 km of it.
* **Regions** are the two sides of the Mediterranean: *West* is the Strait
  of Gibraltar (filed under Spain, ESP); *East* is the Bosporus and the
  Belen Pass (Türkiye), the Hula Valley and Eilat (Israel), and Suez
  (Egypt).
* **Kinds**: *Both* if a stork-year passed both sides; else *West, by
  Gibraltar*; else *East, by the Bosporus and the Levant*; else *Neither*.

No prep code changed. The flyway comes from the corridor rules, the same
way the cables' corridors and the cyclones' regions did.

## Caveats

* **Distances are from daily positions**, so they leave out the turns
  within a day and add some Argos noise. They are a guide, not a measure.
* **Most tags were satellite (Argos)**: 24 stork-years have GPS, all from
  2008 on.
* **One stork, many years.** Prinzesschen alone is 9 of the 86 eastern
  stork-years. Counts are of stork-years, not storks.
* **Some storks were tagged more than once**, Prinzesschen five times.
  Their years are joined by stork, whatever the tag; the detail names the
  tag behind most of the year's days.
* **Two tagging sites are uncertain in the source**, *Poland?* and
  *Germany or Belgium?*, and are shown as written.

## What it showed

The third dataset showed that the linear width key's steps were uneven:
7,000 km, 10,000 km and the largest. One-significant-figure rounding gave
those steps. A linear key now steps evenly, as d3's ticks do: 10,000 and
20,000 km here, and 50, 100 and 150 kt for the cyclones.
