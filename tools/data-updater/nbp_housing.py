#!/usr/bin/env python3
"""Pobiera dane sekcji „Mieszkania”: ceny mieszkań NBP BaRN + wynagrodzenia GUS.

Źródła:
- NBP BaRN, https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx
  (17 miast; rynek pierwotny/wtórny × ceny ofertowe/transakcyjne, kwartalnie
  od III kw. 2006; cały szereg jest nadpisywany, bo NBP rewiduje historię),
- GUS BDL, zmienna 64428 (przeciętne miesięczne wynagrodzenie brutto),
  powiaty grodzkie tych samych 17 miast, lata od 2016 do najnowszego
  wspólnego roku. Klucz API (wyższy limit) z env GUS_API_KEY, nagłówek
  X-ClientId; anonimowy limit to ok. 100 zapytań/15 min, a tu wystarczą
  4 zapytania (stronicowanie powiatów). Przy błędzie/limicie GUS używane są
  wynagrodzenia z poprzedniego housing.json (source.wagesFallback=true).

Wynik (ten sam obiekt): tools/data-updater/housing.json,
src/data/housing.json oraz sekcja "housing" w public/mapa/data.json
(pozostałe sekcje bez zmian). Ceny i pensje zaokrąglone do pełnych zł.
Współrzędne miast: CITY_COORDS z public/mapa/index.html.

Tylko biblioteka standardowa (XLSX czytany przez zipfile + XML), więc
skrypt działa w GitHub Actions bez pip install.
"""
import datetime
import io
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent  # katalog serwisu
HERE = pathlib.Path(__file__).resolve().parent
NBP_URL = 'https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx'
GUS_BASE = 'https://bdl.stat.gov.pl/api/v1'
GUS_VARIABLE = 64428
WAGE_FIRST_YEAR = 2016
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}

# miasto -> (województwo, nazwa powiatu grodzkiego w GUS BDL)
CITIES = {
    'Białystok': ('podlaskie', 'Powiat m. Białystok'),
    'Bydgoszcz': ('kujawsko-pomorskie', 'Powiat m. Bydgoszcz'),
    'Gdańsk': ('pomorskie', 'Powiat m. Gdańsk'),
    'Gdynia': ('pomorskie', 'Powiat m. Gdynia'),
    'Katowice': ('śląskie', 'Powiat m. Katowice'),
    'Kielce': ('świętokrzyskie', 'Powiat m. Kielce'),
    'Kraków': ('małopolskie', 'Powiat m. Kraków'),
    'Lublin': ('lubelskie', 'Powiat m. Lublin'),
    'Łódź': ('łódzkie', 'Powiat m. Łódź'),
    'Olsztyn': ('warmińsko-mazurskie', 'Powiat m. Olsztyn'),
    'Opole': ('opolskie', 'Powiat m. Opole'),
    'Poznań': ('wielkopolskie', 'Powiat m. Poznań'),
    'Rzeszów': ('podkarpackie', 'Powiat m. Rzeszów'),
    'Szczecin': ('zachodniopomorskie', 'Powiat m. Szczecin'),
    'Warszawa': ('mazowieckie', 'Powiat m. st. Warszawa'),
    'Wrocław': ('dolnośląskie', 'Powiat m. Wrocław'),
    'Zielona Góra': ('lubuskie', 'Powiat m. Zielona Góra'),
}
SHEETS = {'Rynek pierwotny': 'primary', 'Rynek wtórny': 'secondary'}
KINDS = {'ofertowe': 'offer', 'transakcyjne': 'transaction'}
ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4}


def fetch(url, headers=None, attempts=4):
    """GET z ponawianiem przy 429/5xx (Retry-After, maks. 120 s)."""
    waits = [5, 15, 30, 60]
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            retry_after = e.headers.get('Retry-After') if e.headers else None
            wait = min(int(retry_after), 120) if (retry_after or '').isdigit() else waits[attempt]
            print(f'  HTTP {e.code} dla {url.split("?")[0]}, czekam {wait}s…', flush=True)
            time.sleep(wait)
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
            time.sleep(waits[attempt])


