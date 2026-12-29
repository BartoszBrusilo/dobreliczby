
/* ================= Aplikacja miasta ================= */
const ca = { city:CITIES[0], woj:'', from:'', to:'', useDst:true, showTwilight:true,
  mode:'rsDelta', series:[], extremes:null, idx:0, hover:null, playing:false, speed:1, timer:null };
function caPresets(){
  const today=todayISO(), y=parseISO(today).y;
  const last=(m,d)=>{ const c=isoOf(y,m,d); return c<=today?c:isoOf(y-1,m,d); };
  const eq=last(9,23), eqY=parseISO(eq).y;
  const win=last(12,21), winY=parseISO(win).y;
  const sum=last(6,21), sumY=parseISO(sum).y;
  return [
    {label:'Równonoc → Równonoc', from:eq, to:isoOf(eqY+1,3,20)},
    {label:'Przesilenie → Wiosna', from:win, to:isoOf(winY+1,3,20)},
    {label:'Zima → Lato', from:win, to:isoOf(winY+1,6,21)},
    {label:'Lato → Zima', from:sum, to:isoOf(sumY,12,21)},
    {label:'Cały rok '+y, from:isoOf(y,1,1), to:isoOf(y,12,31)},
  ];
}
function disp(base,rec){ return ca.useDst ? base+rec.dstOffsetSec : base; }
function caRecompute(keepIdx){
  stopCaPlay();
  let from=ca.from, to=ca.to;
  if(to<from){ const t=from; from=to; to=t; }
  const maxTo=addDaysISO(from,1500); if(to>maxTo) to=maxTo;
  const prevISO=keepIdx&&ca.series[ca.idx]?ca.series[ca.idx].iso:todayISO();
  const series=[]; let prev=calcDay(addDaysISO(from,-1),ca.city);
  for(let iso=from; iso<=to; iso=addDaysISO(iso,1)){
    const r=calcDay(iso,ca.city);
    r.dSr=r.srCET-prev.srCET; r.dSs=r.ssCET-prev.ssCET; r.dLen=r.lenSec-prev.lenSec;
    series.push(r); prev=r;
  }
  const ref=series.some(r=>r.iso===todayISO())?todayISO():series[Math.floor(series.length/2)].iso;
  ca.series=series; ca.extremes=calcExtremes(ref,ca.city);
  const ex=ca.extremes;
  for(const r of series){
    r.srVsLatest=r.srCET-ex.latestSunrise.srCET;
    r.srVsEarliest=r.srCET-ex.earliestSunrise.srCET;
    r.ssVsEarliest=r.ssCET-ex.earliestSunset.ssCET;
    r.ssVsLatest=r.ssCET-ex.latestSunset.ssCET;
    r.lenVsMin=r.lenSec-ex.shortestDay.lenSec;
    r.lenVsMax=r.lenSec-ex.longestDay.lenSec;
  }
  const mi=series.findIndex(r=>r.iso===prevISO);
  ca.idx=mi>=0?mi:Math.floor(series.length/2);
  $('#ca-slider').max=Math.max(0,series.length-1);
  $('#ca-city-info').innerHTML='<strong>#'+ca.city.rank+' '+esc(ca.city.name)+'</strong> (woj. '+esc(ca.city.woj)+') · '
    +ca.city.pop.toLocaleString('pl-PL')+' mieszkańców (GUS 2025) · '+ca.city.lat.toFixed(4)+'°N, '+ca.city.lon.toFixed(4)+'°E';
  $('#ca-title').textContent='Słońce w mieście '+ca.city.name+', dzień po dniu';
  renderCaAll();
}
function renderCaAll(){ renderCaKpis(); renderCaCharts(); renderCaTable();
  $('#ca-slider').value=ca.idx; $('#ca-slider-date').textContent=fmtDatePL(ca.series[ca.idx].iso); }
function renderCaSelected(){ renderCaKpis(); renderCaCharts();
  $('#ca-slider').value=ca.idx; $('#ca-slider-date').textContent=fmtDatePL(ca.series[ca.idx].iso);
  const body=$('#ca-table-body'), old=body.querySelector('tr.selected');
  if(old) old.classList.remove('selected');
  const row=body.children[ca.idx];
  if(row){ row.classList.add('selected'); if($('#ca-table-details').open) row.scrollIntoView({block:'nearest'}); } }
