"""
Build a d3.js map page from a table of points (Brewlytics Python Script
functional).

The script reads a table of located points, checks it, summarises it, and
writes one self-contained interactive HTML page: a world basemap with one
circle per point, sized by a value and coloured by kind. Optional layers add
reference points (small grey triangles), areas of interest (outlined
polygons) and reference lines. The page has CSS, JavaScript and data inline; d3, topojson-client
and the basemap are loaded from a CDN.

Inputs
------
inputs.tables : list of pandas.DataFrame
    Up to four tables, in the order the Table Roles parameter gives
    (default ``["points", "context", "areas", "lines"]``). Only ``points`` is
    required. Column names below are the defaults; the Schema parameter maps
    them to other names.

    points : one row per point
        label : str
            The point's name.
        longitude, latitude : str or float
            WGS-84 decimal degrees. Rows that are blank, not a number, or out
            of range are left off the map and counted by reason.
        size : str or float, optional
            The value the circle's area shows. Blank means the smallest
            circle.
        time : str, optional
            A year, ``YYYY-MM``, ``YYYY-MM-DD`` or ISO date-time (offsets are
            converted to UTC). With times, the page gets a time brush.
        kind : str, optional
            Category for the colour, with a chip to show or hide it.
        emphasis : str, optional
            ``Y`` or blank. Emphasised points get a ring and a label: use it
            for whatever an earlier step flagged.
        detail, source : str, optional
            Text for the tooltip and table; ``source`` is an absolute http(s)
            URL.
        short : str, optional
            A shorter name for the label on the map; the popup and table keep
            ``label``. Blank means ``label``.
        shade : str or float, optional
            A number that sets the circle's colour through the Shade
            parameter's classes (e.g. depth). Blank is drawn grey.
    context : one row per reference point, optional
        label, longitude, latitude, and optional detail, source.
    areas : one row per area of interest, optional
        label, and wkt: a ``POLYGON`` or ``MULTIPOLYGON`` in WKT, longitude
        first.
    lines : one row per reference line, optional
        label, and wkt: a ``LINESTRING`` or ``MULTILINESTRING`` in WKT,
        longitude first. Drawn as thin lines under the points, e.g.
        boundaries or routes.
inputs.table : pandas.DataFrame
    Used as the points table when ``inputs.tables`` is empty.
inputs.list : list of str
    JSON objects, merged in order. One string holding the whole
    configuration works, and so does one string per parameter.

    Map Title : str
        Page title. It can say what the data shows: ``{n}`` becomes the
        number of points on the map (with thousands separators) and
        ``{largest}`` the largest point's label, e.g. ``"{n} sites; the
        busiest: {largest}"``. A line break starts a new line, shown as a
        lighter subtitle.
    Page Title : str, optional
        The name in the browser tab and bookmarks; keep it short, as tabs
        cut long names off. ``{n}`` and ``{largest}`` work as in Map Title.
        Default: Map Title's first line.
    Map Filename : str
        Output file name; spaces become ``_`` and the extension is forced to
        ``.html``.
    Data Sources : str or dict, optional
        JSON ``{"label": "url", ...}``, shown as links under the title.
    Table Roles : str or list, optional
        What each wired table is, in wiring order; default
        ``["points", "context", "areas", "lines"]``.
    Schema : str or dict, optional
        Which of your columns fills each field, per table::

            {"points": {"label": "name", "size": "value"},
             "context": {"label": "name"},
             "areas": {"wkt": "geometry"},
             "tooltip": ["owner"]}

        A string names a column; any other value (``true``, a number, or
        ``{"value": "text"}``) is a constant for every row. ``tooltip`` lists
        extra points columns shown in the tooltip.
    Size Label : str, optional
        What ``size`` measures, for the legend and tooltip. Default ``Size``.
    Size Scale : str, optional
        ``area`` (default): circle area grows with the value.
        ``exponential``: area grows with ``Size Base`` to the power of the
        value, for values that are already logarithms.
    Size Base : float, optional
        Base for the exponential scale. Default 2.
    Highlight Largest : bool, optional
        A bold label on the largest point shown, placed before any other
        label. Default true.
    Point Colour : str, optional
        Colour of points without a kind. Default ``#e31a1c``.
    Kind Colours : str or dict, optional
        ``{"kind": "#rrggbb"}``; other kinds take ColorBrewer Dark2.
    Lines Label : str, optional
        Name of the lines layer's chip. Default ``Lines``.
    ICOD : str, optional
        Information cut-off date: when the data were current, e.g. when a
        feed was pulled. An ISO date or date-time (converted to UTC); shown
        first in the header and in downloads.
    Context Label : str, optional
        Legend name of the context layer. Default ``Context``.
    Basemap : str, optional
        ``land`` or ``countries`` (with borders) and the finest scale to
        sharpen to as the reader zooms in: ``land-10m`` (default),
        ``land-50m``, ``land-110m``, ``countries-10m``, ``countries-50m``,
        ``countries-110m``; or ``none``. The page opens on 1:110m and loads
        1:50m and 1:10m only when zoomed in that far.
    Projection : str, optional
        ``Equirectangular`` (default), ``Equal Earth`` or ``Natural Earth``.
    Latitude Range : str or list, optional
        ``[south, north]`` in degrees: the band of latitudes the map shows.
        Default ``[-60, 90]``, which leaves out Antarctica; ``[-90, 90]``
        shows the whole globe. Points outside the band are counted.
    Minimum Size : float, optional
        Points with a smaller size are left off the map and counted; points
        without a size are kept. The page states the filter under the
        title. Default: no filter.
    Minimum Size Note : str, optional
        Why the filter, after that statement. ``{n}`` in the note is
        replaced by the count left out, and the note then replaces the
        standard "*n* smaller points are below this threshold" sentence.
    Minimum Size Reason : str, optional
        The longer why, kept off the page until the reader clicks *Why?*
        after the note; the snapshot prints it in full.
    Point Noun : str or list, optional
        What a point is, for counts on the page: ``"site"`` or
        ``["person", "people"]``. Default ``point``.
    Center Longitude : float, optional
        The longitude in the middle of the map when the page opens, -180 to
        180; e.g. 150 puts the Pacific in one piece. Default 0. Readers can
        drag sideways to spin the map round from there.
    Flag Label : str, optional
        What a flag (``emphasis``) means, e.g. ``M 6.0+``; shown with the
        flagged count.
    Shade : str or dict, optional
        Colour classes for the ``shade`` field, e.g. by depth::

            {"label": "Depth", "unit": "km", "breaks": [70, 300],
             "colours": ["#a50f15", "#ef3b2c", "#fc9272"],
             "names": ["shallow", "intermediate", "deep"]}

        With a Shade, colour shows the class instead of the kind, and a key
        appears above the map. An optional ``"dark"`` list, one colour per
        class, replaces ``colours`` in dark mode, for colours that are too
        dark to read against a dark map.
    Glossary : str or dict, optional
        ``{"term": "explanation", ...}``. Where a term appears as a whole
        word in a popup's ``detail`` or as a tooltip column name, it becomes
        a link that opens a second popup with the explanation.

Outputs
-------
outputs.string : str
    Map Stats (JSON): ``{"Overall Stats": {...}, "Parameters": {...}}``.
outputs.table : pandas.DataFrame
    Map Table: one row per kind (Kind, Points, Emphasised, Min Size, Max
    Size, First, Last), most points first.
outputs.resource : str
    Map: file name of the downloadable d3 page.

Raises
------
ValueError
    If a parameter or Schema entry is unknown, a required column is
    missing, a time can't be read, or an area isn't a polygon in WKT.

Notes
-----
Areas are tested on longitude and latitude as plane coordinates, so an area
that crosses the 180th meridian should be given as two polygons.
"""

from brewlytics import *

## for more information see the associated markdown file (info button)
## Or use help('brewlytics') to see help documentation in the print output

################################################################################
##
## D3.JS BUBBLE MAP
##
################################################################################
## CHANGE LOG
##==============================================================================
## 2026-12-02 - Initial code: points table (+ optional context points and
##              areas) -> self-contained d3 map page
## 2026-12-05 - Renamed from Point Map to Bubble Map, after its d3 name; the
##              basemap sharpens from 1:110m to 1:50m and 1:10m (new default)
##              as the reader zooms in
## 2026-12-05 - 1:110m land is never culled: just past 1x, small islands
##              inside the frame were skipped
##
################################################################################
################################################################################

import html
import json
import math
import os
import re
import urllib.parse
from collections import Counter
from datetime import datetime, timezone

import pandas as pd
import shapely.wkt
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, mapping
from shapely.geometry.polygon import orient

################################################################################
################################################################################
## SET RUN-TIME ENVIRONMENTAL VARIABLES
################################################################################
################################################################################

D3_VERSION = '7.9.0'
D3_URL = 'https://cdn.jsdelivr.net/npm/d3@%s/dist/d3.min.js' % D3_VERSION
TOPOJSON_URL = 'https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/dist/topojson-client.min.js'
WORLD_ATLAS_URL = 'https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/%s.json'

BASEMAPS = ['land-10m', 'land-50m', 'land-110m', 'countries-10m', 'countries-50m', 'countries-110m', 'none']
## Natural Earth scales, coarse to fine, and the zoom at which each takes over (1 = the whole map)
BASEMAP_SCALES = [('110m', 1), ('50m', 1.5), ('10m', 3)]
PROJECTIONS = {'Equirectangular': 'geoEquirectangular', 'Equal Earth': 'geoEqualEarth',
               'Natural Earth': 'geoNaturalEarth1'}
SIZE_SCALES = ['area', 'exponential']

FIELDS = {'points': ['label', 'longitude', 'latitude', 'size', 'time', 'kind', 'emphasis', 'detail', 'source',
                      'short', 'shade'],
          'context': ['label', 'longitude', 'latitude', 'detail', 'source'],
          'areas': ['label', 'wkt'],
          'lines': ['label', 'wkt']}
REQUIRED = {'points': ['label', 'longitude', 'latitude'],
            'context': ['label', 'longitude', 'latitude'],
            'areas': ['label', 'wkt'],
            'lines': ['label', 'wkt']}
SCHEMA_KEYS = ['points', 'context', 'areas', 'lines', 'tooltip']
DEFAULT_ROLES = ['points', 'context', 'areas', 'lines']

## Why a row isn't on the map; the keys of 'Not Mapped by Reason'
BLANK = 'Blank coordinate'
NOT_A_NUMBER = 'Not a number'
OUT_OF_RANGE = 'Out of range'

YEAR = re.compile(r'^(\d{1,4})(?:\.0+)?$')          # 1610, or 1610.0 from a numeric column
MONTH = re.compile(r'^(\d{1,4})-(\d{2})$')           # 1610-01

################################################################################
################################################################################
## FUNCTIONS
################################################################################
################################################################################

def read_model_data(json_strings):
    """
    Merge the model's JSON configuration strings into one dict.

    Parameters
    ----------
    json_strings : iterable of str
        JSON objects: the whole configuration in one string, or one string
        per parameter.

    Returns
    -------
    dict
        All parameters; a later string overrides an earlier key.
    """
    md = dict()
    for s in json_strings:
        md.update(json.loads(s))
    return md


def as_json(value, empty):
    """
    Read a structured parameter that may arrive parsed or as JSON text.

    Parameters
    ----------
    value : dict, list, str or None
        The parameter value.
    empty : dict or list
        Returned when ``value`` is None or blank.

    Returns
    -------
    dict or list
        ``value`` itself, the parsed JSON, or ``empty``.
    """
    if isinstance(value, (dict, list)):
        return value
    if value is None or str(value).strip() == '':
        return empty
    return json.loads(value)


def as_bool(value, default=False):
    """
    Read a True/False value that may arrive as a bool or a string.

    Parameters
    ----------
    value : bool, str or None
        ``True``/``False`` or text such as ``'true'``, ``'1'``, ``'yes'``, ``'Y'``.
    default : bool, default False
        Returned when ``value`` is None or blank.

    Returns
    -------
    bool
        True for ``true``, ``1``, ``yes`` or ``y`` (any case).
    """
    if value is None or str(value).strip() == '':
        return default
    return str(value).strip().lower() in ('true', '1', 'yes', 'y')


