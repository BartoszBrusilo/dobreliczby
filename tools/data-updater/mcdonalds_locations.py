#!/usr/bin/env python3
"""Pobiera lokalizacje restauracji McDonald's w Polsce z OpenStreetMap
(Overpass API) i liczy je w każdym z 380 powiatów.

Źródło: OpenStreetMap (licencja ODbL, wymagana atrybucja „© autorzy
OpenStreetMap"), zapytanie Overpass:
  nwr["brand"="McDonald's"] / ["brand:wikidata"="Q38076"] /
  ["amenity"="fast_food"|"restaurant"]["name"~"McDonald",i]  w obszarze Polski.
Z surowych elementów zostają tylko restauracje: amenity=fast_food
(ew. restaurant) o nazwie/marce McDonald's. Odrzucane są m.in. place
zabaw McDonald's PlayPlace (leisure=playground), tablice reklamowe
i pylony z brand=McDonald's, lokal w budowie (construction:amenity)
oraz zamknięte (disused:amenity). Samodzielne kawiarnie McCafé
(amenity=cafe, brand=McCafé) też nie są liczone — to punkty wewnątrz
restauracji, a oficjalna liczba sieci liczy restauracje.

Duble: ten sam lokal bywa w OSM dwukrotnie (node + obrys budynku way
w tym samym miejscu). Elementy bliższe niż 30 m łączymy w jeden lokal
(zostaje element z adresem, preferowany way i bogatsze tagi); usunięte
duble są wypisywane w wyniku (pole "duplicatesRemoved"). Lokale po
dwóch stronach drogi/autostrady, na lotnisku itp. dzieli zwykle
>50 m, więc próg 30 m ich nie scala.

Geometria powiatów: powiaty_geo.json z projektu mapy (380 powiatów,
pierścienie [lon, lat], uproszczone) — szukana w kolejności: argument
--geo, zmienna POWIATY_GEO, katalog skryptu, ../../../statystyczna-mapa/
data/powiaty_geo.json względem skryptu. UWAGA: w tej geometrii 10 par
powiatów o tej samej nazwie w różnych województwach (np. świdnicki
dolnośląskie/lubelskie, bielski podlaskie/śląskie) ma identyczne
pierścienie — kształt jednego z pary nadpisał drugi, więc 10 kształtów
brakuje. Skrypt wykrywa takie pary i pobiera prawdziwe granice tych
powiatów z OSM (relacje admin_level=6, dopasowanie po tagu teryt:terc
równym kodowi powiatu), zapisując je do powiaty_geo_patch.json (cache
do trybu --offline). Gdy geometria w repo zostanie naprawiona, łatka
przestanie być potrzebna i skrypt jej nie pobierze. Przypisanie
point-in-polygon
regułą parzystości (even-odd) po wszystkich pierścieniach powiatu —
dzięki temu enklawy (miasto na prawach powiatu wewnątrz powiatu
ziemskiego, pierścień-dziura) i eksklawy działają poprawnie. Punkt
poza wszystkimi powiatami (uproszczenie granic / błąd współrzędnych)
trafia do powiatu o najbliższej granicy, z flagą assignedVia="nearest"
i odległością. Dla każdego lokalu zapisujemy też odległość do granicy
przypisanego powiatu (borderDistanceM) — małe wartości oznaczają ryzyko,
że przy dokładniejszej geometrii lokal wypadłby u sąsiada.

Wynik: mcdonalds_powiaty.json obok skryptu — metadane (źródło, data
stanu OSM, suma, powiaty bez restauracji, top 15) i lista 380 powiatów
(nazwa, województwo, kod TERYT, liczba, współrzędne restauracji),
posortowana alfabetycznie po nazwie i województwie. Surowe dane
z Overpass zapisywane są do mcdonalds_raw_osm.json. Skrypt zapisuje też
sekcję "mcdonalds" w public/mapa/data.json (pozostałe sekcje bez zmian,
zapis atomowy) — tak działa w cotygodniowym workflow GitHub Actions
(.github/workflows/update-data.yml). Średnia zatrudnienia na restaurację
(employeesPerRestaurant, domyślnie 60 wg McDonald's Polska) jest
zachowywana z poprzedniej sekcji i aktualizowana ręcznie raz w roku —
to nazwany wyjątek od automatycznej aktualizacji. Geometria w CI:
powiaty_geo.json nie ma w repozytorium, więc gdy nie znajdzie się żaden
plik geometrii, skrypt dekoduje pierścienie POWIATY zakodowane w
public/mapa/index.html (naprawione 2026-12-29 łatką powiaty_geo_patch.json
dla 10 par powiatów o tej samej nazwie), a kody TERYT bierze z
poprzedniego mcdonalds_powiaty.json.

Użycie:
  python3 mcdonalds_locations.py            # pobierz z Overpass i policz
  python3 mcdonalds_locations.py --offline  # przelicz z zapisanych surowych
  python3 mcdonalds_locations.py --geo /sciezka/powiaty_geo.json

Walidacja anty-okrojenie: dokładnie 380 powiatów, suma restauracji
400–900, suma po powiatach równa sumie całkowitej. Przy porażce wynik
NIE jest nadpisywany, skrypt kończy się błędem. Przy 429/5xx z Overpass
ponawianie z pauzą i przejście na lustro zapasowe. Tylko biblioteka
standardowa, więc skrypt działa w GitHub Actions bez pip.
"""
import argparse
import datetime
import json
import math
import os
import pathlib
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import re
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
RAW_PATH = HERE / 'mcdonalds_raw_osm.json'
OUT_PATH = HERE / 'mcdonalds_powiaty.json'
PATCH_PATH = HERE / 'powiaty_geo_patch.json'
MAP_DATA_PATH = HERE.parent.parent / 'public' / 'mapa' / 'data.json'
MAP_HTML_PATH = HERE.parent.parent / 'public' / 'mapa' / 'index.html'
DEFAULT_EMPLOYEES_PER_RESTAURANT = 60  # McDonald's Polska, ręczna aktualizacja raz w roku
OVERPASS_ENDPOINTS = [
    'https://overpass-api.de/api/interpreter',
    'https://overpass.kumi.systems/api/interpreter',
]
QUERY = """[out:json][timeout:180];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
(
  nwr["brand"="McDonald's"](area.pl);
  nwr["brand:wikidata"="Q38076"](area.pl);
  nwr["amenity"="fast_food"]["name"~"McDonald",i](area.pl);
  nwr["amenity"="restaurant"]["name"~"McDonald",i](area.pl);
);
out center tags;
"""
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}
EXPECTED_POWIATY = 380
MIN_TOTAL, MAX_TOTAL = 400, 900
DEDUPE_RADIUS_M = 30.0
EARTH_R = 6371000.0


