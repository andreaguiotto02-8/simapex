"use strict";
/* 0.92.0 (q23) REGISTRA LEZIONE: tasto accanto a «Silenzioso». Registra microfono + audio in cuffia in un solo file, solo su questo PC.
   La registrazione gira in un processo a parte, a priorità bassa: qui c'è solo il tasto e la pagina «Lezioni col coach». */
const LEZ={st:{},dati:null,aperta:"",testo:{}};
function lezSec(s){s=Math.max(0,Math.round(s||0));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return(h?h+":"+String(m).padStart(2,"0"):m)+":"+String(x).padStart(2,"0")}
function lezDisegna(){const st=LEZ.st||{},on=!!st.attiva;
 for(const id of ["lezBtn","lezCrusc"]){const b=$(id);if(!b)continue;
  b.textContent=on?"⏺ Registro "+lezSec(st.secondi)+(id==="lezBtn"?" (tocca per fermare)":""):"⏺ Registra lezione";
  b.title=on?"Tocca per fermare e salvare la registrazione (resta solo su questo PC)":"Registra la tua voce e l'audio in cuffia (il coach) per la lezione. Avvisa il coach che registri.";
  b.classList.toggle("on",on);b.classList.toggle("rec",on);b.setAttribute("aria-pressed",on?"true":"false")}
 const av=$("lezAvv");if(av){const m=on&&(st.avvisi||[]).length?st.avvisi[0]:"";av.hidden=!m;av.textContent=m}}
async function lezImposta(on){
 if(on&&!(LEZ.st&&LEZ.st.disponibile===false)){lezToast("Avvisa il coach che stai registrando la lezione.")}
 try{const j=await api("/api/lezione",{on:!!on});LEZ.st=j.stato||{};if(j.stato&&j.stato.ok===false)lezToast(j.stato.errore||"Non sono riuscito ad avviare la registrazione.");else if(j.errore)lezToast(j.errore);LEZ.dati=j}catch(e){lezToast("Il programma non risponde.")}
 lezDisegna();if(schermo==="lezioni")disegnaLezioni()}
let lezT=0;function lezToast(t){const e=$("lezToast");if(!e)return;e.textContent=t;e.hidden=false;clearTimeout(lezT);lezT=setTimeout(()=>{e.hidden=true},9000)}
{const b=document.createElement("button");b.id="lezBtn";b.className="silBtn lezBtn";b.onclick=()=>lezImposta(!(LEZ.st&&LEZ.st.attiva));
 const s=$("silBtn"),ing=$("ingBtn"),rif=s||ing;if(rif&&rif.parentNode)rif.parentNode.insertBefore(b,rif.nextSibling);
 const c=document.createElement("button");c.id="lezCrusc";c.className="silBtn lezBtn";c.onclick=()=>lezImposta(!(LEZ.st&&LEZ.st.attiva));document.body.appendChild(c);
 const t=document.createElement("div");t.id="lezToast";t.hidden=true;t.setAttribute("aria-live","polite");document.body.appendChild(t);
 const a=document.createElement("div");a.id="lezAvv";a.hidden=true;document.body.appendChild(a)}
/* lo stato arriva già con quello del programma (ogni pochi secondi); qui si aggiorna solo il tasto */
setInterval(()=>{try{if(ST&&ST.lezione){LEZ.st=ST.lezione;lezDisegna()}}catch(e){}},2000);
lezDisegna();
(async()=>{try{const j=await api("/api/lezione");LEZ.st=j.stato||{};LEZ.dati=j;lezDisegna()}catch(e){}})();

/* pagina «Lezioni col coach» */
const lezListe=(t,l)=>l&&l.length?"<h3>"+t+"</h3><ul>"+l.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>":"";
function lezRiass(r){if(!r)return"";
 const cons=(r.consigli||[]).map(c=>"<li>"+(c.giro?"<b>giro "+c.giro+"</b> ":"")+(c.curva?"<i>"+esc(c.curva)+"</i> ":"")+esc(c.testo)+"</li>").join("");
 const idee=(r.come_il_coach||[]).map(c=>"<li>"+esc(c.idea)+(c.perche?" <span class=\"mu\">("+esc(c.perche)+")</span>":"")+"</li>").join("");
 return(r.sintesi?"<p>"+esc(r.sintesi)+"</p>":"")+(cons?"<h3>Consigli del coach</h3><ul>"+cons+"</ul>":"")+lezListe("Errori che tornano",r.errori_ricorrenti)+lezListe("Esercizi proposti",r.esercizi)+(idee?"<h3>Cosa dovrebbero fare Simapex e l'ingegnere come il coach</h3><ul>"+idee+"</ul>":"")}
