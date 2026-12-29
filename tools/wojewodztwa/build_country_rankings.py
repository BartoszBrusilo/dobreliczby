#!/usr/bin/env python3
"""„Gdyby województwo było państwem” — dopisuje do src/data/wojewodztwa.json
pole asCountry: miejsce województwa w rankingach krajów świata pod względem
powierzchni, całkowitego PKB (PPP) i ludności, z sąsiadami w rankingu
(2 kraje powyżej, województwo, 2 poniżej).

Uruchamiać PO tools/wojewodztwa/build_cards_data.py (potrzebuje population2025
i gdpPpp). Wpięty w cotygodniowy workflow po build_cards_data.py.

Źródła:
- Kraje: Bank Światowy API — powierzchnia lądowa AG.LND.TOTL.K2 (2024),
  ludność SP.POP.TOTL (najnowszy rok 2024–2025), PKB całkowite PPP
  NY.GDP.MKTP.PP.KD (stałe dolary międzynarodowe 2021, najnowszy rok
  2023–2025). Tylko gospodarki nieagregowane (region != Aggregates),
  czyli kraje i terytoria; polskie nazwy z src/data/pkb.json.
- Powierzchnia województw: GUS, powierzchnia ogólna (od 2023 r. z morskimi
  wodami wewnętrznymi — stąd pomorskie 19 547 km²), snapshot poniżej;
  zmienia się rzadko, przegląd raz w roku.
- PKB województwa (szacunek): PKB per capita PPP 2024 (gdpPpp, stałe dolary
  2021) × ludność 2025.
- Ludność województwa: GUS 2025 (population2025).
"""
import json, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]

# Powierzchnia ogólna województw, km² (GUS; snapshot 2026-12-29)
AREA_KM2 = {
    'dolnoslaskie': 19947.02, 'kujawsko-pomorskie': 17971.36,
    'lubelskie': 25122.38, 'lubuskie': 13987.59, 'lodzkie': 18219.06,
    'malopolskie': 15183.63, 'mazowieckie': 35558.58, 'opolskie': 9411.62,
    'podkarpackie': 17845.44, 'podlaskie': 20186.80, 'pomorskie': 19546.84,
    'slaskie': 12334.01, 'swietokrzyskie': 11708.92,
    'warminsko-mazurskie': 24173.72, 'wielkopolskie': 29826.66,
    'zachodniopomorskie': 22913.66,
}

INDICATORS = {
    'area': ('AG.LND.TOTL.K2', '2024:2024'),
    'population': ('SP.POP.TOTL', '2024:2025'),
    'gdp': ('NY.GDP.MKTP.PP.KD', '2023:2025'),
}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'DobreLiczby/1.0'})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def fetch_countries():
    meta = get('https://api.worldbank.org/v2/country?format=json&per_page=400')[1]
    valid = {c['id'] for c in meta if c['region']['id'] != 'NA'}
    names_pl = {c['code']: c['name'] for c in
                json.loads((ROOT / 'src/data/pkb.json').read_text())['countries']}
    out = {}
    for key, (ind, years) in INDICATORS.items():
        rows = get(f'https://api.worldbank.org/v2/country/all/indicator/{ind}'
                   f'?format=json&per_page=20000&date={years}')[1] or []
        best = {}
        for r in rows:
            code = r['countryiso3code']
            if code not in valid or r['value'] is None:
                continue
            if code not in best or int(r['date']) > best[code][1]:
                best[code] = (r['value'], int(r['date']),
                              names_pl.get(code, r['country']['value']))
        out[key] = sorted(
            ({'code': c, 'name': n, 'value': v, 'year': y}
             for c, (v, y, n) in best.items()),
            key=lambda x: -x['value'])
        print(key, ind, len(out[key]), 'krajów/terytoriów')
    return out


def ranking(countries, value, self_name):
    """Miejsce wartości w rankingu malejącym + sąsiedzi (2 powyżej, 2 poniżej)."""
    above = [c for c in countries if c['value'] > value]
    below = [c for c in countries if c['value'] <= value]
    rank = len(above) + 1
    rows = []
    for i, c in enumerate(above[-2:], start=rank - len(above[-2:])):
        rows.append({'rank': i, 'name': c['name'], 'value': c['value'],
                     'year': c['year'], 'self': False})
    rows.append({'rank': rank, 'name': self_name, 'value': value,
                 'year': None, 'self': True})
    for i, c in enumerate(below[:2], start=rank + 1):
        rows.append({'rank': i, 'name': c['name'], 'value': c['value'],
                     'year': c['year'], 'self': False})
    return {'value': value, 'rank': rank, 'total': len(countries) + 1, 'rows': rows}


def main():
    data = json.loads((ROOT / 'src/data/wojewodztwa.json').read_text())
    countries = fetch_countries()
    for v in data['voivodeships']:
        area = AREA_KM2[v['slug']]
        gdp_bln = round(v['gdpPpp'] * v['population2025'] / 1e9, 1)
        # wartości krajów PKB przeliczamy na mld dol. dla czytelności tabeli
        gdp_countries = [dict(c, value=round(c['value'] / 1e9, 1))
                         for c in countries['gdp']]
        v['areaKm2'] = area
        v['asCountry'] = {
            'area': ranking(countries['area'], round(area), v['name']),
            'gdp': ranking(gdp_countries, gdp_bln, v['name']),
            'population': ranking(countries['population'],
                                  v['population2025'], v['name']),
        }
        a, g, p = (v['asCountry'][k] for k in ('area', 'gdp', 'population'))
        print(f"{v['name']}: powierzchnia {a['rank']}/{a['total']}, "
              f"PKB {g['rank']}/{g['total']} ({gdp_bln} mld), "
              f"ludność {p['rank']}/{p['total']}")
    src = ('Ranking „gdyby województwo było państwem”: kraje i terytoria — '
           'Bank Światowy (powierzchnia lądowa 2024, ludność 2024–2025, PKB '
           'całkowite PPP w stałych dolarach międzynarodowych 2021, '
           '2023–2025); powierzchnia województwa — GUS, powierzchnia ogólna '
           '(od 2023 r. z morskimi wodami wewnętrznymi); PKB województwa — '
           'szacunek: PKB per capita PPP 2024 × ludność 2025; ludność '
           'województwa — GUS 2025')
    if src not in data['sources']:
        data['sources'].append(src)
    (ROOT / 'src/data/wojewodztwa.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=1))
    print('Zapisano src/data/wojewodztwa.json')


if __name__ == '__main__':
    main()
