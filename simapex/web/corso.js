"use strict";
/* ADESSO (la prima schermata) e CORSO hypercar LMU. I numeri vengono da corso.py, calcolati sui giri veri. */
let AD=null,adT=0;
const inPista=()=>ST.collegato&&!ST.in_box&&(ST.velocita||0)>20;
const barraCorso=c=>{const n=Math.min(c.indice+1,c.totale);return `<div class="avanz"><b>${c.finito?"Corso finito":"Lezione "+n+" di "+c.totale}</b><div class="prog" role="progressbar" aria-valuemin="0" aria-valuemax="${c.totale}" aria-valuenow="${c.indice}"><i style="width:${Math.round(c.indice/c.totale*100)}%"></i></div></div>`};
const esitoTesto=e=>!e?"":e.misurata?"Superata il "+e.quando+": "+e.frase:"Segnata da te il "+e.quando+" (non misurata)";
function metti(el,h){if(el&&el.dataset.h!==h){el.innerHTML=h;el.dataset.h=h}}
function disegnaCorsoDati(){const A=AD;if(!A)return;const c=A.corso,l=c.finito?null:c.lezioni[c.indice];
 let h=barraCorso(c);
 if(l){h+=`<h2>Cosa fare adesso</h2><p class="fai">Sessione ${esc(A.titolo.sessione)}: ${esc(l.fare)}</p><p><b>Obiettivo:</b> ${esc(l.obiettivo)}</p><p><b>Hai finito quando:</b> ${esc(l.criterio)}</p><p class="misura ${c.superata?"si":""}">${c.superata?"✓ Superata. ":""}${esc(c.misura)}</p><button class="pri grande avanti" data-corso="avanti">${c.superata?"Superata: avanti":"Fatto, avanti"}</button>`}
 else h+=`<h2>Corso finito</h2><p class="fai">Hai fatto tutte le lezioni. Ora scegli una pista nuova e rifai la costanza.</p>`;
 if(GSEL&&GSEL!=="Le Mans Ultimate")h+=`<p class="mu">Il corso è per Le Mans Ultimate, adesso hai scelto ${esc(GSEL)}.</p><button data-lmu="1">Passa a Le Mans Ultimate</button>`;
 metti($("adCosa"),h);
 const P=c.lezioni.slice(c.indice+1,c.indice+4);
 metti($("adProssimi"),P.length?"<h3>Poi</h3><ol>"+P.map(x=>`<li value="${x.n}">${esc(x.titolo)}</li>`).join("")+"</ol>":"");
 const f=$("adFine");f.hidden=!A.fine;if(A.fine)metti(f,"<h3>Ultima sessione: 3 cose da correggere</h3><ul>"+A.fine.punti.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>");
 metti($("corsoLista"),barraCorso(c)+c.lezioni.map((x,i)=>`<div class="card lez ${i===c.indice?"ora":i<c.indice?"fatta":""}"><h3>${x.n}. ${esc(x.titolo)}</h3><p><b>Obiettivo:</b> ${esc(x.obiettivo)}</p>${i===c.indice?`<p><b>In pista:</b> ${esc(x.fare)}</p><p><b>Hai finito quando:</b> ${esc(x.criterio)}</p><p class="misura ${c.superata?"si":""}">${esc(c.misura)}</p>`:""}${x.esito?`<p class="mu">${esc(esitoTesto(x.esito))}</p>`:""}${i===c.indice-1?`<button data-corso="indietro">Rifai questa lezione</button>`:""}</div>`).join(""));}
async function disegnaAdesso(forza){if(!forza&&(inPista()||Date.now()-adT<4000))return;adT=Date.now();/* in pista non si chiede niente: il gioco ha la precedenza */
 try{AD=await api("/api/adesso?g="+encodeURIComponent(GSEL));disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso()}catch(e){if(!AD)$("adCosa").textContent="Il programma non risponde."}}
async function muoviCorso(verso){if(!AD)return;try{const j=await api("/api/corso",{verso,lezione:AD.corso.indice,g:GSEL});if(j.ok){AD=j;disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso()}}catch(e){}}
function scegliLMU(){GSEL="Le Mans Ultimate";try{localStorage.setItem("simapex_gioco",GSEL)}catch(e){}applicaGioco();disegnaAdesso(true)}
["s-adesso","s-corso"].forEach(i=>$(i).addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;if(b.dataset.corso)muoviCorso(b.dataset.corso);else if(b.dataset.lmu)scegliLMU();else if(b.dataset.vai)vai(b.dataset.vai)}));
$("tabAltro").onclick=e=>{e.stopPropagation();menuAperto()?menuChiudi():menuApri()};
setInterval(()=>disegnaAdesso(),5000);

/* ---------- TITOLO DELLA SESSIONE e BOX: di quale setup e sessione si parla ---------- */
function nomeSetup(){if(GSEL==="ACC"){const v=($("assFile").value||"").split("/").pop();return v?v.replace(/\.json$/,""):"non scelto"}
 return (AD&&AD.titolo.setup)||(GSEL==="F1 25"?"quello nel gioco":"senza nome (scrivilo nel Box)")}
