#!/usr/bin/env python3
"""Automatyczna aktualizacja danych Statystycznej Mapy Polski.

Pobiera ze źródeł internetowych: składy lig (polska Wikipedia, strony
sezonów), medale MP (make_medals.py --download), obiekty (listy stadionów
i hal pl.wiki). Biegi: races_merged.json = races_verified.py (zweryfikowane) +
races_portals.json (Enduhub/portale pomiarowe), łączone merge_races.py. Wynik: data.json obok index.html;
strona pobiera go przy wejściu. Każda sekcja jest walidowana — przy
podejrzanym wyniku zostaje poprzednia wersja sekcji z data.json.

Uruchamiane cyklicznie przez GitHub Actions (.github/workflows/update-data.yml)
albo ręcznie: python3 updater/update_data.py [--skip-medals]
"""
import datetime, json, pathlib, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT.parent.parent / 'public' / 'mapa' / 'data.json'
UA = {'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; automatyczna aktualizacja danych)'}

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables = []; self.cur = None
        self.row = None; self.cell = None; self.depth = 0
    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            if self.depth == 0: self.cur = []
            self.depth += 1
        elif self.depth == 1 and tag == 'tr': self.row = []
        elif self.depth == 1 and tag in ('th', 'td') and self.row is not None: self.cell = []
    def handle_endtag(self, tag):
        if tag == 'table':
            self.depth -= 1
            if self.depth == 0 and self.cur is not None:
                self.tables.append(self.cur); self.cur = None
        elif self.depth == 1 and tag in ('th', 'td') and self.cell is not None:
            self.row.append(re.sub(r'\s+', ' ', ' '.join(self.cell)).strip()); self.cell = None
        elif self.depth == 1 and tag == 'tr' and self.row is not None:
            if self.row: self.cur.append(self.row)
            self.row = None
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)

def wiki_tables(title):
    url = ('https://pl.wikipedia.org/w/api.php?action=parse&prop=text'
           '&format=json&formatversion=2&redirects=1&page=' + urllib.parse.quote(title))
    for attempt, wait in enumerate([0, 10, 30, 90]):
        if wait: time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                html = json.load(r)['parse']['text']
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or attempt == 3: raise
            print(f'  Wikipedia {e.code} dla {title!r} — ponawiam…', flush=True)
    time.sleep(1)  # odstęp między zapytaniami, żeby nie wpadać w limit Wikipedii
    p = Tables(); p.feed(html)
    return p.tables

def season_label(today=None):
    today = today or datetime.date.today()
    start = today.year if today.month >= 7 else today.year - 1
    return f'{start}/{start + 1}', start

# słownik klub -> miasto z bieżącego app.js + nazwy miast do heurystyki
app = (ROOT / 'app.js').read_text()
TEAM_CITY = {}
for city, team, _sport in re.findall(r"\['([^']+)','([^']+)','([^']+)'\]", app):
    TEAM_CITY.setdefault(team, city)
CITIES = sorted(set(re.findall(r"'([^']+)':\[", app.split('const CITY_COORDS = {')[1].split('};')[0])),
                key=len, reverse=True)

def city_of(team):
    if team in TEAM_CITY:
        return TEAM_CITY[team]
    for city in CITIES:
        if team.endswith(city) or f' {city}' in team:
            return city
    return None

def parse_league(titles, sport, expected):
    """Zwraca [[miasto, drużyna, dyscyplina], ...] albo None przy niepowodzeniu."""
    for title in titles:
        try:
            tables = wiki_tables(title)
        except Exception as e:
            print(f'  {sport}: błąd pobrania {title}: {e}')
            continue
        # 1) tabela klubów z miejscowością (miasto wprost ze źródła)
        for t in tables:
            if len(t) < expected[0]:
                continue
            head = [h.lower() for h in t[0]]
            city_col = next((i for i, h in enumerate(head) if 'miejscowość' in h), None)
            team_col = next((i for i, h in enumerate(head)
                             if h in ('klub', 'drużyna', 'zespół')), None)
            if city_col is None or team_col is None:
                continue
            teams = []
            for row in t[1:]:
                if len(row) > max(city_col, team_col) and row[team_col] and row[city_col]:
                    city = row[city_col].strip()
                    if city in CITIES:
                        teams.append([city, row[team_col].strip(), sport])
            if expected[0] <= len(teams) <= expected[1]:
                return teams
        # 2) tabela ligowa (Lp. | Drużyna | ... | Pkt)
        for t in tables:
            if len(t) < expected[0]:
                continue
            for head_row in (0, 1):
                if len(t) <= head_row + 2:
                    continue
                head = [h.lower() for h in t[head_row]]
                team_col = next((i for i, h in enumerate(head)
                                 if h in ('drużyna', 'zespół', 'klub')), None)
                if team_col is None or not any('pkt' in h or 'punkt' in h for h in head):
                    continue
                teams, seen = [], set()
                for row in t[head_row + 1:]:
                    if len(row) <= team_col:
                        continue
                    name = re.sub(r'\s*\[[^\]]*\]\s*', '', row[team_col]).strip()
                    if not name or name in seen or name.isdigit():
                        continue
                    city = city_of(name)
                    if city:
                        seen.add(name)
                        teams.append([city, name, sport])
                if expected[0] <= len(teams) <= expected[1]:
                    return teams
    return None

