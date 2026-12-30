#!/usr/bin/env python3
"""Pobiera dane sekcji „Seniorzy na 100 dzieci” z GUS BDL.

Źródła (poziom powiatów, unit-level=5, 380 jednostek):
- zmienna 60564: ludność w wieku poprodukcyjnym na 100 osób w wieku
  przedprodukcyjnym — rok bazowy 2015 i najnowszy dostępny (od 2025),
- zmienna 746289: mediana wieku ogółem — najnowszy rok (kontekst w karcie),
- zmienna 60563: ludność w wieku nieprodukcyjnym na 100 osób w wieku
  produkcyjnym — tylko Polska (kontekst krajowy),
- zmienna 60564 na poziomie kraju (unit-level=0): Polska 2015 i najnowszy rok.

Wynik: sekcja "seniors" w public/mapa/data.json (pozostałe sekcje bez zmian,
zapis atomowy):
  {"baseYear": 2015, "currentYear": 2025, "source": "GUS BDL, zmienna 60564",
   "poland": {"base": 109.1, "current": 136.8, "burden": 71.8},
   "powiaty": [[nazwa, województwo, wartość2015, wartość2025, medianaWieku], ...]}
Nazwy czyste jak w geometrii mapy, województwo z pierwszych 4 znaków ID BDL.

Walidacja anty-okrojenie: dokładnie 380 powiatów w obu latach i medianie,
te same ID, wartości w rozsądnych zakresach. Przy porażce data.json NIE jest
nadpisywany (krok w GitHub Actions ma continue-on-error).

Klucz API z env GUS_API_KEY (nagłówek X-ClientId); anonimowo wystarcza
ok. 15 zapytań. Przy 429/5xx ponawianie z pauzą. Tylko biblioteka standardowa.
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

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DATA_PATH = ROOT / 'public' / 'mapa' / 'data.json'
GUS_BASE = 'https://bdl.stat.gov.pl/api/v1'
VAR_RATIO = 60564    # poprodukcyjni na 100 przedprodukcyjnych
VAR_BURDEN = 60563   # nieprodukcyjni na 100 produkcyjnych
VAR_MEDIAN = 746289  # mediana wieku ogółem
BASE_YEAR = 2015
FIRST_CURRENT_YEAR = 2025
EXPECTED_COUNT = 380
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}

VOIVODESHIPS = {
    '0112': 'małopolskie', '0124': 'śląskie', '0208': 'lubuskie',
    '0230': 'wielkopolskie', '0232': 'zachodniopomorskie', '0302': 'dolnośląskie',
    '0316': 'opolskie', '0404': 'kujawsko-pomorskie', '0422': 'pomorskie',
    '0428': 'warmińsko-mazurskie', '0510': 'łódzkie', '0526': 'świętokrzyskie',
    '0606': 'lubelskie', '0618': 'podkarpackie', '0620': 'podlaskie',
    '0714': 'mazowieckie',
}


def fetch(url, attempts=4):
    waits = [5, 15, 30, 60]
    headers = dict(UA)
    if os.environ.get('GUS_API_KEY'):
        headers['X-ClientId'] = os.environ['GUS_API_KEY']
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            retry_after = e.headers.get('Retry-After') if e.headers else None
            wait = min(int(retry_after), 120) if (retry_after or '').isdigit() else waits[attempt]
            print(f'  HTTP {e.code}, czekam {wait}s…', flush=True)
            time.sleep(wait)
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
            time.sleep(waits[attempt])


def fetch_var(variable, level, year):
    """{id jednostki: (nazwa w BDL, wartość)} dla zmiennej/poziomu/roku."""
    found, page, total = {}, 0, None
    while total is None or page * 100 < total:
        if page:
            time.sleep(0.4)
        params = urllib.parse.urlencode({'unit-level': level, 'year': year,
                                         'format': 'json', 'page-size': 100,
                                         'page': page})
        data = json.loads(fetch(f'{GUS_BASE}/data/by-variable/{variable}?{params}'))
        total = data['totalRecords']
        for result in data['results']:
            values = [v for v in result.get('values') or []
                      if int(v['year']) == year and v.get('val') is not None]
            if not values:
                continue
            if len(values) > 1:
                raise RuntimeError(f'GUS {variable} {year}: kilka wartości '
                                   f'dla {result["id"]} ({result["name"]})')
            if result['id'] in found:
                raise RuntimeError(f'GUS {variable} {year}: duplikat {result["id"]}')
            found[result['id']] = (result['name'], float(values[0]['val']))
        page += 1
    return found


def clean_name(raw):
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
    return tuple(_POLISH_RANK.get(ch, len(_POLISH_ORDER) + ord(ch))
                 for ch in text.lower())


def validate_powiaty(variable, year, units, lo, hi):
    if len(units) != EXPECTED_COUNT:
        raise RuntimeError(f'GUS {variable} {year}: {len(units)} powiatów '
                           f'zamiast {EXPECTED_COUNT}')
    bad = {uid: val for uid, (_, val) in units.items() if not lo <= val <= hi}
    if bad:
        raise RuntimeError(f'GUS {variable} {year}: wartości poza zakresem '
                           f'{lo}-{hi}: {bad}')


def fetch_current_ratio():
    """(rok, powiaty) — najnowszy rok z kompletem 380 dla zmiennej 60564."""
    start = max(FIRST_CURRENT_YEAR, datetime.date.today().year - 1)
    for year in range(start, BASE_YEAR, -1):
        if year < start:
            time.sleep(0.4)
        units = fetch_var(VAR_RATIO, 5, year)
        if len(units) == EXPECTED_COUNT:
            return year, units
        print(f'  {year}: tylko {len(units)}/{EXPECTED_COUNT}, próbuję wcześniej…')
    raise RuntimeError(f'GUS {VAR_RATIO}: brak kompletu powiatów')


def poland_value(variable, year):
    units = fetch_var(variable, 0, year)
    if len(units) != 1:
        raise RuntimeError(f'GUS {variable} {year}: poziom kraju ma '
                           f'{len(units)} jednostek zamiast 1')
    return next(iter(units.values()))[1]


def build_section():
    print(f'Seniorzy na 100 dzieci GUS BDL {VAR_RATIO}, rok bazowy {BASE_YEAR}…')
    base = fetch_var(VAR_RATIO, 5, BASE_YEAR)
    validate_powiaty(VAR_RATIO, BASE_YEAR, base, 30, 400)
    print(f'  {BASE_YEAR}: {len(base)} powiatów')
    time.sleep(0.4)
    current_year, current = fetch_current_ratio()
    validate_powiaty(VAR_RATIO, current_year, current, 30, 400)
    print(f'  {current_year}: {len(current)} powiatów')
    time.sleep(0.4)
    median = fetch_var(VAR_MEDIAN, 5, current_year)
    validate_powiaty(VAR_MEDIAN, current_year, median, 25, 65)
    print(f'  mediana wieku {current_year}: {len(median)} powiatów')
    if not (set(base) == set(current) == set(median)):
        raise RuntimeError('Różne zestawy powiatów między latami/zmiennymi')
    time.sleep(0.4)
    poland_base = poland_value(VAR_RATIO, BASE_YEAR)
    time.sleep(0.4)
    poland_current = poland_value(VAR_RATIO, current_year)
    time.sleep(0.4)
    burden = poland_value(VAR_BURDEN, current_year)
    print(f'  Polska: {poland_base} ({BASE_YEAR}) -> {poland_current} '
          f'({current_year}), obciążenie {burden}')

    powiaty, seen = [], set()
    for uid in sorted(current):
        voivodeship = VOIVODESHIPS.get(uid[:4])
        if voivodeship is None:
            raise RuntimeError(f'Nieznany prefiks województwa w ID {uid}')
        name = clean_name(current[uid][0])
        if (name, voivodeship) in seen:
            raise RuntimeError(f'Duplikat powiatu {name} ({voivodeship})')
        seen.add((name, voivodeship))
        powiaty.append([name, voivodeship, base[uid][1], current[uid][1],
                        median[uid][1]])
    powiaty.sort(key=lambda p: (polish_key(p[0]), polish_key(p[1])))
    return {
        'baseYear': BASE_YEAR,
        'currentYear': current_year,
        'source': f'GUS BDL, zmienna {VAR_RATIO}',
        'poland': {'base': poland_base, 'current': poland_current,
                   'burden': burden},
        'powiaty': powiaty,
    }


def write_section(section):
    if not DATA_PATH.exists():
        raise RuntimeError(f'Brak {DATA_PATH}')
    data = json.loads(DATA_PATH.read_text())
    if not isinstance(data, dict):
        raise RuntimeError(f'{DATA_PATH} nie zawiera obiektu JSON')
    data['seniors'] = section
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
    print(f'Zapisano sekcję seniors w {DATA_PATH.relative_to(ROOT)} '
          f'({DATA_PATH.stat().st_size // 1024} KB, sekcje: {list(data)})')


def main():
    section = build_section()
    write_section(section)
    powiaty = section['powiaty']
    over = sum(1 for p in powiaty if p[3] > 100)
    by_val = sorted(powiaty, key=lambda p: p[3])
    by_change = sorted(powiaty, key=lambda p: p[3] - p[2])
    print(f'{section["baseYear"]} -> {section["currentYear"]}: {len(powiaty)} '
          f'powiatów, więcej seniorów niż dzieci: {over}')
    for label, p in (('Najwięcej seniorów na 100 dzieci', by_val[-1]),
                     ('Najmniej', by_val[0]),
                     ('Największy wzrost dekady', by_change[-1]),
                     ('Najmniejszy wzrost dekady', by_change[0])):
        print(f'{label}: {p[0]} ({p[1]}) {p[2]} -> {p[3]} '
              f'({p[3] - p[2]:+.1f}, {(p[3] / p[2] - 1) * 100:+.1f}%), '
              f'mediana wieku {p[4]}')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'BŁĄD: {type(e).__name__}: {e} — data.json bez zmian',
              file=sys.stderr)
        sys.exit(1)