function lezCard(m){const dur=lezSec(m.durata_s||0),r=m.riassunto;let stato;
 if(m.stato==="in corso")stato="In registrazione";else if(r)stato="Riassunto pronto";else if(!m.audio)stato="Audio cancellato";else if((m.durata_s||0)<30)stato="Troppo corta per essere trascritta";else stato="Da trascrivere dopo la sessione, a gioco chiuso";
 const ses=r&&r.sessione?"<p class=\"mu\">Sessione di guida: "+esc(r.sessione.auto||"")+" a "+esc(r.sessione.pista||"")+", "+(r.giri_sessione||0)+" giri. <button data-lez-ses=\""+r.sessione.id+"\">Apri la sessione</button></p>":"";
 const mb=m.byte?Math.round(m.byte/104857.6)/10+" MB":"";
 return"<div class=\"card lezione\" data-nome=\""+esc(m.nome)+"\"><h3>"+esc((m.inizio_txt||"").replace(/^\d{4}-(\d\d)-(\d\d) (\d\d:\d\d).*$/,"$2/$1 · $3"))+" · "+dur+(m.gioco?" · "+esc(m.gioco):"")+"</h3><p class=\"mu\">"+stato+(m.audio?" · audio "+esc(mb)+" sul PC":"")+"</p>"+ses+lezRiass(r)+
  (m.trascritta?"<button data-lez-testo=\""+esc(m.nome)+"\">"+(LEZ.aperta===m.nome?"Nascondi la trascrizione":"Mostra la trascrizione")+"</button> ":"")+
  (m.audio&&m.stato!=="in corso"?"<button class=\"ko\" data-lez-canc=\""+esc(m.nome)+"\">Cancella l'audio</button>":"")+
  (LEZ.aperta===m.nome&&LEZ.testo[m.nome]?"<div class=\"lezTesto\">"+LEZ.testo[m.nome].map(x=>"<div class=\""+(x.chi==="Otto"?"otto":"coach")+"\"><span class=\"mu\">"+x.ora+(x.giro?" · giro "+x.giro:"")+"</span> <b>"+esc(x.chi)+"</b>: "+esc(x.testo)+"</div>").join("")+"</div>":"")+
  (m.cpu_percento_di_un_core!=null?"<p class=\"mu\">Carico misurato: "+m.cpu_percento_di_un_core+"% di un solo core"+(m.memoria_picco_mb?", "+m.memoria_picco_mb+" MB di memoria":"")+".</p>":"")+"</div>"}
async function disegnaLezioni(){const el=$("lezCorpo");if(!el)return;let j=LEZ.dati;
 try{j=await api("/api/lezione");LEZ.dati=j;LEZ.st=j.stato||{}}catch(e){}
 if(!j){el.textContent="Il programma non risponde.";return}
 const st=j.stato||{},on=!!st.attiva,l=j.lavoro||{};
 let h="<div class=\"card\"><h2>Lezioni col coach</h2><p>"+(on?"<b>Sto registrando</b> da "+lezSec(st.secondi)+". Microfono: "+(st.mic_attivo?"ok":"non lo trovo")+" · audio in cuffia: "+(st.uscita_attiva?"ok":"non lo trovo")+".":"Registra la tua voce e l'audio che esce in cuffia (il coach su Discord) in un solo file.")+"</p>"+
  "<button class=\"pri grande\" id=\"lezPagBtn\">"+(on?"Ferma e salva":"⏺ Registra lezione")+"</button>"+
  "<p class=\"mu\">Avvisa il coach che registri. Uso solo personale: l'audio e la trascrizione restano su questo PC e non si condividono. Dopo la lezione, a gioco chiuso, Simapex trascrive con Gemini e scrive un riassunto breve (solo il riassunto va sul telefono).</p>"+
  (st.avvisi&&st.avvisi.length?"<p class=\"avv\">"+st.avvisi.map(esc).join("<br>")+"</p>":"")+
  (!j.gemini?"<p class=\"mu\">Per trascrivere serve la chiave Gemini (Impostazioni).</p>":"")+
  (l.avanza?"<p class=\"mu\">"+esc(l.avanza)+"</p>":"")+(l.errore?"<p class=\"avv\">Non sono riuscito a trascrivere: "+esc(l.errore)+" <button id=\"lezRiprova\">Riprova</button></p>":"")+"</div>";
 h+=(j.lezioni||[]).length?j.lezioni.map(lezCard).join(""):"<div class=\"card\"><p class=\"mu\">Ancora nessuna lezione registrata.</p></div>";
 el.innerHTML=h}
document.addEventListener("click",async e=>{const b=e.target.closest("#s-lezioni button");if(!b)return;
 if(b.id==="lezPagBtn")return lezImposta(!(LEZ.st&&LEZ.st.attiva));
 if(b.id==="lezRiprova"){try{await api("/api/lezione-riprova",{})}catch(x){}return disegnaLezioni()}
 if(b.dataset.lezSes){vai("sessioni");try{apriSessione(+b.dataset.lezSes)}catch(x){}return}
 if(b.dataset.lezTesto){const n=b.dataset.lezTesto;if(LEZ.aperta===n){LEZ.aperta=""}else{LEZ.aperta=n;if(!LEZ.testo[n]){try{LEZ.testo[n]=(await api("/api/lezione-testo?nome="+encodeURIComponent(n))).righe||[]}catch(x){LEZ.testo[n]=[]}}}return disegnaLezioni()}
 if(b.dataset.lezCanc){if(confirm("Cancello per sempre l'audio di questa lezione? La trascrizione e il riassunto restano."))try{await api("/api/lezione-cancella-audio",{nome:b.dataset.lezCanc})}catch(x){}return disegnaLezioni()}});
