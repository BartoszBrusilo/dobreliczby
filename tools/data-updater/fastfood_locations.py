#!/usr/bin/env python3
"""Pobiera lokalizacje restauracji sieci fast food w Polsce z OpenStreetMap
(Overpass API) i liczy je w każdym z 380 powiatów, osobno dla każdej sieci:
McDonald's, KFC, Burger King, Popeyes, Subway, Taco Bell, Pizza Hut,
MAX Premium Burgers i Pasibus.

Źródło lokalizacji: OpenStreetMap (licencja ODbL, atrybucja „© autorzy
OpenStreetMap"). Z surowych elementów zostają tylko restauracje
(amenity=fast_food/restaurant) o marce/nazwie danej sieci; odrzucane są
reklamy, pylony, place zabaw, lokale w budowie i zamknięte. Duble
(node + way tego samego lokalu, <30 m) scalane jak w mcdonalds_locations.py,
z którego ten skrypt importuje geometrię powiatów i przypisanie
point-in-polygon.

Średnie zatrudnienie na restaurację (employeesPerRestaurant per sieć)
to nazwany wyjątek od automatycznej aktualizacji: wartości ręczne raz
w roku na podstawie komunikatów firm, uzasadnione w fastfood_sources_*.md
i mcdonalds_sources.md. Sieci bez publicznych danych o zatrudnieniu mają
średnią przyjętą jako założenie (pole averageAssumed=true) — mapa i artykuł
oznaczają to w metodologii.

Wynik: sekcja "fastfood" w public/mapa/data.json (pozostałe sekcje bez
zmian, zapis atomowy):
  {"updated": ..., "osmTimestamp": ..., "chains": [{id, name,
   employeesPerRestaurant, averageAssumed, totalRestaurants,
   officialRestaurants, powiatyWithRestaurant}, ...],
   "powiaty": [[nazwa, województwo, [liczby lokali per sieć w kolejności
   chains], kod], ...]}
oraz fastfood_powiaty.json i fastfood_raw_osm.json obok skryptu.

Walidacja anty-okrojenie: dokładnie 380 powiatów, suma lokali każdej
sieci w widełkach z konfiguracji (min/max), suma po powiatach równa
sumie sieci. Przy porażce wynik NIE jest nadpisywany.
Tylko biblioteka standardowa.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys
import tempfile
import os

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mcdonalds_locations as geo  # geometria powiatów, Overpass, dedupe

HERE = pathlib.Path(__file__).resolve().parent
RAW_PATH = HERE / 'fastfood_raw_osm.json'
OUT_PATH = HERE / 'fastfood_powiaty.json'
MAP_DATA_PATH = HERE.parent.parent / 'public' / 'mapa' / 'data.json'

# Konfiguracja sieci. employeesPerRestaurant i officialRestaurants to
# wartości ręczne (raz w roku) ze źródeł w fastfood_sources_*.md /
# mcdonalds_sources.md. min/max = widełki walidacji sumy z OSM.
CHAINS = [
    {'id': 'mcdonalds', 'name': "McDonald's", 'employeesPerRestaurant': 60,
     'averageAssumed': False, 'officialRestaurants': 655,
     'minTotal': 400, 'maxTotal': 900,
     'brands': ["mcdonald's", 'mcdonalds'], 'wikidata': 'Q38076',
     'namePattern': r'mcdonald'},
    {'id': 'kfc', 'name': 'KFC', 'employeesPerRestaurant': 25,
     'averageAssumed': True, 'officialRestaurants': 414,
     'minTotal': 250, 'maxTotal': 700,
     'brands': ['kfc'], 'wikidata': None,
     'namePattern': r'^kfc\b'},
    {'id': 'burgerking', 'name': 'Burger King', 'employeesPerRestaurant': 20,
     'averageAssumed': True, 'officialRestaurants': 83,
     'minTotal': 40, 'maxTotal': 300,
     'brands': ['burger king'], 'wikidata': None,
     'namePattern': r'burger king'},
    {'id': 'popeyes', 'name': 'Popeyes', 'employeesPerRestaurant': 20,
     'averageAssumed': True, 'officialRestaurants': 54,
     'minTotal': 10, 'maxTotal': 200,
     'brands': ['popeyes'], 'wikidata': None,
     'namePattern': r'popeyes'},
    {'id': 'subway', 'name': 'Subway', 'employeesPerRestaurant': 10,
     'averageAssumed': True, 'officialRestaurants': 175,
     'minTotal': 60, 'maxTotal': 400,
     'brands': ['subway'], 'wikidata': None,
     'namePattern': r'^subway\b'},
    {'id': 'tacobell', 'name': 'Taco Bell', 'employeesPerRestaurant': 25,
     'averageAssumed': False, 'officialRestaurants': 4,
     'minTotal': 0, 'maxTotal': 100,
     'brands': ['taco bell'], 'wikidata': None,
     'namePattern': r'taco bell'},
    {'id': 'pizzahut', 'name': 'Pizza Hut', 'employeesPerRestaurant': 20,
     'averageAssumed': True, 'officialRestaurants': 142,
     'minTotal': 80, 'maxTotal': 400,
     'brands': ['pizza hut'], 'wikidata': None,
     'namePattern': r'pizza hut'},
    {'id': 'maxburger', 'name': 'MAX Premium Burgers',
     'employeesPerRestaurant': 25, 'averageAssumed': True,
     'officialRestaurants': 27, 'minTotal': 10, 'maxTotal': 150,
     'brands': ['max', 'max premium burgers'], 'wikidata': None,
     'namePattern': r'max (premium )?burgers?'},
    {'id': 'pasibus', 'name': 'Pasibus', 'employeesPerRestaurant': 20,
     'averageAssumed': True, 'officialRestaurants': 38,
     'minTotal': 15, 'maxTotal': 150,
     'brands': ['pasibus'], 'wikidata': None,
     'namePattern': r'pasibus'},
]

QUERY = """[out:json][timeout:240];
area["ISO3166-1"="PL"][admin_level=2]->.pl;
(
  nwr["brand"~"^(McDonald's|KFC|Burger King|Popeyes|Subway|Taco Bell|Pizza Hut|MAX|MAX Premium Burgers|Pasibus)$",i](area.pl);
  nwr["brand:wikidata"="Q38076"](area.pl);
  nwr["amenity"~"^(fast_food|restaurant)$"]["name"~"(McDonald|^KFC|Burger King|Popeyes|^Subway|Taco Bell|Pizza Hut|MAX Premium Burgers|Max Burger|Pasibus)",i](area.pl);
);
out center tags;
"""


def chain_of(el):
    """Przypisuje element OSM do sieci albo None (nie restauracja sieci)."""
    tags = el.get('tags', {})
    if tags.get('amenity') not in ('fast_food', 'restaurant'):
        return None
    if tags.get('disused:amenity') or tags.get('abandoned:amenity'):
        return None
    brand = (tags.get('brand') or '').lower().replace('’', "'")
    name = (tags.get('name') or '').lower().replace('’', "'")
    for chain in CHAINS:
        if brand in chain['brands']:
            return chain['id']
        if chain['wikidata'] and tags.get('brand:wikidata') == chain['wikidata']:
            return chain['id']
    for chain in CHAINS:
        if re.search(chain['namePattern'], name):
            return chain['id']
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--offline', action='store_true',
                        help='przelicz z zapisanych surowych danych')
    parser.add_argument('--geo', help='ścieżka do powiaty_geo.json')
    args = parser.parse_args()

    if args.offline:
        raw = json.loads(RAW_PATH.read_text(encoding='utf-8'))
    else:
        raw = geo.fetch_overpass(QUERY)
        RAW_PATH.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
    elements = raw.get('elements', [])
    osm_timestamp = raw.get('osm3s', {}).get('timestamp_osm_base')

    by_chain = {c['id']: [] for c in CHAINS}
    for el in elements:
        cid = chain_of(el)
        if not cid:
            continue
        coord = geo.element_coord(el)
        if not coord:
            continue
        tags = el.get('tags', {})
        by_chain[cid].append({
            'osmType': el['type'], 'osmId': el['id'],
            'lat': coord[0], 'lon': coord[1],
            'name': tags.get('name'), 'city': tags.get('addr:city'),
            'street': tags.get('addr:street'), '_tagCount': len(tags),
            'chain': cid,
        })

    powiaty, geo_source = geo.load_powiaty(args.geo)
    patched = geo.patch_duplicate_geometry(powiaty, args.offline)
    for p in powiaty:
        p['_counts'] = {c['id']: 0 for c in CHAINS}

    chains_out = []
    for chain in CHAINS:
        kept, removed = geo.dedupe(by_chain[chain['id']])
        total = len(kept)
        if not (chain['minTotal'] <= total <= chain['maxTotal']):
            raise RuntimeError(
                f"{chain['name']}: {total} lokali z OSM poza widełkami "
                f"{chain['minTotal']}–{chain['maxTotal']}; wynik nie nadpisany.")
        for p in powiaty:
            p.pop('_restaurants', None)
        geo.assign(kept, powiaty)
        with_rest = 0
        for p in powiaty:
            n = len(p.get('_restaurants', []))
            p['_counts'][chain['id']] = n
            if n:
                with_rest += 1
        if sum(p['_counts'][chain['id']] for p in powiaty) != total:
            raise RuntimeError(f"{chain['name']}: suma powiatów != suma sieci.")
        chains_out.append({
            'id': chain['id'], 'name': chain['name'],
            'employeesPerRestaurant': chain['employeesPerRestaurant'],
            'averageAssumed': chain['averageAssumed'],
            'officialRestaurants': chain['officialRestaurants'],
            'totalRestaurants': total,
            'powiatyWithRestaurant': with_rest,
            'duplicatesRemoved': len(removed),
        })
        print(f"{chain['name']}: {total} lokali w {with_rest} powiatach "
              f"(średnia {chain['employeesPerRestaurant']} os./lokal"
              f"{', założenie' if chain['averageAssumed'] else ''})")

    powiaty_sorted = sorted(powiaty, key=lambda p: (
        geo.polish_sort_key(p['name']), geo.polish_sort_key(p['voivodeship'])))
    result = {
        'updated': datetime.date.today().isoformat(),
        'osmTimestamp': osm_timestamp,
        'geometrySource': geo_source,
        'geometryPatchedCodes': patched,
        'source': ('Lokalizacje: OpenStreetMap (Overpass API), © autorzy '
                   'OpenStreetMap, licencja ODbL; średnie zatrudnienie na '
                   'restaurację: komunikaty firm i założenia opisane '
                   'w metodologii mapy'),
        'chains': chains_out,
        'powiaty': [[p['name'], p['voivodeship'],
                     [p['_counts'][c['id']] for c in CHAINS], p['code']]
                    for p in powiaty_sorted],
    }
    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                        encoding='utf-8')

    data = {}
    if MAP_DATA_PATH.is_file():
        data = json.loads(MAP_DATA_PATH.read_text(encoding='utf-8'))
    # średnie ręczne zachowane z poprzedniej sekcji, jeśli istnieją
    prev = {c['id']: c for c in (data.get('fastfood') or {}).get('chains', [])}
    for c in chains_out:
        if c['id'] in prev and prev[c['id']].get('employeesPerRestaurant'):
            c['employeesPerRestaurant'] = prev[c['id']]['employeesPerRestaurant']
            c['averageAssumed'] = prev[c['id']].get('averageAssumed',
                                                     c['averageAssumed'])
    data['fastfood'] = result
    fd, tmp = tempfile.mkstemp(dir=MAP_DATA_PATH.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, MAP_DATA_PATH)
    total_all = sum(c['totalRestaurants'] for c in chains_out)
    print(f'Zapisano sekcję fastfood: {total_all} lokali {len(chains_out)} sieci, '
          f'380 powiatów.')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'BŁĄD: {e}', file=sys.stderr)
        sys.exit(1)
