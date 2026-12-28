#!/usr/bin/env python3
"""Geokoduje miasta biegów (Nominatim, 1 zapytanie/s, cache races_cities.json).
Uzupełnia województwo w races_merged.json."""
import json, re, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'races_cities.json'
cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
merged = json.loads((ROOT / 'races_merged.json').read_text())

# województwa ze zweryfikowanych biegów
known_voiv = {r[2]: r[3] for r in merged if r[3]}
# współrzędne z mapy
html = (ROOT.parent.parent / 'public' / 'mapa' / 'index.html').read_text()
m = re.search(r'const CITY_COORDS = \{(.*?)\n\};', html, re.S)
coords = {k: [float(a), float(b)] for k, a, b in
          re.findall(r"'([^']+)':\[([\d.]+),\s*([\d.]+)\]", m.group(1))}

cities = sorted(set(r[2] for r in merged))
todo = [c for c in cities if c not in cache and not (c in coords and c in known_voiv)]
print(f'miast {len(cities)}, do geokodowania {len(todo)}')
for c in todo:
    q = urllib.parse.quote(f'{c}, Polska')
    url = f'https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1&addressdetails=1&countrycodes=pl'
    req = urllib.request.Request(url, headers={'User-Agent': 'DobreLiczby/1.0 (dobreliczby.pl)'})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        print(c, 'BŁĄD', e); data = []
    if data:
        addr = data[0].get('address', {})
        voiv = addr.get('state', '').replace('województwo ', '')
        cache[c] = {'coords': [round(float(data[0]['lat']), 4), round(float(data[0]['lon']), 4)],
                    'voivodeship': voiv}
        print(c, cache[c])
    else:
        print(c, 'NIE ZNALEZIONO')
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    time.sleep(1.05)

for r in merged:
    if not r[3]:
        r[3] = known_voiv.get(r[2]) or cache.get(r[2], {}).get('voivodeship', '')
(ROOT / 'races_merged.json').write_text(json.dumps(merged, ensure_ascii=False))
missing = [r[2] for r in merged if r[2] not in coords and r[2] not in cache]
print('bez współrzędnych:', sorted(set(missing)))
print('bez województwa:', sorted(set(r[2] for r in merged if not r[3])))
