"""The worked examples: their numbers, their committed pages, and their builders."""

import importlib.util
import json
import re
from pathlib import Path

import pandas as pd
import pytest

import prep_lines
import run_local
from conftest import HERE, page_data

EXAMPLES = HERE / 'examples'

EXPECTED = {
    'east_australian_humpbacks_2008_2011': dict(rows=47, lines=47, parts=47, dashed=24, first='2008', last='2010',
                                                size_range=[40.0, 7490.0], largest='Humpback 88741', points=4,
                                                icod='2011-07-27', note_has='2008–2010'),
    'submarine_cables_2018': dict(rows=265, lines=265, parts=1148, dashed=28, first='1989', last='2018',
                                  size_range=[0.56, 80000.0], largest='PCCS', points=701,
                                  icod='2018-04-28', note_has='2018'),
    'tropical_cyclones_2025': dict(rows=114, lines=114, parts=114, dashed=50, first='', last='',
                                   size_range=[25.0, 165.0], largest='Melissa', points=439,
                                   icod='2026-12-03', note_has='2025'),
    'white_storks_1991_2017': dict(rows=142, lines=142, parts=142, dashed=77, first='1993', last='2015',
                                   size_range=[1005.0, 27408.0], largest='Prinzesschen, 2004–2005', points=6,
                                   icod='2017-01-21', note_has='1991–2017'),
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


def test_example_is_dated(example):
    name, out, out_dir = example
    o, want = page_data((out_dir / out.resource).read_text(encoding='utf-8'))['options'], EXPECTED[name]
    assert o['icod'] == {'time': want['icod'], 'precision': 'day'}
    assert want['note_has'] in o['note']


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


def example_script(path):
    """A script in an example folder, as a module: ``path`` is relative to ``examples/``."""
    spec = importlib.util.spec_from_file_location(Path(path).stem, EXAMPLES / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_station_layer_is_the_published_one_plus_the_log():
    fix = example_script('submarine_cables_2018/apply_corrections.py')
    published, log, corrected = fix.EXAMPLE
    rebuilt = fix.apply_corrections(json.loads(published.read_text(encoding='utf-8')), fix.read_log(log))
    assert rebuilt == json.loads(corrected.read_text(encoding='utf-8')), 'rerun: python apply_corrections.py'


def test_a_log_that_no_longer_fits_fails():
    fix = example_script('submarine_cables_2018/apply_corrections.py')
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


def test_storm_layers_rebuild_from_the_snapshots(tmp_path, monkeypatch):
    build = example_script('tropical_cyclones_2025/source/build_data.py')
    monkeypatch.setattr(build, 'PREP_SET', tmp_path)
    build.main()
    for name in ['ibtracs_tracks_2025.geojson', 'ne_places.geojson']:
        assert (tmp_path / name).read_text(encoding='utf-8') == \
            (EXAMPLES / 'tropical_cyclones_2025' / 'ibtracs_2025_prep' / name).read_text(encoding='utf-8'), \
            'rerun: python source/build_data.py'


def test_storms():
    table = pd.read_csv(EXAMPLES / 'tropical_cyclones_2025' / 'lines.csv', dtype=str, keep_default_na=False)
    assert table['label'].is_unique
    assert table['kind'].value_counts().to_dict() == {
        'At sea': 48, 'Southeast Asia': 16, 'South Asia & Arabia': 12, 'Australia & Pacific': 10,
        'East Asia': 10, 'Americas': 9, 'Africa & Indian Ocean': 8, 'Europe': 1}
    storm = table.set_index('label')
    assert storm.loc['Melissa', 'kind'] == 'Americas' and storm.loc['Melissa', 'size'] == '165'
    assert storm.loc['Gabrielle', 'kind'] == 'Europe'                        # it reached Portugal and Spain
    assert 'joined from 2 IBTrACS records' in storm.loc['Rae', 'detail']     # a hand-over between agencies
    assert (table['size'] == '').sum() == 13                                  # no 1-minute wind given


def test_stork_layers_rebuild_from_the_snapshots(tmp_path, monkeypatch):
    build = example_script('white_storks_1991_2017/source/build_data.py')
    monkeypatch.setattr(build, 'PREP_SET', tmp_path)
    build.main()
    for name in ['storks_1991_2017.geojson', 'bottlenecks.geojson']:
        assert (tmp_path / name).read_text(encoding='utf-8') == \
            (EXAMPLES / 'white_storks_1991_2017' / 'movebank_storks_1991_2017_prep' / name).read_text(encoding='utf-8'), \
            'rerun: python source/build_data.py'


def test_storks():
    table = pd.read_csv(EXAMPLES / 'white_storks_1991_2017' / 'lines.csv', dtype=str, keep_default_na=False)
    assert table['label'].is_unique
    assert table['kind'].value_counts().to_dict() == {
        'East, by the Bosporus and the Levant': 86, 'Neither': 48, 'West, by Gibraltar': 8}
    year = table.set_index('label')
    assert (table['label'].str.startswith('Prinzesschen, ')).sum() == 9             # the stork tracked for a decade
    assert year.loc['Max, 1999–2000', 'kind'] == 'West, by Gibraltar'               # tagged in Switzerland
    assert not table['detail'].str.contains('hormone|translocat|M_ckern|\\?\\?', regex=True).any()
    south_africa = table[table['detail'].str.contains('in South Africa')]
    assert len(south_africa) == 14 and set(south_africa['kind']) == {'Neither'}    # they never cross the Mediterranean


def test_whale_layers_rebuild_from_the_snapshots(tmp_path, monkeypatch):
    build = example_script('east_australian_humpbacks_2008_2011/source/build_data.py')
    monkeypatch.setattr(build, 'PREP_SET', tmp_path)
    build.main()
    for name in ['humpbacks_2008_2011.csv', 'tagging_areas.geojson']:
        assert (tmp_path / name).read_text(encoding='utf-8') == \
            (EXAMPLES / 'east_australian_humpbacks_2008_2011' / 'movebank_humpbacks_2008_2011_prep' / name).read_text(
                encoding='utf-8'), 'rerun: python source/build_data.py'


def test_whales():
    folder = EXAMPLES / 'east_australian_humpbacks_2008_2011'
    table = pd.read_csv(folder / 'lines.csv', dtype=str, keep_default_na=False)
    assert table['label'].is_unique
    assert table['kind'].value_counts().to_dict() == {
        'Eden 2008, migrating south': 15, 'East Antarctica 2010, feeding': 13,
        'Evans Head 2009, migrating north': 13, 'Sunshine Coast 2010, migrating south': 6}
    whale = table.set_index('label')
    assert '-179.' in whale.loc['Humpback 88718', 'wkt'] and '179.' in whale.loc['Humpback 88718', 'wkt']  # crosses 180°
    assert whale.loc['Humpback 88718', 'size'] == '4748'
    assert whale.loc['Humpback 96403', 'wkt'].endswith('179.808 -69.218))')   # crosses within its last day:
    assert '-179.' not in whale.loc['Humpback 96403', 'wkt']                    # the median stays east of 180°
    assert not {'Humpback 53359', 'Humpback 88752', 'Humpback 96404'} & set(table['label'])   # no track over 2+ days
    points = pd.read_csv(folder / 'points.csv', dtype=str, keep_default_na=False)
    assert set(points['size']) == {'0'} and list(points['label'].str.extract(r': (\d+) whales')[0].astype(int)) == \
        [14, 15, 14, 7]                                                   # landmarks, linked to no whale


EXAMPLE_WORDS = re.compile(r'cable|submarine|greg|landing|gbps|telegeography|arcgis'
                           r'|storm|cyclone|hurricane|typhoon|ibtracs|stork|movebank|ciconia|flyway'
                           r'|whale|humpback|megaptera|antarctic|tagging', re.IGNORECASE)


@pytest.mark.parametrize('name', ['d3_orthographic_globe.py', 'run_local.py', 'prep_lines.py', 'positions_to_lines.py',
                                  'prep_defaults.json',
                                  'template/lines.csv', 'template/points.csv', 'template/params.json'])
def test_reusable_files_are_dataset_agnostic(name):
    hits = sorted({m.group(0).lower() for m in EXAMPLE_WORDS.finditer((HERE / name).read_text())})
    assert not hits, 'example-specific words in %s: %s' % (name, hits)
