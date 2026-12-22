"use strict";
/* q29b «Prima e dopo la gara»: giro guidato, checklist pre-gara, riassunto a voce di fine sessione, obiettivi di tempo.
   Mai in mezzo alla guida: le schede compaiono solo da fermo (box); la voce parte solo se Otto la chiede (tocco o a voce).
   Con il Silenzioso niente voce: solo scritto. Il giro guidato si legge solo ai box, fermo o in un giro lento in prove. */
const PP={d:null,g:null,pista:"",chain:null,dentro:false,sceltaPista:""};
const ppEsc=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const ppVisto=(k,id)=>{try{return localStorage.getItem("simapex_pp_"+k)===String(id)}catch(e){return false}};
const ppSegna=(k,id)=>{try{localStorage.setItem("simapex_pp_"+k,String(id))}catch(e){}};
const ppMuto=()=>typeof SIL!=="undefined"&&SIL.on;
const ppVoceSpenta=()=>ppMuto()||(typeof annModo==="function"&&annModo()==="spenta");
const ppLivello=()=>((ST.prepost||{}).livello)||"normale";
const ppT=ms=>{const t=ms/1000,m=Math.floor(t/60);return m+":"+(t-m*60).toFixed(3).padStart(6,"0")};
const ppSec=ms=>(Math.abs(ms)/1000).toFixed(1).replace(".",",");
/* si puo' parlare del giro guidato solo ai box/fermo, o in un giro lento in prove: mai in gara, qualifica o in velocita' */
function ppPuoParlare(){if(!ST.collegato)return true;const v=ST.velocita||0;if(ST.in_box||v<5)return true;return(ST.sessione==null||ST.sessione===0)&&v<=130}
function ppFermo(){return typeof annFermo==="function"?annFermo():!ST.collegato}
function ppStop(){PP.chain=null;try{annFerma()}catch(e){}ppDisegnaTasti()}
function ppDici(t){if(ppMuto())return false;PP.dentro=true;try{annDici(t)}catch(e){try{parlaNormale(t,true)}catch(x){}}PP.dentro=false;return true}
(function(){const o=window.annFerma;if(typeof o!=="function")return;window.annFerma=function(){if(!PP.dentro&&PP.chain)PP.chain=null;return o.apply(this,arguments)}})();
/* legge una lista di frasi una dopo l'altra (tempo stimato: circa 2 parole al secondo), si ferma se non si puo' piu' parlare */
function ppLeggi(frasi,fine){if(ppMuto()||!frasi.length)return;const tok={};PP.chain=tok;let i=0;
 const passo=()=>{if(PP.chain!==tok)return;if(!ppPuoParlare()){PP.chain=null;ppDisegnaTasti();return}
  if(i>=frasi.length){PP.chain=null;ppDisegnaTasti();if(fine)fine();return}
  const t=frasi[i++];ppDici(t);ppDisegnaTasti();setTimeout(passo,Math.max(2200,t.split(/\s+/).length/2.1*1000+900))};
 passo()}
/* ---------- scheda che compare da sola (solo da fermo) ---------- */
let ppCardEl=null;
function ppCard(){if(ppCardEl)return ppCardEl;ppCardEl=document.createElement("div");ppCardEl.id="ppCard";ppCardEl.className="ppCard";ppCardEl.hidden=true;ppCardEl.setAttribute("role","region");ppCardEl.setAttribute("aria-label","Ingegnere: prima e dopo la gara");document.body.appendChild(ppCardEl);
 ppCardEl.onclick=e=>{const b=e.target.closest("button[data-pp]");if(!b)return;ppAzione(b.dataset.pp,b.dataset.id||"")};return ppCardEl}
function ppAzione(a,id){const P=ST.prepost||{};
 if(a==="chiudi-ck"&&P.checklist){ppSegna("ck",P.checklist.id);ppStop()}
 else if(a==="chiudi-ri"&&P.riassunto){ppSegna("ri",P.riassunto.id);ppStop()}
 else if(a==="chiudi-gi"&&P.giro){ppSegna("gi",P.giro.pista);ppStop()}
 else if(a==="voce-ck"&&P.checklist)ppLeggi(P.checklist.righe.map(r=>r.t),null);
 else if(a==="voce-ri"&&P.riassunto)ppLeggi([P.riassunto.voce],null);
 else if(a==="voce-gi"&&P.giro){ppSegna("gi",P.giro.pista);ppGiro(P.giro.pista,P.giro.auto,true)}
 else if(a==="leggi-gi"&&P.giro){ppSegna("gi",P.giro.pista);PP.sceltaPista=P.giro.pista;vai("prepost")}
 else if(a==="apri")vai("prepost");
 else if(a==="stop")ppStop();
 ppGira()}