# --- minimalny czytnik XLSX (tylko wartości komórek) -------------------------
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def _col_index(ref):
    idx = 0
    for ch in re.match(r'[A-Z]+', ref).group():
        idx = idx * 26 + ord(ch) - 64
    return idx - 1  # 0-based


def read_xlsx(data):
    """Zwraca {nazwa arkusza: [[wartość|None, ...], ...]}."""
    z = zipfile.ZipFile(io.BytesIO(data))
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in root.findall('m:si', NS):
            shared.append(''.join(t.text or '' for t in si.iter(f'{{{NS["m"]}}}t')))
    rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rel_map = {rel.get('Id'): rel.get('Target') for rel in rels}
    workbook = ET.fromstring(z.read('xl/workbook.xml'))
    sheets = {}
    for sheet in workbook.iter(f'{{{NS["m"]}}}sheet'):
        target = rel_map[sheet.get(f'{{{NS["r"]}}}id')].lstrip('/')
        if not target.startswith('xl/'):
            target = 'xl/' + target
        rows = []
        for row in ET.fromstring(z.read(target)).iter(f'{{{NS["m"]}}}row'):
            cells = {}
            for c in row.findall('m:c', NS):
                v = c.find('m:v', NS)
                if c.get('t') == 'inlineStr':
                    value = ''.join(t.text or '' for t in c.iter(f'{{{NS["m"]}}}t'))
                elif v is None or v.text is None:
                    continue
                elif c.get('t') == 's':
                    value = shared[int(v.text)]
                elif c.get('t') in ('str', 'e'):
                    value = v.text
                else:
                    try:
                        value = float(v.text)
                    except ValueError:
                        value = v.text
                cells[_col_index(c.get('r'))] = value
            if cells:
                rows.append([cells.get(i) for i in range(max(cells) + 1)])
            else:
                rows.append([])
        sheets[sheet.get('name')] = rows
    return sheets


# --- NBP BaRN -----------------------------------------------------------------
def parse_quarter(text):
    m = re.fullmatch(r'\s*(I|II|III|IV)\s+(\d{4})\s*', str(text or ''))
    return f'{m.group(2)}-Q{ROMAN[m.group(1)]}' if m else None


