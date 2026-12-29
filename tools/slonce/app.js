<script>
'use strict';
const $ = s => document.querySelector(s);
const $$ = s => Array.from(document.querySelectorAll(s));
const clamp = (v,a,b) => Math.min(b, Math.max(a, v));
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ł/g,'l');
window.addEventListener('error', e => {
  const bar = $('#error-bar'); if (!bar) return;
  $('#error-bar-text').textContent = 'Wystąpił błąd aplikacji: ' + (e.message || 'nieznany');
  bar.classList.add('visible');
});
$('#error-dismiss').addEventListener('click', () => $('#error-bar').classList.remove('visible'));

/* ================= Dane miast (GUS 2025, współrzędne centrów) ================= */
const CITIES = __CITIES_JS__;
const CITY_COORDS = Object.fromEntries(CITIES.map(c => [c.name, [c.lat, c.lon]]));

/* ================= Geometria mapy (silnik Liczb na Mapie) ================= */
__GEO_JS__

/* ================= Algorytm słoneczny NOAA ================= */
const DEG = Math.PI/180, RAD = 180/Math.PI;
function toJD(y,m,d){ if(m<=2){y-=1;m+=12;} const A=Math.floor(y/100), B=2-A+Math.floor(A/4);
  return Math.floor(365.25*(y+4716))+Math.floor(30.6001*(m+1))+d+B-1524.5; }
function sunParams(t){
  const L0=(280.46646+t*(36000.76983+0.0003032*t))%360;
  const M=357.52911+t*(35999.05029-0.0001537*t);
  const e=0.016708634-t*(0.000042037+0.0000001267*t);
  const C=Math.sin(M*DEG)*(1.914602-t*(0.004817+0.000014*t))+Math.sin(2*M*DEG)*(0.019993-0.000101*t)+Math.sin(3*M*DEG)*0.000289;
  const omega=125.04-1934.136*t;
  const lambda=L0+C-0.00569-0.00478*Math.sin(omega*DEG);
  const sec=21.448-t*(46.815+t*(0.00059-t*0.001813));
  const obliq=23+(26+sec/60)/60+0.00256*Math.cos(omega*DEG);
  const decl=Math.asin(Math.sin(obliq*DEG)*Math.sin(lambda*DEG))*RAD;
  const y=Math.pow(Math.tan((obliq/2)*DEG),2);
  const eqTime=4*RAD*(y*Math.sin(2*L0*DEG)-2*e*Math.sin(M*DEG)+4*e*y*Math.sin(M*DEG)*Math.cos(2*L0*DEG)-0.5*y*y*Math.sin(4*L0*DEG)-1.25*e*e*Math.sin(2*M*DEG));
  return {decl, eqTime};
}
function eventUTCMin(jd0,lat,lon,zenith,sign){
  let min=720-4*lon+sign*360;
  for(let i=0;i<2;i++){
    const t=(jd0+min/1440-2451545)/36525;
    const {decl,eqTime}=sunParams(t);
    const cosHA=Math.cos(zenith*DEG)/(Math.cos(lat*DEG)*Math.cos(decl*DEG))-Math.tan(lat*DEG)*Math.tan(decl*DEG);
    if(cosHA<-1||cosHA>1) return NaN;
    min=720-4*(lon-sign*Math.acos(cosHA)*RAD)-eqTime;
  }
  return min;
}
function noonUTCMin(jd0,lon){
  let min=720-4*lon;
  for(let i=0;i<2;i++){ const t=(jd0+min/1440-2451545)/36525; min=720-4*lon-sunParams(t).eqTime; }
  return min;
}
function lastSunday(y,monthIdx){ const d=new Date(Date.UTC(y,monthIdx+1,0)); d.setUTCDate(d.getUTCDate()-d.getUTCDay()); return d.getUTCDate(); }
function isDST(y,m,d){ const key=m*100+d; return key>=300+lastSunday(y,2) && key<1000+lastSunday(y,9); }
function dstSwitch(y,m,d){ if(m===3&&d===lastSunday(y,2)) return 60; if(m===10&&d===lastSunday(y,9)) return -60; return 0; }
const pad2 = n => String(n).padStart(2,'0');
function isoOf(y,m,d){ return y+'-'+pad2(m)+'-'+pad2(d); }
function parseISO(iso){ const [y,m,d]=iso.split('-').map(Number); return {y,m,d,dt:new Date(Date.UTC(y,m-1,d))}; }
function isoFromUTC(dt){ return isoOf(dt.getUTCFullYear(),dt.getUTCMonth()+1,dt.getUTCDate()); }
function addDaysISO(iso,n){ const {dt}=parseISO(iso); dt.setUTCDate(dt.getUTCDate()+n); return isoFromUTC(dt); }
function todayISO(){ const n=new Date(); return isoOf(n.getFullYear(),n.getMonth()+1,n.getDate()); }
function fmtDatePL(iso){ const [y,m,d]=iso.split('-'); return d+'.'+m+'.'+y; }
function fmtDateShort(iso){ const [,m,d]=iso.split('-'); return d+'.'+m; }
const MONTHS_PL=['stycznia','lutego','marca','kwietnia','maja','czerwca','lipca','sierpnia','września','października','listopada','grudnia'];
function fmtDateLong(iso){ const [y,m,d]=iso.split('-').map(Number); return d+' '+MONTHS_PL[m-1]+' '+y; }

