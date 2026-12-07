# Plan: HMS Beagle, 1831–1836: the ship and Darwin

Status: **planning**. Nothing is built yet. This document records what has
been found and decided so far, and the open questions. Issue #44.

Revision 3 (2026-12-07). Revision 2 took in Cursor's planning review on
PR #45, and revision 3 takes in its re-review. The changes are listed at
the end, under [Revisions](#revisions-what-changed).

## Why

The voyage of the Beagle is usually told in words, and drawn as a single
line round the world. This example tells it **visually**: an interactive
globe the reader can turn and step through.

The globe shows two journeys at once:

* **The ship's.** A slow survey back and forth along the coasts of South
  America, then a quick run round the world.
* **Darwin's.** He was seasick throughout the voyage. His overland
  journeys cross the pampas, go over the Andes and into the Chilean
  interior, leaving the ship's track and rejoining it.

Where the two lines part, the reader sees what words make easy to miss.
The "voyage" was mostly not sailing. Rookmaaker and van Wyhe's itinerary
counts Darwin's 1,740 days in three nearly equal parts:

| Darwin's days | days | share |
|---|---|---|
| at sea | 580 | 33.3% |
| aboard, at anchor | 566 | 32.6% |
| on land | 594 | 34.1% |

They also count his nights: 1,144 on board (65.8%) and 596 on land
(34.2%).

The often-quoted "three years and three months ashore, eighteen months at
sea" folds the harbour days into the shore. It is a later telling, not
Darwin's own sentence. This example uses the three states: **underway, at
anchor, on land.**

Telling the story differently is the main reason for the work. Three
others follow from it:

* **Open data.** As far as we have found, no openly licensed, citable,
  day-by-day dataset of the voyage exists (see [Other digitisations](#other-digitisations)).
* **A documented method.** Turning printed 1830s tables into coordinates
  takes decisions. Recording each one, with its evidence, makes the data
  checkable. It also shows how other historical logs could be handled.
* **More than a track.** FitzRoy recorded the barometer, temperatures and
  compass variation with each position. The extract keeps them, in the
  original units, for later studies of historical weather and magnetism.
  Analysing them is out of scope here.

## The standard: an academic reference

The data and its documentation should be good enough to cite, though they
are unpublished. In practice:

1. **Every row traceable.** Each observation records its source, page,
   table, block and time of day. It also records how it was placed (a
   method code, below). Anyone can follow a point back to the printed page.
2. **A methods document.** How each table is read, how hemispheres are
   decided, how a day becomes one position, how gaps are handled. Each step
   gives its reason, including approaches tried and rejected.
3. **A corrections log.** For each fix: the original value, the corrected
   value, whether the error is the transcription's or the book's, the
   evidence (a scan reference, the neighbouring values, the other source's
   value), and who checked it.
4. **A validation report.** The scan comparisons, agreement between the
   sources, the speed check, the place checks, and coverage by year. Tests
   regenerate it, so it cannot drift from the data.
5. **A data dictionary.** Every column, its units and allowed values.
6. **Sources and limits.** Full citations, and plain statements of what
   the data cannot say.
7. **Citable.** A `CITATION.cff`, a fixed release version, and possibly a
   Zenodo DOI.

## Sources

### For the ship

FitzRoy, R. 1839. *Narrative of the surveying voyages of His Majesty's
Ships Adventure and Beagle … Appendix to Volume II.* London: Henry Colburn.
The book is in the public domain. Darwin Online's double-keyed
[transcription](https://darwin-online.org.uk/converted/published/1839_Voyage_F10.2a/1839_Voyage_F10.2a.html)
(item F10.2a, edited by John van Wyhe) and its page scans are the finding
aid and the check.

| part | pages | what it gives |
|---|---|---|
| Abstract of Meteorological Journal | 1–64 | a row per observation: day, hour, wind, weather, barometer, temperatures, and **either** a latitude and longitude **or** a place name |
| Table of Latitude, Longitude, and Variation of the Compass (with tides); Other Positions | 65–85 | FitzRoy's coordinates for ports and landmarks, to Greenwich (for example Falmouth, Pendennis Castle, 50°08′33″ N 5°02′45″ W) |
| Table of the Variation of the Compass, observed on board (afloat) | 86–88 | date, latitude, longitude and compass variation, often two or three a day |

Page scans: `https://darwin-online.org.uk/converted/scans/1839_voyage_F10.2a(online)/1839_voyage_F10.2a_NNN.jpg`,
where NNN is the page number plus 13 for the appendix's numbered pages.

The handwritten logs are at The National Archives, Kew, and are out of
scope: the ship's log, ADM 53/236; the captain's logs, ADM 51/3054 (4 July
1831 to 31 December 1834) and ADM 51/3055 (1835 to 17 November 1836); and
the master's log, ADM 52/4002.
* ADM 51/3054's catalogue description includes the Beagle from 4 July 1831
  to 31 December 1834. The same piece also holds the 1830 log, so a
  citation must give the date span.
* The other references match the log indexes and Woram's bibliography.
* All four stay marked unchecked until their catalogue pages are opened.

### For Darwin

* **Rookmaaker, K. and van Wyhe, J.** *Darwin's itinerary on the voyage of
  the Beagle* (Rookmaaker 2006–9; corrections by van Wyhe 2020–25).
  [Darwin Online](https://darwin-online.org.uk/converted/Ancillary/Rookmaaker_Beagle_Itinerary_A575.html).
  It is a numbered day-by-day list, from day 1 (28 December 1831) to day
  1,740 (2 October 1836). Each day is marked Sea, Harbour or Land and has
  a place, and most days have coordinates:
  * **Sea days** give FitzRoy's noon position, marked "(FitzRoy)".
  * **Harbour and land days** give the authors' map estimates.

  The Darwin layer is their compilation, and is licensed as theirs (see
  [Licence and permission](#licence-and-permission)).
* **Darwin's Beagle diary.** The manuscript is at Down House (English
  Heritage), and Darwin Online has a transcription. The standard edition,
  R. D. Keynes, *Charles Darwin's Beagle Diary* (Cambridge University
  Press, 1988; 2001), is in copyright. We cite it, and do not quote it.
* **Darwin, C. 1839. *Journal of Researches*** (volume III of FitzRoy's
  *Narrative*). Public domain, but arranged by place, not strictly by date.
* **Chancellor, G. and van Wyhe, J. 2009.** *Charles Darwin's Notebooks
  from the Voyage of the Beagle.* Cambridge University Press. The field
  notebooks, for checking doubtful days.

### Other digitisations

None of these is an openly licensed, citable day-by-day track. They serve
only as cross-checks or are ruled out.

* **Old Weather, [oldweather/Expeditions](https://github.com/oldweather/Expeditions)**
  has this appendix keyed, as
  `voyages/beagle_1831-6/as_digitised/BEAGLE_AND_ADVENTURE_VOYAGES_-_1826-1836.txt`,
  with an IMMA conversion. The repository has no licence, so it is a
  **cross-check only**, never copied in. It also has two known flaws:
  * Its text has `178 44 E` where the book prints no letter, and its
    converter carries the last hemisphere letter forward: the rule this plan
    rejects.
  * Its port list leaves some names unresolved or guessed: San Carlos, Port
    Louis and Santa Cruz.
* **CLIWOC / ICOADS.** CLIWOC runs to 1854, but the UK team digitised no
  British logs after 1830. The Met Office's Beagle register is Wickham's
  third voyage, 1837–1838.
* **Maps drawn from these same sources.** Woram's KML files, the Bradley Lab
  "Darwin's Voyage" map and Christopher Jones's map offer no citable data.
* **Expeditia's export** is ODbL and mixes GBIF specimen records into the
  dates.

## What the data holds (measured 2026-12-06)

These counts come from parsing Darwin Online's HTML in a browser. They are
approximate (±1–2%) until the build script reproduces them.

### Coverage

The ship's journal runs from its first sea day, 27 December 1831, to 2
October 1836. The itinerary runs from 28 December 1831 (its day 1).

**16 November 1835 is missing from both sources.**
* The journal prints a row `16*` with no readings, and a footnote: "Called
  this day Tuesday 17th Nov." That was the date-line adjustment at Tahiti,
  between 15 and 17 November at Matavai Bay.
* The itinerary leaves the date out too: "day not existing (dateline)".

**The two sources are joined on the printed date.** Nothing shifts. 27
December 1831 is a ship-only row, and 16 November 1835 is absent from both.
Counting days instead of matching dates would slide every day after it.

| what the ship's day has | days | share |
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

A ditto mark (`..`) under a place name counts as that place. Positions are
densest on the ocean legs: the Atlantic in 1832, the Pacific in late 1835,
and the run home in 1836. The survey years are mostly place names.

**The gap in the variation table, 1835.** Page 87 prints a note under
the 25 March 1835 row and above 12 September: "Hence to the Galapagos
Islands the variations were all observed on shore." It explains the gap
between March and September. In those months the variations were taken on
land, so no observations afloat were listed.

**The rows after the note are afloat.** The table gives 4°42′ S 84°48′ W
for 12 September and 2°58′ S 85°16′ W for 13 September. The journal's
noons for those days are 5°05′ S 84°31′ W and 3°18′ S 85°49′ W, at sea
about 400 km off Peru. **No row in the table is a shore observation.**

### Accuracy, checked against the page scans

* **Meteorological journal.** Twelve of the 47 pages that hold positions
  were checked against the scans: pages 4, 7, 15, 20, 27, 42, 47, 49, 52,
  54, 57 and 60. Of the 153 positions on them, 152 match.
  * The sample includes page 4, chosen because the speed check had already
    flagged its error, so quote the result as that check, not as a random
    error rate.
  * The book errors on pages 52, 54, 87 and 88 were found from their
    neighbouring values, and then confirmed on the scans.
* **Variation table.** Two whole blocks were checked: page 87's right-hand
  block (52 rows) and page 88's right-hand block (47 rows). That is 99 of
  306 rows (32%), and all 99 values match the scan.
* **Cross-source agreement.** On the 229 dates that both sources have, the
  positions differ by 49 km at the median, and by 88 km or less for 90% of
  dates. The two sources observe at different times of day.
* **Daily runs.** The median run is 180 km a day, and 95% of days are under
  354 km.

Cursor independently re-read the scans of pages 4, 49, 52, 54, 65, 87 and
88.

### Errors and corrections found so far

| date | where | printed | restored | whose error | evidence |
|---|---|---|---|---|---|
| 1832-03-28 | journal p. 4 | transcribed `8·22` | 38°22′ W | **transcription** | scan reads 38·22; variation table 38°30′ |
| 1836-03-30 | journal p. 54 | `9·30` | 97°30′ E | **book** | page headed Long. E.; next rows 97·15, 97·01; Old Weather read the same 9·30 |
| Feb–Mar 1836 | journal p. 52 | header "Long. W." | east | **book** | opens at Hobart Town (147° E); values fall 147→120. Page 54 is already headed Long. E. |
| 1835-10-28 | variation p. 87 | second sight `7 47` / `100 24` | ~110°24′ W | **book** | between 109°09′ and next day's 112°40′; journal 7°18′ S 109°48′ W |
| 1836-05-17 | variation p. 88, 1836 block | `33 18` | 38°18′ E | **book** | between 40°13′ and 36°08′; journal 27°50′ S 37°52′ |
| headers | variation pp. 87–88 | transcribed as page 86's "Lat. North … Long. West … Var. West" (left) and "Lat. South … Long. West … Var. West" (right) | see below | **transcription** | scans |

The variation table's printed headers, block by block (Cursor's reading;
we confirmed page 87's right-hand block and page 88's 1836 block on the
scans):

| block | latitude | longitude | variation |
|---|---|---|---|
| page 87, both blocks | South | West | East |
| page 88, 1835 block | South | West | East |
| page 88, 1836 block | South | East | West |

**Not errors after all.**

* **1835-10-25.** The two rows, `4 32` / `103 56` (variation `6 10`) and
  `3 39` / `102 54` (variation `8 20`), are two observations on one day.
  They are about 150 km apart, which is normal for a same-day pair. The
  journal's noon, 3°04′ S 102°15′ W, sits by the second. Both are kept,
  with their order.
* **The page 88 erratum.** "ERRATUM in page 65, line 4, of figures, for 0
  15 read 2 15" corrects a **tide time**. The fourth place row on page 65
  is St. Michael's (St. Braz Castle), whose high-water cell reads `0 15`.
  It should read 2 h 15 m. It is not a ship position. (Volume I of the
  *Narrative* has its own errata, for the first expedition.)

**Settled: 1835-03-25.**
* On page 87, the variation table's right-hand block reads 1835, Jan. 6,
  Feb. 28, March 1 (`38 18` / `72 30`), then a ditto row for the 25th
  (`35 11` / `71 45`). The month is March: Claude and Cursor both read it
  on the scan.
* The journal that day gives 34°59′ S 78°03′ W. Its run over those days is
  81°41′, 79°53′, **78°03′**, 76°15′, 73°54′, a smooth approach to the
  coast.
* The latitudes agree and the longitudes do not. The variation table's
  71°45′ is the coastal outlier. **It is logged and not used for the
  track.**

## Method (proposed)

1. **Key from the scans.** The book is public domain. The ship table is
   keyed from the page scans, with Darwin Online's transcription and Old
   Weather's text as cross-checks. Every disagreement between them is
   resolved against the scan and logged. (Decided by K, 2026-12-07.)
2. **Keep every observation.** Each row records: date, time, latitude,
   longitude, compass variation, barometer, temperatures, the place text,
   and the source page, table and block. Readings stay in their original
   units. Second and third sights of a day are kept: the 28 October 1835
   misprint is a second sight. One position a day is a later choice, made
   for the line.
3. **Hemispheres from the printed headers and letters.** Year, month and
   hemisphere carry forward from row to row. FitzRoy writes N/S or E/W only
   on a table's first row or where it changes, and the tables before
   September 1832 give none.
4. **Named places fix the sign.** A speed check cannot catch a wrong sign
   next to 180°, the equator or Greenwich. There a wrong sign makes only a
   short day's run, so the track stays smooth.
   * At 180°, 11–12 December 1835 is about one degree (~100 km). Read as
     west, the track runs smoothly to the Bay of Islands at 174° W, while
     the real bay is at 174° E. A "no run over 400 km" test passes it.
   * So each named arrival sets the hemisphere: Bay of Islands, Hobart, the
     Cape, Falmouth. Where a printed header disagrees with the place, the
     place wins. Page 52's "Long. W." at Hobart is the case in point.
   * Pure continuity was tried and rejected: it put New Zealand at 174° W.
   * The speed check stays, because it does catch dropped digits.
5. **Correct by hand, with evidence.** Each fix goes into the corrections
   log, checked against a scan. Tests assert that every flagged run, and
   every place/header disagreement, is explained.
6. **Locate port days** from FitzRoy's own Table of Positions, matching his
   place names. A modern gazetteer is used only where his table has no
   entry, and those positions carry their own method code. Entries such as
   "Off Cape Sta. Maria" are approximate, and are labelled so.
7. **Method codes** for every position:
   * observed afloat (journal);
   * observed afloat (variation table);
   * port, from FitzRoy's table;
   * port, from a modern gazetteer;
   * Darwin, from the itinerary.
8. **Coordinates are as printed, to Greenwich.** Longitudes are chronometer
   values, carried from place to place along FitzRoy's chain of meridian
   distances, and plotted here as if they were WGS84. The uncertainty is
   chronometer error, and the README says so.

## The visualisation

* **One page, two layers,** the ship and Darwin, each able to be hidden.
* **Darwin's line is drawn only on his land days.** On sea days he is on
  the ship, and a second copy of the track would hide his departures from
  it. At anchor he is one point.
* **The line rule.** A solid segment joins only observations on
  consecutive days. A port stay, a stretch of place names, or any longer
  gap breaks the line.
  * A dashed join, using the template's existing `dashed` flag, is only
    for a short ocean gap: both ends are positions and the ship was
    underway.
  * The longest gap that may be dashed is set from the histogram of gaps,
    once the table is keyed.
  * A great circle drawn across a survey season would cross the land and
    hide the back-and-forth.
* **Pop-ups** give the date, the place and the method code, with a link to
  Darwin Online's diary for that day.
* **A day slider** would be a new control: two markers, and the track
  drawn up to the chosen date. The year slider today shows lines that had
  started by a year, which is different. The day slider goes in its own PR,
  off unless an example asks for it. The data work does not wait for it.
* **Opening view:** the South Atlantic and South America, a side of the
  globe no example faces yet.

## Licence and permission

* **The repository is CC0.** A data file under any other licence needs its
  own `LICENSE` file beside it.
* **The ship table:** CC0. It is keyed from the public-domain book, citing
  FitzRoy (1839), with Darwin Online cited as the finding aid. K decided
  (2026-12-07) to key it from the scans rather than extract Darwin
  Online's transcription. Its
  [permissions page](https://darwin-online.org.uk/reproductions.html) asks
  for written permission to reproduce its transcriptions in another
  publication, and this way no transcription is reproduced.
* **The Darwin table** is Rookmaaker and van Wyhe's work: the Sea, Harbour
  and Land classes, and the coordinates of the harbour and land days. We
  ask them to license it.
  * CC0 is a fair request.
  * CC BY 4.0 is a likely grant, and workable: that file then carries the
    attribution.
  * A share-alike grant would have to stay in its own file, so it does not
    bind the ship table.
  * **The Darwin file is held until they answer.**
* **The letter** also passes on the transcription slips, named block by
  block: 28 March 1832, and the variation-table headers.

## Decisions so far

| date | decision |
|---|---|
| 2026-12-06 | The main reason is to tell Darwin's story differently, and the visualisation is how: the ship and Darwin side by side. |
| 2026-12-06 | Documentation to an academic-reference standard. |
| 2026-12-06 | Data open to all. The licence for Darwin's layer is chosen with its authors. |
| 2026-12-06 | The ship's source is FitzRoy's 1839 appendix (journal and variation table). CLIWOC is ruled out. |
| 2026-12-07 | Hemispheres come from the printed headers and letters. Named places override them, and the speed check only flags. |
| 2026-12-07 | Every observation is kept, with its time and original readings. One position a day is chosen later, for the line. |
| 2026-12-07 | Darwin's three states (underway, at anchor, on land) replace "most of the voyage on land". |
| 2026-12-07 | One page, two layers. Darwin's line is drawn on his land days only. The day slider gets its own PR. |
| 2026-12-07 | Old Weather's text is a cross-check only (it has no licence). |
| 2026-12-07 | Join the ship and the itinerary on the printed date. 16 November 1835 is absent from both. |
| 2026-12-07 | Solid line only between consecutive days. Ports, place names and longer gaps break it; dashed only for short ocean gaps. |
| 2026-12-07 | The ship table is keyed from the public-domain scans (CC0). Darwin Online's transcription and Old Weather's text are cross-checks. The letter asks only for the itinerary's licence. |

## Open questions

1. **Darwin's land days.** Map them from the itinerary's coordinates,
   checked against the diary on Darwin Online.
2. **The longest gap that may be dashed.** Set it from the gap histogram
   once the table is keyed. The line rule itself is decided.
3. **The National Archives references.** Confirm all four on their
   catalogue pages before citing them.

## Phases (proposed)

1. Plan agreed (this PR). Letter to Darwin Online sent.
2. Ship table, keyed from the scans: keying and checking scripts,
   corrections log, validation tests and report, snapshot data. This needs
   no permission, so it can start once the plan is agreed.
3. Darwin table from the itinerary, once its licence is settled.
4. Visualisation: two layers, and the line breaks. The day slider gets its
   own PR.
5. Documentation pass: methods, data dictionary, citation, licences, and
   possibly a Zenodo DOI.

## Revisions: what changed

### Revision 3

From Cursor's re-review of revision 2:

* **The date join.** 16 November 1835 is missing from the journal (`16*`,
  "Called this day Tuesday 17th Nov.") as well as from the itinerary. So
  the join on the printed date shifts nothing. Revision 2's "off by one
  again after that November" was wrong.
* **25 March 1835.** Settled as March on the scan. The variation
  longitude is logged and not used.
* **The shore note.** Cursor proposed limiting shore observations to 12
  and 13 September 1835. We checked the journal, and those rows are at sea:
  5°05′ S 84°31′ W and 3°18′ S 85°49′ W, against the table's 4°42′ S 84°48′
  W and 2°58′ S 85°16′ W. The note explains the gap from March to
  September. So **no row is a shore observation**, and the "observed on
  shore" method code is dropped.
* **The line rule.** Added, which settles the question of line breaks.
  The dashed threshold waits for the gap histogram.
* **ADM 51/3054.** It also holds the 1830 log, so a citation gives the
  date span.

### Revision 2

From Cursor's planning review of revision 1 (commit e022a1b):

* **Darwin's time.** Now taken from the itinerary: 580 days at sea, 566 at
  anchor, 594 on land. The old "most of the voyage on land" was wrong.
* **25 October 1835.** Reclassified as two valid sights, not a book error.
* **Variation-table headers.** Corrected block by block. Page 88's 1836
  block is Long. East, Var. West.
* **25 March 1835.** The journal's 78°03′ is the continuous value. The
  variation row's 71°45′ is not used.
* **The page 88 erratum.** Located: it is a tide time at St. Michael's,
  not a position.
* **The variation table's 1835 shore observations.** Noted, and given
  their own method code. (Revision 3 found there are none.)
* **The hemisphere rule.** Named places now fix the sign. The speed check
  alone misses a wrong sign at 180°.
* **Sources.** Old Weather's digitisation added as a cross-check. The TNA
  log references added. The other maps and Expeditia ruled out.
* **The two calendars.** The itinerary's day count versus civil dates.
* **Licence.** The ship table can be CC0, keyed from the scans. The Darwin
  table is licensed by its authors and held until they answer. The repo is
  CC0.
* **Visualisation.** Line breaks and dashed joins; Darwin drawn only on
  land days; the day slider in its own PR.
* **Coordinates.** Greenwich, chronometer error.
