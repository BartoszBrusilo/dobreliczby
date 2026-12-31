#!/usr/bin/env python3
"""Ranking miast -> src/data/ranking-miast.json (200 największych miast).

Wymiary (każdy punktowany 0-100 percentylowo wśród 200 miast; percentyl
jest odporny na skrajności typu Piastów 43 wydarzenia/10 tys. i na wymiary
z wieloma zerami, np. szkoły top 100):
  edukacja    szkoły średnie z top 100 Perspektyw 2026 (licea+technika,
              snapshot szkoly_top100.json, odświeżany raz w roku w styczniu)
              na 10 tys. mieszkańców w wieku 14-20 (GUS BDL, roczniki
              ogółem, zmienne 85-90 i 75961, poziom gmin, 2025)
  perspektywa seniorzy na 100 dzieci powiatu (public/mapa/data.json,
              sekcja seniors, GUS 60564; mniej = lepiej)
  wydarzenia  publiczne wydarzenia FB w promieniu 5 km na 10 tys.
              mieszkańców (data.json, sekcja fbEvents; brak = neutralne 50)
  biegi       uczestnicy biegów 2026 na 10 tys. mieszkańców (data.json,
              sekcja races; liczba biegów jako kontekst)
  druzyny     drużyny ligowe kobiet i mężczyzn na 100 tys. mieszkańców
              (data.json, teamsMen/teamsWomen)
  pensje      przeciętne wynagrodzenie brutto powiatu (GUS BDL 64428,
              tools/powiaty/wskazniki_powiatow.json; miasto grodzkie =
              własny powiat, pozostałe = powiat ziemski)
  bezrobocie  stopa bezrobocia rejestrowanego powiatu (GUS BDL 60270,
              mniej = lepiej)
  regon       podmioty REGON na 10 tys. mieszkańców powiatu (BDL 60530)
  dochody     dochody własne budżetu gminy na mieszkańca (BDL 76976, gmina)
  zlobki      miejsca w żłobkach i klubach dziecięcych na 100 dzieci
              do lat 3 w powiecie (BDL 1649860, w BDL na 1000 dzieci)
  lekarze     lekarze pracujący na 10 tys. mieszkańców powiatu (BDL 454186)
  przychodnie przychodnie na 10 tys. mieszkańców powiatu (BDL 395397)
  wypadki     wypadki drogowe na 10 tys. mieszkańców powiatu (BDL 471916,
              w BDL na 100 tys.; średnia 2023-2025; mniej = lepiej)
  samochody   samochody osobowe na 10 tys. mieszkańców powiatu (BDL 60533,
              w BDL na 1000; mniej = lepiej: komunikacja miejska)
  zielen      udział parków, zieleńców i zieleni osiedlowej w powierzchni
              ogółem powiatu % (BDL 395921)
  przestepczosc przestępstwa stwierdzone przez Policję na 1000 mieszkańców
              powiatu (BDL 398594, średnia 2022-2024, najnowszy rok 2024;
              mniej = lepiej)
  powietrze   średnioroczne PM2,5 µg/m³ (GIOŚ, statystyki roczne 2024,
              najnowszy rok w API; najbliższa stacja do centrum miasta,
              odległość w raw; mniej = lepiej)
  mieszkania  ile lat pensji brutto kosztuje 50 m²: mediana ceny m²
              powiatu (BDL 633677, 2025) x 50 / roczne wynagrodzenie
              powiatu; dla 17 miast NBP cena transakcyjna rynku wtórnego
              III kw. 2026 i dotychczasowa wartość (mniej = lepiej)
  przedszkola dzieci objęte wychowaniem przedszkolnym na 100 dzieci
              w wieku 3-5 lat w powiecie (BDL 1617168, %)
  rowerowe    drogi dla rowerów km na 10 tys. mieszkańców powiatu
              (BDL 288080 km / ludność powiatu 2025)
  restauracje lokale gastronomiczne (restauracje, kawiarnie, bary, puby;
              bez fast foodów) na 10 tys. mieszkańców powiatu
              (OpenStreetMap/Overpass, snapshot miesięczny
              osm_rekreacja.json; kompletność OSM jest nierówna,
              zwłaszcza w małych miastach, a ocen jakości bez płatnego
              API Google/Tripadvisor nie da się pobrać)
  kultura     kina + teatry + galerie handlowe (obrys co najmniej 1 ha)
              na 100 tys. mieszkańców powiatu (OSM; jeden wymiar, żeby
              rzadkie obiekty nie rozbijały rankingu, podliczby w karcie)
  studenci    studenci szkół wyższych jako % mieszkańców miasta
              (GUS, Szkolnictwo wyższe 2023/24, snapshot roczny
              uczelnie_gus.json; 116 ze 200 miast ma zero uczelni)
  komunikacja_publiczna
              przystanki autobusowe i tramwajowe na 10 tys.
              mieszkańców gminy (GUS BDL 1365258, gmina; gminy
              miejsko-wiejskie z jednostki gminy i jej ludności)
  drogi_as    odległość centrum miasta do najbliższego węzła autostrady
              lub drogi ekspresowej (OSM: węzły na drogach
              motorway/trunk; trunk obejmuje też część dwujezdniowych
              dróg krajowych; mniej = lepiej)
  kolej       odległość centrum miasta do najbliższej stacji lub
              przystanku kolejowego (OSM railway=station/halt bez metra;
              mniej = lepiej; liczba stacji w powiecie w karcie).
              Liczby połączeń kolejowych dziennie nie liczymy: jedyny
              kompletny rozkład GTFS (PKP PLK przez PolishTrainsGTFS)
              to plik ok. 216 MB z lustra społeczności, za ciężki do
              cotygodniowego workflow; API PLK wymaga własnego klucza.
  lotniska    indeks lotniczy: suma po 15 lotniskach pasażerskich
              (mln pasażerów w 2025 wg ULC / (odległość centrum
              miasta w km + 10)); bliskość i wielkość lotniska
              liczą się razem, więc Pruszków przy Okęciu (24,1 mln
              pasażerów) wypada wyżej niż Świdnik przy małym
              lotnisku lubelskim (0,47 mln). Stała 10 km chroni
              przed nieskończonością przy zerowej odległości
              i oddaje dojazd na samo lotnisko. Położenia lotnisk
              z OSM, pasażerowie ze snapshotu rocznego
              lotniska_ulc.json (ULC, odświeżany ręcznie po
              publikacji statystyk rocznych — nazwany wyjątek).
              Tylko polskie lotniska: zagraniczne (np. Berlin dla
              Szczecina) nie wchodzą, co zaniża miasta przygraniczne.
              Odległości w sekcji dojazdu liczymy w linii prostej
              od centrum miasta.
  sklepy      duże sklepy sieciowe (Biedronka, Dino, Lidl, Netto, Aldi,
              Kaufland, Auchan, Intermarché, E.Leclerc, Carrefour bez
              Express, Stokrotka, POLOmarket, Spar) na 10 tys.
              mieszkańców powiatu (OSM shop=supermarket/hypermarket,
              bez małych formatów convenience typu Żabka, Odido, ABC)

Sekcje: gospodarka (pensje, bezrobocie, regon, dochody, mieszkania),
rekreacja (wydarzenia, biegi, druzyny, restauracje, kultura), edukacja
i rodzina (edukacja, zlobki, przedszkola, studenci), zdrowie
i bezpieczeństwo (lekarze, przychodnie, wypadki, przestepczosc),
infrastruktura i jakość życia (samochody, zielen, perspektywa,
powietrze, rowerowe, sklepy) oraz dojazd i komunikacja
(komunikacja_publiczna, drogi_as, kolej, lotniska).

Gdy BDL zwróci limit 429, wymiary powiatowe i dochody pobierane są
z plików CSV Podziemia Analitycznego (dane GUS BDL, CC BY 4.0) jako
fallback; w cotygodniowym workflow działa klucz GUS i idzie BDL.

Miasto -> powiat: parentId jednostki gminnej BDL (units level=6, cache).
Wynik łączny = średnia punktów wymiarów (wagi ustawia użytkownik na stronie).

Cache odpowiedzi BDL: tools/data-updater/data/bdl_cache_ranking/ (nie
commitować). Klucz z env GUS_API_KEY; anonimowo pobranie roczników to
ok. 280 zapytań (7 zmiennych x 40 stron) i może uderzyć w limit 429 -
skrypt ponawia z pauzą i wznawia z cache. W cotygodniowym workflow działa
z kluczem. Walidacja: 200 miast, komplet wymiarów poza oznaczonymi brakami;
przy porażce plik wynikowy bez zmian.
"""
import collections
import csv
import io
import math
import datetime
import json
import os
import pathlib
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
MAPA = ROOT / 'public' / 'mapa' / 'data.json'
WSKAZNIKI = ROOT / 'tools' / 'powiaty' / 'wskazniki_powiatow.json'
SZKOLY = pathlib.Path(__file__).parent / 'szkoly_top100.json'
HOUSING = ROOT / 'src' / 'data' / 'housing.json'
OSM_SNAPSHOT = pathlib.Path(__file__).parent / 'osm_rekreacja.json'
UCZELNIE = pathlib.Path(__file__).parent / 'uczelnie_gus.json'
LOTNISKA_ULC = pathlib.Path(__file__).parent / 'lotniska_ulc.json'
CACHE = pathlib.Path(__file__).parent / 'data' / 'bdl_cache_ranking'
OUT = ROOT / 'src' / 'data' / 'ranking-miast.json'
BASE = 'https://bdl.stat.gov.pl/api/v1'
YEAR = 2025
AGE_VARS = [85, 86, 87, 88, 89, 90, 75961]  # ogółem, wiek 14..20