def choice(value, options, name, default):
    """
    Read a parameter that must be one of a few values.

    Parameters
    ----------
    value : str or None
        The parameter; None or blank means ``default``.
    options : list of str
        The allowed values.
    name : str
        The parameter's name, for the error message.
    default : str
        The value when none is given.

    Returns
    -------
    str
        One of ``options``.

    Raises
    ------
    ValueError
        If ``value`` isn't one of ``options``.
    """
    text = default if value is None or str(value).strip() == '' else str(value).strip()
    if text not in options:
        raise ValueError('%s must be one of %s, not %r' % (name, options, value))
    return text


def basemap_levels(basemap):
    """
    The basemaps the page loads as the reader zooms in, coarse to fine.

    Returns
    -------
    list of dict
        ``{"url": ..., "zoom": ...}`` from 1:110m up to the scale ``basemap``
        names; empty for ``none``.
    """
    if basemap == 'none':
        return []
    layer, finest = basemap.rsplit('-', 1)
    scales = [s for s, _ in BASEMAP_SCALES]
    return [{'url': WORLD_ATLAS_URL % ('%s-%s' % (layer, scale)), 'zoom': zoom}
            for scale, zoom in BASEMAP_SCALES[:scales.index(finest) + 1]]


def html_filename(name):
    """
    Turn the Map Filename parameter into an ``.html`` file name.

    Parameters
    ----------
    name : str
        Requested file name, with or without an extension.

    Returns
    -------
    str
        Name with spaces replaced by ``_`` and the extension forced to
        ``.html``, e.g. ``'My Map.png'`` -> ``'My_Map.html'``.
    """
    stem = os.path.splitext(name.strip().replace(' ', '_'))[0]
    return '%s.html' % stem


def strip_cv_types(df):
    """
    Remove Brewlytics column-type suffixes and normalise cell text.

    Parameters
    ----------
    df : pandas.DataFrame
        Table as delivered by brew, e.g. with a column ``'label{string}'``.

    Returns
    -------
    pandas.DataFrame
        Copy with columns renamed (``'label{string}'`` -> ``'label'``),
        missing values as ``''``, and every cell as trimmed text.
    """
    out = df.copy()
    out.columns = [column_name.split('{')[0] for column_name in out.columns]
    ## object first: filling '' into an all-blank (float) column is an error in later pandas
    return out.astype(object).fillna('').astype(str).apply(lambda c: c.str.strip())


def read_roles(value, n_tables):
    """
    Read the Table Roles parameter.

    Parameters
    ----------
    value : list, str or None
        Roles in wiring order; None or blank means ``DEFAULT_ROLES``.
    n_tables : int
        How many tables are wired.

    Returns
    -------
    list of str
        One role per wired table.

    Raises
    ------
    ValueError
        If a role is unknown or repeated, there are more tables than roles,
        or no table is the points table.
    """
    roles = as_json(value, list(DEFAULT_ROLES))
    roles = [roles] if isinstance(roles, str) else [str(r) for r in roles]
    unknown = sorted(set(roles) - set(DEFAULT_ROLES))
    if unknown or len(set(roles)) != len(roles):
        raise ValueError('Table Roles must be distinct, from %s; got %s' % (DEFAULT_ROLES, roles))
    if n_tables > len(roles):
        raise ValueError('%d tables are wired but Table Roles names %d: %s' % (n_tables, len(roles), roles))
    roles = roles[:n_tables]
    if 'points' not in roles:
        raise ValueError('Table Roles %s has no "points" table' % roles)
    return roles


def read_schema(value):
    """
    Read and check the Schema parameter.

    Parameters
    ----------
    value : dict, str or None
        The Schema parameter; None or blank means the default column names.

    Returns
    -------
    dict
        ``points``, ``context`` and ``areas`` (``{field: column name or
        constant}``) and ``tooltip`` (list of column names).

    Raises
    ------
    ValueError
        Naming unknown keys or fields, required fields mapped to something
        other than a column name, or constants without a value.
    """
    schema = as_json(value, {})
    problems = ['unknown Schema keys: %s' % sorted(set(schema) - set(SCHEMA_KEYS))]
    out = {}
    for role in DEFAULT_ROLES:
        mapping_ = as_json(schema.get(role), {})
        problems += ['unknown %s fields: %s' % (role, sorted(set(mapping_) - set(FIELDS[role]))),
                     '%s must name a column: %s' % (role, [f for f in REQUIRED[role]
                                                           if not isinstance(mapping_.get(f, f), str)]),
                     '%s constants need a "value": %s' % (role, sorted(f for f, v in mapping_.items()
                                                                       if isinstance(v, dict) and 'value' not in v))]
        out[role] = mapping_
    problems = [p for p in problems if not p.endswith('[]')]
    if problems:
        raise ValueError('Schema: ' + '; '.join(problems) + '. Fields are %s.' % FIELDS)
    tooltip = schema.get('tooltip') or []
    out['tooltip'] = [tooltip] if isinstance(tooltip, str) else list(tooltip)
    return out


def select_columns(table, mapping_, role):
    """
    Rename a table's columns to the script's field names.

    Parameters
    ----------
    table : pandas.DataFrame
        One of the input tables, after ``strip_cv_types``.
    mapping_ : dict
        ``{field: column name or constant}`` from the Schema.
    role : str
        ``points``, ``context`` or ``areas``.

    Returns
    -------
    pandas.DataFrame
        Every field of the role as text: mapped, found under its default
        name, or blank.

    Raises
    ------
    ValueError
        Naming the mapped or required columns the table doesn't have.
    """
    out = pd.DataFrame(index=table.index)
    missing = []
    for field in FIELDS[role]:
        spec = mapping_.get(field, field)
        if isinstance(spec, str):
            if spec in table.columns:
                out[field] = table[spec]
            elif field in mapping_ or field in REQUIRED[role]:
                missing.append(spec)
            else:
                out[field] = ''
        else:
            value = spec['value'] if isinstance(spec, dict) else spec
            out[field] = '' if value is None else str(value)
    if missing:
        raise ValueError('The %s table has no column %s. It has: %s' % (role, missing, list(table.columns)))
    return out[FIELDS[role]]


def read_coordinates(values, limit):
    """
    Read one coordinate column as numbers, and say why any value can't be used.

    Parameters
    ----------
    values : pandas.Series of str
        The column as text.
    limit : float
        The largest allowed absolute value: 90 for latitude, 180 for longitude.

    Returns
    -------
    numbers : pandas.Series of float
        The values as numbers; NaN where a value can't be used.
    reasons : pandas.Series of str
        ``''`` for a usable value, otherwise ``BLANK``, ``NOT_A_NUMBER`` or
        ``OUT_OF_RANGE``.
    """
    numbers = pd.to_numeric(values.where(values != '', None), errors='coerce').astype(float)
    finite = numbers.apply(lambda x: math.isfinite(x) if x == x else False)
    reasons = pd.Series('', index=values.index, dtype=object)
    reasons[values == ''] = BLANK
    reasons[(values != '') & ~finite] = NOT_A_NUMBER
    reasons[finite & (numbers.abs() > limit)] = OUT_OF_RANGE
    return numbers.where(reasons == ''), reasons


def locate(rows):
    """
    Keep the rows with usable coordinates.

    Parameters
    ----------
    rows : pandas.DataFrame
        From ``select_columns``, with text ``longitude`` and ``latitude``.

    Returns
    -------
    located : pandas.DataFrame
        The usable rows, with ``longitude`` and ``latitude`` as floats.
    dropped : dict
        ``{reason: count}`` for the rows left out; latitude is checked first.
    """
    lat, lat_why = read_coordinates(rows['latitude'], 90)
    lon, lon_why = read_coordinates(rows['longitude'], 180)
    why = lat_why.where(lat_why != '', lon_why)
    out = rows.copy()
    out['latitude'], out['longitude'] = lat, lon
    counts = why[why != ''].value_counts()
    return out[why == ''], {r: int(counts[r]) for r in (BLANK, NOT_A_NUMBER, OUT_OF_RANGE) if r in counts}


def read_sizes(values):
    """
    Read the ``size`` column.

    Parameters
    ----------
    values : pandas.Series of str
        The column as text.

    Returns
    -------
    list
        Floats; None where the value is blank or not a finite number.
    """
    numbers = pd.to_numeric(values.where(values != '', None), errors='coerce').astype(float)
    return [float(v) if math.isfinite(v) else None for v in numbers]


def parse_time(text):
    """
    Read one time value.

    Parameters
    ----------
    text : str
        A year, ``YYYY-MM``, ``YYYY-MM-DD`` or ISO date-time.

    Returns
    -------
    iso : str
        ``YYYY-MM-DD`` (padded to 4-digit years), with ``THH:MM:SS`` in UTC
        for a date-time. Sortable as text.
    precision : str
        ``year``, ``month``, ``day`` or ``datetime``; how the page prints it.

    Raises
    ------
    ValueError
        If the text is none of those.
    """
    text = str(text).strip()
    m = YEAR.match(text)
    if m:
        return '%04d-01-01' % int(m.group(1)), 'year'
    m = MONTH.match(text)
    if m and 1 <= int(m.group(2)) <= 12:
        return '%04d-%s-01' % (int(m.group(1)), m.group(2)), 'month'
    if len(text) == 10:
        t = datetime.strptime(text, '%Y-%m-%d')
        return '%04d-%02d-%02d' % (t.year, t.month, t.day), 'day'
    t = datetime.fromisoformat(text.replace('Z', '+00:00'))
    if t.tzinfo is not None:
        t = t.astimezone(timezone.utc)
    ## built by hand: strftime('%Y') doesn't pad years below 1000 on every platform
    return '%04d-%02d-%02dT%02d:%02d:%02d' % (t.year, t.month, t.day, t.hour, t.minute, t.second), 'datetime'


def read_times(points):
    """
    Parse the ``time`` column; blank times stay blank.

    Parameters
    ----------
    points : pandas.DataFrame
        Points with a text ``time`` column.

    Returns
    -------
    pandas.DataFrame
        Copy with ``time`` as ISO text and a ``precision`` column.

    Raises
    ------
    ValueError
        Naming every point whose time can't be read.
    """
    parsed, bad = [], []
    for label, text in zip(points['label'], points['time']):
        if text == '':
            parsed.append(('', ''))
            continue
        try:
            parsed.append(parse_time(text))
        except ValueError:
            parsed.append(('', ''))
            bad.append('%s (%r)' % (label, text))
    if bad:
        raise ValueError('time must be a year, YYYY-MM, YYYY-MM-DD or ISO date-time: %s' % '; '.join(bad))
    out = points.copy()
    out['time'] = [p[0] for p in parsed]
    out['precision'] = [p[1] for p in parsed]
    return out


def show_time(iso, precision):
    """
    Print an ISO time at its own precision.

    Parameters
    ----------
    iso : str
        From ``parse_time``.
    precision : str
        ``year``, ``month``, ``day`` or ``datetime``.

    Returns
    -------
    str
        ``'1610'``, ``'1610-03'``, ``'1610-03-02'`` or ``'2024-01-08 14:03:00'``
        (UTC).
    """
    if precision == 'year':
        return str(int(iso[:4]))
    if precision == 'month':
        return '%d-%s' % (int(iso[:4]), iso[5:7])
    if precision == 'day':
        return '%d-%s' % (int(iso[:4]), iso[5:10])
    return '%d-%s' % (int(iso[:4]), iso[5:].replace('T', ' '))


def first_and_last(points):
    """``show_time`` of the earliest and latest timed point; ``['', '']`` if none."""
    timed = points[points['time'] != ''].sort_values(['time', 'label'])
    if timed.empty:
        return ['', '']
    return [show_time(r.time, r.precision) for r in (timed.iloc[0], timed.iloc[-1])]


def read_lines(rows):
    """
    Read the lines table's WKT.

    Parameters
    ----------
    rows : pandas.DataFrame
        From ``select_columns`` for ``lines``.

    Returns
    -------
    list of (str, shapely geometry)
        Label and line.

    Raises
    ------
    ValueError
        Naming every line whose WKT isn't a LINESTRING or MULTILINESTRING.
    """
    lines, bad = [], []
    for label, text in zip(rows['label'], rows['wkt']):
        try:
            geom = shapely.wkt.loads(text)
        except Exception:
            geom = None
        if isinstance(geom, (LineString, MultiLineString)) and not geom.is_empty:
            lines.append((label, geom))
        else:
            bad.append(label)
    if bad:
        raise ValueError('lines wkt must be a LINESTRING or MULTILINESTRING (longitude first): %s' % bad[:20])
    return lines


