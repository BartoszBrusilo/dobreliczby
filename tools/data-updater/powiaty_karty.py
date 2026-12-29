#!/usr/bin/env python3
"""Generator kart wszystkich 380 powiatów -> src/data/powiaty-karty.json
(+ wspólne tło mini-mapy public/lokalne/powiaty-tlo.svg).

Schemat wpisu = ten, który czyta src/pages/powiat/[slug].astro
(prototypy: hrubieszowski, Warszawa). Mini-mapa: tło zapisane RAZ jako
public/lokalne/powiaty-tlo.svg, w karcie tylko wyroznieniePath.

Źródła lokalne (repo):
  tools/powiaty/wskazniki_powiatow.json   380 powiatów, 5 wskaźników BDL 2025
                                          + ludność 2015/2025 + id_bdl
  src/data/lokalne-powiaty.json           slug-i (województwo przy duplikatach)
  tools/powiaty/prognoza/5-tabela_zbiorcza.xlsx
                                          prognoza GUS 2023-2060 (powiat x płeć
                                          x wiek; sumujemy, openpyxl read_only)
  public/mapa/data.json                   bezrobotni (liczba, XI 2026),
                                          kobiety-mężczyźni 16-45 (200 miast)
  src/data/wojewodztwa.json               wynagrodzenie województw 2025
  tools/data-updater/powiaty_geo_patch.json  łatka geometrii 20 powiatów
Źródła lokalne poza repo (workspace mapy, jeśli istnieją):
  ~/workspace/statystyczna-mapa/data/powiaty_geo.json   geometria 380 powiatów
  ~/workspace/statystyczna-mapa/data/bdl_pop2025.json   ludność gmin 2025
  ~/workspace/statystyczna-mapa/data/bdl_units6.json    gminy (rodzaj, rodzic)

GUS BDL (https://bdl.stat.gov.pl/api/v1), cache: tools/powiaty/cache/,
klucz z env GUS_API_KEY jako nagłówek X-ClientId. Generator próbuje pobrać
(każde zapytanie raz, potem cache; przy 429 przestaje pytać i używa fallbacków):
  1. seria ludności 72305, unit-level=5, lata 2015-2025 (4 zapytania,
     bez parametru year - wartości wszystkich lat są w odpowiedzi);
     fallback: punkty 2015/2025 (+ pełna seria z poprzedniego pliku kart
     dla prototypów), zaznaczone w źródłach karty i na wykresie.
  2. brakujące wskaźniki prototypu, unit-level=5, rok 2025:
     60567 przedprodukcyjni %, 60564 seniorzy/100 dzieci, 746289 mediana wieku
     (12 zapytań); fallback: wskaźniki pominięte konsekwentnie (zostaje 5).
  3. wartości województw (unit-level=2) i Polski (unit-level=0) dla
     wszystkich 8 zmiennych (16 zapytań); fallback: wynagrodzenie województwa
     z wojewodztwa.json, pozostałe średnie ważone ludnością powiatów
     (bezrobocie: oszacowane z liczby bezrobotnych i stóp powiatowych),
     Polska z prototypu karty hrubieszowskiego (wartości BDL 2025).
  4. top 3 miejscowości: snapshot NSP 2021, zmienna 1639616,
     /data/localities/by-variable/1639616?unit-parent-id=<województwo>
     (ok. 430 zapytań - tylko z kluczem GUS_API_KEY albo flagą --nsp;
     cache wznawia pobieranie); fallback: największe miasta i gminy wiejskie
     z ludności gmin 2025 (72305, poziom gmin; lokalny cache mapy albo BDL),
     z zaznaczeniem ograniczenia w top3Notka. Miasta na prawach powiatu:
     samo miasto 100% (Warszawa: dzielnice z poprzedniego pliku kart).
Limity BDL: anonimowo 100/15 min i 1000/12 h, z kluczem 500/15 min i 5000/12 h.

Sąsiedzi: z geometrii - minimalna odległość odcinków granic < 0,012 stopnia
albo centroid jednego powiatu wewnątrz drugiego (enklawy grodzkie);
styki wyłącznie punktowe mogą zostać pominięte.
Bliźniak: 6 wskaźników (zmiana ludności, wynagrodzenie, bezrobocie,
% poprodukcyjnych, przyrost naturalny, saldo migracji), z-score wśród 380,
odległość euklidesowa - jak tools/powiaty/blizniak.py.

Użycie: python3 tools/data-updater/powiaty_karty.py [--offline] [--nsp]
"""
import argparse
import collections
import datetime
import json
import math
import os
import pathlib
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
CACHE = ROOT / 'tools' / 'powiaty' / 'cache'
MAPA_DATA = pathlib.Path.home() / 'workspace' / 'statystyczna-mapa' / 'data'
BASE = 'https://bdl.stat.gov.pl/api/v1'
ROK = 2025

VOIVODESHIPS = {  # pierwsze 4 znaki id jednostki BDL -> województwo
    '0112': 'małopolskie', '0124': 'śląskie', '0208': 'lubuskie',
    '0230': 'wielkopolskie', '0232': 'zachodniopomorskie', '0302': 'dolnośląskie',
    '0316': 'opolskie', '0404': 'kujawsko-pomorskie', '0422': 'pomorskie',
    '0428': 'warmińsko-mazurskie', '0510': 'łódzkie', '0526': 'świętokrzyskie',
    '0606': 'lubelskie', '0618': 'podkarpackie', '0620': 'podlaskie',
    '0714': 'mazowieckie',
}