def fetch_overpass(query=QUERY):
    """Pobiera surowe elementy z Overpass; zwraca sparsowany JSON."""
    body = urllib.parse.urlencode({'data': query}).encode()
    last_err = None
    for endpoint in OVERPASS_ENDPOINTS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(endpoint, data=body, headers=UA)
                with urllib.request.urlopen(req, timeout=240) as resp:
                    return json.loads(resp.read().decode('utf-8'))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                last_err = e
                print(f'Overpass {endpoint} próba {attempt + 1}: {e}', file=sys.stderr)
                time.sleep(20 * (attempt + 1))
    raise RuntimeError(f'Overpass niedostępny: {last_err}')


def element_coord(el):
    if el['type'] == 'node':
        return el['lat'], el['lon']
    center = el.get('center') or {}
    if 'lat' in center and 'lon' in center:
        return center['lat'], center['lon']
    return None


def is_restaurant(el):
    tags = el.get('tags', {})
    if tags.get('amenity') not in ('fast_food', 'restaurant'):
        return False  # PlayPlace, reklamy, pylony, lokal w budowie itp.
    if tags.get('disused:amenity') or tags.get('abandoned:amenity'):
        return False
    brand = (tags.get('brand') or '').lower().replace('’', "'")
    name = (tags.get('name') or '').lower().replace('’', "'")
    return (brand in ("mcdonald's", 'mcdonalds')
            or tags.get('brand:wikidata') == 'Q38076'
            or 'mcdonald' in name)