def rounded(coords, places=4):
    """GeoJSON coordinates rounded to ``places`` decimals (about 10 m at 4), to keep the page small."""
    if isinstance(coords, (int, float)):
        return round(coords, places)
    return [rounded(c, places) for c in coords]


def read_areas(rows):
    """
    Read the areas table's WKT.

    Parameters
    ----------
    rows : pandas.DataFrame
        From ``select_columns`` for ``areas``.

    Returns
    -------
    list of (str, shapely geometry)
        Label and polygon, rings oriented clockwise (as d3 draws them).

    Raises
    ------
    ValueError
        Naming every area whose WKT isn't a polygon or multipolygon.
    """
    areas, bad = [], []
    for label, text in zip(rows['label'], rows['wkt']):
        try:
            geom = shapely.wkt.loads(text)
        except Exception:
            geom = None
        if isinstance(geom, Polygon) and not geom.is_empty:
            areas.append((label, orient(geom, sign=-1.0)))
        elif isinstance(geom, MultiPolygon) and not geom.is_empty:
            areas.append((label, MultiPolygon([orient(p, sign=-1.0) for p in geom.geoms])))
        else:
            bad.append(label)
    if bad:
        raise ValueError('areas wkt must be a POLYGON or MULTIPOLYGON (longitude first): %s' % bad)
    return areas


def points_in_areas(points, areas):
    """
    Count the points inside each area.

    Parameters
    ----------
    points : pandas.DataFrame
        Located points with float ``longitude`` and ``latitude``.
    areas : list of (str, shapely geometry)
        From ``read_areas``.

    Returns
    -------
    dict
        ``{area label: number of points inside or on its edge}``, in the
        areas' order.
    """
    xy = [Point(lon, lat) for lon, lat in zip(points['longitude'], points['latitude'])]
    return {label: int(sum(geom.covers(p) for p in xy)) for label, geom in areas}


def tooltip_values(table, columns, index):
    """
    Read the extra columns shown in each point's tooltip.

    Parameters
    ----------
    table : pandas.DataFrame
        The points table as given (after ``strip_cv_types``).
    columns : list of str
        Column names from the Schema's ``tooltip``.
    index : pandas.Index
        The rows kept on the map.

    Returns
    -------
    list of list
        One list per kept row of ``[column, value]`` pairs, blanks left out.

    Raises
    ------
    ValueError
        Naming tooltip columns the table doesn't have.
    """
    missing = [c for c in columns if c not in table.columns]
    if missing:
        raise ValueError('Schema tooltip columns not in the points table: %s. It has: %s'
                         % (missing, list(table.columns)))
    if not columns:
        return [[] for _ in index]            # itertuples on zero columns yields no rows in older pandas
    rows = table.loc[index, columns]
    return [[[c, v] for c, v in zip(columns, row) if v != ''] for row in rows.itertuples(index=False)]


def by_count(values):
    """Distinct non-blank values, most common first (ties by name)."""
    counts = Counter(v for v in values if v)
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def largest(points):
    """The point with the largest size (first by label on a tie), or None if no point has a size."""
    sized = points[points['size'].notna()]
    if sized.empty:
        return None
    top = sized.sort_values(['size', 'label'], ascending=[False, True]).iloc[0]
    return {'label': top['label'], 'size': float(top['size']), 'longitude': float(top['longitude']),
            'latitude': float(top['latitude']), 'time': show_time(top['time'], top['precision']) if top['time'] else ''}


def kind_table(points):
    """
    Build the Map Table output.

    Parameters
    ----------
    points : pandas.DataFrame
        Located points with ``size`` (float or None), ISO ``time`` and ``kind``.

    Returns
    -------
    pandas.DataFrame
        One row per kind, most points first; points without a kind are
        ``(none)``. Columns Kind, Points, Emphasised, Min Size, Max Size,
        First, Last.
    """
    kinds = points['kind'].where(points['kind'] != '', '(none)')
    rows = []
    for kind in by_count(kinds):
        p = points[kinds == kind]
        sizes = p['size'].dropna()
        first, last = first_and_last(p)
        rows.append({'Kind': kind, 'Points': len(p), 'Emphasised': int(sum(as_bool(v) for v in p['emphasis'])),
                     'Min Size': sizes.min() if len(sizes) else None,
                     'Max Size': sizes.max() if len(sizes) else None, 'First': first, 'Last': last})
    return pd.DataFrame(rows, columns=['Kind', 'Points', 'Emphasised', 'Min Size', 'Max Size', 'First', 'Last'])


def read_latitude_range(value):
    """
    Read the Latitude Range parameter.

    Parameters
    ----------
    value : list, str or None
        ``[south, north]`` in degrees; None or blank means ``[-60, 90]``.

    Returns
    -------
    list of float
        ``[south, north]``.

    Raises
    ------
    ValueError
        If it isn't two numbers with -90 <= south < north <= 90.
    """
    try:
        south, north = (float(v) for v in as_json(value, [-60, 90]))
    except (TypeError, ValueError):
        south = north = None
    if south is None or not -90 <= south < north <= 90:
        raise ValueError('Latitude Range must be [south, north] with -90 <= south < north <= 90, not %r' % (value,))
    return [south, north]


def read_shade(value):
    """
    Read the Shade parameter: colour classes for the ``shade`` field.

    Parameters
    ----------
    value : dict, str or None
        ``{"label": "Depth", "unit": "km", "breaks": [70, 300],
        "colours": ["#a50f15", "#ef3b2c", "#fc9272"],
        "names": ["shallow", "intermediate", "deep"]}``: one more colour (and
        name) than breaks, and optionally ``"dark"``, the colours for dark
        mode. None or blank means no shading.

    Returns
    -------
    dict or None
        ``label``, ``unit``, ``breaks`` (ascending numbers), ``colours``,
        ``dark`` (``colours`` if none were given) and ``names`` (blank names
        if none were given).

    Raises
    ------
    ValueError
        If breaks aren't ascending numbers, or colours, dark colours or names
        don't number one more than breaks.
    """
    shade = as_json(value, {})
    if not shade:
        return None
    try:
        breaks = [float(b) for b in shade.get('breaks') or []]
    except (TypeError, ValueError):
        breaks = None
    colours = [str(c) for c in shade.get('colours') or []]
    names = [str(n) for n in shade.get('names') or [''] * len(colours)]
    dark = [str(c) for c in shade.get('dark') or colours]
    if (not breaks or breaks != sorted(set(breaks)) or len(colours) != len(breaks) + 1
            or len(names) != len(colours) or len(dark) != len(colours)):
        raise ValueError('Shade needs ascending "breaks" and one more "colours" (and "dark" and "names", if given) '
                         'than breaks, not %r' % (value,))
    return {'label': str(shade.get('label') or 'Shade'), 'unit': str(shade.get('unit') or ''),
            'breaks': breaks, 'colours': colours, 'dark': dark, 'names': names}


def read_icod(value):
    """
    Read the ICOD parameter (information cut-off date).

    Returns
    -------
    dict or None
        ``{"time": ISO text, "precision": ...}`` as ``parse_time`` gives
        them; None when blank.

    Raises
    ------
    ValueError
        If it isn't a date or date-time.
    """
    if value is None or str(value).strip() == '':
        return None
    try:
        iso, precision = parse_time(value)
    except ValueError:
        raise ValueError('ICOD must be a date or ISO date-time, not %r' % (value,)) from None
    return {'time': iso, 'precision': precision}


def read_glossary(value):
    """
    Read the Glossary parameter.

    Parameters
    ----------
    value : dict, str or None
        ``{"term": "explanation"}``; None or blank means no glossary.

    Returns
    -------
    dict
        Terms and explanations as text, blank terms left out.

    Raises
    ------
    ValueError
        If it isn't a JSON object.
    """
    try:
        glossary = as_json(value, {})
    except ValueError:
        glossary = None
    if not isinstance(glossary, dict):
        raise ValueError('Glossary must be a JSON object {"term": "explanation"}, not %r' % (value,))
    return {str(k).strip(): str(v) for k, v in glossary.items() if str(k).strip()}


def fill_title(title, stats):
    """
    Fill the Map Title's placeholders from the stats.

    Parameters
    ----------
    title : str
        The Map Title parameter.
    stats : dict
        From ``overall_stats``.

    Returns
    -------
    str
        ``{n}`` replaced by the number of points mapped (``1,234``) and
        ``{largest}`` by the largest point's label (blank if no point has a
        size).
    """
    largest_label = stats['Largest']['label'] if stats['Largest'] else ''
    return title.replace('{n}', '{:,}'.format(stats['# Mapped'])).replace('{largest}', largest_label)


def read_center_longitude(value):
    """
    Read the Center Longitude parameter.

    Parameters
    ----------
    value : float, str or None
        Degrees, -180 to 180; None or blank means 0.

    Returns
    -------
    float

    Raises
    ------
    ValueError
        If it isn't a number from -180 to 180.
    """
    if value is None or str(value).strip() == '':
        return 0.0
    try:
        number = float(str(value).strip())
    except ValueError:
        number = float('nan')
    if not -180 <= number <= 180:
        raise ValueError('Center Longitude must be a number from -180 to 180, not %r' % (value,))
    return number


def read_minimum_size(value):
    """
    Read the Minimum Size parameter.

    Parameters
    ----------
    value : float, str or None
        The smallest size kept; None or blank means no filter.

    Returns
    -------
    float or None

    Raises
    ------
    ValueError
        If it isn't a finite number.
    """
    if value is None or str(value).strip() == '':
        return None
    try:
        number = float(str(value).strip())
    except ValueError:
        number = float('nan')
    if not math.isfinite(number):
        raise ValueError('Minimum Size must be a number, not %r' % (value,))
    return number


def apply_minimum_size(points, minimum):
    """
    Leave out the points smaller than ``minimum``.

    Parameters
    ----------
    points : pandas.DataFrame
        Located points with ``size`` (float or None).
    minimum : float or None
        From ``read_minimum_size``; None keeps every point.

    Returns
    -------
    kept : pandas.DataFrame
        Points at or above ``minimum``, and points without a size (they
        can't be compared, and are counted under ``# Without Size``).
    n_below : int
        How many were left out.
    """
    if minimum is None:
        return points, 0
    below = points['size'].apply(lambda s: s is not None and s == s and s < minimum)
    return points[~below], int(below.sum())


def read_point_noun(value):
    """
    Read the Point Noun parameter: ``"site"`` or ``["person", "people"]``.

    Returns
    -------
    list of str
        ``[singular, plural]``; default ``["point", "points"]``. A single
        word gets an ``s`` for its plural.
    """
    noun = as_json(value, ['point', 'points']) if str(value or '').strip().startswith('[') else value
    if isinstance(noun, list) and len(noun) == 2:
        return [str(noun[0]), str(noun[1])]
    word = str(noun or '').strip() or 'point'
    return [word, word + 's']


def overall_stats(n_rows, points, dropped, context, area_counts, latitude_range, minimum_size=None, n_below=0):
    """
    Summarise the map.

    Parameters
    ----------
    n_rows : int
        Rows in the points table as given.
    points : pandas.DataFrame
        Located points.
    dropped : dict
        From ``locate``.
    context : pandas.DataFrame or None
        Located context points.
    area_counts : dict
        From ``points_in_areas``.
    latitude_range : list of float
        From ``read_latitude_range``.
    minimum_size : float or None
        From ``read_minimum_size``.
    n_below : int
        Points left out by ``apply_minimum_size``.

    Returns
    -------
    dict
        Row counts (rows = mapped + not mapped + below minimum size), rows
        not mapped by reason, the minimum size and how many points fell
        below it, points outside the latitude range, emphasised, points by kind, first and last time, size range,
        the largest point, context points and points by area.
    """
    sizes = points['size'].dropna()
    first, last = first_and_last(points)
    south, north = latitude_range
    return {'# of Rows': n_rows,
            '# Mapped': len(points),
            '# Not Mapped': int(sum(dropped.values())),
            'Not Mapped by Reason': dropped,
            'Minimum Size': minimum_size,
            '# Below Minimum Size': n_below,
            '# South of Map': int((points['latitude'] < south).sum()),
            '# North of Map': int((points['latitude'] > north).sum()),
            '# Emphasised': int(sum(as_bool(v) for v in points['emphasis'])),
            '# Without Size': int(points['size'].isna().sum()),
            'Points by Kind': by_count(points['kind']),
            'First': first,
            'Last': last,
            'Size Range': [float(sizes.min()), float(sizes.max())] if len(sizes) else [],
            'Largest': largest(points),
            '# of Context Points': 0 if context is None else len(context),
            'Points by Area': area_counts}