def league_configs():
    s, year = season_label()
    return {
        'teamsMen': [
            ('Piłka nożna', [f'Ekstraklasa w piłce nożnej ({s})'], (16, 20)),
            ('Siatkówka', [f'PlusLiga ({s})', f'Tauron Liga (mężczyzn) ({s})'], (10, 16)),
            ('Koszykówka', [f'Polska Liga Koszykówki ({s})', 'Polska Liga Koszykówki'], (12, 18)),
            ('Hokej na lodzie', [f'Polska Hokej Liga ({s})'], (7, 12)),
            ('Żużel', [f'Drużynowe Mistrzostwa Polski na żużlu {year}'], (7, 10)),
            ('Piłka ręczna', [f'Superliga polska w piłce ręcznej mężczyzn ({s})',
                              'Superliga polska w piłce ręcznej mężczyzn'], (10, 16)),
            ('Rugby', [f'Ekstraliga polska w rugby ({s})', 'Ekstraliga polska w rugby'], (8, 12)),
            ('Hokej na trawie', [f'Superliga hokeja na trawie ({s})'], (6, 12)),
        ],
        'teamsWomen': [
            ('Piłka nożna', [f'Ekstraliga polska w piłce nożnej kobiet ({s})',
                             'Ekstraliga polska w piłce nożnej kobiet'], (10, 14)),
            ('Siatkówka', [f'Tauron Liga Kobiet ({s})'], (10, 14)),
            ('Koszykówka', ['Basket Liga Kobiet'], (10, 16)),
            ('Hokej na lodzie', [f'Polska Liga Hokeja Kobiet ({s})',
                                 'Polska Liga Hokeja Kobiet'], (5, 10)),
            ('Piłka ręczna', [f'Superliga polska w piłce ręcznej kobiet ({s})',
                              'Superliga polska w piłce ręcznej kobiet'], (8, 14)),
            ('Rugby', ['Mistrzostwa Polski w rugby 7 kobiet'], (4, 10)),
            ('Hokej na trawie', ['Mistrzostwa Polski w hokeju na trawie kobiet'], (3, 10)),
        ],
    }

def update_leagues(prev):
    out = {}
    for key, leagues in league_configs().items():
        teams, failed = [], []
        for sport, titles, expected in leagues:
            got = parse_league(titles, sport, expected)
            prev_count = len([t for t in prev.get(key, []) if t[2] == sport])
            if got and prev_count and len(got) < prev_count:
                print(f'  {key} {sport}: tylko {len(got)} < poprzednie {prev_count} — odrzucam')
                got = None
            if got:
                print(f'  {key} {sport}: {len(got)} drużyn')
                teams += got
            else:
                failed.append(sport)
                print(f'  {key} {sport}: NIE UDAŁO SIĘ — zostaje poprzedni skład')
                teams += [t for t in prev.get(key, []) if t[2] == sport]
        out[key] = teams
    return out

