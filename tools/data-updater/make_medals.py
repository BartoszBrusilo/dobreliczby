#!/usr/bin/env python3
"""Przelicza historyczne medale MP z tabel polskiej Wikipedii na miasta.
Użycie: python3 make_medals.py [--download]  (bez flagi używa data/wiki/*.html)
Wynik: medals.json + raport niezmapowanych klubów."""
import json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from html.parser import HTMLParser

PAGES = {
 "football_m":"Mistrzostwa Polski w piłce nożnej mężczyzn",
 "football_w":"Mistrzostwa Polski w piłce nożnej kobiet",
 "volley_m":"Mistrzostwa Polski w piłce siatkowej mężczyzn",
 "volley_w":"Mistrzostwa Polski w piłce siatkowej kobiet",
 "basket_m":"Mistrzostwa Polski w koszykówce mężczyzn",
 "basket_w":"Mistrzostwa Polski w koszykówce kobiet",
 "hockey_m":"Mistrzostwa Polski w hokeju na lodzie",
 "hockey_w":"Mistrzostwa Polski w hokeju na lodzie kobiet",
 "speedway_m":"Drużynowe Mistrzostwa Polski na żużlu",
 "handball_m":"Mistrzostwa Polski w piłce ręcznej mężczyzn",
 "handball_w":"Mistrzostwa Polski w piłce ręcznej kobiet",
 "rugby_m":"Mistrzostwa Polski w rugby",
 "rugby_w":"Mistrzostwa Polski w rugby 7 kobiet",
 "fieldhockey_m":"Mistrzostwa Polski w hokeju na trawie mężczyzn",
 "fieldhockey_w":"Mistrzostwa Polski w hokeju na trawie kobiet",
}

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.cur=None; self.row=None; self.cell=None; self.depth=0
    def handle_starttag(self,tag,attrs):
        if tag=="table":
            if self.depth==0: self.cur=[]
            self.depth+=1
        elif self.depth==1 and tag=="tr": self.row=[]
        elif self.depth==1 and tag in ("th","td") and self.row is not None: self.cell=[]
    def handle_endtag(self,tag):
        if tag=="table":
            self.depth-=1
            if self.depth==0 and self.cur is not None:
                self.tables.append(self.cur); self.cur=None
        elif self.depth==1 and tag in ("th","td") and self.cell is not None:
            self.row.append(re.sub(r"\s+"," "," ".join(self.cell)).strip()); self.cell=None
        elif self.depth==1 and tag=="tr" and self.row is not None:
            if self.row: self.cur.append(self.row)
            self.row=None
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)

BASE = pathlib.Path(__file__).parent

def tables_of(key):
    p = Tables()
    p.feed((BASE / 'data/wiki' / f'{key}.html').read_text())
    return p.tables

if '--download' in sys.argv:
    (BASE / 'data/wiki').mkdir(parents=True, exist_ok=True)
    downloaded = {}
    for key, title in PAGES.items():
        url = ('https://pl.wikipedia.org/w/api.php?action=parse&prop=text'
               '&format=json&formatversion=2&redirects=1&page=' + urllib.parse.quote(title))
        for attempt, wait in enumerate([0, 10, 30, 90]):
            if wait: time.sleep(wait)
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'DobreLiczby/1.0 (https://dobreliczby.pl; aktualizacja medali)'})
                with urllib.request.urlopen(req, timeout=60) as r:
                    downloaded[key] = json.load(r)['parse']['text']
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503) or attempt == 3: raise
                print(f'Wikipedia {e.code} dla {key} — ponawiam…', flush=True)
        print('pobrano', key)
        time.sleep(1)
    # zapis dopiero po pobraniu wszystkich — awaria w połowie nie zostawia
    # mieszanki nowych i starych tabel
    for key, html in downloaded.items():
        (BASE / 'data/wiki' / f'{key}.html').write_text(html)