def map_payload(points, context, areas, stats, options, sources, extras, lines=()):
    """
    Assemble the data embedded in the page.

    Parameters
    ----------
    points, context : pandas.DataFrame (context may be None)
        Located rows.
    areas : list of (str, shapely geometry)
        From ``read_areas``.
    stats : dict
        From ``overall_stats``.
    options : dict
        Display settings: size label, scale and base, highlight, colours,
        context label, basemaps, projection.
    sources : dict
        ``{label: url}`` from Data Sources.
    extras : list of list
        From ``tooltip_values``.
    lines : list of (str, shapely geometry)
        From ``read_lines``.

    Returns
    -------
    dict
        ``overall``, ``options``, ``sources``, ``kinds``, ``points`` (largest
        first, so small circles draw on top), ``context``, ``areas`` and
        ``lines`` (GeoJSON features).
    """
    rows = [{'label': p.label, 'lon': round(p.longitude, 6), 'lat': round(p.latitude, 6),
             'size': None if p.size is None or p.size != p.size else p.size,
             'time': p.time, 'precision': p.precision, 'kind': p.kind, 'emphasis': as_bool(p.emphasis),
             'detail': p.detail, 'source': p.source, 'extra': extra,
             'short': p.short or p.label, 'shade': shade}
            for p, extra, shade in zip(points.itertuples(index=False), extras, read_sizes(points['shade']))]
    rows.sort(key=lambda r: (-(r['size'] if r['size'] is not None else -1e300), r['label']))
    ctx = [] if context is None else [
        {'label': c.label, 'lon': round(c.longitude, 6), 'lat': round(c.latitude, 6),
         'detail': c.detail, 'source': c.source} for c in context.itertuples(index=False)]
    features = [{'type': 'Feature', 'properties': {'label': label, 'count': stats['Points by Area'][label]},
                 'geometry': mapping(geom)} for label, geom in areas]
    return {'overall': stats, 'options': options, 'sources': [{'label': k, 'url': v} for k, v in sources.items()],
            'kinds': list(by_count(points['kind'])), 'points': rows, 'context': ctx, 'areas': features,
            'lines': [{'type': 'Feature', 'properties': {'label': label},
                       'geometry': {'type': geom.geom_type, 'coordinates': rounded(mapping(geom)['coordinates'])}}
                      for label, geom in lines]}


def title_lines(title):
    """The title's non-blank lines, trimmed."""
    return [line.strip() for line in str(title).splitlines() if line.strip()]


def heading_html(title):
    """
    The page heading: the title's first line, then any further lines below it
    as a lighter subtitle.

    Parameters
    ----------
    title : str
        The filled-in Map Title; a line break starts a new line.

    Returns
    -------
    str
        Escaped HTML for inside the ``<h1>``.
    """
    first, *rest = title_lines(title) or ['']
    ## the space keeps the lines apart for screen readers; the span's own line hides it
    return html.escape(first) + ''.join(' <span class="title-line">%s</span>' % html.escape(line) for line in rest)


def page_icon(colour):
    """
    The page's icon, as a ``data:`` URL: a ringed circle in ``colour``, like a
    flagged point. Built in, so the page loads no icon file.
    """
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           '<circle cx="16" cy="16" r="14" fill="none" stroke="%s" stroke-width="3"/>'
           '<circle cx="16" cy="16" r="8.5" fill="%s"/></svg>') % (colour, colour)
    return 'data:image/svg+xml,' + urllib.parse.quote(svg)


def render_html(payload, title, page_title=None, icon_colour='#e31a1c', d3_url=D3_URL, topojson_url=TOPOJSON_URL):
    """
    Render the self-contained page.

    Parameters
    ----------
    payload : dict
        From ``map_payload``; embedded as JSON.
    title : str
        The heading (HTML-escaped): first line, then a subtitle.
    page_title : str, optional
        The browser tab's name; default the title's first line.
    icon_colour : str
        Colour of the page's icon.
    d3_url, topojson_url : str
        Where the page loads d3 and topojson-client from.

    Returns
    -------
    str
        Complete HTML document with CSS, JavaScript and data inline.
    """
    data = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    page = (PAGE.replace('__CSS__', PAGE_CSS)
                .replace('__JS__', PAGE_JS)
                .replace('__D3__', d3_url)
                .replace('__TOPOJSON__', topojson_url)
                .replace('__D3VERSION__', D3_VERSION)
                .replace('__TITLE__', html.escape((title_lines(page_title or '') or title_lines(title) or [''])[0]))
                .replace('__ICON__', html.escape(page_icon(icon_colour)))
                .replace('__HEADING__', heading_html(title)))
    return page.replace('__DATA__', data)


################################################################################
## PAGE TEMPLATE
################################################################################

PAGE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="icon" href="__ICON__">
<style>__CSS__</style>
</head>
<body>
<header>
  <h1>__HEADING__</h1>
  <p class="sub" id="stats"></p>
  <p class="note" id="note" hidden></p>
</header>
<div class="controls">
  <div class="chips" id="layers" aria-label="Layers"></div>
  <button id="theme" aria-label="Switch between light and dark"></button>
  <button id="reset">Reset view</button>
  <div class="tools">
    <button id="download" class="icon" title="Download the data shown (CSV)" aria-label="Download the data shown (CSV)"><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M2.5 11v2.5h11V11" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
    <button id="snapshot" class="icon" title="Save a snapshot of the page (PNG)" aria-label="Save a snapshot of the page (PNG)"><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 5.5h2.5L6 3.5h4l1.5 2H14v7.5H2z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><circle cx="8" cy="9" r="2.3" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>
  </div>
</div>
<div class="keys">
  <div class="key" id="shade-key" hidden></div>
  <div class="key" id="size-key" hidden><span></span><svg class="legend" aria-hidden="true"></svg></div>
</div>
<div id="chart"><div id="tip" class="tip" hidden></div><div id="gloss" class="tip gloss" hidden></div></div>
<div id="timebar"></div>
<details class="how"><summary>How to use</summary><p class="hint" id="hint"></p></details>
<footer>
  <p class="sources" id="sources"></p>
  <p class="sources">Built with <a href="https://d3js.org/" target="_blank" rel="noopener">d3.js</a> v__D3VERSION__ &middot;
    map: <a href="https://d3js.org/d3-geo" target="_blank" rel="noopener">d3-geo</a> &middot;
    basemap: <a href="https://github.com/topojson/world-atlas" target="_blank" rel="noopener">world-atlas</a>
    (<a href="https://www.naturalearthdata.com/" target="_blank" rel="noopener">Natural Earth</a>, public domain)</p>
</footer>
<details id="table-wrap">
  <summary>Table view <span id="table-count"></span></summary>
  <div class="table-scroll"><table id="table">
    <thead><tr>
      <th data-key="time">When</th><th data-key="label">Label</th><th data-key="size" id="size-head">Size</th>
      <th data-key="kind">Kind</th><th data-key="lat">Lat</th><th data-key="lon">Lon</th>
      <th data-key="detail">Detail</th><th data-key="source">Source</th>
    </tr></thead>
    <tbody></tbody>
  </table></div>
</details>
<script id="map-data" type="application/json">__DATA__</script>
<script src="__D3__"></script>
<script src="__TOPOJSON__"></script>
<script>__JS__</script>
</body>
</html>
'''

PAGE_CSS = '''
:root {
  --bg: #fcfcfb; --ink: #1f1f1e; --ink-2: #55554f; --ink-3: #6e6e68;
  --rule: #e4e4df; --land: #dcdcd6; --sea: #fcfcfb; --grat: #ecece7; --ctx: #6e6e68; --tip-bg: #ffffff;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #1a1a19; --ink: #ecece8; --ink-2: #b4b4ad; --ink-3: #9a9a93;
    --rule: #33332f; --land: #3a3a36; --sea: #1a1a19; --grat: #262624; --ctx: #9a9a93; --tip-bg: #262624; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #1a1a19; --ink: #ecece8; --ink-2: #b4b4ad; --ink-3: #9a9a93;
  --rule: #33332f; --land: #3a3a36; --sea: #1a1a19; --grat: #262624; --ctx: #9a9a93; --tip-bg: #262624; color-scheme: dark;
}
* { box-sizing: border-box; }
body {
  margin: 0 auto; padding: 24px 16px; max-width: 1400px; background: var(--bg); color: var(--ink);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
}
h1 { font-size: 20px; margin: 0 0 4px; font-weight: 600; }
h1 .title-line { display: block; font-size: 16px; font-weight: 400; color: var(--ink-2); margin-top: 2px; }
.sub { margin: 0; color: var(--ink-2); }
.sources { margin: 0 0 4px; font-size: 13px; color: var(--ink-2); }
.sources a { color: inherit; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 16px 0 8px; }
button {
  font: inherit; font-size: 13px; color: var(--ink-2); background: none;
  border: 1px solid var(--rule); border-radius: 999px; padding: 3px 10px; cursor: pointer;
}
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips button svg { vertical-align: -1px; margin-right: 5px; }
.chips button.on { color: var(--ink); border-color: var(--ink-3); }
.chips button:not(.on) { text-decoration: line-through; opacity: 0.55; }
#chart { position: relative; width: 100%; }
#chart svg { width: 100%; display: block; cursor: grab; touch-action: none; }
.sphere { fill: var(--sea); stroke: var(--rule); }
.graticule { fill: none; stroke: var(--grat); stroke-width: 0.6; }
.land { fill: var(--land); stroke: var(--bg); stroke-width: 0.5; }
.line { fill: none; stroke: var(--ink-2); stroke-width: 0.9; stroke-opacity: 0.55; pointer-events: none; }
.area { fill: var(--ink); fill-opacity: 0.04; stroke: var(--ink-2); stroke-width: 1; stroke-dasharray: 4 3; }
.area-label { fill: var(--ink-2); font-size: 11px; paint-order: stroke; stroke: var(--bg); stroke-width: 3px; }
.ctx { fill: var(--ctx); fill-opacity: 0.4; cursor: pointer; }
.pt { fill-opacity: 0.35; stroke-width: 0.8; cursor: pointer; }
.pt.emph { fill-opacity: 0.6; stroke: var(--ink); stroke-width: 1.6; }
.pt.pinned { stroke: var(--ink); stroke-width: 2.2; }
.pt.faded { fill-opacity: 0.06; stroke-opacity: 0.12; }
.label.faded { opacity: 0.15; }
.label { fill: var(--ink); font-size: 11px; pointer-events: none;
         paint-order: stroke; stroke: var(--bg); stroke-width: 3px; stroke-linejoin: round; }
.label.big { font-size: 12px; font-weight: 600; }
.legend text { fill: var(--ink-2); font-size: 11px; }
.legend circle { fill: none; stroke: var(--ink-3); }
.bars rect { fill: var(--ink-3); opacity: 0.55; }
.bars rect.hot, .bars rect.lit { opacity: 1; }
.time-mark line { stroke-width: 1.5; pointer-events: none; }
#timebar { position: relative; }
.bar-tip {
  position: absolute; bottom: 100%; transform: translateX(-50%); margin-bottom: 4px; white-space: nowrap;
  background: var(--tip-bg); color: var(--ink-2); border: 1px solid var(--rule); border-radius: 4px;
  padding: 3px 8px; font-size: 11px; line-height: 1.35; pointer-events: none; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
}
.bar-tip b { color: var(--ink); }
.note { margin: 4px 0 0; font-size: 13px; color: var(--ink-2); max-width: 900px; }
.axis text { fill: var(--ink-3); font-size: 11px; }
.axis path, .axis line { stroke: var(--rule); }
.brush .selection { fill: var(--ink-3); fill-opacity: 0.12; stroke: var(--ink-3); }
.hint { font-size: 12px; color: var(--ink-3); margin: 4px 0 0; }
.tools { display: flex; gap: 6px; margin-left: auto; }               /* right-hand end of the row */
button.icon { padding: 3px 8px; line-height: 0; }
button.icon:hover { color: var(--ink); border-color: var(--ink-3); }
details.how { margin-top: 8px; border-top: none; padding-top: 0; }
details.how summary { font-size: 12px; font-weight: normal; color: var(--ink-3); }
.keys { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 28px; margin: 0 0 8px 2px; }
#size-key svg { overflow: visible; }
.note .why { font-size: inherit; color: var(--ink-2); border: none; padding: 0 0 0 2px;
             text-decoration: underline dotted; text-underline-offset: 2px; }
