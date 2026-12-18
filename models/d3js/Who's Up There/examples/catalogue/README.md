# The full catalogue

[`config.json`](config.json) is a complete configuration for the model: the
classes, the limits, the orbit store's behaviour and twelve named groups.

| group | class | how it is found |
|---|---|---|
| ISS (visible to the eye), GOES-19 | Generic | listed NORAD IDs |
| WorldView-3, WorldView, FIRMS | EO Imaging | listed NORAD IDs (WorldView and FIRMS are lists of several satellites) |
| Sentinel-1 | SAR Imaging | listed NORAD IDs |
| Iridium, OneWeb, Qianfan, Guowang, RASSVET | Sparse Comms | a Celestrak group, fetched by the orbit store |
| Starlink | Dense Comms | a Celestrak group, fetched; shown as counts |

Treat the rule values as the author's settings to review; the page says so for
every group, because none has a `Limits Source`. Only RASSVET's
minimum altitude has a source. The 25° masks of Qianfan and Guowang are
placeholders, and FIRMS's 55° off-nadir and the WorldView limits were set from
memory and not checked. `Storage` holds placeholder UUIDs: put your own brew
resource ids there.

A test loads this file through the engine's own checks, so a typo in a class
name or a SECLAB level fails CI.