# (pole w wskazniki_powiatow.json albo None, zmienna BDL, etykieta, jednostka,
#  miejsca po przecinku) - kolejność jak w prototypie karty (8 wskaźników)
WSKAZNIKI = [
    ('wynagrodzenie', 64428, 'Przeciętne wynagrodzenie brutto', 'zł', 0),
    ('bezrobocie', 60270, 'Stopa bezrobocia rejestrowanego', '%', 1),
    ('poprodukcyjni_pct', 60565, 'Ludność w wieku poprodukcyjnym', '%', 1),
    (None, 60567, 'Ludność w wieku przedprodukcyjnym', '%', 1),
    ('przyrost_naturalny_1000', 450551, 'Przyrost naturalny na 1000 ludności', '', 2),
    ('saldo_migracji_1000', 1365239, 'Saldo migracji na 1000 ludności', '', 2),
    (None, 60564, 'Seniorzy na 100 dzieci (poprodukcyjni/przedprodukcyjni)', '', 0),
    (None, 746289, 'Mediana wieku', 'lat', 1),
]
# Polska 2025 z prototypu karty hrubieszowskiego (BDL, pobrane 29.12.2026);
# używane tylko, gdy BDL niedostępne. Klucz: zmienna BDL.
POLSKA_FALLBACK = {64428: 9371.11, 60270: 5.7, 60565: 24.1, 60567: 17.7,
                   450551: -4.48, 1365239: 0.29, 60564: 136.8, 746289: 43.8}

UWAGI = []  # ograniczenia bieżącego uruchomienia (do opisu pliku i raportu)


def uwaga(tekst):
    UWAGI.append(tekst)
    print('UWAGA:', tekst, flush=True)


def slugify(s):
    s = unicodedata.normalize('NFKD', s.replace('ł', 'l').replace('Ł', 'L'))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def fmt(n):
    return f'{round(abs(n)):,}'.replace(',', ' ')


def pl(n, d=1):
    return f'{n:.{d}f}'.replace('.', ',').replace('-', '−')


def znak(n, d=1):
    return ('+' if n > 0 else '') + pl(n, d)


def clean_name(raw):
    name = re.sub(r'\s+od\s+\d{4}$', '', raw.strip())
    for prefix in ('Powiat m. ', 'Powiat '):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return 'Warszawa' if name == 'st. Warszawa' else name.strip()


# ---------------------------------------------------------------- BDL client
class Bdl:
    def __init__(self, offline=False):
        self.offline = offline
        self.zablokowany = False
        self.zapytania = 0
        self.z_cache = 0
        CACHE.mkdir(parents=True, exist_ok=True)

    def get(self, path, params):
        """JSON z cache albo API; None, gdy niedostępne (offline/429/błąd)."""
        qs = urllib.parse.urlencode(params)
        plik = CACHE / (re.sub(r'[^A-Za-z0-9]+', '_', f'{path}?{qs}').strip('_') + '.json')
        if plik.exists():
            self.z_cache += 1
            return json.loads(plik.read_text())
        if self.offline or self.zablokowany:
            return None
        headers = {'User-Agent': 'DobreLiczby/1.0'}  # tylko ASCII
        if os.environ.get('GUS_API_KEY'):
            headers['X-ClientId'] = os.environ['GUS_API_KEY']
        self.zapytania += 1
        try:
            req = urllib.request.Request(f'{BASE}/{path}?{qs}', headers=headers)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                self.zablokowany = True
                uwaga('API GUS BDL: HTTP 429 (limit zapytań) - dalsze pobrania '
                      'wstrzymane, używam danych lokalnych i fallbacków. '
                      'Po odnowieniu limitu (albo z GUS_API_KEY) uruchom '
                      'generator ponownie - cache wznowi pobieranie.')
            else:
                print(f'  BDL HTTP {e.code} dla {path}?{qs}', flush=True)
            return None
        except (urllib.error.URLError, OSError, ValueError) as e:
            print(f'  BDL błąd sieci {e} dla {path}?{qs}', flush=True)
            return None
        plik.write_text(json.dumps(data, ensure_ascii=False))
        time.sleep(0.3)
        return data

    def by_variable(self, var_id, level, year=None):
        """{id jednostki: (nazwa, {rok: wartość})} albo None, gdy niekompletne."""
        found, page, total = {}, 0, None
        while total is None or page * 100 < total:
            params = {'unit-level': level, 'format': 'json',
                      'page-size': 100, 'page': page}
            if year is not None:
                params['year'] = year
            data = self.get(f'data/by-variable/{var_id}', params)
            if data is None or 'results' not in data:
                return None
            total = data['totalRecords']
            for r in data['results']:
                wartosci = {int(v['year']): v['val'] for v in r.get('values') or []
                            if v.get('val') is not None}
                if wartosci:
                    found[r['id']] = (r['name'], wartosci)
            page += 1
        return found


