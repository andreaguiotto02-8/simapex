"use strict";
/* e02 «Pista» sul PC: prima voce del menu, schermata d'apertura, stessa struttura e stesso pista3.js del telefono.
   Gioco spento: l'ULTIMA sessione salvata (stessi giri dell'indice di Confronto giri). Gioco acceso: la STESSA schermata coi numeri in diretta.
   Niente cambia da solo: ne' il menu, ne' la scheda (Guida/Tempi/Telemetria cambia solo con un tocco, i tasti 1-2-3 o la voce), ne' la schermata del PC (a01). */
const PIPC={idx:null,idxT:0,gc:{},obi:"",obiT:0,occ:false};
const ppTP=ms=>{ms=Math.round(ms);return Math.floor(ms/60000)+":"+String(Math.floor(ms%60000/1000)).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0")};
const ppTS=ms=>{ms=Math.round(ms);return ms>=60000?ppTP(ms):Math.floor(ms/1000)+"."+String(ms%1000).padStart(3,"0")};
const ppDP=ms=>(ms>=0?"+":"-")+(Math.abs(ms)/1000).toFixed(3);
function ppGiorno(ts){const d=new Date(ts*1000),o=new Date(),g=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime(),n=Math.round((g(o)-g(d))/864e5);
 return n<=0?"oggi":n===1?"ieri":n<7?["domenica","lunedì","martedì","mercoledì","giovedì","venerdì","sabato"][d.getDay()]:d.getDate()+"/"+(d.getMonth()+1)}
const ppBello=s=>(typeof ConfrontoSX!=="undefined"?ConfrontoSX.bello(s):String(s||""));
function ppCalcola(dati,riga,sez){
 const tutti=(dati.giri||[]).slice().sort((a,b)=>a.ts-b.ts),ult=tutti[tutti.length-1];if(!ult)return null;
 const sess=tutti.filter(g=>g.s===ult.s),pul=g=>!g.sp,ok=sess.filter(pul),min=a=>a.length?a.reduce((m,g)=>g.tempo_ms<m.tempo_ms?g:m):null,mig=min(ok);
 const bar={sx:ppBello(riga.pista)+" · "+ppGiorno(ult.ts),dx:"",tempo:""},base={ok:true,collegato:false,salvato:true,barra:bar};
 const ic=(g,v)=>g.sp?"sporco":v?"veloce":"pulito";
 if(sez==="tempi"){
  const mS=[0,1,2].map(k=>{const v=ok.filter(g=>g.sx).map(g=>g.sx[k]);return v.length?Math.min(...v):null});let haS=false;
  const giri=sess.map((g,i)=>{const r={n:i+1,txt:ppTP(g.tempo_ms),icona:ic(g,mig&&g===mig),motivo:g.sp?(g.sm||"Giro sporco"):null};
   if(g.sx){haS=true;r.s=g.sx.map(ppTS);r.s_viola=g.sx.map((x,k)=>!!(pul(g)&&mS[k]!=null&&x===mS[k]))}return r}).reverse().slice(0,40);
  return Object.assign(base,{tempi:{giri,ha_settori:haS}})}
 if(sez==="telemetria"){
  const tr=g=>g&&g.v&&g.v.length?g:null,u=tr(ult);if(!u)return Object.assign(base,{tel:{ok:false}});
  const rif=tr(tutti.filter(pul).filter(g=>g!==ult&&g.k!==ult.k).reduce((m,g)=>!m||g.tempo_ms<m.tempo_ms?g:m,null));
  const div=ult.sx&&ult.t&&ult.t.length>3?[ult.sx[0],ult.sx[0]+ult.sx[1]].map(c=>{const i=ult.t.findIndex(x=>x>=c);return i<0?null:i/(ult.t.length-1)}):null;
  const tel={ok:true,ultimo:{v:u.v,tempo:ppTP(u.tempo_ms)},rif:rif?{v:rif.v,tempo:ppTP(rif.tempo_ms)}:null,nome_rif:"Il tuo migliore",div:div&&div[0]!=null&&div[1]!=null?div:null,diff:[]};
  if(rif)tel.diff.push({k:"Differenza",txt:ppDP(u.tempo_ms-rif.tempo_ms),segno:u.tempo_ms<rif.tempo_ms?"meglio":u.tempo_ms>rif.tempo_ms?"peggio":"pari"});
  return Object.assign(base,{tel})}
 return Object.assign(base,{guida:{migliore:mig?{txt:ppTP(mig.tempo_ms)}:null,ultimo:{txt:ppTP(ult.tempo_ms),icona:ic(ult,mig&&ult===mig)},
  giri:{txt:sess.length+(ok.length!==sess.length?" ("+ok.length+" puliti)":"")},obiettivo:PIPC.obi||"Dopo qualche giro pulito l’obiettivo compare qui."}})}
async function ppObiettivo(){
 if(Date.now()-PIPC.obiT<60000)return;PIPC.obiT=Date.now();
 try{const j=await api("/api/debriefing");PIPC.obi=j&&j.debrief&&j.debrief.obiettivo&&j.debrief.obiettivo.testo?String(j.debrief.obiettivo.testo):""}catch(e){}}
async function ppSalvata(sez){
 const G=GSEL||(ST&&ST.gioco)||"Le Mans Ultimate",vuoto=t=>({ok:true,salvato:true,vuoto:t,barra:{sx:"Pista"}});
 if(!PIPC.idx||Date.now()-PIPC.idxT>30000){
  const j=await api("/api/confronto/indice?g="+encodeURIComponent(G));
  if(j&&j.occupato){if(!PIPC.idx)return{ok:false}}else{PIPC.idx=j&&Array.isArray(j.piste)?j.piste:[];PIPC.idxT=Date.now()}}
 const riga=PIPC.idx.slice().sort((a,b)=>(b.ultimo_ts||0)-(a.ultimo_ts||0))[0];
 if(!riga)return vuoto("Ancora nessuna sessione salvata di "+G+".<br><small>Compare dopo la prima sessione.</small>");
 let c=PIPC.gc[riga.file];
 if(!c||c.ts!==riga.ultimo_ts){
  const d=await api("/api/confronto/giri?auto="+encodeURIComponent(riga.auto)+"&pista="+encodeURIComponent(riga.pista));
  if(d&&d.occupato)return c?ppCalcola(c.d,riga,sez)||vuoto("Ancora nessun giro salvato."):{ok:false};
  if(!d||!Array.isArray(d.giri)||!d.giri.length)return vuoto("Ancora nessun giro salvato.");
  c=PIPC.gc[riga.file]={d,ts:riga.ultimo_ts}}
 await ppObiettivo();
 return ppCalcola(c.d,riga,sez)||vuoto("Ancora nessun giro salvato.")}
async function ppCarica(sez){
 try{const j=await api("/api/m/inpista?minuti="+(typeof SF!=="undefined"?SF.min:60)+"&sez="+sez),v=j&&j.v;
  if(v&&v.ok&&v.collegato){const m=/(\d+:\d\d(?::\d\d)?)\s*$/.exec((v.barra&&v.barra.dx)||"");if(v.barra&&m)v.barra.tempo=m[1];
   if(v.guida&&j.etichetta&&j.in_pista)v.guida.run=j.etichetta+(j.prossimo?" · "+String(j.prossimo).replace(/^Run \d+:\s*/,""):"");return v}}catch(e){}
 try{return await ppSalvata(sez)}catch(e){return{ok:false}}}
P3.monta($("p3Vista"),{ogni:1000,alto:true,attivo:()=>schermo==="inpista",carica:ppCarica,menu:()=>{}});
function disegnaPista(){P3.disegna();P3.tick()}