def haversine_m(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0] - a[0])
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(h))


def dedupe(restaurants):
    """Scala elementy bliższe niż DEDUPE_RADIUS_M (node + way tego samego
    lokalu). Zwraca (zachowane, usunięte duble z opisem)."""
    n = len(restaurants)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            a, b = restaurants[i], restaurants[j]
            if abs(a['lat'] - b['lat']) > 0.001 or abs(a['lon'] - b['lon']) > 0.002:
                continue
            if haversine_m((a['lat'], a['lon']), (b['lat'], b['lon'])) < DEDUPE_RADIUS_M:
                parent[find(i)] = find(j)

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(restaurants[i])

    def quality(r):
        # preferuj element z adresem, potem way (obrys budynku), potem bogatsze tagi
        return (bool(r.get('city') and r.get('street')),
                r['osmType'] == 'way', r['_tagCount'])

    kept, removed = [], []
    for group in groups.values():
        group.sort(key=quality, reverse=True)
        kept.append(group[0])
        for dup in group[1:]:
            removed.append({
                'osmType': dup['osmType'], 'osmId': dup['osmId'],
                'lat': dup['lat'], 'lon': dup['lon'],
                'keptOsmType': group[0]['osmType'], 'keptOsmId': group[0]['osmId'],
                'distanceM': round(haversine_m((dup['lat'], dup['lon']),
                                               (group[0]['lat'], group[0]['lon'])), 1),
            })
    return kept, removed


def decode_map_ring(encoded):
    """Dekoduje pierścień POWIATY z mapy: base36, delta, skala 1e4, [lon, lat]."""
    nums = [int(v, 36) for v in encoded.split(',')]
    pts = [[nums[0] / 1e4, nums[1] / 1e4]]
    for i in range(2, len(nums), 2):
        pts.append([pts[-1][0] + nums[i] / 1e4, pts[-1][1] + nums[i + 1] / 1e4])
    return pts


def load_powiaty_from_map_html():
    """Geometria zapasowa dla CI: pierścienie POWIATY z public/mapa/index.html,
    kody TERYT z poprzedniego mcdonalds_powiaty.json (dopasowanie nazwa|woj.)."""
    if not MAP_HTML_PATH.is_file():
        raise RuntimeError('Nie znaleziono powiaty_geo.json ani mapy '
                           f'{MAP_HTML_PATH}; podaj --geo.')
    html = MAP_HTML_PATH.read_text(encoding='utf-8')
    m = re.search(r'let POWIATY = /\*__POWIATY_DATA__\*/(\[.*?\]);\n', html, re.S)
    if not m:
        raise RuntimeError('Nie znaleziono POWIATY w public/mapa/index.html.')
    codes = {}
    if OUT_PATH.is_file():
        prev = json.loads(OUT_PATH.read_text(encoding='utf-8'))
        codes = {(p['name'], p['voivodeship']): p['code']
                 for p in prev.get('powiaty', [])}
    powiaty = []
    for row in json.loads(m.group(1)):
        name, voivodeship, rings = row[0], row[1], row[5]
        code = codes.get((name, voivodeship))
        if not code:
            raise RuntimeError(f'Brak kodu TERYT dla {name} ({voivodeship}) '
                               'w poprzednim mcdonalds_powiaty.json.')
        powiaty.append({'name': name, 'voivodeship': voivodeship, 'code': code,
                        'rings': [decode_map_ring(r) for r in rings]})
    return powiaty, str(MAP_HTML_PATH) + ' (POWIATY)'


