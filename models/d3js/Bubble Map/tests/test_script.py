"""Behaviour of the brew script on small, generic data."""

import json
import re
import shutil
import subprocess

import pandas as pd
import pytest

from conftest import PARAMS, page_data


def test_template_runs(template_tables, run):
    out, stats, page = run(template_tables)
    s = stats['Overall Stats']
    assert (s['# of Rows'], s['# Mapped'], s['# Not Mapped']) == (10, 8, 2)
    assert s['Not Mapped by Reason'] == {'Blank coordinate': 1, 'Out of range': 1}
    assert s['Points by Kind'] == {'Sensor': 3, 'Survey': 3, 'Report': 2}
    assert (s['# Emphasised'], s['# Without Size'], s['# of Context Points']) == (2, 1, 3)
    assert s['Points by Area'] == {'Area 1': 2}                      # Station B (London), Report 2 (Moscow)
    assert s['Largest'] == {'label': 'Report 1', 'size': 60.0, 'longitude': 77.21, 'latitude': 28.61,
                            'time': '2024-05-04'}
    assert (s['First'], s['Last']) == ('2024-05-01 08:00:00', '2024-05-04')
    assert list(out.table.columns) == ['Kind', 'Points', 'Emphasised', 'Min Size', 'Max Size', 'First', 'Last']
    assert '<title>Test map</title>' in page


def test_points_alone_are_enough(template_points, run):
    _, stats, page = run(template_points)
    assert stats['Overall Stats']['# of Context Points'] == 0
    assert page_data(page)['context'] == [] and page_data(page)['areas'] == []


@pytest.mark.parametrize('given, expected', [('My Map.png', 'My_Map.html'), ('map', 'map.html')])
def test_filename(template_points, run, given, expected):
    out, _, _ = run(template_points, {**PARAMS, 'Map Filename': given})
    assert out.resource == expected


## --- coordinates, sizes, times -----------------------------------------------

@pytest.mark.parametrize('lon, lat, reason', [
    ('', '10', 'Blank coordinate'),
    ('east', '10', 'Not a number'),
    ('inf', '10', 'Not a number'),
    ('181', '10', 'Out of range'),
    ('10', '-90.5', 'Out of range'),
])
def test_unusable_coordinates_are_counted(run, lon, lat, reason):
    points = pd.DataFrame({'label': ['ok', 'bad'], 'longitude': ['0', lon], 'latitude': ['0', lat]})
    _, stats, page = run(points)
    assert stats['Overall Stats']['Not Mapped by Reason'] == {reason: 1}
    assert [p['label'] for p in page_data(page)['points']] == ['ok']


def test_points_are_sorted_largest_first(template_points, run):
    _, _, page = run(template_points)
    sizes = [p['size'] for p in page_data(page)['points']]
    assert sizes == [60, 45, 30, 20, 12, 8, 5, None]                  # small circles draw on top


def test_bad_time_is_named(template_points, run):
    template_points.loc[0, 'time'] = 'soon'
    with pytest.raises(ValueError, match=r"time must be .*: Station A \('soon'\)"):
        run(template_points)


def test_times_are_utc(run):
    points = pd.DataFrame({'label': ['a'], 'longitude': ['0'], 'latitude': ['0'], 'time': ['2024-01-08T16:03:00+02:00']})
    _, _, page = run(points)
    p = page_data(page)['points'][0]
    assert (p['time'], p['precision']) == ('2024-01-08T14:03:00', 'datetime')


def test_blank_time_and_size_are_allowed(run):
    points = pd.DataFrame({'label': ['a', 'b'], 'longitude': ['0', '1'], 'latitude': ['0', '1'],
                           'size': ['', '3'], 'time': ['', '']})
    _, stats, _ = run(points)
    s = stats['Overall Stats']
    assert (s['First'], s['# Without Size'], s['Largest']['label']) == ('', 1, 'b')


## --- areas -----------------------------------------------------------------