/* Dzień dla miasta: czasy w sekundach od północy CET (stała strefa) + offset DST */
function calcDay(iso, city){
  const {y,m,d}=parseISO(iso); const jd0=toJD(y,m,d);
  const sr=eventUTCMin(jd0,city.lat,city.lon,90.833,-1);
  const ss=eventUTCMin(jd0,city.lat,city.lon,90.833,1);
  const dw=eventUTCMin(jd0,city.lat,city.lon,96,-1);
  const dk=eventUTCMin(jd0,city.lat,city.lon,96,1);
  return { iso, srCET:(sr+60)*60, ssCET:(ss+60)*60,
    dwCET:isNaN(dw)?NaN:(dw+60)*60, dkCET:isNaN(dk)?NaN:(dk+60)*60,
    nnCET:(noonUTCMin(jd0,city.lon)+60)*60, lenSec:(ss-sr)*60,
    dstOffsetSec:isDST(y,m,d)?3600:0, dstSwitch:dstSwitch(y,m,d) };
}
function calcExtremes(refISO, city){
  const {y,m}=parseISO(refISO);
  const wYear = m>=7 ? y : y-1, sYear = y;
  let es=null, sd=null, ls=null, er=null, ld=null, lt=null;
  for(let iso=isoOf(wYear,11,20); iso<=isoOf(wYear+1,1,25); iso=addDaysISO(iso,1)){
    const r=calcDay(iso,city);
    if(!es||r.ssCET<es.ssCET) es=r;
    if(!sd||r.lenSec<sd.lenSec) sd=r;
    if(!ls||r.srCET>ls.srCET) ls=r;
  }
  for(let iso=isoOf(sYear,5,20); iso<=isoOf(sYear,7,20); iso=addDaysISO(iso,1)){
    const r=calcDay(iso,city);
    if(!er||r.srCET<er.srCET) er=r;
    if(!ld||r.lenSec>ld.lenSec) ld=r;
    if(!lt||r.ssCET>lt.ssCET) lt=r;
  }
  return {earliestSunset:es,shortestDay:sd,latestSunrise:ls,earliestSunrise:er,longestDay:ld,latestSunset:lt,wYear,sYear};
}
/* Formatowanie */
function fmtTime(sec,withSec){
  if(isNaN(sec)) return '—';
  if(!withSec){ const mins=Math.round(sec/60); return pad2(Math.floor(mins/60))+':'+pad2(mins%60); }
  const s=Math.round(sec), h=Math.floor(s/3600), m=Math.floor((s%3600)/60), ss=((s%60)+60)%60;
  return pad2(h)+':'+pad2(m)+':'+pad2(ss);
}
function fmtDurShort(sec){ const mins=Math.round(sec/60); return Math.floor(mins/60)+':'+pad2(mins%60); }
function fmtDur(sec){ const s=Math.round(Math.abs(sec)); return Math.floor(s/3600)+':'+pad2(Math.floor((s%3600)/60))+':'+pad2(s%60); }
function fmtSigned(sec){
  const s=Math.round(sec); if(!s) return '0:00';
  const a=Math.abs(s), h=Math.floor(a/3600), m=Math.floor((a%3600)/60), ss=a%60;
  return (s>0?'+':'−')+(h?h+'g '+pad2(m)+'m':m+':'+pad2(ss));
}
function fmtLaterEarlier(sec){
  const s=Math.round(sec); if(!s) return 'bez zmian';
  const a=Math.abs(s), h=Math.floor(a/3600), m=Math.floor((a%3600)/60), ss=a%60;
  const w=s>0?'później':'wcześniej';
  if(h) return h+'g '+pad2(m)+'m '+w;
  if(m) return m+'m '+pad2(ss)+'s '+w;
  return ss+'s '+w;
}
