"""Build this example's tables from the saved snapshots in source/.

* ``points.csv``: the USGS "all earthquakes, past 30 days" feed saved in
  ``usgs_all_month.geojson.gz``, read by ``usgs_feed_to_table.py`` (the brew
  script, run unchanged), then what an analytic step would do in brew: keep
  only earthquakes (``EVENT_TYPES``; the feed also has quarry blasts,
  explosions, ice quakes and other events) that have a magnitude, and add
  ``emphasis`` (``Y`` at or above ``THRESHOLD``). The map
  itself leaves out those below magnitude 4.5 (``Minimum Size``).
* ``lines.csv``: the plate boundaries of the PB2002 model (Bird, 2003), as
  converted to GeoJSON by Hugo Ahlenius, Nordpil (``pb2002_boundaries.json``,
  plate names from ``pb2002_plate_names.json``), under the Open Data Commons
  Attribution License 1.0. One row per boundary segment, e.g.
  ``Pacific / North America (subduction)``.
* ``context.csv``: NOAA NCEI's volcano locations, saved in
  ``noaa_volcanoes.json``, each with its most recent eruption in NOAA NCEI's
  Significant Volcanic Eruptions database (``noaa_significant_eruptions.json``)
  where it has one: the date, VEI and toll. That database lists eruptions
  that caused deaths, damage or a tsunami, so a volcano may have erupted
  less harmfully since.

    python source/build_data.py            # rewrite the example's CSVs
"""

import json
import sys
import types
from pathlib import Path

import pandas as pd

SOURCE = Path(__file__).resolve().parent
EXAMPLE = SOURCE.parent
THRESHOLD = 6.0          # magnitude at or above which a quake is flagged
EVENT_TYPES = ['earthquake']   # the feed's other types (quarry blast, explosion...) are man-made

## Smithsonian/NOAA codes for the time of a volcano's last known eruption
LAST_ERUPTION = {'D1': '1964 or later', 'D2': '1900-1963', 'D3': '1800-1899', 'D4': '1700-1799',
                 'D5': '1500-1699', 'D6': 'AD 1-1499', 'D7': 'BC (Holocene)',
                 'U': 'undated, probably Holocene', 'Q': 'Quaternary, before the Holocene'}

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def run_feed_script(feed_path):
    """Run the brew feed script on a saved feed; return its outputs."""
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(list=[json.dumps({'Feed URL': feed_path.as_uri()})], tables=[], resources=[])
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    sys.modules['brewlytics'] = mod
    try:
        script = SOURCE / 'usgs_feed_to_table.py'
        exec(compile(script.read_text(encoding='utf-8'), str(script), 'exec'), {'__name__': '__main__'})
    finally:
        sys.modules.pop('brewlytics', None)
    return mod.outputs


def points_table(quakes):
    """The feed's earthquakes, plus the ``emphasis`` column an analytic step would add."""
    out = quakes[quakes['type'].isin(EVENT_TYPES) & (quakes['magnitude'] != '')].reset_index(drop=True)
    mags = pd.to_numeric(out['magnitude'], errors='coerce')
    out['emphasis'] = ['Y' if m >= THRESHOLD else '' for m in mags]
    return out


def latest_significant(eruptions):
    """``{volcano location id: its most recent significant eruption}``."""
    latest = {}
    for e in eruptions:
        key = (e['year'], e.get('month') or 0, e.get('day') or 0)
        held = latest.get(e['volcanoLocationId'])
        if held is None or key > (held['year'], held.get('month') or 0, held.get('day') or 0):
            latest[e['volcanoLocationId']] = e
    return latest


def eruption_text(e):
    """``'9 Dec 2019 (VEI 2): 22 deaths, 25 injuries'``, at the precision the record has."""
    year = '%d BC' % -e['year'] if e['year'] < 0 else str(e['year'])
    when = year if not e.get('month') else '%s %s' % (MONTHS[e['month'] - 1], year)
    if e.get('month') and e.get('day'):
        when = '%d %s' % (e['day'], when)
    if e.get('vei') is not None:
        when += ' (VEI %d)' % e['vei']
    toll = ['%d %s' % (e[k], word if e[k] == 1 else word + 's')
            for k, word in (('deathsTotal', 'death'), ('injuriesTotal', 'injury'), ('missingTotal', 'missing'))
            if e.get(k)]
    toll = [s.replace('injurys', 'injuries').replace('missings', 'missing') for s in toll]
    return when + (': ' + ', '.join(toll) if toll else '')


def context_table(volcanoes, eruptions=()):
    """One row per volcano: name, place and a one-line detail."""
    latest = latest_significant(eruptions)
    rows = []
    for v in volcanoes:
        parts = [v['morphology'], v['country']]
        if v.get('elevation') is not None:
            parts.append('%d m' % v['elevation'])
        parts.append('last eruption %s' % LAST_ERUPTION.get(v['timeErupt'], 'unknown'))
        if v['id'] in latest:
            parts.append('last significant eruption %s' % eruption_text(latest[v['id']]))
        rows.append({'label': v['name'], 'longitude': v['longitude'], 'latitude': v['latitude'],
                     'detail': ' · '.join(p for p in parts if p)})
    return pd.DataFrame(rows, columns=['label', 'longitude', 'latitude', 'detail'])


def lines_table(boundaries, names):
    """One row per plate-boundary segment: the two plates' names and the segment as WKT."""
    rows = []
    for f in boundaries['features']:
        p = f['properties']
        label = '%s / %s' % (names[p['PlateA']], names[p['PlateB']]) + (' (%s)' % p['Type'] if p['Type'] else '')
        coords = ', '.join('%s %s' % (lon, lat) for lon, lat in f['geometry']['coordinates'])
        rows.append({'label': label, 'wkt': 'LINESTRING (%s)' % coords})
    return pd.DataFrame(rows, columns=['label', 'wkt'])


def main(out_dir=EXAMPLE):
    out_dir = Path(out_dir)
    quakes = run_feed_script(SOURCE / 'usgs_all_month.geojson.gz').table
    points_table(quakes).to_csv(out_dir / 'points.csv', index=False)
    volcanoes = json.loads((SOURCE / 'noaa_volcanoes.json').read_text(encoding='utf-8'))
    eruptions = json.loads((SOURCE / 'noaa_significant_eruptions.json').read_text(encoding='utf-8'))
    context_table(volcanoes, eruptions).to_csv(out_dir / 'context.csv', index=False)
    boundaries = json.loads((SOURCE / 'pb2002_boundaries.json').read_text(encoding='utf-8'))
    names = json.loads((SOURCE / 'pb2002_plate_names.json').read_text(encoding='utf-8'))
    lines_table(boundaries, names).to_csv(out_dir / 'lines.csv', index=False)


if __name__ == '__main__':
    main()
