"""prep_lines.py: the configurable step that links points to lines and gives each line a kind."""

import json

import pandas as pd
import pytest

import prep_lines
from conftest import HERE

DEFAULTS = prep_lines.DEFAULTS


def config(**over):
    """The defaults with some keys replaced."""
    c = {k: v for k, v in json.loads(DEFAULTS.read_text(encoding='utf-8')).items() if not k.startswith('_')}
    c.update(over)
    return c


def lines(*rows):
    return pd.DataFrame(rows, columns=['label', 'wkt', 'size', 'time', 'dashed', 'source'], dtype=object)


def points(*rows):
    return pd.DataFrame(rows, columns=['label', 'longitude', 'latitude', 'country_code', 'country'], dtype=object)


LISBON = ('Lisbon', -9.1, 38.7, 'PRT', 'Portugal')
NEW_YORK = ('New York', -74.0, 40.7, 'USA', 'United States')
MUMBAI = ('Mumbai', 72.8, 19.0, 'IND', 'India')


@pytest.mark.parametrize('regions, expected', [
    ({'Americas', 'Europe'}, 'Transatlantic'),
    ({'Europe', 'Middle East', 'Africa'}, 'Europe–Asia'),       # Europe-Asia comes before Africa
    ({'Europe', 'Africa'}, 'Africa'),
    ({'Americas', 'Africa', 'Asia'}, 'Africa'),                      # Africa comes before Transpacific
    ({'Americas', 'Oceania'}, 'Transpacific'),
    ({'Asia', 'Oceania'}, 'Asia–Pacific'),
    ({'Americas'}, 'Americas'),
    ({'Europe'}, 'Europe'),
    (set(), 'Unknown'),
])
def test_default_corridors(regions, expected):
    c = config()
    assert prep_lines.corridor(regions, c['Corridors'], c['No Corridor']) == expected


@pytest.mark.parametrize('code, lon, lat, expected', [
    ('RUS', 30.0, 60.0, 'Europe'), ('RUS', 132.0, 43.0, 'Asia'),
    ('USA', -157.9, 21.3, 'Oceania'), ('USA', -122.4, 37.8, 'Americas'),
    ('XXX', 0.0, 0.0, ''),
])
def test_default_regions_and_rules(code, lon, lat, expected):
    c = config()
    assert prep_lines.region_of(code, lon, lat, c, prep_lines.region_lookup(c)) == expected


def test_parts_are_joined_and_points_linked():
    table = lines(('A', 'LINESTRING (-74 40.7, -9.1 38.7)', 100, 2001, 'N', 'https://example.org/a'),
                  ('A', 'LINESTRING (-9.1 38.7, 72.8 19)', 400, 1999, 'Y', ''),
                  ('B', 'LINESTRING (-74 40.7, -60 30)', '', '', 'Y', ''))
    out, pts, unplaced = prep_lines.prep(table, points(LISBON, NEW_YORK, MUMBAI), config())
    a, b = out.set_index('label').loc['A'], out.set_index('label').loc['B']
    assert a['wkt'].startswith('MULTILINESTRING') and (a['size'], a['time'], a['dashed']) == ('400', '1999', '')
    assert (a['kind'], a['countries'], a['source']) == ('Europe–Asia', 'India; Portugal; United States', 'https://example.org/a')
    assert (b['size'], b['dashed'], b['kind']) == ('', 'Y', 'Americas')
    by = pts.set_index('label')
    assert (by.loc['New York', 'size'], by.loc['New York', 'lines']) == (2, 'A; B')
    assert unplaced == []


def test_a_kind_field_wins_and_the_corridors_fill_blanks():
    table = lines(('A', 'LINESTRING (-74 40.7, -9.1 38.7)', '', '', '', ''),
                  ('A', 'LINESTRING (-9.1 38.7, 0 50)', '', '', '', ''),
                  ('B', 'LINESTRING (-74 40.7, -60 30)', '', '', '', ''),
                  ('C', 'LINESTRING (-9.1 38.7, -20 30)', '', '', '', ''))
    table['group'] = ['', 'Group 1', '', 'Group 2']               # A's first part has none: its second gives it
    fields = {**config()['Line Fields'], 'kind': 'group'}
    out, _, _ = prep_lines.prep(table, points(LISBON, NEW_YORK), config(**{'Line Fields': fields}))
    assert dict(zip(out['label'], out['kind'])) == {'A': 'Group 1', 'B': 'Americas', 'C': 'Group 2'}
    unmapped, _, _ = prep_lines.prep(table, points(LISBON, NEW_YORK), config())
    assert dict(zip(unmapped['label'], unmapped['kind'])) == {'A': 'Transatlantic', 'B': 'Americas', 'C': 'Europe'}


