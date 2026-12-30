#!/usr/bin/env python3
"""Pobiera liczbę bezrobotnych zarejestrowanych w 380 powiatach z GUS.

Źródło: miesięczna tablica GUS „Bezrobotni zarejestrowani i stopa
bezrobocia” (tablica 1a: województwa i powiaty, stan w końcu miesiąca),
plik XLSX z portalu publikacji GUS. To te same dane, które trafiają do
BDL (zmienna stopy bezrobocia 60270 to %, liczba osób jest w tablicy
miesięcznej dokładniejsza czasowo — najnowszy miesiąc zamiast końca
poprzedniego roku); anonimowy limit API BDL (1000 zapytań/12 h) bywa
wyczerpany, a tablica XLSX nie ma limitu. Liczba bezrobotnych w tablicy
jest w tysiącach z dokładnością 0,1 tys., więc wartości powiatów są
zaokrąglone do 100 osób — zaznaczone w metodologii mapy.

Wynik: sekcja "unemployed" w public/mapa/data.json (pozostałe sekcje bez
zmian, zapis atomowy):
  {"period": "2026-11", "periodLabel": "koniec listopada 2026",
   "total": 909800, "source": "GUS, ...",
   "powiaty": [[nazwa, województwo, bezrobotni], ...]}
Nazwy czyste jak w geometrii mapy (bez prefiksu „Powiat ”, miasta na
prawach powiatu wielką literą), województwo z kodu TERYT w tablicy.

Walidacja anty-okrojenie: dokładnie 380 powiatów, suma 300 tys.–2 mln,
każdy powiat > 0. Przy porażce data.json NIE jest nadpisywany.
Tylko biblioteka standardowa (XLSX parsowany zipfile + ElementTree).
"""
import datetime
import json
import os
import pathlib
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
import io

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DATA_PATH = ROOT / 'public' / 'mapa' / 'data.json'
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}
EXPECTED_COUNT = 380
MIN_TOTAL, MAX_TOTAL = 300_000, 2_000_000

VOIVODESHIPS = {
    '02': 'dolnośląskie', '04': 'kujawsko-pomorskie', '06': 'lubelskie',
    '08': 'lubuskie', '10': 'łódzkie', '12': 'małopolskie',
    '14': 'mazowieckie', '16': 'opolskie', '18': 'podkarpackie',
    '20': 'podlaskie', '22': 'pomorskie', '24': 'śląskie',
    '26': 'świętokrzyskie', '28': 'warmińsko-mazurskie',
    '30': 'wielkopolskie', '32': 'zachodniopomorskie',
}
MONTHS_PL = ['', 'stycznia', 'lutego', 'marca', 'kwietnia', 'maja',
             'czerwca', 'lipca', 'sierpnia', 'września', 'października',
             'listopada', 'grudnia']


def xlsx_url(year, month):
    """Adres tablicy za dany miesiąc; publikacja ukazuje się w miesiącu
    następnym, katalog to miesiąc publikacji."""
    pub_y, pub_m = (year + 1, 1) if month == 12 else (year, month + 1)
    return ('https://publikacje.new.stat.gov.pl/sites/default/files/'
            f'{pub_y}-{pub_m:02d}/Liczba%20bezrobotnych%20i%20stopa%20'
            f'bezrobocia_pow{month:02d}_{year}.xlsx')


def fetch_latest_xlsx():
    """Próbuje tablice od bieżącego miesiąca wstecz (maks. 4 miesiące)."""
    today = datetime.date.today()
    y, m = today.year, today.month
    errors = []
    for _ in range(4):
        url = xlsx_url(y, m)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), y, m, url
        except (urllib.error.URLError, TimeoutError) as e:
            errors.append(f'{url}: {e}')
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    raise RuntimeError('Nie pobrano tablicy GUS: ' + '; '.join(errors))


NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
M = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def parse_xlsx(raw):
    """Zwraca listę (kod_woj, kod_pow, nazwa, bezrobotni_tys) z tablicy 1a."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in root.findall('m:si', NS):
            shared.append(''.join(t.text or '' for t in si.iter(M + 't')))
    # tablica 1a (powiaty) to arkusz z nagłówkiem WOJ./POW.
    for sheet in sorted(n for n in z.namelist()
                        if n.startswith('xl/worksheets/sheet')):
        root = ET.fromstring(z.read(sheet))
        rows = []
        for r in root.findall('.//m:row', NS):
            cells = {}
            for c in r.findall('m:c', NS):
                ref = re.match(r'([A-Z]+)', c.get('r', '')).group(1)
                v = c.find('m:v', NS)
                if v is None:
                    continue
                cells[ref] = shared[int(v.text)] if c.get('t') == 's' else v.text
            rows.append(cells)
        header = any(c.get('A') == 'WOJ.' and c.get('B') == 'POW.' for c in rows)
        if not header:
            continue
        out = []
        for c in rows:
            woj, pow_ = (c.get('A') or '').strip(), (c.get('B') or '').strip()
            name = (c.get('C') or '').strip()
            val = c.get('D')
            if len(woj) == 2 and woj.isdigit() and pow_ not in ('', '00', '0') \
                    and name and val:
                out.append((woj, pow_.zfill(2), name, float(val)))
        if out:
            return out
    raise RuntimeError('Nie znaleziono tablicy 1a w pliku XLSX GUS.')


def clean_name(name):
    name = re.sub(r'\s+', ' ', name).strip()
    name = re.sub(r'^(Powiat|powiat)\s+', '', name)
    name = re.sub(r'^m\.\s*', '', name)
    if name == 'st. Warszawa':
        name = 'Warszawa'
    return name


def main():
    raw, year, month, url = fetch_latest_xlsx()
    rows = parse_xlsx(raw)
    powiaty = []
    for woj, pow_, name, tys in rows:
        voivodeship = VOIVODESHIPS.get(woj)
        if not voivodeship:
            raise RuntimeError(f'Nieznany kod województwa {woj} ({name})')
        powiaty.append([clean_name(name), voivodeship, round(tys * 1000)])
    total = sum(p[2] for p in powiaty)
    if len(powiaty) != EXPECTED_COUNT:
        raise RuntimeError(f'Tablica ma {len(powiaty)} powiatów, '
                           f'oczekiwano {EXPECTED_COUNT}; wynik nie nadpisany.')
    if not (MIN_TOTAL <= total <= MAX_TOTAL) or any(p[2] <= 0 for p in powiaty):
        raise RuntimeError(f'Suma bezrobotnych {total} poza zakresem; '
                           'wynik nie nadpisany.')
    powiaty.sort(key=lambda p: (p[0].lower(), p[1]))
    section = {
        'period': f'{year}-{month:02d}',
        'periodLabel': f'koniec {MONTHS_PL[month]} {year}',
        'total': total,
        'source': ('GUS, „Bezrobotni zarejestrowani i stopa bezrobocia”, '
                   f'tablica 1a, stan w końcu {MONTHS_PL[month]} {year} r. '
                   '(liczba w tysiącach, zaokrąglenie do 100 osób)'),
        'powiaty': powiaty,
    }
    data = {}
    if DATA_PATH.is_file():
        data = json.loads(DATA_PATH.read_text(encoding='utf-8'))
    data['unemployed'] = section
    fd, tmp = tempfile.mkstemp(dir=DATA_PATH.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, DATA_PATH)
    print(f"Zapisano sekcję unemployed: {len(powiaty)} powiatów, "
          f"razem {total} bezrobotnych ({section['periodLabel']}), {url}")


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'BŁĄD: {e}', file=sys.stderr)
        sys.exit(1)
