"""Cut this example's position snapshot from the study's downloaded positions file.

The Movebank Data Repository package "Australia's east coast humpback whales"
(Andrews-Goff et al. 2023, https://doi.org/10.5441/001/1.294, CC0) has one
positions file (8 MB) holding two sets of positions: the raw Argos fixes,
and the authors' state-space model estimates (``modelled`` is ``true``),
fitted at each observed time to the 48 tracks with more than five fixes.
This keeps only the modelled rows, in the columns the builder reads, and
writes them to ``positions_modelled.csv.gz``. The reference file is
committed as downloaded.

    python source/cut_snapshot.py path/to/positions.csv
"""

import sys
from pathlib import Path

import pandas as pd

SOURCE = Path(__file__).resolve().parent
COLUMNS = ['individual-local-identifier', 'timestamp', 'location-long', 'location-lat']


def main(path):
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    out = df.loc[df['modelled'] == 'true', COLUMNS]
    out.to_csv(SOURCE / 'positions_modelled.csv.gz', index=False, compression={'method': 'gzip', 'mtime': 0})
    print('%d modelled positions of %d rows' % (len(out), len(df)))


if __name__ == '__main__':
    main(sys.argv[1])