def test_fallback_distance_only_when_nothing_is_near():
    table = lines(('Short', 'LINESTRING (-9.13 38.7, -20 30)', '', '', '', ''))    # stops ~2.6 km short of Lisbon
    near, _, _ = prep_lines.prep(table, points(LISBON), config())
    assert near.loc[0, 'countries'] == 'Portugal'
    far, _, _ = prep_lines.prep(table, points(LISBON), config(**{'Fallback Km': 1.0}))
    assert far.loc[0, 'kind'] == 'Unknown'


def test_the_code_identifies_the_country():
    pts = points(('Funchal', -16.9, 32.6, 'prt', 'Madeira'), ('Lisbon', -9.1, 38.7, 'PRT', 'Portugal'),
                 ('Somewhere', 10.0, 10.0, 'XXX', 'Nowhere Land'))
    table = lines(('A', 'LINESTRING (-16.9 32.6, -9.1 38.7, 10 10)', '', '', '', ''))
    out, pts_out, unplaced = prep_lines.prep(table, pts, config())
    by = pts_out.set_index('label')
    assert (by.loc['Funchal', 'country_code'], by.loc['Funchal', 'country']) == ('PRT', 'Madeira')   # name as given
    assert out.loc[0, 'countries'] == 'Nowhere Land; Portugal'                # one name per code
    assert unplaced == ['XXX']
    assert set(pts_out['region']) == {'Europe'}                     # the unplaced point takes its neighbour's region


def test_points_at_the_same_place_are_kept_once():
    table = lines(('A', 'LINESTRING (-9.1 38.7, -74 40.7)', '', '', '', ''))
    pts = points(LISBON, ('Lisbon again', -9.100001, 38.7, 'PRT', 'Portugal'), NEW_YORK)
    _, out, _ = prep_lines.prep(table, pts, config())
    assert sorted(out['label']) == ['Lisbon', 'New York'] and set(out['size']) == {1}


def test_config_overrides_defaults():
    c = prep_lines.read_config(json.dumps({'Near Km': 2.5, '_note': 'ignored'}), DEFAULTS.read_bytes())
    assert c['Near Km'] == 2.5 and c['Fallback Km'] == config()['Fallback Km'] and '_note' not in c


def test_outputs_use_the_globe_field_names():
    source = (HERE / 'd3_orthographic_globe.py').read_text(encoding='utf-8')
    fields = eval(source[source.index('FIELDS = '):source.index('REQUIRED = ')].split('=', 1)[1])
    assert set(prep_lines.LINE_COLUMNS) - {'countries'} <= set(fields['lines'])          # extras go in tooltips
    assert set(prep_lines.POINT_COLUMNS) - {'country_code', 'country', 'region'} <= set(fields['points'])


def test_a_prep_set_needs_exactly_one_config():
    with pytest.raises(FileNotFoundError, match='exactly one'):
        prep_lines.find_config(['lines.geojson'])
    assert prep_lines.find_config(['a_prep.json', 'prep_defaults.json']) == 'a_prep.json'
    with pytest.raises(FileNotFoundError, match='a_prep.json'):
        prep_lines.find_config(['a_prep.json', 'b_prep.json'])


def write_set(folder, config, defaults=None):
    folder.mkdir()
    (folder / 'r_prep.json').write_text(json.dumps(config), encoding='utf-8')
    (folder / 'l.csv').write_text('label,wkt\nA,"LINESTRING (-9.1 38.7, -20 30)"\n', encoding='utf-8')
    (folder / 'p.csv').write_text('label,longitude,latitude,country_code,country\nLisbon,-9.1,38.7,PRT,Portugal\n', encoding='utf-8')
    if defaults is not None:
        (folder / 'prep_defaults.json').write_text(json.dumps(defaults), encoding='utf-8')
    return folder


