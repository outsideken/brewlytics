"""positions_to_lines.py: positions to one line per track, or per track per year."""

import json

import pandas as pd
import pytest

import positions_to_lines as p2l
from conftest import HERE


def table(*rows):
    return pd.DataFrame(rows, columns=['track', 'time', 'longitude', 'latitude', 'kind'], dtype=str)


def config(**over):
    return p2l.read_config(json.dumps(over))


def by_label(out):
    return out.set_index('label')


def test_one_line_per_track_with_distance_and_days():
    out, stats = p2l.lines(table(('b', '2020-01-03T00:00Z', '1', '0', ''),
                                 ('a', '2020-01-01T00:00Z', '0', '0', ''),
                                 ('a', '2020-01-05T23:00Z', '1', '0', '')), config())
    assert list(out.columns) == p2l.LINE_COLUMNS
    a = by_label(out).loc['a']
    assert (a['wkt'], a['size'], a['time'], a['days'], a['end']) == ('LINESTRING (0 0, 1 0)', '111', '2020-01-01', '5', '2020-01-05')
    assert list(out['label']) == ['a']                    # b has one position: no line
    assert (stats['# of Tracks'], stats['# of Lines'], stats['# Lines Dropped As Short']) == (2, 1, 1)


def test_a_day_is_one_position_the_median():
    rows = [('a', '2020-01-01T%02d:00Z' % h, str(x), '10', '') for h, x in [(1, 0), (2, 2), (3, 10)]]
    out, stats = p2l.lines(table(*rows, ('a', '2020-01-02T00:00Z', '20', '10', '')), config())
    assert out.loc[0, 'wkt'] == 'LINESTRING (2 10, 20 10)'
    assert (stats['# of Rows Kept'], stats['# of Positions Used']) == (4, 2)
    whole, _ = p2l.lines(table(*rows), config(**{'One Position A Day': False}))
    assert whole.loc[0, 'wkt'] == 'LINESTRING (0 10, 2 10, 10 10)'


@pytest.mark.parametrize('lons, expected', [
    ([179.0, -179.0, 179.5], 179.5),          # either side of 180°: not 0
    ([-179.6, 179.8, -179.9], -179.9),
    ([10.0, 20.0, 30.0], 20.0),
    ([179.0, -179.0], -180.0),                # the middle of the two is 180°, written -180
])
def test_median_longitude_across_180(lons, expected):
    assert p2l.median_lon(lons) == pytest.approx(expected)


def test_a_line_across_180_keeps_its_longitudes_and_true_distance():
    out, _ = p2l.lines(table(('w', '2010-01-01T00:00Z', '179.5', '-60', ''),
                             ('w', '2010-01-02T00:00Z', '-179.5', '-60', '')), config())
    assert out.loc[0, 'wkt'] == 'LINESTRING (179.5 -60, -179.5 -60)'
    assert out.loc[0, 'size'] == '56'                     # 1° of longitude at 60°S, not 359°


def test_years_split_from_the_start_month():
    rows = table(('s', '2009-06-30T00:00Z', '0', '0', ''), ('s', '2009-07-01T00:00Z', '1', '0', ''),
                 ('s', '2010-06-30T00:00Z', '2', '0', ''), ('s', '2010-07-01T00:00Z', '3', '0', ''),
                 ('s', '2010-07-02T00:00Z', '4', '0', ''))
    july, _ = p2l.lines(rows, config(**{'Year Start Month': 7}))
    assert list(july['label']) == ['s, 2009–2010', 's, 2010–2011']      # 2008–2009 has one day: dropped
    assert list(july['period']) == ['2009–2010', '2010–2011']
    calendar, _ = p2l.lines(rows, config(**{'Year Start Month': 1}))
    assert list(calendar['label']) == ['s, 2009', 's, 2010']


def test_keep_rows_min_km_and_dashed():
    rows = table(('a', '2020-01-01T00:00Z', '0', '0', 'model'), ('a', '2020-01-09T00:00Z', '0', '5', 'model'),
                 ('a', '2020-01-05T00:00Z', '50', '50', 'raw'),
                 ('b', '2020-01-01T00:00Z', '0', '0', 'model'), ('b', '2020-01-02T00:00Z', '0', '0.1', 'model'))
    c = {'Position Fields': {'track': 'track', 'time': 'time', 'longitude': 'longitude', 'latitude': 'latitude'},
         'Keep Rows': {'kind': ['model']}, 'Min Km': 100, 'Dashed Under Days': 10, 'Source': 'https://example.org/s'}
    out, stats = p2l.lines(rows, config(**c))
    assert list(out['label']) == ['a'] and stats['# of Rows Kept'] == 4
    assert (out.loc[0, 'wkt'], out.loc[0, 'days'], out.loc[0, 'dashed'], out.loc[0, 'source']) == (
        'LINESTRING (0 0, 0 5)', '9', 'Y', 'https://example.org/s')
    undashed, _ = p2l.lines(rows, config(**{**c, 'Dashed Under Days': 9}))
    assert undashed.loc[0, 'dashed'] == ''


def test_the_lines_go_straight_to_the_globe(run):
    out, _ = p2l.lines(table(('a', '2020-01-01', '0', '0', ''), ('a', '2020-02-01', '10', '10', '')), config())
    _, stats, _ = run(out)
    assert stats['Overall Stats']['# of Lines'] == 1


def test_the_lines_feed_prep_lines_as_a_csv():
    import prep_lines
    out, _ = p2l.lines(table(('a', '2020-01-01', '0', '0', ''), ('a', '2020-02-01', '10', '10', '')), config())
    read = prep_lines.read_table('lines.csv', out.to_csv(index=False).encode())
    joined = prep_lines.join_lines(read, prep_lines.read_config('{}', prep_lines.DEFAULTS.read_bytes()))
    assert (joined.loc[0, 'label'], joined.loc[0, 'size'], joined.loc[0, 'time']) == ('a', 1569.0, '2020-01-01')


def run_in_brew(table_in, config_text):
    """Run positions_to_lines.py the way brew does: a brewlytics module, no __file__."""
    import sys
    import types
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(resources=[], list=[config_text], tables=[table_in])
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    sys.modules['brewlytics'] = mod
    try:
        source = (HERE / 'positions_to_lines.py').read_text(encoding='utf-8')
        exec(compile(source, 'positions_to_lines.py', 'exec'), {'__name__': '__main__'})
    finally:
        sys.modules.pop('brewlytics', None)
    return mod.outputs


def test_brew_outputs_the_lines_and_stats():
    rows = table(('a', '2020-01-01', '0', '0', ''), ('a', '2020-02-01', '10', '10', ''))
    out = run_in_brew(rows, json.dumps({'Min Km': 1}))
    assert list(out.table['label']) == ['a']
    stats = json.loads(out.string)
    assert stats['# of Lines'] == 1 and stats['Config']['Min Km'] == 1


def test_brew_table_can_be_written_as_parquet():
    pa = pytest.importorskip('pyarrow')
    out, _ = p2l.lines(table(('a', '2020-01-01', '0', '0', ''), ('a', '2020-02-01', '10', '10', '')), config())
    pa.Table.from_pandas(out)
    empty, _ = p2l.lines(table(('a', '2020-01-01', '0', '0', '')), config())
    pa.Table.from_pandas(empty)
