"use strict";
/* c01 (23/12/2026): «In pista» in tre schermate - Guida, Tempi, Telemetria. UN solo file per PC e telefono (stesso disegno, stessi numeri).
   Una schermata alla volta; cambia SOLO con un tocco, un tasto (1, 2, 3) o la voce di Otto: mai da sola, nemmeno ai box e nemmeno girando il telefono.
   Aggiornamento leggero: una richiesta per volta, e il disegno si rifa solo se i numeri sono cambiati. Nessun numero finto: la casella che manca non c'e'. */
(function(){
const SEZ=[["guida","Guida"],["tempi","Tempi"],["telemetria","Telemetria"]];
const E=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
/* icone discrete: 16 px, linea sottile (approvate da Otto) */
const IC={
 separazione:'<svg class="p3-ic" viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="#6b7587" stroke-width="1.5" stroke-linecap="round" role="img" aria-label="Giro di separazione"><path d="M3 8h10"/></svg>',
 veloce:'<svg class="p3-ic" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="#a855f7" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="Giro veloce"><circle cx="8" cy="9.3" r="5.4"/><path d="M8 9.3V6.4"/><path d="M6.3 1.4H9.7M8 1.4V3.6"/><path d="M12.4 4.2L13.3 3.3"/></svg>',
 pulito:'<svg class="p3-ic" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="#8a93a3" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="Giro pulito"><path d="M4 8.6L7 11.4L12.2 5.4"/></svg>',
 boxs:'<svg class="p3-ic" viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="#8a93a3" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="Giro di uscita o di rientro ai box"><path d="M5 5L11 11M11 5L5 11"/></svg>',
 sporco:'<svg class="p3-ic" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="#e5484d" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="Giro sporco o nullo"><path d="M5 5L11 11M11 5L5 11"/></svg>'};
const icona=k=>IC[k]||"";
/* g02: i giri divisi in BLOCCHI (giri veloci / passo gara, con il giro di separazione in mezzo). E' lo stesso calcolo di simapex/blocchi.py (i test lo
   confrontano): solo per VEDERE i giri, non cambia i giri salvati ne' come si contano. Giro di separazione = oltre +15% sul migliore del blocco
   (da 2 minuti in su bastano +12%), mai il migliore e mai nelle medie; i box (oltre 1,6 giri mancanti) e la voce di Otto aprono un blocco nuovo. */
const BL={rel:115,lungo:120000,relLungo:112,gara:8,boxS:25,mancanti:1.6};
const blLento=(ms,rif)=>!!rif&&!!ms&&(ms*100>rif*BL.rel||(ms>=BL.lungo&&ms*100>rif*BL.relLungo));
const blBox=(a,g)=>{if(g.sess!=null&&a.sess!=null&&g.sess!==a.sess)return true;if(!g.ts||!a.ts)return false;return(g.ts-a.ts)-g.ms/1000>Math.max(BL.boxS,g.ms/1000*BL.mancanti)};
function blDividi(gi,marche){
 const mm=(marche||[]).filter(m=>m&&typeof m.ts==="number"&&(m.tipo==="giri veloci"||m.tipo==="passo gara")).sort((a,b)=>a.ts-b.ts),out=[];
 let cur=[],best=null,dich=null,mi=0;
 const chiudi=()=>{if(cur.length)out.push({k:"blocco",i:cur,tipo:null,dich:dich});cur=[];best=null};
 gi.forEach((g,i)=>{
  let nuova=null;while(mi<mm.length&&mm[mi].ts<=(g.ts||0)){nuova=mm[mi].tipo;mi++}
  if(nuova!==null&&nuova!==dich){chiudi();dich=nuova}else if(i>0&&blBox(gi[i-1],g))chiudi();
  if(!g.sp){
   if(best!==null&&blLento(g.ms,best)){chiudi();out.push({k:"sep",i});return}
   if(!cur.length&&i+1<gi.length&&!gi[i+1].sp&&!blBox(g,gi[i+1])&&blLento(g.ms,gi[i+1].ms)){out.push({k:"sep",i});return}
   best=best===null?g.ms:Math.min(best,g.ms)}
  cur.push(i)});
 chiudi();
 out.forEach(b=>{if(b.k==="blocco"){const v=b.i.filter(j=>!gi[j].sp).length;b.tipo=b.dich||(v>=BL.gara?"passo gara":"giri veloci")}});
 return out}
const blT1=ms=>{const d=Math.round(ms/100);return Math.floor(d/600)+":"+String(Math.floor(d%600/10)).padStart(2,"0")+"."+(d%10)};
function blTitolo(gi,b){
 const tutti=b.i.map(j=>gi[j]),v=tutti.filter(g=>!g.sp).map(g=>g.ms),n=tutti.length;
 let t=(b.tipo==="passo gara"?"Passo gara":"Giri veloci")+" · "+n+(n===1?" giro":" giri");
 if(!v.length)return t+" · nessun giro pulito";
 if(b.tipo==="passo gara"){const m=v.reduce((a,x)=>a+x,0)/v.length;t+=" · media "+blT1(m);
  if(v.length>=2){const sd=Math.sqrt(v.reduce((a,x)=>a+(x-m)*(x-m),0)/v.length)/1000;t+=", costanza ±"+sd.toFixed(1).replace(".",",")}return t}
 return t+" · migliore "+blT1(Math.min(...v))}
/* rows = le righe di Tempi in ordine di tempo (come i giri di `gi`); ritorna i blocchi dal piu' recente, come nel calcolo del PC */
function blCostruisci(gi,rows,marche){
 try{const out=[];
  blDividi(gi,marche).reverse().forEach(b=>{
   if(b.k==="sep"){if(rows[b.i])out.push({sep:true,giri:[Object.assign({},rows[b.i],{icona:"separazione",motivo:"Giro di separazione"})]});return}
   const rr=b.i.slice().reverse().map(j=>rows[j]).filter(Boolean);if(rr.length)out.push({tipo:b.tipo,titolo:blTitolo(gi,b),giri:rr})});
  let resto=40;const fin=[];      /* come la tabella di sempre: al massimo gli ultimi 40 giri */
  for(const b of out){if(resto<=0)break;const g=b.giri.slice(0,resto);resto-=g.length;fin.push(Object.assign({},b,{giri:g}))}
  return fin}catch(e){return null}}
window.P3Blocchi={dividi:blDividi,titolo:blTitolo,costruisci:blCostruisci};

/* j01 (27/12/2026): telefono semplice - UNA lista di giri, ognuno con numero, tempo e una icona. Solo per VEDERE i giri: i giri salvati e come si contano non cambiano.
   k01 (27/12/2026): dal PRIMO all'ULTIMO giro (il giro 1 in alto, i nuovi in fondo). Un cambio di sessione (campo ty: prove libere, qualifica, gara) e' una riga sottile col nome
   e riparte da capo: niente «Box», niente «Uscita dai box» solo perche' e' il primo giro di una sessione. «Uscita/Rientro ai box» solo se tra due giri della STESSA sessione
   c'e' davvero una sosta (manca piu' di 25 s e piu' di 1,6 giri: stessa regola dei blocchi) e il giro e' oltre il 103% del migliore della sessione.
   Sporco = annullato dal gioco (fuori pista, track limits, nullo). Il giro piu' veloce e' il migliore tra i giri non sporchi di ogni sessione. */
const SEM={entro:103};
const nomeTy=t=>{t=String(t||"");return t?t.charAt(0).toUpperCase()+t.slice(1):""};
function semplice(sess){
 const n=sess.length,box=[],cambio=[],seg=[],tyD=i=>sess[i].ty||"";
 for(let i=0;i<n;i++){
  const nuovo=i>0&&tyD(i)&&tyD(i-1)&&tyD(i)!==tyD(i-1);
  cambio[i]=!!nuovo;seg[i]=i?seg[i-1]+(nuovo?1:0):0;
  if(i>0&&!nuovo)box[i]=blBox({ts:sess[i-1].ts,sess:null},{ts:sess[i].ts,ms:sess[i].tempo_ms,sess:null})}
 const mot=new Array(n).fill(null),sp=sess.map(g=>!!g.sp);
 sess.forEach((g,i)=>{if(g.sp)mot[i]=g.sm||"Giro sporco"});
 const migS={};sess.forEach((g,i)=>{if(!sp[i]&&(migS[seg[i]]===undefined||g.tempo_ms<sess[migS[seg[i]]].tempo_ms))migS[seg[i]]=i});
 const segna=(i,t)=>{if(i<0||i>=n||sp[i])return;const m=migS[seg[i]];if(m!==undefined&&sess[i].tempo_ms*100<=sess[m].tempo_ms*SEM.entro)return;sp[i]=true;mot[i]=t};
 for(let i=1;i<n;i++)if(box[i]){segna(i-1,"Rientro ai box");segna(i,"Uscita dai box")}
 const mig={};sess.forEach((g,i)=>{if(!sp[i]&&(mig[seg[i]]===undefined||g.tempo_ms<sess[mig[seg[i]]].tempo_ms))mig[seg[i]]=i});
 const piu=seg[n-1]>0,migi=Object.keys(mig).map(k=>mig[k]);
 const righe=sess.map((g,i)=>({n:i+1,k:g.k||null,ms:g.tempo_ms,icona:sp[i]?"sporco":mig[seg[i]]===i?"veloce":"pulito",
  motivo:mot[i],tipo:!sess[i].sp&&sp[i]?"box":null,boxPrima:!!box[i],sessione:(cambio[i]||(i===0&&piu))?nomeTy(tyD(i)):null}));
 return{righe,mig:migi.length?Math.min.apply(null,migi.map(i=>sess[i].tempo_ms)):null,box:box.filter(Boolean).length}}
window.P3Semplice=semplice;
/* j02: la stessa lista e la stessa telemetria per PC e telefono (prima il telefono le calcolava da solo). tP/dP = come si scrivono tempo e differenza. */
semplice.lista=function(sess,tP){
 const S=semplice(sess);
 return{giri:S.righe.map(r=>({n:r.n,k:r.k,txt:tP(r.ms),icona:r.icona,motivo:r.motivo,tipo:r.tipo,boxPrima:r.boxPrima,sessione:r.sessione})),inverso:false,ha_settori:false}};
/* i giri toccati in Tempi, uno sull'altro; un giro solo = sul tuo migliore. Null se nessun giro scelto ha la telemetria. */
semplice.tel=function(sess,tutti,gsel,tP,dP){
 const tr=g=>g&&g.v&&g.v.length?g:null,pul=g=>!g.sp;
 const sc=sess.map((g,i)=>({g,i})).filter(x=>gsel.includes(x.g.k)&&tr(x.g));if(!sc.length)return null;
 const u0=sc[0].g,fast=sc.reduce((m,x)=>x.g.tempo_ms<m.tempo_ms?x.g:m,sc[0].g),un=sc.length===1;
 const rif=un?tr(tutti.filter(pul).filter(g=>g!==u0&&g.k!==u0.k).reduce((m,g)=>!m||g.tempo_ms<m.tempo_ms?g:m,null)):null;
 const div=u0.sx&&u0.t&&u0.t.length>3?[u0.sx[0],u0.sx[0]+u0.sx[1]].map(c=>{const i=u0.t.findIndex(x=>x>=c);return i<0?null:i/(u0.t.length-1)}):null;
 const tel={ok:true,ultimo:{v:u0.v,tempo:tP(u0.tempo_ms)},serie:sc.map(x=>({v:x.g.v,tempo:tP(x.g.tempo_ms),etichetta:'Giro '+(x.i+1)})),rif:rif?{v:rif.v,tempo:tP(rif.tempo_ms)}:null,nome_rif:'Il tuo migliore',
  div:div&&div[0]!=null&&div[1]!=null?div:null,diff:[]};
 if(un&&rif)tel.diff.push({k:'Differenza',txt:dP(u0.tempo_ms-rif.tempo_ms),segno:u0.tempo_ms<rif.tempo_ms?'meglio':u0.tempo_ms>rif.tempo_ms?'peggio':'pari'});
 if(!un)sc.forEach(x=>{if(x.g!==fast)tel.diff.push({k:'Giro '+(x.i+1)+' sul più veloce',txt:dP(x.g.tempo_ms-fast.tempo_ms),segno:'peggio'})});
 return tel};
/* gioco acceso: il programma manda i giri della sessione in corso (t.grezzi, dal piu' vecchio) e la lista si rifa' con la stessa regola delle icone. Senza grezzi resta com'era. */
semplice.vivo=function(t,tP){
 if(!t||!Array.isArray(t.grezzi)||!t.grezzi.length)return t;
 const L=semplice.lista(t.grezzi.map(g=>({k:null,ts:g.ts,tempo_ms:g.ms,sp:g.sp?1:0,sm:g.sm||null,ty:TY_LIVE[g.se]||""})),tP);
 L.giri.forEach(r=>{const g=t.grezzi[r.n-1];if(g&&g.n!=null)r.n=g.n});
 L.vivo=true;
 return L};
const TY_LIVE={0:"prove libere",1:"qualifica",2:"gara"};

const CSS=`
.p3{display:flex;flex-direction:column;height:100%;background:#05070a;color:#f2f5f8;font-variant-numeric:tabular-nums;font-family:inherit;box-sizing:border-box;overflow:hidden}
body:not(.p3on) .p3{height:auto;min-height:78dvh;border-radius:12px}
.p3 *{box-sizing:border-box}
.p3-bar{display:flex;justify-content:space-between;align-items:center;gap:.6em;padding:max(.5em,env(safe-area-inset-top)) max(.9em,env(safe-area-inset-right)) .5em max(.9em,env(safe-area-inset-left));min-height:44px;border-bottom:1px solid #1b2230;font-size:1.15em;font-weight:700}
.p3-sx{all:unset;cursor:pointer;color:#f2f5f8;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;padding:.2em .1em}
.p3-sx:focus-visible{outline:2px solid #9aa6b6;outline-offset:2px}
.p3-dx{color:#f2f5f8;white-space:nowrap}
.p3-corpo{flex:1;min-height:0;overflow:auto;padding:.7em max(.9em,env(safe-area-inset-right)) .7em max(.9em,env(safe-area-inset-left));display:flex;flex-direction:column}
.p3-tasti{padding-bottom:env(safe-area-inset-bottom);display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:1px solid #1b2230;flex:none}
.p3-tasti button{all:unset;cursor:pointer;min-height:56px;display:flex;align-items:center;justify-content:center;font-size:1.1em;font-weight:700;color:#9aa6b6;text-align:center;border-right:1px solid #1b2230;touch-action:manipulation}
.p3-tasti button:last-child{border-right:0}
.p3-tasti button[aria-selected=true]{color:#f2f5f8;background:#0d121a;box-shadow:inset 0 3px 0 var(--ac,#ff5a1f)}
.p3-tasti button:focus-visible{outline:2px solid #9aa6b6;outline-offset:-4px}
.p3-vuoto{margin:auto;color:#9aa6b6;font-size:1.3em;text-align:center;padding:1em}
.p3-k{display:block;color:#9aa6b6;font-size:.8em;text-transform:uppercase;letter-spacing:.08em;font-weight:700}
.p3-meglio{color:#3ddc84}.p3-peggio{color:#ff5a5a}.p3-pari{color:#f2f5f8}
/* GUIDA */
.p3-delta{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:0;text-align:center}
.p3-delta b{display:block;font-size:60px;line-height:1.05;font-weight:800;letter-spacing:.01em}
.p3-delta .p3-k{margin-bottom:.2em}
.p3-mappa{flex:none;text-align:center;margin-top:.5em}.p3-mappa button{font-size:.9em;padding:.45em 1em}
.p3-riga{display:grid;grid-template-columns:repeat(2,1fr);gap:.6em;flex:none}
.p3-box{background:#0d121a;border:1px solid #1b2230;border-radius:10px;padding:.5em .7em;min-width:0}
.p3-box b{display:flex;align-items:center;gap:.4em;font-size:1.5em;font-weight:800;line-height:1.2;white-space:nowrap}
.p3-box small{font-size:.55em;font-weight:600;color:#9aa6b6}
.p3-gomma b{color:#ffa940}
@media (min-width:900px) and (min-height:560px){.p3-delta b{font-size:88px}.p3-riga{grid-template-columns:repeat(4,1fr)}.p3-box b{font-size:1.8em}}
@media (orientation:landscape) and (max-height:520px){.p3-riga{grid-template-columns:repeat(4,1fr)}.p3-delta b{font-size:60px}.p3-bar{min-height:36px;padding:.25em .9em}.p3-corpo{padding:.4em .9em}.p3-tasti button{min-height:48px}}
/* TEMPI */
.p3-tab{width:100%;border-collapse:collapse}
.p3-tab th{text-align:left;color:#9aa6b6;font-size:.75em;text-transform:uppercase;letter-spacing:.08em;font-weight:700;padding:.2em .4em;position:sticky;top:0;background:#05070a}
.p3-tab td{padding:.4em .4em;border-top:1px solid #131a26;vertical-align:middle}
.p3-tab .p3-g{white-space:nowrap}.p3-tab .p3-g .p3-n{display:inline-flex;align-items:center;gap:.5em;color:#f2f5f8}
.p3-tab .p3-m{display:block;color:#7d8798;font-size:.72em;font-weight:500;margin-left:1.55em}
.p3-tab .p3-t{font-weight:800;font-size:1.15em;white-space:nowrap}
.p3-tab .p3-s{color:#c3cbd8;white-space:nowrap}.p3-tab .p3-s.p3-viola{color:#c084fc;font-weight:700}
.p3-tab tr.p3-sp .p3-t{color:#9aa6b6;font-weight:600}
.p3-tab tr.p3-bl th{position:static;background:#0d121a;color:#f2f5f8;text-transform:none;letter-spacing:0;font-size:.95em;font-weight:800;padding:.55em .5em;border-top:1px solid #1b2230;text-align:left}
.p3-tab tr.p3-sep td{color:#7d8798}.p3-tab tr.p3-sep .p3-t{color:#9aa6b6;font-weight:600}.p3-tab tr.p3-sep .p3-m{margin-left:0;display:inline;margin-left:.5em}
.p3-tab .p3-ss{display:none;color:#c3cbd8;font-size:.62em;font-weight:500;margin-top:.1em}
.p3-ic{flex:none;display:inline-block;vertical-align:middle}
.p3-leg{flex:none;display:flex;flex-wrap:wrap;gap:.4em 1.2em;padding:.5em 0 0;color:#9aa6b6;font-size:.8em;border-top:1px solid #1b2230;margin-top:.4em}
.p3-leg span{display:inline-flex;align-items:center;gap:.4em}
@media (max-width:600px) and (orientation:portrait){.p3-tab .p3-s,.p3-tab th.p3-s{display:none}.p3-tab .p3-ss{display:block}}
/* TELEMETRIA */
.p3-gr{flex:1;min-height:120px;position:relative;background:#0a0e14;border:1px solid #1b2230;border-radius:10px;overflow:hidden}
.p3-gr svg{position:absolute;inset:0;width:100%;height:100%}
.p3-gl{flex:none;display:flex;flex-wrap:wrap;gap:.3em 1.2em;color:#c3cbd8;font-size:.85em;padding:.4em 0}
.p3-gl i{display:inline-block;width:1.4em;height:3px;border-radius:2px;vertical-align:middle;margin-right:.4em}
.p3-df{flex:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(6.5em,1fr));gap:.5em}
.p3-df .p3-box b{font-size:1.4em}
/* e1: etichetta «in diretta» / «non in gioco», obiettivo a gioco spento, schede in alto (telefono: sotto c'e' il menu a 4 voci) */
.p3-et{font-size:.72em;font-weight:700;text-transform:uppercase;letter-spacing:.06em;border-radius:99px;padding:.15em .6em;margin-right:.5em;white-space:nowrap}
.p3-verde{color:#3ddc84;border:1px solid #1f6b43;background:#0b1f15}.p3-grigia{color:#9aa6b6;border:1px solid #2a3342;background:#0d121a}
.p3-ob{margin-top:.5em;color:#c3cbd8;font-size:1.05em;max-width:30em}.p3-ob b{display:inline;font-size:1em;color:#f2f5f8;font-weight:700}
.p3-alto .p3-bar{order:1}.p3-alto .p3-tasti{order:2;border-top:0;border-bottom:1px solid #1b2230;padding-bottom:0}.p3-alto .p3-corpo{order:3}
.p3-alto .p3-tasti button{min-height:44px}
.p3-run{flex:none;margin-top:.5em;background:#0d121a;border:1px solid #1b2230;border-radius:10px;padding:.45em .7em;color:#c3cbd8;font-size:.95em}.p3-run b{color:#f2f5f8}
.p3-vuoto b{color:#f2f5f8}
/* f01: la riga in alto apre l'elenco delle sessioni salvate; «Torna alla diretta» */
.p3-sxv::after{content:" ▾";color:#9aa6b6;font-weight:400}
.p3-sg{display:flex;align-items:center;gap:.7em;min-width:0;flex:1 1 auto}.p3-sxs{flex:none;color:#9aa6b6;min-height:36px;display:inline-flex;align-items:center}
@media (max-width:440px){.p3-sg~.p3-dx .p3-grigia{display:none}}
.p3-tit{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.p3-torna{all:unset;cursor:pointer;flex:none;display:block;box-sizing:border-box;width:100%;min-height:44px;line-height:44px;text-align:center;font-weight:700;color:#3ddc84;border:1px solid #1f6b43;background:#0b1f15;border-radius:10px;margin-bottom:.6em;touch-action:manipulation}
.p3-torna:focus-visible,.p3-rs:focus-visible,.p3-ind:focus-visible{outline:2px solid #9aa6b6;outline-offset:2px}
.p3-el{display:flex;flex-direction:column;height:100%;min-height:0}
body:not(.p3on) .p3-el{height:auto;min-height:78dvh}
.p3-ind{all:unset;cursor:pointer;color:#f2f5f8;font-weight:700;padding:.2em .1em;min-height:44px;display:inline-flex;align-items:center}
.p3-rs{all:unset;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:.8em;box-sizing:border-box;width:100%;min-height:56px;padding:.5em .7em;margin-bottom:.45em;background:#0d121a;border:1px solid #1b2230;border-radius:10px;touch-action:manipulation}
.p3-rs[aria-current=true]{border-color:var(--ac,#ff5a1f)}
.p3-rs span{min-width:0}.p3-rs b{display:block;font-weight:700}
.p3-rs small{display:block;color:#9aa6b6;font-size:.8em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p3-rs .p3-mg{flex:none;display:inline-flex;align-items:center;gap:.4em;font-weight:800;font-size:1.1em;color:#c084fc;white-space:nowrap}
.p3-rs .p3-mg.p3-no{color:#9aa6b6;font-weight:600}
/* h01: sul PC le schede (Guida/Tempi/Telemetria) e il contesto stanno su una riga sola, sottile */
.p3-alto{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
.p3-alto .p3-tasti{order:0;grid-column:1;grid-row:1;display:flex;border-bottom:1px solid #1b2230;padding:0}
.p3-alto .p3-tasti button{min-height:38px;padding:0 1.3em;font-size:.95em;border-right:0}
.p3-alto .p3-tasti button[aria-selected=true]{box-shadow:inset 0 -3px 0 var(--ac,#ff5a1f);background:transparent}
.p3-alto .p3-bar{order:0;grid-column:2;grid-row:1;min-height:38px;padding:.2em .9em;font-size:.95em;font-weight:600;justify-content:flex-end;gap:1em}
.p3-alto .p3-bar .p3-sx,.p3-alto .p3-bar .p3-sg{flex:0 1 auto}
.p3-alto .p3-corpo{order:0;grid-column:1 / span 2;grid-row:2;min-height:0}
@media (max-width:600px) and (orientation:portrait){
 .p3-alto{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto minmax(0,1fr)}
 .p3-alto .p3-bar{grid-column:1;grid-row:1;justify-content:space-between;min-height:44px;font-size:1.05em}
 .p3-alto .p3-tasti{grid-column:1;grid-row:2;display:grid;grid-template-columns:repeat(3,1fr)}
 .p3-alto .p3-tasti button{justify-content:center;padding:0;min-height:40px}
 .p3-alto .p3-corpo{grid-column:1;grid-row:3}
}
/* h01: Guida ordinata (distacco | questo giro, sotto gli ultimi giri) e tabella con Benzina e Note. Misure normali, niente tasti giganti. */
.p3-gtop{flex:none;display:grid;grid-template-columns:1fr;gap:.6em}
.p3-gtop .p3-delta{flex:none;border:1px solid #1b2230;border-radius:10px;background:#0a0e14;padding:.6em .5em}
.p3-gtop .p3-dl-meglio{background:#0b1f15;border-color:#1f6b43}.p3-gtop .p3-dl-peggio{background:#241012;border-color:#6b2a2e}
.p3-giro{display:flex;flex-direction:column;gap:.35em;min-width:0}
.p3-giro .p3-riga{grid-template-columns:repeat(2,1fr)}
.p3-ult{flex:none;margin-top:.7em}.p3-ult .p3-k{margin-bottom:.2em}
.p3-tab .p3-b{white-space:nowrap;color:#c3cbd8}.p3-tab .p3-nt{color:#9aa6b6;font-size:.9em}
.p3-tab .p3-no-x{color:#e5484d;margin-right:.6em}.p3-tab .p3-no-n{margin-right:.3em}
.p3-tab .p3-nm{display:none;margin-left:.4em}
.p3-tab .p3-t.p3-vl{color:#c084fc}
.p3-tab .p3-s.p3-viola{color:#3ddc84;font-weight:700}
.p3-vd{display:inline-block;width:.8em;height:.8em;border-radius:2px;background:#3ddc84}
@media (min-width:900px) and (min-height:560px){
 .p3-gtop{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);align-items:stretch}
 .p3-gtop .p3-delta b{font-size:76px}
 .p3-giro .p3-riga{grid-template-columns:repeat(2,1fr);gap:.5em}
 .p3-giro .p3-box b{font-size:1.5em}
 .p3-tab td{padding:.3em .4em}.p3-tab .p3-t{font-size:1.05em}
 .p3-tab .p3-g .p3-m{display:none}
}
@media (orientation:landscape) and (max-height:520px){.p3-gtop{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}.p3-gtop .p3-delta b{font-size:56px}.p3-tab .p3-g .p3-m{display:none}}
/* j01: lista semplice dei giri (telefono) */
.p3-sl{flex:1;min-height:0;overflow:auto}
.p3-sr{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:.7em;width:100%;min-height:48px;padding:.3em .5em;border-top:1px solid #131a26;touch-action:manipulation}
.p3-sr[aria-pressed=true]{background:#14202f;box-shadow:inset 3px 0 0 var(--ac,#ff5a1f)}
.p3-sr:focus-visible{outline:2px solid #9aa6b6;outline-offset:-2px}
.p3-sr .p3-sn{flex:none;width:2.2em;color:#9aa6b6;font-weight:700;text-align:right}
.p3-sr .p3-st{flex:none;font-weight:800;font-size:1.2em;white-space:nowrap}
.p3-sr .p3-sm{flex:1;min-width:0;color:#7d8798;font-size:.8em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p3-sr .p3-ic{flex:none;margin-left:auto}
.p3-sr.p3-sp .p3-st{color:#9aa6b6;font-weight:600}
.p3-sr.p3-vl .p3-st{color:#c084fc}
.p3-bx{display:flex;align-items:center;gap:.6em;min-height:22px;padding:0 .5em;color:#7d8798;font-size:.72em;font-weight:700;text-transform:uppercase;letter-spacing:.1em;border-top:1px solid #131a26}
.p3-bs{color:#c9d2de;font-size:.78em}
.p3-bx::before,.p3-bx::after{content:"";flex:1;height:1px;background:#2a3342}
.p3-vt{all:unset;box-sizing:border-box;cursor:pointer;flex:none;display:block;width:100%;min-height:48px;line-height:48px;text-align:center;font-weight:800;color:#05070a;background:var(--ac,#ff5a1f);border-radius:10px;margin-top:.5em;touch-action:manipulation}
.p3-vt:focus-visible{outline:2px solid #f2f5f8;outline-offset:2px}
.p3-semp .p3-tasti{grid-template-columns:repeat(var(--nt,2),1fr)}
.p3-semp .p3-sxs{min-width:max-content;overflow:visible}
@media (max-width:600px) and (orientation:portrait){.p3-tab .p3-b,.p3-tab th.p3-b,.p3-tab .p3-nt,.p3-tab th.p3-nt{display:none}.p3-tab .p3-nm{display:inline}.p3-gtop .p3-delta b{font-size:52px}.p3-tab .p3-g .p3-m{display:block}}
`;
let st=document.getElementById("p3css");if(!st){st=document.createElement("style");st.id="p3css";st.textContent=CSS;document.head.appendChild(st)}

/* f01: sessioni salvate. Una sessione = i giri con lo stesso «s» nel file di quell'auto e pista. Stessi giri e stessi tempi di Tempi. */
const tt=ms=>{ms=Math.round(ms);return Math.floor(ms/60000)+":"+String(Math.floor(ms%60000/1000)).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0")};
const P2=n=>String(n).padStart(2,"0");
function giornoDi(ts){const d=new Date(ts*1000),o=new Date(),g=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime(),n=Math.round((g(o)-g(d))/864e5);
 return P2(d.getDate())+"/"+P2(d.getMonth()+1)+"/"+P2(d.getFullYear()%100)}
const oraDi=ts=>{const d=new Date(ts*1000);return String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0")};
const tipoBreve=t=>t==="prove libere"?"prove":String(t||"");
const nomeAuto=(a,bello)=>{const n=bello?bello(a):String(a||"");return/^\d+$/.test(n)?"F1 "+n:n};
function sessioni(d,riga,bello){
 const per={};((d&&d.giri)||[]).forEach(g=>{(per[g.s]=per[g.s]||[]).push(g)});
 const semp=!!(P3.cfg&&P3.cfg.semplice);
 return Object.keys(per).map(Number).map(s=>{const l=per[s].slice().sort((a,b)=>a.ts-b.ts),ok=l.filter(g=>!g.sp),m=ok.reduce((a,g)=>!a||g.tempo_ms<a.tempo_ms?g:a,null),ty=(l.find(g=>g.ty)||{}).ty||"";
  const mg=semp?semplice(l).mig:(m?m.tempo_ms:null);
  return{file:riga.file,auto:riga.auto,pista:riga.pista,s,ts:l[l.length-1].ts,n:l.length,mig:mg,tipo:tipoBreve(ty),
   t_pista:bello?bello(riga.pista):riga.pista,t_auto:nomeAuto(riga.auto,bello)}})}
function elencoHtml(L,scelta,vivo){
 let h='<div class="p3 p3-el"><div class="p3-bar"><button class="p3-ind" data-p3x="1" aria-label="Chiudi elenco">‹ Indietro</button><span class="p3-dx">Scegli la sessione</span></div><div class="p3-corpo" role="list">';
 if(!L||L.stato==="carico")h+='<div class="p3-vuoto">Un attimo: cerco le sessioni…</div>';
 else if(L.stato==="occupato")h+='<div class="p3-vuoto">Sei in pista.<br><small>Le sessioni si leggono ai box, per non pesare sul gioco.</small></div>';
 else if(L.stato!=="ok")h+='<div class="p3-vuoto">'+((P3.cfg&&P3.cfg.msgErrore)||'Non riesco a leggere le sessioni.<br><small>Controlla la rete e riprova.</small>')+'<br><button class="p3-rs p3-rip" data-p3rip="1"><span><b>Riprova</b></span></button></div>';
 else{
  if(vivo)h+='<button class="p3-rs" data-p3d="1"><span><b>In diretta</b><small>Il gioco è acceso</small></span></button>';
  if(!L.righe.length)h+='<div class="p3-vuoto">Ancora nessuna sessione salvata.<br><small>Compare dopo la prima sessione.</small></div>';
  L.righe.forEach((r,i)=>{
   const sel=scelta&&scelta.file===r.file&&scelta.s===r.s;
   h+='<button class="p3-rs" role="listitem" data-p3r="'+i+'" aria-current="'+(!!sel)+'"><span><b>'+(P3.cfg&&P3.cfg.semplice?E(giornoDi(r.ts))+' '+E(oraDi(r.ts))+' · '+E(r.t_pista):E(r.t_pista)+' · '+E(giornoDi(r.ts))+' '+E(oraDi(r.ts))+(r.tipo?', '+E(r.tipo):''))+'</b><small>'+E(r.t_auto)+' · '+r.n+(r.n===1?' giro':' giri')+(P3.cfg&&P3.cfg.semplice&&r.tipo?' · '+E(r.tipo):'')+'</small></span>'+
    (r.mig!=null?'<span class="p3-mg">'+icona("veloce")+E(tt(r.mig))+'</span>':'<span class="p3-mg p3-no">nessun giro pulito</span>')+'</button>'});
  }
 return h+'</div></div>'}
function guida(v){
 const g=v.guida;if(!g)return"";
 const d=g.delta||{};
 let h;
 if(v.salvato){
  h='<div class="p3-gtop"><div class="p3-delta"><span class="p3-k">Giro migliore</span><b class="p3-pari">'+(g.migliore&&g.migliore.txt?E(g.migliore.txt):"–:––.–––")+'</b>'+(g.obiettivo?'<div class="p3-ob"><span class="p3-k">Obiettivo prossima volta</span>'+E(g.obiettivo)+'</div>':'')+'</div><div class="p3-giro"><span class="p3-k">Questa sessione</span><div class="p3-riga">';
  if(g.ultimo)h+='<div class="p3-box"><span class="p3-k">Ultimo giro</span><b>'+icona(g.ultimo.icona)+E(g.ultimo.txt)+'</b></div>';
  if(g.giri)h+='<div class="p3-box"><span class="p3-k">Giri</span><b>'+E(g.giri.txt)+'</b></div>';
  return h+'</div></div></div>'+mappaGuida(g)+ultimiGiri(g.ultimi)}
 h='<div class="p3-gtop"><div class="p3-delta p3-dl-'+(d.segno||"pari")+'"><span class="p3-k">Distacco dal tuo migliore</span><b class="p3-'+(d.segno||"pari")+'">'+(d.txt?E(d.txt):"–.–––")+'</b></div><div class="p3-giro"><span class="p3-k">Questo giro</span><div class="p3-riga">';
 if(g.ultimo)h+='<div class="p3-box"><span class="p3-k">Ultimo</span><b>'+icona(g.ultimo.icona)+E(g.ultimo.txt)+'</b></div>';
 if(g.migliore)h+='<div class="p3-box"><span class="p3-k">Migliore</span><b>'+icona("veloce")+E(g.migliore.txt)+'</b></div>';
 if(g.benzina)h+='<div class="p3-box"><span class="p3-k">Benzina</span><b>'+E(g.benzina.txt)+'<small>giri'+(g.benzina.litri?' · '+E(g.benzina.litri):'')+'</small></b></div>';
 if(g.gomma)h+='<div class="p3-box p3-gomma"><span class="p3-k">Gomme</span><b>'+E(g.gomma.txt)+'</b></div>';
 return h+'</div></div></div>'+(g.run?'<div class="p3-run">'+E(g.run)+'</div>':'')+mappaGuida(g)+ultimiGiri(g.ultimi)}
/* g01c: la mappa con i numeri delle curve, piccola e solo se la chiede Otto (tasto); non si apre e non si chiude da sola */
function mappaGuida(g){
 if(!g||!g.mappa||typeof ConfrontoSX==="undefined"||!ConfrontoSX.mappaCurve)return"";
 return'<div class="p3-mappa"><button data-p3mappa="1" aria-pressed="'+(!!P3.mappaOn)+'">'+(P3.mappaOn?"Nascondi la mappa":"Mappa delle curve")+'</button>'+(P3.mappaOn?ConfrontoSX.mappaCurve(g.mappa,"",95,true):"")+'</div>'}
function riga(r,s,veloci,bz,note){
 const sp=r.icona==="separazione"?" p3-sep":r.icona==="sporco"?" p3-sp":"";
 const nt=(r.motivo?'<span class="p3-no-x">'+(r.icona==="sporco"?"✕ ":"")+E(r.motivo)+'</span>':"")+(r.nota?'<span class="p3-no-n" title="C’è un appunto su questo giro">📝</span>':"");
 let h='<tr class="'+sp.trim()+'"><td class="p3-g"><span class="p3-n">'+icona(r.icona)+E(r.n)+(r.nota?'<span class="p3-nm" aria-label="appunto">📝</span>':'')+'</span>'+(r.motivo?'<span class="p3-m">'+E(r.motivo)+'</span>':'')+'</td><td class="p3-t'+(r.icona==="veloce"?' p3-vl':'')+'">'+E(r.txt)+
  (veloci&&r.s?'<span class="p3-ss">'+r.s.map(E).join(" · ")+'</span>':'')+'</td>';
 if(s)for(let k=0;k<3;k++)h+='<td class="p3-s'+(r.s_viola&&r.s_viola[k]?' p3-viola':'')+'">'+(r.s&&r.s[k]?E(r.s[k]):"")+'</td>';
 if(bz)h+='<td class="p3-b">'+(r.b!=null?E(r.b):"")+'</td>';
 if(note)h+='<td class="p3-nt">'+nt+'</td>';
 return h+'</tr>'}
/* h01: la tabella dei giri (Giro, Tempo, S1-S3, Benzina, Note). Con `blocchi` e' quella di Tempi, senza e' «Ultimi giri» nella Guida */
function tabella(t,blocchi){
 const s=t.ha_settori,bz=!!t.ha_benzina,nt=true,nc=2+(s?3:0)+(bz?1:0)+(nt?1:0);
 let h='<table class="p3-tab"><thead><tr><th>Giro</th><th>Tempo</th>'+(s?'<th class="p3-s">S1</th><th class="p3-s">S2</th><th class="p3-s">S3</th>':'')+(bz?'<th class="p3-b">Benzina</th>':'')+'<th class="p3-nt">Note</th></tr></thead><tbody>';
 if(blocchi&&t.blocchi&&t.blocchi.length){      /* g02: un titolo per blocco, il giro di separazione tra due blocchi */
  t.blocchi.forEach(b=>{
   if(b.sep){b.giri.forEach(r=>{h+=riga(r,s,false,bz,nt)});return}
   h+='<tr class="p3-bl"><th colspan="'+nc+'" scope="colgroup">'+E(b.titolo)+'</th></tr>';
   b.giri.forEach(r=>{h+=riga(r,s,b.tipo==="giri veloci",bz,nt)})})}
 else t.giri.forEach(r=>{h+=riga(r,s,!blocchi,bz,nt)});
 return h+'</tbody></table>'}
/* j01: la lista semplice. Una sola lista, nessun titolo di gruppo, nessuna media. Tocchi un giro = selezionato; «Telemetria (N)» li apre a confronto. */
function listaSemplice(t){
 const sel=P3.sel||{};let h='<div class="p3-sl" id="p3scr" role="list"'+(t.vivo?' data-vivo="1"':'')+'>';
 t.giri.forEach(r=>{
  const bx='<div class="p3-bx" role="separator">Box</div>';
  if(r.sessione)h+='<div class="p3-bx p3-bs" role="separator">'+E(r.sessione)+'</div>';
  if(r.boxPrima&&!t.inverso)h+=bx;
  const on=!!(r.k&&sel[r.k]);
  h+='<button class="p3-sr'+(r.icona==="sporco"?' p3-sp':r.icona==="veloce"?' p3-vl':'')+'" role="listitem"'+(r.k?' data-p3g="'+E(r.k)+'" aria-pressed="'+on+'"':' disabled')+'><span class="p3-sn">'+E(r.n)+'</span><span class="p3-st">'+E(r.txt)+'</span>'+(r.motivo?'<span class="p3-sm">'+E(r.motivo)+'</span>':'')+icona(r.tipo==="box"?"boxs":r.icona)+'</button>';
  if(r.boxPrima&&t.inverso)h+=bx});
 return h+'</div>'}
function nSel(){return Object.keys(P3.sel||{}).length}
function tempi(v){
 const t=v.tempi;if(!t)return"";
 if(P3.cfg&&P3.cfg.semplice){
  if(!t.giri.length)return'<div class="p3-vuoto">Nessun giro ancora.<br><small>Compaiono dopo il primo giro completo.</small></div>';
  const n=t.giri.some(r=>r.k)?nSel():0;
  return listaSemplice(t)+(n?'<button class="p3-vt" data-p3vt="1">Telemetria ('+n+')</button>':'')}
 const leg='<div class="p3-leg"><span>'+icona("veloce")+'Giro veloce</span><span>'+icona("pulito")+'Pulito</span><span>'+icona("sporco")+'Sporco o nullo</span><span><i class="p3-vd"></i>Miglior settore</span></div>';
 if(!t.giri.length)return'<div class="p3-vuoto">Nessun giro ancora.<br><small>Compaiono dopo il primo giro completo.</small></div>'+leg;
 return'<div style="flex:1;min-height:0;overflow:auto">'+tabella(t,true)+'</div>'+leg}
/* h01: «Ultimi giri» sotto i riquadri della Guida (gli ultimi 6, dal piu' recente) */
function ultimiGiri(u){
 if(!u||!u.giri||!u.giri.length)return"";
 return'<div class="p3-ult"><span class="p3-k">Ultimi giri</span>'+tabella(Object.assign({},u,{giri:u.giri.slice(0,6)}),false)+'</div>'}
const COL_G=["var(--ac,#ff5a1f)","#4da3ff","#3ddc84","#ffd24d","#c084fc","#ff6fb1"];
function grafico(tel){
 const W=1000,H=300,se=tel.serie||[{v:tel.ultimo.v}],u=se[0].v,r=tel.rif&&tel.rif.v;
 const vm=Math.max(60,...se.map(x=>Math.max(...x.v)),...(r||[0])),top=Math.ceil(vm/50)*50;
 const X=(i,n)=>(i/(n-1)*W).toFixed(1),Y=x=>(H-6-(x/top)*(H-12)).toFixed(1);
 const linea=(a,c,w)=>'<polyline fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" vector-effect="non-scaling-stroke" points="'+a.map((x,i)=>X(i,a.length)+","+Y(x)).join(" ")+'"/>';
 let s='<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none" role="img" aria-label="Velocità dell\'ultimo giro sul migliore">';
 for(let y=50;y<top;y+=50)s+='<line x1="0" x2="'+W+'" y1="'+Y(y)+'" y2="'+Y(y)+'" stroke="#161d29" stroke-width="1" vector-effect="non-scaling-stroke"/>';
 if(tel.div)tel.div.forEach(p=>{s+='<line x1="'+(p*W).toFixed(1)+'" x2="'+(p*W).toFixed(1)+'" y1="0" y2="'+H+'" stroke="#3a4558" stroke-width="1" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>'});
 if(r)s+=linea(r,"#7d8798",2);
 se.slice().reverse().forEach((x,j)=>{const c=se.length-1-j;s+=linea(x.v,COL_G[c%COL_G.length],2.4)});s+='</svg>';
 let lab="";
 if(tel.div){const pp=[0].concat(tel.div,[1]);for(let k=0;k<3;k++)lab+='<span style="position:absolute;top:4px;left:calc('+(((pp[k]+pp[k+1])/2)*100).toFixed(1)+'% - 1em);color:#9aa6b6;font-size:.75em;font-weight:700">S'+(k+1)+'</span>'}
 return'<div class="p3-gr">'+s+lab+'</div>'}
function telemetria(v){
 const t=v.tel;if(!t||!t.ok)return'<div class="p3-vuoto">La telemetria compare dopo il primo giro pulito.</div>';
 let h=grafico(t)+'<div class="p3-gl">'+(t.serie?t.serie.map((x,i)=>'<span><i style="background:'+COL_G[i%COL_G.length]+'"></i>'+E(x.etichetta)+(x.tempo?" "+E(x.tempo):"")+'</span>').join(""):'<span><i style="background:var(--ac,#ff5a1f)"></i>Ultimo giro'+(t.ultimo.tempo?" "+E(t.ultimo.tempo):"")+'</span>')+(t.rif?'<span><i style="background:#7d8798"></i>'+E(t.nome_rif)+(t.rif.tempo?" "+E(t.rif.tempo):"")+'</span>':'<span>Nessun migliore da confrontare.</span>')+'</div>';
 if(t.diff&&t.diff.length)h+='<div class="p3-df">'+t.diff.map(d=>'<div class="p3-box"><span class="p3-k">'+E(d.k)+'</span><b class="p3-'+(d.segno||"pari")+'">'+(d.txt?E(d.txt):"–")+'</b></div>').join("")+'</div>';
 return h}
function pagina(v,sez,alto,torna){
 const b=(v&&v.barra)||{},sp=!!(P3.cfg&&P3.cfg.semplice),sezs=sp?SEZ.filter(x=>x[0]!=="guida"||P3.guidaOk()):SEZ;
 let corpo;
 const et=v&&v.ok&&v.salvato?'<span class="p3-et p3-grigia">non in gioco</span>':v&&v.ok&&v.collegato?'<span class="p3-et p3-verde">in diretta'+(b.tempo?" "+E(b.tempo):"")+'</span>':"";
 if(v&&v.ok&&v.salvato&&v.vuoto)corpo='<div class="p3-vuoto">'+v.vuoto+'</div>';
 else if(v&&v.ok&&v.salvato)corpo=sez==="tempi"?tempi(v):sez==="telemetria"?telemetria(v):guida(v);
 else if(!v&&sp)corpo='<div class="p3-vuoto">Un attimo…</div>';
 else if(!v||!v.ok)corpo='<div class="p3-vuoto">Non riesco a leggere la pista adesso.</div>';
 else if(!v.collegato)corpo='<div class="p3-vuoto">Il gioco non è collegato.<br><small>Apri il gioco su una pista.</small></div>';
 else corpo=sez==="tempi"?tempi(v):sez==="telemetria"?telemetria(v):guida(v);
 return'<div class="p3 p3-s-'+sez+(alto?' p3-alto':'')+(sp?' p3-semp':'')+'"'+(sp?' style="--nt:'+sezs.length+'"':'')+'><div class="p3-bar">'+(v&&v.ok&&v.salvato&&!v.vuoto?'<span class="p3-sg"><button class="p3-sx p3-sxs" data-p3menu="1" aria-label="Torna all’elenco delle sessioni">‹ Sessioni</button><b class="p3-tit">'+E(b.sx||"Pista")+'</b></span>':'<button class="p3-sx p3-sxv" data-p3menu="1" aria-label="Scegli la sessione"><span class="p3-tit">'+E(b.sx||"In pista")+'</span></button>')+'<span class="p3-dx">'+et+E(String(b.dx||"").split(" · ").filter(x=>!b.tempo||x!==b.tempo).join(" · "))+'</span></div><div class="p3-corpo" id="p3corpo">'+(torna?'<button class="p3-torna" data-p3d="1">Torna alla diretta</button>':'')+corpo+
  '</div><div class="p3-tasti" role="tablist" aria-label="Schermata in pista">'+sezs.map(([k,n])=>'<button role="tab" data-p3="'+k+'" aria-selected="'+(k===sez)+'">'+n+'</button>').join("")+'</div></div>'}

const P3={sez:"guida",sel:{},cache:{},ultimo:"",el:null,cfg:null,occ:false,scelta:null,elenco:false,lista:null,nl:0,avvio:true,
 pagina,icona,sessioni,
 /* f01: la sessione scelta resta finche' non ne scegli un'altra; riaprendo l'app si riparte dall'ultima (sta solo in memoria) */
 azzera(){P3.cache={};P3.sel={};P3.scelta=null;P3.elenco=false;P3.nl++;P3.lista=null;P3.ultimo="";P3.avvio=true;P3.disegna()},
 /* f02: un errore non resta muto: si riprova una volta dopo 2 s e, se l'elenco resta vuoto, c'e' il tasto «Riprova». Il motivo vero va nel registro (cfg.diag). */
 diag(t){try{if(P3.cfg&&P3.cfg.diag)P3.cfg.diag(String(t))}catch(e){}},
 apriElenco(){
  if(!P3.cfg||!P3.cfg.elenco)return;
  P3.elenco=true;P3.lista={stato:"carico"};P3.disegna();
  const k=++P3.nl,leggi=()=>Promise.resolve().then(()=>P3.cfg.elenco()).catch(e=>{P3.diag("elenco: eccezione "+(e&&e.message||e));return{stato:"errore"}}),
   ok=r=>r&&r.stato?r:{stato:"errore"};
  leggi().then(r=>ok(r).stato!=="errore"?r:new Promise(f=>setTimeout(f,2000)).then(()=>k===P3.nl?leggi():r)).then(r=>{if(k===P3.nl){P3.lista=ok(r);P3.disegna()}})},
 chiudiElenco(){P3.elenco=false;P3.nl++;P3.disegna()},
 vaiA(i){const r=P3.lista&&P3.lista.righe&&P3.lista.righe[i];if(!r)return;
  P3.scelta={file:r.file,auto:r.auto,pista:r.pista,s:r.s};P3.sel={};P3.elenco=false;P3.nl++;P3.cache={};P3.ultimo="";P3.disegna();P3.tick()},
 torna(){P3.scelta=null;P3.sel={};P3.elenco=false;P3.nl++;P3.cache={};P3.ultimo="";P3.disegna();P3.tick()},
 vivo(){return !!(P3.cfg&&P3.cfg.vivo&&P3.cfg.vivo())},
 /* j01: telefono semplice - Guida solo a gioco collegato e non guardando una sessione salvata; altrimenti la scheda di partenza e' Tempi */
 guidaOk(){return !!(P3.cfg&&P3.cfg.semplice)&&P3.vivo()&&!P3.scelta},
 sezE(){return P3.cfg&&P3.cfg.semplice&&P3.sez==="guida"&&!P3.guidaOk()?"tempi":P3.sez},
 selChiavi(){return Object.keys(P3.sel)},
 tocca(k){if(P3.sel[k])delete P3.sel[k];else P3.sel[k]=1;delete P3.cache.telemetria;P3.disegna()},
 /* cfg: {carica(sez)->Promise<json>, attivo()->bool (la schermata e' aperta), menu()->void (Otto tocca la barra in alto)} */
 monta(el,cfg){
  P3.cfg=cfg;
  if(P3.el!==el){P3.el=el;P3.ultimo="";
   el.addEventListener("click",e=>{
    const t=e.target.closest("[data-p3]");if(t){P3.imposta(t.dataset.p3);return}
    P3.avvio=false;
    const gg=e.target.closest("[data-p3g]");if(gg){P3.tocca(gg.dataset.p3g);return}
    if(e.target.closest("[data-p3vt]")){P3.imposta("telemetria");return}
    if(e.target.closest("[data-p3mappa]")){P3.mappaOn=!P3.mappaOn;P3.ultimo="";P3.disegna();return}
    if(e.target.closest("[data-p3d]")){P3.torna();return}
    if(e.target.closest("[data-p3x]")){P3.chiudiElenco();return}
    if(e.target.closest("[data-p3rip]")){P3.apriElenco();return}
    const r=e.target.closest("[data-p3r]");if(r){P3.vaiA(+r.dataset.p3r);return}
    if(e.target.closest("[data-p3menu]"))P3.apriElenco()})}
  P3.disegna();P3.tick();
  if(!P3.timer)P3.timer=setInterval(P3.tick,cfg.ogni||1000)},
 imposta(sez){
  if(!SEZ.some(x=>x[0]===sez))return false;
  if(sez!==P3.sezE()){P3.sez=sez;P3.disegna();P3.tick()}
  return true},
 disegna(){
  if(!P3.el)return;
  const se=P3.sezE(),h=P3.elenco?elencoHtml(P3.lista,P3.scelta,P3.vivo()):pagina(P3.cache[se]||null,se,P3.cfg&&P3.cfg.alto,!!P3.scelta&&P3.vivo())+"";
  if(h===P3.ultimo)return;
  const sc=P3.el.querySelector("#p3scr"),y=sc?sc.scrollTop:null,fondo=!!sc&&sc.scrollTop+sc.clientHeight>=sc.scrollHeight-8;      /* ridisegnando, la lista resta dov'era */
  P3.ultimo=h;P3.el.innerHTML=h;
  const n=P3.el.querySelector("#p3scr");
  if(n){if(n.dataset.vivo&&(!sc||fondo))n.scrollTop=n.scrollHeight;      /* k01: in diretta i giri nuovi arrivano in fondo e la lista li segue, se non sei risalito */
   else if(y!==null)n.scrollTop=y}},
 async tick(){
  if(P3.occ||!P3.cfg||!P3.cfg.attivo()||document.hidden)return;
  P3.occ=true;const sez=P3.sezE(),k=P3.scelta,sg=P3.selChiavi().join("|");
  try{const j=await P3.cfg.carica(sez,P3.scelta,P3.selChiavi());const v=j&&j.v?j.v:j;if(v&&v.tempi&&P3.cfg.semplice&&sez==="tempi"&&P3.cfg.tP)v.tempi=semplice.vivo(v.tempi,P3.cfg.tP);if(v&&v.ok!==undefined){if(k===P3.scelta&&sg===P3.selChiavi().join("|"))P3.cache[sez]=v}else P3.cache[sez]={ok:false}}
  catch(e){P3.cache[sez]={ok:false}}
  P3.occ=false;
  const w=P3.cache[sez];
  if(P3.avvio&&w&&w.ok&&!(P3.cfg.attesa&&P3.cfg.attesa())){P3.avvio=false;if(w.salvato&&!w.vuoto&&!P3.scelta&&!P3.elenco&&P3.cfg.elenco)P3.apriElenco()}
  P3.disegna()},
 collegato(){const v=P3.cache[P3.sez];return !!(v&&v.ok&&v.collegato&&!v.salvato)},
 /* voce: «guida», «mostra i tempi», «apri telemetria» (solo se la schermata e' aperta) */
 voce(cm){
  if(!P3.cfg||!P3.cfg.attivo())return false;
  const m=/^(?:(?:apri|mostra|vai|portami|schermata)\s+(?:a\s+|alla\s+|ai\s+|al\s+)?)?(?:la\s+|i\s+|il\s+)?(guida|tempi|telemetria)$/.exec(String(cm||"").trim());
  return m?P3.imposta(m[1]):false},
 /* tasti 1, 2, 3 (PC) */
 tasto(e){
  if(!P3.cfg||!P3.cfg.attivo()||e.ctrlKey||e.altKey||e.metaKey)return false;
  const t=e.target&&e.target.tagName;if(t==="INPUT"||t==="TEXTAREA"||t==="SELECT"||(e.target&&e.target.isContentEditable))return false;
  const k={1:"guida",2:"tempi",3:"telemetria"}[e.key];return k?P3.imposta(k):false}};
window.P3=P3;
document.addEventListener("keydown",e=>{if(P3.tasto(e))e.preventDefault()});
window.ipVoce=P3.voce;
})();