def write_map_data_section(result):
    """Zapisuje sekcję mcdonalds w public/mapa/data.json (atomowo,
    pozostałe sekcje bez zmian). Średnia zatrudnienia zachowana
    z poprzedniej sekcji (ręczna aktualizacja raz w roku)."""
    data = {}
    if MAP_DATA_PATH.is_file():
        data = json.loads(MAP_DATA_PATH.read_text(encoding='utf-8'))
    prev = data.get('mcdonalds') or {}
    data['mcdonalds'] = {
        'updated': datetime.date.today().isoformat(),
        'osmTimestamp': result.get('osmTimestamp'),
        'employeesPerRestaurant': prev.get(
            'employeesPerRestaurant', DEFAULT_EMPLOYEES_PER_RESTAURANT),
        'totalRestaurants': result['totalRestaurants'],
        'powiatyWithRestaurant': result['powiatyWithRestaurant'],
        'powiatyWithoutRestaurant': result['powiatyWithoutRestaurant'],
        'source': ("Lokalizacje: OpenStreetMap (Overpass API), © autorzy "
                   "OpenStreetMap, licencja ODbL; zatrudnienie: McDonald's "
                   "Polska (ponad 38 000 w całym systemie, ok. 60 osób "
                   "na restaurację)"),
        'powiaty': [[p['name'], p['voivodeship'], p['count'], p['code']]
                    for p in result['powiaty']],
    }
    fd, tmp = tempfile.mkstemp(dir=MAP_DATA_PATH.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, MAP_DATA_PATH)
    print(f"Zapisano sekcję mcdonalds: {MAP_DATA_PATH} "
          f"({result['totalRestaurants']} restauracji)")


def load_powiaty(geo_arg):
    candidates = []
    if geo_arg:
        candidates.append(pathlib.Path(geo_arg))
    if os.environ.get('POWIATY_GEO'):
        candidates.append(pathlib.Path(os.environ['POWIATY_GEO']))
    candidates += [
        HERE / 'powiaty_geo.json',
        HERE.parent.parent.parent / 'statystyczna-mapa' / 'data' / 'powiaty_geo.json',
        HERE.parent.parent / 'statystyczna-mapa' / 'data' / 'powiaty_geo.json',
    ]
    for path in candidates:
        if path.is_file():
            powiaty = json.loads(path.read_text(encoding='utf-8'))
            break
    else:
        powiaty, path = load_powiaty_from_map_html()
    if len(powiaty) != EXPECTED_POWIATY:
        raise RuntimeError(f'Geometria ma {len(powiaty)} powiatów, oczekiwano {EXPECTED_POWIATY}.')
    for p in powiaty:
        lons = [pt[0] for ring in p['rings'] for pt in ring]
        lats = [pt[1] for ring in p['rings'] for pt in ring]
        p['_bbox'] = (min(lons), min(lats), max(lons), max(lats))
    return powiaty, str(path)


def assemble_rings(way_geometries):
    """Składa pierścienie granicy z odcinków (way) relacji OSM, łącząc je
    po wspólnych końcach. Pierścienie zewnętrzne i dziury trafiają do
    jednej listy — reguła parzystości rozróżnia je sama."""
    segments = []
    for geometry in way_geometries:
        pts = [(round(g['lon'], 7), round(g['lat'], 7)) for g in geometry]
        if len(pts) >= 2:
            segments.append(pts)
    rings = []
    while segments:
        ring = segments.pop()
        while ring[0] != ring[-1]:
            for i, seg in enumerate(segments):
                if seg[0] == ring[-1]:
                    ring += seg[1:]
                elif seg[-1] == ring[-1]:
                    ring += seg[-2::-1]
                elif seg[-1] == ring[0]:
                    ring = seg[:-1] + ring
                elif seg[0] == ring[0]:
                    ring = seg[:0:-1] + ring
                else:
                    continue
                segments.pop(i)
                break
            else:
                break  # niedomknięty pierścień (błąd danych) — zostaw jak jest
        if len(ring) >= 4:
            rings.append([list(pt) for pt in simplify_ring(ring)])
    return rings


