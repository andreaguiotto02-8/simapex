"use strict";
/* h01 (1.3.0) BARRA ORDINATA: una barra sola in alto (SIMAPEX, 4 sezioni, stato del gioco, Ingegnere a tendina, tasto ⋮).
   Tutto quello che non serve spesso sta nel menu ⋮. Qui si spostano i tasti che c'erano già (con i loro comandi) e si disegnano il menu «Ingegnere» e i due interruttori nuovi.
   Niente cambia da solo: nessuna schermata si apre senza un tocco di Otto (a01). */
(function(){
 const mettiIn=(id,el,testo)=>{const d=$(id);if(!d||!el)return;if(testo)el.textContent=testo;el.classList.add("mnVoce");d.replaceWith(el)};
 /* Registra lezione, Schermo intero, Chiudi: gli stessi tasti di prima, spostati nel menu */
 mettiIn("mnIntero",$("intero"),"Schermo intero");
 mettiIn("mnChiudi",$("chiudi"),"Chiudi Simapex");
 const lez=$("lezBtn");if(lez)mettiIn("mnLez",lez);else{const d=$("mnLez");if(d)d.remove()}
 const sil=$("silBtn");if(sil)sil.hidden=true;
 const lc=$("lezBtn");if(lc)lc.classList.remove("silBtn");
 /* Collega telefono: apre Impostazioni sul riquadro del telefono */
 $("mnTel").addEventListener("click",()=>{setTimeout(()=>{const b=$("telBox");if(b&&b.scrollIntoView)b.scrollIntoView({block:"start"})},60)});
 /* Archivio e altre schermate: si apre/chiude dentro il menu */
 $("mnArch").onclick=()=>{const l=$("mnArchLista"),a=l.hidden;l.hidden=!a;$("mnArch").setAttribute("aria-expanded",a?"true":"false");$("mnArch").lastChild.textContent=a?"▾":"▸"};
 /* Novità: rilegge l'elenco e lo mostra, non cambia schermata */
 $("mnNovita").onclick=()=>{try{menuChiudi();$("novV").textContent=$("ver").textContent;$("novL").innerHTML=NOVITA.slice(0,3).map(x=>"<li>"+esc(x)+"</li>").join("");$("novita").hidden=false;
  $("novOk").onclick=()=>{$("novita").hidden=true;try{localStorage.setItem("simapex_novita_vista",$("ver").textContent)}catch(e){}}}catch(e){}};
 /* Tasti del volante: acceso/spento (come un tocco di Maiusc o F9) */
 $("mnTasti").onclick=async()=>{const on=!(ST&&ST.tastiera_attiva);try{await api("/api/tasti-interruttore",{on});if(ST)ST.tastiera_attiva=on}catch(e){}barraDisegna()};
 /* Ingegnere: Parla / Solo appunti / Muto */
 const sel=$("ingSel");
 function ingStato(){return SIL.on?"appunti":(!ING.voce||(ST&&ST.radio_livello?ST.radio_livello:ING.rl)==="muto")?"muto":"parla"}
 window.ingScegli=async function(v){
  if(v==="appunti"){silImposta(true);try{if(typeof tvDici==="function")tvDici({ing:"appunti"})}catch(e){}return}
  if(SIL.on)silImposta(false);
  if(v==="muto"){const f=$("ingFreq");if(f)f.value="muto";ING.rl="muto";if(ST)ST.radio_livello="muto";try{await api("/api/radio-livello",{livello:"muto"})}catch(e){}try{zittisci()}catch(e){}try{$("radioTxt").hidden=true}catch(e){}}
  else{ING.voce=true;try{localStorage.setItem("simapex_voce","1");$("ingVoce").checked=true}catch(e){}
   if(ING.rl==="muto"||(ST&&ST.radio_livello==="muto")){ING.rl="essenziale";if(ST)ST.radio_livello="essenziale";const f=$("ingFreq");if(f)f.value="minima";try{await api("/api/radio-livello",{livello:"essenziale"})}catch(e){}}}
  try{disegnaIngBtn()}catch(e){}barraDisegna();try{if(typeof tvDici==="function")tvDici({ing:ingStato()})}catch(e){}};
 window.ingStato=ingStato;
 sel.onchange=()=>window.ingScegli(sel.value);
 function barraDisegna(){
  const st=ingStato();if(document.activeElement!==sel&&sel.value!==st)sel.value=st;sel.className="ingSel "+st;
  const on=!!(ST&&ST.tastiera_attiva),t=$("mnTasti");t.setAttribute("aria-checked",on?"true":"false");$("mnTastiSt").textContent=on?"acceso":"spento";t.classList.toggle("acceso",on);
  const tp=$("teleP");$("mnTelSt").textContent=tp&&!tp.hidden?"collegato":"";
  $("mnVer").textContent=$("ver").textContent;
  const n=$("mnGiocoNota");if(n)n.textContent=GSEL?"Scelto: "+({"Le Mans Ultimate":"Le Mans Ultimate","ACC":"Assetto Corsa Competizione","F1 25":"F1 25"}[GSEL]||GSEL)+". In automatico col gioco aperto.":"In automatico col gioco aperto.";
  document.querySelectorAll("#giocoSel button").forEach(b=>b.classList.toggle("act",b.dataset.g===GSEL))}
 window.barraDisegna=barraDisegna;
 setInterval(barraDisegna,700);barraDisegna();
})();

