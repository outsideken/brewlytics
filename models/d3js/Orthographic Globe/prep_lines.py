"""
Prepare a lines table and a points table for the Orthographic Globe, from a JSON
configuration, so newer data needs a new config, not new code.

What it does:

* **joins a line's parts.** Rows (features) with the same label become one
  line: a MULTILINESTRING with the largest size and length, the earliest
  time, any flag that any part has, and dashed only if every part is;
* **links points to lines.** A line meets a point if any vertex of its
  route is within ``Near Km`` of it; a line that meets none takes the points
  within ``Fallback Km``. Matching every vertex, not only the ends, finds
  the points of ring-shaped routes, whose parts begin and end away from
  them;
* **gives each point a region** from its country's ISO 3166-1 alpha-3
  code (``Region Rules``, then ``Regions``). A point with no region takes
  that of the nearest point that has one;
* **gives each line a kind**: its ``kind`` field when one is mapped and
  set, else the first ``Corridors`` rule that fits the set of regions its
  points are in;
* **writes** ``lines.csv`` and ``points.csv`` in the Orthographic Globe's own
  column names, so the globe needs no Schema for them.

Configuration
-------------
``prep_defaults.json`` holds the defaults; a dataset's config overrides
any key, replacing it whole.

Lines File, Points File : str
    Names of files in the prep set: GeoJSON (gzipped or not) or CSV (a
    name ending ``.csv``). A CSV gives lines as WKT and points as longitude
    and latitude columns.
Line Fields : dict
    Source field for each of ``label``, ``wkt``, ``size``, ``length``,
    ``time``, ``kind``, ``dashed``, ``notes``, and ``source`` (a list: the
    first absolute http(s) URL wins). Blank means none. A line's ``kind``
    is the first part's that is set; a line with none takes its kind from
    the Corridors.
Line Flags : dict
    ``{"field": "text"}``: the text joins a line's detail when the field
    is set on any part.
Point Fields : dict
    Source field for ``label``, ``longitude``, ``latitude``,
    ``country_code`` (ISO 3166-1 alpha-3, which identifies the country),
    ``country`` (its name, as shown) and ``exact`` (blank: every location
    is exact).
Line Noun : list
    ``["singular", "plural"]``, for a point's detail.
Length Unit, Dashed Detail, Inexact Detail : str
    Wording for the details.
Coordinate Decimals : int
    Rounding of the written coordinates.
Near Km, Fallback Km : float
    Distances for linking points to lines.
Regions : dict
    ``{"region": ["country code", ...]}``.
Region Rules : list of dict
    Checked first, in order: ``{"country_code": ..., "east_of" / "west_of" /
    "north_of" / "south_of": degrees, "region": ...}``. A blank region
    means unknown, to be filled from the nearest point.
Corridors : list of dict
    In order, the first that fits names the line's kind: ``{"name": ...,
    "all": [...], "any": [...], "none": [...], "only": [...]}``. ``all``:
    every listed region is present; ``any``: at least one; ``none``: none
    of them; ``only``: no region outside them.
No Corridor : str
    The kind of a line no rule fits.

A dataset's prep set
------------------------
One folder or zip per dataset, named after its data, e.g.
``my_routes_2024_prep/`` or ``my_routes_2024_prep.zip``, holding:

* its config, ``my_routes_2024_prep.json`` (the only ``*_prep.json``);
* the files its ``Lines File`` and ``Points File`` name;
* optionally ``prep_defaults.json``; without one, the defaults beside this
  script are used. A packed zip always carries a copy, so it records the
  rules it was prepared with.

Usage
-----
    python prep_lines.py path/to/my_routes_2024_prep        # a folder
    python prep_lines.py path/to/my_routes_2024_prep.zip    # or its zip
    python prep_lines.py --pack path/to/my_routes_2024_prep # folder -> my_routes_2024_prep.zip beside it

``lines.csv`` and ``points.csv`` are written beside the folder or zip.

Brew
----
Paste this file into a Python Script functional. Wire the prep set's zip as
its resource. The functional's outputs:

* ``outputs.tables``: ``[lines, points]``, the Orthographic Globe's two tables;
* ``outputs.string``: Prep Stats (JSON): counts, lines of each kind,
  countries with no region, and the config used.
"""