def test_multipolygon_area_counts_both_parts(template_points, run):
    areas = pd.DataFrame({'label': ['Two boxes'],
                          'wkt': ['MULTIPOLYGON (((-1 51, 1 51, 1 52, -1 52, -1 51)), ((139 35, 140 35, 140 36, 139 36, 139 35)))']})
    _, stats, page = run([template_points, areas], {**PARAMS, 'Table Roles': ['points', 'areas']})
    assert stats['Overall Stats']['Points by Area'] == {'Two boxes': 2}   # Station B and Station C
    assert page_data(page)['areas'][0]['geometry']['type'] == 'MultiPolygon'


def test_area_rings_are_clockwise_for_d3(template_tables, run):
    _, _, page = run(template_tables)
    ring = page_data(page)['areas'][0]['geometry']['coordinates'][0]
    signed = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))
    assert signed < 0                                                 # clockwise in lon/lat


@pytest.mark.parametrize('wkt', ['POINT (0 0)', 'LINESTRING (0 0, 1 1)', 'not wkt', ''])
def test_bad_area_is_named(template_points, run, wkt):
    areas = pd.DataFrame({'label': ['Broken'], 'wkt': [wkt]})
    with pytest.raises(ValueError, match=r"POLYGON or MULTIPOLYGON .*\['Broken'\]"):
        run([template_points, areas], {**PARAMS, 'Table Roles': ['points', 'areas']})


## --- parameters ------------------------------------------------------------

def test_table_roles_follow_wiring_order(template_tables, run):
    points, context, areas = template_tables
    _, a, _ = run([points, context, areas])
    _, b, _ = run([areas, points, context], {**PARAMS, 'Table Roles': ['areas', 'points', 'context']})
    assert a['Overall Stats'] == b['Overall Stats']


@pytest.mark.parametrize('roles, message', [
    (['points', 'volcanoes'], 'Table Roles must be distinct'),
    (['points', 'points'], 'Table Roles must be distinct'),
    (['context', 'areas'], 'no "points" table'),
    (['points'], '2 tables are wired'),
])
def test_bad_table_roles(template_tables, run, roles, message):
    tables = template_tables[:2] if message != 'no "points" table' else template_tables[1:]
    with pytest.raises(ValueError, match=message):
        run(tables, {**PARAMS, 'Table Roles': roles})


@pytest.mark.parametrize('name, value', [
    ('Basemap', 'moon-110m'), ('Projection', 'Mercator'), ('Size Scale', 'log'),
])
def test_bad_choice_is_named(template_points, run, name, value):
    with pytest.raises(ValueError, match='%s must be one of' % name):
        run(template_points, {**PARAMS, name: value})


def test_display_options_are_embedded(template_points, run):
    params = {**PARAMS, 'Size Scale': 'exponential', 'Size Base': '2.83', 'Basemap': 'countries-50m',
              'Projection': 'Equal Earth', 'Highlight Largest': 'false', 'Kind Colours': '{"Sensor": "#000000"}'}
    _, _, page = run(template_points, params)
    opt = page_data(page)['options']
    assert (opt['sizeScale'], opt['sizeBase'], opt['projection'], opt['highlightLargest']) == \
        ('exponential', 2.83, 'geoEqualEarth', False)
    assert [b['url'].rsplit('/', 1)[1] for b in opt['basemaps']] == ['countries-110m.json', 'countries-50m.json']
    assert opt['kindColours'] == {'Sensor': '#000000'}


def test_basemap_sharpens_to_10m_by_default(template_points, run):
    _, _, page = run(template_points, PARAMS)
    assert [(b['url'].rsplit('/', 1)[1], b['zoom']) for b in page_data(page)['options']['basemaps']] == \
        [('land-110m.json', 1), ('land-50m.json', 1.5), ('land-10m.json', 3)]


