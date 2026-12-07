# Plan: HMS Beagle, 1831–1836: the ship and Darwin

Status: **planning**. Nothing is built yet. This document records what has
been found and decided so far, and the open questions. Issue #44.

## Why

The voyage of the Beagle is usually told in words, and drawn as a single
line round the world. This example tells it **visually**: an interactive
globe the reader can turn and step through day by day.

The globe shows two journeys at once:

* **The ship's.** A slow survey back and forth along the coasts of South
  America, then a quick run round the world.
* **Darwin's.** He was seasick throughout the voyage. His overland
  journeys cross the pampas, go over the Andes and into the Chilean
  interior, leaving the ship's track and rejoining it.

A day slider shows where each was on any date. Where the two lines part,
the reader sees what words make easy to miss: Darwin spent most of the
voyage on land, while the Beagle surveyed the coast.

That is the main reason for the work. Three others follow from it:

* **Open data.** As far as we have found, no openly licensed, day-by-day
  dataset of the voyage exists (see [Sources ruled out](#sources-ruled-out)).
* **A documented method.** Turning printed 1830s tables into coordinates
  takes decisions. Recording each one, with its evidence, makes the data
  checkable, and shows how other historical logs could be handled.
* **More than a track.** FitzRoy recorded the barometer, temperatures and
  compass variation with each position. A clean, dated, located table could
  serve studies of historical weather and magnetism later. That is out of
  scope here.

## The standard: an academic reference

The data and its documentation should be good enough to cite, though they
are unpublished. In practice:

1. **Every row traceable.** Each position records its source, page, table,
   and time of day. It also records how it was placed: observed at sea, a
   port from FitzRoy's own table, or estimated from the itinerary. Anyone
   can follow a point back to the printed page.
2. **A methods document.** How each table is read, how hemispheres are
   decided, how a day becomes one position, how gaps are handled. Each step
   gives its reason, including approaches tried and rejected.
3. **A corrections log.** For each fix: the original value, the corrected
   value, whether the error is the transcription's or the book's, the
   evidence (a scan reference, the other source's value), and who checked
   it.
4. **A validation report.** The scan comparisons, agreement between the
   sources, the speed check, and coverage by year. Tests regenerate it, so
   it cannot drift from the data.
5. **A data dictionary.** Every column, its units and allowed values.
6. **Sources and limits.** Full citations, and plain statements of what
   the data cannot say.
7. **Citable.** A `CITATION.cff`, a fixed release version, and possibly a
   Zenodo DOI.

## Sources

### For the ship

FitzRoy, R. 1839. *Narrative of the surveying voyages of His Majesty's
Ships Adventure and Beagle … Appendix to Volume II.* London: Henry Colburn.
The book is in the public domain. We use the double-keyed transcription on
[Darwin Online](https://darwin-online.org.uk/converted/published/1839_Voyage_F10.2a/1839_Voyage_F10.2a.html)
(item F10.2a), edited by John van Wyhe.

| part | pages | what it gives |
|---|---|---|
| Abstract of Meteorological Journal | 1–64 | a row per observation: day, hour, wind, weather, barometer, temperatures, and **either** a latitude and longitude **or** a place name |
| Table of the Variation of the Compass, observed on board (afloat) | 86–88 | date, latitude, longitude and compass variation, often two or three a day |
| Table of Positions; Other Positions | 65–85 | FitzRoy's coordinates for ports and landmarks, to locate the days in port |

Page scans: `https://darwin-online.org.uk/converted/scans/1839_voyage_F10.2a(online)/1839_voyage_F10.2a_NNN.jpg`,
where NNN is the page number plus 13 for the appendix's numbered pages.

The original log is at The National Archives, Kew, ADM 53/236. It is
handwritten and not transcribed.

### For Darwin

* **Rookmaaker, K. and van Wyhe, J.** *Darwin's itinerary on the voyage of
  the Beagle.* [Darwin Online](https://darwin-online.org.uk/converted/Ancillary/Rookmaaker_Beagle_Itinerary_A575.html).
  A numbered day-by-day list, day 1 (28 December 1831) to day 1,740
  (2 October 1836), giving Darwin's location each day by place name. This
  is the main source for his layer. It is Darwin Online's own work.
* **Darwin's Beagle diary.** The manuscript is at Down House (English
  Heritage). The standard edition is R. D. Keynes, *Charles Darwin's Beagle
  Diary* (Cambridge University Press, 1988; 2001), which is in copyright. We
  would cite its dates and places, not reproduce its text.
* **Darwin, C. 1839. *Journal of Researches*** (volume III of FitzRoy's
  *Narrative*). Public domain, but arranged by place, not strictly by date.
* **Chancellor, G. and van Wyhe, J. 2009.** *Charles Darwin's Notebooks
  from the Voyage of the Beagle.* Cambridge University Press. The field
  notebooks, for checking doubtful days.

### Sources ruled out

* **CLIWOC / ICOADS.** CLIWOC digitised British logbooks only up to 1830,
  so the second voyage is not in it.
* **Bradley Lab, "Darwin's Voyage"** (<https://www.bradleylab.org/darwin>).
  It maps 1,740 days from the same appendix and itinerary, but offers no
  data download and states no licence. It is useful only as an independent
  visual check.

## What the data holds (measured 2026-12-06)

These counts come from parsing Darwin Online's HTML in a browser. They are
approximate (±1–2%) until the build script reproduces them.

### Coverage of the ~1,740 voyage days

| what the day has | days | share |
|---|---|---|
| an observed latitude and longitude | ~535 | 31% |
| – from the meteorological journal | ~469 | |
| – from the variation table only | 66 | |
| a place name but no position | ~1,085 | 62% |
| a journal row with neither | ~114 | 7% |
| no journal row at all | ~8 | <1% |

| year | days | position | place named | neither |
|---|---|---|---|---|
| 1831 | 5 | 3 | 1 | 1 |
| 1832 | 366 | 131 | 219 | 16 |
| 1833 | 365 | 70 | 249 | 46 |
| 1834 | 365 | 75 | 259 | 31 |
| 1835 | 365 | 92 | 249 | 24 |
| 1836 | 276 | 164 | 108 | 4 |

Notes:

* The year rows cover 27 December 1831 to 2 October 1836.
* A ditto mark (`..`) under a place name counts as that place.
* Positions are densest on the ocean legs: the Atlantic in 1832, the
  Pacific in late 1835, and the run home in 1836. The survey years, 1833
  and 1834, are mostly place names.

### Accuracy, checked against the page scans

**Meteorological journal.** We sampled 12 of the 47 pages that hold
positions (26%): pages 4, 7, 15, 20, 27, 42, 47, 49, 52, 54, 57 and 60.
Of the 153 positions on them, 152 match the scan.

**Variation table.** We checked two whole blocks: page 87's right-hand
block (52 rows) and page 88's right-hand block (47 rows). That is 99 of
306 rows (32%), and all 99 values match the scan.

**Cross-source agreement.** On the 229 dates that have both sources,
positions differ by a median of 49 km, and 90% differ by 88 km or less.
The two sources observe at different times of day.

**Daily runs.** The median day's run is 180 km, and 95% of days run less
than 354 km. Runs over 400 km a day are flagged.

### Errors found so far

| date | where | printed | correct | whose error | evidence |
|---|---|---|---|---|---|
| 1832-03-28 | journal p. 4 | transcribed `8·22` | 38°22′ W | **transcription** | scan p. 4 reads 38·22; variation table gives 38°30′ |
| 1836-03-30 | journal p. 54 | 9°30′ | 97°30′ E (probably) | **book** | scan agrees with transcription; neighbours 97°31′, 97°15′ |
| Feb–Mar 1836 | journal p. 52 | header "Long. W." | east | **book** | the ship sails west from Hobart (147° E); values fall 147→120 |
| 1835-10-28 | variation p. 87 | 100°24′ | ~110°24′ W (probably) | **book** | between 109°09′ and 112°40′ the same day and the next |
| 1835-10-25 | variation p. 87 | two rows, 4°32′ S 103°56′ W and 3°39′ S 102°54′ W | one is wrong | **book** | about 150 km apart on the same day; journal gives 3°04′ S 102°15′ W |
| 1836-05-17 | variation p. 88 | 33°18′ | ~38°18′ E (probably) | **book** | between 40°13′ and 36°08′; journal gives 37°52′ |
| pp. 87–88 headers | variation | transcribed "Lat. North … Var. West" | "Lat. South … Var. East" | **transcription** | scans of pp. 87–88 |

Open:

* **1835-03-25.** The journal gives 78°03′ W and the variation table
  71°45′ W, off Valparaíso. 71°45′ looks right, but the journal's scan is
  not yet checked.
* **Errata.** Page 88 prints "for 0 15 read 2 15". The volume's full errata
  list has not been found yet.

## Method (proposed)

1. **Extract** the tables from Darwin Online's HTML by cell. The variation
   table is parsed by column position, because a word like `SOUTH.`
   applies to the column it sits in.
2. **Carry state forward.** Year, month, and hemisphere carry from row to
   row. FitzRoy writes N/S or E/W only on a table's first row or where it
   changes, and the tables before September 1832 give none.
3. **Do not infer hemispheres from continuity alone.** Choosing the sign
   that minimises the day's run failed at 180°: on 11–12 December 1835 the
   longitude goes from 179°52′ to 178°44′ with no "E", and continuity kept
   the ship west, putting New Zealand at 174° W. Take the hemisphere from
   the printed headers and letters, and use continuity only to *flag*
   problems.
4. **Correct by hand, with evidence.** Each fix goes into a corrections
   file checked against a scan. Tests assert that no unexplained run over
   400 km a day remains.
5. **Locate port days** from FitzRoy's own Table of Positions, matching his
   place names. Places like "Off Cape Sta. Maria" are approximate, and are
   labelled so.
6. **Keep every observation** (time, source, page). One position a day
   comes from `positions_to_lines.py`, as for the humpbacks.
7. **Lines:** one per voyage year for the ship, and one per overland
   journey for Darwin. Gaps are drawn straight, as great circles, and the
   README says where.
8. **Limits, stated plainly.** Longitudes are 1830s chronometer values on
   FitzRoy's own meridian chain. The survey years are thin. The Galápagos
   weeks have place names only (the log records bearings there, not
   positions).

## The visualisation (to design)

* Two layers, the ship and Darwin, in two clearly different styles.
* A day slider (the globe has a year slider today), so the reader can see
  both on one date.
* Pop-ups with the date, the place, and a citation to the diary entry for
  that day.
* Opening view: the South Atlantic and South America, a side of the globe
  no example faces yet.

## Licence and permission

* FitzRoy's 1839 book is public domain, and positions are facts. But we
  extract from Darwin Online's transcription, and its
  [permissions page](https://darwin-online.org.uk/reproductions.html) asks
  for written permission from the Director to reproduce its transcriptions
  in another publication.
* K is writing to John van Wyhe to ask:
  * permission to republish the extracted dates, coordinates and place
    names (not the transcription's text);
  * permission to use the itinerary for Darwin's layer;
  * his preferred licence. We lean to **CC0** with a requested citation of
    FitzRoy (1839) and Darwin Online. **CC BY 4.0** is the alternative if
    he wants attribution required. Share-alike licences are avoided,
    because they limit combining the data with other datasets.
* The email also passes on the two transcription slips we found.
* **No data is committed until permission is given.**

## Decisions so far

| date | decision |
|---|---|
| 2026-12-06 | The main reason is to tell Darwin's story differently, and the visualisation is how: ship and Darwin side by side. |
| 2026-12-06 | Documentation to an academic-reference standard. |
| 2026-12-06 | Data open to all; licence chosen with Darwin Online's preference. |
| 2026-12-06 | Source for the ship: FitzRoy's 1839 appendix (journal and variation table) via Darwin Online; CLIWOC ruled out. |
| 2026-12-06 | Hemispheres from printed headers and letters, not continuity; continuity only flags. |
| 2026-12-06 | Ask permission before building. |

## Open questions

1. **Darwin's land and sea time.** The figure usually quoted is a little
   over three years ashore and about eighteen months at sea. It needs a
   primary source before the README uses it.
2. **How to locate place names.** FitzRoy's Table of Positions covers the
   main ports. Is a modern gazetteer acceptable for the rest, and how
   should its positions be labelled?
3. **Itinerary format.** The itinerary is one HTML page of place names. How
   cleanly does it parse, and how should days "between" places be drawn?
4. **Day slider.** It is a change to the globe template, used by every
   example. Should it be a separate PR before this example?
5. **One example or two?** The ship and Darwin could be one page with two
   layers, or two linked pages.
6. **Errata.** Where is the volume's errata list?
7. **The 1835-03-25 disagreement.** Check the journal's scan.

## Phases (proposed)

1. Plan agreed (this PR), and the permission email sent.
2. Ship track: extraction script, corrections file, validation tests and
   report, snapshot data.
3. Darwin layer from the itinerary.
4. Visualisation: two layers, day slider, pop-ups.
5. Documentation pass: methods, data dictionary, citation, licence;
   possibly a Zenodo DOI.