function ppSceltaCard(){const P=ST.prepost;if(!P)return null;
 if(P.checklist&&!ppVisto("ck",P.checklist.id))return"ck";
 if(P.riassunto&&!ppVisto("ri",P.riassunto.id))return"ri";
 if(P.giro&&!ppVisto("gi",P.giro.pista))return"gi";return null}
function ppGira(){const el=ppCard();const k=ppSceltaCard();const P=ST.prepost||{};
 const cruscotto=typeof inCruscotto==="function"&&inCruscotto();
 /* Silenzioso: niente schede da sole, tranne il riassunto scritto; in guida e nel cruscotto mai */
 if(!k||!ppFermo()||cruscotto||(ppMuto()&&k!=="ri")||schermo==="guida"&&!ST.in_box&&(ST.velocita||0)>5){if(!el.hidden){el.hidden=true;el.innerHTML="";delete el.dataset.f}return}
 const voce=!ppVoceSpenta();const sono=PP.chain?`<button data-pp="stop">■ Stop</button>`:"";
 let h="";
 if(k==="ck"){const c=P.checklist;h=`<b>Controllo prima del via</b> <span class="mu">${ppEsc(c.titolo)}</span><ul>${c.righe.map(r=>"<li>"+ppEsc(r.t)+"</li>").join("")}</ul>
  <div class="row">${voce?`<button class="pri" data-pp="voce-ck">▶ Leggi a voce</button>`:""}${sono}<button data-pp="chiudi-ck">Fatto</button></div>`}
 else if(k==="ri"){const r=P.riassunto;h=`<b>Com'è andata${r.pista?" a "+ppEsc(r.pista):""}</b> <span class="mu">30 secondi</span>
  ${r.debrief?dbPunti(r.debrief):`<p class="ppBene">${r.bene.map(x=>"✔ "+ppEsc(x)).join("<br>")}</p><p class="ppLav">${r.lavora.map(x=>"→ "+ppEsc(x)).join("<br>")}</p>${r.prossima&&r.prossima.setup?`<p class="ppLav">🔧 ${ppEsc(r.prossima.setup)}</p>`:""}`}
  <div class="row">${voce?`<button class="pri" data-pp="voce-ri">▶ Riassunto a voce</button>`:""}${sono}<button data-pp="apri">Tutto</button><button data-pp="chiudi-ri">Chiudi</button></div>`}
 else{const g=P.giro;h=`<b>Pista nuova: ${ppEsc(g.nome_pista)}</b><p class="mu">Vuoi il giro guidato? Circa 3 minuti, curva per curva: dove frenare, che marcia, punti di riferimento.</p>
  <div class="row">${voce?`<button class="pri" data-pp="voce-gi">▶ Giro guidato a voce</button>`:""}${sono}<button data-pp="leggi-gi">Leggi</button><button data-pp="chiudi-gi">No grazie</button></div>`}
 const firma=k+"|"+(PP.chain?1:0)+"|"+h.length;if(el.dataset.f!==firma){el.dataset.f=firma;el.innerHTML=h}el.hidden=false}
setInterval(()=>{try{ppGira()}catch(e){}},700);
/* ---------- giro guidato ---------- */
async function ppCarica(pista,auto){const q=pista?"?pista="+encodeURIComponent(pista)+(auto?"&auto="+encodeURIComponent(auto):""):"";
 try{PP.g=await(await fetch("/api/giro_guidato"+q)).json()}catch(e){PP.g={ok:false,motivo:"Non riesco a leggere i dati: riprova tra poco."}}return PP.g}
