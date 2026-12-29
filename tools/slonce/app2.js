
/* ================= Mapa ================= */
const view = {k:1,x:0,y:0};
let suppressClick=false;
__ENGINE_JS__

const VIEWS = {
  sunrise:{label:'Wschód słońca', unit:'godzina', get:r=>r.srCET+r.dstOffsetSec, fmt:v=>fmtTime(v), short:v=>fmtTime(v),
    stops:['#fbbf24','#f97316','#7c3aed','#1e1b4b'], rankLabel:'Najwcześniejszy wschód', asc:true},
  sunset:{label:'Zachód słońca', unit:'godzina', get:r=>r.ssCET+r.dstOffsetSec, fmt:v=>fmtTime(v), short:v=>fmtTime(v),
    stops:['#1e3a8a','#7c3aed','#f97316','#fbbf24'], rankLabel:'Najpóźniejszy zachód', asc:false},
  length:{label:'Długość dnia', unit:'godziny', get:r=>r.lenSec, fmt:v=>fmtDur(v), short:v=>fmtDurShort(v),
    stops:['#1e1b4b','#2563eb','#f59e0b','#fde68a'], rankLabel:'Najdłuższy dzień', asc:false},
};
function hexRgb(h){ return [parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)]; }
function scaleColor(stops,t){
  t=clamp(t,0,1); const seg=Math.min(stops.length-2,Math.floor(t*(stops.length-1)));
  const f=t*(stops.length-1)-seg, a=hexRgb(stops[seg]), b=hexRgb(stops[seg+1]);
  return 'rgb('+a.map((v,i)=>Math.round(v+(b[i]-v)*f)).join(',')+')';
}
const mapState = { view:'sunrise', date:todayISO(), top:0, search:'', reversed:false,
  selected:'Warszawa', playing:false, playTimer:null, rows:[], min:0, max:0 };
function mapRows(){
  const v=VIEWS[mapState.view];
  const rows=CITIES.map(c=>{ const r=calcDay(mapState.date,c); return {city:c,rec:r,value:v.get(r)}; });
  mapState.min=Math.min(...rows.map(r=>r.value));
  mapState.max=Math.max(...rows.map(r=>r.value));
  const dir=(v.asc?1:-1)*(mapState.reversed?-1:1);
  rows.sort((a,b)=>dir*(a.value-b.value)||a.city.rank-b.city.rank);
  rows.forEach((r,i)=>r.rank=i+1);
  mapState.rows=rows;
  return rows;
}
function visibleRows(){
  let rows=mapState.rows;
  if(mapState.search) rows=rows.filter(r=>norm(r.city.name+' '+r.city.woj).includes(mapState.search));
  if(mapState.top) rows=rows.slice(0,mapState.top);
  return rows;
}
/* Kółka miast: wszystkie równej wielkości, każde z liczbą w środku.
   Rozmiar liczymy w pikselach ekranu (kompensacja skali SVG), więc
   kółka nie rosną przy zoomie — miasta się rozdzielają. Większe miasta
   rysujemy na wierzchu, żeby w aglomeracjach ich liczby były widoczne. */
