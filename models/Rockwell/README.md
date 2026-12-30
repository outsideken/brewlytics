# Rockwell

Give it a place and some satellites. It tells you when each one passes
overhead, and draws the passes two ways: as a sky plot (the sky as seen from
that place, with each pass a track from where it rises to where it sets) and as
a map of the ground under each satellite. It is
three brewlytics **Python Script** functionals, chained, whose last step
writes one self-contained `.html` page to `outputs.resource`.

The method is the lesson; the satellites are interchangeable. The worked
example runs the same unchanged scripts:

| example | satellites | what it shows |
|---|---|---|
| [A Russian constellation over Washington](examples/rassvet/) | 46 | The 28 of them that fly above the catalogue's 450 km minimum altitude and pass above 25° in the 24 hours from 14 Dec 2026, 22:40 UTC, and the 18 that are left out for flying lower |
| [The full catalogue](examples/catalogue/) | 13 groups | The rules the author set for the model: ISS, imaging satellites, Iridium, OneWeb, Qianfan, Guowang, Starlink and more |

## The question it answers

*Which of these satellites can see (or be seen from) this place, and when?*
That depends on the satellite's job, so the rules sit in a configuration the
model's author sets, not in what the user types:

* a communications satellite is *in view* when it is above an **elevation
  mask** (the lowest angle a ground terminal can use);
* an imaging satellite is *in view* when the place lies within its **off-nadir
  limit** (how far it can tilt), and, for optical sensors, the sun is high
  enough to light the scene; a radar satellite is limited by its **incidence
  angle** instead, and needs no sun;
