import json, re, pathlib
root = pathlib.Path('/home/hatch/workspace/dobreliczby')
mapa = (root/'public/mapa/index.html').read_text()
css = re.search(r'<style>(.*?)</style>', mapa, re.S).group(1)
script = mapa[mapa.index('<script>', 107000)+8:]

def seg(start, end):
    a = script.index(start); b = script.index(end, a)
    return script[a:b]

# geometria: granice, województwa, rzeki, jeziora, stolice, projekcja
geo = seg('const BORDER_ARCS', '// ---------------------------------------------------------------- sport data')
# silnik: renderBaseMap + pan/zoom (bez ringSegments/renderMarkers - mamy własne markery)
engine = seg('function renderBaseMap', '// Ring segments')
engine += seg('// ---------------------------------------------------------------- pan & zoom', 'function showTooltip')
# helpers używane przez silnik
helpers = "const clamp2 = clamp;\n"

# miasta z data.json + województwo z położenia w polygonie
arcs = re.findall(r'"([^"]*)"', seg('const BORDER_ARCS', 'const VOIVODESHIPS'))
def dec(enc):
    nums = [int(x, 36) for x in enc.split(',')]
    pts = [[nums[0]/1e5, nums[1]/1e5]]
    for i in range(2, len(nums), 2):
        pts.append([pts[-1][0]+nums[i]/1e5, pts[-1][1]+nums[i+1]/1e5])
    return pts
decoded = [dec(x) for x in arcs]
voiv = []
for m in re.finditer(r'name: "([^"]+)", terc: "(\d+)", rings: \[(\[[^\]]*\])\]',
                     seg('const VOIVODESHIPS', 'const POLAND_OUTLINE')):
    voiv.append((m.group(1), json.loads(m.group(3))))
def ring(refs):
    pts = []
    for r in refs:
        arc = decoded[r] if r >= 0 else decoded[-r-1][::-1]
        pts += arc[1:] if pts else arc
    return pts
polys = [(n, ring(refs)) for n, refs in voiv]
def inside(x, y, poly):
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i+1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1:
            c = not c
    return c
cities_raw = json.loads((root/'public/mapa/data.json').read_text())['society']
cities = []
for i, c in enumerate(sorted(cities_raw, key=lambda x: -x['population'])):
    lat, lon = c['coords']
    woj = [n for n, p in polys if inside(lon, lat, p)]
    assert len(woj) == 1, (c['name'], woj)
    cities.append({'rank': i+1, 'name': c['name'], 'woj': woj[0],
                   'lat': lat, 'lon': lon, 'pop': c['population']})
assert len(cities) == 200
cities_js = json.dumps(cities, ensure_ascii=False, separators=(',', ':'))

tpl = (root/'tools/slonce/template.html').read_text()
tpl2 = (root/'tools/slonce/template2.html').read_text()
app = ''.join((root/f'tools/slonce/app{i}.js').read_text() for i in ['', '2', '3', '4', '5'])
app = app.replace('__CITIES_JS__', cities_js)
app = app.replace('__GEO_JS__', geo)
app = app.replace('__ENGINE_JS__', engine)

overrides = """
/* Słońce: drobne nadpisania */
#top-seg { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); }
#top-seg button { padding:7px 2px; font-size:12px; }
.sun-controls .segmented button.active { background:linear-gradient(135deg,#f59e0b,#f97316); border-color:#f59e0b; color:#fff; }
"""
html = tpl.replace('__CSS__', css + overrides) + tpl2 + app
out = root/'public/slonce/index.html'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html)
print(out, len(html)//1024, 'KB')
print('cities', len(cities), 'geo KB', len(geo)//1024, 'engine KB', len(engine)//1024, 'css KB', len(css)//1024)
