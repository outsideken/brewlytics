"""Build this example's prep set from the saved snapshots in source/.

* ``ibtracs_2025.csv.gz``: every row of IBTrACS v04r01 (NOAA NCEI) for
  season 2025, cut from ``ibtracs.last3years.list.v04r01.csv`` with all its
  columns, both header rows included. One row per storm position, mostly
  every 3 hours. Southern Hemisphere seasons are named for the year they
  end, so season 2025 runs from September 2024 to December 2025.
* ``ne_10m_populated_places_simple.geojson.gz``: Natural Earth's 1:10m
  populated places (public domain), 7,342 of them.

It writes, into ``ibtracs_2025_prep/``:

* ``ibtracs_tracks_2025.geojson``: one LineString per storm, its positions
  in time order. Spur rows (``TRACK_TYPE`` ending ``_spur``) are left out:
  they are alternative positions, not the storm's track. A named storm
  that IBTrACS splits into two records in one basin, the second starting within
  ``JOIN_HOURS`` of the first ending (a hand-over between agencies), is
  joined into one track. Longitudes are written from -180 to 180.
* ``ne_places.geojson``: the places within ``NEAR_KM`` of a 2025 position,
  so the globe shows only places the season reached, trimmed to the fields
  the prep reads, with Natural Earth's country codes and names brought into line with the
  cables example: ISO 3166-1 alpha-3 codes (``CODES``) and current common
  English names (``NAMES``).

The prep (``prep_lines.py``, unchanged) then links each storm to the places
it passed near and gives it a kind from their regions.

    python source/build_data.py
"""

import gzip
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path(__file__).resolve().parent
PREP_SET = SOURCE.parent / 'ibtracs_2025_prep'
SEASON = '2025'
HURRICANE_KT = 64            # 1-minute sustained wind at which a storm is a hurricane, typhoon or severe cyclone
JOIN_HOURS = 12              # a same-named record starting this soon after another ends continues it
NEAR_KM = 100                # the prep set's Near Km: places farther than this from every position are left out

BASINS = {'NA': 'North Atlantic', 'EP': 'Eastern Pacific', 'WP': 'Western Pacific', 'NI': 'North Indian',
          'SI': 'South Indian', 'SP': 'South Pacific', 'SA': 'South Atlantic'}
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
STORM_PAGE = 'https://ncics.org/ibtracs/index.php?name=v04r01-%s'

## Natural Earth's adm0_a3 codes that are not ISO 3166-1 alpha-3. Kosovo has no ISO code;
## XKX is the code the EU and others use. Somaliland is Somalia, as in ISO 3166.
CODES = {'ALD': 'ALA', 'PSX': 'PSE', 'SAH': 'ESH', 'SOL': 'SOM', 'KOS': 'XKX'}
## Natural Earth's adm0name -> the current common English name, in full
NAMES = {'United States of America': 'United States', 'The Bahamas': 'Bahamas', 'Turkey': 'Türkiye',
         'Ivory Coast': "Côte d'Ivoire", 'Cape Verde': 'Cabo Verde', 'Curacao': 'Curaçao',
         'Hong Kong S.A.R.': 'Hong Kong', 'Macau S.A.R': 'Macau', 'East Timor': 'Timor-Leste',
         'eSwatini': 'Eswatini', 'Guinea Bissau': 'Guinea-Bissau', 'Aland': 'Åland Islands',
         'Congo (Kinshasa)': 'Democratic Republic of the Congo', 'Congo (Brazzaville)': 'Republic of the Congo',
         'Federated States of Micronesia': 'Micronesia', 'Somaliland': 'Somalia'}


def day(iso):
    """``'2025-10-21 06:00:00'`` -> ``'21 Oct 2025'``."""
    y, m, d = iso[:10].split('-')
    return '%d %s %s' % (int(d), MONTHS[int(m) - 1], y)