.key { font-size: 12px; color: var(--ink-2); display: flex; flex-wrap: wrap; gap: 4px 12px; align-items: center; }
.key svg { vertical-align: -1px; margin-right: 4px; }
footer { margin-top: 10px; }
footer .sources { font-size: 12px; color: var(--ink-3); margin: 0 0 2px; }
.tip {
  position: absolute; top: 8px; right: 8px; width: min(340px, calc(100% - 16px)); z-index: 2;
  background: var(--tip-bg); color: var(--ink); border: 1px solid var(--rule);
  border-radius: 6px; padding: 8px 12px; font-size: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}
.tip b { font-weight: 600; font-size: 13px; }
.tip .meta { color: var(--ink-2); margin-top: 2px; }
.tip a { color: inherit; }
.tip a.term { text-decoration: underline dotted; text-underline-offset: 2px; cursor: help; }
.gloss { top: auto; width: min(300px, calc(100% - 16px)); z-index: 3; padding-right: 28px; }
.gloss .close { position: absolute; top: 4px; right: 4px; border: none; padding: 0 6px; font-size: 15px; line-height: 1.2; }
details { margin-top: 16px; border-top: 1px solid var(--rule); padding-top: 8px; }
summary { cursor: pointer; font-weight: 600; }
summary span { font-weight: normal; color: var(--ink-3); }
.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 12px; margin-top: 8px; }
th, td { text-align: left; padding: 4px 8px; border-bottom: 1px solid var(--rule); vertical-align: top; }
th { cursor: pointer; color: var(--ink-2); font-weight: 600; white-space: nowrap; }
td a { color: inherit; }
'''

PAGE_JS = r'''
const data = JSON.parse(document.getElementById("map-data").textContent);
const opt = data.options;
const DARK2 = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d"];
const OTHER = "#8a8a83";
const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
// URLs from the data become links only if they are absolute http(s); anything else
// (javascript:, data:, relative paths) is shown as plain text or dropped.
const safeUrl = (u) => {
  try { const p = new URL(String(u)); return p.protocol === "http:" || p.protocol === "https:" ? p.href : null; }
  catch (err) { return null; }
};
const safeLink = (u, text) => { const s = safeUrl(u); return s ? `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(text)}</a>` : ""; };

// colours: Kind Colours first, then Dark2 in kind order, grey past seven
const colourOf = new Map();
let next = 0;
for (const k of data.kinds) {
  colourOf.set(k, opt.kindColours[k] || (next < DARK2.length ? DARK2[next++] : OTHER));
}
// with a Shade, the colour shows the point's class (e.g. depth); otherwise its kind
// each class's colour is a CSS variable, so dark mode can swap in Shade's "dark" colours
const shadeOf = (v) => (v === null || v === undefined ? OTHER : `var(--shade-${opt.shade.breaks.filter((b) => v >= b).length})`);
if (opt.shade) {
  const vars = (cs) => cs.map((c, i) => `--shade-${i}: ${c};`).join(" ");
  const sheet = document.createElement("style");
  sheet.textContent = `:root { ${vars(opt.shade.colours)} }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { ${vars(opt.shade.dark)} } }
:root[data-theme="dark"] { ${vars(opt.shade.dark)} }`;
  document.head.appendChild(sheet);
}
const colour = (p) => (opt.shade ? shadeOf(p.shade) : p.kind ? colourOf.get(p.kind) : opt.pointColour);

// ISO text -> Date in UTC; setUTCFullYear keeps years below 100 as written
function toDate(iso) {
  const [day, clock] = iso.split("T");
  const [y, m, d] = day.split("-").map(Number);
  const [hh, mm, ss] = (clock || "0:0:0").split(":").map(Number);
  const t = new Date(0);
  t.setUTCFullYear(y, m - 1, d);
  t.setUTCHours(hh, mm, ss, 0);
  return t;
}
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function when(p) {
  if (!p.time) return "";
  const t = toDate(p.time), y = t.getUTCFullYear();
  if (p.precision === "year") return String(y);
  if (p.precision === "month") return `${MONTHS[t.getUTCMonth()]} ${y}`;
  if (p.precision === "day") return `${t.getUTCDate()} ${MONTHS[t.getUTCMonth()]} ${y}`;
  return `${t.getUTCDate()} ${MONTHS[t.getUTCMonth()]} ${y} ${p.time.slice(11, 16)} UTC`;
}
const fmt = (v) => (v === null ? "" : (Math.abs(v) >= 1000 ? d3.format(",.0f")(v) : d3.format(",.4~g")(v)));

const points = data.points.map((p) => ({ ...p, date: p.time ? toDate(p.time) : null }));
const timed = points.filter((p) => p.date);
const o = data.overall;

// header line: count · when · flagged · kinds · what's off the map
const num = d3.format(",");
const noun = (n) => (n === 1 ? opt.pointNoun[0] : opt.pointNoun[1]);
// "2 Nov – 2 Dec 2026", "5 Mar 2024", "1610–2014": the span at day (or year) precision
function span(points) {
  if (!points.length) return "";
  const [a, b] = d3.extent(points, (p) => p.date);
  if (points.every((p) => p.precision === "year")) {
    const ya = a.getUTCFullYear(), yb = b.getUTCFullYear();
    return ya === yb ? String(ya) : `${ya}\u2013${yb}`;
  }
  const day = d3.utcFormat("%-d %b %Y");
  if (day(a) === day(b)) return day(a);
  const sameYear = a.getUTCFullYear() === b.getUTCFullYear();
  return `${d3.utcFormat(sameYear ? "%-d %b" : "%-d %b %Y")(a)} \u2013 ${day(b)}`;
}
const parts = opt.titleHasCount ? [] : [`${num(o["# Mapped"])} ${noun(o["# Mapped"])}`];   // a title with {n} already says it
// the filter, stated on the page: what was left out and why
let noteText = "";
if (o["Minimum Size"] !== null) {
  const n = o["# Below Minimum Size"];
  // a note with {n} words the count itself; otherwise a standard sentence comes first
  const note = opt.minimumSizeNote;
  const count = note.includes("{n}") ? note.split("{n}").join(num(n))
    : `${num(n)} smaller ${n === 1 ? opt.pointNoun[0] + " is" : opt.pointNoun[1] + " are"} below this threshold and not shown on this map.` +
      (note ? " " + note : "");
  const line = `Showing ${opt.sizeLabel.toLowerCase()} ${fmt(o["Minimum Size"])} and above. ${count}`;
  const why = opt.minimumSizeReason;
  d3.select("#note").attr("hidden", null).html(esc(line) + (why
    ? `<span class="reason" hidden> ${esc(why)}</span> <button class="why" aria-expanded="false">Why?</button>` : ""));
  d3.select("#note .why").on("click", function () {
    const open = this.getAttribute("aria-expanded") !== "true";
    this.setAttribute("aria-expanded", open);
    this.textContent = open ? "Less" : "Why?";
    d3.select("#note .reason").attr("hidden", open ? null : true);
  });
  noteText = why ? `${line} ${why}` : line;                       // the snapshot prints the reason in full
}
if (opt.icod) parts.unshift(`ICOD ${when(opt.icod)}`);          // information cut-off date first
if (timed.length) parts.push(span(timed));
if (o["# Emphasised"]) parts.push(`${num(o["# Emphasised"])} flagged${opt.flagLabel ? " (" + opt.flagLabel + ")" : ""}`);
if (data.kinds.length > 1) parts.push(`${data.kinds.length} kinds`);
// points beyond the latitude band: "4 in polar regions not shown (south of 60°S)"
{
  const [south, north] = opt.latitudeRange, edge = (v) => `${num(Math.abs(v))}\u00b0${v < 0 ? "S" : "N"}`;
  const where = [o["# South of Map"] ? `south of ${edge(south)}` : "", o["# North of Map"] ? `north of ${edge(north)}` : ""].filter(Boolean);
  const n = o["# South of Map"] + o["# North of Map"];
  if (n) parts.push(`${num(n)} in polar regions not shown (${where.join(", ")})`);
}
if (o["# Not Mapped"]) parts.push(`${num(o["# Not Mapped"])} not mapped`);
d3.select("#stats").text(parts.join(" · "));
d3.select("#sources").html(data.sources.length
  ? "Data: " + data.sources.map((s) => safeLink(s.url, s.label) || esc(s.label)).join(" · ")
  : null);
d3.select("#size-head").text(opt.sizeLabel);

// the Shade key: one swatch per class, "shallow < 70 km", "intermediate 70–300 km", "deep ≥ 300 km"
if (opt.shade) {
  const s = opt.shade, unit = s.unit ? " " + s.unit : "";
  const range = (i) => (i === 0 ? `< ${num(s.breaks[0])}${unit}` : i === s.breaks.length ? `\u2265 ${num(s.breaks[i - 1])}${unit}`
    : `${num(s.breaks[i - 1])}\u2013${num(s.breaks[i])}${unit}`);
  d3.select("#shade-key").attr("hidden", null).html(`<span>${esc(s.label)}:</span>` + s.colours.map((c, i) =>
    `<span><svg width="10" height="10" viewBox="-5 -5 10 10"><circle r="4.5" fill="var(--shade-${i})"/></svg>` +
    `${s.names[i] ? esc(s.names[i]) + " " : ""}${range(i)}</span>`).join(""));
}
const oneKind = data.kinds.length <= 1;                           // then the kind tells no rows apart
d3.select('#table th[data-key="kind"]').style("display", oneKind ? "none" : null);

// size: circle area from the value (area scale) or from base^value (exponential scale).
// Areas are in true proportion, anchored on the largest value: a circle's area is R_MAX's
// area times value/max (area scale) or base^(value - max) (exponential scale). Nothing is
// stretched to fill the range, so a filter that narrows it can't exaggerate differences;
// circles too small to see are drawn at R_MIN.
const sized = points.filter((p) => p.size !== null);
const [sMin, sMax] = sized.length ? d3.extent(sized, (p) => p.size) : [0, 1];
const R_MIN = 2, R_TOP = 22;                                       // radius range at 1320 px wide
let R_MAX = R_TOP;                                                // set from the width in layout()
const share = opt.sizeScale === "exponential" ? (v) => Math.pow(opt.sizeBase, v - sMax)
  : (v) => (sMax > 0 ? Math.max(0, v) / sMax : 0);
function radius(v) {
  return v === null ? R_MIN : Math.max(R_MIN, R_MAX * Math.sqrt(share(v)));
}

// layers and filters
const active = new Set(data.kinds.concat([""]));
const show = { context: true, areas: true, lines: true };
let timeRange = null;                                             // [Date, Date] from the brush
const visible = (p) => active.has(p.kind) && (!timeRange || (p.date && p.date >= timeRange[0] && p.date <= timeRange[1]));

const counts = d3.rollup(points, (v) => v.length, (p) => p.kind);
const chipData = data.kinds.map((k) => ({ id: "k:" + k, text: `${k} (${counts.get(k)})`, swatch: "c", colour: opt.shade ? "var(--ink-3)" : colourOf.get(k), kind: k }));
if (data.context.length) chipData.push({ id: "context", text: `${opt.contextLabel} (${data.context.length})`, swatch: "t" });
if (data.areas.length) chipData.push({ id: "areas", text: `Areas (${data.areas.length})`, swatch: "a" });
if (data.lines.length) chipData.push({ id: "lines", text: opt.linesLabel, swatch: "l" });
const swatch = (c) => c.swatch === "c" ? `<svg width="10" height="10" viewBox="-5 -5 10 10"><circle r="4.5" fill="${c.colour}" fill-opacity="0.7"/></svg>`
  : c.swatch === "l" ? `<svg width="14" height="10" viewBox="0 0 14 10"><path d="M1 8 L5 3 L9 6 L13 2" fill="none" stroke="var(--ink-2)" stroke-width="1.2"/></svg>`
  : c.swatch === "t" ? `<svg width="10" height="10" viewBox="-5 -5 10 10"><path d="${d3.symbol(d3.symbolTriangle, 30)()}" fill="var(--ctx)"/></svg>`
  : `<svg width="12" height="10" viewBox="0 0 12 10"><rect x="1" y="1" width="10" height="8" fill="none" stroke="var(--ink-2)" stroke-dasharray="3 2"/></svg>`;