def fetch_prices():
    """{miasto: {secondary_transaction: {latest, series}, ...}}, okres najnowszy."""
    sheets = read_xlsx(fetch(NBP_URL))
    prices = {city: {} for city in CITIES}
    for sheet_name, market in SHEETS.items():
        if sheet_name not in sheets:
            raise RuntimeError(f'NBP: brak arkusza {sheet_name!r} (są: {list(sheets)})')
        rows = sheets[sheet_name]
        header_at = next((i for i, r in enumerate(rows) if 'Kwartał' in r), None)
        if header_at is None:
            raise RuntimeError(f'NBP: arkusz {sheet_name!r} bez wiersza nagłówkowego')
        header = rows[header_at]
        for start, cell in enumerate(header):
            if cell != 'Kwartał':
                continue
            # rodzaj cen jest opisany nad blokiem (kolumna Kwartał albo
            # pierwszego miasta — NBP wyrównuje to niespójnie między blokami)
            label = ' '.join(str(rows[i][col]) for i in range(header_at)
                             for col in (start, start + 1)
                             if col < len(rows[i]) and rows[i][col]).lower()
            kind = next((v for k, v in KINDS.items() if k in label), None)
            if kind is None:  # np. bloki indeksów hedonicznych na rynku wtórnym
                continue
            city_cols = {}
            for col in range(start + 1, len(header)):
                name = str(header[col] or '').strip().rstrip('*').strip()
                if name in CITIES:
                    city_cols[name] = col
                elif city_cols:
                    break
            if len(city_cols) != len(CITIES):
                raise RuntimeError(f'NBP {sheet_name}/{kind}: {len(city_cols)} miast '
                                   f'zamiast {len(CITIES)}: {sorted(city_cols)}')
            series = {city: [] for city in CITIES}
            for row in rows[header_at + 1:]:
                period = parse_quarter(row[start] if start < len(row) else None)
                if not period:
                    continue
                for city, col in city_cols.items():
                    value = row[col] if col < len(row) else None
                    if isinstance(value, (int, float)) and 0 < value < 100000:
                        series[city].append([period, round(value)])
            for city, points in series.items():
                if len(points) < 60:
                    raise RuntimeError(f'NBP {sheet_name}/{kind}/{city}: tylko '
                                       f'{len(points)} kwartałów')
                prices[city][f'{market}_{kind}'] = {
                    'latest': points[-1][1], 'series': points}
    for city, kinds in prices.items():
        if set(kinds) != {'secondary_transaction', 'secondary_offer',
                          'primary_transaction', 'primary_offer'}:
            raise RuntimeError(f'NBP {city}: niepełne serie {sorted(kinds)}')
    periods = {c: p['secondary_transaction']['series'][-1][0]
               for c, p in prices.items()}
    price_period = max(periods.values())
    late = {c: p for c, p in periods.items() if p != price_period}
    if late:
        print(f'  UWAGA: starszy ostatni kwartał wtórny/transakcyjny: {late}')
    return prices, price_period


# --- GUS BDL 64428 -------------------------------------------------------------
def fetch_wages():
    """({miasto: {rok: pensja}}, najnowszy wspólny rok). Rzuca przy błędzie."""
    headers = {}
    if os.environ.get('GUS_API_KEY'):
        headers['X-ClientId'] = os.environ['GUS_API_KEY']
    wanted = {gus_name: city for city, (_, gus_name) in CITIES.items()}
    found, page, total = {}, 0, None
    while total is None or page * 100 < total:
        params = urllib.parse.urlencode({'unit-level': 5, 'format': 'json',
                                         'page-size': 100, 'page': page})
        data = json.loads(fetch(f'{GUS_BASE}/data/by-variable/{GUS_VARIABLE}?{params}',
                                headers=headers))
        total = data['totalRecords']
        for result in data['results']:
            city = wanted.get(result['name'])
            if city:
                found[city] = {int(v['year']): round(v['val'])
                               for v in result['values'] if v.get('val') is not None}
        page += 1
        time.sleep(0.4)  # odstęp między zapytaniami (limit anonimowy)
    if set(found) != set(CITIES):
        raise RuntimeError(f'GUS 64428: brak powiatów grodzkich dla '
                           f'{sorted(set(CITIES) - set(found))}')
    common_years = set.intersection(*(set(years) for years in found.values()))
    wage_year = max(y for y in common_years if y >= WAGE_FIRST_YEAR)
    for required in (WAGE_FIRST_YEAR, 2021, wage_year):
        if required not in common_years:
            raise RuntimeError(f'GUS 64428: brak wspólnego roku {required}')
    wages = {city: {str(y): years[y] for y in sorted(years)
                    if WAGE_FIRST_YEAR <= y <= wage_year}
             for city, years in found.items()}
    return wages, wage_year


def previous_housing():
    for path in (HERE / 'housing.json', ROOT / 'src' / 'data' / 'housing.json'):
        if path.exists():
            return json.loads(path.read_text())
    data_json = ROOT / 'public' / 'mapa' / 'data.json'
    if data_json.exists():
        return json.loads(data_json.read_text()).get('housing')
    return None