async function ppGiro(pista,auto,voce){const g=await ppCarica(pista,auto);if(!g||!g.ok){if(voce&&ppPuoParlare())ppDici(g&&g.motivo?g.motivo:"Non ho il disegno di questa pista.");return}
 if(voce){if(!ppPuoParlare())return;      /* in gara, in qualifica o veloci: zitto, resta scritto */
  const corto=ppLivello()==="meno";const frasi=(g.intro?[g.intro]:[]).concat(g.passi.map(p=>corto?p.corto:p.testo));
  ppLeggi(["Giro guidato di "+g.nome_pista+", circa "+g.minuti+(g.minuti===1?" minuto.":" minuti.")].concat(frasi),null)}}
function ppGiroHtml(g){if(!g)return'<p class="mu">Un attimo…</p>';if(!g.ok)return'<p class="mu">'+ppEsc(g.motivo||"Non disponibile.")+'</p>';
 const sel=(g.piste||[]).map(p=>`<option value="${ppEsc(p[0])}"${p[0]===g.pista?" selected":""}>${ppEsc(p[1])}</option>`).join("");
 return`<div class="row"><label class="mu" for="ppPista">Pista</label><select id="ppPista">${sel}</select></div>
  <p class="mu">Circa ${g.minuti} ${g.minuti===1?"minuto":"minuti"} a voce. ${g.in_arrivo?"Sto cercando i punti di riferimento da fonti pubbliche: riapri tra un minuto.":""}</p>
  ${g.intro?`<p>${ppEsc(g.intro)}</p>`:""}
  <ol class="ppGiro">${g.passi.map(p=>`<li><b>Curva ${p.n}</b> <span class="mu">${ppEsc(p.tipo)}${p.tuo?" · con i tuoi dati":""}</span><br>${ppEsc(ppLivello()==="meno"?p.corto:p.testo)}</li>`).join("")}</ol>
  <p class="mu">${ppEsc(g.avviso)}</p>`}
/* ---------- obiettivi di tempo ---------- */
function ppGrafico(o){const pr=o.progressi||[];if(pr.length<1)return"";const W=300,H=84,m=8;const tutti=pr.map(x=>x.ms).concat([o.target_ms]);const lo=Math.min.apply(null,tutti),hi=Math.max.apply(null,tutti),span=Math.max(1,hi-lo);
 const y=ms=>m+(ms-lo)/span*(H-2*m),x=i=>pr.length===1?W/2:m+i*(W-2*m)/(pr.length-1);
 const pts=pr.map((p,i)=>x(i).toFixed(1)+","+y(p.ms).toFixed(1)).join(" ");
 return`<svg viewBox="0 0 ${W} ${H}" class="ppGraf" role="img" aria-label="Il tuo giro migliore sessione dopo sessione: da ${ppT(pr[0].ms)} a ${ppT(pr[pr.length-1].ms)}. Obiettivo ${ppT(o.target_ms)}.">
  <line x1="${m}" x2="${W-m}" y1="${y(o.target_ms).toFixed(1)}" y2="${y(o.target_ms).toFixed(1)}" stroke="#ffc233" stroke-dasharray="5 4"/>
  <polyline points="${pts}" fill="none" stroke="#4da3ff" stroke-width="2.5"/>${pr.map((p,i)=>`<circle cx="${x(i).toFixed(1)}" cy="${y(p.ms).toFixed(1)}" r="3.5" fill="#4da3ff"/>`).join("")}</svg>
  <div class="mu ppLeg"><span style="color:#4da3ff">●</span> migliore di ogni sessione · <span style="color:#ffc233">- -</span> obiettivo ${ppT(o.target_ms)}</div>`}
function ppObiettiviHtml(l){if(!l||!l.length)return'<p class="mu">Servono almeno 3 giri validi su una pista e un\'auto: poi qui trovi un obiettivo di tempo realistico, che sale solo dopo i successi.</p>';
 return l.map(o=>`<div class="ppOb"><b>${ppEsc(o.nome_pista)}</b> <span class="mu">${ppEsc(o.nome_auto)} · ${ppEsc(o.gioco)}</span>
  <p>${ppEsc(o.testo)}</p><p class="mu">Il tuo migliore: ${ppT(o.best_ms)}${o.manca_ms>0?" · ti mancano "+ppSec(o.manca_ms)+" s":" · raggiunto!"}${o.raggiunti?" · obiettivi già presi: "+o.raggiunti:""}</p>${ppGrafico(o)}</div>`).join("")}