d3.select("#layers").selectAll("button").data(chipData).join("button").attr("class", "on")
  .html((c) => swatch(c) + esc(c.text))
  .on("click", function (ev, c) {
    if (c.kind !== undefined) { if (active.has(c.kind)) active.delete(c.kind); else active.add(c.kind); d3.select(this).classed("on", active.has(c.kind)); }
    else { show[c.id] = !show[c.id]; d3.select(this).classed("on", show[c.id]); }
    draw(); table();
  });

// map
const chart = d3.select("#chart");
const svg = chart.append("svg");
const projection = d3[opt.projection]().rotate([-opt.centerLongitude, 0]);
let pxPerDegree = 1;                                              // set in layout()
const path = d3.geoPath(projection);
// the band of latitudes shown: the map is fitted to it, and the page crops everything else
const [south, north] = opt.latitudeRange;
const band = d3.geoGraticule().extent([[-180, south], [180, north]]).precision(2.5).outline();
// points round the band's edge: top and bottom, and both sides (curved projections are widest mid-band)
const bandEdge = { type: "MultiPoint", coordinates: d3.range(-180, 181, 5).flatMap((lon) => [[lon, south], [lon, north]])
  .concat(d3.range(south, north, 2.5).concat([north]).flatMap((lat) => [[-180, lat], [180, lat]])) };
const graticule = d3.geoGraticule10();
const gMap = svg.append("g");                                     // zoomed as a whole
const gSphere = gMap.append("path").attr("class", "sphere");
const gGrat = gMap.append("path").attr("class", "graticule");
const gLand = gMap.append("path").attr("class", "land");
const gLines = gMap.append("g");                                  // reference lines, under the areas
const gAreas = gMap.append("g");
const gCtx = svg.append("g");
const gPts = svg.append("g");
const gLabels = svg.append("g");
let width = 0, height = 0, t = d3.zoomIdentity, pinned = null;

// Glossary: terms found in a popup's detail text and extra-column names become links; a
// click opens a second, small popup with the explanation, so the first stays short.
const glossary = opt.glossary;
const rx = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const termOf = new Map(Object.keys(glossary).map((k) => [esc(k), k]));      // escaped text -> term
const termRe = termOf.size ? new RegExp("(^|[^\\p{L}\\p{N}_])(" +
  [...termOf.keys()].sort((a, b) => b.length - a.length).map(rx).join("|") + ")(?=$|[^\\p{L}\\p{N}_])", "gu") : null;
const linkTerms = (text) => {
  const s = esc(text);
  return termRe ? s.replace(termRe, (m, pre, term) => `${pre}<a href="#" class="term" data-term="${term}">${term}</a>`) : s;
};

// "Lat 57.519° S · Lon 146.874° W": labelled, with the hemisphere instead of a sign
const hemi = (v, pos, neg) => `${d3.format(".3f")(Math.abs(v))}\u00b0${v === 0 ? "" : " " + (v > 0 ? pos : neg)}`;
const latLon = (p) => `Lat ${hemi(p.lat, "N", "S")} \u00b7 Lon ${hemi(p.lon, "E", "W")}`;

const tip = d3.select("#tip"), gloss = d3.select("#gloss");
let hideTimer = null, overTip = false;
function showTip(p, isContext) {
  markTime(isContext ? null : p);
  clearTimeout(hideTimer);
  gloss.attr("hidden", true);
  const src = p.source && safeUrl(p.source) ? `<div class="meta">${safeLink(p.source, "source")}</div>` : "";
  const extra = p.extra && p.extra.length ? `<div class="meta">${p.extra.map(([k, v]) => linkTerms(k) + ": " + esc(v)).join(" · ")}</div>` : "";
  // the kind only tells points apart when there is more than one
  const meta = isContext ? [opt.contextLabel]
    : [when(p), p.size !== null ? `${opt.sizeLabel} ${fmt(p.size)}` : "", oneKind ? "" : p.kind].filter(Boolean);
  tip.attr("hidden", null).html(
    `<b>${esc(p.label)}</b><div class="meta">${meta.map(esc).join(" · ")}</div>` +
    `<div class="meta">${latLon(p)}</div>` +
    extra + (p.detail ? `<div class="meta">${linkTerms(p.detail)}</div>` : "") + src);
}
// a short delay, so the pointer can move from a point onto the popup to click a term
function hideTip() {
  clearTimeout(hideTimer);
  hideTimer = setTimeout(() => { if (!pinned && !overTip) { tip.attr("hidden", true); gloss.attr("hidden", true); markTime(null); } }, 300);
}
tip.on("mouseenter", () => { overTip = true; clearTimeout(hideTimer); })
  .on("mouseleave", () => { overTip = false; hideTip(); })
  .on("click", (ev) => {
    const a = ev.target.closest("a.term");
    if (!a) return;
    ev.preventDefault();
    const term = termOf.get(esc(a.dataset.term));                      // the DOM decoded the attribute; the map is keyed escaped
    const node = tip.node();
    gloss.attr("hidden", null).style("top", `${node.offsetTop + node.offsetHeight + 6}px`)
      .html(`<button class="close" aria-label="Close">×</button><b>${esc(term)}</b><div class="meta">${esc(glossary[term])}</div>`);
  });
gloss.on("mouseenter", () => { overTip = true; clearTimeout(hideTimer); })
  .on("mouseleave", () => { overTip = false; hideTip(); })
  .on("click", (ev) => { if (ev.target.closest("button.close")) gloss.attr("hidden", true); });
function pin(ev, p, isContext) { ev.stopPropagation(); pinned = pinned === p ? null : p; if (pinned) showTip(p, isContext); else hideTip(); draw(); }

function layout() {
  width = chart.node().clientWidth;
  R_MAX = Math.max(9, Math.min(R_TOP, width / 60));
  const spin = projection.rotate();
  projection.rotate([0, 0]).fitWidth(width, bandEdge);
  height = Math.ceil(path.bounds(bandEdge)[1][1]);
  pxPerDegree = projection([1, 0])[0] - projection([0, 0])[0];     // at the centre, before zooming
  projection.rotate(spin);
  svg.attr("viewBox", `0 0 ${width} ${height}`).attr("height", height);
  // sideways is never clamped: it spins the globe (see the zoom handler); up and down stay inside the map
  zoom.extent([[0, 0], [width, height]]).translateExtent([[-Infinity, 0], [Infinity, height]]);
}

const xy = (p) => { const q = projection([p.lon, p.lat]); return [t.applyX(q[0]), t.applyY(q[1])]; };
const inView = ([x, y]) => x >= 0 && x <= width && y >= 0 && y <= height;

function draw() {
  gMap.attr("transform", t);
  gSphere.attr("d", path(band));
  gGrat.attr("d", path(graticule));
  drawLand();
  gMap.selectAll(".sphere, .graticule, .land").attr("vector-effect", "non-scaling-stroke");

  gLines.selectAll("path").data(show.lines ? data.lines : []).join("path").attr("class", "line")
    .attr("vector-effect", "non-scaling-stroke").attr("d", path);

  const areas = show.areas ? data.areas : [];
  const ga = gAreas.selectAll("g").data(areas, (f) => f.properties.label)
    .join((en) => { const g = en.append("g"); g.append("path").attr("class", "area").attr("vector-effect", "non-scaling-stroke"); g.append("text").attr("class", "area-label"); return g; });
  ga.select("path").attr("d", path);
  ga.select("text").attr("transform", (f) => { const c = path.bounds(f); return `translate(${c[0][0] + 3 / t.k},${c[0][1] - 4 / t.k}) scale(${1 / t.k})`; })
    .text((f) => `${f.properties.label} (${f.properties.count})`);

  const ctx = show.context ? data.context : [];
  gCtx.selectAll("path").data(ctx).join("path").attr("class", "ctx")
    .attr("d", d3.symbol(d3.symbolTriangle, 16)()).attr("transform", (c) => `translate(${xy(c)})`)
    .on("mouseenter", (ev, c) => { if (!pinned) showTip(c, true); }).on("mouseleave", hideTip)
    .on("click", (ev, c) => pin(ev, c, true));

  const shown = points.filter(visible);
  gPts.selectAll("circle").data(shown, (p) => p.label + p.time + p.lon + p.lat).join("circle")
    .attr("class", (p) => "pt" + (p.emphasis ? " emph" : "") + (p === pinned ? " pinned" : ""))
    .attr("r", (p) => radius(p.size)).attr("fill", colour).attr("stroke", colour)
    .attr("cx", (p) => xy(p)[0]).attr("cy", (p) => xy(p)[1])
    .on("mouseenter", (ev, p) => { if (!pinned) showTip(p); }).on("mouseleave", hideTip)
    .on("click", (ev, p) => pin(ev, p));

  // the largest point shown gets the first, bold label
  const top = opt.highlightLargest ? shown.find((p) => p.size !== null) : null;   // points are sorted largest first

  // labels: the largest point, then flagged points largest first (the order points are in);
  // a label that would overlap one already placed is left for zooming in or the tooltip
  const candidates = (top ? [top] : []).concat(shown.filter((p) => p.emphasis && p !== top)).filter((p) => inView(xy(p)));
  const placed = [], labelled = [];
  for (const p of candidates) {
    const text = p === top && p.size !== null && !p.short.includes(fmt(p.size)) ? `${p.short} (${opt.sizeLabel} ${fmt(p.size)})` : p.short;
    const [x, y] = xy(p), r = radius(p.size) + 3, w = text.length * (p === top ? 6.8 : 6.2), h = 14;
    const flip = x + r + w > width - 4;
    const box = { x0: flip ? x - r - w : x + r, y0: y - h / 2 - 1, x1: flip ? x - r : x + r + w, y1: y + h / 2 + 1 };
    if (box.y0 < 0 || box.x0 < 0 || placed.some((b) => box.x0 < b.x1 && box.x1 > b.x0 && box.y0 < b.y1 && box.y1 > b.y0)) continue;
    placed.push(box);
    labelled.push({ p, text, x: flip ? x - r : x + r, y: y + 4, anchor: flip ? "end" : "start" });
  }
  gLabels.selectAll("text").data(labelled, (l) => l.p.label + l.p.time).join("text")
    .attr("class", (l) => "label" + (l.p === top ? " big" : ""))
    .attr("x", (l) => l.x).attr("y", (l) => l.y).attr("text-anchor", (l) => l.anchor).text((l) => l.text);

  sizeKey();
}

// size key, in the key row above the map (off the map, so it hides no points): up to three
// round values across the data's range, each circle at the size it is drawn on the map
function sizeKey() {
  const values = sized.length && sMax > sMin ? d3.ticks(sMin, sMax, 4).filter((v) => v >= sMin && v <= sMax) : [];
  const keyValues = values.length > 3 ? [values[0], values[Math.floor(values.length / 2)], values[values.length - 1]] : values;
  const key = d3.select("#size-key").attr("hidden", keyValues.length ? null : true);
  key.select("span").text(`${opt.sizeLabel}:`);
  const r = keyValues.length ? d3.max(keyValues, radius) : 0, kx = [];
  const w = keyValues.reduce((x, v) => { kx.push(x + radius(v)); return x + 2 * radius(v) + 5 + 7 * fmt(v).length + 10; }, 1);
  const k = key.select("svg").attr("width", w).attr("height", 2 * r + 2);
  k.selectAll("circle").data(keyValues).join("circle").attr("cx", (v, i) => kx[i]).attr("cy", r + 1).attr("r", radius);
  k.selectAll("text").data(keyValues).join("text").attr("x", (v, i) => kx[i] + radius(v) + 5).attr("y", r + 1)
    .attr("dy", "0.35em").text((v) => fmt(v));
}