def test_a_prep_set_names_its_files(tmp_path):
    folder = write_set(tmp_path / 'r_prep', {'Lines File': 'l.csv', 'Points File': 'missing.csv'})
    with pytest.raises(FileNotFoundError, match='missing.csv'):
        prep_lines.prep_set(folder)


def test_a_prep_set_may_carry_its_own_defaults(tmp_path):
    own = {**config(), 'No Corridor': 'Elsewhere', 'Corridors': []}
    folder = write_set(tmp_path / 'r_prep', {'Lines File': 'l.csv', 'Points File': 'p.csv'}, own)
    lines, _, _ = prep_lines.prep_set(folder)
    assert lines.loc[0, 'kind'] == 'Elsewhere'
    zipped = prep_lines.pack(folder)
    assert zipped.name == 'r_prep.zip' and prep_lines.prep_set(zipped)[0].loc[0, 'kind'] == 'Elsewhere'


def test_gzipped_files_are_read_by_content():
    import gzip
    data = gzip.compress(b'label,wkt\nA,"LINESTRING (0 0, 1 1)"\n')
    assert prep_lines.read_table('l.csv', data).loc[0, 'label'] == 'A'


## --- in brew --------------------------------------------------------------------

def run_in_brew(resource):
    """Run prep_lines.py the way brew does: a brewlytics module, no __file__."""
    import sys
    import types
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(resources=[resource], list=[], tables=[])
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    sys.modules['brewlytics'] = mod
    try:
        source = (HERE / 'prep_lines.py').read_text(encoding='utf-8')
        exec(compile(source, 'prep_lines.py', 'exec'), {'__name__': '__main__'})
    finally:
        sys.modules.pop('brewlytics', None)
    return mod.outputs


PREP_SETS = sorted(p for p in (HERE / 'examples').glob('*/*_prep') if p.is_dir())


@pytest.fixture(scope='module', params=PREP_SETS, ids=lambda p: p.name)
def packed(request, tmp_path_factory):
    folder = request.param
    return folder, prep_lines.pack(folder, tmp_path_factory.mktemp('brew') / 'resource')


def expected_near_km(folder):
    """Near Km as the prep set gives it: its config, else its own defaults, else the shared ones."""
    own = folder / 'prep_defaults.json'
    defaults = json.loads((own if own.exists() else DEFAULTS).read_text(encoding='utf-8'))
    config = json.loads((folder / (folder.name + '.json')).read_text(encoding='utf-8'))
    return float(config.get('Near Km', defaults['Near Km']))


def test_brew_outputs_both_tables(packed):
    folder, zipped = packed
    out = run_in_brew(str(zipped))
    lines, points = out.tables
    assert lines.to_csv(index=False) == (folder.parent / 'lines.csv').read_text(encoding='utf-8')
    assert points.to_csv(index=False) == (folder.parent / 'points.csv').read_text(encoding='utf-8')
    stats = json.loads(out.string)
    assert (stats['# of Lines'], stats['# of Points'], stats['Countries With No Region']) == (len(lines), len(points), [])
    assert stats['Config']['Near Km'] == expected_near_km(folder)


def test_brew_tables_can_be_written_as_parquet(packed):
    pa = pytest.importorskip('pyarrow')
    for table in run_in_brew(str(packed[1])).tables:
        pa.Table.from_pandas(table)                      # brew writes outputs as parquet: one type per column


def test_brew_needs_defaults_in_the_prep_set(tmp_path):
    folder = write_set(tmp_path / 'r_prep', {'Lines File': 'l.csv', 'Points File': 'p.csv'})
    with pytest.raises(FileNotFoundError, match='prep_defaults.json'):
        run_in_brew(str(_zip_without_defaults(folder)))


def _zip_without_defaults(folder):
    import zipfile
    out = folder.with_name('bare.zip')
    with zipfile.ZipFile(out, 'w') as z:
        for p in folder.iterdir():
            z.write(p, p.name)
    return out
