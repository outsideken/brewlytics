"""Build this example's prep set from the saved snapshots in source/.

* ``reference-data.csv``: one row per tag deployment of the Movebank Data
  Repository package "MPIAB Argos white stork tracking (1991-2017)"
  (Berthold et al. 2022, https://doi.org/10.5441/001/1.k29d81dh, CC0), as
  downloaded: 214 deployments on 209 storks.
* ``positions_visible.csv.gz``: the package's Argos and GPS positions that
  Movebank does not flag as outliers, cut by ``cut_snapshot.py``.

It writes, into ``movebank_storks_1991_2017_prep/``:

* ``storks_1991_2017.geojson``: one LineString per stork per migration
  year (July to June), from wild storks only. Deployments with any
  manipulation (hormone treatment, rearing in a care centre, or a
  translocation experiment: the reference data's ``manipulation-type``)
  are left out. Each day is one position: the median of that day's fixes,
  from GPS when the day has any, else Argos. A year is kept when the stork
  flew at least ``MIN_KM`` in it, so it migrated.
* ``bottlenecks.geojson``: the places where storks cross into Africa
  (``BOTTLENECKS``). The prep links each stork-year to those within its
  Near Km, and its corridor rules give the flyway.

    python source/build_data.py
"""

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path(__file__).resolve().parent
PREP_SET = SOURCE.parent / 'movebank_storks_1991_2017_prep'
MIN_KM = 1000                # a year with less flown is not a migration
PART_YEAR_DAYS = 183         # tracked on fewer days than this: dashed, a part year
DECIMALS = 3                 # about 100 m, finer than an Argos fix
STUDY = 'https://doi.org/10.5441/001/1.k29d81dh'
SENSOR_ORDER = {'gps': 0, 'argos-doppler-shift': 1}       # the better sensor's fixes win a day

## Where storks cross into Africa, with Wikipedia's coordinates for each (lon, lat)
BOTTLENECKS = [
    ('Strait of Gibraltar', 'ESP', 'Spain and Morocco', (-5.5, 35.95), 'https://en.wikipedia.org/wiki/Strait_of_Gibraltar'),
    ('Bosporus', 'TUR', 'Türkiye', (29.07527778, 41.11944444), 'https://en.wikipedia.org/wiki/Bosporus'),
    ('Belen Pass', 'TUR', 'Türkiye', (36.232, 36.4795), 'https://en.wikipedia.org/wiki/Belen_Pass'),
    ('Hula Valley', 'ISR', 'Israel', (35.60916667, 33.10333333), 'https://en.wikipedia.org/wiki/Hula_Valley'),
    ('Eilat', 'ISR', 'Israel', (34.95166667, 29.55694444), 'https://en.wikipedia.org/wiki/Eilat'),
    ('Suez', 'EGY', 'Egypt', (32.55, 29.96666667), 'https://en.wikipedia.org/wiki/Suez'),
]

## Tagging sites as the reference data writes them -> as shown. Two names lost their
## umlauts in the data; "Polen" is German for Poland; "Sachsen-Anhalt" is a state, not a place.
SITE_FIXES = {
    'M??cka, Germany': 'Mücka, Germany',
    'M_ckern, Germany': 'Möckern, Germany',
    'Polen, Poland': 'Poland',
    'Israel, Israel': 'Israel',
    'Sachsen-Anhalt Germany': 'Saxony-Anhalt, Germany',
}
STAGES = {'nestling': 'a nestling', 'juv': 'a juvenile', 'juv (1st winter)': 'a juvenile', 'adult': 'an adult'}
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def day(iso):
    """``'2012-01-08 04:00:00'`` -> ``'8 Jan 2012'``."""
    y, m, d = iso[:10].split('-')
    return '%d %s %s' % (int(d), MONTHS[int(m) - 1], y)


def km(xy):
    """Great-circle km between each (lon, lat) row and the next."""
    a = np.radians(np.asarray(xy, dtype=float))
    lon1, lat1, lon2, lat2 = a[:-1, 0], a[:-1, 1], a[1:, 0], a[1:, 1]
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.minimum(h, 1.0)))


def site(raw):
    """``'Loburg, Germany (ringing station: Hiddensee)'`` -> ``'Loburg, Germany'``, fixed."""
    s = raw.split(' (ringing station')[0].strip()
    return SITE_FIXES.get(s, s)


