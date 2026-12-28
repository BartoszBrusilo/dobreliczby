#!/usr/bin/env python3
"""Pobiera z API GUS BDL: PKB województw oraz 100 największych miast
z liczbą kobiet i mężczyzn w wieku 16-45 lat.

Wynik: gus.json obok data.json (sekcje economy/society dokleja update_data.py
albo ten skrypt przy --merge). Anonimowy limit API to ok. 100 zapytań/15 min,
dlatego odpowiedzi są cache'owane w data/bdl_cache, a przy HTTP 429 skrypt
czeka i ponawia. Wyższy limit: darmowy klucz API GUS w zmiennej GUS_API_KEY.
"""
import json, os, pathlib, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data' / 'bdl_cache'
CACHE.mkdir(parents=True, exist_ok=True)
BASE = 'https://bdl.stat.gov.pl/api/v1'

def get(path, params):
    key = (path + '?' + urllib.parse.urlencode(params, doseq=True)).replace('/', '_')
    cached = CACHE / (key[:180] + '.json')
    if cached.exists():
        return json.loads(cached.read_text())
    url = f'{BASE}/{path}?' + urllib.parse.urlencode(params, doseq=True)
    headers = {'User-Agent': 'DobreLiczby/1.0'}
    if os.environ.get('GUS_API_KEY'):
        headers['X-ClientId'] = os.environ['GUS_API_KEY']
    for attempt in range(5):  # 5 prób co 60 s; dłuższe czekanie przy wspólnym IP runnera nie pomaga
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            cached.write_text(json.dumps(data, ensure_ascii=False))
            time.sleep(0.4)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 60
                print(f'  limit API GUS (429), czekam {wait}s…', flush=True)
                time.sleep(wait)
                continue
            raise
    raise RuntimeError('API GUS: przekroczono limit zapytań')

def all_pages(path, params):
    out, page = [], 0
    while True:
        d = get(path, {**params, 'format': 'json', 'page-size': 100, 'page': page})
        out += d['results']
        if len(out) >= d['totalRecords']:
            return out
        page += 1

def latest(values):
    vals = [v for v in values if v.get('val') is not None]
    return vals[-1] if vals else None

def fetch_pkb():
    """PKB ogółem (mln zł), per capita (zł) i Polska=100 dla 16 województw."""
    series = {}
    for var, field in [(458271, 'total'), (458421, 'perCapita'), (458422, 'index')]:
        for r in all_pages(f'data/by-variable/{var}', {'unit-level': 2}):
            v = latest(r['values'])
            if v:
                series.setdefault(r['name'].title(), {'name': r['name'].title()})
                series[r['name'].title()][field] = v['val']
                series[r['name'].title()]['year'] = int(v['year'])
    return sorted(series.values(), key=lambda x: -x.get('perCapita', 0))

def age_variable_ids():
    """ID zmiennych: pojedyncze roczniki 16-29 (P1341) + grupy 30-49 (P2137)."""
    ids = {'kobiety': [], 'mężczyźni': []}
    for r in all_pages('variables', {'subject-id': 'P1341'}):
        if r.get('n1') in ids and r.get('n2', '').isdigit() and 16 <= int(r['n2']) <= 29:
            ids[r['n1']].append((int(r['n2']), r['id'], 1.0))
    for r in all_pages('variables', {'subject-id': 'P2137'}):
        if r.get('n2') in ids and r.get('n1') in ('30-34', '35-39', '40-44', '45-49'):
            # wiek 45 szacowany jako 1/5 grupy 45-49 (brak pojedynczych roczników >29)
            weight = 0.2 if r['n1'] == '45-49' else 1.0
            ids[r['n2']].append((int(r['n1'][:2]), r['id'], weight))
    return ids

def fetch_cities(year=2025, limit=200):
    units = all_pages('units', {'level': 6})
    pop = {}
    for r in all_pages('data/by-variable/72305', {'unit-level': 6, 'year': year}):
        if r['values']:
            pop[r['id']] = r['values'][0]['val']
    cities = [u for u in units if u['kind'] in ('1', '4') and u['id'] in pop]
    cities.sort(key=lambda u: -pop[u['id']])
    cities = cities[:limit]
    age_ids = age_variable_ids()
    var_ids = [vid for sex in age_ids.values() for _, vid, _ in sex]
    out = []
    for i, u in enumerate(cities):
        d = get(f"data/by-unit/{u['id']}",
                {'format': 'json', 'year': year, 'var-id': var_ids, 'page-size': 100})
        values = {r['id']: (r['values'][0]['val'] if r['values'] else 0)
                  for r in d['results']}
        sums = {}
        for sex, lst in age_ids.items():
            sums[sex] = round(sum(values.get(vid, 0) * w for _, vid, w in lst))
        name = u['name'].replace(' - miasto', '').replace('M.st.Warszawa od 2002', 'Warszawa') \
                        .replace('Wałbrzych od 2013', 'Wałbrzych')
        out.append({'name': name, 'unitId': u['id'], 'population': pop[u['id']],
                    'women1645': sums['kobiety'], 'men1645': sums['mężczyźni'],
                    'diff': sums['kobiety'] - sums['mężczyźni'], 'year': year})
        print(f"  {i + 1}/{limit} {name}: ludność {pop[u['id']]}, "
              f"K16-45 {sums['kobiety']}, M16-45 {sums['mężczyźni']}, różnica {out[-1]['diff']:+}", flush=True)
    return out

def main():
    print('PKB województw (GUS BDL)…')
    economy = fetch_pkb()
    print(f'  {len(economy)} województw, rok {economy[0]["year"] if economy else "?"}')
    print('Miasta (GUS BDL)…')
    society = fetch_cities()
    result = {'economy': economy, 'society': society}
    (ROOT / 'gus.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
    print(f"Zapisano gus.json: {len(economy)} województw, {len(society)} miast")

if __name__ == '__main__':
    main()
