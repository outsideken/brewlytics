"""
Rebuild a corrected GeoJSON layer from the published one and a corrections log.

The log is a CSV with one row per feature and field:

    FID, station, field, was, now, why

* ``field`` is a property name: the property is set to ``now``. ``was`` must
  match the published value (blank for a property the layer lacks), so a
  log that no longer fits its layer fails instead of silently drifting.
* ``field`` ``feature`` with ``now`` ``removed`` drops the feature.

Usage
-----
    python apply_corrections.py PUBLISHED.geojson CORRECTIONS.csv OUT.geojson

With no arguments it rebuilds this example's station layer:
``published/greg_landing_stations_2018.geojson`` + ``station_corrections.csv``
-> ``greg_cables_2018_prep/greg_landing_stations_2018.geojson``.
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE = (HERE / 'published' / 'greg_landing_stations_2018.geojson',
           HERE / 'station_corrections.csv',
           HERE / 'greg_cables_2018_prep' / 'greg_landing_stations_2018.geojson')


def read_log(path):
    """The log's rows, as dicts."""
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def apply_corrections(layer, rows):
    """The layer (a GeoJSON dict) with the log's rows applied; checks each ``was``."""
    features = {str(f['properties']['FID']): f for f in layer['features']}
    removed = set()
    for r in rows:
        if r['FID'] not in features:
            raise KeyError('FID %s is not in the layer' % r['FID'])
        props = features[r['FID']]['properties']
        if r['field'] == 'feature':
            if r['now'] != 'removed':
                raise ValueError('FID %s: a feature row must say "removed"' % r['FID'])
            removed.add(r['FID'])
            continue
        if str(props.get(r['field'], '')) != r['was']:
            raise ValueError('FID %s %s: the layer has %r, the log says it was %r'
                             % (r['FID'], r['field'], props.get(r['field']), r['was']))
        props[r['field']] = r['now']
    out = dict(layer)
    out['features'] = [f for f in layer['features'] if str(f['properties']['FID']) not in removed]
    return out


def main(published, log, out):
    layer = json.loads(Path(published).read_text(encoding='utf-8'))
    fixed = apply_corrections(layer, read_log(log))
    Path(out).write_text(json.dumps(fixed, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('%d features -> %d, written to %s' % (len(layer['features']), len(fixed['features']), out))


if __name__ == '__main__':
    if len(sys.argv) == 4:
        main(*sys.argv[1:])
    elif len(sys.argv) == 1:
        main(*EXAMPLE)
    else:
        sys.exit(__doc__)