import gzip
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import shapely.wkt
from shapely.geometry import MultiLineString, shape

try:
    from brewlytics import *          # in brew: inputs, outputs
except ImportError:
    inputs = outputs = None           # run locally: the command line at the end

## the defaults beside this file, when there is a file (brew runs the script without one)
HERE = Path(globals()['__file__']).resolve().parent if '__file__' in globals() else None
DEFAULTS = HERE / 'prep_defaults.json' if HERE else None
DEFAULTS_NAME = 'prep_defaults.json'
LINE_COLUMNS = ['label', 'wkt', 'size', 'time', 'kind', 'dashed', 'countries', 'detail', 'source']
POINT_COLUMNS = ['label', 'country_code', 'country', 'region', 'longitude', 'latitude', 'size', 'detail', 'lines']
TRUE_TEXT = {'y', 'yes', 'true', '1'}


################################################################################
## CONFIGURATION AND READING
################################################################################

def members(source):
    """
    The files of a prep set: the path of a folder or zip.

    Returns
    -------
    dict
        ``{name: bytes}`` for each file (top level of a folder; anywhere in
        a zip, by its base name). The zip is recognised by its content, so
        a resource with no ``.zip`` in its name works.
    """
    if Path(source).is_dir():
        return {p.name: p.read_bytes() for p in sorted(Path(source).iterdir()) if p.is_file()}
    with zipfile.ZipFile(source) as z:
        return {Path(n).name: z.read(n) for n in z.namelist() if not n.endswith('/') and '__MACOSX' not in n}


def default_rules(files):
    """The prep set's own defaults, else those beside this script."""
    if DEFAULTS_NAME in files:
        return files[DEFAULTS_NAME]
    if DEFAULTS and DEFAULTS.exists():
        return DEFAULTS.read_bytes()
    raise FileNotFoundError('The prep set has no %s; pack it with: python prep_lines.py --pack <folder>' % DEFAULTS_NAME)


def unzipped(data):
    """Bytes, gunzipped if they are gzip (by their first bytes, not a name)."""
    return gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data


def find_config(names):
    """
    The one ``*_prep.json`` among a prep set's file names.

    Raises
    ------
    FileNotFoundError
        If there is none, or more than one.
    """
    found = sorted(n for n in names if n.endswith('_prep.json'))
    if len(found) != 1:
        raise FileNotFoundError('A prep set needs exactly one *_prep.json config; found %s' % (found or 'none'))
    return found[0]


def read_config(config_text, defaults_text):
    """The defaults, overridden key by key by the config. Keys starting with ``_`` are notes."""
    config = json.loads(defaults_text)
    config.update(json.loads(config_text))
    return {k: v for k, v in config.items() if not k.startswith('_')}


def read_table(name, data):
    """
    A GeoJSON or CSV file's bytes as a table.

    Returns
    -------
    pandas.DataFrame
        For GeoJSON, the properties plus ``wkt`` (lines) or ``longitude``
        and ``latitude`` (points); for CSV (a name ending ``.csv``), every
        column as text.
    """
    data = unzipped(data)
    if name.endswith('.csv'):
        return pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
    rows = []
    for f in json.loads(data.decode('utf-8'))['features']:
        row = dict(f['properties'])
        geom = f['geometry']
        if geom['type'] == 'Point':
            row['longitude'], row['latitude'] = geom['coordinates'][:2]
        else:
            row['wkt'] = shape(geom).wkt
        rows.append(row)
    return pd.DataFrame(rows, dtype=object)          # numbers stay as given: no 2005 -> 2005.0


def text(value):
    """Trimmed text; '' for None or NaN."""
    return '' if value is None or (isinstance(value, float) and np.isnan(value)) else str(value).strip()


def truthy(value):
    """A flag: a non-zero number, or text such as Y, yes, true or 1."""
    if isinstance(value, (bool, int, float)) and not (isinstance(value, float) and np.isnan(value)):
        return bool(value)
    return text(value).lower() in TRUE_TEXT


def positive(value):
    """A number above 0, or None."""
    try:
        v = float(text(value))
    except ValueError:
        return None
    return v if v > 0 else None