CITIES = """Warszawa Kraków Łódź Wrocław Poznań Gdańsk Szczecin Bydgoszcz Lublin Katowice
Białystok Gdynia Częstochowa Radom Toruń Sosnowiec Kielce Gliwice Zabrze Olsztyn
Bielsko-Biała Bytom Zielona Góra Rybnik Ruda Śląska Tychy Dąbrowa Górnicza Płock
Elbląg Opole Gorzów Wielkopolski Wałbrzych Włocławek Tarnów Chorzów Kalisz Koszalin
Legnica Grudziądz Słupsk Jaworzno Jastrzębie-Zdrój Nowy Sącz Konin Piła Lubin
Inowrocław Mysłowice Piaseczno Ostrów Wielkopolski Siedlce Zgierz Pabianice Leszno
Łomża Żory Pruszków Ełk Tomaszów Mazowiecki Chełm Zamość Kędzierzyn-Koźle
Przemyśl Stalowa Wola Będzin Zgierz Bełchatów Łęczna Świdnica Biała Podlaska
Zgierz Tczew Śrem Piekary Śląskie Racibórz Świętochłowice Wejherowo Starogard Gdański
Kutno Nysa Kołobrzeg Skierniewice Zawiercie Wodzisław Śląski Siemianowice Śląskie
Krosno Otwock Legionowo Suwałki Gniezno Tarnowskie Góry Stargard Puławy Wągrowiec
Oświęcim Sanok Kwidzyn Środa Wielkopolska Brzeziny Gąsawa Rogowo Muszyna Police
Sopot Mielec Jarosław Krynica-Zdrój Nowy Targ Sochaczew Świdnik Mińsk Mazowiecki
Pruszcz Gdański Aleksandrów Łódzki Kuźnia Raciborska Krapkowice Gogolin Skoroszyce
Łozina Mierzyn Jaworzyna Śląska Złotów Andrychów Wiązowna Sobótka Żywiec Głogów
Kobierzyce Elbląg Piotrków Trybunalski""".split('\n')
CITIES = sorted({c.strip() for line in CITIES for c in [line]} |
                {'Gorzów Wielkopolski', 'Ostrów Wielkopolski', 'Dąbrowa Górnicza',
                 'Jastrzębie-Zdrój', 'Bielsko-Biała', 'Zielona Góra', 'Ruda Śląska',
                 'Nowy Sącz', 'Kędzierzyn-Koźle', 'Biała Podlaska', 'Piekary Śląskie',
                 'Wodzisław Śląski', 'Siemianowice Śląskie', 'Starogard Gdański',
                 'Tarnowskie Góry', 'Środa Wielkopolska', 'Krynica-Zdrój', 'Nowy Targ',
                 'Mińsk Mazowiecki', 'Pruszcz Gdański', 'Aleksandrów Łódzki',
                 'Kuźnia Raciborska', 'Jaworzyna Śląska', 'Piotrków Trybunalski'},
                key=len, reverse=True)
# miasta jednowyrazowe z listy powyżej (rozbite spacjami) — odbuduj z app.js
app = (BASE / 'app.js').read_text()
coords_block = app.split('const CITY_COORDS = {')[1].split('};')[0]
CITIES = sorted(set(re.findall(r"'([^']+)':\[", coords_block)) |
                {'Mierzyn', 'Jaworzyna Śląska', 'Złotów', 'Andrychów', 'Świdnica',
                 'Aleksandrów Łódzki', 'Pruszcz Gdański', 'Kuźnia Raciborska',
                 'Krapkowice', 'Gogolin', 'Skoroszyce', 'Łozina', 'Tarnowskie Góry', 'Łącznik'},
                key=len, reverse=True)