* a satellite marked to be **seen by eye** (the catalogue's ISS) must also be
  sunlit while the sky at the place is dark;
* a satellite on a **dense** constellation (thousands of them) gets a count of
  how many are in view at once, not a window each.

The user supplies two things: **Satellites** (group names such as
`"Group A"`, NORAD IDs such as `25544`, or the name of any group Celestrak
publishes) and a **Location** (a name and a `POINT(lon lat)`, and optionally a
`Time Zone`). They may also set the period with a `Time Range` (see
"Wire it in brew").

## The three scripts

| script | job | brew inputs → outputs |
|---|---|---|
| `orbit_store.py` | Fetches the orbits the Satellites need from Celestrak and keeps them, so a repeat run makes no requests. | The request (Satellites), config, the stored file → the selected orbits, the whole store (for **Persist**), a run summary |
| `rockwell.py` | The engine. Predicts the passes with SGP4 and applies the rules. | The request (Location, Satellites), config, the orbits, the JPL ephemeris → five tables and a run summary |
| `sky_plot.py` | Draws the page. | The engine's first two tables and its run summary → the page |

The engine's `outputs.tables` come in the order `Windows`, `Tracks`,
`Status`, `Gaps`, `Counts`, so the first two connect straight to the plot's
`inputs.tables[0]` and `[1]`. A test guards the order.

Where the runtime has the `h3` library, the engine predicts at the centre of
the point's H3 cell (`H3 Resolution` in the configuration); without it, at the
point itself. The run summary says which.

Each script runs unchanged in brew and locally, and is a library when the
flag named just above its brew body is set (`run_local.py` does this).

## The page

One `.html` file, with the date and time shown at the top and a light and dark mode.

* **Sky View** is the sky from the place: north up, east right, the centre
  overhead. Where there is an elevation mask, the grey ring is the sky below it;
  tap the ring to see the angle.
* **Map View** shows the same moment on the ground: the point under each
  satellite and its track. With one mask and satellites at much the same height,
  it also draws the circle inside which a satellite is high enough to count.
* **The timeline** shows how many satellites are in view over the whole period,
  so the gaps show at a glance. The slider, **Play** and **Next pass** move
  through it.
* **UTC | Local** appears when the Location has a `Time Zone`.
* **Show all passes** draws every pass at once; **All passes (table)** lists them.
* **Tap a satellite**, on the plot or in the list, for its details. The notes
  beside the plot have a **Details** (or **Why**) link each.
* **The camera button** saves a picture of the page as a PNG.

## The configuration (the model's rules)

One JSON: the model's rules and the settings brew needs, with an optional
`Configuration Details` block that says which version it is. The scripts read it at run time, so changing a
rule never changes code. [`examples/catalogue/config.json`](examples/catalogue/config.json)
is a complete one.

| section | what it holds |
|---|---|
| `Model` | What each satellite class needs and how it decides "in view", the defaults (elevation mask, observer sun elevation, time steps), the class an unlisted group runs as, and the age past which an orbit is flagged stale (`Max TLE Age (Days)`) |
| `Admin` | Limits: the longest outlook, the most satellites that get a window each, the SECLAB levels and the highest one this run may use |
| `Storage` | The brew resource UUIDs (the ephemeris, the orbit file and, for the plot's own map, `basemap/natural_earth.json`). The scripts don't read them; the brew **Retrieve** and **Persist** nodes do. **Replace the placeholders with your own** |
| `Python Scripts` | Optional: the address each brew node loads its script from. The scripts don't read it |
| `Orbits` | How the store behaves: the oldest an orbit may be before it is fetched again (12 h), how long unused rows are kept, the pause between requests, the timeout, the User-Agent and the two Celestrak URLs |
| `Catalogue` | Named groups: a class, a SECLAB, the group's own limits (its elevation mask, off-nadir limit, sun elevation, minimum altitude), and either NORAD IDs or a Celestrak group to fetch, plus optional notes |
| `Configuration Details` | Optional, and not a rule: the version, its date, what changed and who maintains it (see below) |

**Where the numbers come from.** Four rules in the catalogue carry a
source: Sentinel-1's incidence range, the FIRMS MODIS and FIRMS VIIRS scan
angles, and the RASSVET minimum altitude (with its reason and a link). The rest
are the author's settings, **not published specifications**. In particular the
25° masks of Qianfan and Guowang are placeholders, and the WorldView limits
were set from memory and not checked. Review them before you
rely on a result; a rule that has a `Min Altitude Reason` and `Min Altitude
Source` shows both on the page.

The page never draws a limit in silence. Every run adds a note for each group's
elevation, off-nadir, incidence, sun and naked-eye limits. Give the group a `Limits Source`
(`{"Title": ..., "URL": ...}`) and the note shows the source; without one it says
the limits are the author's settings and have not been checked, and the windows
are provisional. Today Sentinel-1, FIRMS MODIS and FIRMS VIIRS have one; the rest say so.

**Which configuration made a run.** An optional `Configuration Details` object
records `Version`, `Version Date`, `Change Note`, `Maintainer`,
`Git Repository`, `Config File` and `Review By`. The run summary carries all of
it (under `Provenance`) and the page's footer shows the version and date. Change
them whenever you change a rule. Use a role, not a person's name or address, in
a copy that is published.

## Celestrak etiquette

The store follows Celestrak's published guidance, and the config keeps its
numbers where you can see them:

* it asks for the same data no more than once in `Max Age (Hours)` (at least 2);
* it pauses `Pause (Seconds)` between requests;
* it **never retries a 403**, and stops after any other error, so a block can't
  become a flood;
* it sends an honest, generic `User-Agent`. Keep personal details out of it.

## Run it locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python run_local.py                      # template/ -> template/Sky_Plot_Example_place_….html
.venv/bin/python run_local.py examples/rassvet     # the worked example
.venv/bin/python -m pytest tests
```

It needs the JPL planetary ephemeris `de440s.bsp` (about 33 MB, public
domain), which this repository does not hold. Download it once from
<https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp>
to `~/.skyfield-data/de440s.bsp`, or point the environment variable
`ROCKWELL_EPHEMERIS` at it. Without it the tests that need it skip.

A data folder holds `location.json`, `satellites.json`, `config.json`,
`orbits.csv` (the orbit store's output table) and, optionally, `params.json`
with `{"Start (UTC)": "2026-12-14T22:40:00Z"}` to fix the start, and optionally
a `"Time Range"` as in the request. `run_local.py` skips the orbit store, so a
local run makes no network request. It gives the plot the repository's own map, and
switches `h3` off, so a run gives the same page on any machine.

## Wire it in brew

Every script takes the same **request** as `inputs.list[0]`: a JSON object with a
`Location` (`Name`, `Point`, optionally `CC`, `Elevation (m)`, `Time Zone`) and
`Satellites` (the Satellites), for example
`{"Location": {"Name": "Somewhere", "Point": "POINT(-77.49 38.455)", "CC": "US"}, "Satellites": ["Group A", 25544]}`.
Each script takes out the parts it needs (the Orbit Store reads `Satellites`, the engine
reads `Location` and `Satellites`, the plot reads neither) and leaves
every other key alone, so the request may carry what the rest of the model needs.
A script stops and names the problem if the request is not valid JSON, or lacks a key
it needs (the Orbit Store needs only `Satellites`).

The request may also set the period with `"Time Range":
"2027-01-02T00:00:00Z|2027-01-02T23:59:59Z"`: start and end, each with a `Z` or
an offset. A range that ends before it starts, or cannot be read, stops the run.
The longest range accepted is the configuration's `Admin` → `Max Outlook (Hours)`.

With no range, or a longer one, the run covers the execution day from 00:00Z to
`Outlook (Hours)` after execution; a longer one is also reported on the page. A
period far from the orbit data (`Max TLE Age (Days)`) gets a warning note.

1. **Orbit Store** script: the request → `inputs.list[0]`; the config → `inputs.string`; the
   file from **Retrieve** → `inputs.resources[0]`. Send `outputs.resource` to **Persist** (a
   `.csv` MIME-type node), and `outputs.tables[0]` on.
2. **Rockwell** script: the request → `inputs.list[0]`; the
   config → `inputs.string`; the orbits → `inputs.tables[0]`; the ephemeris
   (a `.bsp` MIME-type node, from Retrieve) → `inputs.resources[0]`.
3. **Sky Plot** script: the request may be passed as `inputs.list[0]` too (it is not
   read); the engine's `outputs.tables` → `inputs.tables`; its
   `outputs.string` → `inputs.string`; for the plot's own map,
   `basemap/natural_earth.json` (persisted once, then from Retrieve) →
   `inputs.resources[0]` (optional). The page is `outputs.resource`, and
   its file name is `outputs.string`.

The brew nodes may be named anything. A model that loads its scripts at run time can
keep their addresses in the configuration's `Python Scripts`, as the catalogue example does:
`The Orbit Store`, `Overwatch` (the key the author's model uses for `rockwell.py`)
and `Sky Plot`. A model that loads from `main` runs whatever is merged there.

The first run needs an empty store: Persist a header-only file
(`NORAD_CAT_ID,Group,Fetched (UTC)`) once, so Retrieve has something to read.

## What it does not do

* **Map View draws its own map** when the Sky Plot node is given
  `basemap/natural_earth.json` as `inputs.resources[0]`: coastlines, lakes,
  borders and larger places from [Natural Earth](https://www.naturalearthdata.com/)
  (public domain), at 1:50m, so it shows no streets and only some countries'
  state lines. Only the area around the place goes into the page, and nothing is
  asked of any server. `basemap/build_basemap.py` remakes the file.
* **Without that file, Map View uses OpenStreetMap's tiles**, fetched only when
  "Map View" is pressed: the server then learns roughly which area is being
  viewed. Their use is subject to OSM's
  [tile usage policy](https://operations.osmfoundation.org/policies/tiles/).
* **The plot needs scripts.** A phone's mail preview does not run them, so the
  page also holds a timeline, a plain list of the passes (UTC) and the notes, which the
  script replaces with the plot when the file is opened in a browser.
* **A window is geometry, not coverage.** It is the time a satellite meets its
  group's in-view rules at the place: an elevation or viewing-angle limit and,
  where the group has them, sun conditions, worked out from its orbit and, for
  the sun rules, the sun's position. It does not show a beam, an imaging swath,
  or that the satellite can serve or see the place. Every run says so in its notes.

* **The place is one point.** An area (a country's waters, say) is predicted
  from a single point in it.
* **Times are UTC.** If the Location has a `Time Zone` (an IANA name such as
  `America/New_York`), the page gains a fixed-width `UTC | Local` switch that shows every time in the
  place's local time, with the zone's own abbreviation (EST, EDT). Predictions
  and tables stay in UTC. Without a `Time Zone` the page is UTC-only. The zone
  is not guessed from the coordinates, and an area has no single clock.
* **Only the orbit prediction is checked against outside numbers.** The engine's
  SGP4 path reproduces the 666 published verification positions and velocities
  (Vallado et al., the vectors the `sgp4` package ships) to 4 mm, and refuses the
  one orbit the package refuses. The passes the engine builds on top of that
  (elevation, off-nadir, sun, windows) are pinned by the tests but have not been
  compared with a satellite tracker or with observed detections.
* **A dense constellation gets counts, not windows**, and the page does not yet
  explain the empty sky that results.
* **Orbits age.** The page's footer shows when the data were fetched (the
  run's ICOD). Predictions drift as an orbit's epoch gets old; past
  `Max TLE Age (Days)` the engine still computes the windows but flags the
  satellite `Stale TLE`.

## Files

| file | what |
|---|---|
| `orbit_store.py`, `rockwell.py`, `sky_plot.py` | **Paste into the three brew Python Script functionals.** The same files run locally and in CI. |
| `run_local.py` | Runs the engine and the plot here on a data folder. |
| `template/` | The smallest working input: one satellite, one place, plus `orbit_store_seed.csv`, the header-only file to Persist once so Retrieve has something to read. Start your own data here. |
| `examples/` | `rassvet/` (data, sample page) and `catalogue/` (the full configuration). |
| `basemap/` | `natural_earth.json`, the map behind Map View, and `build_basemap.py`, which remakes it. |
| `tests/` | pytest suite; CI runs it on every pull request. The orbit store tests fake Celestrak, so nothing touches the network. |
| `requirements*.txt` | What the scripts need, the reference pins and the floor pins (brew's runtime). |
