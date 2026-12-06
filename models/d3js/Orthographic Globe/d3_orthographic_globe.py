"""
Build a d3.js globe page from a table of lines (Brewlytics Python Script
functional).

The script reads a table of lines, such as routes, pipelines or power lines, in
WKT. It checks and summarises them, and writes one self-contained
interactive HTML page: a globe the reader can turn, with each line's
**width** showing a value, its **colour** showing its kind or when it
started, and a **dashed** line marking one that isn't in use yet. An optional points layer
adds places such as stations or ports. The page has CSS, JavaScript and data
inline; d3, topojson-client and the basemap are loaded from a CDN.

Inputs
------
inputs.tables : list of pandas.DataFrame
    Up to two tables, in the order the Table Roles parameter gives (default
    ``["lines", "points"]``). Only ``lines`` is required. Column names
    below are the defaults; the Schema parameter maps them to other names.

    lines : one row per line
        label : str
            The line's name. Rows with the same label are one line: the
            page highlights and counts them together.
        wkt : str
            A ``LINESTRING`` or ``MULTILINESTRING`` in WKT, longitude
            first (WGS-84).
        size : str or float, optional
            The value the line's width shows. Blank is drawn at mid width
            and faint, so an unknown value doesn't read as a small one.
        time : str, optional
            When the line started: a year, ``YYYY-MM``, ``YYYY-MM-DD`` or
            ISO date-time. Adds a year slider, and sets the colour when
            there are no kinds.
        kind : str, optional
            A group the line belongs to, e.g. a route or an operator.
            Each kind gets a colour, and its chip shows or hides it.
        dashed : str, optional
            ``Y`` to dash the line: e.g. planned, not yet in use.
        detail, source : str, optional
            Text for the tooltip, and an absolute http(s) link.
    points : one row per point, optional
        label, longitude, latitude, and optional size (the dot's area),
        detail, source, and lines: the labels of the lines that meet at
        the point, separated by ``;``. Pointing at a point then lights up
        its lines, and pointing at a line lights up its points.
inputs.table : pandas.DataFrame
    Used as the lines table when ``inputs.tables`` is empty.
inputs.resources : list of str
    The configuration as JSON files (``resources[0]`` usually), each given
    as a file path. Read first, in order.
inputs.list : list of str
    JSON objects, merged after the resources, so a key here wins. One
    string holding the whole configuration works, and so does one string
    per parameter.

    The configuration's keys:

    Map Title : str
        Page title. ``{n}`` becomes the number of lines (distinct labels)
        and ``{largest}`` the label of the line with the largest size. A
        line break starts a lighter subtitle.
    Page Title : str, optional
        The name in the browser tab; default Map Title's first line.
    Map Filename : str
        Output file name; spaces become ``_``, the extension is forced to
        ``.html``.
    Data Sources : str or dict, optional
        ``{"label": "url"}``, shown as links under the map.
    ICOD : str, optional
        Information cut-off date: when the data were current. Shown first
        in the header and in the download.
    Note : str, optional
        One line under the title, e.g. how old the data are and what that
        leaves out.
    Table Roles : str or list, optional
        What each wired table is, in wiring order; default
        ``["lines", "points"]``.
    Schema : str or dict, optional
        Which of your columns fills each field, per table::

            {"lines": {"label": "name", "size": "flow"},
             "points": {"label": "station"},
             "tooltip": {"lines": ["owner"], "points": ["country"]}}

        A string names a column; any other value (``true``, a number, or
        ``{"value": "text"}``) is a constant for every row. ``tooltip``
        lists extra columns for each table's tooltip; a plain list means
        the lines table.
    Width Label : str, optional
        What ``size`` measures, e.g. ``Flow``. Default ``Size``.
    Width Unit : str, optional
        Its unit, e.g. ``MW``.
    Width Scale : str, optional
        ``linear`` (default): width grows with the value. ``log``: with
        its logarithm, for values that span several orders of magnitude.
        A log scale needs every size above 0.
    Colour By : str, optional
        ``kind``, ``time`` or ``none`` (every line Line Colour). Default
        ``kind`` if any line has one, else ``time`` if any has one.
    Kind Label : str, optional
        What ``kind`` is, for the key, e.g. ``Route``. Default ``Kind``.
    Kind Colours : list or dict, optional
        Colours for the kinds: a list, taken in order by the kinds from
        most lines to fewest, or ``{"kind": "colour"}``, with any kind not
        named taking the next default. Default ColorBrewer Dark2; kinds
        beyond the colours are grey.
    Time Colours : list or dict, optional
        Colours from the earliest time to the latest: a list, or
        ``{"colours": [...], "dark": [...]}`` with a second list for dark
        mode. Default a ColorBrewer YlGnBu ramp.
    Time Label : str, optional
        What ``time`` is, for the colour key, e.g. ``In service``. Default
        ``Started``.
    Line Colour : str, optional
        Colour of lines when there are no kinds or times. Default
        ``#2171b5``.
    Dashed Label : str, optional
        What a dashed line means, for the key, e.g. ``Planned``.
    Lines Label, Points Label : str, optional
        Names of the two layers on the page. Defaults ``Lines``, ``Points``.
    Line Noun : str or list, optional
        What a line is, for counts: ``"pipeline"`` or ``["route", "routes"]``.
    Center Longitude, Center Latitude : float, optional
        The point that faces the reader when the page opens. Defaults 0, 20.
    Basemap : str, optional
        ``land`` or ``countries`` (with borders) and the finest scale to
        sharpen to as the reader zooms in: ``land-10m`` (default),
        ``land-50m``, ``land-110m``, ``countries-10m``, ``countries-50m``,
        ``countries-110m``; or ``none``. The page opens on 1:110m and loads
        1:50m and 1:10m only when zoomed in that far.

Outputs
-------
outputs.resource : str
    The page (HTML).
outputs.string : str
    Map Stats (JSON): rows read and drawn, lines, dashed lines, the lines
    of each kind, the first and last time, the size range, the largest
    line, points mapped and not mapped, the point-line links and any whose
    line label was not found, and the parameters.
outputs.table : pandas.DataFrame
    One row per line: label, parts, size, time, kind, dashed.

Raises
------
ValueError
    If a parameter or Schema entry is unknown or wrong, a required column
    is missing, a time can't be read, or a WKT isn't a line.
"""

from brewlytics import *

## for more information see the associated markdown file (info button)
## Or use help('brewlytics') to see help documentation in the print output

################################################################################
##
## D3.JS ORTHOGRAPHIC GLOBE
##
################################################################################
## CHANGE LOG
##==============================================================================
## 2026-12-04 - Initial code: lines table (+ optional points) -> self-contained
##              d3 globe page
## 2026-12-05 - Renamed from Line Globe to Orthographic Globe, after its
##              d3 method
## 2026-12-06 - The year slider stays hidden when no line has a time: its
##              display rule had overridden the hidden attribute
## 2026-12-06 - The width key's values stay within the sizes: rounding had
##              shown 200 kt for a largest line of 165
## 2026-12-06 - A linear width key steps evenly (10,000, 20,000 km), not
##              7,000, 10,000 and the largest
##
################################################################################
################################################################################

import html
import json
import math
import os
import re
import urllib.parse
from datetime import datetime, timezone

