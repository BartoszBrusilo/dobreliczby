#!/usr/bin/env python3
"""Pobiera dane Eurostat o gospodarstwach domowych (PL i UE) do src/data/households.json.
Zbiory: ilc_lvph02 (skład), ilc_lvph03 (wielkość), ilc_lvph05 (dzieci), lfst_hhnhwhtc (liczby LFS)."""
import urllib.request, json, itertools, pathlib, datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / 'src' / 'data' / 'households.json'
def fetch(code, params):
    q = '&'.join(f'{k}={v}' for k, v in params)
    url = f'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{code}?format=JSON&lang=EN&{q}'
    req = urllib.request.Request(url, headers={'User-Agent': 'DobreLiczby/1.0'})
    d = json.load(urllib.request.urlopen(req, timeout=90))
    ids, sizes = d['id'], d['size']
    cats = [sorted(d['dimension'][i]['category']['index'], key=lambda k: d['dimension'][i]['category']['index'][k]) for i in ids]
    rows = []
    for combo in itertools.product(*[range(s) for s in sizes]):
        pos = 0
        for c, s in zip(combo, sizes): pos = pos * s + c
        if str(pos) in d['value']:
            rows.append({ids[i]: cats[i][combo[i]] for i in range(len(ids))} | {'value': d['value'][str(pos)]})
    return rows
years = [('time', y) for y in range(2010, 2031)]
geos = [('geo', 'PL'), ('geo', 'EU27_2020')]
EU = ['EU27_2020','AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','EL','HU','IE','IT','LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE']
all_geos = [('geo', g) for g in EU]
country_years = [('time', y) for y in (2010, 2015, 2020, 2023, 2024, 2025, 2026, 2027)]
data = {
    'updated': datetime.date.today().isoformat(),
    'source': 'Eurostat EU-SILC (ilc_lvph01, ilc_lvph02, ilc_lvph03, ilc_lvph05) i LFS (lfst_hhnhwhtc)',
    'composition': fetch('ilc_lvph02', geos + years),
    'size': fetch('ilc_lvph03', geos + years),
    'children': fetch('ilc_lvph05', geos + years),
    'counts': fetch('lfst_hhnhwhtc', [('geo', 'PL'), ('hhwkstat', 'TOTAL'), ('n_child', 'TOTAL')] + years),
    'countries_composition': fetch('ilc_lvph02', all_geos + country_years),
    'countries_size': fetch('ilc_lvph03', all_geos + country_years),
    'countries_avg': fetch('ilc_lvph01', all_geos + country_years),
    'countries_children': fetch('ilc_lvph05', all_geos + country_years),
    'population': fetch('ilc_lvps02', geos + years + [('rskpovth', 'TOTAL')]),
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(data, ensure_ascii=False))
print('Zapisano', OUT, len(json.dumps(data)) // 1024, 'KB',
      {k: len(v) for k, v in data.items() if isinstance(v, list)})