def number_text(v):
    """``5800.0`` -> ``'5800'``; ``0.56`` -> ``'0.56'``; None -> ''."""
    return '' if v is None or pd.isna(v) else str(int(v)) if v == int(v) else str(v)


def field(row, name):
    """A row's value of a mapped field; None when the field is unmapped."""
    return row.get(name) if name else None


def http(*urls):
    """The first absolute http(s) URL, or ''."""
    return next((u for u in map(text, urls) if u.startswith(('http://', 'https://'))), '')


def parts(geom):
    """A line geometry's LineStrings."""
    return list(geom.geoms) if geom.geom_type == 'MultiLineString' else [geom]


################################################################################
## LINES
################################################################################

def join_lines(table, config):
    """
    One row per line label, its parts joined.

    Returns
    -------
    pandas.DataFrame
        ``label``, ``geometry``, ``size``, ``length``, ``time``, ``kind``
        ('' when unset), ``dashed`` (bool), ``flags`` (texts), ``notes``,
        ``source``.
    """
    f = config['Line Fields']
    by_label = defaultdict(list)
    for row in table.to_dict('records'):
        by_label[text(field(row, f['label']))].append(row)
    out = []
    for label, rows in sorted(by_label.items()):
        sizes = [v for v in (positive(field(r, f['size'])) for r in rows) if v is not None]
        lengths = [v for v in (positive(field(r, f['length'])) for r in rows) if v is not None]
        times = [t for t in (text(field(r, f['time'])) for r in rows) if t not in ('', '0')]
        out.append({
            'label': label,
            'geometry': MultiLineString([ls for r in rows for ls in parts(shapely.wkt.loads(text(r[f['wkt']])))]),
            'size': max(sizes) if sizes else None,
            'length': max(lengths) if lengths else None,
            'time': min(times) if times else '',
            'kind': next((k for k in (text(field(r, f['kind'])) for r in rows) if k), ''),
            'dashed': bool(f['dashed']) and all(truthy(field(r, f['dashed'])) for r in rows),
            'flags': [t for name, t in config['Line Flags'].items() if any(truthy(r.get(name)) for r in rows)],
            'notes': list(dict.fromkeys(text(field(r, f['notes'])) for r in rows if text(field(r, f['notes'])))),
            'source': http(*[r.get(name) for name in f['source'] for r in rows]),
        })
    return pd.DataFrame(out)


def line_detail(line, config):
    """A line's detail: length, dashed wording, flags, notes."""
    return ' · '.join(x for x in [
        '%s %s' % (format(int(line['length']), ','), config['Length Unit']) if pd.notna(line['length']) else '',
        config['Dashed Detail'] if line['dashed'] else '',
        *line['flags'], *line['notes']] if x)


################################################################################
## POINTS AND REGIONS
################################################################################

def read_points(table, config):
    """The points: ``label``, ``country_code`` (upper case), ``country``, ``longitude``, ``latitude``, ``exact``."""
    f, records = config['Point Fields'], table.to_dict('records')
    return pd.DataFrame({
        'label': [text(field(r, f['label'])) for r in records],
        'country_code': [text(field(r, f['country_code'])).upper() for r in records],
        'country': [text(field(r, f['country'])) for r in records],
        'longitude': pd.to_numeric(table[f['longitude']], errors='coerce'),
        'latitude': pd.to_numeric(table[f['latitude']], errors='coerce'),
        'exact': [True if not f['exact'] else truthy(r.get(f['exact'])) for r in records],
    })


def drop_repeats(points, decimals):
    """The points less any at the same place, to ``decimals``, as an earlier one."""
    place = points[['longitude', 'latitude']].round(decimals)
    return points[~place.duplicated()].reset_index(drop=True)


def rule_fits(rule, code, lon, lat):
    """Whether a Region Rule applies to a point."""
    return (rule['country_code'] == code
            and lon > rule.get('east_of', -np.inf) and lon < rule.get('west_of', np.inf)
            and lat > rule.get('north_of', -np.inf) and lat < rule.get('south_of', np.inf))