def fetch_json(url, cache_name):
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / cache_name
    if cached.exists():
        return json.loads(cached.read_text())
    headers = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl)'}
    if os.environ.get('GUS_API_KEY'):
        headers['X-ClientId'] = os.environ['GUS_API_KEY']
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
            cached.write_text(json.dumps(data, ensure_ascii=False))
            time.sleep(0.3)
            return data
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise
            wait = min(30 * (attempt + 1), 120)
            print(f'  HTTP {e.code}, czekam {wait}s…', flush=True)
            time.sleep(wait)


def age_14_20():
    """{id gminy: ludność 14-20} z BDL (7 zmiennych, poziom gmin)."""
    total = collections.Counter()
    for var in AGE_VARS:
        page, seen = 0, 0
        while True:
            params = urllib.parse.urlencode(
                {'unit-level': 6, 'year': YEAR, 'format': 'json',
                 'page-size': 100, 'page': page})
            data = fetch_json(f'{BASE}/data/by-variable/{var}?{params}',
                              f'var{var}-p{page}.json')
            for r in data['results']:
                if r['values'] and r['values'][0].get('val') is not None:
                    total[r['id']] += r['values'][0]['val']
                    seen += 1
            if (page + 1) * 100 >= data['totalRecords']:
                break
            page += 1
        print(f'  zmienna {var}: {seen} gmin')
    return total


def city_powiat():
    """{id gminy: id powiatu} z listy jednostek BDL poziomu gmin."""
    parent, page = {}, 0
    while True:
        params = urllib.parse.urlencode(
            {'level': 6, 'format': 'json', 'page-size': 100, 'page': page})
        data = fetch_json(f'{BASE}/units?{params}', f'units6-p{page}.json')
        for u in data['results']:
            parent[u['id']] = u['parentId']
        if (page + 1) * 100 >= data['totalRecords']:
            break
        page += 1
    return parent



WOJ_TERYT = {'dolnośląskie': '02', 'kujawsko-pomorskie': '04',
             'lubelskie': '06', 'lubuskie': '08', 'łódzkie': '10',
             'małopolskie': '12', 'mazowieckie': '14', 'opolskie': '16',
             'podkarpackie': '18', 'podlaskie': '20', 'pomorskie': '22',
             'śląskie': '24', 'świętokrzyskie': '26',
             'warmińsko-mazurskie': '28', 'wielkopolskie': '30',
             'zachodniopomorskie': '32'}
# wymiar: (zmienna BDL, poziom, mnożnik do jednostki rankingu, slug CSV)
NEW_DIMS = {
    'regon': (60530, 5, 1, 'podmioty-regon-na-10tys-powiaty'),
    'zlobki': (1649860, 5, 0.1, 'miejsca-zlobki-powiaty'),
    'lekarze': (454186, 5, 1, 'lekarze-pracujacy-powiaty'),
    'przychodnie': (395397, 5, 1, 'przychodnie-na-10tys-powiaty'),
    'samochody': (60533, 5, 10, 'samochody-na-1000-powiaty'),
    'wypadki': (471916, 5, 0.1, 'wypadki-drogowe-na-100tys-powiaty'),
    'dochody': (76976, 6, 1, 'dochody-wlasne-gminy-na-mieszkanca-gminy'),
    'zielen': (395921, 5, 1, None),
    'przestepczosc': (398594, 5, 1, 'przestepstwa-na-1000-powiaty'),
    'przedszkola': (1617168, 5, 1, 'wychowanie-przedszkolne-powiaty'),
    'rowerowe_km': (288080, 5, 1, 'drogi-dla-rowerow-powiaty'),
    'mediana_m2': (633677, 5, 1, 'mediana-cen-mieszkan-powiaty'),
    'przystanki': (1365258, 6, 1, None),
    'ludnosc_gminy': (72305, 6, 1, None),
}
# wymiary uśredniane z 3 lat i ich lata (najnowszy dostępny rok wstecz)
MEAN_YEARS = {'wypadki': [YEAR - 2, YEAR - 1, YEAR],
              'przestepczosc': [YEAR - 3, YEAR - 2, YEAR - 1]}


