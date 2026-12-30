#!/usr/bin/env python3
"""Liczba publicznych wydarzeń FB dla 200 miast, promień 5 km (agregaty).

Cadence: raz w miesiącu, ręcznie albo zadaniem Muse — NIE w cotygodniowym
workflow GitHub Actions (facebook-cli działa tylko w środowisku Muse,
a Facebook ma dzienny limit zapytań: próby 28–29.12.2026 kończyły się 429
już przy pierwszym mieście). Zakres: 90 dni od dnia uruchomienia.

Użycie:
  python3 fetch_fb_events.py           # wznawia: dobiera tylko brakujące miasta
  python3 fetch_fb_events.py --fresh   # nowa migawka: pobiera wszystkie 200 od zera

Stop przy pierwszym 429 (częściowy wynik zostaje w pliku, wznowienie dobiera
resztę po resecie limitu). Błąd przejściowy jednego miasta (np. HTTP 500 dla
Skierniewic 30.12.2026) pomija miasto w tym przebiegu.
Po pobraniu >=190 miast zapisuje sekcję fbEvents do public/mapa/data.json
i snapshot offline między markerami __FB_EVENTS_DATA__ w public/mapa/index.html.
Przy mniejszej liczbie miast stara sekcja zostaje bez zmian.
"""
import json, pathlib, re, subprocess, sys, time
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'tools/data-updater/fb_events_cities_5km.json'
START = date.today()
END = START + timedelta(days=90)
data = json.load(open(ROOT / 'public/mapa/data.json'))
cities = data['society']

results, done = [], set()
if OUT.exists() and '--fresh' not in sys.argv:
    try:
        results = json.load(open(OUT))
        done = {r['miasto'] for r in results}
        print('wznawiam, gotowe:', len(done), flush=True)
    except Exception:
        results = []

def fetch(city):
    lat, lon = city['coords']
    count, after, capped = 0, None, False
    while True:
        cmd = ['/opt/hatch/bin/facebook-cli', 'events', 'search', '--scope', 'discover',
               '--latitude', str(lat), '--longitude', str(lon),
               '--radius-in-km', '5', '--limit', '20',
               '--start-date', str(START), '--end-date', str(END)]
        if after:
            cmd += ['--after', after]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        combined = (r.stderr or '') + (r.stdout or '')
        if r.returncode != 0 and ('429' in combined or 'RATE_LIMITED' in combined):
            raise RuntimeError(f"RATE_LIMITED_429: {combined[:500]}")
        if r.returncode != 0:
            raise RuntimeError(f"CLI error {r.returncode}: {r.stderr[:300]}")
        d = json.loads(r.stdout)
        events = [e for e in d.get('data', [])
                  if str(START) <= (e.get('start_time') or '')[:10] <= str(END)]
        count += len(events)
        after = (d.get('paging') or {}).get('cursors', {}).get('after')
        if count >= 500:
            capped, count = True, min(count, 500)
            break
        if not after or not d.get('data'):
            break
        time.sleep(1.2)
    return count, capped

stopped_429, skipped = False, []
for city in [c for c in cities if c['name'] not in done]:
    try:
        count, capped = fetch(city)
    except Exception as e:
        if '429' in str(e) or 'RATE_LIMITED' in str(e):
            print('STOP', city['name'], e, flush=True)
            stopped_429 = True
            break
        print('SKIP', city['name'], e, flush=True)
        skipped.append(city['name'])
        time.sleep(2)
        continue
    results.append({
        'miasto': city['name'], 'wojewodztwo': None,
        'populacja': city['population'], 'wydarzenia': count,
        'na_10tys': round(count / city['population'] * 10000, 2),
        'capped': capped, 'data_pobrania': str(START), 'coords': city['coords'],
    })
    json.dump(results, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print(len(results), '/', len(cities), city['name'], count, flush=True)
    time.sleep(0.8)

if stopped_429:
    print('STOPPED_429 gotowe:', len(results), '/', len(cities), flush=True)
    sys.exit(2)

json.dump(results, open(OUT, 'w'), ensure_ascii=False, indent=1)
print('DONE', len(results), 'SKIPPED', skipped)

# Zapis sekcji do mapy tylko przy prawie kompletnym pokryciu — częściowa
# migawka nie może nadpisać dobrej.
if len(results) >= 190:
    missing = [c['name'] for c in cities
               if c['name'] not in {r['miasto'] for r in results}]
    section = {
        'updated': str(START), 'radiusKm': 5,
        'start': str(START), 'end': str(END), 'missing': missing,
        'cities': [[r['miasto'], r['populacja'], r['wydarzenia'], r['na_10tys'],
                    r['coords'][0], r['coords'][1]] for r in results],
    }
    data['fbEvents'] = section
    json.dump(data, open(ROOT / 'public/mapa/data.json', 'w'),
              ensure_ascii=False, separators=(',', ':'))
    map_path = ROOT / 'public/mapa/index.html'
    html = map_path.read_text(encoding='utf-8')
    snap = json.dumps(section, ensure_ascii=False, separators=(',', ':'))
    html2, n = re.subn(r'/\*__FB_EVENTS_DATA__\*/.*?/\*__/FB_EVENTS_DATA__\*/',
                       '/*__FB_EVENTS_DATA__*/' + snap + '/*__/FB_EVENTS_DATA__*/',
                       html, count=1, flags=re.S)
    if n == 1:
        map_path.write_text(html2, encoding='utf-8')
        print('sekcja fbEvents zapisana do data.json i snapshotu mapy; brak:', missing)
    else:
        print('UWAGA: brak markerów snapshotu w index.html — zapisano tylko data.json')
else:
    print('za mało miast (<190) — sekcja fbEvents bez zmian')
