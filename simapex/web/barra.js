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

/* h01: riga sottile con le schede di Sessione (Prima / Dopo / Progressi) e, a destra, dove sei («Imola · Prove · P6 · 24:18 · giro 13»).
   Prima e Dopo sono le due metà della pagina Sessione di prima (non si perde niente); Progressi è la schermata dei livelli. Si cambia solo con un tocco. */
(function(){
 const SS={sc:"prima"};
 const mk=attiva=>{const d=document.createElement("div");d.className="sezTab";d.setAttribute("role","tablist");
  d.innerHTML='<button role="tab" data-ss="prima">Prima</button><button role="tab" data-ss="dopo">Dopo</button><button role="tab" data-ss="progressi">Progressi</button><span class="sezCtx"></span>';
  d.querySelectorAll("button").forEach(b=>{b.setAttribute("aria-selected",b.dataset.ss===attiva?"true":"false");b.onclick=()=>scegli(b.dataset.ss)});return d};
 function mostra(){const p=SS.sc!=="dopo";["apPrimaS","sessPrima"].forEach(i=>{const e=$(i);if(e)e.hidden=!p});const d=$("sessDopo");if(d)d.hidden=p;
  document.querySelectorAll("#s-sessione .sezTab button").forEach(b=>b.setAttribute("aria-selected",b.dataset.ss===SS.sc?"true":"false"))}
 function scegli(k){
  if(k==="progressi"){vai("carriera");return}
  SS.sc=k;if(schermo!=="sessione")vai("sessione");mostra()}
 const s1=$("s-sessione"),s2=$("s-carriera");
 if(s1)s1.insertBefore(mk("prima"),s1.firstChild);
 if(s2)s2.insertBefore(mk("progressi"),s2.firstChild);
 mostra();
 window.sessioneScheda=scegli;
 const pulisci=t=>String(t||"").replace(/^lmu_|^f1_/,"");
 function contesto(){
  let t="";
  if(ST&&ST.collegato){const q=[];const n=ST.nome_pista||ST.pista;if(n)q.push(String(n).replace(/^lmu_/,"").replace(/^./,c=>c.toUpperCase()));
   const ty=String(ST.tipo_sessione||"").toLowerCase();if(ty)q.push(ty.charAt(0).toUpperCase()+ty.slice(1));
   if(ST.posizione>0)q.push("P"+ST.posizione);
   if(ST.tempo_rimasto_s>0){const s=Math.round(ST.tempo_rimasto_s);q.push(Math.floor(s/60)+":"+String(s%60).padStart(2,"0"))}
   if(typeof ST.giri_completati==="number")q.push("giro "+(ST.giri_completati+1));t=q.join(" · ")}
  document.querySelectorAll(".sezTab .sezCtx").forEach(e=>{if(e.textContent!==t)e.textContent=t})}
 setInterval(contesto,1000);contesto();
})();
