"""
Read a USGS earthquake GeoJSON summary feed into a table (Brewlytics Python
Script functional).

The script downloads one of the USGS real-time feeds and returns one row per
event, with the columns a Bubble Map, or any analytic before it, needs:
location, magnitude, depth, time in UTC, type, alert level and links. It
replaces the data half of the 2020 USGS class script, whose plot half is now
the d3 Bubble Map.

Inputs
------
inputs.list : list of str
    JSON objects, merged in order: the configuration. It can be the whole
    model's configuration, shared with the Bubble Map: this script reads
    only the two keys below and passes the rest on.

    Feed : str, optional
        ``<magnitude>_<period>``: magnitude ``all``, ``1.0``, ``2.5``, ``4.5``
        or ``significant``; period ``hour``, ``day``, ``week`` or ``month``.
        Default ``all_day``.
    Feed URL : str, optional
        A full feed URL instead of Feed (any GeoJSON feed, or a saved copy,
        gzipped or not).

Outputs
-------
outputs.table : pandas.DataFrame
    One row per event, newest first, every value as text:

    id, title, short_title, longitude, latitude, depth_km, magnitude, mag_type, time
    (ISO 8601 UTC, ``Z``), type (``earthquake``, ``quarry blast``...),
    place, alert (PAGER: green, yellow, orange, red or blank), tsunami
    (``1`` if a tsunami message was issued), felt (reports), sig
    (significance 0-1000), status (``automatic`` or ``reviewed``), url,
    detail (one line for a popup: ``Depth 10.0 km · mww · USGS impact
    alert: green``, leaving out what the feed doesn't give).
    Magnitude is blank when the feed gives none. ``short_title`` drops the
    distance and direction from the title: ``M 6.8 - 105 km NE of Lospalos,
    Timor Leste`` becomes ``M 6.8 · Lospalos, Timor Leste``. A title in
    another form is kept whole.
outputs.string : str
    The configuration (JSON), passed on for the next script's List input,
    with two keys set from this run:

    ICOD : str
        The time the USGS generated the feed (ISO 8601 UTC): the
        information cut-off date. It replaces any ICOD given.
    Feed Stats : dict
        The feed's title, URL and generation time (UTC), event counts,
        events by type and the magnitude range.

Notes
-----
Feeds: https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php
USGS data are in the public domain.
"""

from brewlytics import *

## for more information see the associated markdown file (info button)
## Or use help('brewlytics') to see help documentation in the print output

################################################################################
##
## USGS EARTHQUAKE FEED TO TABLE
##
################################################################################
## CHANGE LOG
##==============================================================================
## 2020-04-01 - Initial code (Brewlytics Python Class 01): feed -> matplotlib map
## 2026-12-02 - Refresh: feed -> typed table for analytics and the d3 Point Map;
##              one id per event, times in UTC, events without a magnitude kept
## 2026-12-03 - detail column (depth, magnitude type, PAGER alert) for map popups
## 2026-12-03 - every column is text: brew's parquet output failed on numbers
##              mixed with blanks (magnitude)
## 2026-12-03 - outputs.string passes the configuration on, with ICOD from the
##              feed and the Feed Stats, for the Point Map's List input
## 2026-12-05 - docs: the Point Map is now the Bubble Map, its d3 name
##
################################################################################
################################################################################

import gzip
import json
import re
import urllib.request
from collections import Counter
from datetime import datetime, timezone

import pandas as pd

################################################################################
## SET RUN-TIME ENVIRONMENTAL VARIABLES
################################################################################

FEED_URL = 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/%s.geojson'
MAGNITUDES = ['all', '1.0', '2.5', '4.5', 'significant']
PERIODS = ['hour', 'day', 'week', 'month']
USER_AGENT = 'brewlytics-usgs-feed/1.0'

## USGS titles: "M 6.8 - 105 km NE of Lospalos, Timor Leste", "M 1.2 Quarry Blast - 1 km N of ...",
## "M 5.1 - southern Mid-Atlantic Ridge". Groups: magnitude (and event type), place.
TITLE = re.compile(r'^(M -?\d+(?:\.\d+)?(?: [A-Za-z][A-Za-z ]*?)?) - (?:\d+(?:\.\d+)? km [NSEW]{1,3} of )?(.+)$')
COLUMNS = ['id', 'title', 'short_title', 'longitude', 'latitude', 'depth_km', 'magnitude', 'mag_type', 'time', 'type',
           'place', 'alert', 'tsunami', 'felt', 'sig', 'status', 'url', 'detail']

################################################################################
## FUNCTIONS
################################################################################

def read_model_data(json_strings):
    """Merge the model's JSON configuration strings into one dict; a later key wins."""
    md = dict()
    for s in json_strings:
        md.update(json.loads(s))
    return md


