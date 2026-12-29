
/* Wykresy (canvas, retina) */
const PAD={l:58,r:18,t:22,b:30};
function setupCanvas(canvas,cssH){
  const dpr=Math.min(window.devicePixelRatio||1,2);
  const w=canvas.parentElement.clientWidth||800;
  canvas.width=Math.round(w*dpr); canvas.height=Math.round(cssH*dpr);
  canvas.style.width=w+'px'; canvas.style.height=cssH+'px';
  const ctx=canvas.getContext('2d'); ctx.setTransform(dpr,0,0,dpr,0,0);
  return {ctx,w,h:cssH};
}
function niceTicks(min,max,count){
  count=count||5; const span=(max-min)||1, raw=span/count;
  const mag=Math.pow(10,Math.floor(Math.log10(raw))), n=raw/mag;
  const step=(n<=1?1:n<=2?2:n<=5?5:10)*mag, ticks=[];
  for(let v=Math.floor(min/step)*step; v<=max+step*0.001; v+=step) if(v>=min-step*0.001) ticks.push(v);
  return ticks;
}
function drawXAxis(ctx,w,h,s){
  const pw=w-PAD.l-PAD.r, n=s.length; if(n<2) return;
  ctx.font='11px system-ui,sans-serif'; ctx.fillStyle='#94a3b8'; ctx.textAlign='center';
  const step=Math.max(1,Math.ceil(n/(pw/78)));
  for(let i=0;i<n;i+=step){
    const x=PAD.l+(i/(n-1))*pw;
    ctx.strokeStyle='rgba(148,163,184,0.1)'; ctx.beginPath(); ctx.moveTo(x,PAD.t); ctx.lineTo(x,h-PAD.b); ctx.stroke();
    ctx.fillText(fmtDateShort(s[i].iso),x,h-10);
  }
}
function markerLine(ctx,s,h,w,iso,color,label){
  const idx=s.findIndex(r=>r.iso===iso); if(idx<0) return;
  const pw=w-PAD.l-PAD.r, x=PAD.l+(s.length>1?(idx/(s.length-1))*pw:pw/2);
  ctx.save(); ctx.setLineDash([4,4]); ctx.strokeStyle=color; ctx.lineWidth=1.25;
  ctx.beginPath(); ctx.moveTo(x,PAD.t); ctx.lineTo(x,h-PAD.b); ctx.stroke(); ctx.setLineDash([]);
  ctx.font='bold 10px system-ui,sans-serif'; ctx.fillStyle=color;
  ctx.textAlign=x>w-80?'right':'left'; ctx.fillText(label,x+(x>w-80?-4:4),PAD.t+10); ctx.restore();
}
function cursorLine(ctx,s,h,w){
  const ai=ca.hover!==null?ca.hover:ca.idx, pw=w-PAD.l-PAD.r;
  const x=PAD.l+(s.length>1?(ai/(s.length-1))*pw:pw/2);
  ctx.strokeStyle='rgba(255,255,255,0.5)'; ctx.lineWidth=1;
  ctx.beginPath(); ctx.moveTo(x,PAD.t); ctx.lineTo(x,h-PAD.b); ctx.stroke();
  return {ai,x};
}
function renderCaCharts(){ renderSunChart(); renderDeltaChart(); }
function renderSunChart(){
  const {ctx,w,h}=setupCanvas($('#sun-chart'),310), s=ca.series; if(!s.length) return;
  const pw=w-PAD.l-PAD.r, ph=h-PAD.t-PAD.b;
  let yMin=Infinity,yMax=-Infinity;
  for(const r of s){
    const sr=disp(r.srCET,r), ss=disp(r.ssCET,r);
    const dw=ca.showTwilight&&!isNaN(r.dwCET)?disp(r.dwCET,r):sr;
    const dk=ca.showTwilight&&!isNaN(r.dkCET)?disp(r.dkCET,r):ss;
    yMin=Math.min(yMin,dw,sr); yMax=Math.max(yMax,dk,ss);
  }
  yMin=Math.floor(yMin/3600)*3600; yMax=Math.ceil(yMax/3600)*3600;
  const xOf=i=>PAD.l+(s.length>1?(i/(s.length-1))*pw:pw/2);
  const yOf=v=>PAD.t+(1-(v-yMin)/((yMax-yMin)||1))*ph;
  const hStep=(yMax-yMin)/3600>12?2:1;
  ctx.font='11px system-ui,sans-serif'; ctx.textAlign='right'; ctx.fillStyle='#94a3b8';
  for(let hr=Math.ceil(yMin/3600);hr<=Math.floor(yMax/3600);hr+=hStep){
    const y=yOf(hr*3600);
    ctx.strokeStyle='rgba(148,163,184,0.14)'; ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(w-PAD.r,y); ctx.stroke();
    ctx.fillText(pad2(hr)+':00',PAD.l-8,y+4);
  }
  drawXAxis(ctx,w,h,s);
  if(ca.showTwilight){
    ctx.beginPath(); let started=false;
    s.forEach((r,i)=>{ if(isNaN(r.dkCET))return; const x=xOf(i),y=yOf(disp(r.dkCET,r));
      if(!started){ctx.moveTo(x,y);started=true;}else ctx.lineTo(x,y); });
    for(let i=s.length-1;i>=0;i--){ if(!isNaN(s[i].dwCET)) ctx.lineTo(xOf(i),yOf(disp(s[i].dwCET,s[i]))); }
    ctx.closePath(); ctx.fillStyle='rgba(96,165,250,0.11)'; ctx.fill();
  }
  const grad=ctx.createLinearGradient(0,PAD.t,0,h-PAD.b);
  grad.addColorStop(0,'rgba(96,165,250,0.30)'); grad.addColorStop(0.5,'rgba(245,158,11,0.24)'); grad.addColorStop(1,'rgba(245,158,11,0.12)');
  ctx.beginPath();
  s.forEach((r,i)=>{ const x=xOf(i),y=yOf(disp(r.ssCET,r)); i?ctx.lineTo(x,y):ctx.moveTo(x,y); });
  for(let i=s.length-1;i>=0;i--) ctx.lineTo(xOf(i),yOf(disp(s[i].srCET,s[i])));
  ctx.closePath(); ctx.fillStyle=grad; ctx.fill();
  const curve=(get,color)=>{ ctx.beginPath(); ctx.strokeStyle=color; ctx.lineWidth=2.4;
    s.forEach((r,i)=>{ const x=xOf(i),y=yOf(get(r)); i?ctx.lineTo(x,y):ctx.moveTo(x,y); }); ctx.stroke(); };
  curve(r=>disp(r.ssCET,r),'#60a5fa');
  curve(r=>disp(r.srCET,r),'#f59e0b');
  if(ca.useDst) s.forEach(r=>{ if(r.dstSwitch) markerLine(ctx,s,h,w,r.iso,'rgba(56,189,248,0.45)','zmiana czasu'); });
  const ex=ca.extremes;
  markerLine(ctx,s,h,w,ex.earliestSunset.iso,'#818cf8','NWZ');
  markerLine(ctx,s,h,w,ex.shortestDay.iso,'#f43f5e','Najkr.');
  markerLine(ctx,s,h,w,ex.latestSunrise.iso,'#fb923c','NPW');
  const {ai,x}=cursorLine(ctx,s,h,w), ar=s[ai];
  [[disp(ar.srCET,ar),'#f59e0b'],[disp(ar.ssCET,ar),'#60a5fa']].forEach(([val,col])=>{
    ctx.beginPath(); ctx.arc(x,yOf(val),4.8,0,Math.PI*2); ctx.fillStyle=col; ctx.fill();
    ctx.lineWidth=1.5; ctx.strokeStyle='#0b1120'; ctx.stroke(); });
}
function renderDeltaChart(){
  const {ctx,w,h}=setupCanvas($('#delta-chart'),245), s=ca.series; if(!s.length) return;
  const pw=w-PAD.l-PAD.r, ph=h-PAD.t-PAD.b, ex=ca.extremes;
  const xOf=i=>PAD.l+(s.length>1?(i/(s.length-1))*pw:pw/2);
  const grid=(yMin,yMax,fmt)=>{
    const yOf=v=>PAD.t+(1-(v-yMin)/((yMax-yMin)||1))*ph;
    niceTicks(yMin,yMax,5).forEach(tv=>{ const y=yOf(tv);
      ctx.strokeStyle=Math.abs(tv)<1e-6?'rgba(255,255,255,0.45)':'rgba(148,163,184,0.14)';
      ctx.beginPath(); ctx.moveTo(PAD.l,y); ctx.lineTo(w-PAD.r,y); ctx.stroke();
      ctx.fillStyle='#94a3b8'; ctx.font='11px system-ui,sans-serif'; ctx.textAlign='right';
      ctx.fillText(fmt(tv),PAD.l-7,y+4); });
    drawXAxis(ctx,w,h,s); return yOf;
  };
  const line=(get,color,yOf)=>{ ctx.beginPath(); ctx.strokeStyle=color; ctx.lineWidth=2.2;
    s.forEach((r,i)=>{ const x=xOf(i),y=yOf(get(r)); i?ctx.lineTo(x,y):ctx.moveTo(x,y); }); ctx.stroke(); };
  const dot=(x,y,color)=>{ ctx.beginPath(); ctx.arc(x,y,4.5,0,Math.PI*2); ctx.fillStyle=color; ctx.fill(); };
  if(ca.mode==='rsDelta'){
    $('#delta-title').textContent='Dzienna zmiana wschodu i zachodu słońca (min/dzień)';
    $('#delta-legend').innerHTML='<span><i class="dot" style="background:#f59e0b"></i>Δ wschód (+ później / − wcześniej)</span><span><i class="dot" style="background:#60a5fa"></i>Δ zachód (+ później / − wcześniej)</span>';
    let yMin=0,yMax=0; s.forEach(r=>{ yMin=Math.min(yMin,r.dSr/60,r.dSs/60); yMax=Math.max(yMax,r.dSr/60,r.dSs/60); });
    const p=(yMax-yMin)*0.12||0.5, yOf=grid(yMin-p,yMax+p,v=>(v>0?'+':'')+v.toFixed(1)+'m');
    markerLine(ctx,s,h,w,ex.earliestSunset.iso,'#818cf8','Δ zach.=0');
    markerLine(ctx,s,h,w,ex.latestSunrise.iso,'#fb923c','Δ wsch.=0');
    line(r=>r.dSr/60,'#f59e0b',yOf); line(r=>r.dSs/60,'#60a5fa',yOf);
    const {ai,x}=cursorLine(ctx,s,h,w);
    dot(x,yOf(s[ai].dSr/60),'#f59e0b'); dot(x,yOf(s[ai].dSs/60),'#60a5fa');
  } else if(ca.mode==='lenDelta'){
    $('#delta-title').textContent='Dzienna zmiana długości dnia (min/dzień)';
    $('#delta-legend').innerHTML='<span><i class="dot" style="background:#10b981"></i>Dnia przybywa (+)</span><span><i class="dot" style="background:#f43f5e"></i>Dnia ubywa (−)</span>';
    let yMin=0,yMax=0; s.forEach(r=>{ yMin=Math.min(yMin,r.dLen/60); yMax=Math.max(yMax,r.dLen/60); });
    const p=(yMax-yMin)*0.12||0.5, yOf=grid(yMin-p,yMax+p,v=>(v>0?'+':'')+v.toFixed(1)+'m'), y0=yOf(0);
    const bw=Math.max(1.5,pw/s.length-1);
    s.forEach((r,i)=>{ const v=r.dLen/60, y=yOf(v);
      ctx.fillStyle=v>=0?'rgba(16,185,129,0.75)':'rgba(244,63,94,0.75)';
      ctx.fillRect(xOf(i)-bw/2,Math.min(y,y0),bw,Math.max(1,Math.abs(y-y0))); });
    markerLine(ctx,s,h,w,ex.shortestDay.iso,'#f43f5e','Najkr. dzień');
    cursorLine(ctx,s,h,w);
  } else if(ca.mode==='dayLen'){
    $('#delta-title').textContent='Długość dnia (godziny)';
    $('#delta-legend').innerHTML='<span><i class="dot" style="background:#38bdf8"></i>Długość dnia</span>';
    let yMin=Infinity,yMax=-Infinity; s.forEach(r=>{ yMin=Math.min(yMin,r.lenSec/3600); yMax=Math.max(yMax,r.lenSec/3600); });
    const p=(yMax-yMin)*0.1||0.5, yOf=grid(Math.max(0,yMin-p),Math.min(24,yMax+p),v=>v.toFixed(1)+'h');
    line(r=>r.lenSec/3600,'#38bdf8',yOf);
    ctx.lineTo(xOf(s.length-1),h-PAD.b); ctx.lineTo(xOf(0),h-PAD.b); ctx.closePath();
    ctx.fillStyle='rgba(56,189,248,0.12)'; ctx.fill();
    markerLine(ctx,s,h,w,ex.shortestDay.iso,'#f43f5e','Najkr. dzień');
    const {ai,x}=cursorLine(ctx,s,h,w); dot(x,yOf(s[ai].lenSec/3600),'#38bdf8');
  } else {
    $('#delta-title').textContent='Przesunięcie względem zimowych ekstremów (minuty)';
    $('#delta-legend').innerHTML='<span><i class="dot" style="background:#f59e0b"></i>Wschód wcześniej niż najpóźniejszy ('+fmtDateShort(ex.latestSunrise.iso)+')</span><span><i class="dot" style="background:#60a5fa"></i>Zachód później niż najwcześniejszy ('+fmtDateShort(ex.earliestSunset.iso)+')</span>';
    let yMax=10; s.forEach(r=>{ yMax=Math.max(yMax,-r.srVsLatest/60,r.ssVsEarliest/60); });
    const yOf=grid(0,yMax*1.1,v=>Math.round(v)+'m');
    line(r=>Math.max(0,-r.srVsLatest/60),'#f59e0b',yOf);
    line(r=>Math.max(0,r.ssVsEarliest/60),'#60a5fa',yOf);
    cursorLine(ctx,s,h,w);
  }
}
function attachChartEvents(canvas){
  let dragging=false;
  const idxOf=clientX=>{ const rect=canvas.getBoundingClientRect();
    const rel=clamp((clientX-rect.left-PAD.l)/(rect.width-PAD.l-PAD.r),0,1);
    return Math.round(rel*(ca.series.length-1)); };
  const tip=$('#ca-tooltip');
  const showTip=(idx,cx,cy)=>{
    const r=ca.series[idx]; if(!r) return;
    tip.innerHTML='<div class="t-date">'+fmtDatePL(r.iso)+' · '+esc(ca.city.name)+'</div>'
      +'<div class="t-row"><span style="color:#f59e0b">Wschód</span><span>'+fmtTime(disp(r.srCET,r),true)+' ('+fmtSigned(r.dSr)+')</span></div>'
      +'<div class="t-row"><span>vs najpóźn. wsch.</span><span>'+fmtLaterEarlier(r.srVsLatest)+'</span></div>'
      +'<div class="t-row"><span style="color:#60a5fa">Zachód</span><span>'+fmtTime(disp(r.ssCET,r),true)+' ('+fmtSigned(r.dSs)+')</span></div>'
      +'<div class="t-row"><span>vs najwcz. zach.</span><span>'+fmtLaterEarlier(r.ssVsEarliest)+'</span></div>'
      +'<div class="t-row"><span>Długość dnia</span><span>'+fmtDur(r.lenSec)+' ('+fmtSigned(r.dLen)+')</span></div>'
      +'<div class="t-row"><span>vs najkr. dzień</span><span>+'+fmtDur(r.lenVsMin)+'</span></div>'
      +(ca.useDst&&r.dstSwitch?'<div class="t-row" style="color:#7dd3fc"><span>Zmiana czasu</span><span>'+(r.dstSwitch>0?'+60m':'−60m')+'</span></div>':'');
    tip.style.display='block';
    let x=cx+16, y=cy-tip.offsetHeight/2;
    if(x+tip.offsetWidth>window.innerWidth-10) x=cx-tip.offsetWidth-16;
    y=clamp(y,10,window.innerHeight-tip.offsetHeight-10);
    tip.style.left=x+'px'; tip.style.top=y+'px';
  };
  canvas.addEventListener('pointerdown',e=>{ dragging=true; stopCaPlay(); ca.idx=idxOf(e.clientX); renderCaSelected(); });
  window.addEventListener('pointerup',()=>{ dragging=false; });
  canvas.addEventListener('pointermove',e=>{
    const idx=idxOf(e.clientX); ca.hover=idx;
    if(dragging){ ca.idx=idx; renderCaSelected(); } else renderCaCharts();
    showTip(idx,e.clientX,e.clientY);
  });
  canvas.addEventListener('pointerleave',()=>{ ca.hover=null; tip.style.display='none'; renderCaCharts(); });
}