/* j03 (1.4.0): la sezione «Sessione» (lavoro da fare) non c'è più: niente schede Prima / Dopo in alto. La barra è Pista, Calendario, Garage.
   Si tolgono solo le schermate: i dati salvati e i file restano dove sono. */

/* j03: Calendario = un mese normale (mese.js, lo stesso del telefono). Solo gare online e lezioni col coach; un tocco su un giorno mostra i suoi eventi. */
(function(){
 const MP=Object.assign(Mese.iniziale(),{voci:[]});
 const oraDi=q=>{const m=String(q||"").match(/[ T](\d\d:\d\d)/);return m?m[1]:""};
 function evento(v){
  const t=Mese.tipo(v),ora=oraDi(v.quando),p=String(v.titolo||"").split(" · ");
  if(t==="lezione")return'<div class="meseEv lezione"><div class="mu">Lezione col coach'+(ora?" · "+esc(ora):"")+'</div><b>'+esc(v.titolo||"")+'</b>'+(v.sola_lettura?"":' <button data-mtogli="'+esc(v.id)+'">Togli</button>')+'</div>';
  const pista=pistaCorta(v.sola_lettura&&p.length>1?p[p.length-1]:v.titolo),camp=v.sola_lettura&&p.length>1?p.slice(0,-1).join(" · "):"";
  return'<div class="meseEv gara"><div class="mu">Gara online'+(ora?" · "+esc(ora):"")+'</div><b style="font-size:1.15em">'+esc(pista)+'</b>'+(camp?'<div class="mu">'+esc(camp)+'</div>':"")+
   (v.benzina&&v.benzina.testo?'<div class="mu">'+esc(v.benzina.testo)+'</div>':"")+(v.link?' <a href="'+esc(v.link)+'" target="_blank" rel="noopener">Apri su SimGrid</a>':"")+(v.sola_lettura?"":' <button data-mtogli="'+esc(v.id)+'">Togli</button>')+'</div>'}
 async function disegna(rifai){
  const B=$("meseP");if(!B)return;
  if(rifai!==false){try{const j=await api("/api/calendario?g=");MP.voci=(j&&j.voci)||[]}catch(e){}}      /* tutte le voci: le lezioni col coach valgono per ogni gioco, le gare solo per quello scelto */
  const G=GSEL||"Le Mans Ultimate";
  B.innerHTML=Mese.html(MP.voci.filter(v=>Mese.tipo(v)==="lezione"||!v.gioco||v.gioco===G||v.gioco==="Altro gioco"),MP,evento)}
 window.meseDisegnaPC=disegna;
 const dc0=window.disegnaCal;      /* ogni volta che l'elenco del calendario cambia (aggiungi, togli) si rifà anche il mese */
 if(typeof dc0==="function")window.disegnaCal=async function(v){try{await dc0(v)}catch(e){}disegna()};
 document.addEventListener("click",async e=>{
  const t=e.target.closest&&e.target.closest("#meseP [data-mtogli]");
  if(t){try{const r=await fetch("/api/calendario",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({azione:"togli",id:+t.dataset.mtogli,gioco:GSEL})}).then(x=>x.json());if(r.ok)disegna()}catch(x){}return}
  const b=e.target.closest&&e.target.closest("#meseP [data-mese]");if(!b)return;
  Object.assign(MP,Mese.tocca(MP,b.dataset.mese));disegna(false)});
 document.addEventListener("DOMContentLoaded",()=>disegna());
})();

/* j03: Garage = solo l'essenziale: i giochi, le auto e le piste che hai usato, le impostazioni base.
   Il resto (setup con l'assistente, campo visivo, guida del volante, setup provati) è in ⋮ › Archivio › Box: stessa schermata di prima. */
