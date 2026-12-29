# A Russian constellation over Washington

The 46 satellites Celestrak lists as RASSVET, seen from the Washington
Monument (38.8895° N, 77.0353° W) in the 24 hours from **14 December 2026,
22:40 UTC**. Open
[Sky_Plot_Washington_Monument_2026-12-14.html](Sky_Plot_Washington_Monument_2026-12-14.html)
in a browser. It has a Sky View and a Map View, a timeline, and a camera button
that saves a picture; the [workflow's README](../../README.md#the-page) says
what each part does.

**This is a dated snapshot.** The orbits were fetched on 13 December 2026
(23:31 UTC, the run's ICOD) and stored in [`orbits.csv`](orbits.csv); a run
today would find different passes.

## What the run found

| | |
|---|---|
| Passes (windows) | 51 |
| Satellites with at least one pass | 28 |
| Elevation mask | 25° |
| Limits | The page notes that the 25° is the author's setting and has not been checked against a source |
| Meaning | The last note says what a window is: the group's in-view rules hold at the place; it is not beam, swath or imaging coverage |
| Left out | 18 satellites, "Below Min Altitude": their mean height is 301 to 353 km, under the 450 km the catalogue sets for RASSVET (it cites a report that most of the constellation has reached about 510 km, so lower ones are not assumed to be in service). 16 of them launched on 3 December 2026 |
| Gaps with no satellite in view | 28 |

Nothing is dropped silently: the 18 appear in the notes beside the plot with their
reason, and in the engine's `Status` table. They are left out by that rule, not
because they never pass: propagated over the same 24 hours, every one of them
reaches at least 25° (the lowest peak is about 30°). The page says they may still pass
overhead and are not drawn or counted.

## Rerun it

```bash
python run_local.py examples/rassvet
```

`params.json` fixes the start, so the page is the same each time. The test
`test_committed_sample_page_is_current` fails if the committed page is not what
the scripts write; rerun the command and commit the new page together.

[`satellites.json`](satellites.json) and [`location.json`](location.json) are the two
parts of the request a user gives brew (as one object, `{"Location": ..., "Satellites": ...}`;
the local runner reads them as two files; the location's `Time Zone` is what gives the page its
`UTC | Local` switch); [`config.json`](config.json) holds only the one catalogue entry
this example needs, with the real model rules around it (its `Storage` UUIDs are
placeholders).