def region_of(code, lon, lat, config, lookup):
    """A point's region: the first Region Rule that fits, else its country's region, else ''."""
    rule = next((r for r in config['Region Rules'] if rule_fits(r, code, lon, lat)), None)
    return rule['region'] if rule else lookup.get(code, '')


def region_lookup(config):
    """``{"country code": "region"}`` from Regions."""
    return {c: region for region, countries in config['Regions'].items() for c in countries}


def km(a, b):
    """Great-circle distances in km between every (lon, lat) row of ``a`` and of ``b``."""
    a, b = np.radians(np.asarray(a, dtype=float)), np.radians(np.asarray(b, dtype=float))
    lon1, lat1, lon2, lat2 = a[:, :1], a[:, 1:2], b[:, 0], b[:, 1]
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.minimum(h, 1.0)))


def fill_regions(regions, xy):
    """Blank regions take the region of the nearest point that has one."""
    regions = np.asarray(regions, dtype=object)
    known, unknown = regions != '', regions == ''
    if unknown.any() and known.any():
        regions[unknown] = regions[known][km(xy[unknown], xy[known]).argmin(axis=1)]
    return list(regions)


def meets(geom, xy, near_km, fallback_km):
    """The indices of the points a line meets: within near_km of any vertex, else within fallback_km."""
    route = np.array([c[:2] for ls in parts(geom) for c in ls.coords])
    nearest = km(route, xy).min(axis=0)
    near = np.flatnonzero(nearest <= near_km)
    return list(near if len(near) else np.flatnonzero(nearest <= fallback_km))


def corridor(regions, rules, none_name):
    """The name of the first Corridor rule that fits a set of regions."""
    for r in rules:
        if (set(r.get('all', [])) <= regions
                and (not r.get('any') or regions & set(r['any']))
                and not regions & set(r.get('none', []))
                and (not r.get('only') or (regions and regions <= set(r['only'])))):
            return r['name']
    return none_name


def point_detail(country, n, exact, config):
    """A point's detail: country, number of lines, and whether its location is approximate."""
    noun = config['Line Noun'][0 if n == 1 else 1]
    return ' · '.join(x for x in [country, '%d %s' % (n, noun) if n else '',
                                       '' if exact else config['Inexact Detail']] if x)


################################################################################
## PREPARE
################################################################################

def prep(lines_table, points_table, config):
    """
    The Orthographic Globe's lines and points tables.

    Returns
    -------
    lines, points : pandas.DataFrame
        Columns ``LINE_COLUMNS`` and ``POINT_COLUMNS``, as text.
    unplaced : list of str
        Country codes with no region, for adding to Regions.
    """
    lines = join_lines(lines_table, config)
    points = drop_repeats(read_points(points_table, config).dropna(subset=['longitude', 'latitude']),
                          config['Coordinate Decimals'])
    xy = points[['longitude', 'latitude']].to_numpy(dtype=float)
    lookup = region_lookup(config)
    raw = [region_of(c, lon, lat, config, lookup) for c, lon, lat in zip(points['country_code'], xy[:, 0], xy[:, 1])]
    unplaced = sorted({c for c, r in zip(points['country_code'], raw) if c and r == '' and c not in lookup})
    points['region'] = fill_regions(raw, xy)

    met = [meets(g, xy, config['Near Km'], config['Fallback Km']) for g in lines['geometry']]
    lines['kind'] = [k or corridor(set(points['region'].iloc[ix]) - {''}, config['Corridors'], config['No Corridor'])
                     for k, ix in zip(lines['kind'], met)]
    name = dict(zip(points['country_code'], points['country']))                 # one name per code
    lines['countries'] = ['; '.join(sorted({name[c] or c for c in points['country_code'].iloc[ix] if c})) for ix in met]
    labels = [[] for _ in range(len(points))]
    for label, ix in zip(lines['label'], met):
        for i in ix:
            labels[i].append(label)

    d = config['Coordinate Decimals']
    out_lines = pd.DataFrame({
        'label': lines['label'],
        'wkt': [shapely.wkt.dumps(g, rounding_precision=d) for g in lines['geometry']],
        'size': [number_text(v) for v in lines['size']],
        'time': lines['time'],
        'kind': lines['kind'],
        'dashed': ['Y' if v else '' for v in lines['dashed']],
        'countries': lines['countries'],
        'detail': [line_detail(r, config) for r in lines.to_dict('records')],
        'source': lines['source'],
    }, columns=LINE_COLUMNS)
    out_points = pd.DataFrame({
        'label': points['label'],
        'country_code': points['country_code'],
        'country': points['country'],
        'region': points['region'],
        'longitude': points['longitude'].round(d),
        'latitude': points['latitude'].round(d),
        'size': [len(n) for n in labels],
        'detail': [point_detail(c, len(n), e, config) for c, n, e in zip(points['country'], labels, points['exact'])],
        'lines': ['; '.join(sorted(n)) for n in labels],
    }, columns=POINT_COLUMNS)
    out_points = out_points.sort_values(['size', 'label'], ascending=[False, True], kind='stable').reset_index(drop=True)
    return out_lines, out_points, unplaced