// basemap: sharper as the reader zooms in. Each scale loads the first time it's needed; while the map moves,
// 1:10m gives way to 1:50m so zooming and spinning stay smooth. Land is split into polygons so, once the map
// settles, those out of view are skipped (not at 1:110m: it is small, and the view's edge is only sampled, so
// near 1x a small island inside the frame could be missed); it is redrawn only when the view changes, not on hover
const loaded = opt.basemaps.map(() => null), asked = new Set();
let moving = false, settle = null, landKey = null;
function drawLand() {
  const land = basemap();
  const level = loaded.indexOf(land);
  const view = land && !moving && level > 0 ? inViewOnMap() : null;
  const key = land && [level, projection.rotate()[0], width, view && [t.x, t.y, t.k]].join();
  if (key === landKey) return;
  landKey = key;
  if (!land) { gLand.attr("d", null); return; }
  const shown = view ? land.filter((q) => d3.geoDistance(q.centre, view.centre) - q.radius < view.reach) : land;
  gLand.attr("d", shown.map((q) => path(q.shape)).join(""));
}
// the part of the earth in view, as a centre and the distance to the farthest corner or edge; none when
// the whole map is in view or an edge is off the map, so nothing is skipped
function inViewOnMap() {
  if (t.k <= 1) return null;
  const ll = ([x, y]) => projection.invert(t.invert([x, y]));
  const centre = ll([width / 2, height / 2]);
  const edge = [[0, 0], [width / 2, 0], [width, 0], [width, height / 2], [width, height], [width / 2, height], [0, height], [0, height / 2]].map(ll);
  if (!centre || !centre.every(isFinite) || edge.some((c) => !c || !c.every(isFinite))) return null;
  return { centre, reach: d3.max(edge, (c) => d3.geoDistance(c, centre)) * 1.1 };
}
// polygons, each wound so it covers its land, not the rest of the sphere, with a centre and radius for culling
function polygons(topo) {
  const f = topojson.feature(topo, topo.objects.land || topo.objects.countries);
  const geoms = (f.features || [f]).map((x) => x.geometry);
  return geoms.flatMap((g) => (g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : []))
    .map((rings) => {
      let shape = { type: "Polygon", coordinates: rings };
      if (d3.geoArea(shape) > 2 * Math.PI) shape = { type: "Polygon", coordinates: rings.map((r) => r.slice().reverse()) };
      const centre = d3.geoCentroid(shape);
      return { shape, centre, radius: d3.max(rings[0], (c) => d3.geoDistance(c, centre)) || 0 };
    });
}
function basemap() {
  if (!opt.basemaps.length) return null;
  const want = d3.max(opt.basemaps.map((b, i) => (t.k >= b.zoom ? i : 0)));
  load(want);
  for (let i = moving ? Math.min(want, 1) : want; i >= 0; i--) if (loaded[i]) return loaded[i];
  return null;
}
function load(i) {
  if (asked.has(i)) return;
  asked.add(i);
  d3.json(opt.basemaps[i].url).then((topo) => {
    loaded[i] = polygons(topo);
    landKey = null;
    drawLand();
  }).catch(() => { if (i === 0) d3.select("#hint").append("span").text(" (The basemap could not be loaded; points are still placed correctly.)"); });
}
function still() { moving = false; drawLand(); }

// Zoom and pan, where sideways movement spins the globe instead of sliding the frame, so
// there is no edge at the 180th meridian. d3 reports each gesture's horizontal shift from
// where the gesture started (measured against the frame held centred), so the rotation is
// the rotation at the start plus that whole shift in degrees; then the frame is re-centred.
let spinAtStart = 0;
const zoom = d3.zoom().scaleExtent([1, 40])
  .filter((ev) => !ev.button && ev.type !== "dblclick")
  .on("start", () => { spinAtStart = projection.rotate()[0]; })
  .on("zoom", (ev) => {
    const nt = ev.transform, centred = (width / 2) * (1 - nt.k);
    projection.rotate([spinAtStart + (nt.x - centred) / nt.k / pxPerDegree, projection.rotate()[1]]);
    t = d3.zoomIdentity.translate(centred, nt.y).scale(nt.k);
    svg.property("__zoom", t);                                      // the held, centred frame
    moving = true;
    draw();
    clearTimeout(settle); settle = setTimeout(still, 200);          // wheel zooms have no end event
  });
svg.call(zoom);
svg.on("click", () => { if (pinned) { pinned = null; hideTip(); draw(); } });
d3.select("#reset").on("click", () => {
  projection.rotate([-opt.centerLongitude, 0]);
  t = d3.zoomIdentity;
  svg.property("__zoom", t);
  draw();
});
window.addEventListener("resize", () => { layout(); draw(); timebar(); });

// light / dark: starts from the computer's setting; the button overrides it for this page
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
const isDark = () => (document.documentElement.dataset.theme || (systemDark.matches ? "dark" : "light")) === "dark";
const themeButton = d3.select("#theme");
const labelTheme = () => themeButton.text(isDark() ? "\u2600 Light" : "\u263e Dark");
themeButton.on("click", () => { document.documentElement.dataset.theme = isDark() ? "light" : "dark"; labelTheme(); });
systemDark.addEventListener("change", labelTheme);
labelTheme();

// time bar: counts over time, brush to filter
let markTime = () => {};                                          // set by timebar(); marks a point's time
// the reverse link: while the pointer is on a block of the time bar, points outside it fade
let shownBin = null;
function fadeOutside(bin) {
  const out = (p) => bin !== null && !(p.date && p.date >= bin.x0 && p.date < bin.x1);
  gPts.selectAll("circle").classed("faded", out);
  gLabels.selectAll("text").classed("faded", (l) => out(l.p));
}
function timebar() {
  const box = d3.select("#timebar");
  box.selectAll("*").remove();
  if (timed.length < 2) return;
  const W = chart.node().clientWidth, H = 64, M = { l: 24, r: 24, b: 20 };
  const s = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", "100%").attr("height", H);
  const ext = d3.extent(timed, (p) => p.date);
  if (+ext[0] === +ext[1]) return;
  const x = d3.scaleUtc().domain(ext).nice().range([M.l, W - M.r]);
  const bins = d3.bin().value((p) => p.date).domain(x.domain()).thresholds(x.ticks(Math.min(60, Math.floor(W / 14))))(timed);
  const y = d3.scaleLinear().domain([0, d3.max(bins, (b) => b.length)]).range([H - M.b, 4]);
  s.append("g").attr("class", "bars").selectAll("rect").data(bins).join("rect")
    .attr("x", (b) => x(b.x0) + 0.5).attr("width", (b) => Math.max(0, x(b.x1) - x(b.x0) - 1))
    .attr("y", (b) => y(b.length)).attr("height", (b) => y(0) - y(b.length));
  s.append("g").attr("class", "axis").attr("transform", `translate(0,${H - M.b})`).call(d3.axisBottom(x).ticks(Math.max(2, Math.floor(W / 110))).tickSizeOuter(0));
  const brush = d3.brushX().extent([[M.l, 2], [W - M.r, H - M.b]])
    .on("brush end", (ev) => { timeRange = ev.selection ? ev.selection.map(x.invert) : null; draw(); table(); });
  const gb = s.append("g").attr("class", "brush").call(brush);
  if (timeRange) gb.call(brush.move, timeRange.map(x));

  // hover: the count for the block of time under the pointer (on the brush layer, which is on top)
  const barTip = box.append("div").attr("class", "bar-tip").attr("hidden", true);
  const bars = s.selectAll(".bars rect");

  // the point in the map's popup, marked on the time bar: its block lit in its colour, a tick at its time
  const mark = s.append("g").attr("class", "time-mark");
  markTime = (p) => {
    const at = p && p.date ? p : null;
    const hit = at ? bins.findIndex((b, i) => at.date >= b.x0 && (at.date < b.x1 || i === bins.length - 1)) : -1;
    bars.classed("lit", (b, i) => i === hit).style("fill", (b, i) => (i === hit ? colour(at) : null));
    mark.selectAll("line").data(at ? [at] : []).join("line")
      .attr("x1", (d) => x(d.date)).attr("x2", (d) => x(d.date)).attr("y1", 0).attr("y2", H - M.b)
      .attr("stroke", (d) => colour(d));
  };
  markTime(pinned);                                                // keep a pinned point marked after a redraw (reference points have no time)
  const day = 864e5;
  const stamp = (a, b) => {
    const fine = b - a < day, sameDay = d3.utcDay.floor(a) - d3.utcDay.floor(new Date(b - 1)) === 0;
    if (!fine) return `${d3.utcFormat("%-d %b %Y")(a)} – ${d3.utcFormat("%-d %b %Y")(new Date(b - 1))}`;
    return `${d3.utcFormat("%-d %b %H:%M")(a)} – ${d3.utcFormat(sameDay ? "%H:%M" : "%-d %b %H:%M")(b)} UTC`;
  };
  gb.on("pointermove.tip", (ev) => {
    const [px] = d3.pointer(ev, s.node());
    const when = x.invert(px);
    const b = bins.find((bin) => when >= bin.x0 && when < bin.x1);
    bars.classed("hot", (d) => d === b);
    if (b !== shownBin) { shownBin = b; fadeOutside(b); }
    if (!b) { barTip.attr("hidden", true); return; }
    const scale = s.node().getBoundingClientRect().width / W;          // viewBox units -> CSS pixels
    barTip.attr("hidden", null)
      .html(`<b>${b.length}</b> ${esc(b.length === 1 ? opt.pointNoun[0] : opt.pointNoun[1])}<br>${esc(stamp(b.x0, b.x1))}`);
    // centred over the bar, but kept inside the time bar at either end
    const half = barTip.node().offsetWidth / 2, boxW = box.node().clientWidth;
    barTip.style("left", `${Math.min(boxW - half, Math.max(half, (x(b.x0) + x(b.x1)) / 2 * scale))}px`);
  }).on("pointerleave.tip", () => { bars.classed("hot", false); barTip.attr("hidden", true); shownBin = null; fadeOutside(null); });
}

d3.select("#hint").text("Circle area shows " + opt.sizeLabel.toLowerCase() +
  (opt.sizeScale === "exponential" ? ` (exponential, base ${opt.sizeBase})` : "") + `; ringed, labelled circles are flagged points${opt.flagLabel ? " (" + opt.flagLabel + ")" : ""}` +
  (opt.highlightLargest ? "; the largest shown has a bold label" : "") + ". Scroll or pinch to zoom · drag sideways to spin the map round, up and down to pan when zoomed · hover a point, or click to pin it; a dotted term in its popup opens an explanation · click a chip to hide or show a layer" +
  (timed.length > 1 ? " · drag across the time bar to filter by time." : "."));