def bdl_variable(var, level, years):
    """{id jednostki BDL: {rok: wartość}} dla zmiennej i poziomu."""
    out = {}
    page = 0
    while True:
        params = [('unit-level', level), ('format', 'json'),
                  ('page-size', 100), ('page', page)]
        params += [('year', y) for y in years]
        url = f'{BASE}/data/by-variable/{var}?' + urllib.parse.urlencode(params)
        data = fetch_json(url, f'var{var}-lvl{level}-p{page}.json')
        for r in data['results']:
            vals = {int(v['year']): v['val'] for v in r['values']
                    if v.get('val') is not None}
            if vals:
                out[r['id']] = vals
        if (page + 1) * 100 >= data['totalRecords']:
            break
        page += 1
    return out


def csv_fallback(slug, years):
    """{(kod TERYT, nazwa): {rok: wartość}} z CSV Podziemia Analitycznego
    (dane GUS BDL, CC BY 4.0)."""
    url = f'https://podziemieanalityczne.pl/dane/{slug}/csv'
    req = urllib.request.Request(
        url, headers={'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl)'})
    text = urllib.request.urlopen(req, timeout=120).read().decode('utf-8-sig')
    lines = [l for l in text.splitlines() if not l.startswith('#')]
    out = {}
    for r in csv.DictReader(io.StringIO('\n'.join(lines)), delimiter=';'):
        if int(r['Okres']) in years and r['Wartość']:
            out.setdefault((r['Kod'], r['Nazwa']), {})[int(r['Okres'])] = \
                float(r['Wartość'].replace(',', '.'))
    return out


def new_dim_values():
    """{wymiar: funkcja(miasto, powiat) -> wartość albo None}."""
    result = {}
    for dim, (var, level, mult, slug) in NEW_DIMS.items():
        years = MEAN_YEARS.get(dim, [YEAR, YEAR - 1])
        try:
            data = bdl_variable(var, level, years)
            print(f'  {dim}: BDL {var}, {len(data)} jednostek')
            def from_bdl(c, pow_, data=data, level=level, mult=mult,
                         years=years):
                uid = pow_['id_bdl'] if level == 5 else c['unitId']
                vals = data.get(uid)
                if not vals:
                    return None
                picked = [vals[y] for y in years if y in vals]
                if not picked:
                    return None
                value = (sum(picked) / len(picked) if len(years) > 2
                         else picked[0])
                return round(value * mult, 2)
            result[dim] = from_bdl
        except Exception as e:
            if not slug:
                print(f'  {dim}: BDL niedostępne ({e}), brak fallbacku')
                result[dim] = lambda c, pow_: None
                continue
            print(f'  {dim}: BDL niedostępne ({e}), fallback CSV {slug}')
            data = csv_fallback(slug, years)
            def from_csv(c, pow_, data=data, level=level, mult=mult,
                         years=years):
                if level == 5:
                    key = None
                    woj = WOJ_TERYT[pow_['wojewodztwo']]
                    for (kod, nazwa), vals in data.items():
                        if kod[:2] == woj and nazwa == pow_['nazwa']:
                            key = (kod, nazwa)
                            break
                    vals = data.get(key) if key else None
                else:
                    uid = c['unitId']
                    teryt = uid[2:4] + uid[7:9] + uid[9:12]
                    vals = next((v for (kod, _), v in data.items()
                                 if kod == teryt), None)
                if not vals:
                    return None
                picked = [vals[y] for y in years if y in vals]
                if not picked:
                    return None
                value = (sum(picked) / len(picked) if len(years) > 2
                         else picked[0])
                return round(value * mult, 2)
            result[dim] = from_csv
    return result


def pm25_stations():
    """[(lat, lon, średnia roczna PM2,5, nazwa stacji, miejscowość)]
    z API GIOŚ (statystyki roczne, najnowszy rok, kompletność >= 75%)."""
    stats_url = ('https://api.gios.gov.pl/pjp-api/v1/rest/statistics/'
                 'getStatisticsForPollutants?indicator=PM2,5&page=0&size=5000')
    stats = fetch_json(stats_url, 'gios-pm25-stats.json')['Lista statystyk']
    year = max(r['Rok'] for r in stats)
    meta, page = {}, 0
    while True:
        url = ('https://api.gios.gov.pl/pjp-api/v1/rest/metadata/stations'
               f'?page={page}&size=500')
        data = fetch_json(url, f'gios-stations-meta-p{page}.json')
        rows = data['Lista metadanych stacji pomiarowych']
        for s in rows:
            meta[s['Kod stacji']] = s
        if len(rows) < 500:
            break
        page += 1
    out = []
    for r in stats:
        if r['Rok'] != year or r['Kompletność [%]'] < 75:
            continue
        s = meta.get(r['Kod stacji'])
        if not s or not s.get('WGS84 φ N'):
            continue
        out.append((float(s['WGS84 φ N']), float(s['WGS84 λ E']),
                    r['Średnia [µg/m3]'], s['Nazwa stacji'],
                    s['Miejscowość']))
    print(f'  powietrze: GIOŚ PM2,5 {year}, {len(out)} stacji')
    return year, out


def nearest_pm25(coords, stations):
    """(wartość, odległość km, stacja, miejscowość) najbliższej stacji."""
    lat1, lon1 = map(math.radians, coords)
    best = None
    for lat, lon, val, name, town in stations:
        lat2, lon2 = map(math.radians, (lat, lon))
        h = (math.sin((lat2 - lat1) / 2) ** 2
             + math.cos(lat1) * math.cos(lat2)
             * math.sin((lon2 - lon1) / 2) ** 2)
        dist = 6371 * 2 * math.asin(math.sqrt(h))
        if best is None or dist < best[1]:
            best = (round(val, 1), round(dist, 1), name, town)
    return best



