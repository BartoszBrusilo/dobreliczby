#!/usr/bin/env python3
"""Karty województw: dopisuje do src/data/wojewodztwa.json dane kart
(ludność 2015–2025, prognoza GUS do 2060, bezrobocie, lista powiatów, rankingi).

Uruchamiać PO tools/wojewodztwa/build_data.py (bliźniaki, PKB, HDI, mapPath).
Wyjątek ręczny raz w roku: HDI/długość życia w build_data.py (Global Data Lab).

Źródła:
- Ludność województw 2015–2025 i stopa bezrobocia 2025: GUS BDL API,
  zmienne 72305 i 60270, unit-level=2 (województwa). Odpowiedzi cache'owane
  w tools/wojewodztwa/bdl_cache.json; przy limicie API (429) fallback:
  ludność = suma powiatów z tools/powiaty/wskazniki_powiatow.json (tylko
  końce 2015 i 2025), bezrobocie = średnia ważona ludnością powiatów
  (przybliżenie — mianownik oficjalnej stopy to ludność aktywna zawodowo).
  Metoda zapisana w polach populationMethod / unemploymentMethod.
- Prognoza: GUS „Prognoza ludności na lata 2023–2060”, scenariusz główny,
  tools/powiaty/prognoza/5-tabela_zbiorcza.xlsx (jeden arkusz „Główny
  scenariusz”, poziom powiatów; województwa = suma powiatów po prefiksie
  TERYT, po płci i wieku). Stan 31 XII; 2025 w prognozie to prognoza z 2023 r.
- Lista powiatów: src/data/lokalne-powiaty.json (slugi kart /powiat/<slug>/).
"""
import json, pathlib, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = pathlib.Path(__file__).resolve().parent / 'bdl_cache.json'
XLSX = ROOT / 'tools/powiaty/prognoza/5-tabela_zbiorcza.xlsx'

TERYT2SLUG = {
    '02': 'dolnoslaskie', '04': 'kujawsko-pomorskie', '06': 'lubelskie',
    '08': 'lubuskie', '10': 'lodzkie', '12': 'malopolskie', '14': 'mazowieckie',
    '16': 'opolskie', '18': 'podkarpackie', '20': 'podlaskie', '22': 'pomorskie',
    '24': 'slaskie', '26': 'swietokrzyskie', '28': 'warminsko-mazurskie',
    '30': 'wielkopolskie', '32': 'zachodniopomorskie',
}
PROG_YEARS = [2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060]


def bdl(var, level, years, cache):
    """Jedno zapytanie BDL z cache; None przy 429/błędzie (fallback w main)."""
    key = f'{var}_{level}_{years[0]}_{years[-1]}'
    if key in cache:
        return cache[key]
    params = [('unit-level', level), ('page-size', 100), ('format', 'json')]
    params += [('year', y) for y in years]
    url = f'https://bdl.stat.gov.pl/api/v1/data/by-variable/{var}?' + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'DobreLiczby/1.0'})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            cache[key] = data['results']
            CACHE.write_text(json.dumps(cache, ensure_ascii=False))
            return data['results']
        except urllib.error.HTTPError as e:
            print(f'  BDL {var} poziom {level}: HTTP {e.code} (próba {attempt + 1}/3)')
            if e.code != 429:
                return None
            time.sleep(30)
        except Exception as e:
            print(f'  BDL {var} poziom {level}: {e}')
            return None
    return None


def prognoza_wojewodztw():
    """Suma tabeli zbiorczej GUS po prefiksie TERYT (województwo), płci i wieku."""
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb['Główny scenariusz']
    sums = {slug: {y: 0 for y in PROG_YEARS + [2022]} for slug in TERYT2SLUG.values()}
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    col = {y: header.index(f'Ludność_{y}') for y in PROG_YEARS + [2022]}  # 2022 = dane empiryczne GUS
    n = 0
    for row in rows:
        slug = TERYT2SLUG.get(str(row[0])[:2])
        if not slug:
            continue
        for y in PROG_YEARS + [2022]:
            sums[slug][y] += row[col[y]] or 0
        n += 1
    wb.close()
    print(f'Prognoza: zsumowano {n} wierszy (powiat × płeć × wiek)')
    return sums


