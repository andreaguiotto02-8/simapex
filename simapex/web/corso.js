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
 try{AD=await api("/api/adesso");disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso()}catch(e){if(!AD)$("adCosa").textContent="Il programma non risponde."}}
async function muoviCorso(verso){if(!AD)return;try{const j=await api("/api/corso",{verso,lezione:AD.corso.indice});if(j.ok){AD=j;disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso()}}catch(e){}}
function scegliLMU(){GSEL="Le Mans Ultimate";try{localStorage.setItem("simapex_gioco",GSEL)}catch(e){}applicaGioco();disegnaAdesso(true)}
["s-adesso","s-corso"].forEach(i=>$(i).addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;if(b.dataset.corso)muoviCorso(b.dataset.corso);else if(b.dataset.lmu)scegliLMU();else if(b.dataset.vai)vai(b.dataset.vai)}));
$("tabAltro").onclick=e=>{e.stopPropagation();menuAperto()?menuChiudi():menuApri()};
setInterval(()=>{if(schermo==="adesso"||schermo==="corso"||window.serveTitolo)disegnaAdesso()},5000);
if(!GSEL){GSEL="Le Mans Ultimate";applicaGioco()}
vai("adesso");