SPECIAL = {
    'Cracovia': 'Kraków', 'Resovia': 'Rzeszów', 'Jastrzębski Węgiel': 'Jastrzębie-Zdrój',
    'Hutnik Nowa Huta': 'Kraków', 'Płomień Milowice': 'Sosnowiec',
    'Warszawianka': 'Warszawa', 'Łódzki Klub Sportowy': 'Łódź',
    'Naprzód Janów': 'Katowice', 'Górnik Janów': 'Katowice',
    'Kojotki Naprzód Janów': 'Katowice', 'MUKS Naprzód Janów': 'Katowice',
    'Siła Giszowiec': 'Katowice', 'KTH Krynica': 'Krynica-Zdrój',
    'Górnik Kochłowice': 'Ruda Śląska', 'AZS Politechnika Poznańska': 'Poznań',
    'AZS Politechnika Poznańska (daw. Pocztowiec Poznań)': 'Poznań',
    'Poznańskie Towarzystwo Hokejowe': 'Poznań',
    'HKS Siemianowiczanka': 'Siemianowice Śląskie',
    'KRASOŃ MKS Piotrcovia': 'Piotrków Trybunalski',
    'AZS Politechnika Koszalińska': 'Koszalin',
    'Stal Kuźnia Raciborska': 'Kuźnia Raciborska', 'Azoty-Puławy': 'Puławy',
    'CCC Polkowice': 'Polkowice', 'KGHM BC Polkowice': 'Polkowice',
    'BC Polkowice': 'Polkowice', 'Artego Bydgoszcz': 'Bydgoszcz',
    'Energa Toruń': 'Toruń', 'Warsaw Ladies Frogs': 'Warszawa',
    'UKH Białe Jastrzębie': 'Jastrzębie-Zdrój',
    'Orient II Łozina': 'Łozina', 'Plon Skoroszyce': 'Skoroszyce',
    'Asseco Resovia': 'Rzeszów', 'JKH GKS Jastrzębie': 'Jastrzębie-Zdrój',
    'Włókniarz Łącznik': 'Łącznik',
    'Budo 2011 Aleksandrów Łódzki': 'Aleksandrów Łódzki',
}
EXCLUDE = ('Lwów', 'Wilno', 'Grodno')  # poza obecnymi granicami Polski
unmapped, excluded = [], []

def city_of(club):
    name = re.sub(r'\s*\[[^\]]*\]\s*', '', club).strip().strip('*').strip()
    name = re.sub(r'\s+', ' ', name)
    if not name or name in ('—', '-', 'Nierozgrywano z powodu II Wojny Światowej'):
        return None
    if any(x in name for x in EXCLUDE):
        excluded.append(name)
        return None
    base = re.sub(r'\s*\([^)]*\)\s*$', '', name).strip()
    for cand in (name, base):
        if cand in SPECIAL:
            return SPECIAL[cand]
    for city in CITIES:  # miasto na końcu nazwy klubu ma pierwszeństwo
        if name.endswith(city):
            return city
    for city in CITIES:
        if city in name:
            return city
    unmapped.append(name)
    return None

def num(v):
    m = re.match(r'\s*(\d+)', v or '')
    return int(m.group(1)) if m else 0

def add(store, club, g=0, s=0, b=0):
    # komórka z dwoma brązami (hokej kobiet 2020, koszykówka kobiet)
    parts = [club]
    if ' , ' in club:
        parts = club.split(' , ')
    elif club.startswith('Artego Bydgoszcz PolskaStrefa'):
        parts = ['Artego Bydgoszcz', 'Gorzów Wielkopolski']
    for part in parts:
        city = city_of(part)
        if city:
            cur = store.setdefault(city, [0, 0, 0])
            cur[0] += g; cur[1] += s; cur[2] += b

def club_table(key, idx, name_col, medal_cols):
    store = defaultdict(lambda: [0, 0, 0])
    for row in tables_of(key)[idx]:
        if len(row) <= max(medal_cols) or not row[name_col]:
            continue
        if row[name_col] in ('Klub', 'Drużyna', 'Nazwa Klubu', 'Łącznie') or row[name_col].isdigit() or 'Łącznie' in row:
            continue
        g, s, b = (num(row[c]) for c in medal_cols)
        if g + s + b:
            add(store, row[name_col], g, s, b)
    return dict(store)