def test_no_basemap(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Basemap': 'none'})
    assert page_data(page)['options']['basemaps'] == []


def test_coarsest_basemap_only(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Basemap': 'land-110m'})
    assert [b['url'].rsplit('/', 1)[1] for b in page_data(page)['options']['basemaps']] == ['land-110m.json']


## --- Schema -------------------------------------------------------------

RENAMES = {'label': 'name', 'longitude': 'lon', 'latitude': 'lat', 'size': 'value'}


def test_schema_maps_renamed_columns(template_points, run):
    _, plain, a = run(template_points)
    _, mapped, b = run(template_points.rename(columns=RENAMES), {**PARAMS, 'Schema': {'points': RENAMES}})
    assert mapped['Overall Stats'] == plain['Overall Stats']
    assert page_data(a)['points'] == page_data(b)['points']


def test_schema_constant_fills_every_row(template_points, run):
    _, stats, _ = run(template_points.drop(columns='kind'), {**PARAMS, 'Schema': {'points': {'kind': {'value': 'site'}}}})
    assert stats['Overall Stats']['Points by Kind'] == {'site': 8}


def test_missing_required_column_is_named(template_points, run):
    with pytest.raises(ValueError, match=r"points table has no column \['latitude'\]"):
        run(template_points.drop(columns='latitude'))


@pytest.mark.parametrize('schema, message', [
    ({'layers': {}}, r"unknown Schema keys: \['layers'\]"),
    ({'points': {'colour': 'c'}}, r"unknown points fields: \['colour'\]"),
    ({'points': {'latitude': 10}}, r"points must name a column: \['latitude'\]"),
    ({'context': {'detail': {'text': 'x'}}}, r'context constants need a "value": \[.detail.\]'),
])
def test_bad_schema_is_named(template_points, run, schema, message):
    with pytest.raises(ValueError, match=message):
        run(template_points, {**PARAMS, 'Schema': schema})


def test_tooltip_shows_extra_columns(template_points, run):
    template_points['owner'] = ['Ana'] + [''] * (len(template_points) - 1)
    _, _, page = run(template_points, {**PARAMS, 'Schema': {'tooltip': ['owner']}})
    extra = {p['label']: p['extra'] for p in page_data(page)['points']}
    assert extra['Station A'] == [['owner', 'Ana']] and extra['Station B'] == []
    with pytest.raises(ValueError, match=r"tooltip columns not in the points table: \['cost'\]"):
        run(template_points, {**PARAMS, 'Schema': {'tooltip': ['cost']}})


## --- the brew contract -----------------------------------------------------

def test_one_config_string_matches_one_per_parameter(template_points, tmp_path, monkeypatch):
    """brew may pass the whole configuration as one JSON string, or one string per parameter."""
    import run_local
    config = {**PARAMS, 'Data Sources': {'Example': 'https://example.org/'}, 'Size Label': 'Reading'}
    real = run_local.fake_brewlytics
    outs = []
    for strings in ([json.dumps(config)], [json.dumps({k: v}) for k, v in config.items()]):
        def fake(tables, params, resources=(), strings=strings):
            mod = real(tables, params, resources)
            mod.inputs.list = strings
            return mod
        monkeypatch.setattr(run_local, 'fake_brewlytics', fake)
        outs.append(run_local.run([template_points], {}, (), tmp_path / str(len(outs))).string)
    assert outs[0] == outs[1]
    assert json.loads(outs[0])['Parameters'] == config


def test_single_inputs_table_is_the_points_table(template_points, tmp_path, monkeypatch):
    import run_local
    real = run_local.fake_brewlytics

    def fake(tables, params, resources=()):
        mod = real(tables, params, resources)
        mod.inputs.table, mod.inputs.tables = tables[0], []
        return mod
    monkeypatch.setattr(run_local, 'fake_brewlytics', fake)
    out = run_local.run([template_points], PARAMS, (), tmp_path)
    assert json.loads(out.string)['Overall Stats']['# Mapped'] == 8


def test_brew_type_suffixes_are_removed(template_points, run):
    out, stats, _ = run(template_points.rename(columns={'latitude': 'latitude{decimal}', 'label': 'label{string}'}))
    assert stats['Overall Stats']['# Mapped'] == 8


def test_numeric_columns_work(template_points, run):
    numeric = template_points.copy()
    for c in ('longitude', 'latitude', 'size'):
        numeric[c] = pd.to_numeric(numeric[c], errors='coerce')
    _, a, _ = run(template_points)
    _, b, _ = run(numeric)
    assert a['Overall Stats'] == b['Overall Stats']


## --- page safety ----------------------------------------------------------

def test_data_cannot_close_the_script_tag(template_points, run):
    template_points.loc[0, 'detail'] = '</script><script>alert(1)</script>'
    _, _, page = run(template_points)
    assert '</script><script>alert(1)' not in page
    assert {p['label']: p['detail'] for p in page_data(page)['points']}['Station A'] == '</script><script>alert(1)</script>'


def test_title_is_escaped(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Map Title': '<b>Bold</b> & co'})
    assert '<title>&lt;b&gt;Bold&lt;/b&gt; &amp; co</title>' in page


URLS = {
    'https://example.org/a?b=1': 'https://example.org/a?b=1',
    'http://example.org/': 'http://example.org/',
    'javascript:alert(1)': None,
    'data:text/html,<b>x</b>': None,
    '/relative/path': None,
    '': None,
}


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_safe_url_allows_only_http_and_https(template_points, run):
    _, _, page = run(template_points)
    js = re.search(r'(const esc = .*?\nconst safeLink = [^\n]*\n)', page, re.DOTALL).group(1)
    probe = js + 'const cases = %s;\nconsole.log(JSON.stringify(cases.map((u) => [safeUrl(u), safeLink(u, "t")])));' \
        % json.dumps(list(URLS))
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    for (url, expected), (safe, link) in zip(URLS.items(), got):
        assert safe == expected, url
        if expected is None:
            assert link == '', url
        else:
            assert link.startswith('<a href="http') and 'rel="noopener"' in link, url


## --- latitude range ----------------------------------------------------------

def test_latitude_range_defaults_to_leaving_out_antarctica(template_points, run):
    _, stats, page = run(template_points)
    assert page_data(page)['options']['latitudeRange'] == [-60.0, 90.0]
    assert (stats['Overall Stats']['# South of Map'], stats['Overall Stats']['# North of Map']) == (0, 0)


def test_points_outside_the_latitude_range_are_counted(run):
    points = pd.DataFrame({'label': ['north', 'south', 'pole'], 'longitude': ['0', '0', '0'],
                           'latitude': ['50', '-61', '-89']})
    _, stats, page = run(points)
    assert (stats['Overall Stats']['# South of Map'], stats['Overall Stats']['# North of Map']) == (2, 0)
    assert len(page_data(page)['points']) == 3                        # kept for the table view
    _, whole, _ = run(points, {**PARAMS, 'Latitude Range': '[-90, 90]'})
    assert whole['Overall Stats']['# South of Map'] == 0


@pytest.mark.parametrize('band', [[-60], [10, -10], [-95, 90], ['south', 'north'], 'all'])
def test_bad_latitude_range_is_named(template_points, run, band):
    with pytest.raises(ValueError, match=r'Latitude Range must be \[south, north\]'):
        run(template_points, {**PARAMS, 'Latitude Range': band})


## --- minimum size, point noun ------------------------------------------------

def test_minimum_size_leaves_out_smaller_points(template_points, run):
    _, stats, page = run(template_points, {**PARAMS, 'Minimum Size': '20'})
    s = stats['Overall Stats']
    assert (s['Minimum Size'], s['# Below Minimum Size'], s['# Mapped'], s['# Not Mapped']) == (20.0, 3, 5, 2)
    assert s['# of Rows'] == s['# Mapped'] + s['# Not Mapped'] + s['# Below Minimum Size']
    assert sorted(p['label'] for p in page_data(page)['points']) == \
        ['Report 1', 'Station B', 'Station C', 'Survey 2', 'Survey 3']   # Survey 3 has no size, so it stays


def test_no_minimum_size_keeps_everything(template_points, run):
    _, stats, _ = run(template_points)
    assert (stats['Overall Stats']['Minimum Size'], stats['Overall Stats']['# Below Minimum Size']) == (None, 0)


@pytest.mark.parametrize('bad', ['big', 'nan', 'inf'])
def test_bad_minimum_size_is_named(template_points, run, bad):
    with pytest.raises(ValueError, match='Minimum Size must be a number'):
        run(template_points, {**PARAMS, 'Minimum Size': bad})


def test_minimum_size_note_is_embedded(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Minimum Size': 10, 'Minimum Size Note': 'Small ones are noise.'})
    assert page_data(page)['options']['minimumSizeNote'] == 'Small ones are noise.'


def test_minimum_size_reason_is_embedded(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Minimum Size': 10, 'Minimum Size Reason': 'Sensors miss them.'})
    assert page_data(page)['options']['minimumSizeReason'] == 'Sensors miss them.'


@pytest.mark.parametrize('given, expected', [
    (None, ['point', 'points']), ('site', ['site', 'sites']),
    (['person', 'people'], ['person', 'people']), ('["mouse", "mice"]', ['mouse', 'mice']),
])
def test_point_noun(template_points, run, given, expected):
    params = {**PARAMS} if given is None else {**PARAMS, 'Point Noun': given}
    _, _, page = run(template_points, params)
    assert page_data(page)['options']['pointNoun'] == expected


## --- centre longitude ------------------------------------------------------

@pytest.mark.parametrize('given, expected', [(None, 0.0), ('150', 150.0), (-75, -75.0)])
def test_center_longitude(template_points, run, given, expected):
    params = {**PARAMS} if given is None else {**PARAMS, 'Center Longitude': given}
    _, _, page = run(template_points, params)
    assert page_data(page)['options']['centerLongitude'] == expected


@pytest.mark.parametrize('bad', ['east', '200', '-181'])
def test_bad_center_longitude_is_named(template_points, run, bad):
    with pytest.raises(ValueError, match='Center Longitude must be a number from -180 to 180'):
        run(template_points, {**PARAMS, 'Center Longitude': bad})


## --- glossary ------------------------------------------------------------------

def test_glossary_is_embedded(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Glossary': '{"Reading": "What the sensor measured.", " ": "dropped"}'})
    assert page_data(page)['options']['glossary'] == {'Reading': 'What the sensor measured.'}


@pytest.mark.parametrize('bad', ['["a", "b"]', 'not json', '"text"'])
def test_bad_glossary_is_named(template_points, run, bad):
    with pytest.raises(ValueError, match='Glossary must be a JSON object'):
        run(template_points, {**PARAMS, 'Glossary': bad})


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_glossary_links_whole_terms_only(template_points, run):
    glossary = {'mw': 'a', 'mww': 'b', 'Depth': 'c', 'a<b': 'd'}
    _, _, page = run(template_points, {**PARAMS, 'Glossary': glossary})
    esc = re.search(r'(const esc = [^\n]*\n)', page).group(1)
    block = re.search(r'(const glossary = opt.glossary;.*?\nconst linkTerms = .*?\n\};\n)', page, re.DOTALL).group(1)
    probe = ('const opt = {glossary: %s};\n' % json.dumps(glossary)) + esc + block + \
        'console.log(JSON.stringify(["Depth 10 km · mww", "mw and mwr", "x a<b y", "Depths"].map(linkTerms)));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    link = lambda t: '<a href="#" class="term" data-term="%s">%s</a>' % (t, t)
    assert got == [link('Depth') + ' 10 km · ' + link('mww'),        # mww, not mw inside it
                   link('mw') + ' and mwr',                          # mwr isn't a term
                   'x ' + link('a&lt;b') + ' y',                    # escaped, still linked
                   'Depths']                                         # whole words only


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_glossary_click_finds_terms_with_special_characters(template_points, run):
    # the link's data-term reaches the click handler decoded (a<b), while termOf is keyed escaped (a&lt;b)
    glossary = {'a<b': 'd', 'R&D': 'e', 'Depth': 'c'}
    _, _, page = run(template_points, {**PARAMS, 'Glossary': glossary})
    esc = re.search(r'(const esc = [^\n]*\n)', page).group(1)
    term_of = re.search(r'(const termOf = [^\n]*\n)', page).group(1)
    lookup = re.search(r'const term = (termOf\.get\([^;]*\));', page).group(1).replace('a.dataset.term', 'decoded')
    probe = ('const glossary = %s;\n' % json.dumps(glossary)) + esc + term_of + \
        'console.log(JSON.stringify(["a<b", "R&D", "Depth"].map((decoded) => %s)));' % lookup
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    assert got == ['a<b', 'R&D', 'Depth']


def test_table_view_says_when_it_lists_only_the_first_rows(template_points, run):
    _, _, page = run(template_points)
    assert 'const TABLE_MAX = 2000;' in page
    assert 'rows.slice(0, TABLE_MAX)' in page
    assert '`(the first ${fmt(TABLE_MAX)} of ${fmt(rows.length)})`' in page


def test_size_base_zero_is_refused_not_replaced(template_points, run):
    with pytest.raises(ValueError, match='Size Base must be a number above 0'):
        run(template_points, {**PARAMS, 'Size Scale': 'exponential', 'Size Base': 0})


def test_docstring_names_every_default_role():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / 'd3_bubble_map.py').read_text(encoding='utf-8')
    doc = text.split('"""')[1]
    roles = re.search(r"^DEFAULT_ROLES = (\[.*\])$", text, re.M).group(1)
    assert doc.count(json.dumps(eval(roles))) == 2                    # under inputs.tables and Table Roles
    assert 'Up to four tables' in doc


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_popup_labels_latitude_and_longitude(template_points, run):
    _, _, page = run(template_points)
    js = re.search(r'(const hemi = [^\n]*\nconst latLon = [^\n]*\n)', page).group(1)
    probe = 'const d3 = {format: () => (v) => v.toFixed(3)};\n' + js + \
        'console.log(JSON.stringify([{lat: -57.519, lon: -146.874}, {lat: 35.69, lon: 139.69}, {lat: 0, lon: 0}].map(latLon)));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    assert got == ['Lat 57.519° S · Lon 146.874° W', 'Lat 35.690° N · Lon 139.690° E',
                   'Lat 0.000° · Lon 0.000°']


def test_title_placeholders_are_filled(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Map Title': '{n} sites; the biggest: {largest}'})
    assert '<title>8 sites; the biggest: Report 1</title>' in page and '<h1>8 sites; the biggest: Report 1</h1>' in page


def test_title_without_placeholders_is_unchanged(template_points, run):
    _, stats, page = run(template_points)
    assert '<title>Test map</title>' in page and stats['Parameters']['Map Title'] == 'Test map'


def test_title_line_break_makes_a_subtitle(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Map Title': 'Readings <b>\nThe biggest: {largest}'})
    assert '<title>Readings &lt;b&gt;</title>' in page                       # the tab takes the first line
    assert '<h1>Readings &lt;b&gt; <span class="title-line">The biggest: Report 1</span></h1>' in page


def test_page_title_names_the_tab(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Map Title': 'Readings\nThe biggest: {largest}',
                                       'Page Title': '{n} readings <b>'})
    assert '<title>8 readings &lt;b&gt;</title>' in page and '<h1>Readings <span' in page


def test_page_has_an_icon_in_the_point_colour(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Point Colour': '#2b8cbe'})
    icon = re.search(r'<link rel="icon" href="data:image/svg\+xml,([^"]+)">', page)
    assert icon and '%232b8cbe' in icon.group(1)                               # built in: no icon file to load


## --- short labels, shade, flag label ----------------------------------------------

def test_short_label_defaults_to_label(template_points, run):
    template_points['short'] = ['A'] + [''] * (len(template_points) - 1)
    _, _, page = run(template_points)
    short = {p['label']: p['short'] for p in page_data(page)['points']}
    assert short['Station A'] == 'A' and short['Station B'] == 'Station B'


SHADE = {'label': 'Level', 'unit': 'm', 'breaks': [10, 40], 'colours': ['#111111', '#555555', '#999999'],
         'names': ['low', 'mid', 'high']}


def test_shade_is_read_and_embedded(template_points, run):
    template_points['shade'] = template_points['size']
    _, _, page = run(template_points, {**PARAMS, 'Shade': SHADE, 'Flag Label': 'over 40'})
    data = page_data(page)
    assert data['options']['shade'] == {**SHADE, 'breaks': [10.0, 40.0], 'dark': SHADE['colours']}   # dark defaults to colours
    assert data['options']['flagLabel'] == 'over 40'
    assert {p['label']: p['shade'] for p in data['points']}['Report 1'] == 60.0


def test_shade_dark_colours_are_embedded(template_points, run):
    dark = ['#eeeeee', '#bbbbbb', '#888888']
    _, _, page = run(template_points, {**PARAMS, 'Shade': {**SHADE, 'dark': dark}})
    assert page_data(page)['options']['shade']['dark'] == dark


def test_no_shade_by_default(template_points, run):
    assert page_data(run(template_points)[2])['options']['shade'] is None


@pytest.mark.parametrize('bad', [
    {'breaks': [40, 10], 'colours': ['#1', '#2', '#3']},           # not ascending
    {'breaks': [10, 40], 'colours': ['#1', '#2']},                 # one colour short
    {'breaks': [10], 'colours': ['#1', '#2'], 'names': ['a']},     # one name short
    {'breaks': ['x'], 'colours': ['#1', '#2']},
    {'breaks': [10], 'colours': ['#1', '#2'], 'dark': ['#3']},     # one dark colour short
])
def test_bad_shade_is_named(template_points, run, bad):
    with pytest.raises(ValueError, match='Shade needs ascending "breaks"'):
        run(template_points, {**PARAMS, 'Shade': bad})


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_shade_classes_follow_the_breaks(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Shade': SHADE})
    js = re.search(r'(const shadeOf = [^\n]*\n)', page).group(1)
    probe = 'const OTHER = "grey"; const opt = %s;\n' % json.dumps({'shade': SHADE}) + js + \
        'console.log(JSON.stringify([0, 9.9, 10, 39, 40, 500, null].map(shadeOf)));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    ## each class is a CSS variable, set from colours (or dark, in dark mode)
    assert got == ['var(--shade-0)', 'var(--shade-0)', 'var(--shade-1)', 'var(--shade-1)',
                   'var(--shade-2)', 'var(--shade-2)', 'grey']


## --- lines, ICOD -----------------------------------------------------------------

def test_lines_are_drawn_from_wkt(template_points, run):
    lines = pd.DataFrame({'label': ['Ridge', 'Two parts'],
                          'wkt': ['LINESTRING (0 0, 10 10.123456789)', 'MULTILINESTRING ((0 0, 1 1), (2 2, 3 3))']})
    _, _, page = run([template_points, lines], {**PARAMS, 'Table Roles': ['points', 'lines'], 'Lines Label': 'Boundaries'})
    data = page_data(page)
    assert [f['geometry']['type'] for f in data['lines']] == ['LineString', 'MultiLineString']
    assert data['lines'][0]['geometry']['coordinates'] == [[0, 0], [10, 10.1235]]        # rounded to ~10 m
    assert data['options']['linesLabel'] == 'Boundaries'


@pytest.mark.parametrize('wkt', ['POINT (0 0)', 'POLYGON ((0 0, 1 0, 1 1, 0 0))', 'not wkt'])
def test_bad_line_is_named(template_points, run, wkt):
    lines = pd.DataFrame({'label': ['Broken'], 'wkt': [wkt]})
    with pytest.raises(ValueError, match=r"LINESTRING or MULTILINESTRING .*\['Broken'\]"):
        run([template_points, lines], {**PARAMS, 'Table Roles': ['points', 'lines']})


@pytest.mark.parametrize('given, expected', [
    ('2026-12-02T20:52:09Z', {'time': '2026-12-02T20:52:09', 'precision': 'datetime'}),
    ('2026-12-02', {'time': '2026-12-02', 'precision': 'day'}),
    (None, None),
])
def test_icod(template_points, run, given, expected):
    params = {**PARAMS} if given is None else {**PARAMS, 'ICOD': given}
    assert page_data(run(template_points, params)[2])['options']['icod'] == expected


def test_bad_icod_is_named(template_points, run):
    with pytest.raises(ValueError, match='ICOD must be a date'):
        run(template_points, {**PARAMS, 'ICOD': 'yesterday'})


def test_downloads_are_named_after_the_page(template_points, run):
    _, _, page = run(template_points, {**PARAMS, 'Map Filename': 'My Map.html'})
    assert page_data(page)['options']['fileStem'] == 'My_Map'
    assert 'id="download"' in page and 'id="snapshot"' in page


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_csv_cells_are_quoted_when_needed(template_points, run):
    _, _, page = run(template_points)
    js = re.search(r'(const csvCell = [^\n]*\n)', page).group(1)
    probe = js + 'console.log(JSON.stringify(["plain", "a, b", \'say "hi"\', "two\\nlines", null, 4.5].map(csvCell)));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    assert got == ['plain', '"a, b"', '"say ""hi"""', '"two\nlines"', '', '4.5']