def wild_deployments(path):
    """The deployments with no manipulation, keyed by (tag, animal)."""
    ref = pd.read_csv(path, dtype=str, keep_default_na=False)
    ref = ref[ref['manipulation-type'] == 'none'].copy()
    ref['site'] = ref['study-site'].map(site)
    return ref.set_index(['tag-id', 'animal-id'])


def daily(path, deployments):
    """One position per stork per day: the median of the day's fixes from its best sensor."""
    pos = pd.read_csv(path, dtype=str, keep_default_na=False)
    keys = pd.MultiIndex.from_arrays([pos['tag-local-identifier'], pos['individual-local-identifier']])
    pos = pos[keys.isin(deployments.index)].copy()
    pos['lon'] = pd.to_numeric(pos['location-long'])
    pos['lat'] = pd.to_numeric(pos['location-lat'])
    pos['day'] = pos['timestamp'].str[:10]
    pos['rank'] = pos['sensor-type'].map(SENSOR_ORDER)
    best = pos.groupby(['individual-local-identifier', 'day'])['rank'].transform('min')
    pos = pos[pos['rank'] == best]
    out = pos.groupby(['individual-local-identifier', 'day'], sort=True).agg(
        lon=('lon', 'median'), lat=('lat', 'median'), tag=('tag-local-identifier', 'first'),
        sensor=('sensor-type', 'first')).reset_index()
    month = out['day'].str[5:7].astype(int)
    out['season'] = out['day'].str[:4].astype(int) - (month < 7)          # July to June
    return out.rename(columns={'individual-local-identifier': 'animal'})


def names(deployments):
    """A display name per stork: its nickname when no other stork has it, else nickname and id, else 'Stork id'."""
    nick = deployments.reset_index().drop_duplicates('animal-id').set_index('animal-id')['animal-nickname']
    shared = nick[nick != ''].value_counts()
    return {a: ('Stork %s' % a if not n else n if shared[n] == 1 else '%s (%s)' % (n, a)) for a, n in nick.items()}


def notes(dep, days, sensors, season):
    """A stork-year's detail: where and as what it was tagged, days tracked, and whether it died that year."""
    stage = STAGES.get(dep['animal-life-stage'], '')
    tagged = 'tagged %s%s in %s' % (dep['deploy-on-date'][:4], ' as ' + stage if stage else '', dep['site'])
    death = dep['animal-death-comments'].replace('Animal died on ', '')
    died = 'died %s' % day(death) if death and int(death[:4]) - (int(death[5:7]) < 7) == season else ''
    return ' · '.join(x for x in [tagged, '%d days tracked (%s)' % (days, ', '.join(sensors)), died] if x)


def tracks_geojson(days, deployments):
    who = names(deployments)
    features = []
    for (animal, season), g in days.groupby(['animal', 'season'], sort=True):
        xy = g[['lon', 'lat']].round(DECIMALS).to_numpy()
        flown = km(xy).sum() if len(xy) > 1 else 0.0
        if flown < MIN_KM:
            continue
        main_tag = g['tag'].value_counts().sort_index().idxmax()           # the tag behind most of the year's days
        dep = deployments.loc[(main_tag, animal)]
        sensors = sorted({'GPS' if s == 'gps' else 'Argos' for s in g['sensor']})
        features.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': xy.tolist()},
                         'properties': {'Name': '%s, %d–%d' % (who[animal], season, season + 1), 'Animal': animal,
                                        'Season': str(season), 'Km': int(round(flown)),
                                        'PartYear': 'Y' if len(g) < PART_YEAR_DAYS else '',
                                        'Notes': notes(dep, len(g), sensors, season), 'URL': STUDY}})
    return {'type': 'FeatureCollection', 'features': features}


def bottlenecks_geojson():
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': list(xy)},
         'properties': {'name': name, 'ISO3': code, 'country': country, 'source': url}}
        for name, code, country, xy, url in BOTTLENECKS]}


def write(obj, path):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')


def main():
    deployments = wild_deployments(SOURCE / 'reference-data.csv')
    with gzip.open(SOURCE / 'positions_visible.csv.gz', 'rt', encoding='utf-8') as f:
        days = daily(f, deployments)
    tracks = tracks_geojson(days, deployments)
    write(tracks, PREP_SET / 'storks_1991_2017.geojson')
    write(bottlenecks_geojson(), PREP_SET / 'bottlenecks.geojson')
    print('%d stork-years from %d storks' % (len(tracks['features']),
                                             len({t['properties']['Animal'] for t in tracks['features']})))


if __name__ == '__main__':
    main()