def km(a, b):
    """Great-circle distance in km between two (lon, lat) points."""
    (lon1, lat1), (lon2, lat2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


def read_fixes(path):
    """The season's positions, spurs left out, in time order per storm."""
    df = pd.read_csv(path, skiprows=[1], dtype=str, keep_default_na=False)
    df = df[(df['SEASON'] == SEASON) & ~df['TRACK_TYPE'].str.endswith('_spur')].copy()
    for c in ['LAT', 'LON', 'USA_WIND', 'USA_SSHS']:
        df[c] = pd.to_numeric(df[c].str.strip(), errors='coerce')
    return df.sort_values(['SID', 'ISO_TIME'], kind='stable')


def records(fixes):
    """The SIDs of each storm, in time order: same-named records in one basin that continue each other are one storm."""
    spans = fixes.groupby('SID').agg(name=('NAME', 'first'), basin=('BASIN', 'first'),
                                     start=('ISO_TIME', 'min'), end=('ISO_TIME', 'max'))
    storms = []
    for sid, r in spans.sort_values('start', kind='stable').iterrows():
        prev = next((s for s in storms if (s['name'], s['basin']) == (r['name'], r['basin'])
                     and r['name'] not in ('UNNAMED', 'NOT_NAMED')
                     and 0 <= (pd.Timestamp(r['start']) - pd.Timestamp(s['end'])).total_seconds() <= JOIN_HOURS * 3600), None)
        if prev:
            prev['sids'].append(sid)
            prev['end'] = r['end']
        else:
            storms.append({'name': r['name'], 'basin': r['basin'], 'end': r['end'], 'sids': [sid]})
    return sorted((s['sids'] for s in storms), key=lambda sids: sids[0])


def storm(sids, fixes):
    """One storm's track and properties, from its records."""
    fixes = fixes[fixes['SID'].isin(sids)].sort_values('ISO_TIME', kind='stable')
    coords = []
    for lon, lat in zip(fixes['LON'], fixes['LAT']):
        lon = round((lon + 180) % 360 - 180, 2)
        if not coords or coords[-1] != [lon, lat]:
            coords.append([lon, lat])
    peak = fixes['USA_WIND'].max()
    category = fixes['USA_SSHS'].max()
    name = fixes['NAME'].iloc[0].strip()
    basin = BASINS.get(fixes['BASIN'].iloc[0], fixes['BASIN'].iloc[0])
    start, end = fixes['ISO_TIME'].iloc[0], fixes['ISO_TIME'].iloc[-1]
    return {
        'sids': sids,
        'name': '' if name in ('', 'UNNAMED', 'NOT_NAMED') else name.title(),
        'basin': basin,
        'start': start,
        'peak_kt': None if pd.isna(peak) else int(peak),
        'category': None if pd.isna(category) or category < 1 else int(category),
        'provisional': fixes['TRACK_TYPE'].str.contains('PROVISIONAL').any(),
        'length_km': round(sum(km(a, b) for a, b in zip(coords, coords[1:]))),
        'dates': '%s – %s' % (day(start), day(end)),
        'coords': coords,
    }


def labels(storms):
    """A unique label per storm: its name; the basin when two share a name; basin and date when unnamed."""
    named = pd.Series([s['name'] for s in storms])
    out = []
    for s in storms:
        if not s['name']:
            out.append('Unnamed, %s, %s' % (s['basin'], day(s['start'])))
        elif (named == s['name']).sum() > 1:
            out.append('%s (%s)' % (s['name'], s['basin']))
        else:
            out.append(s['name'])
    assert len(set(out)) == len(out), 'storm labels must be unique'
    return out


def notes(s):
    """The popup's detail: basin, dates, peak, and whether the track is still provisional."""
    peak = ('peak %d kt' % s['peak_kt'] if s['peak_kt'] is not None else 'peak wind not given (1-minute)') + \
        (', Category %d' % s['category'] if s['category'] else '')
    return ' · '.join(x for x in ['formed in the %s' % s['basin'], s['dates'], peak,
                                  'provisional track' if s['provisional'] else '',
                                  'joined from %d IBTrACS records' % len(s['sids']) if len(s['sids']) > 1 else ''] if x)


def tracks_geojson(fixes):
    storms = [storm(sids, fixes) for sids in records(fixes)]
    features = []
    for s, label in zip(storms, labels(storms)):
        features.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': s['coords']},
                         'properties': {'Name': label, 'SID': '; '.join(s['sids']), 'PeakWindKt': s['peak_kt'],
                                        'LengthKm': s['length_km'],
                                        'BelowHurricane': 'Y' if s['peak_kt'] is not None and s['peak_kt'] < HURRICANE_KT else '',
                                        'Notes': notes(s), 'URL': STORM_PAGE % s['sids'][0]}})
    return {'type': 'FeatureCollection', 'features': features}


def places_geojson(path, tracks):
    """The places within NEAR_KM of a track position."""
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        places = json.load(f)
    pos = np.radians([c for t in tracks['features'] for c in t['geometry']['coordinates']])

    def near(lon_lat):
        lon, lat = np.radians(lon_lat[:2])
        h = np.sin((pos[:, 1] - lat) / 2) ** 2 + np.cos(lat) * np.cos(pos[:, 1]) * np.sin((pos[:, 0] - lon) / 2) ** 2
        return (2 * 6371.0 * np.arcsin(np.sqrt(np.minimum(1.0, h)))).min() <= NEAR_KM
    places['features'] = [p for p in places['features'] if near(p['geometry']['coordinates'])]
    def props(p):
        return {'name': p['name'], 'ISO3': CODES.get(p['adm0_a3'], p['adm0_a3']),
                'country': NAMES.get(p['adm0name'], p['adm0name']), 'pop_max': p['pop_max']}
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': p['geometry'], 'properties': props(p['properties'])}
        for p in places['features']]}


def write(obj, path):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')


def main():
    tracks = tracks_geojson(read_fixes(SOURCE / 'ibtracs_2025.csv.gz'))
    write(tracks, PREP_SET / 'ibtracs_tracks_2025.geojson')
    places = places_geojson(SOURCE / 'ne_10m_populated_places_simple.geojson.gz', tracks)
    write(places, PREP_SET / 'ne_places.geojson')
    print('%d storms, %d places' % (len(tracks['features']), len(places['features'])))


if __name__ == '__main__':
    main()
