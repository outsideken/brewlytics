"""Cut this example's position snapshot from the study's downloaded files.

The Movebank Data Repository package "MPIAB Argos white stork tracking
(1991-2017)" (https://doi.org/10.5441/001/1.k29d81dh, CC0) has an Argos
file (51 MB) and a GPS file (12 MB), too large to commit. This keeps, from
both, only the rows Movebank marks ``visible`` (not flagged as outliers)
and the columns the builder reads, and writes them, Argos first, to
``positions_visible.csv.gz``. The reference file is committed as
downloaded.

    python source/cut_snapshot.py path/to/argos.csv path/to/gps.csv
"""

import sys
from pathlib import Path

import pandas as pd

SOURCE = Path(__file__).resolve().parent
COLUMNS = ['timestamp', 'location-long', 'location-lat', 'sensor-type',
           'tag-local-identifier', 'individual-local-identifier']


def visible_rows(path):
    """A file's rows that Movebank shows on its map, in the columns the builder reads."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    return df.loc[df['visible'] == 'true', COLUMNS]


def main(argos, gps):
    out = pd.concat([visible_rows(argos), visible_rows(gps)], ignore_index=True)
    out.to_csv(SOURCE / 'positions_visible.csv.gz', index=False,
               compression={'method': 'gzip', 'mtime': 0})
    print('%d positions' % len(out))


if __name__ == '__main__':
    main(*sys.argv[1:3])