def feed_url(md):
    """
    The feed to read: Feed URL if given, otherwise the URL for Feed.

    Raises
    ------
    ValueError
        If Feed isn't ``<magnitude>_<period>`` from the lists above.
    """
    if str(md.get('Feed URL') or '').strip():
        return str(md['Feed URL']).strip()
    feed = str(md.get('Feed') or 'all_day').strip()
    magnitude, _, period = feed.rpartition('_')
    if magnitude not in MAGNITUDES or period not in PERIODS:
        raise ValueError('Feed must be <magnitude>_<period>, magnitude one of %s, period one of %s; not %r'
                         % (MAGNITUDES, PERIODS, feed))
    return FEED_URL % feed


def read_feed(url):
    """Download (or open, for a ``file:`` URL) a GeoJSON feed, gzipped or not, and parse it."""
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        body = response.read()
    if body[:2] == b'\x1f\x8b':                  # a saved .gz copy
        body = gzip.decompress(body)
    return json.loads(body.decode('utf-8'))


def utc_iso(milliseconds):
    """Epoch milliseconds -> ``YYYY-MM-DDTHH:MM:SSZ`` in UTC."""
    return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def short_title(title):
    """``'M 6.8 · Lospalos, Timor Leste'`` from a USGS title; any other title unchanged."""
    m = TITLE.match(title or '')
    return '%s \u00b7 %s' % m.groups() if m else (title or '')


def detail_text(depth, mag_type, alert):
    """``'Depth 10.0 km · mww · USGS impact alert: green'``; parts the feed doesn't give are left out."""
    parts = ['Depth %.1f km' % depth if depth is not None else '',
             mag_type or '',
             'USGS impact alert: %s' % alert if alert else '']
    return ' \u00b7 '.join(p for p in parts if p)


def text(value):
    """The value as text; ``''`` for None. Brew stores a column as one type, so a number column with a blank can't stay numeric."""
    return '' if value is None else str(value)


def feed_table(feed):
    """
    One row per feature of a USGS GeoJSON feed, newest first.

    Parameters
    ----------
    feed : dict
        The parsed feed.

    Returns
    -------
    pandas.DataFrame
        Columns ``COLUMNS``, every value text (as CSV to Table gives it); missing values are blank.
    """
    rows = []
    for f in feed['features']:
        p = f['properties']
        lon, lat, depth = (f['geometry']['coordinates'] + [None, None, None])[:3]
        rows.append({'id': f['id'], 'title': p['title'], 'short_title': short_title(p['title']),
                     'longitude': text(lon), 'latitude': text(lat),
                     'depth_km': text(depth), 'magnitude': text(p['mag']), 'mag_type': text(p['magType']),
                     'time': utc_iso(p['time']), 'type': text(p['type']), 'place': text(p['place']),
                     'alert': text(p['alert']), 'tsunami': text(p['tsunami']), 'felt': text(p['felt']),
                     'sig': text(p['sig']), 'status': text(p['status']), 'url': text(p['url']),
                     'detail': detail_text(depth, p['magType'], p['alert'])})
    table = pd.DataFrame(rows, columns=COLUMNS)
    return table.sort_values(['time', 'id'], ascending=[False, True]).reset_index(drop=True)


def feed_stats(feed, url, table):
    """Feed Stats: the feed's own metadata plus counts and the magnitude range."""
    mags = [float(m) for m in table['magnitude'] if m != '']
    return {'Feed': feed['metadata'].get('title', ''),
            'Feed URL': url,
            'Generated (UTC)': utc_iso(feed['metadata']['generated']),
            '# of Events': len(table),
            '# Without Magnitude': len(table) - len(mags),
            'Events by Type': dict(Counter(table['type']).most_common()),
            'Magnitude Range': [min(mags), max(mags)] if mags else []}

def passed_on(md, stats):
    """The configuration for the next script: ``md`` with ICOD set to the feed's generation time, and the Feed Stats."""
    return {**md, 'ICOD': stats['Generated (UTC)'], 'Feed Stats': stats}

################################################################################
## MODEL DATA
################################################################################

md = read_model_data(inputs.list)
url = feed_url(md)

################################################################################
## BODY
################################################################################

feed = read_feed(url)
quakes = feed_table(feed)
stats = feed_stats(feed, url, quakes)

################################################################################
## OUTPUTS
################################################################################

outputs.table = quakes
outputs.string = json.dumps(passed_on(md, stats), indent=4, ensure_ascii=False)

################################################################################
## SUMMARY
################################################################################

print('%s: %d events, generated %s' % (stats['Feed'], stats['# of Events'], stats['Generated (UTC)']))
print('By type: %s' % stats['Events by Type'])
print('Magnitude range: %s' % stats['Magnitude Range'])
