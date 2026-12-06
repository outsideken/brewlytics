"""The brew script on the template data and on small hand-made tables."""

import json
import re
import shutil
import subprocess

import pandas as pd
import pytest

from conftest import HERE, PARAMS, page_data

import run_local


def lines(*rows, **columns):
    """A lines table from (label, wkt) pairs plus optional equal-length columns."""
    table = pd.DataFrame(rows, columns=['label', 'wkt'])
    for k, v in columns.items():
        table[k] = v
    return table


## --- template ------------------------------------------------------------------

def test_template_runs(template_tables, run):
    out, stats, page = run(template_tables, {**PARAMS, 'Table Roles': ['lines', 'points']})
    s = stats['Overall Stats']
    assert (s['# of Rows'], s['# of Lines'], s['# of Parts'], s['# Dashed']) == (4, 4, 5, 1)
    assert (s['First'], s['Last'], s['Size Range'], s['# Without Size'], s['# Without Time']) == ('2001', '2019', [60.0, 1200.0], 1, 1)
    assert s['Largest'] == {'label': 'East Route', 'size': 1200.0}
    assert (s['# of Point Rows'], s['# of Points'], s['# Points Not Mapped']) == (5, 4, 1)
    assert (s['# Point Links'], s['# Point Links Not Found']) == (4, 0)
    assert s['Kinds'] == {'Ocean': 2, 'Coastal': 1}
    assert list(out.table.columns) == ['Line', 'Parts', 'Size', 'Time', 'Kind', 'Dashed']
    assert out.table.set_index('Line').loc['East Route', 'Kind'] == 'Coastal'
    assert out.table.set_index('Line').loc['South Route', 'Parts'] == 2
    assert out.table.set_index('Line').loc['North Route', 'Time'] == '2001'
    assert out.resource == 'test_globe.html'


def test_lines_alone_are_enough(template_lines, run):
    _, stats, page = run(template_lines)
    assert stats['Overall Stats']['# of Points'] == 0
    assert page_data(page)['points'] == []


def test_lines_are_drawn_thickest_first(template_lines, run):
    _, _, page = run(template_lines)
    assert [l['label'] for l in page_data(page)['lines']] == ['East Route', 'North Route', 'South Route', 'Old Route']


def test_geometry_is_embedded_as_geojson(template_lines, run):
    _, _, page = run(template_lines)
    south = next(l for l in page_data(page)['lines'] if l['label'] == 'South Route')
    assert south['geometry']['type'] == 'MultiLineString' and len(south['geometry']['coordinates']) == 2
    assert south['geometry']['coordinates'][0][0] == [-43.2, -22.9]


def test_rows_with_one_label_are_one_line(run):
    table = lines(('A', 'LINESTRING (0 0, 1 1)'), ('A', 'LINESTRING (1 1, 2 0)'), ('B', 'LINESTRING (5 5, 6 6)'),
                  dashed=['Y', '', ''])
    out, stats, _ = run(table)
    s = stats['Overall Stats']
    assert (s['# of Rows'], s['# of Lines'], s['# of Parts'], s['# Dashed']) == (3, 2, 3, 1)
    assert out.table.set_index('Line').loc['A', 'Parts'] == 2


@pytest.mark.parametrize('wkt', ['POINT (0 0)', 'POLYGON ((0 0, 1 0, 1 1, 0 0))', 'not wkt', '', 'LINESTRING (0 95, 1 1)',
                                 'LINESTRING (200 0, 1 1)', 'LINESTRING EMPTY'])
def test_bad_line_is_named(run, wkt):
    with pytest.raises(ValueError, match=r"lines wkt must be a LINESTRING or MULTILINESTRING.*\['bad'\]"):
        run(lines(('good', 'LINESTRING (0 0, 1 1)'), ('bad', wkt)))


def test_bad_time_is_named(run):
    with pytest.raises(ValueError, match=r"time must be.*A \('soon'\)"):
        run(lines(('A', 'LINESTRING (0 0, 1 1)'), time=['soon']))