function renderCaKpis(){
  const r=ca.series[ca.idx], ex=ca.extremes; if(!r||!ex) return;
  const dstBadge=ca.useDst?(r.dstOffsetSec?'CEST (UTC+2)':'CET (UTC+1)'):'stały CET';
  $('#ca-kpis').innerHTML=
    '<div class="ca-kpi"><div class="k-label"><span>🌅 Wschód słońca</span><span>'+fmtDatePL(r.iso)+'</span></div>'
    +'<div class="k-value" style="color:#f59e0b">'+fmtTime(disp(r.srCET,r),true)+'</div><div class="k-sub">'
    +'<span>vs poprzedni dzień <strong class="'+(r.dSr<0?'pos':r.dSr>0?'warn':'')+'">'+fmtLaterEarlier(r.dSr)+'</strong></span>'
    +'<span>vs najpóźniejszy wschód <strong>'+fmtLaterEarlier(r.srVsLatest)+' ('+fmtDateShort(ex.latestSunrise.iso)+')</strong></span>'
    +'<span>vs najwcześniejszy wschód <strong>'+fmtLaterEarlier(r.srVsEarliest)+' ('+fmtDateShort(ex.earliestSunrise.iso)+')</strong></span></div></div>'
    +'<div class="ca-kpi"><div class="k-label"><span>🌇 Zachód słońca</span><span>'+dstBadge+'</span></div>'
    +'<div class="k-value" style="color:#60a5fa">'+fmtTime(disp(r.ssCET,r),true)+'</div><div class="k-sub">'
    +'<span>vs poprzedni dzień <strong class="'+(r.dSs>0?'pos':r.dSs<0?'neg':'')+'">'+fmtLaterEarlier(r.dSs)+'</strong></span>'
    +'<span>vs najwcześniejszy zachód <strong>'+fmtLaterEarlier(r.ssVsEarliest)+' ('+fmtDateShort(ex.earliestSunset.iso)+')</strong></span>'
    +'<span>vs najpóźniejszy zachód <strong>'+fmtLaterEarlier(r.ssVsLatest)+' ('+fmtDateShort(ex.latestSunset.iso)+')</strong></span></div></div>'
    +'<div class="ca-kpi"><div class="k-label"><span>☀️ Długość dnia</span><span>południe '+fmtTime(disp(r.nnCET,r))+'</span></div>'
    +'<div class="k-value">'+fmtDur(r.lenSec)+'</div><div class="k-sub">'
    +'<span>vs poprzedni dzień <strong class="'+(r.dLen>0?'pos':r.dLen<0?'neg':'')+'">'+fmtSigned(r.dLen)+'</strong></span>'
    +'<span>vs najkrótszy dzień <strong>+'+fmtDur(r.lenVsMin)+' ('+fmtDateShort(ex.shortestDay.iso)+')</strong></span>'
    +'<span>vs najdłuższy dzień <strong>−'+fmtDur(-r.lenVsMax)+' ('+fmtDateShort(ex.longestDay.iso)+')</strong></span></div></div>'
    +'<div class="ca-kpi"><div class="k-label"><span>Ekstrema sezonu</span><span>'+ex.wYear+'/'+ex.sYear+'</span></div><div class="k-sub" style="font-size:13.5px;margin-top:2px">'
    +'<span>Najwcz. zachód <strong style="color:#a5b4fc">'+fmtDateShort(ex.earliestSunset.iso)+' · '+fmtTime(disp(ex.earliestSunset.ssCET,ex.earliestSunset))+'</strong></span>'
    +'<span>Najkrótszy dzień <strong style="color:#fda4af">'+fmtDateShort(ex.shortestDay.iso)+' · '+fmtDur(ex.shortestDay.lenSec)+'</strong></span>'
    +'<span>Najpóźn. wschód <strong style="color:#fdba74">'+fmtDateShort(ex.latestSunrise.iso)+' · '+fmtTime(disp(ex.latestSunrise.srCET,ex.latestSunrise))+'</strong></span>'
    +'<span>Najwcz. wschód <strong>'+fmtDateShort(ex.earliestSunrise.iso)+' · '+fmtTime(disp(ex.earliestSunrise.srCET,ex.earliestSunrise))+'</strong></span>'
    +'<span>Najpóźn. zachód <strong>'+fmtDateShort(ex.latestSunset.iso)+' · '+fmtTime(disp(ex.latestSunset.ssCET,ex.latestSunset))+'</strong></span></div></div>';
}
function renderCaTable(){
  const ex=ca.extremes;
  $('#ca-table-count').textContent=ca.series.length;
  $('#ca-table-body').innerHTML=ca.series.map((r,i)=>{
    const badges=[];
    if(r.iso===ex.earliestSunset.iso) badges.push('<span class="badge b-es">NWZ</span>');
    if(r.iso===ex.shortestDay.iso) badges.push('<span class="badge b-sd">min</span>');
    if(r.iso===ex.latestSunrise.iso) badges.push('<span class="badge b-ls">NPW</span>');
    if(r.dstSwitch) badges.push('<span class="badge b-dst">czas</span>');
    return '<tr data-idx="'+i+'" class="'+(i===ca.idx?'selected':'')+'"><td>'+fmtDatePL(r.iso)+badges.join('')+'</td>'
      +'<td style="color:#f59e0b">'+fmtTime(disp(r.srCET,r),true)+'</td>'
      +'<td class="'+(r.dSr<0?'pos':r.dSr>0?'warn':'')+'">'+fmtSigned(r.dSr)+'</td><td>'+fmtSigned(r.srVsLatest)+'</td>'
      +'<td style="color:#60a5fa">'+fmtTime(disp(r.ssCET,r),true)+'</td>'
      +'<td class="'+(r.dSs>0?'pos':r.dSs<0?'neg':'')+'">'+fmtSigned(r.dSs)+'</td><td>'+fmtSigned(r.ssVsEarliest)+'</td>'
      +'<td>'+fmtDur(r.lenSec)+'</td><td class="'+(r.dLen>0?'pos':r.dLen<0?'neg':'')+'">'+fmtSigned(r.dLen)+'</td>'
      +'<td>+'+fmtDur(r.lenVsMin)+'</td></tr>';
  }).join('');
}
function stopCaPlay(){ ca.playing=false; clearInterval(ca.timer); const b=$('#ca-play'); if(b) b.textContent='▶ Odtwarzaj'; }
function selectCaCity(name,scroll){
  const c=CITIES.find(x=>x.name===name); if(!c) return;
  ca.city=c; $('#ca-city').value=name;
  mapState.selected=name;
  caRecompute(true); renderSunMarkers(); renderRanking();
  if(scroll) $('#miasto').scrollIntoView({behavior:'smooth'});
}
