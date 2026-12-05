"""The worked examples: their numbers, their sample pages and their rebuildable data."""

import importlib.util
import json
import re
import sys
import types

import pytest

import run_local
from conftest import HERE

EXAMPLES = HERE / 'examples'

## One entry per example folder.
EXPECTED = {
    'usgs_earthquakes': dict(rows=9372, mapped=480, below=8892, context=1609, emphasised=13,
                             kinds={'Earthquakes': 480},
                             first='2026-11-02 20:54:25', last='2026-12-02 20:07:10',
                             largest='M 7.4 - 295 km ESE of Attu Station, Alaska',
                             areas={},
                             page='USGS_Earthquakes.html'),
}


def test_every_example_has_expectations():
    folders = {p.name for p in EXAMPLES.iterdir() if p.is_dir()}
    assert folders == set(EXPECTED), 'add the new example to EXPECTED'


@pytest.fixture(scope='module', params=sorted(EXPECTED))
def example(request, tmp_path_factory):
    name = request.param
    out_dir = tmp_path_factory.mktemp(name)
    out = run_local.run_folder(EXAMPLES / name, out_dir)
    return name, out, json.loads(out.string)['Overall Stats'], out_dir


def test_example_numbers(example):
    name, out, s, _ = example
    want = EXPECTED[name]
    assert (s['# of Rows'], s['# Mapped'], s['# Below Minimum Size'], s['# of Context Points'], s['# Emphasised']) == \
        (want['rows'], want['mapped'], want['below'], want['context'], want['emphasised'])
    assert s['# of Rows'] == s['# Mapped'] + s['# Not Mapped'] + s['# Below Minimum Size']
    assert s['Points by Kind'] == want['kinds']
    assert (s['First'], s['Last']) == (want['first'], want['last'])
    assert s['Largest']['label'] == want['largest']
    assert s['Points by Area'] == want['areas']
    assert out.resource == want['page']


def test_example_draws_the_plate_boundaries(example):
    name, out, _, out_dir = example
    from conftest import page_data
    page = (out_dir / out.resource).read_text(encoding='utf-8')
    data = page_data(page)
    assert '<title>USGS Earthquakes</title>' in page
    assert len(data['lines']) == 241 and data['options']['linesLabel'] == 'Plate Boundaries'
    assert sum('(subduction)' in f['properties']['label'] for f in data['lines']) == 65
    assert data['options']['icod'] == {'time': '2026-12-02T20:52:09', 'precision': 'datetime'}


def test_committed_sample_page_is_current(example):
    """The page in the example folder is what the script writes today."""
    name, out, _, out_dir = example
    committed = (EXAMPLES / name / out.resource).read_text(encoding='utf-8')
    fresh = (out_dir / out.resource).read_text(encoding='utf-8')
    assert committed == fresh, 'rerun: python run_local.py examples/%s' % name


@pytest.mark.parametrize('builder', sorted(EXAMPLES.glob('*/source/build_data.py')), ids=lambda p: p.parent.parent.name)
def test_builder_rebuilds_committed_csvs(builder, tmp_path):
    spec = importlib.util.spec_from_file_location('build_data', builder)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main(tmp_path)
    for csv in sorted(builder.parent.parent.glob('*.csv')):
        assert (tmp_path / csv.name).read_text(encoding='utf-8') == csv.read_text(encoding='utf-8'), csv.name


## --- the USGS feed script ---------------------------------------------------

FEED_SCRIPT = EXAMPLES / 'usgs_earthquakes' / 'source' / 'usgs_feed_to_table.py'


def run_feed_script(params):
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(list=[json.dumps(params)], tables=[], resources=[])
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    sys.modules['brewlytics'] = mod
    try:
        exec(compile(FEED_SCRIPT.read_text(encoding='utf-8'), str(FEED_SCRIPT), 'exec'), {'__name__': '__main__'})
    finally:
        sys.modules.pop('brewlytics', None)
    return mod.outputs


