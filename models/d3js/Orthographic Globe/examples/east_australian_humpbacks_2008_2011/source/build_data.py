"""Build this example's prep set from the saved snapshots in source/.

* ``reference-data.csv``: one row per tag deployment of the Movebank Data
  Repository package "Australia's east coast humpback whales"
  (Andrews-Goff et al. 2023, https://doi.org/10.5441/001/1.294, CC0), as
  downloaded: 50 whales.
* ``positions_modelled.csv.gz``: the package's state-space model
  positions, cut by ``cut_snapshot.py``.

The workflow's ``positions_to_lines.py`` turns the positions into one line
per whale, with the settings in ``positions_to_lines.json``. This script
adds what only this study knows: the tagging group each whale belongs to
(its ``kind``), and a note on when it was tagged and what it was.

It writes, into ``movebank_humpbacks_2008_2011_prep/``:

* ``humpbacks_2008_2011.csv``: the lines, with WKT;
* ``tagging_areas.geojson``: the four places the whales were tagged, each
  at the mean of its deployments' coordinates, named with the number of
  whales tagged there and when.

    python source/build_data.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

SOURCE = Path(__file__).resolve().parent
WORKFLOW = SOURCE.parents[2]
sys.path.insert(0, str(WORKFLOW))
import positions_to_lines  # noqa: E402

PREP_SET = SOURCE.parent / 'movebank_humpbacks_2008_2011_prep'
PAPER = 'https://doi.org/10.3897/BDJ.11.e114729'

## The four tagging groups, as the paper names them (Study area description).
## Each: kind, the tagging area's name, its country code and name, and the
## (year, months) its deployments fall in.
GROUPS = [
    ('Eden 2008, migrating south', 'Off Eden, NSW', 'AUS', 'Australia', (2008, range(10, 12))),
    ('Evans Head 2009, migrating north', 'Off Evans Head, NSW', 'AUS', 'Australia', (2009, range(6, 8))),
    ('East Antarctica 2010, feeding', 'East Antarctica', 'ATA', 'Antarctica', (2010, range(2, 4))),
    ('Sunshine Coast 2010, migrating south', 'Off the Sunshine Coast, Qld', 'AUS', 'Australia', (2010, range(10, 11))),
]
SEX = {'m': 'male', 'f': 'female', 'u': 'sex unknown'}
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LINE_FILE_COLUMNS = ['label', 'wkt', 'size', 'time', 'kind', 'dashed', 'notes', 'source']


def day(iso):
    """``'2008-10-24'`` -> ``'24 Oct 2008'``."""
    y, m, d = iso[:10].split('-')
    return '%d %s %s' % (int(d), MONTHS[int(m) - 1], y)


def month_span(dates):
    """ISO dates in one year -> ``'Jun 2009'`` or ``'Feb–Mar 2010'``."""
    months = sorted({d[:7] for d in dates})
    first, last = (MONTHS[int(m[5:7]) - 1] for m in (months[0], months[-1]))
    return '%s %s' % (first if first == last else '%s–%s' % (first, last), months[0][:4])


def group_of(deploy_on):
    """The GROUPS entry a deployment date falls in."""
    year, month = int(deploy_on[:4]), int(deploy_on[5:7])
    found = [g for g in GROUPS if g[4][0] == year and month in g[4][1]]
    if len(found) != 1:
        raise ValueError('deployed %s: in %d tagging groups' % (deploy_on, len(found)))
    return found[0]


def deployments(path):
    """The reference data, one row per whale, with its group."""
    ref = pd.read_csv(path, dtype=str, keep_default_na=False).set_index('animal-id')
    ref['group'] = [group_of(d) for d in ref['deploy-on-date']]
    return ref


def notes(dep, line):
    """A whale's detail: when it was tagged, what it was, and the days its track covers (its kind says where)."""
    what = '%s, %s' % (dep['animal-life-stage'], SEX[dep['animal-sex']])
    tracked = 'tracked %s to %s (%s days)' % (day(line['start']), day(line['end']), line['days'])
    return ' · '.join(['tagged %s' % day(dep['deploy-on-date']), what, tracked])


def whale_lines(positions, ref, config):
    """The lines table for the prep set."""
    lines, stats = positions_to_lines.lines(positions, config)
    deps = [ref.loc[t] for t in lines['track']]
    lines['label'] = ['Humpback %s' % t for t in lines['track']]
    lines['kind'] = [d['group'][0] for d in deps]
    lines['notes'] = [notes(d, line) for d, line in zip(deps, lines.to_dict('records'))]
    return lines[LINE_FILE_COLUMNS], stats


def tagging_areas(ref):
    """One point per tagging group, at the mean of its deployments' coordinates."""
    features = []
    for g in GROUPS:
        deps = ref[[grp[0] == g[0] for grp in ref['group']]]
        lon = round(pd.to_numeric(deps['deploy-on-longitude']).mean(), 2)
        lat = round(pd.to_numeric(deps['deploy-on-latitude']).mean(), 2)
        name = '%s: %d whales tagged, %s' % (g[1], len(deps), month_span(deps['deploy-on-date']))
        features.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [lon, lat]},
                         'properties': {'name': name, 'ISO3': g[2], 'country': g[3], 'source': PAPER}})
    return {'type': 'FeatureCollection', 'features': features}


def main():
    ref = deployments(SOURCE / 'reference-data.csv')
    positions = pd.read_csv(SOURCE / 'positions_modelled.csv.gz', dtype=str, keep_default_na=False)
    config = positions_to_lines.read_config((SOURCE / 'positions_to_lines.json').read_text(encoding='utf-8'))
    lines, stats = whale_lines(positions, ref, config)
    lines.to_csv(PREP_SET / 'humpbacks_2008_2011.csv', index=False)
    (PREP_SET / 'tagging_areas.geojson').write_text(
        json.dumps(tagging_areas(ref), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
