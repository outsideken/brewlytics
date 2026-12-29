# The full catalogue

[`config.json`](config.json) is a complete configuration for the model: the
classes, the limits, the orbit store's behaviour, the addresses of the three
scripts and thirteen named groups.

| group | class | how it is found |
|---|---|---|
| ISS (visible to the eye), GOES-19 | Generic | listed NORAD IDs |
| WorldView-3, WorldView, FIRMS MODIS, FIRMS VIIRS | EO Imaging | listed NORAD IDs (the last three are lists of several satellites) |
| Sentinel-1 | SAR Imaging | listed NORAD IDs |
| Iridium, OneWeb, Qianfan, Guowang, RASSVET | Sparse Comms | a Celestrak group, fetched by the orbit store |
| Starlink | Dense Comms | a Celestrak group, fetched; shown as counts |

Treat the rule values as the author's settings to review; the page says so for
every group without a `Limits Source`. Sentinel-1 (incidence, Interferometric
Wide mode only), FIRMS MODIS and FIRMS VIIRS (scan angle) have one; so does
RASSVET's minimum altitude. The 25° masks of Qianfan and Guowang are
placeholders, and the WorldView limits were set from memory and not checked.

`Storage` holds three placeholder UUIDs (the ephemeris, the orbit file and the
map file, `basemap/natural_earth.json`): put your own brew resource ids there.
`Python Scripts` gives the public address of each script on `main`.

`Admin` allows a `Time Range` of up to 72 hours; without one a run covers the
execution day from 00:00Z to 24 hours after execution.

A test loads this file through the engine's own checks, so a typo in a class
name or a SECLAB level fails CI.