/* t02: l'ingegnere di setup dopo la sessione: 1-2 modifiche col perché, il file pronto, lo storico */
function dbSetup(u){const e=ppEsc;if(!u)return"";
 const m=u.modifiche||[],h=u.storico||[];
 const lista=m.length?`<ul class="dbSu">${m.map(x=>`<li><b>${e(x.voce)}: ${x.prima?e(x.prima)+" → ":""}${e(x.nuovo)}</b>${x.volante?" <span class='mu'>(dal volante)</span>":""}<br>${e(x.frase)} <span class="mu">(visto da: ${e(x.fonte)})</span></li>`).join("")}</ul>`:"";
 const storia=h.length?`<details class="dbSt"><summary>Cosa hai già cambiato su questa pista</summary><ul>${h.map(x=>`<li>${e(x.quando)}: ${x.modifiche.map(y=>e(y.cosa)+(y.perche?" ("+e(y.perche)+")":"")).join("; ")} — <b>${e(x.risultato)}</b></li>`).join("")}</ul></details>`:"";
 return`<div class="dbP dbSetup"><span class="dbK">Setup · cosa cambio e perché</span>${lista}<p>${e(u.testo||"")}</p>${storia}</div>`}
/* s03: i 3 punti del debriefing (stessa scrittura nella scheda, nella pagina e in Sessione > Dopo) */
function dbPunti(d){const e=ppEsc,seg=(d.segnalazioni||[]);
 return`<div class="dbP dbBene"><span class="dbK">1 · Fatto bene</span><p>${e(d.bene.testo)}</p></div>
  <div class="dbP dbErr"><span class="dbK">2 · Errore che costa di più</span><p>${e(d.errore.testo)}</p></div>
  <div class="dbP dbOb"><span class="dbK">3 · Obiettivo per la prossima sessione</span><p>${e(d.obiettivo.testo)}</p></div>
  ${d.focus&&d.focus.esito?`<div class="dbP dbOb"><span class="dbK">Focus del coach · gradino ${d.focus.gradino}</span><p>${e(d.focus.esito)}</p></div>`:""}
  ${dbSetup(d.setup)}
  <div class="dbSeg"><span class="dbK">Le tue segnalazioni</span>${seg.length?`<ul>${seg.map(x=>"<li>"+e(x.testo)+"</li>").join("")}</ul>`:'<p class="mu">Nessuna segnalazione in questa sessione.</p>'}</div>`}
/* ---------- pagina ---------- */
function ppRiassuntoHtml(r){if(!r)return'<p class="mu">Dopo la prossima sessione (almeno 2 giri validi) qui trovi cosa è andato bene e su cosa lavorare.</p>';
 return`${r.debrief?dbPunti(r.debrief):`<p class="ppBene">${r.bene.map(x=>"✔ "+ppEsc(x)).join("<br>")}</p><p class="ppLav">${r.lavora.map(x=>"→ "+ppEsc(x)).join("<br>")}</p>${r.prossima&&r.prossima.setup?`<p class="ppLav">🔧 ${ppEsc(r.prossima.setup)}</p>`:""}`}
  ${ppVoceSpenta()?"":`<div class="row"><button class="pri" data-ppp="voce-ri">▶ Riassunto a voce (${r.secondi} s)</button><button data-ppp="stop">■ Stop</button></div>`}`}
function ppChecklistHtml(c){if(!c)return'<p class="mu">Compare da sola 5 minuti prima di una gara del Calendario, o quando Le Mans Ultimate è al via di una gara. Puoi chiederla a voce: «checklist».</p>';
 return`<p><b>${ppEsc(c.titolo)}</b></p><ul>${c.righe.map(r=>"<li>"+ppEsc(r.t)+"</li>").join("")}</ul>
  ${ppVoceSpenta()?"":`<div class="row"><button class="pri" data-ppp="voce-ck">▶ Leggi a voce</button><button data-ppp="stop">■ Stop</button></div>`}`}