def update_venues(prev):
    venues = []
    for title, vtype in [('Lista stadionów w Polsce', 'stadium'),
                         ('Lista hal sportowych i widowiskowych w Polsce', 'arena')]:
        try:
            tables = wiki_tables(title)
        except Exception as e:
            print(f'  obiekty {title}: błąd {e}')
            return prev.get('venues', [])
        for t in tables:
            if len(t) < 10:
                continue
            head = [h.lower() for h in t[0]]
            name_col = next((i for i, h in enumerate(head)
                             if 'nazwa' in h or 'obiekt' in h or 'stadion' in h or 'hala' in h), None)
            city_col = next((i for i, h in enumerate(head)
                             if 'miejscowość' in h or 'miasto' in h), None)
            cap_col = next((i for i, h in enumerate(head) if 'pojemność' in h), None)
            if cap_col is None:
                cap_col = next((i for i, h in enumerate(head) if 'liczba miejsc' in h), None)
            if None in (name_col, city_col, cap_col):
                continue
            for row in t[1:]:
                if len(row) <= max(name_col, city_col, cap_col):
                    continue
                cap = re.sub(r'\D', '', row[cap_col].split('[')[0])
                city = row[city_col].strip()
                if cap and int(cap) >= 1000 and city in CITIES and row[name_col]:
                    venues.append([row[name_col].strip(), city, vtype, int(cap)])
    # deduplikacja po nazwie+mieście, największe najpierw, limit jak w snapshot
    seen, unique = set(), []
    for v in sorted(venues, key=lambda x: -x[3]):
        if (v[0], v[1]) not in seen:
            seen.add((v[0], v[1])); unique.append(v)
    unique = unique[:90]
    print(f'  obiekty: {len(unique)}')
    # stadiony.net blokuje boty (Cloudflare), więc lista stadionów pochodzi
    # ze scrape'u przeglądarkowego; Wikipedia nie może jej okroić.
    prev_count = len(prev.get('venues', []))
    return unique if len(unique) >= max(60, prev_count * 0.9) else prev.get('venues', [])

def main():
    prev = json.loads(OUT.read_text()) if OUT.exists() else {}
    data = dict(prev)
    print('Ligi:')
    data.update(update_leagues(prev))
    print('Obiekty:')
    data['venues'] = update_venues(prev)
    if '--skip-medals' not in sys.argv:
        print('Medale: pobieranie tabel Wikipedii…')
        r = subprocess.run([sys.executable, str(ROOT / 'make_medals.py'), '--download'],
                           cwd=ROOT)
        if r.returncode != 0:
            # np. limit 429 Wikipedii — medale historyczne zmieniają się raz
            # w sezonie, więc zostaje poprzednia wersja, a reszta aktualizacji
            # (ligi, obiekty, GUS, Eurostat) idzie dalej.
            print('  medale: pobieranie nieudane — zostaje poprzednia wersja')
            medals = None
        else:
            medals = json.loads((ROOT / 'medals.json').read_text())
        total = sum(sum(m) for g in medals.values() for s in g.values() for m in s.values()) if medals else 0
        if total > 4000:
            data['medalsMen'], data['medalsWomen'] = medals['men'], medals['women']
            print(f'  medale: łącznie {total}')
        else:
            if medals: print('  medale: podejrzanie mało — zostaje poprzednia wersja')
    # Gospodarka i społeczeństwo z API GUS BDL (updater/gus_data.py)
    gus_path = ROOT / 'gus.json'
    if gus_path.exists():
        gus = json.loads(gus_path.read_text())
        if len(gus.get('economy', [])) == 16:
            data['economy'] = gus['economy']
        if len(gus.get('society', [])) >= 90:
            data['society'] = gus['society']
        print(f"  GUS: {len(data.get('economy', []))} województw, {len(data.get('society', []))} miast")
    # Biegi: zweryfikowana lista + portale pomiarowe (Enduhub), połączone
    # w races_merged.json (merge_races.py). Fallback: sama lista zweryfikowana.
    merged_path = ROOT / 'races_merged.json'
    if merged_path.exists():
        races = json.loads(merged_path.read_text())
        if len(races) >= 117:
            data['races'] = races
            print(f'  biegi: {len(races)} (zweryfikowane + portale)')
    if 'races' not in data or len(data.get('races', [])) < 117:
        sys.path.insert(0, str(ROOT))
        from races_verified import RACES
        data['races'] = [list(r) for r in RACES]
    data['updated'] = datetime.date.today().isoformat()
    OUT.write_text(json.dumps(data, ensure_ascii=False))
    print(f'Zapisano {OUT} ({OUT.stat().st_size // 1024} KB), updated={data["updated"]}')

if __name__ == '__main__':
    main()