function contestoSes(){const t=AD?AD.titolo:{};return{gioco:t.gioco||GSEL,auto:bello(t.auto||"")||"auto non ancora vista",pista:bello(t.pista||"")||"pista non ancora vista",setup:nomeSetup(),sessione:t.sessione||"1",lezione:t.lezione||""}}
const rigaSes=c=>`Setup: ${c.setup} · Sessione ${c.sessione} · ${c.pista} · ${c.auto} · ${c.gioco}`;
function disegnaTitolo(){if(!AD)return;const c=contestoSes();
 metti($("titoloSes"),`<b>${esc(c.gioco)} · ${esc(c.auto)} · ${esc(c.pista)}</b><span>Setup: ${esc(c.setup)}</span><span>Sessione ${esc(c.sessione)}</span><span>Lezione ${esc(c.lezione)}</span>`);$("titoloSes").hidden=false;
 document.querySelectorAll(".commentoPer").forEach(e=>metti(e,"<b>Commento per:</b> "+esc(rigaSes(c))));
 const n=$("setupNome");if(n&&document.activeElement!==n)n.value=AD.titolo.setup||"";$("setupNomeRiga").hidden=GSEL==="ACC";
 metti($("commentiLista"),AD.commenti.length?AD.commenti.map(x=>`<div class="rich"><b>Commento per: ${esc(rigaSes(x))}</b><div class="mu">${esc(x.ora)}${x.lezione?" · lezione "+esc(x.lezione):""}</div><div>${esc(x.testo)}</div></div>`).join(""):'<span class="mu">Ancora nessun commento.</span>')}
window.dopoAdesso=disegnaTitolo;
window.salvaCommento=async function(testo){testo=(testo||"").trim();if(!testo)return false;try{const j=await api("/api/commento",{testo,contesto:contestoSes(),g:GSEL});if(!j.ok)return false;AD=j;disegnaTitolo();return true}catch(e){return false}};
$("setupNomeSalva").onclick=async()=>{try{const j=await api("/api/setup-nome",{gioco:GSEL,nome:$("setupNome").value,g:GSEL});if(j.ok){AD=j;$("setupNome").blur();disegnaTitolo();$("guidaMsg").textContent="Nome del setup salvato."}}catch(e){}};
$("assFile").addEventListener("change",disegnaTitolo);
$("commentoSalva").onclick=async()=>{const t=$("assSens").value.trim();if(!t){$("guidaMsg").textContent="Prima scrivi o detta il commento.";return}
 ricordaSens("commento");$("assSens").value="";$("guidaMsg").textContent="Commento salvato."};
/* domande semplici al posto del foglio bianco: una modifica alla volta */
const GUIDATO={"In frenata":{"Le ruote davanti si bloccano":"Sposta la ripartizione dei freni indietro di 0,5%.","Il posteriore si muove":"Sposta la ripartizione dei freni avanti di 0,5%.","Non rallenta abbastanza":"Alza la pressione dei freni di uno scatto. Se è già al massimo, frena prima."},
 "A centro curva":{"Non gira, va largo":"Barra antirollio davanti più morbida di 1 scatto.","Il posteriore scappa":"Barra antirollio dietro più morbida di 1 scatto.","È lenta a cambiare direzione":"Barre antirollio più dure di 1 scatto, davanti e dietro."},
 "In uscita":{"Va largo quando do gas":"Prima apri il gas un po' più tardi. Se resta: barra antirollio davanti più morbida di 1 scatto.","Il retrotreno scivola":"Controllo di trazione (TC) più alto di 1 scatto.","Pattina e non spinge":"Barra antirollio dietro più morbida di 1 scatto."}};
let GD={};
const scelte=(dom,v,k)=>`<p><b>${dom}</b></p><div class="row">${v.map(x=>`<button class="grande ${GD[k]===x?"sel":""}" data-k="${k}" data-v="${esc(x)}">${esc(x)}</button>`).join("")}</div>`;
function disegnaGuidato(){let h=scelte("La macchina va bene?",["Sì","No"],"bene");
 if(GD.bene==="No"){h+=scelte("Dove dà problemi?",Object.keys(GUIDATO),"dove");if(GD.dove)h+=scelte("Cosa fa?",Object.keys(GUIDATO[GD.dove]),"cosa")}
 if(GD.bene==="Sì")h+='<p class="misura si">Bene: non cambiare niente. Salvato.</p>';
 if(GD.cosa)h+=`<div class="card"><b>Prova questa modifica (una sola):</b><p>${esc(GUIDATO[GD.dove][GD.cosa])}</p><p class="mu">Falla nel garage, poi 4 o 5 giri. Regola generale, non calcolata sui tuoi dati.</p></div>`;
 $("guidato").innerHTML=h}
$("guidato").onclick=e=>{const b=e.target.closest("button[data-k]");if(!b)return;const k=b.dataset.k,v=b.dataset.v;
 if(k==="bene"){GD={bene:v};if(v==="Sì")salvaCommento("La macchina va bene.")}else if(k==="dove")GD={bene:"No",dove:v};else{GD.cosa=v;const t=GD.dove+": "+v.toLowerCase()+".";$("assSens").value=t;salvaCommento(t+" Consiglio: "+GUIDATO[GD.dove][v])}
 disegnaGuidato()};
disegnaGuidato();
if(!GSEL){GSEL="Le Mans Ultimate";applicaGioco()}
vai("adesso");