# --- OpenStreetMap: restauracje, kultura i handel, duże sklepy sieciowe ---
# Snapshot miesięczny (osm_rekreacja.json, commitowany): cotygodniowy
# workflow używa snapshotu, pobiera z Overpass tylko gdy ma ponad 30 dni.
# Liczenie w granicach powiatu (jak większość wymiarów), nie w promieniu
# od centrum: promień 5 km premiuje przedmieścia aglomeracji (Piastów
# łapałby restauracje Warszawy). Jakości restauracji nie liczymy: oceny
# Google Places (Enterprise, 20 USD/1000, 1000 darmowych/mies.) i
# Tripadvisor Terra (płatne po 1000 darmowych encji raz na konto) wymagają
# płatnego konta/klucza; Pyszne i Restaurant Guru nie mają publicznego API.
OSM_QUERIES = {
    'amenity': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
nwr["amenity"~"^(restaurant|cafe|bar|pub|cinema|theatre)$"](area.pl);
out center tags;""",
    'mall': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
nwr["shop"="mall"](area.pl);
out geom tags;""",
    'shop': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
nwr["shop"~"^(supermarket|hypermarket)$"](area.pl);
out center tags;""",
    'transport': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
nwr["railway"~"^(station|halt)$"](area.pl);
out center tags;""",
    # węzły tylko na autostradach i drogach ekspresowych (OSM
    # motorway/trunk; trunk obejmuje też część dwujezdniowych DK)
    'wezly': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
way["highway"~"^(motorway|trunk)$"](area.pl)->.drogi;
node(w.drogi)["highway"="motorway_junction"];
out;""",
    # lotniska z regularnym ruchem pasażerskim (ULC, przegląd raz w roku)
    'lotniska': """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
nwr["aeroway"="aerodrome"]["iata"~"^(WAW|WMI|KRK|GDN|WRO|POZ|KTW|RZE|SZZ|BZG|LUZ|LCJ|SZY|RDO|IEG)$"](area.pl);
out center tags;""",
}
OSM_ENDPOINTS = ['https://overpass-api.de/api/interpreter',
                 'https://overpass.kumi.systems/api/interpreter']
# duże sieci spożywcze; małe formaty convenience (Żabka, Carrefour
# Express, Odido, ABC, Lewiatan, Groszek, Delikatesy Centrum) poza listą
BIG_CHAINS = ('biedronka', 'jeronimo martins', 'dino', 'lidl', 'netto',
              'aldi', 'kaufland', 'auchan', 'intermarch', 'leclerc',
              'carrefour', 'stokrotka', 'polomarket', 'spar')
MALL_MIN_AREA_M2 = 10000  # obrys co najmniej 1 ha = duża galeria


def _norm(text):
    return unicodedata.normalize('NFKD', (text or '').lower()) \
        .encode('ascii', 'ignore').decode()


def _fetch_overpass(query):
    body = urllib.parse.urlencode({'data': query}).encode()
    last = None
    for endpoint in OSM_ENDPOINTS:
        try:
            req = urllib.request.Request(
                endpoint, data=body,
                headers={'User-Agent':
                         'DobreLiczby/1.0 (https://dobreliczby.pl)'})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - próbujemy drugi endpoint
            last = e
            print(f'  Overpass {endpoint}: {e}', file=sys.stderr)
    raise RuntimeError(f'Overpass niedostępny: {last}')


def _ring_area_m2(geom):
    if not geom or len(geom) < 3:
        return 0
    lat0 = math.radians(geom[0]['lat'])
    pts = [(math.radians(g['lon']) * 6371000 * math.cos(lat0),
            math.radians(g['lat']) * 6371000) for g in geom]
    return abs(sum(x1 * y2 - x2 * y1
                   for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


def _osm_points():
    """[(lat, lon, kategoria)] po filtrach i deduplikacji dubli node/way."""
    points = []
    for kind, query in OSM_QUERIES.items():
        data = _fetch_overpass(query)
        for el in data['elements']:
            tags = el.get('tags', {})
            if any(k.startswith(('disused:', 'abandoned:', 'construction:'))
                   for k in tags):
                continue
            name = tags.get('name', '')
            if kind == 'amenity':
                cat = tags.get('amenity')
                if cat in ('cinema', 'theatre') and not name:
                    continue  # bez nazwy to zwykle część budynku
            elif kind == 'mall':
                cat = 'mall'
                area = 0
                if el['type'] == 'way':
                    area = _ring_area_m2(el.get('geometry'))
                elif el['type'] == 'relation':
                    area = sum(_ring_area_m2(m.get('geometry'))
                               for m in el.get('members', [])
                               if m.get('role') == 'outer')
                if area < MALL_MIN_AREA_M2:
                    continue
            elif kind == 'transport':
                if tags.get('railway') in ('station', 'halt'):
                    if tags.get('station') in ('subway', 'light_rail',
                                               'monorail'):
                        continue
                    cat = 'stacja'
                else:
                    continue
            elif kind == 'wezly':
                cat = 'wezel'
            elif kind == 'lotniska':
                cat = 'lotnisko'
            else:  # shop
                brand = _norm(tags.get('brand') or tags.get('operator')
                              or name)
                if 'carrefour express' in brand:
                    continue
                if not any(chain in brand for chain in BIG_CHAINS):
                    continue
                cat = 'sklep'
            if el['type'] == 'node':
                lat, lon = el.get('lat'), el.get('lon')
            elif el.get('center'):
                lat, lon = el['center']['lat'], el['center']['lon']
            elif el.get('geometry'):
                geom = el['geometry']
                lat = sum(g['lat'] for g in geom) / len(geom)
                lon = sum(g['lon'] for g in geom) / len(geom)
            elif el.get('members'):
                pts = [g for m in el['members'] for g in m.get('geometry', [])]
                if not pts:
                    continue
                lat = sum(g['lat'] for g in pts) / len(pts)
                lon = sum(g['lon'] for g in pts) / len(pts)
            else:
                continue
            if lat is None or lon is None:
                continue
            points.append({'lat': lat, 'lon': lon, 'cat': cat,
                           'name': _norm(name),
                           'label': name,
                           'ref': tags.get('ref') or tags.get('iata') or ''})
    # dedupe: ta sama kategoria i nazwa w promieniu 60 m (node + way),
    # bez nazwy w promieniu 25 m; siatka 0,001 stopnia dla szybkości
    kept, grid = [], {}
    for p in sorted(points, key=lambda x: -len(x['name'])):
        cell = (round(p['lat'] * 1000), round(p['lon'] * 1000))
        dup = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grid.get((cell[0] + dx, cell[1] + dy), []):
                    if q['cat'] != p['cat']:
                        continue
                    dist = math.hypot((p['lat'] - q['lat']) * 111000,
                                      (p['lon'] - q['lon']) * 70000)
                    if p['cat'] == 'lotnisko' and p['ref'] == q['ref']:
                        dup = True
                        break
                    if dist < 25 or (p['name'] and p['name'] == q['name']
                                     and dist < 60):
                        dup = True
                        break
                if dup:
                    break
            if dup:
                break
        if not dup:
            kept.append(p)
            grid.setdefault(cell, []).append(p)
    return kept


def _snap_transport(snap):
    return snap.get('wezly', []), snap.get('stacje', []), snap.get('lotniska', [])


def osm_rekreacja():
    """{(nazwa powiatu, województwo): {kategoria: liczba}}, data,
    węzły A/S, stacje kolejowe i lotniska (listy punktów do odległości).
    Snapshot miesięczny; przy porażce pobrania zostaje poprzedni.
    Geometria powiatów ZAWSZE naprawiona z public/mapa/index.html
    (POWIATY): powiaty_geo.json spoza repo ma 10 par powiatów o tej
    samej nazwie z identycznymi pierścieniami i snapshot liczony nim
    gubił 10 powiatów (wykryte 2026-12-30 przy dziale Handel)."""
    force = os.environ.get('RANKING_OSM_FORCE') == '1'
    if OSM_SNAPSHOT.is_file() and not force:
        snap = json.loads(OSM_SNAPSHOT.read_text())
        age = (datetime.date.today()
               - datetime.date.fromisoformat(snap['updated'])).days
        if age < 30 and snap.get('wezly'):
            print(f"  OSM: snapshot z {snap['updated']} ({age} dni)")
            return ({(k.split('|')[0], k.split('|')[1]): v
                     for k, v in snap['powiaty'].items()},
                    snap['updated'], *_snap_transport(snap))
    try:
        import mcdonalds_locations as geo
        try:
            powiaty, geo_path = geo.load_powiaty_from_map_html()
            for x in powiaty:
                lons = [pt[0] for ring in x['rings'] for pt in ring]
                lats = [pt[1] for ring in x['rings'] for pt in ring]
                x['_bbox'] = (min(lons), min(lats), max(lons), max(lats))
        except Exception:
            powiaty, geo_path = geo.load_powiaty(None)
        print(f'  OSM: geometria {geo_path}')
        points = _osm_points()
    except Exception as e:  # noqa: BLE001
        if OSM_SNAPSHOT.is_file():
            print(f'  OSM: pobranie nieudane ({e}), zostaje snapshot',
                  file=sys.stderr)
            snap = json.loads(OSM_SNAPSHOT.read_text())
            return ({(k.split('|')[0], k.split('|')[1]): v
                     for k, v in snap['powiaty'].items()},
                    snap['updated'], *_snap_transport(snap))
        raise
    counts = {}
    outside = 0
    for p in points:
        if p['cat'] in ('wezel', 'lotnisko'):
            continue
        hits = [x for x in powiaty
                if geo.point_in_powiat(p['lon'], p['lat'], x)]
        if hits:
            x = min(hits, key=lambda x: (x['_bbox'][2] - x['_bbox'][0])
                    * (x['_bbox'][3] - x['_bbox'][1]))
        else:  # uproszczone granice/wybrzeże: najbliższy bbox powiatu
            outside += 1
            def bbox_dist(x):
                dx = max(x['_bbox'][0] - p['lon'], 0, p['lon'] - x['_bbox'][2])
                dy = max(x['_bbox'][1] - p['lat'], 0, p['lat'] - x['_bbox'][3])
                return dx * dx + dy * dy
            x = min(powiaty, key=bbox_dist)
        key = (x['name'], x['voivodeship'])
        counts.setdefault(key, collections.Counter())[p['cat']] += 1
    totals = collections.Counter()
    for c in counts.values():
        totals.update(c)
    wezly = [[round(p['lat'], 5), round(p['lon'], 5), p['ref'], p['label']]
             for p in points if p['cat'] == 'wezel']
    stacje = [[round(p['lat'], 5), round(p['lon'], 5), p['label']]
              for p in points if p['cat'] == 'stacja']
    lotniska = [[round(p['lat'], 5), round(p['lon'], 5), p['ref'], p['label']]
                for p in points if p['cat'] == 'lotnisko']
    # walidacja anty-okrojenie: rzędy wielkości znane z OSM 2026-12
    expected = {'restaurant': 15000, 'cafe': 3000, 'cinema': 300,
                'theatre': 300, 'mall': 150, 'sklep': 6000, 'stacja': 1500}
    for cat, minimum in expected.items():
        if totals[cat] < minimum:
            raise RuntimeError(f'OSM {cat}: {totals[cat]} < {minimum}, '
                               'snapshot bez zmian')
    if len(counts) < 375 or len(wezly) < 300 or len(lotniska) < 13:
        raise RuntimeError(f'OSM: powiaty {len(counts)}, węzły {len(wezly)}, '
                           f'lotniska {len(lotniska)} — snapshot bez zmian')
    snap = {'updated': datetime.date.today().isoformat(),
            'source': 'OpenStreetMap (Overpass API), © autorzy '
                      'OpenStreetMap, licencja ODbL',
            'geometry': 'naprawiona geometria powiatów z '
                        'public/mapa/index.html (POWIATY)',
            'totals': dict(totals), 'outsidePolygons': outside,
            'wezly': wezly, 'stacje': stacje, 'lotniska': lotniska,
            'powiaty': {f'{k[0]}|{k[1]}': dict(v)
                        for k, v in sorted(counts.items())}}
    OSM_SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False),
                            encoding='utf-8')
    print(f"  OSM: pobrano {sum(totals.values())} obiektów {dict(totals)}, "
          f"powiatów {len(counts)}, węzłów {len(wezly)}, "
          f"lotnisk {len(lotniska)}, poza poligonami {outside}")
    return counts, snap['updated'], wezly, stacje, lotniska


def nearest_point(coords, points):
    """(odległość km w linii prostej, punkt) najbliższego punktu
    [lat, lon, ...] do centrum miasta."""
    lat1, lon1 = map(math.radians, coords)
    best = None
    for pt in points:
        lat2, lon2 = math.radians(pt[0]), math.radians(pt[1])
        h = (math.sin((lat2 - lat1) / 2) ** 2
             + math.cos(lat1) * math.cos(lat2)
             * math.sin((lon2 - lon1) / 2) ** 2)
        dist = 6371 * 2 * math.asin(math.sqrt(h))
        if best is None or dist < best[0]:
            best = (round(dist, 1), pt)
    return best


def airport_index(coords, lotniska, pasazerowie):
    """Indeks lotniczy miasta: suma po lotniskach mln pasażerów /
    (odległość km + 10). Zwraca (indeks, km, lotnisko) dla
    najbliższego lotniska; brak pasażerów dla kodu IATA = błąd,
    żeby snapshot ULC i lista OSM nie rozjechały się po cichu."""
    lat1, lon1 = map(math.radians, coords)
    total, best = 0.0, None
    for pt in lotniska:
        if pt[2] not in pasazerowie:
            raise RuntimeError(f'lotnisko {pt[2]} bez pasażerów ULC')
        lat2, lon2 = math.radians(pt[0]), math.radians(pt[1])
        h = (math.sin((lat2 - lat1) / 2) ** 2
             + math.cos(lat1) * math.cos(lat2)
             * math.sin((lon2 - lon1) / 2) ** 2)
        dist = 6371 * 2 * math.asin(math.sqrt(h))
        total += pasazerowie[pt[2]] / 1e6 / (dist + 10)
        if best is None or dist < best[0]:
            best = (round(dist, 1), pt)
    return round(total, 4), best[0], best[1]


def percentile_scores(values, higher_better=True):
    """Punkty 0-100: pozycja percentylowa, remisy = średnia pozycja.
    None (brak danych) = neutralne 50."""
    present = sorted((v, i) for i, v in enumerate(values) if v is not None)
    if not higher_better:
        present = present[::-1]
    scores = [50.0] * len(values)
    n = len(present)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and present[j + 1][0] == present[i][0]:
            j += 1
        avg_rank = (i + j) / 2  # 0 = najgorszy
        for k in range(i, j + 1):
            scores[present[k][1]] = round(100 * avg_rank / max(n - 1, 1), 1)
        i = j + 1
    return scores


def main():
    mapa = json.loads(MAPA.read_text())
    cities = mapa['society']
    if len(cities) != 200:
        raise RuntimeError(f'society: {len(cities)} miast zamiast 200')
    wskazniki = {p['id_bdl']: p for p in
                 json.loads(WSKAZNIKI.read_text())['powiaty']}
    seniors = {(p[0], p[1]): p[3] for p in mapa['seniors']['powiaty']}
    fb = {c[0]: c for c in mapa['fbEvents']['cities']}
    schools = collections.Counter(
        s['city'] for s in json.loads(SZKOLY.read_text())['schools'])
    teams = collections.Counter(
        t[0] for t in mapa['teamsMen'] + mapa['teamsWomen'])
    races = collections.Counter()
    runners = collections.Counter()
    for r in mapa['races']:
        races[r[2]] += 1
        runners[r[2]] += r[5] or 0

    print('Ludność 14-20 i powiaty miast z GUS BDL…')
    age = age_14_20()
    parent = city_powiat()
    print('Nowe wymiary z GUS BDL…')
    new_dims = new_dim_values()
    pm25_year, stations = pm25_stations()
    osm_counts, osm_updated, wezly, stacje, lotniska = osm_rekreacja()
    uczelnie = json.loads(UCZELNIE.read_text())
    ulc = json.loads(LOTNISKA_ULC.read_text())
    pasazerowie = {a['iata']: a['passengers'] for a in ulc['airports']}
    if len(pasazerowie) != 15 or sum(pasazerowie.values()) != \
            ulc['totalPassengers']:
        raise RuntimeError('lotniska_ulc.json: suma pasażerów się '
                           'nie zgadza z totalPassengers')
    studenci_miasto = collections.Counter()
    uczelnie_miasto = collections.Counter()
    for u in uczelnie['universities']:
        studenci_miasto[u['city']] += u['students']
        uczelnie_miasto[u['city']] += 1
    housing = {c['name']: c for c in
               json.loads(HOUSING.read_text())['cities']}

    rows = []
    for c in cities:
        name, pop, uid = c['name'], c['population'], c['unitId']
        pid = parent.get(uid)
        # miasta w gminach miejsko-wiejskich: rodzicem jest gmina,
        # powiat jest wyżej w łańcuchu parentId
        seen = set()
        while pid is not None and pid not in wskazniki and pid not in seen:
            seen.add(pid)
            pid = parent.get(pid)
        pow_ = wskazniki.get(pid)
        if pow_ is None:
            raise RuntimeError(f'{name}: brak powiatu {pid} we wskaźnikach')
        senior = seniors.get((pow_['nazwa'], pow_['wojewodztwo']))
        if senior is None:
            raise RuntimeError(f'{name}: brak seniorów dla {pow_["nazwa"]}')
        youth = age.get(uid)
        if not youth:
            raise RuntimeError(f'{name}: brak ludności 14-20 ({uid})')
        fb_row = fb.get(name)
        extra = {dim: fn(c, pow_) for dim, fn in new_dims.items()}
        pm25 = nearest_pm25(c['coords'], stations)
        if name in housing:
            h = housing[name]
            mieszkania = round(
                h['prices']['secondary_transaction']['latest'] * 50
                / (h['wages'][str(YEAR)] * 12), 2)
            mediana_m2 = h['prices']['secondary_transaction']['latest']
        elif extra.get('mediana_m2') and pow_['wynagrodzenie']:
            mediana_m2 = extra['mediana_m2']
            mieszkania = round(mediana_m2 * 50
                               / (pow_['wynagrodzenie'] * 12), 2)
        else:
            mediana_m2, mieszkania = None, None
        # przystanki: gminy miejsko-wiejskie raportują pod jednostką
        # gminy (miasto ma 0), więc bierzemy rodzica i ludność gminy
        przystanki = extra.get('przystanki')
        ludnosc_gminy = extra.get('ludnosc_gminy') or pop
        if not przystanki and parent.get(uid):
            c_parent = dict(c, unitId=parent[uid])
            p_przystanki = new_dims['przystanki'](c_parent, pow_)
            if p_przystanki:
                przystanki = p_przystanki
                ludnosc_gminy = (new_dims['ludnosc_gminy'](c_parent, pow_)
                                 or pop)
        przystanki_10k = (round(przystanki / ludnosc_gminy * 10000, 1)
                          if przystanki is not None and ludnosc_gminy
                          else None)
        wezel_km, wezel = nearest_point(c['coords'], wezly)
        stacja_km, stacja = nearest_point(c['coords'], stacje)
        lotniska_indeks, lotnisko_km, lotnisko = airport_index(
            c['coords'], lotniska, pasazerowie)
        osm = osm_counts.get((pow_['nazwa'], pow_['wojewodztwo']), {})
        gastro = sum(osm.get(c, 0)
                     for c in ('restaurant', 'cafe', 'bar', 'pub'))
        kultura_n = sum(osm.get(c, 0) for c in ('cinema', 'theatre', 'mall'))
        rowerowe = (round(extra['rowerowe_km'] / pow_['ludnosc_2025']
                          * 10000, 2)
                    if extra.get('rowerowe_km') is not None
                    and pow_.get('ludnosc_2025') else None)
        rows.append({
            'name': name, 'population': pop, 'coords': c['coords'],
            'powiat': pow_['nazwa'], 'wojewodztwo': pow_['wojewodztwo'],
            'grodzki': pow_['nazwa'] == name,
            'youth1420': youth,
            'values': {
                'edukacja': round(schools[name] / youth * 10000, 2),
                'perspektywa': senior,
                'wydarzenia': fb_row[3] if fb_row else None,
                'biegi': round(runners[name] / pop * 10000, 1),
                'druzyny': round(teams[name] / pop * 100000, 2),
                'pensje': pow_['wynagrodzenie'],
                'bezrobocie': pow_['bezrobocie'],
                'regon': extra['regon'], 'zlobki': extra['zlobki'],
                'lekarze': extra['lekarze'],
                'przychodnie': extra['przychodnie'],
                'samochody': extra['samochody'],
                'wypadki': extra['wypadki'], 'dochody': extra['dochody'],
                'zielen': extra['zielen'],
                'przestepczosc': extra['przestepczosc'],
                'przedszkola': extra['przedszkola'],
                'rowerowe': rowerowe, 'mieszkania': mieszkania,
                'powietrze': pm25[0],
                'restauracje': round(gastro / pow_['ludnosc_2025'] * 10000, 2),
                'kultura': round(kultura_n / pow_['ludnosc_2025'] * 100000, 2),
                'sklepy': round(osm.get('sklep', 0)
                                / pow_['ludnosc_2025'] * 10000, 2),
                'studenci': round(studenci_miasto[name] / pop * 100, 2),
                'komunikacja_publiczna': przystanki_10k,
                'drogi_as': wezel_km,
                'kolej': stacja_km,
                'lotniska': lotniska_indeks,
            },
            'raw': {
                'szkolyTop100': schools[name],
                'wydarzeniaLiczba': fb_row[2] if fb_row else None,
                'biegiLiczba': races[name],
                'uczestnicyBiegow': runners[name],
                'druzynyLiczba': teams[name],
                'medianaM2': mediana_m2,
                'roweroweKm': extra.get('rowerowe_km'),
                'pm25Stacja': pm25[2], 'pm25Miejscowosc': pm25[3],
                'pm25OdlegloscKm': pm25[1],
                'restauracjeLiczba': osm.get('restaurant', 0),
                'kawiarnieLiczba': osm.get('cafe', 0),
                'baryLiczba': osm.get('bar', 0) + osm.get('pub', 0),
                'kinaLiczba': osm.get('cinema', 0),
                'teatryLiczba': osm.get('theatre', 0),
                'galerieLiczba': osm.get('mall', 0),
                'sklepyLiczba': osm.get('sklep', 0),
                'studenciLiczba': studenci_miasto[name],
                'uczelnieLiczba': uczelnie_miasto[name],
                'przystankiLiczba': przystanki,
                'przystanki10k': przystanki_10k,
                'wezelKm': wezel_km, 'wezelRef': wezel[2],
                'wezelNazwa': wezel[3],
                'stacjaKm': stacja_km, 'stacjaNazwa': stacja[2],
                'stacjePowiat': osm.get('stacja', 0),
                'lotniskoKm': lotnisko_km, 'lotniskoIata': lotnisko[2],
                'lotniskoNazwa': lotnisko[3],
                'lotniskoPasazerowie': pasazerowie[lotnisko[2]],
                'lotniskoRok': ulc['year'],
                'lotniskaIndeks': lotniska_indeks,
            },
        })

    dims = [('edukacja', True), ('perspektywa', False),
            ('wydarzenia', True), ('biegi', True), ('druzyny', True),
            ('pensje', True), ('bezrobocie', False),
            ('regon', True), ('dochody', True), ('zlobki', True),
            ('lekarze', True), ('przychodnie', True),
            ('wypadki', False), ('samochody', False), ('zielen', True),
            ('przestepczosc', False), ('przedszkola', True),
            ('rowerowe', True), ('mieszkania', False),
            ('powietrze', False), ('restauracje', True),
            ('kultura', True), ('sklepy', True), ('studenci', True),
            ('komunikacja_publiczna', True), ('drogi_as', False),
            ('kolej', False), ('lotniska', True)]
    for dim, higher in dims:
        scores = percentile_scores([r['values'][dim] for r in rows], higher)
        def order_key(i, dim=dim, higher=higher):
            v = rows[i]['values'][dim]
            if v is None:
                return (1, 0)
            return (0, -v if higher else v)
        order = sorted(range(len(rows)), key=order_key)
        ranks = {idx: pos + 1 for pos, idx in enumerate(order)}
        for i, r in enumerate(rows):
            r.setdefault('scores', {})[dim] = scores[i]
            r.setdefault('ranks', {})[dim] = (
                None if r['values'][dim] is None else ranks[i])
    for r in rows:
        r['total'] = round(sum(r['scores'].values()) / len(dims), 1)
    rows.sort(key=lambda r: -r['total'])
    for i, r in enumerate(rows):
        r['rank'] = i + 1

    result = {
        'updated': datetime.date.today().isoformat(),
        'year': YEAR,
        'method': 'percentyl 0-100 w każdym wymiarze, wynik = średnia',
        'sources': {
            'edukacja': 'Ranking Liceów i Techników Perspektywy 2026 '
                        '(szkoły publiczne, top 100) / ludność 14-20 '
                        'GUS BDL 2025',
            'perspektywa': 'GUS BDL 60564, powiat, 2025',
            'wydarzenia': 'Facebook, publiczne wydarzenia w promieniu '
                          '5 km, migawka 2026-12-30, zakres 90 dni',
            'biegi': 'biegi uliczne 2026, Enduhub i portale pomiarowe',
            'druzyny': 'składy lig 2026/27, 8 dyscyplin zespołowych',
            'pensje': 'GUS BDL 64428, powiat, 2025',
            'bezrobocie': 'GUS BDL 60270, powiat, 2025',
            'regon': 'GUS BDL 60530, powiat, 2025',
            'dochody': 'GUS BDL 76976, gmina, 2025 (dochody własne; '
                       'od 2025 nowa ustawa o dochodach JST)',
            'zlobki': 'GUS BDL 1649860, powiat, 2025',
            'lekarze': 'GUS BDL 454186, powiat, 2025, wg głównego '
                       'miejsca pracy',
            'przychodnie': 'GUS BDL 395397, powiat, 2025',
            'wypadki': 'GUS BDL 471916, powiat, średnia 2023-2025',
            'samochody': 'GUS BDL 60533, powiat, 2025; mniej znaczy '
                         'lepszą komunikację miejską (wagi można zmienić)',
            'zielen': 'GUS BDL 395921, powiat, 2025 (najnowszy dostępny rok)',
            'przestepczosc': 'GUS BDL 398594, powiat, średnia 2022-2024 '
                             '(najnowszy rok w BDL to 2024)',
            'przedszkola': 'GUS BDL 1617168, powiat, 2025: dzieci objęte '
                           'wychowaniem przedszkolnym na 100 dzieci '
                           'w wieku 3-5 lat; powyżej 100 przez dojazdy '
                           'z sąsiednich gmin',
            'rowerowe': 'GUS BDL 288080, powiat, 2025: km dróg dla '
                        'rowerów na 10 tys. mieszkańców powiatu',
            'mieszkania': 'mediana ceny m² powiatu GUS BDL 633677, 2025, '
                          'x 50 m² / roczne przeciętne wynagrodzenie '
                          'brutto powiatu; dla 17 miast NBP cena '
                          'transakcyjna rynku wtórnego III kw. 2026',
            'powietrze': f'GIOŚ, średnioroczne PM2,5 {pm25_year} '
                         '(najnowszy rok w API), najbliższa stacja '
                         'pomiarowa do centrum miasta; stacja i '
                         'odległość w karcie miasta',
            'restauracje': f'OpenStreetMap (Overpass), migawka '
                           f'{osm_updated}: restauracje, kawiarnie, bary '
                           'i puby w powiecie na 10 tys. mieszkańców '
                           'powiatu, bez fast foodów; kompletność OSM '
                           'jest nierówna (małe miasta i przedmieścia '
                           'są niedoreprezentowane), ocen jakości bez '
                           'płatnego API Google/Tripadvisor nie liczymy',
            'kultura': f'OpenStreetMap (Overpass), migawka {osm_updated}: '
                       'kina i teatry z nazwą oraz galerie handlowe '
                       'o obrysie co najmniej 1 ha w powiecie na 100 '
                       'tys. mieszkańców powiatu; podliczby w karcie '
                       'miasta',
            'studenci': 'GUS, Szkolnictwo wyższe — studenci 2023/24: '
                        'studenci szkół wyższych w mieście jako % '
                        'mieszkańców miasta (GUS 2025); snapshot roczny '
                        'uczelnie_gus.json, odświeżany ręcznie po '
                        'publikacji rocznika; miasta bez uczelni mają 0',
            'komunikacja_publiczna':
                           'GUS BDL 1365258, 2025: przystanki '
                           'autobusowe i tramwajowe na 10 tys. '
                           'mieszkańców gminy; gminy miejsko-wiejskie '
                           'z jednostki gminy i jej ludności',
            'drogi_as': f'OpenStreetMap (Overpass), migawka '
                        f'{osm_updated}: odległość centrum miasta '
                        'w linii prostej do najbliższego węzła '
                        'autostrady lub drogi ekspresowej (węzły na '
                        'drogach motorway/trunk; trunk obejmuje też '
                        'część dwujezdniowych dróg krajowych); '
                        'nazwa węzła w karcie miasta',
            'kolej': f'OpenStreetMap (Overpass), migawka '
                     f'{osm_updated}: odległość centrum miasta '
                     'w linii prostej do najbliższej stacji lub '
                     'przystanku kolejowego (bez metra); nazwa '
                     'stacji i liczba stacji w powiecie w karcie '
                     'miasta. Liczby połączeń kolejowych dziennie '
                     'nie liczymy: kompletny rozkład GTFS PKP PLK '
                     'to plik ok. 216 MB z lustra społeczności, '
                     'za ciężki do cotygodniowego workflow, a API '
                     'PLK wymaga własnego klucza',
            'lotniska': f'indeks lotniczy: suma po 15 lotniskach '
                        f'pasażerskich (mln pasażerów w {ulc["year"]} '
                        'wg ULC / (odległość centrum miasta w km '
                        '+ 10)); położenia lotnisk OpenStreetMap '
                        f'(Overpass), migawka {osm_updated}, '
                        'pasażerowie ULC ze snapshotu rocznego '
                        'lotniska_ulc.json, odświeżanego ręcznie po '
                        'publikacji statystyk rocznych. Bliskość '
                        'i wielkość lotniska liczą się razem: '
                        'Pruszków przy Okęciu (24,1 mln pasażerów) '
                        'wypada wyżej niż Świdnik przy lotnisku '
                        'lubelskim (0,47 mln). Tylko polskie '
                        'lotniska — zagraniczne, np. Berlin dla '
                        'Szczecina, nie wchodzą, co zaniża miasta '
                        'przygraniczne; odległości w linii prostej, '
                        'nie czas dojazdu. Najbliższe lotnisko, '
                        'odległość i pasażerowie w karcie miasta',
            'sklepy': f'OpenStreetMap (Overpass), migawka {osm_updated}: '
                      'duże sklepy sieciowe (Biedronka, Dino, Lidl, '
                      'Netto, Aldi, Kaufland, Auchan, Intermarché, '
                      'E.Leclerc, Carrefour bez Express, Stokrotka, '
                      'POLOmarket, Spar) w powiecie na 10 tys. '
                      'mieszkańców powiatu; bez małych formatów '
                      'convenience (Żabka, Odido, ABC, Lewiatan)',
        },
        'cities': rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=OUT.parent, prefix='.ranking-',
                               suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, allow_nan=False)
    os.replace(tmp, OUT)
    print(f'Zapisano {OUT.relative_to(ROOT)}: {len(rows)} miast')
    for r in rows[:10]:
        print(f'  {r["rank"]}. {r["name"]} {r["total"]} pkt '
              f'(edukacja {r["values"]["edukacja"]}, pensje '
              f'{r["values"]["pensje"]:.0f} zł)')
    for dim, _ in dims:
        best = max(rows, key=lambda r: r['scores'][dim])
        print(f'  lider {dim}: {best["name"]} ({best["values"][dim]})')
    for sub in ('przystanki10k', 'wezelKm', 'stacjaKm', 'lotniskoKm'):
        vals = [(r['raw'][sub], r['name']) for r in rows
                if r['raw'][sub] is not None]
        print(f'  wymiar dojazdu {sub}: min {min(vals)}, max {max(vals)}')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'BŁĄD: {type(e).__name__}: {e} — plik bez zmian',
              file=sys.stderr)
        sys.exit(1)