# ------------------------------------------------------------------- prognoza
def wczytaj_prognoze():
    """{TERYT: {rok: ludność}} 2025-2060 (co rok) z tabeli zbiorczej GUS."""
    try:
        import openpyxl
    except ImportError:
        sys.exit('Brak openpyxl - potrzebny do prognozy GUS '
                 '(tools/powiaty/prognoza/5-tabela_zbiorcza.xlsx).')
    sciezka = ROOT / 'tools' / 'powiaty' / 'prognoza' / '5-tabela_zbiorcza.xlsx'
    wb = openpyxl.load_workbook(sciezka, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    prognoza = collections.defaultdict(lambda: collections.defaultdict(int))
    lata = None
    for row in ws.iter_rows(values_only=True):
        if lata is None:
            lata = [int(str(c).rsplit('_', 1)[1])
                    if c and str(c).rsplit('_', 1)[-1].isdigit() else None
                    for c in row]
            continue
        teryt = str(row[0]).zfill(4)
        for rok, wartosc in zip(lata, row):
            if rok is not None and 2025 <= rok <= 2060 and wartosc:
                prognoza[teryt][rok] += int(wartosc)
    wb.close()
    return {t: dict(v) for t, v in prognoza.items()}


# ------------------------------------------------------------------ geometria
def wczytaj_geometrie():
    geo = json.loads((MAPA_DATA / 'powiaty_geo.json').read_text())
    patch = json.loads((ROOT / 'tools' / 'data-updater' /
                        'powiaty_geo_patch.json').read_text())
    for g in geo:
        if g['code'] in patch:  # tylko pierścień zewnętrzny, jak na mapie
            g['rings'] = [max(patch[g['code']], key=len)]
    assert len(geo) == 380
    assert len({json.dumps(g['rings']) for g in geo}) == 380, 'duplikaty geometrii'
    return geo


def proj(lon, lat):
    return ((lon - 14.1) * 52, (55.0 - lat) * 78)


def sciezka_svg(rings):
    czesci = []
    for ring in rings:
        step = max(2, -(-len(ring) // 120))
        pts = 'L'.join(f'{proj(x, y)[0]:.0f},{proj(x, y)[1]:.0f}'
                       for x, y in ring[::step])
        czesci.append(f'M{pts}Z')
    return ''.join(czesci)


def sasiedzi_z_geometrii(geo):
    """{kod: {kody sąsiadów}} - wspólna granica wg uproszczonych poligonów."""
    def P(p):
        return (p[0] * 0.62, p[1])  # skala lon ~cos(52°)

    segs = {}
    for g in geo:
        s = []
        for ring in g['rings']:
            pts = [P(p) for p in ring]
            s += list(zip(pts, pts[1:] + pts[:1]))
        segs[g['code']] = s
    THR, cell = 0.012, 0.05
    grid = collections.defaultdict(set)
    for code, ss in segs.items():
        for a, b in ss:
            for cx in range(int((min(a[0], b[0]) - THR) / cell),
                            int((max(a[0], b[0]) + THR) / cell) + 1):
                for cy in range(int((min(a[1], b[1]) - THR) / cell),
                                int((max(a[1], b[1]) + THR) / cell) + 1):
                    grid[(cx, cy)].add(code)
    pairs = set()
    for codes in grid.values():
        codes = sorted(codes)
        for i, a in enumerate(codes):
            for b in codes[i + 1:]:
                pairs.add((a, b))

    def pt_seg(p, a, b):
        vx, vy = b[0] - a[0], b[1] - a[1]
        wx, wy = p[0] - a[0], p[1] - a[1]
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / (vx * vx + vy * vy or 1e-12)))
        return math.hypot(wx - t * vx, wy - t * vy)

    def blisko(s1, s2):
        if (min(s1[0][0], s1[1][0]) - max(s2[0][0], s2[1][0]) > THR or
                min(s2[0][0], s2[1][0]) - max(s1[0][0], s1[1][0]) > THR or
                min(s1[0][1], s1[1][1]) - max(s2[0][1], s2[1][1]) > THR or
                min(s2[0][1], s2[1][1]) - max(s1[0][1], s1[1][1]) > THR):
            return False
        return min(pt_seg(s1[0], *s2), pt_seg(s1[1], *s2),
                   pt_seg(s2[0], *s1), pt_seg(s2[1], *s1)) < THR

    adj = collections.defaultdict(set)
    for a, b in pairs:
        if any(blisko(s1, s2) for s1 in segs[a] for s2 in segs[b]):
            adj[a].add(b)
            adj[b].add(a)

    def centroid(g):
        pts = [p for r in g['rings'] for p in r]
        return (sum(p[0] for p in pts) / len(pts),
                sum(p[1] for p in pts) / len(pts))

    def wewnatrz(pt, ring):
        x, y = pt
        c = False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    for g in geo:  # enklawy grodzkie: centroid miasta wewnątrz powiatu ziemskiego
        cen = centroid(g)
        for h in geo:
            if h is not g and any(wewnatrz(cen, r) for r in h['rings']):
                adj[g['code']].add(h['code'])
                adj[h['code']].add(g['code'])
    return adj


# ---------------------------------------------------------------------- top 3
def gminy_lokalne():
    """[(id gminy, nazwa, rodzaj, ludność 2025)] z cache mapy albo None."""
    pop_f, units_f = MAPA_DATA / 'bdl_pop2025.json', MAPA_DATA / 'bdl_units6.json'
    if not (pop_f.exists() and units_f.exists()):
        return None
    pop = json.loads(pop_f.read_text())
    units = {u['id']: u for u in json.loads(units_f.read_text())}
    return [(i, nazwa, units[i]['kind'], ludnosc)
            for i, (nazwa, ludnosc) in pop.items() if i in units]


def gminy_z_bdl(bdl):
    dane = bdl.by_variable(72305, 6, year=ROK)
    if not dane:
        return None
    return [(i, nazwa, i[-1], wartosci[ROK])
            for i, (nazwa, wartosci) in dane.items() if ROK in wartosci]


def top3_z_gmin(gminy, powiat):
    """Największe miasta (rodzaj 1 i 4) i gminy wiejskie (2) powiatu."""
    kandydaci = []
    for gid, nazwa, rodzaj, ludnosc in gminy:
        if gid[:9] + '000' != powiat['id_bdl'] or rodzaj not in ('1', '2', '4'):
            continue
        typ = 'gmina wiejska' if rodzaj == '2' else 'miasto'
        kandydaci.append({'nazwa': nazwa.replace(' - miasto', ''), 'typ': typ,
                          'ludnosc': ludnosc, 'rok': ROK,
                          'udzialPct': round(ludnosc / powiat['ludnosc_2025'] * 100, 1)})
    kandydaci.sort(key=lambda m: -m['ludnosc'])
    return kandydaci[:3]


def top3_z_nsp(bdl, powiaty, wojewodztwa_id):
    """Snapshot NSP 2021 (zmienna 1639616) per województwo; {id_bdl: top3}."""
    per_powiat = collections.defaultdict(list)
    for woj, woj_id in wojewodztwa_id.items():
        page, total = 0, None
        while total is None or page * 100 < total:
            data = bdl.get('data/localities/by-variable/1639616',
                           {'unit-parent-id': woj_id, 'year': 2021,
                            'format': 'json', 'page-size': 100, 'page': page})
            if data is None or 'results' not in data:
                return None
            total = data['totalRecords']
            for r in data['results']:
                wartosci = [v['val'] for v in r.get('values') or []
                            if int(v['year']) == 2021 and v.get('val') is not None]
                if wartosci:
                    gmina_id = r['id'].split('-')[0]
                    per_powiat[gmina_id[:9] + '000'].append((r['name'], wartosci[0]))
            page += 1
        print(f'  NSP 2021 {woj}: {total} miejscowości', flush=True)
    wynik = {}
    for p in powiaty:
        lista = sorted(per_powiat.get(p['id_bdl'], []), key=lambda m: -m[1])[:3]
        if lista:
            wynik[p['id_bdl']] = [
                {'nazwa': nazwa, 'typ': 'miejscowość statystyczna',
                 'ludnosc': ludnosc, 'rok': 2021,
                 'udzialPct': round(ludnosc / p['ludnosc_2025'] * 100, 1)}
                for nazwa, ludnosc in lista]
    return wynik if len(wynik) >= 300 else None


# ----------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--offline', action='store_true',
                    help='nie pytaj API BDL, tylko cache i dane lokalne')
    ap.add_argument('--nsp', action='store_true',
                    help='pobierz snapshot NSP 2021 miejscowości (ok. 430 zapytań)')
    args = ap.parse_args()
    dzis = datetime.date.today().isoformat()
    bdl = Bdl(offline=args.offline)

    wskazniki = json.loads((ROOT / 'tools' / 'powiaty' /
                            'wskazniki_powiatow.json').read_text())['powiaty']
    lokalne = {(x['nazwa'], x['wojewodztwo']): x['slug'] for x in
               json.loads((ROOT / 'src' / 'data' / 'lokalne-powiaty.json').read_text())}
    mapa = json.loads((ROOT / 'public' / 'mapa' / 'data.json').read_text())
    geo = wczytaj_geometrie()
    geo_by_key = {(g['name'], g['voivodeship']): g for g in geo}
    prognoza = wczytaj_prognoze()
    assert len(wskazniki) == 380 and len(lokalne) == 380 and len(prognoza) == 380

    # poprzedni plik kart = ziarno dla prototypów (pełna seria, dzielnice
    # Warszawy, top 3 NSP hrubieszowskiego), gdyby BDL było niedostępne
    seed = {}
    stary = ROOT / 'src' / 'data' / 'powiaty-karty.json'
    if stary.exists():
        seed = {p['slug']: p for p in json.loads(stary.read_text())['powiaty']}

    powiaty = []
    for p in wskazniki:
        klucz = (p['nazwa'], p['wojewodztwo'])
        g = geo_by_key[klucz]
        powiaty.append({**p, 'slug': lokalne[klucz], 'teryt': g['code'],
                        'grodzki': g['code'][2:] >= '61', 'geo': g})
    by_slug = {p['slug']: p for p in powiaty}
    by_id = {p['id_bdl']: p for p in powiaty}
    assert len(by_slug) == 380

    # --- 1. seria ludności 2015-2025 z BDL (4 zapytania) -------------------
    seria_bdl = bdl.by_variable(72305, 5)
    serie, seria_pelna = {}, False
    if seria_bdl:
        for uid, (_nazwa, wartosci) in seria_bdl.items():
            if uid in by_id and all(y in wartosci for y in range(2015, 2026)):
                serie[uid] = [[y, wartosci[y]] for y in range(2015, 2026)]
        seria_pelna = len(serie) == 380
    if not seria_pelna:
        uwaga(f'Pełna seria ludności 2015-2025 z BDL niedostępna '
              f'({len(serie)}/380 powiatów) - karty mają punkty 2015 i 2025, '
              f'prototypy zachowują pełną serię z poprzedniego pliku.')

    # --- 2. brakujące wskaźniki prototypu (12 zapytań) ----------------------
    wartosci_powiatow = {}  # zmienna -> {id_bdl: wartość 2025}
    for pole, var, *_ in WSKAZNIKI:
        if pole:
            wartosci_powiatow[var] = {p['id_bdl']: p[pole] for p in powiaty}
    for pole, var, etykieta, *_ in WSKAZNIKI:
        if pole:
            continue
        dane = bdl.by_variable(var, 5, year=ROK)
        if dane:
            wart = {uid: w[ROK] for uid, (_n, w) in dane.items()
                    if uid in by_id and ROK in w}
            if len(wart) == 380:
                wartosci_powiatow[var] = wart
                continue
        uwaga(f'Wskaźnik „{etykieta}” (BDL {var}) niedostępny dla 380 '
              f'powiatów - pominięty konsekwentnie we wszystkich kartach.')
    aktywne = [w for w in WSKAZNIKI if w[1] in wartosci_powiatow]

    # --- 3. województwa i Polska (16 zapytań) -------------------------------
    woj_bdl, polska_bdl, wojewodztwa_id = {}, {}, {}
    for _pole, var, *_ in aktywne:
        dane2 = bdl.by_variable(var, 2, year=ROK)
        if dane2:
            for uid, (nazwa, w) in dane2.items():
                woj = VOIVODESHIPS.get(uid[:4])
                if woj and ROK in w:
                    woj_bdl.setdefault(var, {})[woj] = w[ROK]
                    wojewodztwa_id[woj] = uid
        dane0 = bdl.by_variable(var, 0, year=ROK)
        if dane0:
            for _uid, (_n, w) in dane0.items():
                if ROK in w:
                    polska_bdl[var] = w[ROK]
    woj_exact = all(len(woj_bdl.get(var, {})) == 16 for _p, var, *_ in aktywne)
    if not woj_exact:
        uwaga('Wartości wojewódzkie wskaźników z BDL (unit-level=2) '
              'niedostępne - wynagrodzenie z src/data/wojewodztwa.json, '
              'pozostałe średnie ważone ludnością powiatów (bezrobocie '
              'oszacowane z liczby bezrobotnych); Polska z prototypu karty.')

    pensje_woj = {x['name'].lower(): x['wage'] for x in
                  json.loads((ROOT / 'src' / 'data' /
                              'wojewodztwa.json').read_text())['voivodeships']}
    bezrobotni = {(n, w): c for n, w, c in mapa['unemployed']['powiaty']}

    def wartosc_woj(var, woj):
        if woj in woj_bdl.get(var, {}):
            return woj_bdl[var][woj]
        if var == 64428 and woj in pensje_woj:
            return pensje_woj[woj]
        ps = [p for p in powiaty if p['wojewodztwo'] == woj]
        if var == 60270:  # stopa: suma bezrobotnych / suma aktywnych (szacunek)
            num = sum(bezrobotni[(p['nazwa'], woj)] for p in ps)
            den = sum(bezrobotni[(p['nazwa'], woj)] /
                      (wartosci_powiatow[var][p['id_bdl']] / 100) for p in ps)
            return round(num / den * 100, 1)
        return round(sum(wartosci_powiatow[var][p['id_bdl']] * p['ludnosc_2025']
                         for p in ps) / sum(p['ludnosc_2025'] for p in ps), 2)

    def wartosc_polska(var):
        return polska_bdl.get(var, POLSKA_FALLBACK[var])

    # --- 4. top 3 miejscowości ----------------------------------------------
    top3_nsp = None
    if (args.nsp or os.environ.get('GUS_API_KEY')) and not bdl.zablokowany:
        if len(wojewodztwa_id) == 16:
            top3_nsp = top3_z_nsp(bdl, powiaty, wojewodztwa_id)
        else:
            uwaga('NSP 2021: brak id województw z BDL (unit-level=2) - pomijam.')
    gminy = gminy_lokalne() or gminy_z_bdl(bdl)
    if top3_nsp is None:
        uwaga('Top 3 miejscowości: snapshot NSP 2021 (zmienna 1639616, ok. 430 '
              'zapytań) niedostępny - pokazuję największe miasta i gminy '
              'wiejskie z ludności gmin 2025 (BDL 72305), z zaznaczeniem '
              'w top3Notka. Miasta na prawach powiatu: samo miasto 100%.')
    assert gminy, 'Brak ludności gmin (cache mapy ani BDL) - nie ma top 3.'

    # --- rankingi, bliźniaki, sąsiedzi, prognoza ----------------------------
    def rankingi(wartosci):
        """{id_bdl: miejsce od najwyższej wartości} (remisy = to samo miejsce)."""
        return {uid: 1 + sum(1 for v in wartosci.values() if v > wart)
                for uid, wart in wartosci.items()}

    rank_wsk = {var: rankingi(wartosci_powiatow[var]) for _p, var, *_ in aktywne}
    rank_ludnosc = rankingi({p['id_bdl']: p['ludnosc_2025'] for p in powiaty})
    zmiany = {p['id_bdl']: p['zmiana_ludnosci_2015_2025_pct'] for p in powiaty}
    rank_wzrost = rankingi(zmiany)
    rank_ubytek = rankingi({k: -v for k, v in zmiany.items()})
    polska_zmiana = round((sum(p['ludnosc_2025'] for p in powiaty) /
                           sum(p['ludnosc_2015'] for p in powiaty) - 1) * 100, 1)

    prog_pct = {}
    for p in powiaty:
        pr = prognoza[p['teryt']]
        prog_pct[p['id_bdl']] = (pr[2050] / pr[2025] - 1) * 100
    rank_prog = rankingi({k: -v for k, v in prog_pct.items()})
    rosnace = sum(1 for v in prog_pct.values() if v > 0)

    def prog_pct_grupy(ps):
        return (sum(prognoza[p['teryt']][2050] for p in ps) /
                sum(prognoza[p['teryt']][2025] for p in ps) - 1) * 100

    polska_prog_pct = prog_pct_grupy(powiaty)
    woj_prog_pct = {woj: prog_pct_grupy([p for p in powiaty
                                         if p['wojewodztwo'] == woj])
                    for woj in {p['wojewodztwo'] for p in powiaty}}

    pola_blizniaka = ['zmiana_ludnosci_2015_2025_pct', 'wynagrodzenie',
                      'bezrobocie', 'poprodukcyjni_pct',
                      'przyrost_naturalny_1000', 'saldo_migracji_1000']
    stats = {f: (statistics.mean(p[f] for p in powiaty),
                 statistics.pstdev(p[f] for p in powiaty))
             for f in pola_blizniaka}

    def blizniacy(p):
        def dist(q):
            return math.sqrt(sum(((q[f] - p[f]) / stats[f][1]) ** 2
                                 for f in pola_blizniaka))
        return sorted((q for q in powiaty if q is not p), key=dist)[:3], dist

    adj = sasiedzi_z_geometrii(geo)
    geo_by_code = {g['code']: g for g in geo}
    slug_by_code = {p['teryt']: p['slug'] for p in powiaty}
    kobiety = {x['name']: x['diff'] for x in mapa['society']}

    # --- wspólne tło mini-mapy ----------------------------------------------
    tlo_dir = ROOT / 'public' / 'lokalne'
    tlo_dir.mkdir(parents=True, exist_ok=True)
    tlo = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 480">'
           '<style>path{fill:#e8eef7;stroke:#fff;stroke-width:.6}</style>' +
           ''.join(f'<path d="{sciezka_svg(g["rings"])}"/>' for g in geo) +
           '</svg>\n')
    (tlo_dir / 'powiaty-tlo.svg').write_text(tlo)

    # --- karty ---------------------------------------------------------------
    karty = []
    for p in sorted(powiaty, key=lambda x: x['slug']):
        slug, woj = p['slug'], p['wojewodztwo']
        nazwa_pelna = p['nazwa'] if p['grodzki'] else f"Powiat {p['nazwa']}"
        zmiana_pct = round(p['zmiana_ludnosci_2015_2025_pct'], 1)
        if p['zmiana_ludnosci_2015_2025_pct'] < 0:
            zmiana_ranking = rank_ubytek[p['id_bdl']]
            zmiana_opis = ('najszybszy ubytek ludności spośród 380 powiatów '
                           'w Polsce' if zmiana_ranking == 1 else
                           f'{zmiana_ranking}. największy ubytek ludności '
                           f'spośród 380 powiatów')
        else:
            zmiana_ranking = rank_wzrost[p['id_bdl']]
            zmiana_opis = ('najszybszy wzrost ludności spośród 380 powiatów '
                           'w Polsce' if zmiana_ranking == 1 else
                           f'{zmiana_ranking}. miejsce pod względem wzrostu '
                           f'ludności spośród 380 powiatów')
        pr = prognoza[p['teryt']]
        p2050_pct = round(prog_pct[p['id_bdl']], 1)
        if prog_pct[p['id_bdl']] < 0:
            prog_notka = (f"{rank_prog[p['id_bdl']]}. największy spadek spośród "
                          f"380 powiatów; Polska {znak(polska_prog_pct)}%, "
                          f"{woj} {znak(woj_prog_pct[woj])}%. "
                          f"Rośnie tylko {rosnace} powiatów w kraju.")
        else:
            prog_notka = (f"Jeden z {rosnace} powiatów, które według GUS będą "
                          f"rosnąć do 2050 roku, przy zmianie Polski "
                          f"{znak(polska_prog_pct)}% i województwa "
                          f"{znak(woj_prog_pct[woj])}%.")
        szczyt_rok = max(pr, key=lambda y: pr[y])
        if 2025 < szczyt_rok < 2060 and pr[szczyt_rok] > pr[2025]:
            prog_notka += (f" Szczyt ok. {szczyt_rok} r. "
                           f"({fmt(pr[szczyt_rok])}), potem spadek.")

        wskazniki_karty = [{
            'etykieta': etykieta, 'jednostka': jednostka,
            'wartosc': wartosci_powiatow[var][p['id_bdl']],
            'ranking': rank_wsk[var][p['id_bdl']], 'rankingRazem': 380,
            'wojewodztwoWartosc': wartosc_woj(var, woj),
            'polskaWartosc': wartosc_polska(var),
            'miejscaPoPrzecinku': dec,
        } for _pole, var, etykieta, jednostka, dec in aktywne]

        bliz, dist = blizniacy(p)

        def wpis_blizniaka(q):
            return {'nazwa': q['nazwa'], 'wojewodztwo': q['wojewodztwo'],
                    'slug': q['slug'], 'odleglosc': round(dist(q), 3),
                    'wskazniki': {
                        'zmianaPct': round(q['zmiana_ludnosci_2015_2025_pct'], 1),
                        'wynagrodzenie': q['wynagrodzenie'],
                        'bezrobocie': q['bezrobocie'],
                        'poprodukcyjniPct': q['poprodukcyjni_pct'],
                        'przyrostNaturalny': q['przyrost_naturalny_1000'],
                        'saldoMigracji': q['saldo_migracji_1000']}}

        b0 = bliz[0]
        blizniak_notka = (
            f"pensja różni się o {fmt(abs(b0['wynagrodzenie'] - p['wynagrodzenie']))} zł, "
            f"bezrobocie o {pl(abs(b0['bezrobocie'] - p['bezrobocie']))} p.p., "
            f"zmiana ludności {znak(b0['zmiana_ludnosci_2015_2025_pct'])}% wobec "
            f"{znak(p['zmiana_ludnosci_2015_2025_pct'])}%.")

        sasiedzi = [{'nazwa': geo_by_code[c]['name'],
                     'wojewodztwo': geo_by_code[c]['voivodeship'],
                     'slug': slug_by_code[c]}
                    for c in sorted(adj[p['teryt']],
                                    key=lambda c: geo_by_code[c]['name'])]

        # top 3
        ziarno = seed.get(slug, {})
        if p['grodzki'] and any(m.get('typ') == 'dzielnica'
                                for m in ziarno.get('top3', [])):
            top3, top3_etykieta, top3_notka = (ziarno['top3'],
                                               ziarno['top3Etykieta'],
                                               ziarno['top3Notka'])
        elif p['grodzki']:
            top3 = [{'nazwa': p['nazwa'], 'typ': 'miasto na prawach powiatu',
                     'ludnosc': p['ludnosc_2025'], 'rok': ROK, 'udzialPct': 100.0}]
            top3_etykieta = 'Miasto na prawach powiatu'
            top3_notka = (f"{p['nazwa']} jest miastem na prawach powiatu — cała "
                          f"ludność powiatu to ludność miasta. Podziału na "
                          f"dzielnice i osiedla tu nie pokazujemy: GUS nie "
                          f"publikuje go jednolicie dla wszystkich miast.")
        elif top3_nsp and p['id_bdl'] in top3_nsp:
            top3 = top3_nsp[p['id_bdl']]
            top3_etykieta = 'Największe miejscowości powiatu'
            top3_notka = ('Miejscowości statystyczne ze spisu NSP 2021 (GUS BDL, '
                          'zmienna 1639616, stan 31.03.2021); rocznej ludności '
                          'wsi GUS nie publikuje. Udział liczony wobec ludności '
                          'powiatu z 2025 r.')
        elif any(m.get('typ', '').startswith('wieś')
                 for m in ziarno.get('top3', [])):
            top3, top3_etykieta, top3_notka = (ziarno['top3'],
                                               ziarno['top3Etykieta'],
                                               ziarno['top3Notka'])
        else:
            top3 = top3_z_gmin(gminy, p)
            top3_etykieta = 'Największe miasta i gminy powiatu'
            top3_notka = ('Rocznej ludności wsi GUS nie publikuje, a snapshot '
                          'miejscowości NSP 2021 czeka na pobranie z API BDL — '
                          'tymczasowo pokazujemy największe miasta i gminy '
                          'wiejskie (ludność 2025, GUS BDL 72305, poziom gmin). '
                          'Gmina wiejska to kilka–kilkanaście wsi, więc jej '
                          'ludność jest wyższa niż ludność największej wsi.')

        seria = serie.get(p['id_bdl'])
        if seria is None and len(ziarno.get('seriaLudnosci', [])) > 2:
            seria = ziarno['seriaLudnosci']
        if seria is None:
            seria = [[2015, p['ludnosc_2015']], [2025, p['ludnosc_2025']]]

        dodatkowe = (f"Bezrobotnych zarejestrowanych było ok. "
                     f"{fmt(bezrobotni[(p['nazwa'], woj)])} (koniec listopada "
                     f"2026, GUS; liczba zaokrąglona do 100).")
        if p['grodzki'] and p['nazwa'] in kobiety:
            diff = kobiety[p['nazwa']]
            if diff > 0:
                dodatkowe += (f" W wieku 16–45 lat kobiety przeważają nad "
                              f"mężczyznami o {fmt(diff)} osób (mapa "
                              f"Kobiety–Mężczyźni, 2025).")
            elif diff < 0:
                dodatkowe += (f" W wieku 16–45 lat mężczyźni przeważają nad "
                              f"kobietami o {fmt(diff)} osób (mapa "
                              f"Kobiety–Mężczyźni, 2025).")
        if not woj_exact:
            dodatkowe += (' Wartości dla województwa: wynagrodzenie z BDL, '
                          'pozostałe wskaźniki jako średnie ważone powiatów '
                          '(przybliżenie do czasu pobrania z BDL).')

        zrodla = ('GUS Bank Danych Lokalnych (zmienne ' +
                  ', '.join(str(var) for _p, var, *_ in aktywne) +
                  f'; dane {ROK}, wskaźniki powiatowe pobrane 29.12.2026), '
                  'prognoza ludności GUS 2023–2060 (tabela zbiorcza, suma po '
                  'płci i wieku), geometria powiatów OpenStreetMap/'
                  'geoBoundaries (ODbL). Wynagrodzenie wg siedziby pracodawcy, '
                  'podmioty powyżej 9 pracujących. Sąsiedzi wyznaczeni '
                  'z geometrii granic (styki wyłącznie punktowe mogą być '
                  'pominięte).')
        if len(seria) < 11:
            zrodla += (' Seria ludności ograniczona do lat 2015 i 2025 — pełna '
                       'seria roczna czeka na pobranie z BDL (limit API).')

        karty.append({
            'slug': slug,
            'nazwa': p['nazwa'],
            'nazwaPelna': nazwa_pelna,
            'typ': 'miasto na prawach powiatu' if p['grodzki'] else 'powiat',
            'wojewodztwo': woj,
            'wojewodztwoSlug': slugify(woj),
            'teryt': p['teryt'],
            'ludnosc': p['ludnosc_2025'],
            'ludnoscRok': ROK,
            'ludnosc2015': p['ludnosc_2015'],
            'zmianaOsoby': p['ludnosc_2025'] - p['ludnosc_2015'],
            'zmianaPct': zmiana_pct,
            'zmianaRanking': zmiana_ranking,
            'zmianaRankingOpis': zmiana_opis,
            'polskaZmianaPct': polska_zmiana,
            'kpiNotka': (f"{rank_ludnosc[p['id_bdl']]}. miejsce z 380 powiatów"
                         + (' (najwięcej mieszkańców)'
                            if rank_ludnosc[p['id_bdl']] == 1 else '')),
            'seriaLudnosci': seria,
            'prognozaGus': [[y, pr[y]] for y in range(2025, 2061, 5)],
            'prognoza2050': pr[2050],
            'prognoza2050Pct': p2050_pct,
            'prognozaRanking': rank_prog[p['id_bdl']],
            'prognozaNotka': prog_notka,
            'wskazniki': wskazniki_karty,
            'top3Etykieta': top3_etykieta,
            'top3': top3,
            'top3Notka': top3_notka,
            'blizniak': wpis_blizniaka(bliz[0]),
            'najblizsze': [wpis_blizniaka(q) for q in bliz[1:]],
            'blizniakNotka': blizniak_notka,
            'sasiedzi': sasiedzi,
            'polozenie': (f"Miasto na prawach powiatu w województwie {woj[:-1]}m"
                          + (', stolica Polski.' if slug == 'warszawa' else '.')
                          if p['grodzki'] else f'Województwo {woj}.'),
            'dodatkowe': dodatkowe,
            'mapy': [
                {'etykieta': '📉 Wyludnianie powiatów', 'href': '/mapa/'},
                {'etykieta': '♀♂ Kobiety–Mężczyźni', 'href': '/mapa/'},
                {'etykieta': '👴 Starzenie się miast', 'href': '/mapa/'},
                {'etykieta': 'Artykuł o wyludnianiu',
                 'href': '/blog/ktore-powiaty-wyludniaja-sie-najszybciej/'},
            ],
            'miniMapa': {
                'viewBox': '0 0 560 480',
                'tloUrl': '/lokalne/powiaty-tlo.svg',
                'wyroznieniePath': sciezka_svg(p['geo']['rings']),
                'zrodloGeometrii': 'OpenStreetMap/geoBoundaries (ODbL), '
                                   'łatka OSM dla 20 powiatów',
            },
            'zrodla': zrodla,
        })

    # --- walidacja ------------------------------------------------------------
    assert len(karty) == 380
    assert len({k['slug'] for k in karty}) == 380
    slugi = {k['slug'] for k in karty}
    for k in karty:
        for pole in ('ludnosc', 'ludnosc2015', 'zmianaOsoby', 'zmianaPct',
                     'zmianaRanking', 'polskaZmianaPct', 'prognoza2050',
                     'prognoza2050Pct', 'prognozaRanking'):
            assert isinstance(k[pole], (int, float)) and k[pole] == k[pole], \
                (k['slug'], pole)
        assert 1 <= k['zmianaRanking'] <= 380
        assert 1 <= k['prognozaRanking'] <= 380
        assert k['seriaLudnosci'][0][0] == 2015 and k['seriaLudnosci'][-1][0] == 2025
        assert [y for y, _v in k['prognozaGus']] == list(range(2025, 2061, 5))
        assert k['blizniak']['slug'] != k['slug'] and k['blizniak']['slug'] in slugi
        assert len(k['najblizsze']) == 2
        assert k['sasiedzi'] and all(s['slug'] in slugi for s in k['sasiedzi'])
        assert 1 <= len(k['top3']) <= 3
        assert all(m['ludnosc'] > 0 and 0 < m['udzialPct'] <= 100
                   for m in k['top3'])
        for i in k['wskazniki']:
            assert i['wartosc'] is not None and i['wojewodztwoWartosc'] is not None
            assert i['polskaWartosc'] is not None
            assert 1 <= i['ranking'] <= 380 and i['rankingRazem'] == 380

    opis = (f'Karty 380 powiatów Dobre Liczby — jeden plik danych dla szablonu '
            f'src/pages/powiat/[slug].astro. Wygenerowane {dzis} przez '
            f'tools/data-updater/powiaty_karty.py (nie edytować ręcznie; '
            f'poprawka liczby = ponowne uruchomienie generatora). '
            f'Wskaźników w karcie: {len(aktywne)}. Zapytania BDL w tym '
            f'uruchomieniu: {bdl.zapytania} (z cache: {bdl.z_cache}).')
    if UWAGI:
        opis += ' Ograniczenia: ' + ' '.join(UWAGI)
    wynik = {'opis': opis, 'powiaty': karty}
    cel = ROOT / 'src' / 'data' / 'powiaty-karty.json'
    cel.write_text(json.dumps(wynik, ensure_ascii=False, indent=1) + '\n')

    rozmiar = cel.stat().st_size
    print(f'\nZapisano {cel.relative_to(ROOT)}: 380 kart, '
          f'{rozmiar / 1024:.0f} KB (średnio {rozmiar / 380 / 1024:.1f} KB/kartę)')
    print(f'Wspólne tło mini-mapy: public/lokalne/powiaty-tlo.svg, '
          f'{len(tlo) / 1024:.0f} KB (raz, cache przeglądarki)')
    print(f'Wskaźników w karcie: {len(aktywne)} '
          f'({", ".join(e for _p, _v, e, *_ in aktywne)})')
    print(f'BDL: zapytań {bdl.zapytania}, z cache {bdl.z_cache}, '
          f'zablokowany: {bdl.zablokowany}')
    print(f'Seria pełna: {seria_pelna}, top3 NSP: {top3_nsp is not None}, '
          f'województwa dokładne z BDL: {woj_exact}')


if __name__ == '__main__':
    main()