import pandas as pd
import shapely.wkt
from shapely.geometry import LineString, MultiLineString, mapping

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
## Natural Earth scales, coarse to fine, and the zoom at which each takes over (1 = the whole globe)
BASEMAP_SCALES = [('110m', 1), ('50m', 1.5), ('10m', 3)]
WIDTH_SCALES = ['linear', 'log']
## ColorBrewer YlGnBu: pale (earliest) to dark (latest) on a light page, and the reverse on a dark one
TIME_COLOURS = ['#7fcdbb', '#41b6c4', '#1d91c0', '#225ea8', '#253494', '#081d58']
TIME_COLOURS_DARK = ['#225ea8', '#1d91c0', '#41b6c4', '#7fcdbb', '#c7e9b4', '#edf8b1']
## ColorBrewer Dark2: one colour per kind, readable on light and dark pages
KIND_COLOURS = ['#1b9e77', '#d95f02', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d', '#666666']
COLOUR_BY = ['kind', 'time', 'none']

FIELDS = {'lines': ['label', 'wkt', 'size', 'time', 'kind', 'dashed', 'detail', 'source'],
          'points': ['label', 'longitude', 'latitude', 'size', 'detail', 'source', 'lines']}
REQUIRED = {'lines': ['label', 'wkt'],
            'points': ['label', 'longitude', 'latitude']}
SCHEMA_KEYS = ['lines', 'points', 'tooltip']
DEFAULT_ROLES = ['lines', 'points']

YEAR = re.compile(r'^(\d{1,4})(?:\.0+)?$')          # 1999, or 1999.0 from a numeric column
MONTH = re.compile(r'^(\d{1,4})-(\d{2})$')           # 1999-04

################################################################################
################################################################################
## FUNCTIONS
################################################################################
################################################################################

def resource_text(path):
    """A resource's text; brew hands a resource over as a file path."""
    with open(path, encoding='utf-8-sig') as f:
        return f.read()


def read_model_data(json_strings):
    """Merge the model's JSON configuration strings into one dict; a later key wins."""
    md = dict()
    for s in json_strings:
        md.update(json.loads(s))
    return md


def as_json(value, empty):
    """A structured parameter as given, parsed from JSON text, or ``empty`` when blank."""
    if isinstance(value, (dict, list)):
        return value
    if value is None or str(value).strip() == '':
        return empty
    return json.loads(value)


def as_bool(value):
    """True for ``true``, ``1``, ``yes`` or ``y`` (any case)."""
    return str(value).strip().lower() in ('true', '1', 'yes', 'y')


def choice(value, options, name, default):
    """
    Read a parameter that must be one of a few values.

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
    """``'My Globe.png'`` -> ``'My_Globe.html'``."""
    stem = os.path.splitext(name.strip().replace(' ', '_'))[0]
    return '%s.html' % stem


def strip_cv_types(df):
    """Drop brew's column-type suffixes (``'label{string}'`` -> ``'label'``); every cell as trimmed text."""
    out = df.copy()
    out.columns = [column_name.split('{')[0] for column_name in out.columns]
    ## object first: filling '' into an all-blank (float) column is an error in later pandas
    return out.astype(object).fillna('').astype(str).apply(lambda c: c.str.strip())


def read_roles(value, n_tables):
    """
    Read the Table Roles parameter: one role per wired table.

    Raises
    ------
    ValueError
        If a role is unknown or repeated, more tables are wired than roles
        named, or no table is the lines table.
    """
    roles = as_json(value, list(DEFAULT_ROLES))
    roles = [roles] if isinstance(roles, str) else [str(r) for r in roles]
    if sorted(set(roles) - set(DEFAULT_ROLES)) or len(set(roles)) != len(roles):
        raise ValueError('Table Roles must be distinct, from %s; got %s' % (DEFAULT_ROLES, roles))
    if n_tables > len(roles):
        raise ValueError('%d tables are wired but Table Roles names %d: %s' % (n_tables, len(roles), roles))
    roles = roles[:n_tables]
    if 'lines' not in roles:
        raise ValueError('Table Roles %s has no "lines" table' % roles)
    return roles


def read_schema(value):
    """
    Read and check the Schema parameter.

    Returns
    -------
    dict
        ``lines`` and ``points`` (``{field: column name or constant}``) and
        ``tooltip`` (``{"lines": [...], "points": [...]}``).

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
    tooltip = schema.get('tooltip') or []
    tooltip = {'lines': tooltip} if isinstance(tooltip, (list, str)) else dict(tooltip)
    problems.append('unknown tooltip tables: %s' % sorted(set(tooltip) - set(DEFAULT_ROLES)))
    problems = [p for p in problems if not p.endswith('[]')]
    if problems:
        raise ValueError('Schema: ' + '; '.join(problems) + '. Fields are %s.' % FIELDS)
    out['tooltip'] = {role: [tooltip[role]] if isinstance(tooltip.get(role), str) else list(tooltip.get(role) or [])
                      for role in DEFAULT_ROLES}
    return out


def select_columns(table, mapping_, role):
    """
    Rename a table's columns to the script's field names.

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


def tooltip_values(table, columns, index, role):
    """
    The extra tooltip columns for each kept row.

    Returns
    -------
    list of list
        ``[[column, value], ...]`` per row, blank values left out.

    Raises
    ------
    ValueError
        Naming tooltip columns the table doesn't have.
    """
    missing = [c for c in columns if c not in table.columns]
    if missing:
        raise ValueError('tooltip columns not in the %s table: %s' % (role, missing))
    return [[[c, table.at[i, c]] for c in columns if table.at[i, c] != ''] for i in index]


def read_numbers(values):
    """A text column as floats; None where blank or not a finite number."""
    numbers = pd.to_numeric(values.where(values != '', None), errors='coerce').astype(float)
    return [float(v) if math.isfinite(v) else None for v in numbers]


def parse_time(text):
    """
    Read one time value.

    Returns
    -------
    iso : str
        ``YYYY-MM-DD`` (4-digit year), with ``THH:MM:SS`` in UTC for a
        date-time. Sortable as text.
    precision : str
        ``year``, ``month``, ``day`` or ``datetime``.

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
    return '%04d-%02d-%02dT%02d:%02d:%02d' % (t.year, t.month, t.day, t.hour, t.minute, t.second), 'datetime'


def show_time(iso, precision):
    """An ISO time at its own precision: ``'1999'``, ``'1999-04'``, ``'1999-04-02'`` or ``'1999-04-02 10:00:00'``."""
    if precision == 'year':
        return str(int(iso[:4]))
    if precision == 'month':
        return '%d-%s' % (int(iso[:4]), iso[5:7])
    if precision == 'day':
        return '%d-%s' % (int(iso[:4]), iso[5:10])
    return '%d-%s' % (int(iso[:4]), iso[5:].replace('T', ' '))


def read_times(rows):
    """
    Parse the ``time`` column; blank times stay blank.

    Returns
    -------
    pandas.DataFrame
        Copy with ``time`` as ISO text and a ``precision`` column.

    Raises
    ------
    ValueError
        Naming every row whose time can't be read.
    """
    parsed, bad = [], []
    for label, text in zip(rows['label'], rows['time']):
        if text == '':
            parsed.append(('', ''))
            continue
        try:
            parsed.append(parse_time(text))
        except ValueError:
            parsed.append(('', ''))
            bad.append('%s (%r)' % (label, text))
    if bad:
        raise ValueError('time must be a year, YYYY-MM, YYYY-MM-DD or ISO date-time: %s' % '; '.join(bad[:20]))
    out = rows.copy()
    out['time'] = [p[0] for p in parsed]
    out['precision'] = [p[1] for p in parsed]
    return out


def read_geometry(rows):
    """
    Read the lines table's WKT.

    Returns
    -------
    list of shapely geometry
        One LineString or MultiLineString per row.

    Raises
    ------
    ValueError
        Naming every row whose WKT isn't a non-empty LINESTRING or
        MULTILINESTRING with longitudes and latitudes in range.
    """
    geoms, bad = [], []
    for label, text in zip(rows['label'], rows['wkt']):
        try:
            geom = shapely.wkt.loads(text)
        except Exception:
            geom = None
        ok = isinstance(geom, (LineString, MultiLineString)) and not geom.is_empty
        if ok:
            x0, y0, x1, y1 = geom.bounds
            ok = -180 <= x0 and x1 <= 180 and -90 <= y0 and y1 <= 90
        geoms.append(geom if ok else None)
        if not ok:
            bad.append(label)
    if bad:
        raise ValueError('lines wkt must be a LINESTRING or MULTILINESTRING, longitude first, in degrees: %s'
                         % bad[:20])
    return geoms


def read_points(rows):
    """
    Keep the points with usable coordinates.

    Returns
    -------
    points : pandas.DataFrame
        The usable rows, with ``longitude``, ``latitude`` and ``size`` as numbers.
    n_dropped : int
        Rows left out: blank, not a number, or out of range.
    """
    lon = pd.Series(read_numbers(rows['longitude']), index=rows.index, dtype=float)
    lat = pd.Series(read_numbers(rows['latitude']), index=rows.index, dtype=float)
    ok = lon.abs().le(180) & lat.abs().le(90)
    out = rows[ok].copy()
    out['longitude'], out['latitude'] = lon[ok], lat[ok]
    out['size'] = pd.Series(read_numbers(out['size']), index=out.index, dtype=object)
    out['lines'] = [split_labels(t) for t in out['lines']]
    return out, int((~ok).sum())


def split_labels(text):
    """``'A; B;'`` -> ``['A', 'B']``: the line labels a point lists."""
    return [t.strip() for t in str(text).split(';') if t.strip()]


def read_noun(value, default):
    """``"route"`` -> ``["route", "routes"]``; a two-item list as given."""
    noun = as_json(value, None) if isinstance(value, (list, dict)) or str(value or '').strip().startswith('[') else value
    if noun is None or str(noun).strip() == '':
        noun = default
    if isinstance(noun, str):
        return [noun.strip(), noun.strip() + 's']
    if isinstance(noun, list) and len(noun) == 2:
        return [str(n) for n in noun]
    raise ValueError('Line Noun must be a word or ["singular", "plural"], not %r' % (value,))


def read_time_colours(value):
    """
    Read the Time Colours parameter.

    Returns
    -------
    dict
        ``{"colours": [...], "dark": [...]}``, at least two each.

    Raises
    ------
    ValueError
        If either list has fewer than two colours.
    """
    spec = as_json(value, None)
    if spec is None:
        return {'colours': TIME_COLOURS, 'dark': TIME_COLOURS_DARK}
    if isinstance(spec, list):
        spec = {'colours': spec}
    colours = [str(c) for c in spec.get('colours', [])]
    dark = [str(c) for c in spec.get('dark') or colours]
    if len(colours) < 2 or len(dark) < 2:
        raise ValueError('Time Colours needs at least two colours, earliest first: %r' % (value,))
    return {'colours': colours, 'dark': dark}


def kind_counts(rows):
    """
    The kinds, from most lines to fewest (then by name).

    Returns
    -------
    list of (str, int)
        Each non-blank kind and its number of lines (distinct labels).
    """
    kinds = rows[rows['kind'] != ''].drop_duplicates(['kind', 'label'])['kind'].value_counts()
    return sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))


def kind_colours(kinds, value):
    """
    A colour for each kind, from the Kind Colours parameter.

    Parameters
    ----------
    kinds : list of str
        The kinds, most lines first.
    value : str, list, dict or None
        A list of colours, taken in order; ``{"kind": "colour"}``, with any
        kind not named taking the next unused default; or None for
        ``KIND_COLOURS``.

    Returns
    -------
    dict
        Kind to colour. Kinds beyond the colours are left out (drawn grey).

    Raises
    ------
    ValueError
        If the value is neither a list nor a dict.
    """
    spec = as_json(value, None)
    if spec is None or isinstance(spec, list):
        palette = [str(c) for c in (spec or KIND_COLOURS)]
        return dict(zip(kinds, palette))
    if not isinstance(spec, dict):
        raise ValueError('Kind Colours must be a list of colours or {"kind": "colour"}, not %r' % (value,))
    named = {str(k): str(c) for k, c in spec.items()}
    spare = iter(c for c in KIND_COLOURS if c not in named.values())
    out = {}
    for k in kinds:
        colour = named.get(k) or next(spare, None)
        if colour:
            out[k] = colour
    return out


def read_colour_by(value, rows):
    """The Colour By parameter; by default ``kind`` if any line has one, else ``time`` if any has one, else ``none``."""
    if value not in (None, ''):
        return choice(value, COLOUR_BY, 'Colour By', 'kind')
    return 'kind' if (rows['kind'] != '').any() else 'time' if (rows['time'] != '').any() else 'none'


def read_degrees(value, name, default, limit):
    """A longitude or latitude parameter as a float within +/- ``limit``."""
    if value is None or str(value).strip() == '':
        return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = float('nan')
    if not (math.isfinite(v) and abs(v) <= limit):
        raise ValueError('%s must be a number from -%d to %d, not %r' % (name, limit, limit, value))
    return v


def read_icod(value):
    """The ICOD as ``{"time", "precision"}``; None when blank."""
    if value is None or str(value).strip() == '':
        return None
    try:
        iso, precision = parse_time(value)
    except ValueError:
        raise ValueError('ICOD must be a date or ISO date-time, not %r' % (value,)) from None
    return {'time': iso, 'precision': precision}


def rounded(coords, places=4):
    """GeoJSON coordinates rounded to ``places`` decimals (about 10 m at 4), to keep the page small."""
    if isinstance(coords, (int, float)):
        return round(coords, places)
    return [rounded(c, places) for c in coords]


def n_parts(geom):
    """How many LineStrings a geometry has."""
    return len(geom.geoms) if geom.geom_type == 'MultiLineString' else 1


def line_stats(rows, n_rows, points, n_points_in, n_points_dropped, width_scale):
    """
    Map Stats for the lines and points drawn.

    Raises
    ------
    ValueError
        If the width scale is ``log`` and a size isn't above 0.
    """
    sized = [s for s in rows['size'] if s is not None]
    if width_scale == 'log' and any(s <= 0 for s in sized):
        raise ValueError('Width Scale log needs every size above 0; found %s' % min(sized))
    labels = list(dict.fromkeys(rows['label']))
    known = set(labels)
    largest = None
    if sized:
        top = rows[[s is not None for s in rows['size']]].sort_values(['size', 'label'], ascending=[False, True]).iloc[0]
        largest = {'label': top['label'], 'size': float(top['size'])}
    timed = rows[rows['time'] != ''].sort_values('time')
    dashed_labels = set(rows.loc[[as_bool(d) for d in rows['dashed']], 'label'])
    return {'# of Rows': n_rows,
            '# of Lines': len(labels),
            '# of Parts': int(sum(n_parts(g) for g in rows['geometry'])),
            '# Dashed': len(dashed_labels),
            '# Without Time': int(len(set(rows.loc[rows['time'] == '', 'label']))),
            'Kinds': dict(kind_counts(rows)),
            'First': timed['time'].iloc[0][:4].lstrip('0') if len(timed) else '',
            'Last': timed['time'].iloc[-1][:4].lstrip('0') if len(timed) else '',
            'Size Range': [min(sized), max(sized)] if sized else [],
            '# Without Size': int(len(set(rows.loc[[s is None for s in rows['size']], 'label']))),
            'Largest': largest,
            '# of Point Rows': n_points_in,
            '# of Points': 0 if points is None else len(points),
            '# Points Not Mapped': n_points_dropped,
            '# Point Links': 0 if points is None else int(sum(len(ls) for ls in points['lines'])),
            '# Point Links Not Found': 0 if points is None else
                int(sum(l not in known for ls in points['lines'] for l in ls))}


def line_table(rows):
    """Map Table: one row per line label."""
    out = []
    for label, group in rows.groupby('label', sort=False):
        sizes = [s for s in group['size'] if s is not None]
        times = sorted((t, p) for t, p in zip(group['time'], group['precision']) if t)
        out.append({'Line': label, 'Parts': int(sum(n_parts(g) for g in group['geometry'])),
                    'Size': max(sizes) if sizes else None,
                    'Time': show_time(*times[0]) if times else '',
                    'Kind': next((k for k in group['kind'] if k), ''),
                    'Dashed': 'Y' if any(as_bool(d) for d in group['dashed']) else ''})
    return pd.DataFrame(out, columns=['Line', 'Parts', 'Size', 'Time', 'Kind', 'Dashed'])


def globe_payload(rows, line_extras, points, point_extras, stats, options, sources):
    """The data embedded in the page: lines (GeoJSON geometry) and points, plus the stats and options."""
    lines = [{'label': r.label, 'size': r.size, 'time': r.time, 'precision': r.precision, 'kind': r.kind,
              'dashed': as_bool(r.dashed), 'detail': r.detail, 'source': r.source, 'extra': extra,
              'geometry': {'type': r.geometry.geom_type, 'coordinates': rounded(mapping(r.geometry)['coordinates'])}}
             for r, extra in zip(rows.itertuples(index=False), line_extras)]
    lines.sort(key=lambda l: (-(l['size'] if l['size'] is not None else -1e300), l['label']))   # thick first, thin on top
    pts = [] if points is None else [
        {'label': p.label, 'lon': round(p.longitude, 5), 'lat': round(p.latitude, 5), 'size': p.size,
         'detail': p.detail, 'source': p.source, 'lines': p.lines, 'extra': extra}
        for p, extra in zip(points.itertuples(index=False), point_extras)]
    return {'overall': stats, 'options': options, 'sources': [{'label': k, 'url': v} for k, v in sources.items()],
            'lines': lines, 'points': pts}


def fill_title(title, stats):
    """``{n}`` -> the number of lines; ``{largest}`` -> the largest line's label."""
    largest = stats['Largest']['label'] if stats['Largest'] else ''
    return title.replace('{n}', '{:,}'.format(stats['# of Lines'])).replace('{largest}', largest)


def title_lines(title):
    """The title's non-blank lines, trimmed."""
    return [line.strip() for line in str(title).splitlines() if line.strip()]


def heading_html(title):
    """The title's first line, then any further lines as a lighter subtitle (escaped HTML)."""
    first, *rest = title_lines(title) or ['']
    return html.escape(first) + ''.join(' <span class="title-line">%s</span>' % html.escape(line) for line in rest)


def icon_colour(options):
    """The page icon's colour: the first kind's, a dark time colour, or Line Colour."""
    if options['colourBy'] == 'kind' and options['kinds'] and options['kinds'][0]['colour']:
        return options['kinds'][0]['colour']
    if options['colourBy'] == 'time':
        return options['timeColours']['colours'][-2]
    return options['lineColour']


def page_icon(colour):
    """The page's icon as a ``data:`` URL: a globe outline with one line across it, in ``colour``."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           '<circle cx="16" cy="16" r="13" fill="none" stroke="%s" stroke-width="2.5"/>'
           '<path d="M5 20 C 11 9, 21 23, 27 12" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>'
           '</svg>') % (colour, colour)
    return 'data:image/svg+xml,' + urllib.parse.quote(svg)


def render_html(payload, title, page_title=None, icon_colour='#225ea8'):
    """The complete, self-contained page: CSS, JavaScript and data inline."""
    data = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    page = (PAGE.replace('__CSS__', PAGE_CSS)
                .replace('__JS__', PAGE_JS)
                .replace('__D3__', D3_URL)
                .replace('__TOPOJSON__', TOPOJSON_URL)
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
    <button id="snapshot" class="icon" title="Save a snapshot of the page (PNG)" aria-label="Save a snapshot of the page (PNG)"><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 5.5h2.5L6 3.5h4l1.5 2H14v7.5H2z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><circle cx="8" cy="9" r="2.3" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>
    <button id="download" class="icon" title="Download the lines shown (CSV)" aria-label="Download the lines shown (CSV)"><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M2.5 11v2.5h11V11" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
  </div>
</div>
<div class="keys" id="keys"></div>
<div id="years" hidden>
  <input id="year" type="range" step="1" aria-label="Show the lines that started by this year">
  <span id="year-label"></span>
</div>
<div id="chart"><div id="tip" class="tip" hidden></div></div>
<details class="how"><summary>How to use</summary><p class="hint" id="hint"></p></details>
<footer>
  <p class="sources" id="sources"></p>
  <p class="sources">Built with <a href="https://d3js.org/" target="_blank" rel="noopener">d3.js</a> v__D3VERSION__ &middot;
    globe: <a href="https://d3js.org/d3-geo" target="_blank" rel="noopener">d3-geo</a> orthographic &middot;
    basemap: <a href="https://github.com/topojson/world-atlas" target="_blank" rel="noopener">world-atlas</a>
    (<a href="https://www.naturalearthdata.com/" target="_blank" rel="noopener">Natural Earth</a>, public domain)</p>
</footer>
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
  --rule: #e4e4df; --land: #e2e2dc; --sea: #f4f6f7; --grat: #e6e9ea; --pt: #3a3a36; --tip-bg: #ffffff;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #1a1a19; --ink: #ecece8; --ink-2: #b4b4ad; --ink-3: #9a9a93;
    --rule: #33332f; --land: #34342f; --sea: #121414; --grat: #222525; --pt: #d8d8d2; --tip-bg: #262624; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #1a1a19; --ink: #ecece8; --ink-2: #b4b4ad; --ink-3: #9a9a93;
  --rule: #33332f; --land: #34342f; --sea: #121414; --grat: #222525; --pt: #d8d8d2; --tip-bg: #262624; color-scheme: dark;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }      /* hidden wins over any display rule, e.g. #years */
body {
  margin: 0 auto; padding: 24px 16px; max-width: 1100px; background: var(--bg); color: var(--ink);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
}
h1 { font-size: 20px; margin: 0 0 4px; font-weight: 600; }
h1 .title-line { display: block; font-size: 16px; font-weight: 400; color: var(--ink-2); margin-top: 2px; }
.sub { margin: 0; color: var(--ink-2); }
.note { margin: 4px 0 0; font-size: 13px; color: var(--ink-2); max-width: 900px; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 16px 0 8px; }
button {
  font: inherit; font-size: 13px; color: var(--ink-2); background: none;
  border: 1px solid var(--rule); border-radius: 999px; padding: 3px 10px; cursor: pointer;
}
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips button.on { color: var(--ink); border-color: var(--ink-3); }
.chips button:not(.on) { text-decoration: line-through; opacity: 0.55; }
.keys .chips button { font-size: 12px; padding: 2px 9px; }
.chips .swatch { display: inline-block; width: 14px; height: 3px; border-radius: 2px; margin: 0 6px 3px 0; vertical-align: middle; }
.tools { display: flex; gap: 6px; margin-left: auto; }
button.icon { padding: 3px 8px; line-height: 0; }
button.icon:hover { color: var(--ink); border-color: var(--ink-3); }
.keys { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 28px; margin: 0 0 8px 2px;
        font-size: 12px; color: var(--ink-2); }
.keys .key { display: flex; align-items: center; gap: 6px; }
.keys svg { overflow: visible; }
.keys text { fill: var(--ink-2); font-size: 11px; }
#years { display: flex; align-items: center; gap: 10px; margin: 0 0 6px; font-size: 13px; color: var(--ink-2); }
#year { flex: 1; max-width: 520px; accent-color: var(--ink-3); }
#year-label b { color: var(--ink); }
#chart { position: relative; width: 100%; }
#chart svg { width: 100%; display: block; cursor: grab; touch-action: none; }
#chart svg.dragging { cursor: grabbing; }
.sphere { fill: var(--sea); stroke: var(--rule); }
.graticule { fill: none; stroke: var(--grat); stroke-width: 0.6; }
.land { fill: var(--land); stroke: var(--bg); stroke-width: 0.4; }
.line { fill: none; stroke-linecap: round; stroke-linejoin: round; stroke-opacity: 0.9; pointer-events: none; }
.line.dashed { stroke-dasharray: 3 3; stroke-linecap: butt; stroke-opacity: 0.5; }   /* not in use: present, but quieter */
.line.nosize { stroke-opacity: 0.35; }                                              /* no size: mid width, faint */
.lines.dim .line { stroke-opacity: 0.12; }
.lines.dim .line.hot { stroke-opacity: 1; }
.hit { fill: none; stroke: transparent; stroke-width: 9; cursor: pointer; pointer-events: stroke; }
/* points stay quiet until they or their lines are pointed at; the transparent stroke widens the target */
.pt { fill: var(--pt); fill-opacity: 0.28; stroke: transparent; stroke-width: 6; cursor: pointer; }
.points.dim .pt { fill-opacity: 0.1; }
.points .pt.hot { fill-opacity: 0.95; stroke: var(--bg); stroke-width: 1; }
.hint { font-size: 12px; color: var(--ink-3); margin: 4px 0 0; }
details.how { margin-top: 8px; }
details.how summary { font-size: 12px; color: var(--ink-3); cursor: pointer; }
footer { margin-top: 10px; }
.sources { font-size: 12px; color: var(--ink-3); margin: 0 0 2px; }
.sources a { color: inherit; }
.tip {
  position: absolute; top: 8px; right: 8px; width: min(340px, calc(100% - 16px)); z-index: 2;
  background: var(--tip-bg); color: var(--ink); border: 1px solid var(--rule);
  border-radius: 6px; padding: 8px 12px; font-size: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}
.tip b { font-weight: 600; font-size: 13px; }
.tip .meta { color: var(--ink-2); margin-top: 2px; }
.tip a { color: inherit; }
'''

PAGE_JS = r'''
const data = JSON.parse(document.getElementById("map-data").textContent);
const opt = data.options, o = data.overall;
const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
// URLs from the data become links only if they are absolute http(s)
const safeUrl = (u) => {
  try { const p = new URL(String(u)); return p.protocol === "http:" || p.protocol === "https:" ? p.href : null; }
  catch (err) { return null; }
};
const safeLink = (u, text) => { const s = safeUrl(u); return s ? `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(text)}</a>` : ""; };
const num = d3.format(",");
const fmt = (v) => (v === null ? "" : (Math.abs(v) >= 1000 ? d3.format(",.0f")(v) : d3.format(",.4~g")(v)));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function when(t, precision) {
  if (!t) return "";
  const y = +t.slice(0, 4), m = +t.slice(5, 7), d = +t.slice(8, 10);
  if (precision === "year") return String(y);
  if (precision === "month") return `${MONTHS[m - 1]} ${y}`;
  if (precision === "day") return `${d} ${MONTHS[m - 1]} ${y}`;
  return `${d} ${MONTHS[m - 1]} ${y} ${t.slice(11, 16)} UTC`;
}
const yearOf = (l) => (l.time ? +l.time.slice(0, 4) : null);
const noun = (n) => (n === 1 ? opt.lineNoun[0] : opt.lineNoun[1]);
const withUnit = (v) => `${fmt(v)}${opt.widthUnit ? " " + opt.widthUnit : ""}`;

const lines = data.lines.map((l, i) => ({ ...l, id: i, year: yearOf(l), feature: { type: "Feature", geometry: l.geometry } }));
const points = data.points.map((p, i) => ({ ...p, id: i }));
const years = lines.map((l) => l.year).filter((y) => y !== null);
const [y0, y1] = years.length ? d3.extent(years) : [null, null];

// header: ICOD · lines · years · dashed · points
const parts = [];
if (opt.icod) parts.push(`ICOD ${when(opt.icod.time, opt.icod.precision)}`);
if (!opt.titleHasCount) parts.push(`${num(o["# of Lines"])} ${noun(o["# of Lines"])}`);
if (y0 !== null) parts.push(y0 === y1 ? String(y0) : `${y0}–${y1}`);
if (o["# Dashed"]) parts.push(`${num(o["# Dashed"])} ${opt.dashedLabel.toLowerCase()}`);
if (points.length) parts.push(`${num(points.length)} ${opt.pointsLabel.toLowerCase()}`);
d3.select("#stats").text(parts.join(" · "));
if (opt.note) d3.select("#note").attr("hidden", null).text(opt.note);
d3.select("#sources").html(data.sources.length
  ? "Data: " + data.sources.map((s) => safeLink(s.url, s.label) || esc(s.label)).join(" · ") : null);

// width: linear or log, between W_MIN and W_MAX px
const W_MIN = 0.4, W_MAX = 2.6;
const sizes = lines.map((l) => l.size).filter((v) => v !== null);
const [sMin, sMax] = sizes.length ? d3.extent(sizes) : [1, 1];
const widthScale = opt.widthScale === "log"
  ? d3.scaleLog().domain([sMin, sMax === sMin ? sMin * 10 : sMax]).range([W_MIN, W_MAX]).clamp(true)
  : d3.scaleLinear().domain([0, sMax || 1]).range([W_MIN, W_MAX]).clamp(true);
// the width key's values, never past the data. Log: the ends and the middle, to one significant
// figure. Linear (from 0, like its scale): up to three even round steps, as d3.ticks picks them
function widthTicks(lo, hi, log) {
  if (log) return [...new Set([lo, Math.sqrt(lo * hi), hi].map((v) => Math.min(hi, Math.max(lo, +v.toPrecision(1)))))];
  if (!(hi > 0)) return [hi];
  const raw = hi / 3, p = 10 ** Math.floor(Math.log10(raw)), err = raw / p;
  const step = p * (err >= Math.sqrt(50) ? 10 : err >= Math.sqrt(10) ? 5 : err >= Math.sqrt(2) ? 2 : 1);
  return Array.from({ length: Math.floor(hi / step + 1e-9) }, (_, i) => +((i + 1) * step).toPrecision(12));
}
// a line with no size, when others have one, is drawn at mid width and faint: unknown, not small
const W_NOSIZE = (W_MIN + W_MAX) / 2;
const noSize = (l) => l.size === null && sizes.length > 0;
const widthOf = (l) => (l.size !== null ? widthScale(l.size) : noSize(l) ? W_NOSIZE : W_MIN);

// colour: by kind (Kind Colours; grey for none), by time along the Time Colours ramp (the dark ramp in dark
// mode; grey for none), or Line Colour
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
const isDark = () => (document.documentElement.dataset.theme || (systemDark.matches ? "dark" : "light")) === "dark";
const ramp = () => d3.interpolateRgbBasis(isDark() ? opt.timeColours.dark : opt.timeColours.colours);
const kindColour = new Map(opt.kinds.map((k) => [k.kind, k.colour || "var(--ink-3)"]));
const byKind = opt.colourBy === "kind" && opt.kinds.length > 0;
const byTime = opt.colourBy === "time" && y0 !== null;
const colourOf = (l) => (byKind ? kindColour.get(l.kind) || "var(--ink-3)"
  : !byTime ? opt.lineColour : l.year === null ? "var(--ink-3)" : ramp()(y1 === y0 ? 1 : (l.year - y0) / (y1 - y0)));

// layers
const show = { lines: true, points: true };
const chips = d3.select("#layers");
function drawChips() {
  const items = [["lines", `${opt.linesLabel} (${num(o["# of Lines"])})`]].concat(points.length ? [["points", `${opt.pointsLabel} (${num(points.length)})`]] : []);
  chips.selectAll("button").data(items).join("button").attr("class", ([k]) => (show[k] ? "on" : null))
    .attr("aria-pressed", ([k]) => show[k]).text(([, t]) => t)
    .on("click", (ev, [k]) => { show[k] = !show[k]; drawChips(); render(); });
}

// keys: the kinds (chips that show or hide each kind) or the year ramp, the widths, the dash
const hiddenKinds = new Set();
function drawKeys() {
  const keys = d3.select("#keys").html("");
  if (byKind) {
    const k = keys.append("div").attr("class", "key");
    k.append("span").text(opt.kindLabel + ":");
    k.append("div").attr("class", "chips").selectAll("button").data(opt.kinds).join("button")
      .attr("class", (d) => (hiddenKinds.has(d.kind) ? null : "on")).attr("aria-pressed", (d) => !hiddenKinds.has(d.kind))
      .html((d) => `<span class="swatch" style="background:${esc(kindColour.get(d.kind))}"></span>${esc(d.kind)} (${num(d.lines)})`)
      .on("click", (ev, d) => { hiddenKinds.has(d.kind) ? hiddenKinds.delete(d.kind) : hiddenKinds.add(d.kind); drawKeys(); render(); });
  }
  if (byTime) {
    const k = keys.append("div").attr("class", "key");
    k.append("span").text(opt.timeLabel + ":");
    const w = 140, svg = k.append("svg").attr("width", w).attr("height", 22);
    const id = "ramp-grad", g = svg.append("defs").append("linearGradient").attr("id", id);
    d3.range(0, 1.0001, 0.1).forEach((t) => g.append("stop").attr("offset", t).attr("stop-color", ramp()(t)));
    svg.append("rect").attr("width", w).attr("height", 6).attr("y", 2).attr("fill", `url(#${id})`);
    svg.append("text").attr("x", 0).attr("y", 20).text(y0);
    svg.append("text").attr("x", w).attr("y", 20).attr("text-anchor", "end").text(y1);
  }
  if (sizes.length) {
    const k = keys.append("div").attr("class", "key");
    k.append("span").text(opt.widthLabel + ":");
    const ticks = widthTicks(sMin, sMax, opt.widthScale === "log");
    ticks.forEach((v) => {
      const s = k.append("span"), svg = s.append("svg").attr("width", 26).attr("height", 10);
      svg.append("line").attr("x1", 1).attr("x2", 25).attr("y1", 5).attr("y2", 5)
        .attr("stroke", "var(--ink-2)").attr("stroke-width", widthScale(v)).attr("stroke-linecap", "round");
      s.append("span").text(" " + withUnit(v));
    });
    if (o["# Without Size"]) {
      const s = k.append("span"), svg = s.append("svg").attr("width", 26).attr("height", 10);
      svg.append("line").attr("x1", 1).attr("x2", 25).attr("y1", 5).attr("y2", 5).attr("stroke", "var(--ink-2)")
        .attr("stroke-width", W_NOSIZE).attr("stroke-opacity", 0.35).attr("stroke-linecap", "round");
      s.append("span").text(` ${opt.widthLabel.toLowerCase()} unknown`);
    }
  }
  if (o["# Dashed"]) {
    const k = keys.append("div").attr("class", "key"), svg = k.append("svg").attr("width", 26).attr("height", 10);
    svg.append("line").attr("x1", 1).attr("x2", 25).attr("y1", 5).attr("y2", 5).attr("stroke", "var(--ink-2)")
      .attr("stroke-width", 1.6).attr("stroke-dasharray", "4 3");
    k.append("span").text(opt.dashedLabel);
  }
  if (points.length) {
    const k = keys.append("div").attr("class", "key"), svg = k.append("svg").attr("width", 10).attr("height", 10);
    svg.append("circle").attr("cx", 5).attr("cy", 5).attr("r", 3).attr("class", "pt");
    k.append("span").text(opt.pointsLabel);
  }
}

// the year slider: lines that started after it are hidden; lines without a time always show
let year = y1;
const visible = (l) => show.lines && !hiddenKinds.has(l.kind) && (year === null || l.year === null || l.year <= year);
if (y0 !== null && y0 !== y1) {
  d3.select("#years").attr("hidden", null);
  d3.select("#year").attr("min", y0).attr("max", y1).property("value", y1)
    .on("input", function () { year = +this.value; render(); });
}
function yearLabel() {
  const n = new Set(lines.filter(visible).map((l) => l.label)).size;
  d3.select("#year-label").html(`by <b>${year}</b>: ${num(n)} ${esc(noun(n))}`);
}
// the globe: drag to turn it, wheel or pinch to zoom
const chart = d3.select("#chart");
const svg = chart.append("svg").attr("role", "img").attr("aria-label", document.title);
const projection = d3.geoOrthographic().clipAngle(90).precision(0.3);
const path = d3.geoPath(projection);
const graticule = d3.geoGraticule10();
const START = [-opt.centerLongitude, -opt.centerLatitude];
let rotation = START.slice(), zoomK = 1, size = 0;
const gSphere = svg.append("path").attr("class", "sphere");
const gGrat = svg.append("path").attr("class", "graticule");
const gLand = svg.append("path").attr("class", "land");
const gLines = svg.append("g").attr("class", "lines");
const gHits = svg.append("g");
const gPoints = svg.append("g").attr("class", "points");

function layout() {
  const w = chart.node().clientWidth;
  size = Math.min(w, Math.max(320, window.innerHeight - 120), 860);
  svg.attr("viewBox", `0 0 ${w} ${size}`).attr("height", size);
  projection.translate([w / 2, size / 2]);
}
function render() {
  projection.scale((size / 2 - 4) * zoomK).rotate(rotation);
  gSphere.attr("d", path({ type: "Sphere" }));
  gGrat.attr("d", path(graticule));
  drawLand();
  const shown = lines.filter(visible);
  gLines.selectAll("path").data(shown, (l) => l.id).join("path")
    .attr("class", (l) => "line" + (l.dashed ? " dashed" : "") + (noSize(l) ? " nosize" : "") + (hotLabels.has(l.label) ? " hot" : ""))
    .attr("stroke", colourOf).attr("stroke-width", widthOf).attr("d", (l) => path(l.feature));
  gLines.classed("dim", hotLabels.size > 0);
  gHits.selectAll("path").data(shown, (l) => l.id).join("path").attr("class", "hit")
    .attr("d", (l) => path(l.feature))
    .on("mouseenter", (ev, l) => { if (!pinned) focus({ kind: "line", label: l.label, item: l }); })
    .on("mouseleave", () => { if (!pinned) focus(null); })
    .on("click", (ev, l) => { ev.stopPropagation(); pinned = true; focus({ kind: "line", label: l.label, item: l }); });
  const centre = [-rotation[0], -rotation[1]];
  const front = show.points ? points.filter((p) => d3.geoDistance([p.lon, p.lat], centre) < Math.PI / 2 - 0.01) : [];
  const r = (p) => (pointArea ? Math.sqrt(pointArea(p.size || 0)) : 1.6) * Math.min(zoomK, 3) ** 0.5;
  gPoints.selectAll("circle").data(front, (p) => p.id).join("circle")
    .attr("class", (p) => "pt" + (hotPoints.has(p) ? " hot" : ""))
    .attr("r", r).attr("cx", (p) => projection([p.lon, p.lat])[0]).attr("cy", (p) => projection([p.lon, p.lat])[1])
    .on("mouseenter", (ev, p) => { if (!pinned) focus({ kind: "point", item: p }); })
    .on("mouseleave", () => { if (!pinned) focus(null); })
    .on("click", (ev, p) => { ev.stopPropagation(); pinned = true; focus({ kind: "point", item: p }); });
  gPoints.classed("dim", hotPoints.size > 0);
  if (y0 !== null) yearLabel();
}
// point dots: area from size, when the points have sizes
const pSizes = points.map((p) => p.size).filter((v) => v !== null && v > 0);
const pointArea = pSizes.length ? d3.scaleLinear().domain([0, d3.max(pSizes)]).range([1.5, 14]) : null;

// hover and pin: a line lights up with its points, a point with its lines
const pointsOf = d3.group(points.flatMap((p) => p.lines.map((label) => [label, p])), ([label]) => label);
let hot = null, pinned = false, hotLabels = new Set(), hotPoints = new Set();
function linked(f) {
  hotLabels = new Set(!f ? [] : f.kind === "line" ? [f.label] : f.item.lines);
  hotPoints = new Set(!f ? [] : f.kind === "point" ? [f.item] : (pointsOf.get(f.label) || []).map(([, p]) => p));
}
const tip = d3.select("#tip");
const extraHtml = (extra) => extra.map(([k, v]) => `<div class="meta">${esc(k)}: ${esc(v)}</div>`).join("");
function focus(f) {
  hot = f;
  linked(f);
  render();
  if (!f) { tip.attr("hidden", true); return; }
  const it = f.item;
  if (f.kind === "line") {
    const all = lines.filter((l) => l.label === it.label);
    const meta = [it.kind, it.time ? when(it.time, it.precision) : "",
      it.size !== null ? `${opt.widthLabel} ${withUnit(it.size)}` : noSize(it) ? `${opt.widthLabel} unknown` : "",
      all.some((l) => l.dashed) ? opt.dashedLabel : "",
      all.length > 1 ? `${all.length} rows` : ""].filter(Boolean).join(" · ");
    tip.attr("hidden", null).html(`<b>${esc(it.label)}</b>` + (meta ? `<div class="meta">${esc(meta)}</div>` : "") +
      (it.detail ? `<div class="meta">${esc(it.detail)}</div>` : "") + extraHtml(it.extra) +
      (safeUrl(it.source) ? `<div class="meta">${safeLink(it.source, "source")}</div>` : ""));
  } else {
    const own = it.lines.length ? `<div class="meta">${esc(opt.linesLabel)}: ${esc(it.lines.join("; "))}</div>` : "";
    tip.attr("hidden", null).html(`<b>${esc(it.label)}</b>` + (it.detail ? `<div class="meta">${esc(it.detail)}</div>` : "") +
      own + extraHtml(it.extra) + (safeUrl(it.source) ? `<div class="meta">${safeLink(it.source, "source")}</div>` : ""));
  }
}
svg.on("click", () => { pinned = false; focus(null); });

// basemap: sharper as the reader zooms in. Each scale loads the first time it's needed; while the globe moves,
// 1:10m gives way to 1:50m so turning stays smooth. Land is split into polygons so those out of view are skipped,
// and redrawn only when the view changes, not on hover
const loaded = opt.basemaps.map(() => null), asked = new Set();
let moving = false, settle = null, landKey = null;
const landPath = d3.geoPath(d3.geoOrthographic().clipAngle(90).precision(0));
function drawLand() {
  const land = basemap();
  const key = land && [loaded.indexOf(land), rotation, zoomK, size].join();
  if (key === landKey) return;
  landKey = key;
  if (!land) { gLand.attr("d", null); return; }
  const lp = landPath.projection().scale(projection.scale()).translate(projection.translate()).rotate(rotation);
  const [tx, ty] = projection.translate(), reach = Math.asin(Math.min(1, Math.hypot(tx, ty) / projection.scale()));
  const centre = [-rotation[0], -rotation[1]];
  gLand.attr("d", land.filter((q) => d3.geoDistance(q.centre, centre) - q.radius < reach).map((q) => landPath(q.shape)).join(""));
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
  const want = d3.max(opt.basemaps.map((b, i) => (zoomK >= b.zoom ? i : 0)));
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
    render();
  }).catch(() => { if (i === 0) d3.select("#hint").append("span").text(" (The basemap could not be loaded; lines are still placed correctly.)"); });
}
function still() { moving = false; render(); }

// turning: a drag moves the globe under the pointer, slower when zoomed in
svg.call(d3.drag()
  .on("start", () => { svg.classed("dragging", true); moving = true; })
  .on("drag", (ev) => {
    const k = 75 / projection.scale();
    rotation = [rotation[0] + ev.dx * k * 1.6, Math.max(-90, Math.min(90, rotation[1] - ev.dy * k * 1.6))];
    render();
  })
  .on("end", () => { svg.classed("dragging", false); still(); }));
// up to 40x: about 2 px per km, as fine as the 1:10m coastline goes
const MAX_ZOOM = 40;
svg.call(d3.zoom().scaleExtent([1, MAX_ZOOM]).filter((ev) => ev.type === "wheel" || (ev.touches && ev.touches.length > 1))
  .on("zoom", (ev) => {
    zoomK = ev.transform.k; moving = true; render();
    clearTimeout(settle); settle = setTimeout(still, 200);
  }));
d3.select("#reset").on("click", () => {
  rotation = START.slice(); zoomK = 1; svg.call(d3.zoom().transform, d3.zoomIdentity); pinned = false; focus(null);
});

// theme
const themeButton = d3.select("#theme");
const labelTheme = () => themeButton.text(isDark() ? "☀ Light" : "☾ Dark");
themeButton.on("click", () => { document.documentElement.dataset.theme = isDark() ? "light" : "dark"; labelTheme(); drawKeys(); render(); });
systemDark.addEventListener("change", () => { labelTheme(); drawKeys(); render(); });

// downloads: the lines shown (CSV) and a snapshot of the page (PNG)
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
d3.select("#download").on("click", () => {
  const rows = lines.filter(visible);
  const extraKeys = [...new Set(rows.flatMap((l) => l.extra.map(([k]) => k)))];
  const head = ["label", "time", opt.kindLabel, opt.widthLabel + (opt.widthUnit ? ` (${opt.widthUnit})` : ""), "dashed", "detail", "source"].concat(extraKeys);
  const body = rows.map((l) => { const x = new Map(l.extra);
    return [l.label, l.time ? l.time.slice(0, 10) : "", l.kind, l.size, l.dashed ? "Y" : "", l.detail, l.source].concat(extraKeys.map((k) => x.get(k))); });
  const top = [`# ${document.querySelector("h1").textContent.replace(/\s+/g, " ").trim()}`]
    .concat(opt.icod ? [`# ICOD ${opt.icod.time.slice(0, 10)}`] : [], opt.note ? [`# ${opt.note}`] : []);
  const text = top.concat([head, ...body].map((r) => r.map(csvCell).join(","))).join("\n") + "\n";
  save(new Blob([text], { type: "text/csv" }), `${opt.fileStem}_lines.csv`);
});

// an SVG drawn onto a canvas needs its CSS written into it, as the page's style sheet doesn't travel
const PAINT = ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray", "stroke-linecap",
               "stroke-linejoin", "opacity", "display", "visibility"];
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
  const out = [];
  let line = "";
  for (const w of text.split(/\s+/)) {
    const next = line ? line + " " + w : w;
    if (line && ctx.measureText(next).width > maxW) { out.push(line); line = w; } else line = next;
  }
  return line ? out.concat([line]) : out;
}
// zoomed in, the lines with a part in the frame
const zoomed = () => zoomK > 1;
function linesInView() {
  const w = chart.node().clientWidth;
  return lines.filter(visible).filter((l) => {
    const [[x0, y0_], [x1, y1_]] = path.bounds(l.feature);
    return isFinite(x0) && x1 >= 0 && x0 <= w && y1_ >= 0 && y0_ <= size;
  });
}
// the view, for a zoomed-in snapshot: its centre, zoom and the lines in it
function viewLine(inView) {
  const lon = ((-rotation[0] + 540) % 360) - 180, lat = -rotation[1];
  const deg = (v, pos, neg) => `${d3.format(".1f")(Math.abs(v))}°${v >= 0 ? pos : neg}`;
  const n = new Set(inView.map((l) => l.label)).size;
  return `View centred ${deg(lat, "N", "S")} ${deg(lon, "E", "W")}, ${d3.format(".1~f")(zoomK)}× zoom · ${num(n)} ${noun(n)} in view`;
}
// a scale bar about 100 px long, true at the centre of the view
function scaleBar() {
  const pxPerKm = projection.scale() / 6371;
  const raw = 100 / pxPerKm, step = 10 ** Math.floor(Math.log10(raw));
  const km = [1, 2, 5, 10].map((m) => m * step).filter((v) => v <= raw).pop();
  return { km, px: km * pxPerKm };
}

// the key as canvas entries, each a list of [width, draw(ctx, x, middleY)]: the kinds shown (zoomed in, those in
// view, with counts in view) or the year ramp, the widths, the dash, the points
function keyEntries(ctx, css, inView) {
  const ink2 = css("--ink-2");
  const text = (t) => [ctx.measureText(t).width, (c, x, y) => { c.fillStyle = ink2; c.fillText(t, x, y); }];
  const stroke = (colour, width, dash) => [22, (c, x, y) => {
    c.beginPath(); c.moveTo(x + 1, y); c.lineTo(x + 21, y);
    c.strokeStyle = colour; c.lineWidth = width; c.lineCap = dash ? "butt" : "round"; c.setLineDash(dash || []);
    c.stroke(); c.setLineDash([]);
  }];
  const entries = [];
  if (byKind) {
    entries.push([text(opt.kindLabel + (inView ? " in view:" : ":"))]);
    const counts = inView ? d3.rollup(inView, (ls) => new Set(ls.map((l) => l.label)).size, (l) => l.kind) : null;
    opt.kinds.filter((k) => !hiddenKinds.has(k.kind) && (!counts || counts.has(k.kind)))
      .forEach((k) => entries.push([stroke(kindColour.get(k.kind).startsWith("var") ? css("--ink-3") : kindColour.get(k.kind), 3),
                                    text(`${k.kind} (${num(counts ? counts.get(k.kind) : k.lines)})`)]));
  }
  if (byTime) {
    entries.push([text(opt.timeLabel + ":"), [120, (c, x, y) => {
      const g = c.createLinearGradient(x, 0, x + 120, 0);
      d3.range(0, 1.0001, 0.1).forEach((t) => g.addColorStop(t, ramp()(t)));
      c.fillStyle = g; c.fillRect(x, y - 3, 120, 6);
    }], text(y0 === y1 ? String(y0) : `${y0}–${y1}`)]);
  }
  if (sizes.length) {
    entries.push([text(opt.widthLabel + ":")]);
    const ticks = widthTicks(sMin, sMax, opt.widthScale === "log");
    ticks.forEach((v) => entries.push([stroke(ink2, widthScale(v)), text(withUnit(v))]));
    if (o["# Without Size"]) {
      const [w, draw] = stroke(ink2, W_NOSIZE);
      entries.push([[w, (c, x, y) => { c.globalAlpha = 0.35; draw(c, x, y); c.globalAlpha = 1; }],
                    text(`${opt.widthLabel.toLowerCase()} unknown`)]);
    }
  }
  if (o["# Dashed"]) entries.push([stroke(ink2, 1.6, [4, 3]), text(opt.dashedLabel)]);
  if (points.length && show.points) {
    entries.push([[8, (c, x, y) => { c.beginPath(); c.arc(x + 4, y, 3, 0, 2 * Math.PI); c.fillStyle = css("--pt"); c.globalAlpha = 0.6; c.fill(); c.globalAlpha = 1; }],
                  text(opt.pointsLabel)]);
  }
  return entries;
}
async function snapshot() {
  const map = await svgImage(svg.node());
  const root = getComputedStyle(document.documentElement), css = (v) => root.getPropertyValue(v).trim();
  const font = getComputedStyle(document.body).fontFamily, PAD = 20, W = map.w, SCALE = 2, ROW = 20;
  const h1 = document.querySelector("h1"), sub = h1.querySelector(".title-line");
  const stats = d3.select("#stats").text() + (y0 !== null && year !== y1 ? " · " + d3.select("#year-label").text() : "");
  const inView = zoomed() ? linesInView() : null;
  const blocks = [  // [text, size, weight, colour]
    [h1.firstChild.textContent.trim(), 20, 600, css("--ink")],
    sub ? [sub.textContent.trim(), 16, 400, css("--ink-2")] : null,
    [stats, 13, 400, css("--ink-2")],
    inView ? [viewLine(inView), 13, 400, css("--ink-2")] : null,
    opt.note ? [opt.note, 12, 400, css("--ink-2")] : null,
  ].filter(Boolean);
  const foot = [d3.select("#sources").text(), "Map: d3.js · basemap: Natural Earth (public domain), via world-atlas"].filter(Boolean);
  const measure = document.createElement("canvas").getContext("2d");
  const laid = blocks.map(([t, size, weight, colour]) => {
    measure.font = `${weight} ${size}px ${font}`;
    return { lines: wrapText(measure, t, W), size, weight, colour };
  });
  // the key, flowed into rows as wide as the map
  measure.font = `400 12px ${font}`;
  const rows = [[]];
  let x = 0;
  for (const entry of keyEntries(measure, css, inView)) {
    const w = d3.sum(entry, ([pw]) => pw) + 6 * (entry.length - 1);
    if (x > 0 && x + w > W) { rows.push([]); x = 0; }
    rows[rows.length - 1].push([x, entry]);
    x += w + 16;
  }
  const keyH = rows[0].length ? rows.length * ROW : 0;
  const textH = laid.reduce((h, b) => h + b.lines.length * b.size * 1.4, 0) + 8 + keyH;
  const footH = foot.length * 16 + 8;
  const H = PAD + textH + 8 + map.h + footH + PAD;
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
  y += 8;
  ctx.font = `400 12px ${font}`;
  ctx.textBaseline = "middle";
  rows.forEach((row, i) => row.forEach(([ex, entry]) => {
    let px = PAD + ex;
    for (const [pw, draw] of entry) { draw(ctx, px, y + i * ROW + ROW / 2); px += pw + 6; }
  }));
  y += keyH + 8;
  ctx.textBaseline = "top";
  ctx.drawImage(map.img, PAD, y, map.w, map.h);
  if (inView) {   // the scale bar, bottom left of the map, on a panel so it reads over land and sea
    const { km, px } = scaleBar(), label = `${num(km)} km`, bx = PAD + 12, by = y + map.h - 14;
    ctx.font = `400 12px ${font}`;
    const lw = ctx.measureText(label).width;
    ctx.fillStyle = css("--bg"); ctx.globalAlpha = 0.8;
    ctx.fillRect(bx - 6, by - 20, px + lw + 22, 28); ctx.globalAlpha = 1;
    ctx.strokeStyle = css("--ink"); ctx.lineWidth = 1.5; ctx.beginPath();
    ctx.moveTo(bx, by - 5); ctx.lineTo(bx, by); ctx.lineTo(bx + px, by); ctx.lineTo(bx + px, by - 5); ctx.stroke();
    ctx.fillStyle = css("--ink"); ctx.textBaseline = "middle"; ctx.fillText(label, bx + px + 8, by - 3); ctx.textBaseline = "top";
  }
  y += map.h + 8;
  ctx.font = `400 11px ${font}`;
  ctx.fillStyle = css("--ink-3");
  for (const line of foot) { ctx.fillText(line, PAD, y); y += 16; }
  canvas.toBlob((blob) => save(blob, `${opt.fileStem}_snapshot.png`), "image/png");
}
d3.select("#snapshot").on("click", () => snapshot().catch((err) => alert("The snapshot could not be made: " + err)));

d3.select("#hint").text("Drag to turn the globe; scroll or pinch to zoom. Hover over a line or point for its details, " +
  "or click it to keep them; click the sea to clear. The chips show or hide each layer" + (byKind ? " and each " + opt.kindLabel.toLowerCase() : "") +
  (y0 !== null && y0 !== y1 ? "; the slider shows the lines that had started by a year." : "."));

drawChips();
drawKeys();
labelTheme();
layout();
render();
window.addEventListener("resize", () => { layout(); render(); });
'''

################################################################################
## MODEL DATA
################################################################################

md = read_model_data([resource_text(r) for r in getattr(inputs, 'resources', None) or []]
                     + list(getattr(inputs, 'list', None) or []))

map_title = md['Map Title']
map_filename = html_filename(md['Map Filename'])
data_sources = as_json(md.get('Data Sources'), {})       # {"Source name": "https://...", ...}
schema = read_schema(md.get('Schema'))                    # your column names; none = the default names
basemap = choice(md.get('Basemap'), BASEMAPS, 'Basemap', 'land-10m')
options = {
    'widthLabel': str(md.get('Width Label') or 'Size'),
    'widthUnit': str(md.get('Width Unit') or '').strip(),
    'widthScale': choice(md.get('Width Scale'), WIDTH_SCALES, 'Width Scale', 'linear'),
    'kindLabel': str(md.get('Kind Label') or 'Kind'),
    'timeLabel': str(md.get('Time Label') or 'Started'),
    'timeColours': read_time_colours(md.get('Time Colours')),
    'lineColour': str(md.get('Line Colour') or '#2171b5'),
    'dashedLabel': str(md.get('Dashed Label') or 'Dashed'),
    'linesLabel': str(md.get('Lines Label') or 'Lines'),
    'pointsLabel': str(md.get('Points Label') or 'Points'),
    'lineNoun': read_noun(md.get('Line Noun'), 'line'),
    'note': str(md.get('Note') or '').strip(),
    'icod': read_icod(md.get('ICOD')),
    'centerLongitude': read_degrees(md.get('Center Longitude'), 'Center Longitude', 0.0, 180),
    'centerLatitude': read_degrees(md.get('Center Latitude'), 'Center Latitude', 20.0, 90),
    'basemaps': basemap_levels(basemap),
    'titleHasCount': '{n}' in map_title,
    'fileStem': os.path.splitext(map_filename)[0],
}

################################################################################
## BODY
################################################################################

## The wired tables, by role: the first of inputs.tables, or inputs.table, is the lines table by default
wired = list(getattr(inputs, 'tables', None) or []) or [inputs.table]
roles = read_roles(md.get('Table Roles'), len(wired))
tables = {role: strip_cv_types(t) for role, t in zip(roles, wired)}

lines_in = tables['lines']
rows = read_times(select_columns(lines_in, schema['lines'], 'lines'))
rows['geometry'] = read_geometry(rows)
rows['size'] = pd.Series(read_numbers(rows['size']), index=rows.index, dtype=object)   # None stays None, not NaN
line_extras = tooltip_values(lines_in, schema['tooltip']['lines'], rows.index, 'lines')
kinds = kind_counts(rows)
options['colourBy'] = read_colour_by(md.get('Colour By'), rows)
colours = kind_colours([k for k, _ in kinds], md.get('Kind Colours'))
options['kinds'] = [{'kind': k, 'lines': n, 'colour': colours.get(k)} for k, n in kinds]

points, point_extras, n_points_in, n_points_dropped = None, [], 0, 0
if 'points' in tables:
    n_points_in = len(tables['points'])
    points, n_points_dropped = read_points(select_columns(tables['points'], schema['points'], 'points'))
    point_extras = tooltip_values(tables['points'], schema['tooltip']['points'], points.index, 'points')

stats = line_stats(rows, len(lines_in), points, n_points_in, n_points_dropped, options['widthScale'])
payload = globe_payload(rows, line_extras, points, point_extras, stats, options, data_sources)

with open(map_filename, 'w', encoding='utf-8') as f:
    f.write(render_html(payload, fill_title(map_title, stats),
                        fill_title(md['Page Title'], stats) if md.get('Page Title') else None,
                        icon_colour(options)))

################################################################################
## OUTPUTS
################################################################################

## Map Stats (JSON): overall stats, plus the parameters this run used
outputs.string = json.dumps({'Overall Stats': stats, 'Parameters': md}, indent=4)

## Map Table: one row per line
outputs.table = line_table(rows)

## Globe (downloadable d3 page)
outputs.resource = map_filename

################################################################################
## SUMMARY
################################################################################

print('%d lines (%d rows, %d parts); %d dashed' % (stats['# of Lines'], stats['# of Rows'], stats['# of Parts'],
                                                   stats['# Dashed']))
print('Time: %s' % ('%s to %s' % (stats['First'], stats['Last']) if stats['First'] else 'none'))
print('Kinds: %s' % (', '.join('%s %d' % kv for kv in kinds) or 'none'))
print('Largest: %s' % (stats['Largest'] or 'no sizes'))
print('Points: %d of %d mapped' % (stats['# of Points'], stats['# of Point Rows']))
print('Wrote %s' % map_filename)
print()