def season_table(key, idx, cols=(1, 2, 3), skip_unofficial=False):
    store = defaultdict(lambda: [0, 0, 0])
    for row in tables_of(key)[idx][1:]:
        if len(row) <= max(cols):
            continue
        if skip_unofficial and 'nieoficjalne' in row[0]:
            continue
        for medal, col in enumerate(cols):
            if row[col]:
                add(store, row[col], *[1 if i == medal else 0 for i in range(3)])
    return dict(store)

def merge(*stores):
    out = defaultdict(lambda: [0, 0, 0])
    for store in stores:
        for city, vals in store.items():
            for i in range(3):
                out[city][i] += vals[i]
    return dict(out)

# piłka nożna M: gotowa tabela medalowa wg miast
football_m = {}
for row in tables_of('football_m')[3][2:]:
    if len(row) >= 5 and row[0].endswith('.') and row[1] not in ('Lwów','Wilno','Grodno'):
        football_m[row[1]] = [num(row[2]), num(row[3]), num(row[4])]
    elif len(row) >= 4 and row[0] and not row[0].isdigit() and not row[0].endswith('.') and row[0] not in ('Lwów','Wilno','Grodno'):
        football_m[row[0]] = [num(row[1]), num(row[2]), num(row[3])]

MEDALS = {
    'men': {
        'Piłka nożna': football_m,
        'Siatkówka': club_table('volley_m', 1, 0, (1, 2, 3)),
        'Koszykówka': club_table('basket_m', 1, 1, (2, 3, 4)),
        'Hokej na lodzie': club_table('hockey_m', 1, 1, (2, 3, 4)),
        'Żużel': {},
        'Piłka ręczna': club_table('handball_m', 2, 0, (1, 2, 3)),
        'Rugby': club_table('rugby_m', 4, 1, (2, 3, 4)),
        'Hokej na trawie': season_table('fieldhockey_m', 0, (2, 3, 4)),
    },
    'women': {
        'Piłka nożna': season_table('football_w', 1),  # tabela klubów niespójna z sumą
        'Siatkówka': club_table('volley_w', 1, 1, (2, 3, 4)),
        # tabela sezonów do 2024/2025 + 2025/2026: Lublin / Poznań / Wrocław
        'Koszykówka': merge(season_table('basket_w', 1),
                            {'Lublin': [1, 0, 0], 'Poznań': [0, 1, 0], 'Wrocław': [0, 0, 1]}),
        'Hokej na lodzie': season_table('hockey_w', 1),
        'Żużel': {},
        'Piłka ręczna': season_table('handball_w', 0),
        # oficjalne od 2003; 2025/2026: złoto Legii (srebro/brąz nieustalone)
        'Rugby': merge(season_table('rugby_w', 1, skip_unofficial=True),
                       {'Warszawa': [1, 0, 0]}),
        'Hokej na trawie': season_table('fieldhockey_w', 0, (2, 3, 4)),
    },
}
# żużel: miasto przed przecinkiem w nazwie klubu
speedway = defaultdict(lambda: [0, 0, 0])
for row in tables_of('speedway_m')[2][1:]:
    if len(row) < 5 or ',' not in row[1]:
        continue
    city = row[1].split(',')[0].strip()
    g, s, b = num(row[2]), num(row[3]), num(row[4])
    cur = speedway.setdefault(city, [0, 0, 0])
    cur[0] += g; cur[1] += s; cur[2] += b
MEDALS['men']['Żużel'] = dict(speedway)

for gender in MEDALS.values():
    for sport, store in gender.items():
        gender[sport] = dict(sorted(store.items(),
                                    key=lambda kv: (-sum(kv[1]), -kv[1][0], kv[0])))

(BASE / 'medals.json').write_text(json.dumps(MEDALS, ensure_ascii=False, indent=1))
print('UNMAPPED:', sorted(set(unmapped)))
print('EXCLUDED (poza granicami):', sorted(set(excluded)))
for gender, sports in MEDALS.items():
    for sport, store in sports.items():
        tot = [sum(v[i] for v in store.values()) for i in range(3)]
        top = list(store.items())[:3]
        print(gender, sport, 'miast:', len(store), 'suma Z/S/B:', tot, 'top:', top)