// ---- downloads: the data shown (CSV) and a snapshot of the page (PNG) ----
function save(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const csvCell = (v) => { const s = v === null || v === undefined ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
function csvRows() {
  const rows = points.filter(visible);
  const extraKeys = [...new Set(rows.flatMap((p) => p.extra.map(([k]) => k)))];
  const head = ["label", "time_utc", opt.sizeLabel, "latitude", "longitude"]
    .concat(oneKind ? [] : ["kind"], opt.shade ? [opt.shade.label + (opt.shade.unit ? ` (${opt.shade.unit})` : "")] : [],
            ["flagged", "detail", "source"], extraKeys);
  const body = rows.map((p) => {
    const extra = new Map(p.extra);
    return [p.label, p.time ? p.time + (p.precision === "datetime" ? "Z" : "") : "", p.size, p.lat, p.lon]
      .concat(oneKind ? [] : [p.kind], opt.shade ? [p.shade] : [], [p.emphasis ? "Y" : "", p.detail, p.source],
              extraKeys.map((k) => extra.get(k)));
  });
  const heading = [...document.querySelector("h1").childNodes].map((n) => n.textContent.trim()).filter(Boolean).join(" \u00b7 ");
  const notes = [`# ${heading}`]
    .concat(opt.icod ? [`# ICOD ${opt.icod.time}${opt.icod.precision === "datetime" ? "Z" : ""}`] : [],
            [`# ${d3.select("#stats").text()}`]);
  return notes.concat([head].concat(body).map((r) => r.map(csvCell).join(","))).join("\n") + "\n";
}
d3.select("#download").on("click", () => save(new Blob([csvRows()], { type: "text/csv" }), `${opt.fileStem}_data.csv`));

// an SVG drawn onto a canvas needs its CSS written into it, as the page's style sheet doesn't travel
const PAINT = ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray", "opacity",
               "font-size", "font-weight", "font-family", "paint-order", "stroke-linejoin", "display", "visibility"];
function svgImage(node) {
  const clone = node.cloneNode(true);
  const from = [node, ...node.querySelectorAll("*")], to = [clone, ...clone.querySelectorAll("*")];
  from.forEach((el, i) => { const cs = getComputedStyle(el); to[i].setAttribute("style", PAINT.map((k) => `${k}:${cs.getPropertyValue(k)}`).join(";")); });
  const box = node.getBoundingClientRect();
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", box.width);
  clone.setAttribute("height", box.height);
  const img = new Image();
  return new Promise((resolve, reject) => {
    img.onload = () => resolve({ img, w: box.width, h: box.height });
    img.onerror = reject;
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(clone));
  });
}
function wrapText(ctx, text, maxW) {
  const lines = [];
  let line = "";
  for (const w of text.split(/\s+/)) {
    const next = line ? line + " " + w : w;
    if (line && ctx.measureText(next).width > maxW) { lines.push(line); line = w; } else line = next;
  }
  return line ? lines.concat([line]) : lines;
}
async function snapshot() {
  const map = await svgImage(svg.node());
  const bar = document.querySelector("#timebar svg") ? await svgImage(document.querySelector("#timebar svg")) : null;
  const sizeKeyNode = document.querySelector("#size-key");
  const sizes = sizeKeyNode.hidden ? null : await svgImage(sizeKeyNode.querySelector("svg"));
  const root = getComputedStyle(document.documentElement), css = (v) => root.getPropertyValue(v).trim();
  const font = getComputedStyle(document.body).fontFamily, PAD = 20, W = map.w, SCALE = 2;
  const h1 = document.querySelector("h1"), sub = h1.querySelector(".title-line");
  const blocks = [  // [text, size, weight, colour]
    [h1.firstChild.textContent.trim(), 20, 600, css("--ink")],
    sub ? [sub.textContent.trim(), 16, 400, css("--ink-2")] : null,
    [d3.select("#stats").text(), 13, 400, css("--ink-2")],
    noteText ? [noteText, 12, 400, css("--ink-2")] : null,
  ].filter(Boolean);
  const foot = [d3.select("#sources").text(), "Map: d3.js \u00b7 basemap: Natural Earth (public domain)"].filter(Boolean);
  const measure = document.createElement("canvas").getContext("2d");
  const laid = blocks.map(([text, size, weight, colour]) => {
    measure.font = `${weight} ${size}px ${font}`;
    return { lines: wrapText(measure, text, W), size, weight, colour };
  });
  // the key row: the Shade key as swatches and text, then the size key's circles
  const keyH = opt.shade || sizes ? Math.max(16, sizes ? sizes.h : 0) + 4 : 0;
  const textH = laid.reduce((h, b) => h + b.lines.length * b.size * 1.4, 0) + 8 + keyH;
  const footH = foot.length * 16 + 8;
  const H = PAD + textH + map.h + (bar ? bar.h + 6 : 0) + footH + PAD;
  const canvas = document.createElement("canvas");
  canvas.width = (W + 2 * PAD) * SCALE;
  canvas.height = H * SCALE;
  const ctx = canvas.getContext("2d");
  ctx.scale(SCALE, SCALE);
  ctx.fillStyle = css("--bg");
  ctx.fillRect(0, 0, W + 2 * PAD, H);
  let y = PAD;
  ctx.textBaseline = "top";
  for (const b of laid) {
    ctx.font = `${b.weight} ${b.size}px ${font}`;
    ctx.fillStyle = b.colour;
    for (const line of b.lines) { ctx.fillText(line, PAD, y); y += b.size * 1.4; }
  }
  ctx.font = `400 12px ${font}`;
  let x = PAD;
  const textY = y + (keyH - 4 - 14) / 2;                          // key text centred on the row
  if (opt.shade) {
    const items = [...document.querySelectorAll("#shade-key > span")].map((s) => s.textContent);
    items.forEach((text, i) => {
      if (i > 0) {
        ctx.beginPath(); ctx.arc(x + 5, textY + 7, 4.5, 0, 2 * Math.PI);
        ctx.fillStyle = css(`--shade-${i - 1}`); ctx.fill();
        x += 13;
      }
      ctx.fillStyle = css("--ink-2");
      ctx.fillText(text, x, textY);
      x += ctx.measureText(text).width + 12;
    });
    x += 16;
  }
  if (sizes) {
    const label = sizeKeyNode.querySelector("span").textContent;
    ctx.fillStyle = css("--ink-2");
    ctx.fillText(label, x, textY);
    x += ctx.measureText(label).width + 6;
    ctx.drawImage(sizes.img, x, y + (keyH - 4 - sizes.h) / 2, sizes.w, sizes.h);
  }
  y += keyH;
  y += 8;
  ctx.drawImage(map.img, PAD, y, map.w, map.h);
  y += map.h;
  if (bar) { y += 6; ctx.drawImage(bar.img, PAD, y, bar.w, bar.h); y += bar.h; }
  y += 8;
  ctx.font = `400 11px ${font}`;
  ctx.fillStyle = css("--ink-3");
  for (const line of foot) { ctx.fillText(line, PAD, y); y += 16; }
  canvas.toBlob((blob) => save(blob, `${opt.fileStem}_snapshot.png`), "image/png");
}
d3.select("#snapshot").on("click", () => snapshot().catch((err) => alert("The snapshot could not be made: " + err)));

// table view: the points currently shown
const TABLE_MAX = 2000;                                                // rows listed; the count says when there are more
let sortKey = "size", sortDir = -1;
d3.selectAll("#table th").on("click", function () {
  const k = this.dataset.key;
  sortDir = k === sortKey ? -sortDir : (k === "size" || k === "time" ? -1 : 1); sortKey = k; table();
});
function table() {
  const val = (p) => p[sortKey];
  const rows = points.filter(visible).sort((a, b) => {
    const va = val(a), vb = val(b);
    const c = typeof va === "number" || typeof vb === "number" ? d3.ascending(va ?? -Infinity, vb ?? -Infinity) : d3.ascending(String(va), String(vb));
    return sortDir * c || d3.ascending(a.label, b.label);
  });
  d3.select("#table-count").text(rows.length > TABLE_MAX ? `(the first ${fmt(TABLE_MAX)} of ${fmt(rows.length)})` : `(${fmt(rows.length)})`);
  d3.select("#table tbody").selectAll("tr").data(rows.slice(0, TABLE_MAX)).join("tr").html((p) =>
    `<td>${esc(when(p))}</td><td>${esc(p.label)}${p.emphasis ? " ●" : ""}</td><td>${fmt(p.size)}</td>` +
    (oneKind ? "" : `<td>${esc(p.kind)}</td>`) +
    `<td>${d3.format(".3f")(p.lat)}</td><td>${d3.format(".3f")(p.lon)}</td><td>${esc(p.detail)}</td><td>${safeLink(p.source, "link")}</td>`);
}

layout();
draw();
timebar();
table();
'''

################################################################################
## MODEL DATA
################################################################################

md = read_model_data(inputs.list)

map_title = md['Map Title']
map_filename = html_filename(md['Map Filename'])
data_sources = as_json(md.get('Data Sources'), {})       # {"Source name": "https://...", ...}
schema = read_schema(md.get('Schema'))                    # your column names; none = the default names
basemap = choice(md.get('Basemap'), BASEMAPS, 'Basemap', 'land-10m')
size_base = float(2 if md.get('Size Base') in (None, '') else md.get('Size Base'))   # 0 stays 0, and fails the check below
options = {
    'sizeLabel': str(md.get('Size Label') or 'Size'),
    'sizeScale': choice(md.get('Size Scale'), SIZE_SCALES, 'Size Scale', 'area'),
    'sizeBase': size_base,
    'highlightLargest': as_bool(md.get('Highlight Largest'), default=True),
    'pointColour': str(md.get('Point Colour') or '#e31a1c'),
    'kindColours': as_json(md.get('Kind Colours'), {}),
    'contextLabel': str(md.get('Context Label') or 'Context'),
    'linesLabel': str(md.get('Lines Label') or 'Lines'),
    'icod': read_icod(md.get('ICOD')),                                # information cut-off date, shown in the header
    'basemaps': basemap_levels(basemap),                              # coarse to fine, loaded as the reader zooms in
    'projection': PROJECTIONS[choice(md.get('Projection'), list(PROJECTIONS), 'Projection', 'Equirectangular')],
    'latitudeRange': read_latitude_range(md.get('Latitude Range')),   # the band shown; default leaves out Antarctica
    'centerLongitude': read_center_longitude(md.get('Center Longitude')),  # middle of the map when the page opens
    'pointNoun': read_point_noun(md.get('Point Noun')),               # [singular, plural] for counts on the page
    'flagLabel': str(md.get('Flag Label') or '').strip(),             # what a flag means, e.g. "M 6.0+"
    'shade': read_shade(md.get('Shade')),                             # colour classes, e.g. by depth
    'minimumSizeNote': str(md.get('Minimum Size Note') or ''),        # why the filter, shown under the title
    'minimumSizeReason': str(md.get('Minimum Size Reason') or ''),    # the longer why, behind "Why?"
    'glossary': read_glossary(md.get('Glossary')),                    # terms explained in a second popup
    'titleHasCount': '{n}' in map_title,                              # then the stats line leaves the count out
}
options['fileStem'] = os.path.splitext(map_filename)[0]                # names the page's downloads
minimum_size = read_minimum_size(md.get('Minimum Size'))              # smaller points are left out, and the page says so
if options['sizeScale'] == 'exponential' and not size_base > 0:
    raise ValueError('Size Base must be a number above 0, not %r' % md.get('Size Base'))

################################################################################
## BODY
################################################################################

## The wired tables, by role: the first of inputs.tables, or inputs.table, is the points table by default
wired = list(getattr(inputs, 'tables', None) or []) or [inputs.table]
roles = read_roles(md.get('Table Roles'), len(wired))
tables = {role: strip_cv_types(t) for role, t in zip(roles, wired)}

points_in = tables['points']
points, dropped = locate(select_columns(points_in, schema['points'], 'points'))
points = read_times(points)
points['size'] = read_sizes(points['size'])
points, n_below = apply_minimum_size(points, minimum_size)
extras = tooltip_values(points_in, schema['tooltip'], points.index)

context = None
if 'context' in tables:
    context, _ = locate(select_columns(tables['context'], schema['context'], 'context'))
areas = read_areas(select_columns(tables['areas'], schema['areas'], 'areas')) if 'areas' in tables else []
lines = read_lines(select_columns(tables['lines'], schema['lines'], 'lines')) if 'lines' in tables else []

stats = overall_stats(len(points_in), points, dropped, context, points_in_areas(points, areas),
                      options['latitudeRange'], minimum_size, n_below)
kind_stats_table = kind_table(points)
payload = map_payload(points, context, areas, stats, options, data_sources, extras, lines)

with open(map_filename, 'w', encoding='utf-8') as f:
    f.write(render_html(payload, fill_title(map_title, stats),
                        fill_title(md['Page Title'], stats) if md.get('Page Title') else None, options['pointColour']))

################################################################################
## OUTPUTS
################################################################################

## Map Stats (JSON): overall stats, plus the parameters this run used
outputs.string = json.dumps({'Overall Stats': stats, 'Parameters': md}, indent=4)

## Map Table: one row per kind
outputs.table = kind_stats_table

## Map (downloadable d3 page)
outputs.resource = map_filename

################################################################################
## SUMMARY
################################################################################

print('%d of %d points mapped; not mapped: %s' % (stats['# Mapped'], stats['# of Rows'],
                                                  stats['Not Mapped by Reason'] or 'none'))
if minimum_size is not None:
    print('Minimum Size %s: %d smaller points left out' % (minimum_size, n_below))
print('Time: %s' % ('%s to %s' % (stats['First'], stats['Last']) if stats['First'] else 'none'))
print('Largest: %s' % (stats['Largest'] or 'no sizes'))
print('Context points: %d; areas: %s' % (stats['# of Context Points'], stats['Points by Area'] or 'none'))
print('Wrote %s' % map_filename)
print()
print(kind_stats_table.to_string(index=False))