def simplify_ring(ring, tolerance=0.0003):
    """Upraszcza pierścień algorytmem Douglasa-Peuckera (tolerancja
    w stopniach, 0.0003 ≈ 25 m — porównywalnie z geometrią repo)."""
    if len(ring) <= 4:
        return ring
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        start, end = stack.pop()
        x1, y1 = ring[start]
        x2, y2 = ring[end]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        worst, worst_i = tolerance, None
        for i in range(start + 1, end):
            x, y = ring[i]
            dist = (abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm
                    if norm else math.hypot(x - x1, y - y1))
            if dist > worst:
                worst, worst_i = dist, i
        if worst_i is not None:
            keep[worst_i] = True
            stack += [(start, worst_i), (worst_i, end)]
    return [pt for pt, k in zip(ring, keep) if k]


def patch_duplicate_geometry(powiaty, offline):
    """Wykrywa powiaty o identycznych pierścieniach (błąd geometrii repo:
    ta sama nazwa w dwóch województwach) i podmienia ich granice na
    prawdziwe z OSM (relacje admin_level=6, teryt:terc = kod powiatu).
    Zwraca listę kodów załatanych powiatów."""
    by_rings = {}
    for p in powiaty:
        by_rings.setdefault(json.dumps(p['rings']), []).append(p)
    broken = [p for group in by_rings.values() if len(group) > 1 for p in group]
    if not broken:
        return []
    codes = sorted(p['code'] for p in broken)
    patch = {}
    if not offline:
        # foreach: po każdej relacji idą jej drogi graniczne z geometrią
        # (samo "out geom" dla relacji nie zwraca członków)
        query = ('[out:json][timeout:180];\n'
                 'rel["admin_level"="6"]["boundary"="administrative"]'
                 f'["teryt:terc"~"^({"|".join(codes)})$"]->.rels;\n'
                 'foreach.rels {\n  out tags;\n  way(r);\n  out geom;\n}\n')
        try:
            raw = fetch_overpass(query)
            current_code, geometries = None, []

            def flush():
                if current_code in codes and geometries:
                    rings = assemble_rings(geometries)
                    if rings:
                        patch[current_code] = rings

            for el in raw.get('elements', []):
                if el['type'] == 'relation':
                    flush()
                    current_code = el.get('tags', {}).get('teryt:terc')
                    geometries = []
                elif el['type'] == 'way' and el.get('geometry'):
                    geometries.append(el['geometry'])
            flush()
            if len(patch) == len(codes):
                PATCH_PATH.write_text(json.dumps(patch, ensure_ascii=False),
                                      encoding='utf-8')
        except RuntimeError as e:
            print(f'Łatka geometrii: pobranie z OSM nieudane ({e}), próbuję cache.',
                  file=sys.stderr)
    if len(patch) < len(codes) and PATCH_PATH.is_file():
        cached = json.loads(PATCH_PATH.read_text(encoding='utf-8'))
        for code in codes:
            patch.setdefault(code, cached.get(code))
    missing = [c for c in codes if not patch.get(c)]
    if missing:
        raise RuntimeError(f'Brak prawdziwej geometrii dla powiatów {missing} '
                           '(identyczne pierścienie w powiaty_geo.json, '
                           'łatka z OSM niedostępna); wynik nie nadpisany.')
    for p in broken:
        p['rings'] = patch[p['code']]
        lons = [pt[0] for ring in p['rings'] for pt in ring]
        lats = [pt[1] for ring in p['rings'] for pt in ring]
        p['_bbox'] = (min(lons), min(lats), max(lons), max(lats))
    return codes