def prep_set(source):
    """
    Prepare the tables from a prep set (folder or zip).

    Returns
    -------
    lines, points, unplaced
        As ``prep``.
    """
    files = members(source)
    config_name = find_config(files)
    config = read_config(files[config_name], default_rules(files))
    missing = [config[k] for k in ('Lines File', 'Points File') if config[k] not in files]
    if missing:
        raise FileNotFoundError('%s names %s, not in the prep set: %s' % (config_name, missing, sorted(files)))
    return prep(read_table(config['Lines File'], files[config['Lines File']]),
                read_table(config['Points File'], files[config['Points File']]), config)


def prep_stats(lines, points, unplaced, source):
    """Prep Stats: what the prep made, and the config it used."""
    files = members(source)
    name = find_config(files)
    return {'Prep Set': name,
            '# of Lines': len(lines),
            '# of Points': len(points),
            '# Points Meeting a Line': int((points['size'] > 0).sum()),
            'Kinds': {k: int(n) for k, n in lines['kind'].value_counts().items()},
            'Countries With No Region': unplaced,
            'Config': read_config(files[name], default_rules(files))}


def pack(folder, out=None):
    """
    Zip a prep folder: its config, the two files it names, and the defaults
    it uses (its own, or a copy of those beside this script).

    Returns
    -------
    pathlib.Path
        The zip, by default ``<folder>.zip`` beside the folder.
    """
    folder = Path(folder)
    files = members(folder)
    config_name = find_config(files)
    files[DEFAULTS_NAME] = default_rules(files)
    config = read_config(files[config_name], files[DEFAULTS_NAME])
    out = Path(out) if out else folder.with_name(folder.name + '.zip')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in [config_name, DEFAULTS_NAME, config['Lines File'], config['Points File']]:
            z.writestr(zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0)), files[name], zipfile.ZIP_DEFLATED)
    return out


def main(source, out_dir=None):
    """Prepare the tables from a prep set; write ``lines.csv`` and ``points.csv`` beside it (or in ``out_dir``)."""
    source = Path(source)
    out_dir = Path(out_dir) if out_dir else source.resolve().parent
    lines, points, unplaced = prep_set(source)
    lines.to_csv(out_dir / 'lines.csv', index=False)
    points.to_csv(out_dir / 'points.csv', index=False)
    print('%d lines, %d points (%d meeting a line)' % (len(lines), len(points), (points['size'] > 0).sum()))
    print(lines['kind'].value_counts().to_string())
    if unplaced:
        print('No region for these country codes (add them to Regions): %s' % ', '.join(unplaced))
    return lines, points, unplaced


################################################################################
## BREW, OR THE COMMAND LINE
################################################################################

if inputs is not None:
    prep_source = inputs.resources[0]
    lines, points, unplaced = prep_set(prep_source)
    outputs.tables = [lines, points]
    outputs.string = json.dumps(prep_stats(lines, points, unplaced, prep_source), indent=4, ensure_ascii=False)
    print('%d lines, %d points; kinds: %s' % (len(lines), len(points), dict(lines['kind'].value_counts())))
    if unplaced:
        print('No region for: %s' % ', '.join(unplaced))
elif __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--pack':
        print('Wrote %s' % pack(sys.argv[2]))
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit('usage: python prep_lines.py PREP_FOLDER_OR_ZIP | --pack PREP_FOLDER')
