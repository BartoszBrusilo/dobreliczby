#!/usr/bin/env python3
"""Pobiera wyniki biegów ulicznych 2026 z Enduhub (agregator wyników).

Źródło: sitemap-2026.xml enduhub.com (robots.txt pozwala na indeksowanie,
blokuje tylko ?sort=). Filtrujemy wydarzenia biegowe: maraton, półmaraton,
10 km, 5 km; odrzucamy parkrun, biegi górskie/trail/ultra, wirtualne itd.
Liczba zawodników pochodzi z opisu na stronie wydarzenia
(„wystartowało N zawodników” — w praktyce liczba osób w tabeli wyników).
Wynik: races_portals.json obok skryptu. Skrypt wznawia pobieranie
z istniejącego pliku (checkpoint co 50 wydarzeń).
"""
import concurrent.futures
import html as htmllib
import json
import os
import re
import urllib.request

UA = {'User-Agent': 'DobreLiczby-research/1.0 (kontakt: dobreliczby@gmail.com)'}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'races_portals.json')
EXCLUDE = ['parkrun', 'gorski', 'gorskie', 'gorskich', 'trail', 'ultra',
           'przelaj', 'nordic', 'wirtualn', 'virtual', 'dzieci', 'mlodziez',
           'sztafet', 'orientacj', 'przeszkod', 'runmageddon', 'ocr',
           'canicross', 'dogtrekking', 'rower', 'triathlon', 'duathlon',
           'aquathlon', 'swimrun', 'backyard', 'godzinny', '12h', '24h',
           '6h', 'rajd', 'pieszy']
INCLUDE = re.compile(r'(polmaraton|half-marathon|maraton|marathon|10-km|10km|'
                     r'dziesiatka|5-km|5km|piatka)')


def slug(u):
    return u.rstrip('/').split('/')[-1].rsplit(',', 1)[0]


def fetch(u):
    try:
        page = urllib.request.urlopen(
            urllib.request.Request(u, headers=UA), timeout=30).read().decode(errors='ignore')
    except Exception as e:  # noqa: BLE001
        return {'url': u, 'error': str(e)}
    m = re.search(r'wystartowało\s+([\d\s]+)\s+zawodników', page)
    title = re.search(r'<h1 class="event-name">.*?<a[^>]*>(.*?)</a>', page, re.S)
    pills = re.findall(r'race-distance-pills.*?</div>', page, re.S)
    dist = re.findall(r'badge rounded-pill">([^<]+)</span>', pills[0]) if pills else []
    loc = re.search(r'"addressLocality":\s*"([^"]+)"', page)
    country = re.search(r'"addressCountry":\s*"([^"]+)"', page)
    date = re.search(r'/2026/(\d\d)/(\d\d)/', u)
    src = re.findall(
        r'href="(https?://(?:wyniki\.datasport\.pl|live\.sts-timing\.pl|'
        r'wyniki\.b4sport\.pl|[^"]*racetime[^"]*|[^"]*dostartu[^"]*|'
        r'[^"]*elektronicznezapisy[^"]*)[^"]*)"', page)
    return {
        'nazwa': htmllib.unescape(title.group(1).strip()) if title else slug(u),
        'data': f"2026-{date.group(1)}-{date.group(2)}" if date else None,
        'miasto': loc.group(1) if loc else None,
        'kraj': country.group(1) if country else None,
        'dystans': dist,
        'finiszerzy': int(m.group(1).replace(' ', '')) if m else None,
        'zrodlo_url': u,
        'portal_wynikowy': src[0] if src else None,
    }


def main():
    data = urllib.request.urlopen(
        urllib.request.Request('https://enduhub.com/sitemaps/sitemap-2026.xml',
                               headers=UA), timeout=60).read().decode(errors='ignore')
    urls = [u for u in re.findall(r'<loc>([^<]+)</loc>', data)
            if '/pl/wyniki/bieganie/2026/' in u]
    cand = [u for u in urls
            if not any(x in slug(u) for x in EXCLUDE) and INCLUDE.search(slug(u))]
    print('events', len(urls), 'candidates', len(cand), flush=True)
    done = {}
    if os.path.exists(OUT):
        done = {r['zrodlo_url']: r for r in json.load(open(OUT)) if r.get('zrodlo_url')}
    todo = [u for u in cand if u not in done]
    print('todo', len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for i, r in enumerate(ex.map(fetch, todo)):
            if r.get('zrodlo_url'):
                done[r['zrodlo_url']] = r
            if i % 50 == 0:
                json.dump(sorted(done.values(), key=lambda x: -(x.get('finiszerzy') or 0)),
                          open(OUT, 'w'), ensure_ascii=False, indent=1)
                print(i, flush=True)
    json.dump(sorted(done.values(), key=lambda x: -(x.get('finiszerzy') or 0)),
              open(OUT, 'w'), ensure_ascii=False, indent=1)
    ok = [r for r in done.values() if r.get('finiszerzy')]
    print('fetched', len(done), 'with count', len(ok))
    from collections import Counter
    print(Counter(r.get('kraj') for r in ok))
    for r in sorted(ok, key=lambda r: -r['finiszerzy'])[:12]:
        print(r['finiszerzy'], r['nazwa'], r['miasto'], r['dystans'])


if __name__ == '__main__':
    main()