let lastLabelK=1, labelTimer=null;
const _applyViewOrig=applyView;
applyView=function(){
  _applyViewOrig();
  /* warstwa liczb podąża za zoomem tak samo jak kółka */
  requestAnimationFrame(()=>{
    const inv=(1/view.k).toFixed(4);
    $$('#layer-marker-labels .marker-label').forEach(g=>
      g.setAttribute('transform','translate('+g.dataset.x+' '+g.dataset.y+') scale('+inv+')'));
  });
  if(Math.abs(Math.log(view.k/lastLabelK))>0.14){
    clearTimeout(labelTimer);
    labelTimer=setTimeout(()=>{ lastLabelK=view.k; renderSunMarkers(); },130);
  }
};
let resizeTimer=null;
window.addEventListener('resize',()=>{
  clearTimeout(resizeTimer);
  resizeTimer=setTimeout(renderSunMarkers,180);
});
function displayScale(){
  const rect=$('#poland-svg').getBoundingClientRect();
  const s=Math.min(rect.width/1000,rect.height/940);
  return s>0.05?s:0.72;
}
const SUN_RAD_PX=17;      /* średnica 34 px dla każdego miasta */
const SUN_FONT_PX=11;
function renderSunMarkers(){
  const v=VIEWS[mapState.view], rows=visibleRows();
  const span=(mapState.max-mapState.min)||1;
  const ds=displayScale(), k=view.k;
  const items=rows.map(r=>{
    const [x,y]=proj(r.city.lat,r.city.lon);
    const label=v.short(r.value).replace(/^0/,'');
    const showName=r.city.name===mapState.selected||k>=2;
    return {r,x,y,label,showName};
  });
  /* z-order: mniejsze miasta pod spodem, większe na wierzchu, wybrane ostatnie.
     WAŻNE: wszystkie kółka rysujemy najpierw, a wszystkie liczby w osobnej
     warstwie na samym wierzchu — inaczej sąsiednie kółko zasłania liczbę
     poprzedniego miasta (przy 200 kółkach w wąskim panelu większość liczb
     znikała pod sąsiadami). Liczba: biały tekst z mocną ciemną obwódką
     (paint-order:stroke), czytelny też na żółtych kółkach. */
  const ordered=[...items].sort((a,b)=>
    (a.r.city.name===mapState.selected)-(b.r.city.name===mapState.selected)
    ||b.r.city.rank-a.r.city.rank);
  const rad=SUN_RAD_PX/ds;
  const circles=ordered.map(it=>{
    const r=it.r, sel=r.city.name===mapState.selected;
    const color=scaleColor(v.stops,(r.value-mapState.min)/span);
    return '<g class="city-marker'+(sel?' selected':'')+'" data-marker="'+esc(r.city.name)+'" data-x="'+it.x.toFixed(1)+'" data-y="'+it.y.toFixed(1)+'" data-labelled="1" data-rad-px="'+SUN_RAD_PX+'" data-font-px="'+SUN_FONT_PX+'" data-label-text="'+esc(it.label)+'" tabindex="0" role="button" aria-label="'+esc(r.city.name+': '+v.label.toLowerCase()+' '+v.fmt(r.value))+'" transform="translate('+it.x.toFixed(1)+' '+it.y.toFixed(1)+') scale('+(1/k).toFixed(4)+')">'
      +'<g class="city-marker-inner" filter="url(#markerGlow)">'
      +'<circle r="'+rad.toFixed(1)+'" fill="'+color+'" fill-opacity="0.92" stroke="'+(sel?'#0b1220':'#ffffff')+'" stroke-width="'+((sel?2.6:1.2)/ds).toFixed(2)+'"/>'
      +'</g></g>';
  }).join('');
  const labels=ordered.map(it=>{
    const name=it.showName
      ?'<text class="city-label-text" y="'+((SUN_RAD_PX+14)/ds).toFixed(1)+'" style="font-size:'+(12/ds).toFixed(1)+'px">'+esc(it.r.city.name)+'</text>':'';
    return '<g class="marker-label" data-x="'+it.x.toFixed(1)+'" data-y="'+it.y.toFixed(1)+'" transform="translate('+it.x.toFixed(1)+' '+it.y.toFixed(1)+') scale('+(1/k).toFixed(4)+')">'
      +'<text class="marker-time" dy="'+(SUN_FONT_PX*0.36/ds).toFixed(1)+'" style="font-size:'+(SUN_FONT_PX/ds).toFixed(1)+'px;stroke-width:'+(3.2/ds).toFixed(2)+'px">'+esc(it.label)+'</text>'
      +name+'</g>';
  }).join('');
  $('#layer-markers').innerHTML=circles+'<g id="layer-marker-labels">'+labels+'</g>';
}
function renderRanking(){
  const v=VIEWS[mapState.view], rows=visibleRows();
  const span=(mapState.max-mapState.min)||1;
  $('#list-title').textContent=(mapState.reversed?'Ranking odwrotny':'Ranking: '+v.rankLabel.toLowerCase())+' ('+rows.length+')';
  $('#cities-list').innerHTML=rows.length?rows.map(r=>{
    const pct=8+92*(r.value-mapState.min)/span;
    const color=scaleColor(v.stops,(r.value-mapState.min)/span);
    return '<button type="button" class="city-row'+(r.city.name===mapState.selected?' selected':'')+'" data-city="'+esc(r.city.name)+'">'
      +'<span class="city-row-header"><span class="city-row-left"><span class="rank-num'+(r.rank<=3?' top3':'')+'">'+r.rank+'</span>'
      +'<span><span class="city-row-name">'+esc(r.city.name)+'</span><br><span class="city-row-sub">woj. '+esc(r.city.woj)+' · wsch. '+fmtTime(r.rec.srCET+r.rec.dstOffsetSec)+' · zach. '+fmtTime(r.rec.ssCET+r.rec.dstOffsetSec)+' · dzień '+fmtDur(r.rec.lenSec)+'</span></span></span>'
      +'<b style="font-variant-numeric:tabular-nums">'+esc(v.fmt(r.value))+'</b></span>'
      +'<span class="rank-bar-track"><span class="rank-bar-seg" style="display:block;height:100%;width:'+pct.toFixed(1)+'%;background:'+color+'"></span></span></button>';
  }).join(''):'<div class="empty-state">Brak miast dla tego wyszukiwania.</div>';
}
function renderMapKpiLegend(){
  const v=VIEWS[mapState.view], rows=mapState.rows;
  const first=rows[0], last=rows[rows.length-1];
  const diffMin=Math.round((mapState.max-mapState.min)/60);
  $('#sun-kpi').innerHTML=
    '<div class="stat-card"><span class="stat-label">'+esc(v.label)+' · '+fmtDateShort(mapState.date)+'</span><span class="stat-value sm">'+esc(first.city.name)+' '+esc(v.fmt(first.value))+'</span></div>'
    +'<div class="stat-card"><span class="stat-label">Drugi koniec Polski</span><span class="stat-value sm">'+esc(last.city.name)+' '+esc(v.fmt(last.value))+'</span></div>'
    +'<div class="stat-card"><span class="stat-label">Różnica w kraju</span><span class="stat-value">'+diffMin+' min</span></div>'
    +'<div class="stat-card"><span class="stat-label">Miasta na mapie</span><span class="stat-value">'+visibleRows().length+'<span style="font-size:13px;color:var(--text-muted)"> / 200</span></span></div>';
  $('#sun-legend').innerHTML='<div class="lg-title">'+esc(v.label)+' · '+fmtDateLong(mapState.date)+' (czas zegarowy)</div>'
    +'<div class="lg-bar" style="background:linear-gradient(90deg,'+v.stops.join(',')+')"></div>'
    +'<div class="lg-ends"><span>'+esc(v.fmt(mapState.min))+'</span><span>'+esc(v.fmt(mapState.max))+'</span></div>';
  $('#sun-footnote').innerHTML='<strong>Jak czytać:</strong> kolor kółka = '+esc(v.label.toLowerCase())+' w dniu '+fmtDatePL(mapState.date)+', liczba w kółku to ta sama wartość. Wszystkie kółka mają tę samą wielkość; w aglomeracjach (Śląsk, Trójmiasto) przy widoku całej Polski częściowo się nakładają — powiększ mapę (+) albo użyj filtra Top 20/50/100, aby je rozdzielić. Godziny dla centrów miast, czas Europe/Warsaw, algorytm NOAA.';
}
function renderMap(){ mapRows(); renderSunMarkers(); renderRanking(); renderMapKpiLegend(); }
function rowOf(name){ return mapState.rows.find(r=>r.city.name===name); }
function showTooltip(name,e,stage,tip){
  const r=rowOf(name); if(!r){ tip.classList.remove('visible'); return; }
  const v=VIEWS[mapState.view];
  tip.innerHTML='<div class="tt-title">'+esc(r.city.name)+' <span class="tt-count">#'+r.rank+'</span></div>'
    +'<div class="tt-list">'
    +'<div class="tt-item"><span>🌅 Wschód</span><b>'+fmtTime(r.rec.srCET+r.rec.dstOffsetSec,true)+'</b></div>'
    +'<div class="tt-item"><span>🌇 Zachód</span><b>'+fmtTime(r.rec.ssCET+r.rec.dstOffsetSec,true)+'</b></div>'
    +'<div class="tt-item"><span>☀️ Długość dnia</span><b>'+fmtDur(r.rec.lenSec)+'</b></div>'
    +'<div class="tt-item"><span>'+esc(v.label)+'</span><b>'+esc(v.fmt(r.value))+'</b></div></div>';
  const rect=stage.getBoundingClientRect();
  tip.classList.add('visible');
  let x=e.clientX-rect.left+16, y=e.clientY-rect.top+16;
  x=Math.min(x,rect.width-tip.offsetWidth-10); y=Math.min(y,rect.height-tip.offsetHeight-10);
  tip.style.left=Math.max(8,x)+'px'; tip.style.top=Math.max(8,y)+'px';
}
function openDetail(name){
  const r=rowOf(name); if(!r) return;
  mapState.selected=name;
  const v=VIEWS[mapState.view], rec=r.rec, off=rec.dstOffsetSec;
  $('#detail-city-name').textContent=r.city.name;
  $('#detail-city-meta').textContent='woj. '+r.city.woj+' · '+r.city.pop.toLocaleString('pl-PL')+' mieszkańców · '+fmtDateLong(mapState.date);
  $('#detail-body').innerHTML=
    '<div class="kpi-grid">'
    +'<div class="kpi-box"><div class="kpi-lbl">🌅 Wschód</div><div class="kpi-val" style="color:#d97706">'+fmtTime(rec.srCET+off,true)+'</div></div>'
    +'<div class="kpi-box"><div class="kpi-lbl">🌇 Zachód</div><div class="kpi-val" style="color:#2563eb">'+fmtTime(rec.ssCET+off,true)+'</div></div>'
    +'<div class="kpi-box"><div class="kpi-lbl">☀️ Długość dnia</div><div class="kpi-val">'+fmtDur(rec.lenSec)+'</div></div>'
    +'<div class="kpi-box"><div class="kpi-lbl">Miejsce: '+esc(v.rankLabel.toLowerCase())+'</div><div class="kpi-val">#'+r.rank+'<span style="font-size:13px;color:var(--text-muted)"> / 200</span></div></div>'
    +'</div>'
    +'<p style="font-size:13.5px;color:var(--text-secondary);margin:10px 0">Świt cywilny '+fmtTime(rec.dwCET+off)+' · południe słoneczne '+fmtTime(rec.nnCET+off)+' · zmierzch cywilny '+fmtTime(rec.dkCET+off)+'.</p>'
    +'<button type="button" class="detail-action-btn sun" id="detail-goto">Wykresy roczne miasta ↓</button>';
  $('#detail-card').classList.add('open');
  $('#detail-goto').addEventListener('click',()=>{ selectCaCity(name,true); });
  renderSunMarkers(); renderRanking();
}
function setMapDate(iso,keepPlay){
  mapState.date=iso;
  $('#map-date').value=iso;
  const {y}=parseISO(iso);
  const doy=Math.round((parseISO(iso).dt-Date.UTC(y,0,1))/86400000)+1;
  const slider=$('#map-day-slider');
  slider.max=((y%4===0&&y%100!==0)||y%400===0)?366:365;
  slider.value=doy;
  $$('#map-presets .chip').forEach(ch=>ch.classList.toggle('active',presetISO(ch.dataset.preset,y)===iso));
  renderMap();
  if($('#detail-card').classList.contains('open')) openDetail(mapState.selected);
  if(!keepPlay) stopMapPlay();
}
function presetISO(kind,y){
  return {winter:isoOf(y,12,21),summer:isoOf(y,6,21),spring:isoOf(y,3,20),autumn:isoOf(y,9,23)}[kind];
}
function stopMapPlay(){
  mapState.playing=false; clearInterval(mapState.playTimer);
  $('#map-play').textContent='▶ Rok';
}
function toggleMapPlay(){
  if(mapState.playing){ stopMapPlay(); return; }
  mapState.playing=true; $('#map-play').textContent='⏸ Pauza';
  mapState.playTimer=setInterval(()=>{
    const next=addDaysISO(mapState.date,3);
    setMapDate(parseISO(next).y!==parseISO(mapState.date).y?isoOf(parseISO(mapState.date).y,1,1):next,true);
  },90);
}