def main():
    data = json.loads((ROOT / 'src/data/wojewodztwa.json').read_text())
    lokalne = json.loads((ROOT / 'src/data/lokalne-powiaty.json').read_text())
    wskazniki = json.loads((ROOT / 'tools/powiaty/wskazniki_powiatow.json').read_text())['powiaty']
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}

    print('BDL 72305 (ludność województw 2015–2025)…')
    pop_bdl = bdl(72305, 2, list(range(2015, 2026)), cache)
    print('BDL 60270 (bezrobocie województw 2025)…')
    bez_bdl = bdl(60270, 2, [2025], cache)
    bez_pl_bdl = bdl(60270, 0, [2025], cache) if bez_bdl else None

    series_bdl, bez_bdl_map = {}, {}
    if pop_bdl:
        for r in pop_bdl:
            series_bdl[r['name'].title()] = sorted(
                [int(v['year']), v['val']] for v in r['values'] if v['val'] is not None)
    if bez_bdl:
        for r in bez_bdl:
            vals = [v['val'] for v in r['values'] if v['val'] is not None]
            if vals:
                bez_bdl_map[r['name'].title()] = vals[-1]

    prog = prognoza_wojewodztw()

    # sumy powiatów (fallback / kontrola) i średnia ważona bezrobocia
    pow_by_woj = {}
    for p in wskazniki:
        pow_by_woj.setdefault(p['wojewodztwo'], []).append(p)

    for v in data['voivodeships']:
        low = v['name'].lower()
        ps = pow_by_woj[low]
        sum15 = sum(p['ludnosc_2015'] for p in ps)
        sum25 = sum(p['ludnosc_2025'] for p in ps)
        if v['name'] in series_bdl and len(series_bdl[v['name']]) == 11:
            v['populationSeries'] = series_bdl[v['name']]
            v['populationMethod'] = 'GUS BDL, zmienna 72305, poziom województw (unit-level=2), stan 31 XII'
        else:
            v['populationSeries'] = [[2015, sum15], [2022, prog[v['slug']][2022]], [2025, sum25]]
            v['populationMethod'] = ('suma powiatów: 2015 i 2025 z GUS BDL 72305 '
                                     '(tools/powiaty/wskazniki_powiatow.json), 2022 empiryczne z tabeli '
                                     'zbiorczej prognozy GUS; pełna seria roczna niedostępna przy limicie API BDL')
        v['population2015'] = v['populationSeries'][0][1]
        v['population2025'] = v['populationSeries'][-1][1]
        v['populationChange'] = v['population2025'] - v['population2015']
        v['populationChangePct'] = round((v['population2025'] / v['population2015'] - 1) * 100, 2)
        if v['name'] in bez_bdl_map:
            v['unemployment'] = bez_bdl_map[v['name']]
            v['unemploymentMethod'] = 'GUS BDL, zmienna 60270, poziom województw, 2025'
        else:
            v['unemployment'] = round(
                sum(p['bezrobocie'] * p['ludnosc_2025'] for p in ps) / sum25, 1)
            v['unemploymentMethod'] = ('średnia ważona ludnością stóp powiatowych (GUS BDL 60270, 2025) — '
                                       'przybliżenie, oficjalna stopa liczona jest od ludności aktywnej zawodowo')
        v['unemploymentYear'] = 2025
        pr = prog[v['slug']]
        v['forecastGus'] = [[y, pr[y]] for y in PROG_YEARS]
        v['forecast2050'] = pr[2050]
        v['forecast2060'] = pr[2060]
        v['forecast2050Pct'] = round((pr[2050] / pr[2025] - 1) * 100, 1)
        v['forecast2060Pct'] = round((pr[2060] / pr[2025] - 1) * 100, 1)
        powiaty = sorted((p for p in lokalne if p['wojewodztwo'] == low),
                         key=lambda p: -p['ludnosc2025'])
        v['powiaty'] = [{'nazwa': p['nazwa'], 'slug': p['slug'],
                         'ludnosc2025': p['ludnosc2025'], 'zmianaPct': p['zmianaPct'],
                         'udzialPct': round(p['ludnosc2025'] / v['population2025'] * 100, 1)}
                        for p in powiaty]
        v['powiatyCount'] = len(powiaty)

    vs = data['voivodeships']
    pol15 = sum(v['population2015'] for v in vs)
    pol25 = sum(v['population2025'] for v in vs)
    for v in vs:
        v['populationSharePct'] = round(v['population2025'] / pol25 * 100, 1)
    # rankingi wśród 16 (1 = najwyższa wartość; bezrobocie: 1 = najniższe)
    for key, rev in [('population2025', True), ('populationChangePct', True),
                     ('forecast2050Pct', True), ('unemployment', False)]:
        order = sorted(vs, key=lambda x: x[key], reverse=rev)
        for i, v in enumerate(order, 1):
            v[key + 'Rank'] = i
    data['poland'].update({
        'population2015': pol15, 'population2025': pol25,
        'populationChangePct': round((pol25 / pol15 - 1) * 100, 2),
        'forecast2025': sum(v['forecastGus'][0][1] for v in vs),
        'forecast2050': sum(v['forecast2050'] for v in vs),
        'forecast2060': sum(v['forecast2060'] for v in vs),
        'unemployment2025': (bez_pl_bdl[0]['values'][-1]['val'] if bez_pl_bdl else
                             round(sum(p['bezrobocie'] * p['ludnosc_2025'] for p in wskazniki) / pol25, 1)),
    })
    data['poland']['forecast2050Pct'] = round(
        (data['poland']['forecast2050'] / data['poland']['forecast2025'] - 1) * 100, 1)
    data['updated'] = '2026-12-29'
    extra_sources = [
        'Ludność województw 2015–2025: GUS BDL zmienna 72305 (poziom województw; przy limicie API suma powiatów — metoda przy każdej karcie)',
        'Stopa bezrobocia rejestrowanego 2025: GUS BDL zmienna 60270 (poziom województw albo średnia ważona powiatów — metoda przy każdej karcie)',
        'Prognoza ludności: GUS, „Prognoza ludności na lata 2023–2060” (31.08.2023), scenariusz główny, tabela zbiorcza powiatów zsumowana do województw; stan 31 XII, 2025 w prognozie to prognoza z 2023 r.',
        'Lista powiatów województwa: GUS BDL 72305, 2025 (src/data/lokalne-powiaty.json)',
    ]
    for s in extra_sources:
        if s not in data['sources']:
            data['sources'].append(s)
    (ROOT / 'src/data/wojewodztwa.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=1))
    for v in vs:
        print(v['name'], v['population2015'], '->', v['population2025'],
              f"{v['populationChangePct']:+.2f}%", 'bezr.', v['unemployment'],
              'prog2050', v['forecast2050'], f"{v['forecast2050Pct']:+.1f}%",
              'powiatów', v['powiatyCount'], 'seria', len(v['populationSeries']))
    print('POLSKA', pol15, pol25, data['poland']['populationChangePct'],
          'prog2050', data['poland']['forecast2050'], data['poland']['forecast2050Pct'])


if __name__ == '__main__':
    main()