@pytest.mark.parametrize('given, expected', [('1999', ('1999-01-01', 'year')), ('1999.0', ('1999-01-01', 'year')),
                                             ('1999-04', ('1999-04-01', 'month')), ('1999-04-02', ('1999-04-02', 'day')),
                                             ('1999-04-02T10:00:00+02:00', ('1999-04-02T08:00:00', 'datetime'))])
def test_times_are_read(run, given, expected):
    _, _, page = run(lines(('A', 'LINESTRING (0 0, 1 1)'), time=[given]))
    l = page_data(page)['lines'][0]
    assert (l['time'], l['precision']) == expected


def test_log_width_needs_sizes_above_zero(run):
    with pytest.raises(ValueError, match='Width Scale log needs every size above 0'):
        run(lines(('A', 'LINESTRING (0 0, 1 1)'), size=['0']), {**PARAMS, 'Width Scale': 'log'})


def test_blank_or_bad_size_is_none(run):
    _, stats, page = run(lines(('A', 'LINESTRING (0 0, 1 1)'), ('B', 'LINESTRING (2 2, 3 3)'), ('C', 'LINESTRING (4 4, 5 5)'),
                               size=['', 'big', '7']))
    assert [l['size'] for l in page_data(page)['lines']] == [7.0, None, None]
    assert stats['Overall Stats']['# Without Size'] == 2


def test_points_with_unusable_coordinates_are_counted(run):
    table = lines(('A', 'LINESTRING (0 0, 1 1)'))
    pts = pd.DataFrame({'label': ['ok', 'blank', 'text', 'far'], 'longitude': ['1', '', 'x', '200'], 'latitude': ['1', '2', '3', '4']})
    _, stats, page = run([table, pts])
    assert (stats['Overall Stats']['# of Points'], stats['Overall Stats']['# Points Not Mapped']) == (1, 3)
    assert [p['label'] for p in page_data(page)['points']] == ['ok']


## --- parameters --------------------------------------------------------------

@pytest.mark.parametrize('given, expected', [('My Globe.png', 'My_Globe.html'), ('globe', 'globe.html')])
def test_filename(template_lines, run, given, expected):
    out, _, _ = run(template_lines, {**PARAMS, 'Map Filename': given})
    assert out.resource == expected


def test_display_options_are_embedded(template_lines, run):
    params = {**PARAMS, 'Width Label': 'Flow', 'Width Unit': 'MW', 'Width Scale': 'log', 'Dashed Label': 'Planned',
              'Lines Label': 'Routes', 'Points Label': 'Stops', 'Line Noun': ['route', 'routes'], 'Note': 'As of then.',
              'ICOD': '2018-04-28', 'Center Longitude': '150', 'Center Latitude': -10, 'Time Label': 'Opened',
              'Basemap': 'countries-50m', 'Line Colour': '#123456'}
    _, _, page = run(template_lines, params)
    o = page_data(page)['options']
    assert (o['widthLabel'], o['widthUnit'], o['widthScale'], o['dashedLabel']) == ('Flow', 'MW', 'log', 'Planned')
    assert (o['linesLabel'], o['pointsLabel'], o['lineNoun'], o['note'], o['timeLabel']) == \
        ('Routes', 'Stops', ['route', 'routes'], 'As of then.', 'Opened')
    assert o['icod'] == {'time': '2018-04-28', 'precision': 'day'}
    assert (o['centerLongitude'], o['centerLatitude'], o['lineColour']) == (150.0, -10.0, '#123456')
    assert [b['url'].rsplit('/', 1)[1] for b in o['basemaps']] == ['countries-110m.json', 'countries-50m.json']