(function(){
 const GAR={idx:null,g:""};
 const data=ts=>ts?new Date(ts*1000).toLocaleDateString("it-IT",{day:"numeric",month:"short"}):"";
 const riga=(t,n,ts)=>'<div class="rich"><b>'+esc(t)+'</b> <span class="mu">'+n+(n===1?" giro":" giri")+(ts?" · "+data(ts):"")+'</span></div>';
 async function disegna(){
  const B=$("garageEss");if(!B)return;
  const G=GSEL||"Le Mans Ultimate";
  let occupato=false;
  try{const j=await api("/api/confronto/indice?g="+encodeURIComponent(G));if(j&&j.occupato)occupato=true;else{GAR.idx=(j&&Array.isArray(j.piste))?j.piste:[];GAR.g=G}}catch(e){}
  const idx=GAR.g===G?(GAR.idx||[]):[],au={},pi={};
  idx.forEach(v=>{const a=au[v.auto]=au[v.auto]||{n:0,ts:0};a.n+=v.n||0;a.ts=Math.max(a.ts,v.ultimo_ts||0);const q=pi[v.pista]=pi[v.pista]||{n:0,ts:0};q.n+=v.n||0;q.ts=Math.max(q.ts,v.ultimo_ts||0)});
  const ord=o=>Object.entries(o).sort((x,y)=>y[1].ts-x[1].ts);
  const vuoto='<p class="mu">'+(occupato&&GAR.g!==G?"Sei in pista: l'elenco si apre ai box.":"Compaiono dopo i primi giri.")+'</p>';
  B.innerHTML='<div class="card"><h2>Giochi</h2><div class="row" id="garGiochi">'+GIOCHI3.map(g=>'<button class="grande'+(g===GSEL?" act pri":"")+'" data-gg="'+esc(g)+'" aria-pressed="'+(g===GSEL)+'">'+esc(g)+'</button>').join("")+'</div></div>'+
   '<div class="card"><h2>Auto usate</h2>'+(ord(au).length?ord(au).map(([k,v])=>riga(bello(k),v.n,v.ts)).join(""):vuoto)+'</div>'+
   '<div class="card"><h2>Piste usate</h2>'+(ord(pi).length?ord(pi).map(([k,v])=>riga(pistaCorta(bello(k)),v.n,v.ts)).join(""):vuoto)+'</div>'+
   '<div class="card"><button class="grande" id="garImp">Impostazioni</button></div>'}
 window.garageEssDisegna=disegna;
 document.addEventListener("click",e=>{
  const g=e.target.closest&&e.target.closest("#garageEss [data-gg]");if(g){impostaGioco(g.dataset.gg,"mano");return}
  if(e.target.closest&&e.target.closest("#garImp"))vai("impostazioni")});
})();

/* k02 (1.4.2): menu ⋮ › Carburante. Lo stesso calcolatore del telefono (carburante.js); i numeri arrivano da /api/m/telefono (giri puliti salvati).
   Si calcola solo quando si apre la schermata (ai box): niente conti mentre si guida, nulla nel ciclo di lettura del gioco. */
(function(){
 let TELC=null;
 const gioco=()=>GSEL||(ST&&ST.gioco)||"";
 const piste=()=>((TELC&&TELC.piste)||[]).filter(p=>!gioco()||!p.gioco||p.gioco===gioco());
 async function disegna(){
  const el=$("s-carb");if(!el)return;
  if(!TELC)el.innerHTML='<div class="card"><h2>Carburante</h2><p class="mu">Un attimo...</p></div>';
  for(let i=0;i<4&&schermo==="carb";i++){      /* in pista il PC non prepara i dati (risponde «occupato»): si riprova da fermo */
   try{const j=await api("/api/m/telefono");if(j&&j.piste){TELC=j;break}}catch(e){}
   await new Promise(r=>setTimeout(r,1500))}
  if(schermo!=="carb")return;
  if(!TELC||!TELC.piste){el.innerHTML='<div class="card"><h2>Carburante</h2><p class="mu">Non riesco a leggere i tuoi giri adesso (in pista il PC non li prepara): riapri questa schermata ai box.</p></div>';return}
  Carburante.monta(el,{piste,nome:{pista:x=>bello(x),auto:a=>a.nome_auto||bello(a.auto)},
   memoria:{leggi:()=>{try{return JSON.parse(localStorage.getItem("simapex_carb")||"null")}catch(e){return null}},scrivi:o=>{try{localStorage.setItem("simapex_carb",JSON.stringify(o))}catch(e){}}}})}
 window.disegnaCarbPC=disegna;
 const prima=vai;vai=function(s){prima(s);if(s==="carb")disegna()};
})();