def city_coords():
    html = (ROOT / 'public' / 'mapa' / 'index.html').read_text()
    block = re.search(r'const CITY_COORDS = \{(.*?)\n\};', html, re.S)
    if not block:
        raise RuntimeError('Nie znaleziono CITY_COORDS w public/mapa/index.html')
    coords = {}
    for name, lat, lon in re.findall(
            r"'([^']+)':\s*\[(-?[\d.]+),\s*(-?[\d.]+)\]", block.group(1)):
        coords[name] = (float(lat), float(lon))  # ostatnia definicja jak w JS
    missing = [c for c in CITIES if c not in coords]
    if missing:
        raise RuntimeError(f'Brak współrzędnych w CITY_COORDS: {missing}')
    return coords


def main():
    print('Ceny mieszkań NBP BaRN…')
    prices, price_period = fetch_prices()
    print(f'  17 miast × 4 serie, najnowszy okres {price_period}')
    wages_fallback = False
    try:
        print(f'Wynagrodzenia GUS BDL {GUS_VARIABLE} (powiaty grodzkie)…')
        wages, wage_year = fetch_wages()
    except Exception as e:  # limit API itp. — pensje zmieniają się raz w roku
        prev = previous_housing()
        if not prev:
            raise
        print(f'  GUS niedostępny ({e}); używam wynagrodzeń z poprzedniego '
              f'housing.json (rok {prev["wageYear"]})')
        wages = {c['name']: c['wages'] for c in prev['cities']}
        wage_year, wages_fallback = prev['wageYear'], True
    print(f'  rok wynagrodzeń {wage_year}' + (' (fallback)' if wages_fallback else ''))
    coords = city_coords()
    housing = {
        'updated': datetime.date.today().isoformat(),
        'pricePeriod': price_period,
        'wageYear': wage_year,
        'source': {
            'prices': 'NBP BaRN — średnie ceny 1 m² mieszkań (zł, z VAT) '
                      'w granicach administracyjnych miast',
            'pricesUrl': NBP_URL,
            'wages': f'GUS BDL zmienna {GUS_VARIABLE} — przeciętne miesięczne '
                     'wynagrodzenie brutto, powiaty grodzkie',
            'wagesUrl': f'https://bdl.stat.gov.pl/api/v1/data/by-variable/{GUS_VARIABLE}',
            'wagesFallback': wages_fallback,
            'note': 'Ceny i pensje zaokrąglone do pełnych zł; serie cen od '
                    'III kw. 2006 (brakujące kwartały pominięte), pensje '
                    f'od {WAGE_FIRST_YEAR} r.',
        },
        'cities': [{
            'name': city,
            'voivodeship': CITIES[city][0],
            'lat': coords[city][0],
            'lon': coords[city][1],
            'wages': wages[city],
            'prices': prices[city],
        } for city in CITIES],
    }
    text = json.dumps(housing, ensure_ascii=False, indent=1, allow_nan=False)
    for path in (HERE / 'housing.json', ROOT / 'src' / 'data' / 'housing.json'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f'Zapisano {path.relative_to(ROOT)} ({len(text) // 1024} KB)')
    data_path = ROOT / 'public' / 'mapa' / 'data.json'
    data = json.loads(data_path.read_text()) if data_path.exists() else {}
    data['housing'] = housing
    data_path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False))
    print(f'Zapisano sekcję housing w {data_path.relative_to(ROOT)} '
          f'({data_path.stat().st_size // 1024} KB, sekcje: {list(data)})')
    ranked = sorted(housing['cities'], key=lambda c: -(
        c['prices']['secondary_transaction']['latest'] * 50
        / (c['wages'][str(wage_year)] * 12)))
    print(f'Lata pensji na 50 m² (wtórne transakcyjne {price_period}, '
          f'pensja {wage_year}):')
    for c in ranked:
        price = c['prices']['secondary_transaction']['latest']
        wage = c['wages'][str(wage_year)]
        print(f'  {c["name"]:<14} {price:>6} zł/m²  pensja {wage:>6} zł  '
              f'{price * 50 / (wage * 12):.2f} roku')


if __name__ == '__main__':
    main()
