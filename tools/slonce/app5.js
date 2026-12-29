
/* ================= Zdarzenia i start ================= */
function fillCitySelect(){
  const list=CITIES.filter(c=>!ca.woj||c.woj===ca.woj);
  $('#ca-city').innerHTML=list.map(c=>'<option value="'+esc(c.name)+'"'+(c.name===ca.city.name?' selected':'')+'>#'+c.rank+' '+esc(c.name)+' ('+esc(c.woj)+')</option>').join('');
}
function init(){
  renderBaseMap();
  initMapInteractions();
  /* mapa: kontrolki */
  $('#view-seg').addEventListener('click',e=>{
    const b=e.target.closest('button[data-view]'); if(!b) return;
    mapState.view=b.dataset.view;
    $$('#view-seg button').forEach(x=>x.classList.toggle('active',x===b));
    renderMap(); if($('#detail-card').classList.contains('open')) openDetail(mapState.selected);
  });
  $('#top-seg').addEventListener('click',e=>{
    const b=e.target.closest('button[data-top]'); if(!b) return;
    mapState.top=Number(b.dataset.top);
    $$('#top-seg button').forEach(x=>x.classList.toggle('active',x===b));
    renderSunMarkers(); renderRanking(); renderMapKpiLegend();
  });
  $('#map-date').addEventListener('change',e=>{ if(e.target.value) setMapDate(e.target.value); });
  $('#map-today').addEventListener('click',()=>setMapDate(todayISO()));
  $('#map-play').addEventListener('click',toggleMapPlay);
  $('#map-day-slider').addEventListener('input',e=>{
    const y=parseISO(mapState.date).y;
    setMapDate(addDaysISO(isoOf(y,1,1),Number(e.target.value)-1));
  });
  $('#map-presets').addEventListener('click',e=>{
    const b=e.target.closest('button[data-preset]'); if(!b) return;
    setMapDate(presetISO(b.dataset.preset,parseISO(mapState.date).y));
  });
  $('#search-input').addEventListener('input',e=>{
    mapState.search=norm(e.target.value.trim());
    $('#search-clear').classList.toggle('visible',!!e.target.value);
    renderSunMarkers(); renderRanking(); renderMapKpiLegend();
  });
  $('#search-clear').addEventListener('click',()=>{
    $('#search-input').value=''; mapState.search='';
    $('#search-clear').classList.remove('visible');
    renderSunMarkers(); renderRanking(); renderMapKpiLegend();
  });
  $('#sort-toggle').addEventListener('click',()=>{
    mapState.reversed=!mapState.reversed; renderMap();
  });
  $('#cities-list').addEventListener('click',e=>{
    const b=e.target.closest('button[data-city]'); if(!b) return;
    selectCaCity(b.dataset.city,false); openDetail(b.dataset.city);
  });
  $('#layer-markers').addEventListener('click',e=>{
    const m=e.target.closest('.city-marker'); if(!m||suppressClick) return;
    selectCaCity(m.dataset.marker,false); openDetail(m.dataset.marker);
  });
  $('#layer-markers').addEventListener('keydown',e=>{
    const m=e.target.closest('.city-marker');
    if(m&&(e.key==='Enter'||e.key===' ')){ e.preventDefault(); selectCaCity(m.dataset.marker,false); openDetail(m.dataset.marker); }
  });
  $('#detail-close').addEventListener('click',()=>$('#detail-card').classList.remove('open'));
  $('#zoom-in').addEventListener('click',()=>zoomByFactor(1.35));
  $('#zoom-out').addEventListener('click',()=>zoomByFactor(1/1.35));
  $('#zoom-reset').addEventListener('click',resetMapView);
  const drawer=open=>{
    $('#sidebar').classList.toggle('open',open);
    $('#drawer-backdrop').classList.toggle('visible',open);
  };
  $('#drawer-open').addEventListener('click',()=>drawer(true));
  $('#drawer-close').addEventListener('click',()=>drawer(false));
  $('#drawer-backdrop').addEventListener('click',()=>drawer(false));
  /* metodologia */
  const dlg=$('#method-dialog');
  $('#method-open').addEventListener('click',()=>{ if(dlg.showModal) dlg.showModal(); });
  $('#method-close').addEventListener('click',()=>dlg.close());
  dlg.addEventListener('click',e=>{ if(e.target===dlg) dlg.close(); });
  /* aplikacja miasta: kontrolki */
  const wojs=[...new Set(CITIES.map(c=>c.woj))].sort((a,b)=>a.localeCompare(b,'pl'));
  $('#ca-woj').innerHTML='<option value="">Wszystkie (200 miast)</option>'
    +wojs.map(w=>'<option value="'+esc(w)+'">'+esc(w)+' ('+CITIES.filter(c=>c.woj===w).length+')</option>').join('');
  fillCitySelect();
  $('#ca-woj').addEventListener('change',e=>{
    ca.woj=e.target.value;
    if(ca.woj&&ca.city.woj!==ca.woj){
      const first=CITIES.find(c=>c.woj===ca.woj);
      fillCitySelect(); selectCaCity(first.name,false);
    } else fillCitySelect();
  });
  $('#ca-city').addEventListener('change',e=>selectCaCity(e.target.value,false));
  const presets=caPresets();
  $('#ca-presets').innerHTML=presets.map((p,i)=>'<button class="ca-btn'+(i===0?' active':'')+'" data-preset="'+i+'" type="button">'+esc(p.label)+'</button>').join('');
  ca.from=presets[0].from; ca.to=presets[0].to;
  $('#ca-from').value=ca.from; $('#ca-to').value=ca.to;
  $('#ca-presets').addEventListener('click',e=>{
    const b=e.target.closest('button[data-preset]'); if(!b) return;
    const p=presets[Number(b.dataset.preset)];
    ca.from=p.from; ca.to=p.to; $('#ca-from').value=ca.from; $('#ca-to').value=ca.to;
    $$('#ca-presets button').forEach(x=>x.classList.toggle('active',x===b));
    caRecompute(false);
  });
  const dateChange=()=>{
    ca.from=$('#ca-from').value||ca.from; ca.to=$('#ca-to').value||ca.to;
    $$('#ca-presets button').forEach(x=>x.classList.remove('active'));
    caRecompute(false);
  };
  $('#ca-from').addEventListener('change',dateChange);
  $('#ca-to').addEventListener('change',dateChange);
  $('#ca-dst').addEventListener('change',e=>{ ca.useDst=e.target.checked; renderCaAll(); });
  $('#ca-twilight').addEventListener('change',e=>{ ca.showTwilight=e.target.checked; renderCaCharts(); });
  $('#ca-modes').addEventListener('click',e=>{
    const b=e.target.closest('button[data-mode]'); if(!b) return;
    ca.mode=b.dataset.mode;
    $$('#ca-modes button').forEach(x=>x.classList.toggle('active',x===b));
    renderDeltaChart();
  });
  $('#ca-slider').addEventListener('input',e=>{ stopCaPlay(); ca.idx=Number(e.target.value); renderCaSelected(); });
  $('#ca-play').addEventListener('click',()=>{
    if(ca.playing){ stopCaPlay(); return; }
    ca.playing=true; $('#ca-play').textContent='⏸ Pauza';
    ca.timer=setInterval(()=>{
      ca.idx=ca.idx>=ca.series.length-1?0:ca.idx+1;
      renderCaSelected();
    },ca.speed===1?110:38);
  });
  $('#ca-speed').addEventListener('click',()=>{
    ca.speed=ca.speed===1?3:1; $('#ca-speed').textContent=ca.speed+'×';
    if(ca.playing){ stopCaPlay(); $('#ca-play').click(); }
  });
  $('#ca-jumps').addEventListener('click',e=>{
    const b=e.target.closest('button[data-jump]'); if(!b) return;
    const ex=ca.extremes;
    const target={start:ca.series[0].iso,end:ca.series[ca.series.length-1].iso,
      es:ex.earliestSunset.iso,sd:ex.shortestDay.iso,ls:ex.latestSunrise.iso,today:todayISO()}[b.dataset.jump];
    const idx=ca.series.findIndex(r=>r.iso===target);
    if(idx>=0){ stopCaPlay(); ca.idx=idx; renderCaSelected(); }
  });
  $('#ca-table-body').addEventListener('click',e=>{
    const tr=e.target.closest('tr[data-idx]'); if(!tr) return;
    stopCaPlay(); ca.idx=Number(tr.dataset.idx); renderCaSelected();
  });
  attachChartEvents($('#sun-chart'));
  attachChartEvents($('#delta-chart'));
  let resizeTimer=null;
  window.addEventListener('resize',()=>{ clearTimeout(resizeTimer); resizeTimer=setTimeout(renderCaCharts,150); });
  /* start */
  setMapDate(todayISO());
  caRecompute(false);
  openDetail('Warszawa');
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',init);
else init();
</script>
</body>
</html>