def point_in_powiat(lon, lat, powiat):
    """Reguła parzystości po wszystkich pierścieniach (dziury-enklawy
    i eksklawy)."""
    min_lon, min_lat, max_lon, max_lat = powiat['_bbox']
    if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
        return False
    crossings = 0
    for ring in powiat['rings']:
        for i in range(len(ring)):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % len(ring)]
            if (y1 > lat) != (y2 > lat):
                x_cross = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
                if lon < x_cross:
                    crossings += 1
    return crossings % 2 == 1


def border_distance_m(lon, lat, powiat):
    """Odległość punktu do najbliższego odcinka granicy powiatu
    (przybliżenie równokątne, wystarczające w skali Polski)."""
    kx = math.radians(1) * EARTH_R * math.cos(math.radians(lat))  # m na stopień lon
    ky = math.radians(1) * EARTH_R                                  # m na stopień lat
    px, py = lon * kx, lat * ky
    best = float('inf')
    for ring in powiat['rings']:
        for i in range(len(ring)):
            x1, y1 = ring[i][0] * kx, ring[i][1] * ky
            x2, y2 = ring[(i + 1) % len(ring)][0] * kx, ring[(i + 1) % len(ring)][1] * ky
            dx, dy = x2 - x1, y2 - y1
            seg_len2 = dx * dx + dy * dy
            t = 0.0 if seg_len2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len2))
            dist = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
            if dist < best:
                best = dist
    return best


def assign(restaurants, powiaty):
    """Przypisuje każdą restaurację do powiatu; punkty poza wszystkimi
    powiatami do najbliższego. Zwraca listę punktów przypisanych
    przez najbliższy powiat."""
    outside = []
    for r in restaurants:
        hits = [p for p in powiaty if point_in_powiat(r['lon'], r['lat'], p)]
        if len(hits) == 1:
            powiat, via = hits[0], 'polygon'
        elif len(hits) > 1:
            # nakładka uproszczonych granic: wygrywa mniejszy powiat
            # (miasto na prawach powiatu wewnątrz ziemskiego)
            powiat = min(hits, key=lambda p: (p['_bbox'][2] - p['_bbox'][0])
                         * (p['_bbox'][3] - p['_bbox'][1]))
            via = 'polygon-overlap'
        else:
            powiat = min(powiaty, key=lambda p: border_distance_m(r['lon'], r['lat'], p))
            via = 'nearest'
            outside.append(r)
        r['assignedVia'] = via
        r['borderDistanceM'] = round(border_distance_m(r['lon'], r['lat'], powiat))
        powiat.setdefault('_restaurants', []).append(r)
    return outside


