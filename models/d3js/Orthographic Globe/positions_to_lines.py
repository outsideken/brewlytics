"""
Turn a table of positions (an animal, a vessel or a vehicle at a time and
place) into a lines table for the Orthographic Globe: one line per track, or
one per track per year.

What it does:

* **keeps rows** whose fields have the listed values (``Keep Rows``), e.g.
  only a model's positions, or only one sensor's;
* **thins to one position a day** (``One Position A Day``): the median of
  the day's positions. Longitudes are taken round the day's first, so a day
  that crosses the 180° meridian stays there instead of averaging to 0°;
* **splits by year** when ``Year Start Month`` is 1–12: a year runs from
  that month, so 7 makes July–June years, which keep a southern winter or a
  migration in one piece. 0 keeps each track whole;
* **measures** each line: great-circle km between its positions, and the
  days from its first position to its last;
* **writes** the Orthographic Globe's own column names (``label``, ``wkt``,
  ``size`` = km, ``time`` = first day, ``dashed``, ``source``) and
  ``track``, ``period``, ``start``, ``end``, ``days`` and ``positions``, so
  the table can go straight to the globe, or into a prep set as a CSV of
  lines for ``prep_lines.py``.

Lines are drawn as great circles between positions, so a line that crosses
the 180° meridian keeps its longitudes as they are (179.9, then -179.9).

Configuration
-------------
A JSON object; any key not given takes its default (``DEFAULTS``).

Position Fields : dict
    Source field for ``track`` (what one line follows), ``time`` (an ISO
    date or date-time), ``longitude`` and ``latitude``.
Keep Rows : dict
    ``{"field": ["value", ...]}``: keep rows whose field has one of the
    values (compared as text). Empty keeps every row.
One Position A Day : bool
    Thin each track to one position a day.
Year Start Month : int
    0: one line per track. 1–12: one line per track per year, the year
    starting that month.
Min Km : float
    Drop lines shorter than this.
Dashed Under Days : float
    Dash lines tracked for fewer days than this (from the first day to the
    last, inclusive). 0 dashes none.
Coordinate Decimals : int
    Rounding of the written coordinates.
Source : str
    An http(s) link for every line, e.g. the study's DOI.

Usage
-----
    python positions_to_lines.py POSITIONS.csv[.gz] CONFIG.json OUT.csv

Brew
----
Paste this file into a Python Script functional. Wire the positions table
as its table and the configuration as one JSON string in its list. The
functional's outputs:

* ``outputs.table``: the lines;
* ``outputs.string``: Line Stats (JSON): rows read and kept, positions
  used, tracks, lines made and dropped, and the configuration used.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from brewlytics import *          # in brew: inputs, outputs
except ImportError:
    inputs = outputs = None           # run locally: the command line at the end

DEFAULTS = {
    'Position Fields': {'track': 'track', 'time': 'time', 'longitude': 'longitude', 'latitude': 'latitude'},
    'Keep Rows': {},
    'One Position A Day': True,
    'Year Start Month': 0,
    'Min Km': 0.0,
    'Dashed Under Days': 0.0,
    'Coordinate Decimals': 3,
    'Source': '',
}
LINE_COLUMNS = ['label', 'wkt', 'size', 'time', 'dashed', 'source',
                'track', 'period', 'start', 'end', 'days', 'positions']


################################################################################
## CONFIGURATION AND READING
################################################################################

def read_config(*texts):
    """The defaults, overridden key by key by each JSON text in turn. Keys starting with ``_`` are notes."""
    config = dict(DEFAULTS)
    for t in texts:
        config.update(json.loads(t))
    return {k: v for k, v in config.items() if not k.startswith('_')}


def kept(table, keep):
    """The rows whose fields have one of the listed values."""
    mask = pd.Series(True, index=table.index)
    for name, values in keep.items():
        mask &= table[name].astype(str).isin([str(v) for v in values])
    return table[mask]


def positions(table, config):
    """
    The kept rows as ``track`` (text), ``when`` (UTC datetime), ``lon``,
    ``lat``, sorted by track and time; rows with no time or place dropped.
    """
    f = config['Position Fields']
    table = kept(table, config['Keep Rows'])
    out = pd.DataFrame({
        'track': table[f['track']].astype(str).str.strip(),
        'when': pd.to_datetime(table[f['time']], utc=True, format='ISO8601', errors='coerce'),
        'lon': pd.to_numeric(table[f['longitude']], errors='coerce'),
        'lat': pd.to_numeric(table[f['latitude']], errors='coerce'),
    }).dropna()
    return out.sort_values(['track', 'when'], kind='stable').reset_index(drop=True)


################################################################################
## GEOMETRY
################################################################################

def wrap(lon):
    """Longitudes into [-180, 180)."""
    return (np.asarray(lon, dtype=float) + 180.0) % 360.0 - 180.0


def median_lon(lons):
    """The median longitude, taken round the first, so values either side of 180° stay near it."""
    lons = np.asarray(lons, dtype=float)
    return float(wrap(np.median(lons[0] + wrap(lons - lons[0]))))


def step_km(lon, lat):
    """Great-circle km between each position and the next."""
    lon, lat = np.radians(np.asarray(lon, dtype=float)), np.radians(np.asarray(lat, dtype=float))
    h = (np.sin(np.diff(lat) / 2) ** 2
         + np.cos(lat[:-1]) * np.cos(lat[1:]) * np.sin(np.diff(lon) / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.minimum(h, 1.0)))


def linestring(lon, lat, decimals):
    """WKT for a LineString, longitude first."""
    return 'LINESTRING (%s)' % ', '.join('%s %s' % (number(x, decimals), number(y, decimals)) for x, y in zip(lon, lat))


def number(v, decimals):
    """``150.07`` -> ``'150.07'``; ``-37.0`` -> ``'-37'``; no ``-0``."""
    v = round(float(v), decimals) + 0.0
    return str(int(v)) if v == int(v) else repr(v)


################################################################################
## LINES
################################################################################

def daily(points):
    """One position per track per day: the median of the day's positions."""
    points = points.assign(day=points['when'].dt.floor('D'))
    out = points.groupby(['track', 'day'], sort=True).agg(
        when=('when', 'first'), lon=('lon', median_lon), lat=('lat', 'median'))
    return out.reset_index(level='day', drop=True).reset_index()