def test_feed_script_reads_the_snapshot():
    out = run_feed_script({'Feed URL': (FEED_SCRIPT.parent / 'usgs_all_month.geojson.gz').as_uri()})
    stats, table = json.loads(out.string)['Feed Stats'], out.table
    assert (stats['# of Events'], stats['Generated (UTC)']) == (9680, '2026-12-02T20:52:09Z')
    assert stats['Magnitude Range'] == [-1.43, 7.4]
    assert stats['Events by Type']['earthquake'] == 9373 and stats['# Without Magnitude'] == 1
    short = dict(zip(table['title'], table['short_title']))
    assert short['M 7.4 - 295 km ESE of Attu Station, Alaska'] == 'M 7.4 \u00b7 Attu Station, Alaska'
    assert short['M 5.1 - southern Mid-Atlantic Ridge'] == 'M 5.1 \u00b7 southern Mid-Atlantic Ridge'
    assert short['M 1.2 Quarry Blast - 1 km N of Notiechtown, Oklahoma'] == 'M 1.2 Quarry Blast \u00b7 Notiechtown, Oklahoma'
    assert short['M ? - 19 km W of Nikiski, Alaska'] == 'M ? - 19 km W of Nikiski, Alaska'      # other forms kept whole
    assert (table['short_title'].str.len() <= table['title'].str.len()).all()
    detail = dict(zip(table['title'], table['detail']))
    assert detail['M 7.4 - 295 km ESE of Attu Station, Alaska'] == 'Depth 10.0 km \u00b7 mww \u00b7 USGS impact alert: green'
    assert table['detail'].str.startswith('Depth ').all()                       # every event has a depth here
    assert not table['detail'].str.contains('\u00b7 \u00b7|\u00b7 $|: $').any()       # missing parts leave no gaps
    assert table['id'].is_unique and not table['id'].str.contains(',').any()     # one id per event
    assert table['time'].str.match(r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$').all()
    assert list(table['time']) == sorted(table['time'], reverse=True)
    # brew writes the table to parquet, one type per column: a number column with a blank fails there
    assert all(table[c].map(type).eq(str).all() for c in table.columns)


def test_feed_script_passes_the_configuration_on_with_icod_from_the_feed():
    # the example's params.json is the whole model's configuration: the feed script reads Feed / Feed URL
    # and passes everything on, so its output can be wired straight into the Bubble Map's List input
    params = json.loads((EXAMPLES / 'usgs_earthquakes' / 'params.json').read_text(encoding='utf-8'))
    given = {**params, 'ICOD': '2020-01-01', 'Feed URL': (FEED_SCRIPT.parent / 'usgs_all_month.geojson.gz').as_uri()}
    passed = json.loads(run_feed_script(given).string)
    assert passed['ICOD'] == '2026-12-02T20:52:09Z' == params['ICOD']        # the feed's time replaces the one given
    assert passed['Feed Stats']['# of Events'] == 9680
    assert {k: v for k, v in passed.items() if k not in ('ICOD', 'Feed Stats')} == \
        {k: v for k, v in given.items() if k != 'ICOD'}                      # everything else unchanged


def test_feed_script_output_configures_the_map(tmp_path):
    params = json.loads((EXAMPLES / 'usgs_earthquakes' / 'params.json').read_text(encoding='utf-8'))
    passed = json.loads(run_feed_script({**params, 'Feed URL': (FEED_SCRIPT.parent / 'usgs_all_month.geojson.gz').as_uri()}).string)
    tables = [run_local.read_table(EXAMPLES / 'usgs_earthquakes' / ('%s.csv' % r)) for r in passed['Table Roles']]
    stats = json.loads(run_local.run(tables, passed, (), tmp_path).string)
    assert stats['Overall Stats']['# Mapped'] == 480
    page = (tmp_path / 'USGS_Earthquakes.html').read_text(encoding='utf-8')
    assert page == (EXAMPLES / 'usgs_earthquakes' / 'USGS_Earthquakes.html').read_text(encoding='utf-8')   # same page, ICOD included


def test_feed_table_converts_to_arrow_as_brew_stores_it():
    pa = pytest.importorskip('pyarrow')
    out = run_feed_script({'Feed URL': (FEED_SCRIPT.parent / 'usgs_all_month.geojson.gz').as_uri()})
    pa.Table.from_pandas(out.table)


@pytest.mark.parametrize('feed', ['all_year', 'big_day', 'day'])
def test_feed_script_names_a_bad_feed(feed):
    with pytest.raises(ValueError, match='Feed must be <magnitude>_<period>'):
        run_feed_script({'Feed': feed})


## The reusable files carry no example's names (the method is the lesson; the data is interchangeable).
EXAMPLE_WORDS = re.compile(r'earthquake|quake|usgs|magnitude|seismic|volcan|tsunami|pager|noaa', re.IGNORECASE)


@pytest.mark.parametrize('name', ['d3_bubble_map.py', 'run_local.py', 'template/points.csv', 'template/context.csv',
                                  'template/areas.csv', 'template/params.json'])
def test_reusable_files_are_dataset_agnostic(name):
    hits = sorted({m.group(0).lower() for m in EXAMPLE_WORDS.finditer((HERE / name).read_text())})
    assert not hits, 'example-specific words in %s: %s' % (name, hits)


def test_volcanoes_carry_their_latest_significant_eruption():
    import pandas as pd
    context = pd.read_csv(EXAMPLES / 'usgs_earthquakes' / 'context.csv').set_index('label')['detail']
    assert context['Whakaari/White Island'].endswith(
        'last significant eruption 9 Dec 2019 (VEI 2): 22 deaths, 25 injuries')
    assert context['St. Helens'].endswith('last significant eruption 18 May 1980 (VEI 5): 61 deaths')
    assert context.str.contains('last significant eruption').sum() == 279