function ppDisegnaTasti(){try{if(schermo==="prepost")ppScrivi()}catch(e){}}
function ppScrivi(){const el=document.getElementById("ppCorpo");if(!el)return;const d=PP.d||{},P=ST.prepost||{};
 el.innerHTML=`<div class="card"><h2>Giro guidato</h2><p class="mu">Prima di una pista nuova: curva per curva, dove frenare, che marcia, punti di riferimento. Anche a voce: «giro guidato». Solo ai box, fermo o in un giro lento.</p>
  <div id="ppGiroBox">${ppGiroHtml(PP.g)}</div>${ppVoceSpenta()||!PP.g||!PP.g.ok?"":`<div class="row"><button class="pri" data-ppp="voce-gi">▶ Leggi a voce</button><button data-ppp="stop">■ Stop</button></div>`}</div>
  <div class="card"><h2>Controllo prima del via</h2>${ppChecklistHtml(d.checklist||P.checklist)}</div>
  <div class="card"><h2>Debriefing: com'è andata</h2>${ppRiassuntoHtml(d.riassunto||P.riassunto)}</div>
  <div class="card"><h2>Obiettivi di tempo</h2><p class="mu">Uno per pista e auto, dai tuoi giri veri. Sale solo dopo i successi, mai da solo verso il basso.</p>${ppObiettiviHtml(d.obiettivi)}</div>`}
async function disegnaPrepost(){ppScrivi();
 try{PP.d=await(await fetch("/api/prepost?forza=1")).json()}catch(e){PP.d=null}
 await ppCarica(PP.sceltaPista||"",PP.sceltaPista?"":"");PP.sceltaPista="";ppScrivi()}
document.addEventListener("click",e=>{const b=e.target.closest("button[data-ppp]");if(!b)return;const a=b.dataset.ppp,d=PP.d||{},P=ST.prepost||{};
 if(a==="stop")ppStop();
 else if(a==="voce-ri"){const r=d.riassunto||P.riassunto;if(r)ppLeggi([r.voce],null)}
 else if(a==="voce-ck"){const c=d.checklist||P.checklist;if(c)ppLeggi(c.righe.map(x=>x.t),null)}
 else if(a==="voce-gi"&&PP.g&&PP.g.ok)ppGiro(PP.g.pista,"",true).then(ppDisegnaTasti);
 ppDisegnaTasti()});
document.addEventListener("change",async e=>{if(e.target.id==="ppPista"){await ppCarica(e.target.value,"");ppScrivi()}});
/* ---------- a voce ---------- */
window.prepostVoce=function(cm){
 if(/\bgiro guidato\b|\bguidami\b.*\bpista\b/.test(cm)){if(!ppPuoParlare()){ppDici("Il giro guidato lo leggo solo ai box o in un giro lento.");return true}
  const g=(ST.prepost||{}).giro;ppGiro(g?g.pista:(ST.collegato?ST.pista:""),g?g.auto:(ST.collegato?ST.auto:""),true);return true}
 if(/\bchecklist\b|\bcontrollo (pre|prima).{0,6}(gara|via)\b/.test(cm)){fetch("/api/prepost?forza=1").then(r=>r.json()).then(j=>{PP.d=j;const c=j.checklist;if(!c){ppDici("Non c'è nessuna gara vicina.");return}if(!ppMuto())ppLeggi(c.righe.map(r=>r.t),null);if(schermo!=="prepost")vai("prepost")}).catch(()=>ppDici("Non riesco."));return true}
 if(/\briassunto\b/.test(cm)||/\bcom e andata (la )?sessione\b/.test(cm)){const r=(ST.prepost||{}).riassunto;if(!r){ppDici("Non ho ancora niente: servono almeno due giri validi.");return true}
  if(!ppFermo())return true;ppLeggi([r.voce],null);return true}
 if(/\bobiettivo\b.*\btempo\b|\bobiettivi di tempo\b/.test(cm)){fetch("/api/obiettivi_tempo").then(r=>r.json()).then(j=>{const l=j.obiettivi||[];const o=l.find(x=>x.pista===ST.pista&&x.auto===ST.auto)||l[0];
   if(!o){ppDici("Servono almeno tre giri validi su una pista.");return}ppDici("Obiettivo di tempo: "+o.testo)}).catch(()=>ppDici("Non riesco."));return true}
 if(PP.chain&&/^(stop|basta|zitto|ferma)$/.test(cm.trim())){ppStop();return true}
 return false};
