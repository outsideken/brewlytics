# Submarine internet cables, as of 2018

The world's submarine internet cables and their landing stations as Greg's
Cable Map recorded them in April 2018: 265 cable systems and 701 landing
stations. Open [Submarine_Cables_2018.html](Submarine_Cables_2018.html) in
a browser.

**This is a 2018 snapshot.** Cables built since are not shown, and those
marked "not yet live in 2018" may since have been built, changed or
cancelled. The page says so under its title, and `ICOD` is 28 April 2018,
the date the snapshot was published.

**The station layer needed heavy cleaning.** Of the 737 published
landing stations, 261 (35%) had a wrong, misspelt, out-of-date or blank
country or name, or were removed: 173 country fixes, 107 name fixes and 2
removals. The prep then drops 34 more that repeat another station's
coordinates, leaving 701. Every station also gained an ISO 3166 country
code. One fix changed the map: Cape Verde's station was filed under a
beach name, which made GLO1 and WACS count as Transatlantic rather than
Africa. Every change is in [`station_corrections.csv`](station_corrections.csv),
with the reason for it, and the published layer is kept alongside; see
[Corrections](#corrections). The cable layer is as published.

## What the page shows

* **Width:** design capacity in Gbps, on a log scale. It runs from 0.56
  Gbps to 80,000 Gbps (PCCS), five orders of magnitude, so a linear width
  would show a few cables and hairlines. The 14 cables with no capacity
  are drawn at mid width and faint, so they don't read as small ones.
* **Colour:** the corridor each cable serves, from where it lands (see
  below). Click a corridor's chip to hide or show it.
* **Dashed:** the 28 cables not yet live in 2018, drawn fainter.
* **Dots:** landing stations, faint until pointed at, sized by the number
  of cables whose route passes within 1 km of them. Pointing at a station
  lights up its cables; pointing at a cable lights up its stations. The busiest are Fortaleza, Brazil (13), then
  Al Fujairah, United Arab Emirates (12) and Mumbai (12).
* **Year slider:** the cables in service by each year. At 2000 it shows
  113: 110 in service by then, plus the 3 without a year, which always show.

## The data

| file | from |
|---|---|
| `greg_cables_2018_prep/greg_cables_2018.geojson` | *Cables* layer of [Global Submarine Cables](https://hub.arcgis.com/datasets/00ae4550cd9b41dd93d33972bb8520bb) on ArcGIS Online: Greg's Cable Map ([cablemap.info](https://cablemap.info/)), 285 features, published April 2018 |
| `greg_cables_2018_prep/greg_landing_stations_2018.geojson` | the same item's *Landing Station* layer, 737 points, corrected to 735 (see [Corrections](#corrections)) |
| `published/greg_landing_stations_2018.geojson` | the *Landing Station* layer exactly as downloaded |
| `station_corrections.csv` | every change made to the station layer: one row per feature and field, with what it was, what it is now and why |
| `apply_corrections.py` | rebuilds the corrected station layer from the published one and the log |
| `greg_cables_2018_prep/greg_cables_2018_prep.json` | how [`prep_lines.py`](../../prep_lines.py) reads the snapshot: its files and field names |
| `lines.csv` | one row per cable, from `prep_lines.py` |
| `points.csv` | one row per landing station, with its `country_code`, `country`, `region`, `size` (the number of cables) and `lines` (their names) |

The item says the data are from Greg's Cable Map and available under the
GNU General Public License.

`greg_cables_2018_prep/` is the prep set: the config and the two snapshots.
`python prep_lines.py examples/submarine_cables_2018/greg_cables_2018_prep`
rebuilds both CSVs,
and the tests check that it reproduces them exactly. The rules are the
defaults in [`prep_defaults.json`](../../prep_defaults.json);
`greg_cables_2018_prep.json` sets only what this snapshot needs. The prep:

* **joins a cable's parts.** The snapshot splits 16 cables into more than
  one feature under one name. Each becomes one row with a MULTILINESTRING,
  keeping the largest capacity and length and the earliest year, and
  "not live" only if every part was;
* **finds where each cable lands.** A cable lands at a station if any point
  of its route is within 1 km (`Near Km`). Line ends alone are not enough:
  ring cables such as PC-1 begin and end their parts at sea. A cable with
  no station that close takes those within 5 km (`Fallback Km`): only the
  Vanuatu–Fiji Interchange, whose route stops 2.2 km short of Suva and
  which has no Vanuatu station in the snapshot. 675 of the 701 stations
  have at least one cable;
* **keeps each place once.** A station at the same coordinates (to 5
  decimals, `Coordinate Decimals`) as an earlier one is dropped. The
  snapshot lists 34 such repeats, mostly Arctic Fibre stops such as
  Igloolik (8 times) and Taloyoak (7);
* **gives each station a region** from its country's ISO 3166-1
  alpha-3 code (`Regions`), with Russia east of 60°E in Asia and Hawaii in
  Oceania (`Region Rules`). A station with no code would take the region of
  the nearest other station;
* **gives each cable a corridor** (`Corridors`) from the regions it lands
  in, taking the first that fits:

  | corridor | lands in | cables |
  |---|---|---|
  | Transatlantic | the Americas and Europe, nowhere else outside them | 14 |
  | Europe–Asia | Europe and Asia, the Middle East or Oceania | 18 |
  | Africa | Africa (and not both Europe and Asia) | 31 |
  | Transpacific | the Americas and Asia, the Middle East or Oceania | 11 |
  | Asia–Pacific | Asia, the Middle East and Oceania only | 59 |
  | Americas | the Americas only | 45 |
  | Europe | Europe only | 87 |

  FEA counts as Europe–Asia although the snapshot's route includes a leg to
  New York. The planned BRICS Cable (Brazil, South Africa, India, China)
  counts as Africa. `countries` lists the countries each cable lands in;
* **writes the popup's `detail`:** length, "includes an overland route",
  and the snapshot's notes. "Not yet live in 2018" is the globe's
  `Dashed Label`, which the popup already shows, so `Dashed Detail` is
  blank.

Capacities are design capacities as the snapshot recorded them, not what
was lit in 2018.

## Corrections

The station layer here is the published one brought up to date, so that
the prep needs no special cases. [`station_corrections.csv`](station_corrections.csv)
records every change, one row per feature and field: its `FID` in the
published layer, what it `was`, what it is `now` and `why`. The published
layer is kept as downloaded in `published/`, and
[`apply_corrections.py`](apply_corrections.py) rebuilds the corrected layer
from it and the log:

```bash
python apply_corrections.py
```

It checks each `was` against the published value and stops if one does
not match. A test checks that the rebuilt layer is the one in the prep set,
so the log is the full record of what changed. To make a further
correction, add a row to the log and rerun it. The cable layer is as
published.

**Country codes.** Every station has an `ISO3` field, its country's ISO
3166-1 alpha-3 code (735 rows of the log). The code identifies the country:
regions, region rules and the prep's country checks all use it, so a
name's spelling changes nothing. Every code is in `Regions` in
[`prep_defaults.json`](../../prep_defaults.json).

**Country names** are for people to read, one per code: the current common English name, written
out in full (United States, United Kingdom, United Arab Emirates, United
States Virgin Islands), with the spelling the country itself uses (Türkiye,
Cabo Verde, Côte d'Ivoire, Réunion). Places with their own ISO 3166 code
keep their own names: overseas territories such as Guadeloupe and Réunion,
Hong Kong and Macau, special administrative regions of China, and
Norfolk Island (Australia) and the Åland Islands (Finland). The changes
(173 rows of the log):

* **spellings:** "UK", "USA" and "UAE" written out; one spelling for St
  Lucia, the Congo, the Philippines and others; leading spaces removed;
* **places named where a country belongs:** Hawaii, Oregon, Scotland,
  Azores, Madeira, Bornholm, Muanda, Kwajalein, St Croix and the Canary
  Islands, each given its country; Norfolk and Mariehamn given their own
  codes, NFK and ALA;
* **wrong for the place:** four stations in Northern Ireland (Ballyhornan,
  Ballywalter, Carrickfergus, Coleraine) said Ireland; the station named
  Brazzaville, on the coast at Pointe-Noire, said the Democratic Republic
  of the Congo;
  Macqueripe, in Trinidad, said US Virgin Islands; Pago Pago said Samoa
  rather than American Samoa; and Cape Verde had the beach "Praia da Quebra
  Canela" as its country, which made GLO1 and WACS count as Transatlantic
  rather than Africa;
* **out of date:** Netherlands Antilles, dissolved in 2010, is now Curaçao
  (Willemstad), Caribbean Netherlands (Bonaire) and Sint Maarten; Turkey is
  Türkiye (UN, 2022); Cabo Verde is that country's name since 2013;
* **Somaliland** is Somalia, as in ISO 3166; Girne and Iskele stay in
  Cyprus.

**Stations:**

* **removed** a second Angoon whose longitude has the wrong sign (+135.33,
  in Russia); the exact Angoon, at −134.59, stays;
* **removed** an unnamed station at Ocho Rios, Jamaica, which repeats the
  named one 40 m away with the same two cables;
* **filled in** the blank countries of West Palm Beach, Pontianak and Okha
  (Sakhalin), and named two blank stations from their coordinates: Shemya,
  Alaska (Arctic Fibre) and Hermosa Beach, California (no cable).

**Station names** (105 rows of the log; the other 2 `Name` rows fill in
the blank names under *Stations*) are spelt as the place spells
itself, with its accents (Umeå, Kołobrzeg, Çiftlikköy, Đà Nẵng, Mākaha),
except where English has its own name (Lisbon, Copenhagen, Istanbul,
Corfu). The changes:

* **misspelt:** Al Fujaurah (Al Fujairah), Abdijan (Abidjan), Conkary
  (Conakry), Swakopmunt (Swakopmund), Ujno-Sahalinsk (Yuzhno-Sakhalinsk),
  Anaduir (Anadyr), Goja Haven (Gjoa Haven), Trojillo (Trujillo), Port
  Salines (Point Salines), Lancresse Bay (L'Ancresse Bay) and others;
* **one place, two spellings:** Abo Talat and Abu Talat, Tanshui and
  Tamsui, Yeroskipou and Geroskipou, Mazara and Mazara del Vallo;
* **renamed:** Barrow (Utqiaġvik, 2016), Cape Dorset (Kinngait, 2020),
  Hall Beach (Sanirajak, 2020), Madras (Chennai, 1996); Pusan and Keoje
  are Busan and Geoje in today's romanisation;
* **named for a place they are not at:** Brazzaville (inland) is
  Pointe-Noire; the "Pointe-Noire" in the DR Congo is Muanda; Cape Verde
  (the country) is Praia; one Miami is Jacksonville; New York is Wall
  Township, New Jersey; Madison Park Beach is Limbe, Cameroon. Each is
  named for the town where its cables land;
* **accents:** Cancún, São Paulo, Portimão, Tétouan, Plérin, Hulhumalé,
  Malé and the rest.

Four more had names that do not match their position, with nothing in the
layer to say what was meant. They are named from their coordinates, using
OpenStreetMap's reverse geocoding (Nominatim) and, for the Oregon point,
its nearest settlement (Overpass): "Pacific City" on the southern Oregon
coast is Carpenterville; "Paris", in rural Normandy, is Longchamps;
"Manchester", on the coast, is Lytham St Annes; and the "Gedebak Odde" on
Bornholm is Pedersker (the other Gedebak Odde, on Zealand, is right).

## Parameters

[`params.json`](params.json):

* `Width Scale` `log`, `Width Label` `Capacity`, `Width Unit` `Gbps`.
* `Kind Label` `Corridor`, and `Kind Colours`: the three intercontinental
  corridors in the strongest colours (orange, purple and pink), all from
  ColorBrewer Dark2.
* `Time Label` `In service`, for the year slider and the tooltip.
* `Dashed Label` `Not yet live in 2018`.
* `ICOD` `2018-04-28` and the `Note`, so the page is clearly dated.
* `Center Longitude` 40 and `Center Latitude` 20: the page opens on Europe,
  Africa and the Indian Ocean, where many cables meet at Egypt and the
  Red Sea.
* `Schema` only adds the cable's `countries` to its tooltip: the prep
  writes the globe's own column names.

## Newer data

[TeleGeography's Submarine Cable Map](https://www.submarinecablemap.com/)
is the current reference. It lists over 700 cables and 1,900 landing
points, but its underlying data are licensed for a fee.

For newer data from any source, make a new prep set named for it (e.g.
`telegeography_2026_prep/`): copy the config in as
`telegeography_2026_prep.json`, add the new files, point `Lines File` and
`Points File` at them, and map `Line Fields` and `Point
Fields` to their field names. Run `prep_lines.py` on the folder (or
`--pack` it and use the zip, as in brew); it lists any country code it
can't place, to add to `Regions`. The points need an ISO 3166-1 alpha-3
code column (`country_code` in `Point Fields`). Then update `ICOD`,
`Note` and the title in `params.json`. No code changes.
