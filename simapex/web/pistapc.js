"use strict";
/* e02 «Pista» sul PC: prima voce del menu, schermata d'apertura, stessa struttura e stesso pista3.js del telefono.
   Gioco spento: l'ULTIMA sessione salvata (stessi giri dell'indice di Confronto giri). Gioco acceso: la STESSA schermata coi numeri in diretta.
   Niente cambia da solo: ne' il menu, ne' la scheda (Guida/Tempi/Telemetria cambia solo con un tocco, i tasti 1-2-3 o la voce), ne' la schermata del PC (a01). */
const PIPC={idx:null,idxT:0,gc:{},obi:"",obiT:0,occ:false};
const ppTP=ms=>{ms=Math.round(ms);return Math.floor(ms/60000)+":"+String(Math.floor(ms%60000/1000)).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0")};
const ppTS=ms=>{ms=Math.round(ms);return ms>=60000?ppTP(ms):Math.floor(ms/1000)+"."+String(ms%1000).padStart(3,"0")};
const ppDP=ms=>(ms>=0?"+":"-")+(Math.abs(ms)/1000).toFixed(3);
function ppGiorno(ts){const d=new Date(ts*1000),o=new Date(),g=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime(),n=Math.round((g(o)-g(d))/864e5);
 return [d.getDate(),d.getMonth()+1,d.getFullYear()%100].map(x=>String(x).padStart(2,"0")).join("/")+" "+String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0")}
const ppBello=s=>(typeof ConfrontoSX!=="undefined"?ConfrontoSX.bello(s):String(s||""));
function ppCalcola(dati,riga,sez,sel,gsel){
 const tutti=(dati.giri||[]).slice().sort((a,b)=>a.ts-b.ts),ult0=tutti[tutti.length-1];if(!ult0)return null;
 const sS=sel!=null&&tutti.some(g=>g.s===sel)?sel:ult0.s,sess=tutti.filter(g=>g.s===sS),ult=sess[sess.length-1],pul=g=>!g.sp,ok=sess.filter(pul),min=a=>a.length?a.reduce((m,g)=>g.tempo_ms<m.tempo_ms?g:m):null,mig=min(ok);
 const tyP=(sess.find(g=>g.ty)||{}).ty||"",bar={sx:ppBello(riga.pista)+" · "+ppGiorno(ult.ts)+(tyP?", "+(tyP==="prove libere"?"prove":tyP):""),dx:"",tempo:""},base={ok:true,collegato:false,salvato:true,barra:bar};
 const ic=(g,v)=>g.sp?"sporco":v?"veloce":"pulito";
 if(sez==="tempi"){
  if(typeof P3Semplice!=="undefined")return Object.assign(base,{tempi:P3Semplice.lista(sess,ppTP)});      /* j02: la stessa lista del telefono (codice in pista3.js) */
  const mS=[0,1,2].map(k=>{const v=ok.filter(g=>g.sx).map(g=>g.sx[k]);return v.length?Math.min(...v):null});let haS=false;
  const righe=sess.map((g,i)=>{const r={n:i+1,txt:ppTP(g.tempo_ms),icona:ic(g,mig&&g===mig),motivo:g.sp?(g.sm||"Giro sporco"):null};
   if(g.sx){haS=true;r.s=g.sx.map(ppTS);r.s_viola=g.sx.map((x,k)=>!!(pul(g)&&mS[k]!=null&&x===mS[k]))}return r}),giri=righe.slice().reverse().slice(0,40);
  const blocchi=typeof P3Blocchi!=="undefined"?P3Blocchi.costruisci(sess.map(g=>({ms:g.tempo_ms,ts:g.ts,sp:!!g.sp})),righe,dati.marche):null;
  return Object.assign(base,{tempi:Object.assign({giri,ha_settori:haS},blocchi&&blocchi.length?{blocchi}:{})})}
 if(sez==="telemetria"){
  const tr=g=>g&&g.v&&g.v.length?g:null;
  if(gsel&&gsel.length){const tel=P3Semplice.tel(sess,tutti,gsel,ppTP,ppDP);return Object.assign(base,{tel:tel||{ok:false}})}      /* j02: i giri toccati in Tempi, come sul telefono */
  const u=tr(sess.slice().reverse().find(g=>g.v&&g.v.length));if(!u)return Object.assign(base,{tel:{ok:false}});
  const rif=tr(tutti.filter(pul).filter(g=>g!==u&&g.k!==u.k).reduce((m,g)=>!m||g.tempo_ms<m.tempo_ms?g:m,null));
  const div=u.sx&&u.t&&u.t.length>3?[u.sx[0],u.sx[0]+u.sx[1]].map(c=>{const i=u.t.findIndex(x=>x>=c);return i<0?null:i/(u.t.length-1)}):null;
  const tel={ok:true,ultimo:{v:u.v,tempo:ppTP(u.tempo_ms)},rif:rif?{v:rif.v,tempo:ppTP(rif.tempo_ms)}:null,nome_rif:"Il tuo migliore",div:div&&div[0]!=null&&div[1]!=null?div:null,diff:[]};
  if(rif)tel.diff.push({k:"Differenza",txt:ppDP(u.tempo_ms-rif.tempo_ms),segno:u.tempo_ms<rif.tempo_ms?"meglio":u.tempo_ms>rif.tempo_ms?"peggio":"pari"});
  return Object.assign(base,{tel})}
 return Object.assign(base,{guida:{migliore:mig?{txt:ppTP(mig.tempo_ms)}:null,ultimo:{txt:ppTP(ult.tempo_ms),icona:ic(ult,mig&&ult===mig)},
  giri:{txt:sess.length+(ok.length!==sess.length?" ("+ok.length+" puliti)":"")},obiettivo:PIPC.obi||"Dopo qualche giro pulito l’obiettivo compare qui."}})}
async function ppObiettivo(){
 if(Date.now()-PIPC.obiT<60000)return;PIPC.obiT=Date.now();
 try{const j=await api("/api/debriefing");PIPC.obi=j&&j.debrief&&j.debrief.obiettivo&&j.debrief.obiettivo.testo?String(j.debrief.obiettivo.testo):""}catch(e){}}
const ppVuoto=t=>({ok:true,salvato:true,vuoto:t,barra:{sx:"Pista"}});
/* indice delle piste del gioco scelto: occupato (gioco acceso) = si tiene l'ultimo letto */
async function ppIndice(){
 const G=GSEL||(ST&&ST.gioco)||"Le Mans Ultimate";
 if(!PIPC.idx||PIPC.g!==G||Date.now()-PIPC.idxT>30000){
  const j=await api("/api/confronto/indice?g="+encodeURIComponent(G));
  if(j&&j.occupato){if(!PIPC.idx||PIPC.g!==G)return null}else{PIPC.idx=j&&Array.isArray(j.piste)?j.piste:[];PIPC.idxT=Date.now();PIPC.g=G}}
 return PIPC.idx}
async function ppDati(riga){
 let c=PIPC.gc[riga.file];
 if(!c||c.ts!==riga.ultimo_ts){
  const d=await api("/api/confronto/giri?auto="+encodeURIComponent(riga.auto)+"&pista="+encodeURIComponent(riga.pista));
  if(d&&d.occupato)return c?c.d:null;
  if(!d||!Array.isArray(d.giri)||!d.giri.length)return null;
  c=PIPC.gc[riga.file]={d,ts:riga.ultimo_ts}}
 return c.d}
async function ppSalvata(sez,sc,gsel){
 const G=GSEL||(ST&&ST.gioco)||"Le Mans Ultimate",idx=await ppIndice();
 if(!idx)return{ok:false};
 const riga=sc?idx.find(x=>x.file===sc.file):idx.slice().sort((a,b)=>(b.ultimo_ts||0)-(a.ultimo_ts||0))[0];
 if(sc&&!riga)return ppVuoto("Questa sessione non c’è più.<br><small>Toccala in alto e scegline un’altra.</small>");
 if(!riga)return ppVuoto("Ancora nessuna sessione salvata di "+G+".<br><small>Compare dopo la prima sessione.</small>");
 const d=await ppDati(riga);
 if(!d)return PIPC.gc[riga.file]?{ok:false}:ppVuoto("Ancora nessun giro salvato.");
 await ppObiettivo();
 return ppCalcola(d,riga,sez,sc&&sc.s,gsel)||ppVuoto("Ancora nessun giro salvato.")}
async function ppCarica(sez,sc,gsel){
 if(!sc){try{const j=await api("/api/m/inpista?minuti="+(typeof SF!=="undefined"?SF.min:60)+"&sez="+sez),v=j&&j.v;
  if(v&&v.ok&&v.collegato){const m=/(\d+:\d\d(?::\d\d)?)\s*$/.exec((v.barra&&v.barra.dx)||"");if(v.barra&&m)v.barra.tempo=m[1];
   if(v.guida&&j.etichetta&&j.in_pista)v.guida.run=j.etichetta+(j.prossimo?" · "+String(j.prossimo).replace(/^Run \d+:\s*/,""):"");return v}}catch(e){}}
 try{return await ppSalvata(sez,sc,gsel)}catch(e){ppDiag("Pista salvata: sessione non letta ("+ppMsg(e)+")");return{ok:false}}}
/* f01: elenco delle sessioni salvate del gioco scelto, dalla piu' recente. Gioco acceso: si vede l'ultimo elenco letto, altrimenti «Sei in pista» (non pesa sul gioco). */
/* f02: il motivo vero di un errore va nel registro di Simapex (stessa riga al massimo una volta al minuto), senza dati personali */
const PPD={};
function ppDiag(t){t=String(t||"").replace(/\s+/g," ").slice(0,300);const n=Date.now();if(PPD[t]&&n-PPD[t]<60000)return;PPD[t]=n;
 try{fetch("/api/m/diag",{method:"POST",body:JSON.stringify({t})}).catch(()=>{})}catch(e){}}
const ppMsg=e=>String(e&&e.message||e||"?");
async function ppElenco(){
 let idx;try{idx=await ppIndice()}catch(e){ppDiag("Pista salvata: indice non letto ("+ppMsg(e)+")");return{stato:"errore"}}
 if(!idx)return{stato:"occupato"};
 const R=await Promise.allSettled(idx.map(async x=>{const d=await ppDati(x);return d?P3.sessioni(d,x,ppBello):[]})),A=[];let rotti=0;
 R.forEach((r,i)=>{if(r.status==="fulfilled")A.push(r.value);else{rotti++;ppDiag("Pista salvata: file "+(idx[i]&&idx[i].file||"?")+" non letto ("+ppMsg(r.reason)+")")}});
 if(!A.some(a=>a.length)&&idx.length)return{stato:rotti?"errore":"occupato"};
 return{stato:"ok",righe:[].concat(...A).sort((a,b)=>b.ts-a.ts).slice(0,60)}}
P3.monta($("p3Vista"),{ogni:1000,semplice:true,tP:ppTP,diag:ppDiag,msgErrore:"Non riesco a leggere le sessioni salvate.<br><small>Tocca Riprova.</small>",alto:true,attivo:()=>schermo==="inpista",carica:ppCarica,elenco:ppElenco,vivo:()=>!!(ST&&ST.collegato)});
/* g03: a gioco spento, in cima a Pista una riga «Appunti per Imola (3)» (i piu' utili per primi; mai quando il gioco e' acceso) */
async function ppAppunti(){const el=$("apPistaP");if(!el)return;
 if(ST&&ST.collegato){if(el.dataset.h){el.innerHTML="";el.dataset.h=""}return}
 try{const p=await api("/api/m/appunti?q=prima");if(p&&p.occupato)return;const h=AppUI.primaHtml(p,"pista");if(el.dataset.h!==h){el.innerHTML=h;el.dataset.h=h}}catch(e){}}
AppUI.aggancia($("apPistaP"),(id,az)=>api("/api/m/appunti",{id,azione:az}),ppAppunti);
setInterval(()=>{if(schermo==="inpista"&&!document.hidden)ppAppunti()},15000);
function disegnaPista(){P3.disegna();P3.tick();ppAppunti()}
