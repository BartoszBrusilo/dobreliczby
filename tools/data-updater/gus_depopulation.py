#!/usr/bin/env python3
"""Pobiera dane sekcji „Wyludnianie powiatów”: ludność 380 powiatów z GUS BDL.

Źródło: GUS BDL, zmienna 72305 (ludność ogółem), poziom powiatów
(unit-level=5, 380 jednostek: powiaty ziemskie i miasta na prawach powiatu).
Porównanie: rok bazowy 2015 (stały) z najnowszym dostępnym rokiem —
zaczynamy od 2025 (w kolejnych latach od roku poprzedniego względem bieżącego,
jeśli późniejszy), a gdy dla danego roku nie ma jeszcze kompletu 380 powiatów,
cofamy się o rok. Roku bazowego nie zmieniamy: brak kompletu za 2015 to błąd.

Wynik: sekcja "depopulation" w public/mapa/data.json (pozostałe sekcje bez
zmian, zapis atomowy):
  {"baseYear": 2015, "currentYear": 2025, "source": "GUS BDL, zmienna 72305",
   "powiaty": [[nazwa, województwo, ludność2015, ludność2025], ...]}
Nazwy czyste jak w geometrii mapy (bez prefiksu „Powiat ”/„Powiat m. ”,
bez sufiksu „ od RRRR”, „st. Warszawa” -> „Warszawa”), województwo z pierwszych
4 znaków ID jednostki BDL. Powiaty posortowane alfabetycznie (polskie znaki)
po nazwie i województwie.

Walidacja anty-okrojenie: dokładnie 380 powiatów w obu latach, te same ID,
wartości > 0, suma krajowa 30-45 mln. Przy porażce data.json NIE jest
nadpisywany, a skrypt kończy się błędem (krok w GitHub Actions ma
continue-on-error, więc zostaje poprzednia wersja sekcji).

Klucz API (wyższy limit) z env GUS_API_KEY, nagłówek X-ClientId; anonimowy
limit to ok. 100 zapytań/15 min, a tu wystarcza 8 zapytań (2 lata × 4 strony
po 100). Przy 429/5xx ponawianie z pauzą jak w nbp_housing.py.
Tylko biblioteka standardowa, więc skrypt działa w GitHub Actions bez pip.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent  # katalog serwisu
DATA_PATH = ROOT / 'public' / 'mapa' / 'data.json'
GUS_BASE = 'https://bdl.stat.gov.pl/api/v1'
GUS_VARIABLE = 72305  # ludność ogółem
BASE_YEAR = 2015
FIRST_CURRENT_YEAR = 2025  # najnowszy rok, od którego zaczynamy szukać danych
EXPECTED_COUNT = 380
MIN_TOTAL, MAX_TOTAL = 30_000_000, 45_000_000
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}

# pierwsze 4 znaki ID jednostki BDL -> województwo
VOIVODESHIPS = {
    '0112': 'małopolskie',
    '0124': 'śląskie',
    '0208': 'lubuskie',
    '0230': 'wielkopolskie',
    '0232': 'zachodniopomorskie',
    '0302': 'dolnośląskie',
    '0316': 'opolskie',
    '0404': 'kujawsko-pomorskie',
    '0422': 'pomorskie',
    '0428': 'warmińsko-mazurskie',
    '0510': 'łódzkie',
    '0526': 'świętokrzyskie',
    '0606': 'lubelskie',
    '0618': 'podkarpackie',
    '0620': 'podlaskie',
    '0714': 'mazowieckie',
}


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


def gus_headers():
    headers = {}
    if os.environ.get('GUS_API_KEY'):
        headers['X-ClientId'] = os.environ['GUS_API_KEY']
    return headers


def fetch_year(year):
    """{id jednostki: (nazwa w BDL, ludność)} dla powiatów w danym roku.

    Jednostki bez wartości za ten rok są pomijane (kompletność sprawdza
    walidacja). Duplikat ID albo wartość niecałkowita to błąd.
    """
    found, page, total = {}, 0, None
    while total is None or page * 100 < total:
        if page:
            time.sleep(0.4)  # odstęp między zapytaniami (limit anonimowy)
        params = urllib.parse.urlencode({'unit-level': 5, 'year': year,
                                         'format': 'json', 'page-size': 100,
                                         'page': page})
        data = json.loads(fetch(f'{GUS_BASE}/data/by-variable/{GUS_VARIABLE}?{params}',
                                headers=gus_headers()))
        total = data['totalRecords']
        for result in data['results']:
            values = [v for v in result.get('values') or []
                      if int(v['year']) == year and v.get('val') is not None]
            if not values:
                continue
            if len(values) > 1:
                raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: kilka wartości '
                                   f'dla {result["id"]} ({result["name"]})')
            val = values[0]['val']
            if not isinstance(val, (int, float)) or int(val) != val:
                raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: niecałkowita '
                                   f'ludność {val!r} dla {result["name"]}')
            if result['id'] in found:
                raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: duplikat '
                                   f'jednostki {result["id"]} ({result["name"]})')
            found[result['id']] = (result['name'], int(val))
        page += 1
    return found


def clean_name(raw):
    """Nazwa jak w geometrii mapy: bez „Powiat (m.) ”, bez „ od RRRR”."""
    name = re.sub(r'\s+od\s+\d{4}$', '', raw.strip())
    for prefix in ('Powiat m. ', 'Powiat '):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    if name == 'st. Warszawa':
        name = 'Warszawa'
    return name.strip()


_POLISH_ORDER = 'aąbcćdeęfghijklłmnńoóprsśtuwyzźż'
_POLISH_RANK = {ch: i for i, ch in enumerate(_POLISH_ORDER)}


def polish_key(text):
    """Klucz sortowania wg polskiego alfabetu, bez wielkości liter."""
    return tuple(_POLISH_RANK.get(ch, len(_POLISH_ORDER) + ord(ch))
                 for ch in text.lower())


def validate(year, units):
    """Komplet 380 powiatów, wartości > 0, suma krajowa 30-45 mln."""
    if len(units) != EXPECTED_COUNT:
        raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: {len(units)} powiatów '
                           f'zamiast {EXPECTED_COUNT}')
    bad = {uid: val for uid, (_, val) in units.items() if val <= 0}
    if bad:
        raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: niedodatnia ludność: {bad}')
    total = sum(val for _, val in units.values())
    if not MIN_TOTAL <= total <= MAX_TOTAL:
        raise RuntimeError(f'GUS {GUS_VARIABLE} {year}: suma krajowa {total} '
                           f'poza zakresem {MIN_TOTAL}-{MAX_TOTAL}')
    return total


def fetch_current():
    """(rok, {id: (nazwa, ludność)}) — najnowszy rok z kompletem powiatów.

    Zaczynamy od 2025 (w kolejnych latach od roku poprzedniego, jeśli
    późniejszy); brak kompletu za dany rok oznacza, że GUS jeszcze go nie
    opublikował — cofamy się o rok, aż do roku bazowego (wyłącznie).
    """
    start = max(FIRST_CURRENT_YEAR, datetime.date.today().year - 1)
    for year in range(start, BASE_YEAR, -1):
        if year < start:
            time.sleep(0.4)  # odstęp między zapytaniami (limit anonimowy)
        units = fetch_year(year)
        if len(units) == EXPECTED_COUNT:
            return year, units
        print(f'  {year}: tylko {len(units)}/{EXPECTED_COUNT} powiatów, '
              f'próbuję rok wcześniej…', flush=True)
    raise RuntimeError(f'GUS {GUS_VARIABLE}: brak kompletu {EXPECTED_COUNT} '
                       f'powiatów dla żadnego roku {start}-{BASE_YEAR + 1}')


def build_section():
    print(f'Ludność powiatów GUS BDL {GUS_VARIABLE}, rok bazowy {BASE_YEAR}…')
    base = fetch_year(BASE_YEAR)
    base_total = validate(BASE_YEAR, base)
    print(f'  {BASE_YEAR}: {len(base)} powiatów, suma {base_total}')
    time.sleep(0.4)  # odstęp między zapytaniami (limit anonimowy)
    print('Najnowszy dostępny rok…')
    current_year, current = fetch_current()
    current_total = validate(current_year, current)
    print(f'  {current_year}: {len(current)} powiatów, suma {current_total}')
    if set(base) != set(current):
        raise RuntimeError(
            f'Różne zestawy powiatów {BASE_YEAR} vs {current_year}: '
            f'tylko {BASE_YEAR}: {sorted(set(base) - set(current))}, '
            f'tylko {current_year}: {sorted(set(current) - set(base))}')
    powiaty, seen = [], set()
    for uid in sorted(current):
        voivodeship = VOIVODESHIPS.get(uid[:4])
        if voivodeship is None:
            raise RuntimeError(f'Nieznany prefiks województwa w ID {uid} '
                               f'({current[uid][0]})')
        name = clean_name(current[uid][0])
        if not name:
            raise RuntimeError(f'Pusta nazwa powiatu po czyszczeniu: '
                               f'{current[uid][0]!r} ({uid})')
        if clean_name(base[uid][0]) != name:
            print(f'  UWAGA: nazwa {uid} zmieniła się: {base[uid][0]!r} '
                  f'-> {current[uid][0]!r}, używam najnowszej')
        if (name, voivodeship) in seen:
            raise RuntimeError(f'Duplikat powiatu {name} ({voivodeship})')
        seen.add((name, voivodeship))
        powiaty.append([name, voivodeship, base[uid][1], current[uid][1]])
    powiaty.sort(key=lambda p: (polish_key(p[0]), polish_key(p[1])))
    section = {
        'baseYear': BASE_YEAR,
        'currentYear': current_year,
        'source': f'GUS BDL, zmienna {GUS_VARIABLE}',
        'powiaty': powiaty,
    }
    return section, base_total, current_total


def write_section(section):
    """Atomowy zapis sekcji depopulation; pozostałe sekcje bez zmian."""
    if not DATA_PATH.exists():
        raise RuntimeError(f'Brak {DATA_PATH} — nie tworzę data.json z samą '
                           f'sekcją depopulation')
    data = json.loads(DATA_PATH.read_text())
    if not isinstance(data, dict):
        raise RuntimeError(f'{DATA_PATH} nie zawiera obiektu JSON')
    data['depopulation'] = section
    text = json.dumps(data, ensure_ascii=False, allow_nan=False)
    fd, tmp = tempfile.mkstemp(dir=DATA_PATH.parent, prefix='.data-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, DATA_PATH)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    print(f'Zapisano sekcję depopulation w {DATA_PATH.relative_to(ROOT)} '
          f'({DATA_PATH.stat().st_size // 1024} KB, sekcje: {list(data)})')


def main():
    section, base_total, current_total = build_section()
    write_section(section)
    powiaty = section['powiaty']
    declining = sum(1 for p in powiaty if p[3] < p[2])
    growing = sum(1 for p in powiaty if p[3] > p[2])
    unchanged = len(powiaty) - declining - growing
    print(f'{section["baseYear"]} -> {section["currentYear"]}: '
          f'{len(powiaty)} powiatów, malejących {declining}, '
          f'rosnących {growing}, bez zmian {unchanged}')
    print(f'Suma krajowa: {base_total} -> {current_total} '
          f'({current_total - base_total:+}, '
          f'{(current_total / base_total - 1) * 100:+.1f}%)')
    by_change = sorted(powiaty, key=lambda p: p[3] / p[2])
    for label, p in (('Największy spadek', by_change[0]),
                     ('Największy wzrost', by_change[-1])):
        print(f'{label}: {p[0]} ({p[1]}) {p[2]} -> {p[3]} '
              f'({(p[3] / p[2] - 1) * 100:+.1f}%)')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'BŁĄD: {type(e).__name__}: {e} — data.json bez zmian',
              file=sys.stderr)
        sys.exit(1)
