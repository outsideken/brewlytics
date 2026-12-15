# d3.js workflows for brewlytics

Python Script workflows whose output is an interactive [d3.js](https://d3js.org/)
page: one self-contained `.html` file, written to `outputs.resource`, that
anyone can download and open in a browser.

| workflow | what it shows | example |
|---|---|---|
| [Force-Directed Network Graph](Force-Directed%20Network%20Graph/) | Entities and their relationships, laid out by d3-force, sized by PageRank, coloured by Louvain community | The Simpsons, Les Misérables, Florentine families, Henry VIII, Star Trek, the Solar System |
| [Timeline](Timeline/) | Dated events, one row per group, coloured and shaped by kind, zoomable in time | When the Solar System's planets and moons were discovered |
| [Bubble Map](Bubble%20Map/) | Located points on a world map, sized by value, coloured by kind, flagged points ringed, with optional reference points, areas of interest and reference lines | 30 days of USGS M 4.5+ earthquakes tracing the Ring of Fire, with volcanoes and plate boundaries |
| [Who's Up There?](Who%27s%20Up%20There/) | Which satellites pass over a place, and when: each pass drawn as a track across the sky, with the rules for "in view" kept in a configuration | A Russian constellation over Washington, 24 hours from 14 Dec 2026 |
| [Orthographic Globe](Orthographic%20Globe/) | Lines on a globe the reader can turn: width shows a value, colour its kind or when it started, dashed lines not yet in use, with optional linked points and a year slider | The world's submarine internet cables and landing stations, as of 2018; the 2025 tropical cyclone season; white stork migration, 1991–2017; east Australian humpback whales, 2008–2011 |

Each workflow folder has the same shape:

* a dataset-agnostic script to paste into brew;
* `run_local.py`, which runs that script locally;
* a `template/` of starter data;
* `examples/`, which work the method through on real datasets;
* tests, which CI runs on every pull request.