def test_defaults(template_lines, run):
    _, _, page = run(template_lines)
    o = page_data(page)['options']
    assert (o['widthLabel'], o['widthScale'], o['dashedLabel'], o['linesLabel'], o['lineNoun']) == \
        ('Size', 'linear', 'Dashed', 'Lines', ['line', 'lines'])
    assert (o['centerLongitude'], o['centerLatitude'], o['icod'], o['note']) == (0.0, 20.0, None, '')
    assert [(b['url'].rsplit('/', 1)[1], b['zoom']) for b in o['basemaps']] == \
        [('land-110m.json', 1), ('land-50m.json', 1.5), ('land-10m.json', 3)]   # sharper as the reader zooms in
    assert len(o['timeColours']['colours']) >= 2 and len(o['timeColours']['dark']) >= 2


def test_no_basemap(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Basemap': 'none'})
    assert page_data(page)['options']['basemaps'] == []


def test_hidden_wins_over_display_rules(template_lines, run):
    """#years and the note start hidden and show only when needed; a display rule must not override that."""
    _, _, page = run(template_lines.drop(columns=['time']), PARAMS)
    assert '[hidden] { display: none !important; }' in page and '<div id="years" hidden>' in page


def test_coarsest_basemap_only(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Basemap': 'land-110m'})
    assert [b['url'].rsplit('/', 1)[1] for b in page_data(page)['options']['basemaps']] == ['land-110m.json']


@pytest.mark.parametrize('name, value, message', [
    ('Width Scale', 'square', 'Width Scale must be one of'),
    ('Basemap', 'moon', 'Basemap must be one of'),
    ('Center Longitude', 'east', 'Center Longitude must be a number'),
    ('Center Latitude', '91', 'Center Latitude must be a number'),
    ('ICOD', 'yesterday', 'ICOD must be a date'),
    ('Time Colours', '["#000000"]', 'Time Colours needs at least two colours'),
    ('Line Noun', '["a", "b", "c"]', 'Line Noun must be'),
    ('Colour By', 'size', 'Colour By must be one of'),
    ('Kind Colours', '"red"', 'Kind Colours must be'),
])
def test_bad_parameter_is_named(template_lines, run, name, value, message):
    with pytest.raises(ValueError, match=message):
        run(template_lines, {**PARAMS, name: value})


def test_time_colours_list_is_used_for_both_themes(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Time Colours': ['#eeeeee', '#111111']})
    assert page_data(page)['options']['timeColours'] == {'colours': ['#eeeeee', '#111111'], 'dark': ['#eeeeee', '#111111']}


def test_time_colours_dark_list(template_lines, run):
    spec = {'colours': ['#eeeeee', '#111111'], 'dark': ['#333333', '#ffffff']}
    _, _, page = run(template_lines, {**PARAMS, 'Time Colours': spec})
    assert page_data(page)['options']['timeColours'] == spec


## --- colour -----------------------------------------------------------------

def test_colour_by_kind_when_lines_have_kinds(template_lines, run):
    _, _, page = run(template_lines)
    o = page_data(page)['options']
    assert o['colourBy'] == 'kind'
    assert o['kinds'] == [{'kind': 'Ocean', 'lines': 2, 'colour': '#1b9e77'},     # most lines first
                          {'kind': 'Coastal', 'lines': 1, 'colour': '#d95f02'}]


@pytest.mark.parametrize('drop, expected', [(['kind'], 'time'), (['kind', 'time'], 'none')])
def test_colour_by_falls_back(template_lines, run, drop, expected):
    _, _, page = run(template_lines.drop(columns=drop))
    assert page_data(page)['options']['colourBy'] == expected


def test_colour_by_time_is_chosen(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Colour By': 'time'})
    assert page_data(page)['options']['colourBy'] == 'time'


def test_kind_colours_list(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Kind Colours': ['#111111']})
    assert [(k['kind'], k['colour']) for k in page_data(page)['options']['kinds']] == \
        [('Ocean', '#111111'), ('Coastal', None)]                                 # beyond the list: grey


def test_kind_colours_by_name(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Kind Colours': {'Coastal': '#1b9e77'}})
    assert [(k['kind'], k['colour']) for k in page_data(page)['options']['kinds']] == \
        [('Ocean', '#d95f02'), ('Coastal', '#1b9e77')]                            # the unnamed take unused defaults


def test_title_placeholders_are_filled(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Map Title': '{n} routes; the largest: {largest}\nSecond line',
                                      'Page Title': 'Tab: {n}'})
    assert '<h1>4 routes; the largest: East Route <span class="title-line">Second line</span></h1>' in page
    assert '<title>Tab: 4</title>' in page
    assert page_data(page)['options']['titleHasCount'] is True


def test_title_is_escaped(template_lines, run):
    _, _, page = run(template_lines, {**PARAMS, 'Map Title': '<b>bold</b> & co'})
    assert '<h1>&lt;b&gt;bold&lt;/b&gt; &amp; co</h1>' in page


def test_page_has_an_icon(template_lines, run):
    _, _, page = run(template_lines)
    assert re.search(r'<link rel="icon" href="data:image/svg\+xml,[^"]+">', page)


def test_data_cannot_close_the_script_tag(run):
    _, _, page = run(lines(('</script><script>alert(1)</script>', 'LINESTRING (0 0, 1 1)')))
    assert page.count('</script>') == 4          # the data block, d3, topojson and the page's own script: none from the data
    assert page_data(page)['lines'][0]['label'] == '</script><script>alert(1)</script>'


## --- tables and schema ------------------------------------------------------

def test_table_roles_follow_wiring_order(template_tables, run):
    _, stats, _ = run(list(reversed(template_tables)), {**PARAMS, 'Table Roles': ['points', 'lines']})
    assert (stats['Overall Stats']['# of Lines'], stats['Overall Stats']['# of Points']) == (4, 4)


@pytest.mark.parametrize('roles, message', [
    (['lines', 'lines'], 'must be distinct'),
    (['lines', 'areas'], 'must be distinct'),
    (['lines'], '2 tables are wired but Table Roles names 1'),
    (['points', 'other'], 'must be distinct'),
])
def test_bad_table_roles(template_tables, run, roles, message):
    with pytest.raises(ValueError, match=message):
        run(template_tables, {**PARAMS, 'Table Roles': roles})


def test_points_table_alone_is_refused(template_tables, run):
    with pytest.raises(ValueError, match='has no "lines" table'):
        run(template_tables[1:], {**PARAMS, 'Table Roles': ['points']})


def test_schema_maps_renamed_columns(template_lines, run):
    renamed = template_lines.rename(columns={'label': 'name', 'size': 'flow', 'time': 'opened'})
    _, stats, _ = run(renamed, {**PARAMS, 'Schema': {'lines': {'label': 'name', 'size': 'flow', 'time': 'opened'}}})
    assert stats['Overall Stats']['Largest'] == {'label': 'East Route', 'size': 1200.0}


def test_schema_constant_fills_every_row(template_lines, run):
    _, stats, _ = run(template_lines, {**PARAMS, 'Schema': {'lines': {'dashed': {'value': 'Y'}}}})
    assert stats['Overall Stats']['# Dashed'] == 4


def test_missing_required_column_is_named(template_lines, run):
    with pytest.raises(ValueError, match=r"The lines table has no column \['geometry'\]"):
        run(template_lines, {**PARAMS, 'Schema': {'lines': {'wkt': 'geometry'}}})


@pytest.mark.parametrize('schema, message', [
    ({'areas': {}}, 'unknown Schema keys'),
    ({'lines': {'colour': 'c'}}, 'unknown lines fields'),
    ({'lines': {'label': {'value': 'x'}}}, 'lines must name a column'),
    ({'points': {'size': {'v': 1}}}, 'points constants need a "value"'),
    ({'tooltip': {'areas': ['x']}}, 'unknown tooltip tables'),
])
def test_bad_schema_is_named(template_lines, run, schema, message):
    with pytest.raises(ValueError, match=message):
        run(template_lines, {**PARAMS, 'Schema': schema})


def test_tooltip_list_means_the_lines_table(run):
    table = lines(('A', 'LINESTRING (0 0, 1 1)'), owner=['Ann'], status=[''])
    _, _, page = run(table, {**PARAMS, 'Schema': {'tooltip': ['owner', 'status']}})
    assert page_data(page)['lines'][0]['extra'] == [['owner', 'Ann']]         # blank values left out


def test_tooltip_for_points(template_tables, run):
    pts = template_tables[1].assign(country=['US', 'PT', 'SG', 'JP', ''])
    _, _, page = run([template_tables[0], pts], {**PARAMS, 'Schema': {'tooltip': {'points': ['country']}}})
    assert page_data(page)['points'][0]['extra'] == [['country', 'US']]


def test_tooltip_column_must_exist(template_lines, run):
    with pytest.raises(ValueError, match=r"tooltip columns not in the lines table: \['owner'\]"):
        run(template_lines, {**PARAMS, 'Schema': {'tooltip': ['owner']}})


def test_brew_type_suffixes_are_removed(template_lines, run):
    suffixed = template_lines.rename(columns=lambda c: c + '{string}')
    _, stats, _ = run(suffixed)
    assert stats['Overall Stats']['# of Lines'] == 4


def test_numeric_columns_work(template_lines, run):
    typed = template_lines.assign(size=pd.to_numeric(template_lines['size']), time=pd.to_numeric(template_lines['time']))
    _, stats, _ = run(typed)
    assert (stats['Overall Stats']['First'], stats['Overall Stats']['Size Range']) == ('2001', [60.0, 1200.0])


def test_one_config_string_matches_one_per_parameter(template_lines, tmp_path, monkeypatch):
    params = {**PARAMS, 'Width Label': 'Flow', 'Note': 'n'}
    outs = []
    for strings in ([json.dumps(params)], [json.dumps({k: v}) for k, v in params.items()]):
        monkeypatch.setattr(run_local, 'fake_brewlytics', lambda t, p, r, s=strings: _fake(t, s))
        outs.append(run_local.run([template_lines], params, (), tmp_path / str(len(outs))).string)
    assert outs[0] == outs[1]


def test_config_as_a_resource_matches_config_as_a_string(template_lines, tmp_path, monkeypatch):
    params = {**PARAMS, 'Width Label': 'Flow', 'Note': 'n'}
    text = json.dumps(params)
    (tmp_path / 'config.json').write_text(text, encoding='utf-8')
    (tmp_path / 'other.json').write_text(json.dumps({**params, 'Note': 'x'}), encoding='utf-8')
    ways = {'string': ([text], []), 'path': ([], [str(tmp_path / 'config.json')]),
            'resource, then a string that wins': ([json.dumps({'Note': 'n'})], [str(tmp_path / 'other.json')])}
    outs = {}
    for name, (strings, resources) in ways.items():
        monkeypatch.setattr(run_local, 'fake_brewlytics', lambda t, p, r, s=strings, x=resources: _fake(t, s, x))
        outs[name] = run_local.run([template_lines], params, (), tmp_path / str(len(outs))).string
    assert len(set(outs.values())) == 1, outs.keys()


def _fake(tables, strings, resources=()):
    import types
    mod = types.ModuleType('brewlytics')
    mod.inputs = types.SimpleNamespace(list=strings, tables=list(tables), resources=list(resources))
    mod.outputs = types.SimpleNamespace()
    mod.__all__ = ['inputs', 'outputs']
    return mod


def test_single_inputs_table_is_the_lines_table(template_lines, tmp_path, monkeypatch):
    real = run_local.fake_brewlytics

    def single(tables, params, resources=()):
        mod = real(tables, params, resources)
        mod.inputs.table, mod.inputs.tables = tables[0], []
        return mod
    monkeypatch.setattr(run_local, 'fake_brewlytics', single)
    out = run_local.run([template_lines], PARAMS, (), tmp_path)
    assert json.loads(out.string)['Overall Stats']['# of Lines'] == 4


def test_map_table_converts_to_arrow_as_brew_stores_it(template_lines, run):
    pa = pytest.importorskip('pyarrow')
    out, _, _ = run(template_lines)
    pa.Table.from_pandas(out.table)


## --- the page's JavaScript ---------------------------------------------------

URLS = {'https://example.org/a': 'https://example.org/a', 'http://example.org/': 'http://example.org/',
        'javascript:alert(1)': None, 'data:text/html,x': None, '/relative': None, '': None, 'ftp://x.org/': None}


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_page_script_parses(template_lines, run, tmp_path):
    _, _, page = run(template_lines)
    script = tmp_path / 'page.js'
    script.write_text(re.findall(r'<script>(.*?)</script>', page, re.DOTALL)[-1], encoding='utf-8')
    checked = subprocess.run(['node', '--check', str(script)], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr


def test_points_list_their_lines(template_tables, run):
    tables = template_tables
    tables[1].loc[0, 'lines'] = 'North Route; Nowhere Route;'
    _, stats, page = run(tables, {**PARAMS, 'Table Roles': ['lines', 'points']})
    assert page_data(page)['points'][0]['lines'] == ['North Route', 'Nowhere Route']
    assert stats['Overall Stats']['# Point Links Not Found'] == 1


def test_page_has_no_play_button(template_lines, run):
    _, _, page = run(template_lines)
    assert 'id="play"' not in page


def test_page_has_snapshot_and_download_buttons(template_lines, run):
    _, _, page = run(template_lines)
    assert 'id="snapshot"' in page and 'id="download"' in page


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_safe_url_allows_only_http_and_https(template_lines, run):
    _, _, page = run(template_lines)
    js = re.search(r'(const esc = .*?\nconst safeLink = [^\n]*\n)', page, re.DOTALL).group(1)
    probe = js + 'const cases = %s;\nconsole.log(JSON.stringify(cases.map((u) => [safeUrl(u), safeLink(u, "t")])));' \
        % json.dumps(list(URLS))
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    for (url, expected), (safe, link) in zip(URLS.items(), got):
        assert safe == expected, url
        assert (link == '') if expected is None else (link.startswith('<a href="http') and 'rel="noopener"' in link), url


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_page_prints_times_at_their_precision(template_lines, run):
    _, _, page = run(template_lines)
    js = re.search(r'(const MONTHS = .*?\n}\n)', page, re.DOTALL).group(1)
    probe = js + 'console.log(JSON.stringify([["1999-01-01","year"],["1999-04-01","month"],["1999-04-02","day"],' \
                 '["1999-04-02T08:05:00","datetime"],["",""]].map(([t, p]) => when(t, p))));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    assert got == ['1999', 'Apr 1999', '2 Apr 1999', '2 Apr 1999 08:05 UTC', '']


@pytest.mark.skipif(shutil.which('node') is None, reason='node is not installed')
def test_width_key_stays_within_the_sizes(template_lines, run):
    _, _, page = run(template_lines)
    js = re.search(r'(function widthTicks\(.*?\n}\n)', page, re.DOTALL).group(1)
    probe = js + 'console.log(JSON.stringify([[25, 165, false], [0.56, 80000, true], [100, 110, false], [5, 5, true],' \
                 '[1005, 27408, false], [0, 0.3, false]]' \
                 '.map(([lo, hi, log]) => widthTicks(lo, hi, log))));'
    got = json.loads(subprocess.run(['node', '-e', probe], capture_output=True, text=True, check=True).stdout)
    assert got == [[50, 100, 150], [0.6, 200, 80000], [50, 100], [5], [10000, 20000], [0.1, 0.2, 0.3]]


def test_docstring_names_every_parameter_the_script_reads():
    text = (HERE / 'd3_orthographic_globe.py').read_text(encoding='utf-8')
    doc = text.split('"""')[1]
    read = set(re.findall(r"md(?:\.get\(|\[)'([^']+)'", text))
    assert read and all(('    %s :' % name) in doc or (', %s :' % name) in doc or ('%s, ' % name) in doc for name in read), \
        sorted(n for n in read if ('    %s :' % n) not in doc and (', %s :' % n) not in doc and ('%s, ' % n) not in doc)