def period_of(when, start_month):
    """
    Each time's period: '' when ``start_month`` is 0; the year when it is
    1; else ``'2009–2010'`` for a year starting in ``start_month`` 2009.
    """
    if not start_month:
        return pd.Series('', index=when.index)
    first = when.dt.year - (when.dt.month < start_month)
    return first.astype(str) if start_month == 1 else first.astype(str) + '–' + (first + 1).astype(str)


def lines(table, config):
    """
    The lines table: one row per track (and period), in ``LINE_COLUMNS``,
    as text, sorted by track and period.

    Returns
    -------
    lines : pandas.DataFrame
    stats : dict
        Rows read and kept (with a time and place), positions used (after
        thinning), tracks, lines made, and lines dropped as shorter than
        Min Km or with one position.
    """
    found = positions(table, config)
    pts = daily(found) if config['One Position A Day'] else found
    pts['period'] = period_of(pts['when'], int(config['Year Start Month']))
    rows, short = [], 0
    for (track, period), g in pts.groupby(['track', 'period'], sort=True):
        km = float(step_km(g['lon'], g['lat']).sum()) if len(g) > 1 else 0.0
        if len(g) < 2 or km < config['Min Km']:
            short += 1
            continue
        days = (g['when'].iloc[-1].normalize() - g['when'].iloc[0].normalize()).days + 1
        under = config['Dashed Under Days']
        rows.append({
            'label': '%s, %s' % (track, period) if period else track,
            'wkt': linestring(g['lon'], g['lat'], config['Coordinate Decimals']),
            'size': str(int(round(km))),
            'time': g['when'].iloc[0].strftime('%Y-%m-%d'),
            'dashed': 'Y' if under and days < under else '',
            'source': config['Source'],
            'track': track, 'period': period,
            'start': g['when'].iloc[0].strftime('%Y-%m-%d'), 'end': g['when'].iloc[-1].strftime('%Y-%m-%d'),
            'days': str(days), 'positions': str(len(g)),
        })
    stats = {'# of Rows': len(table), '# of Rows Kept': len(found), '# of Positions Used': len(pts),
             '# of Tracks': int(pts['track'].nunique()), '# of Lines': len(rows), '# Lines Dropped As Short': short}
    return pd.DataFrame(rows, columns=LINE_COLUMNS), stats


def read_positions(path):
    """A CSV (gzipped or not) of positions, every column as text."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def main(positions_path, config_path, out_path):
    """Read positions and a config; write the lines CSV."""
    config = read_config(Path(config_path).read_text(encoding='utf-8'))
    out, stats = lines(read_positions(positions_path), config)
    out.to_csv(out_path, index=False)
    print(json.dumps(stats))
    return out, stats


################################################################################
## BREW, OR THE COMMAND LINE
################################################################################

if inputs is not None:
    brew_config = read_config(*[t for t in inputs.list if str(t).strip()])
    brew_table = inputs.tables[0] if getattr(inputs, 'tables', None) else inputs.table
    brew_lines, brew_stats = lines(brew_table, brew_config)
    outputs.table = brew_lines
    outputs.string = json.dumps({**brew_stats, 'Config': brew_config}, indent=4, ensure_ascii=False)
    print('%d lines from %d tracks' % (brew_stats['# of Lines'], brew_stats['# of Tracks']))
elif __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('usage: python positions_to_lines.py POSITIONS.csv[.gz] CONFIG.json OUT.csv')
    main(*sys.argv[1:])
