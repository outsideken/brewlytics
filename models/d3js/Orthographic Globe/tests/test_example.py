"""The worked examples: their numbers, their committed pages, and their builders."""

import importlib.util
import json
import re

import pandas as pd
import pytest

import prep_lines
import run_local
from conftest import HERE, page_data

EXAMPLES = HERE / 'examples'

EXPECTED = {
    'submarine_cables_2018': dict(rows=265, lines=265, parts=1148, dashed=28, first='1989', last='2018',
                                  size_range=[0.56, 80000.0], largest='PCCS', points=701),
}


def test_every_example_has_expectations():
    folders = {p.name for p in EXAMPLES.iterdir() if p.is_dir()}
    assert folders == set(EXPECTED), 'add the new example to EXPECTED'


@pytest.fixture(scope='module', params=sorted(EXPECTED))
def example(request, tmp_path_factory):
    name = request.param
    out_dir = tmp_path_factory.mktemp(name)
    out = run_local.run_folder(EXAMPLES / name, out_dir)
    return name, out, out_dir


def test_example_numbers(example):
    import json
    name, out, _ = example
    s, want = json.loads(out.string)['Overall Stats'], EXPECTED[name]
    assert (s['# of Rows'], s['# of Lines'], s['# of Parts'], s['# Dashed']) == \
        (want['rows'], want['lines'], want['parts'], want['dashed'])
    assert (s['First'], s['Last'], s['Size Range'], s['Largest']['label']) == \
        (want['first'], want['last'], want['size_range'], want['largest'])
    assert s['# of Points'] == want['points']


def test_committed_sample_page_is_current(example):
    """The page in the example folder is what the script writes today."""
    name, out, out_dir = example
    committed = (EXAMPLES / name / out.resource).read_text(encoding='utf-8')
    fresh = (out_dir / out.resource).read_text(encoding='utf-8')
    assert committed == fresh, 'rerun: python run_local.py examples/%s' % name


def test_cables_example_is_dated(example):
    name, out, out_dir = example
    o = page_data((out_dir / out.resource).read_text(encoding='utf-8'))['options']
    assert o['icod'] == {'time': '2018-04-28', 'precision': 'day'}
    assert '2018' in o['note']


PREP_SETS = sorted(p for p in EXAMPLES.glob('*/*_prep') if p.is_dir())


@pytest.mark.parametrize('prep_set', PREP_SETS, ids=lambda p: p.name)
def test_prep_rebuilds_committed_csvs(prep_set, tmp_path):
    prep_lines.main(prep_set, tmp_path)
    for csv in ['lines.csv', 'points.csv']:
        assert (tmp_path / csv).read_text(encoding='utf-8') == (prep_set.parent / csv).read_text(encoding='utf-8'), csv


@pytest.mark.parametrize('prep_set', PREP_SETS, ids=lambda p: p.name)
def test_packed_zip_rebuilds_the_same_tables(prep_set, tmp_path):
    zipped = prep_lines.pack(prep_set, tmp_path / 'resource')      # brew resources may have no .zip in the name
    lines, points, _ = prep_lines.prep_set(zipped)
    assert lines.to_csv(index=False) == (prep_set.parent / 'lines.csv').read_text(encoding='utf-8')
    assert points.to_csv(index=False) == (prep_set.parent / 'points.csv').read_text(encoding='utf-8')
    assert 'prep_defaults.json' in prep_lines.members(zipped)       # the zip records its rules


def test_cable_parts_are_joined_by_name():
    table = pd.read_csv(EXAMPLES / 'submarine_cables_2018' / 'lines.csv', dtype=str, keep_default_na=False)
    assert table['label'].is_unique
    southern_cross = table.set_index('label').loc['Southern Cross']
    assert southern_cross['size'] == '5800'                    # the largest of its parts
    assert southern_cross['wkt'].startswith('MULTILINESTRING')


def test_busiest_landing_stations():
    stations = pd.read_csv(EXAMPLES / 'submarine_cables_2018' / 'points.csv', dtype=str, keep_default_na=False)
    top = stations.head(3).set_index('label')['size'].to_dict()
    assert top == {'Fortaleza': '13', 'Al Fujairah': '12', 'Mumbai': '12'}   # the snapshot's "Al Fujaurah" (Corrections)
    regions = json.loads(prep_lines.DEFAULTS.read_text(encoding='utf-8'))['Regions']
    assert set(stations['country_code']) <= {c for codes in regions.values() for c in codes}   # every country has a region
    assert stations.groupby('country_code')['country'].nunique().max() == 1   # one name per code


def corrections_script():
    spec = importlib.util.spec_from_file_location(
        'apply_corrections', EXAMPLES / 'submarine_cables_2018' / 'apply_corrections.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_station_layer_is_the_published_one_plus_the_log():
    fix = corrections_script()
    published, log, corrected = fix.EXAMPLE
    rebuilt = fix.apply_corrections(json.loads(published.read_text(encoding='utf-8')), fix.read_log(log))
    assert rebuilt == json.loads(corrected.read_text(encoding='utf-8')), 'rerun: python apply_corrections.py'


def test_a_log_that_no_longer_fits_fails():
    fix = corrections_script()
    layer = {'features': [{'properties': {'FID': 1, 'Country': 'UK'}}]}
    with pytest.raises(ValueError, match='was'):
        fix.apply_corrections(layer, [{'FID': '1', 'field': 'Country', 'was': 'USA', 'now': 'United States'}])


def test_cable_corridors():
    table = pd.read_csv(EXAMPLES / 'submarine_cables_2018' / 'lines.csv', dtype=str, keep_default_na=False)
    assert table['kind'].value_counts().to_dict() == {
        'Europe': 87, 'Asia\u2013Pacific': 59, 'Americas': 45, 'Africa': 31, 'Europe\u2013Asia': 18,
        'Transatlantic': 14, 'Transpacific': 11}
    corridor = table.set_index('label')['kind']
    assert corridor['FLAG Europe Asia (FEA)'] == 'Europe\u2013Asia'   # despite its leg to New York
    assert corridor['PC-1'] == 'Transpacific'                      # a ring: found by its route, not its ends
    assert corridor['Southern Cross'] == 'Transpacific'            # Hawaii counts as Oceania
    assert corridor['BRICS Cable'] == 'Africa'
    assert corridor['GLO1'] == 'Africa'                            # Cape Verde is Cape Verde, not Brazil (Corrections)
    assert corridor['Vanuatu-Fiji Interchange Cable Network'] == 'Asia\u2013Pacific'   # within 5 km of Suva


EXAMPLE_WORDS = re.compile(r'cable|submarine|greg|landing|gbps|telegeography|arcgis', re.IGNORECASE)


@pytest.mark.parametrize('name', ['d3_orthographic_globe.py', 'run_local.py', 'prep_lines.py', 'prep_defaults.json',
                                  'template/lines.csv', 'template/points.csv', 'template/params.json'])
def test_reusable_files_are_dataset_agnostic(name):
    hits = sorted({m.group(0).lower() for m in EXAMPLE_WORDS.finditer((HERE / name).read_text())})
    assert not hits, 'example-specific words in %s: %s' % (name, hits)
