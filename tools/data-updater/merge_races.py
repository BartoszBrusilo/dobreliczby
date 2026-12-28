#!/usr/bin/env python3
"""Łączy zweryfikowane biegi 2026 z listą z portali (Enduhub).
Wynik: races_merged.json w formacie data.json + cache geokodowania miast.
Zweryfikowane wartości mają pierwszeństwo przy duplikatach."""
import json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from races_verified import RACES as VERIFIED

def norm(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c)).replace('ł', 'l')
    return re.sub(r'[^a-z0-9 ]', ' ', s).split()

def clean_city(c):
    c = c.replace('\\u002D', '-').replace(' - ', '-')
    c = re.sub(r'^\d{2}\.\d{2}\.\d{4},\s*', '', c)          # prefiks z datą
    c = c.split(',')[0].strip()                              # pierwsza miejscowość
    c = c.split('/')[0].strip()
    c = re.sub(r'\s+k[/.].*$', '', c)
    aliases = {'Bielsko Biała':'Bielsko-Biała','Zielonagóra':'Zielona Góra',
               'Warszawa-Powsin':'Warszawa','Grudziądz-Rulewo':'Grudziądz',
               'Szklarska Poręba-Jakuszyce':'Szklarska Poręba',
               'Rojewo-Gniewkowo':'Gniewkowo','Sulechów-Świebodzin':'Świebodzin',
               'WARTA':'Warta','Krynica Górska':'Krynica-Zdrój','Kupienino k':'Świebodzin','KIELCE':'Kielce','MIEJSCE PIASTOWE':'Miejsce Piastowe'}
    if c in aliases: return aliases[c]
    if c.islower() or c.isupper(): c = c.title()
    return c

def key(name, city, date, dist):
    toks = [t for t in norm(name) if t not in ('2026',) and not t.isdigit()]
    return (dist, date, ' '.join(norm(city)), ' '.join(sorted(set(toks))[:6]))

def main():
    portals = json.loads((ROOT / 'races_portals.json').read_text())
    merged = [list(r) for r in VERIFIED]
    seen = {}
    for r in merged:
        seen[key(r[0], r[2], r[4], r[1])] = r
        seen[(r[1], r[4], ' '.join(norm(r[2])))] = r
    added = dup = 0
    for p in portals:
        city = clean_city(p['miasto'])
        dist = {'półmaraton':'polmaraton','10 km':'10km','5 km':'5km'}.get(p['dystans'], p['dystans'])
        if city in ('Košice','Malta','Marrakech'):
            continue
        k = key(p['nazwa'], city, p['data'], dist)
        k2 = (dist, p['data'], ' '.join(norm(city)))
        # duplikat: ta sama impreza (dystans+data+miasto i zbliżona nazwa lub finiszerzy)
        cand = seen.get(k) or seen.get(k2)
        if cand and (k in seen or abs(cand[5] - p['finiszerzy']) <= max(30, cand[5] * 0.03)
                     or set(norm(cand[0])) & set(norm(p['nazwa'])) - {'maraton', 'polmaraton', 'bieg', '2026'}):
            dup += 1
            continue
        portal = p.get('portal_wynikowy') or ''
        src = 'Enduhub'
        for dom, nm in [('datasport', 'Datasport'), ('b4sport', 'B4Sport'),
                        ('sts-timing', 'STS-Timing'), ('racetime', 'RaceTime'),
                        ('elektronicznezapisy', 'elektronicznezapisy.pl'),
                        ('dostartu', 'dostartu.pl')]:
            if dom in portal:
                src = nm
                break
        row = [p['nazwa'], dist, city, '', p['data'], p['finiszerzy'],
               src, p['zrodlo_url'], False]
        merged.append(row)
        seen[k] = row
        seen[k2] = row
        added += 1
    merged.sort(key=lambda r: -r[5])
    (ROOT / 'races_merged.json').write_text(json.dumps(merged, ensure_ascii=False))
    print(f'zweryfikowane {len(VERIFIED)}, dodane {added}, duplikaty {dup}, razem {len(merged)}')
    print('miast:', len(set(r[2] for r in merged)))

if __name__ == '__main__':
    main()