def polish_sort_key(text):
    return unicodedata.normalize('NFKD', text.lower()).encode('ascii', 'ignore').decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--offline', action='store_true',
                        help='przelicz z zapisanych surowych danych (mcdonalds_raw_osm.json)')
    parser.add_argument('--geo', help='ścieżka do powiaty_geo.json')
    args = parser.parse_args()

    if args.offline:
        raw = json.loads(RAW_PATH.read_text(encoding='utf-8'))
    else:
        raw = fetch_overpass()
        RAW_PATH.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
    elements = raw.get('elements', [])
    osm_timestamp = raw.get('osm3s', {}).get('timestamp_osm_base')

    restaurants = []
    for el in elements:
        if not is_restaurant(el):
            continue
        coord = element_coord(el)
        if coord is None:
            continue
        tags = el.get('tags', {})
        entry = {
            'lat': round(coord[0], 7), 'lon': round(coord[1], 7),
            'osmType': el['type'], 'osmId': el['id'],
            '_tagCount': len(tags),
        }
        for key, tag in (('city', 'addr:city'), ('street', 'addr:street'),
                         ('housenumber', 'addr:housenumber')):
            if tags.get(tag):
                entry[key] = tags[tag]
        restaurants.append(entry)

    restaurants, duplicates = dedupe(restaurants)
    powiaty, geo_path = load_powiaty(args.geo)
    patched_codes = patch_duplicate_geometry(powiaty, args.offline)
    if patched_codes:
        print(f'Łatka geometrii OSM dla powiatów o identycznych pierścieniach: '
              f'{", ".join(patched_codes)}')
    outside = assign(restaurants, powiaty)

    total = len(restaurants)
    if not (MIN_TOTAL <= total <= MAX_TOTAL):
        raise RuntimeError(f'Suma restauracji {total} poza zakresem {MIN_TOTAL}–{MAX_TOTAL}; '
                           'wynik nie nadpisany.')

    powiaty_out = []
    for p in powiaty:
        rests = sorted(p.get('_restaurants', []),
                       key=lambda r: (r.get('city', ''), r.get('street', ''), r['lat'], r['lon']))
        for r in rests:
            r.pop('_tagCount', None)
        powiaty_out.append({
            'name': p['name'], 'voivodeship': p['voivodeship'], 'code': p['code'],
            'count': len(rests), 'restaurants': rests,
        })
    if sum(p['count'] for p in powiaty_out) != total:
        raise RuntimeError('Suma po powiatach nie równa się sumie całkowitej.')

    powiaty_out.sort(key=lambda p: (polish_sort_key(p['name']),
                                    polish_sort_key(p['voivodeship'])))
    zero = [p for p in powiaty_out if p['count'] == 0]
    top15 = sorted(powiaty_out, key=lambda p: (-p['count'], polish_sort_key(p['name'])))[:15]
    near_border = sum(1 for r in restaurants
                      if r['assignedVia'] != 'nearest' and r['borderDistanceM'] < 250)

    result = {
        'source': 'OpenStreetMap (Overpass API), © autorzy OpenStreetMap, licencja ODbL',
        'query': QUERY.strip(),
        'osmTimestamp': osm_timestamp,
        'fetchedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
        'geometrySource': geo_path,
        'geometryPatch': {
            'reason': ('powiaty o tej samej nazwie w różnych województwach miały '
                       'w powiaty_geo.json identyczne pierścienie; granice pobrano '
                       'z OSM (admin_level=6, teryt:terc)'),
            'powiatCodes': patched_codes,
        } if patched_codes else None,
        'method': ('amenity=fast_food/restaurant o marce/nazwie McDonald\'s; '
                   'bez PlayPlace, reklam i lokali w budowie; duble <30 m scalone; '
                   'przypisanie point-in-polygon (even-odd) do uproszczonej '
                   'geometrii 380 powiatów, punkty poza powiatami do najbliższego'),
        'rawElements': len(elements),
        'duplicatesRemoved': duplicates,
        'totalRestaurants': total,
        'powiatyWithRestaurant': EXPECTED_POWIATY - len(zero),
        'powiatyWithoutRestaurant': len(zero),
        'assignedByNearest': len(outside),
        'within250mOfBorder': near_border,
        'top15': [{'name': p['name'], 'voivodeship': p['voivodeship'],
                   'code': p['code'], 'count': p['count']} for p in top15],
        'powiaty': powiaty_out,
    }

    fd, tmp = tempfile.mkstemp(dir=HERE, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT_PATH)
    write_map_data_section(result)

    print(f"OSM stan: {osm_timestamp}; surowych elementów: {len(elements)}, "
          f"dubli usunięto: {len(duplicates)}")
    print(f"Restauracji: {total}; powiatów z restauracją: {EXPECTED_POWIATY - len(zero)}/"
          f"{EXPECTED_POWIATY}, bez: {len(zero)}")
    print(f"Przypisanych do najbliższego powiatu (poza geometrią): {len(outside)}; "
          f"w odległości <250 m od granicy powiatu: {near_border}")
    print('Top 15: ' + ', '.join(f"{p['name']} ({p['count']})" for p in top15))
    print(f'Zapisano: {OUT_PATH}')


if __name__ == '__main__':
    main()
