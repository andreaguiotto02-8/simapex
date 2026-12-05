"use strict";
/* CARRIERA: «Adesso» = briefing dell'ingegnere e debrief; «La mia carriera» = livelli, traguardi, punti. I conti stanno in carriera.py. */
let carSel=new Set(),carDom="";const carAperti=new Set();
const FONTE={gioco:"Vedo dal gioco cosa stai guidando: mi adatto",tua:"L'hai scelto tu",consiglio:"Il mio consiglio"},TIPI={prove:"Prove libere",qualifica:"Qualifica",gara:"Gara"},nomeClasse=c=>c==="Hyper"?"Hypercar":c;
const piega=(id,titolo,corpo)=>`<details data-apri="${id}" ${carAperti.has(id)?"open":""}><summary>${titolo}</summary>${corpo}</details>`;
const menu=(id,nome,v,scelto)=>`<select id="${id}" aria-label="${nome}">${v.map(([k,t])=>`<option value="${esc(k)}" ${k===scelto?"selected":""}>${esc(t)}</option>`).join("")}</select>`;
async function carAzione(azione,valore){try{const j=await api("/api/carriera",{azione,valore,g:GSEL});if(j.ok){AD=j;disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso()}}catch(e){$("adRisp").textContent="Il programma non risponde."}}
const carRiga=(t,v)=>`<p><b>${t}:</b> ${esc(v)}</p>`;
function numeriTesto(n){if(!n||!n.giri)return"";const t=ms=>{const m=Math.floor(ms/60000);return m+":"+((ms%60000)/1000).toFixed(3).padStart(6,"0")};
 const r=[n.giri+" giri",n.migliore?"migliore "+t(n.migliore):"nessun giro valido",n.passo?"passo "+t(n.passo):"",n.costanza!=null?"costanza "+n.costanza+"%":"",n.validi+"% nei limiti",n.errori+" errori a giro",n.consumo?n.consumo+" litri a giro":"",n.usura?"gomme "+n.usura+"% a giro":""];return r.filter(Boolean).join(" · ")}
function disegnaDomanda(q){const B=$("adDomanda");B.hidden=!q;if(!q){carDom="";return}
 if(carDom!==q.id){carDom=q.id;carSel=new Set(q.multi?q.gia:[])}
 metti(B,`<h3>Una domanda per conoscerti</h3><p><b>${esc(q.testo)}</b></p><div class="row">${q.scelte.map(x=>`<button class="grande ${carSel.has(x)?"sel":""}" data-scelta="${esc(x)}">${esc(x)}</button>`).join("")}</div>${q.multi?'<button class="pri" data-conferma="1">Conferma</button>':""}`)}
function disegnaCarriera(){const C=AD&&AD.carriera;if(!C)return;const b=C.briefing,d=C.debrief;
 const D=$("adDebrief");D.hidden=!d||C.fatti>0;if(d)metti(D,`<h2>Debrief: ${esc(d.titolo)}</h2><ol>${d.punti.map(x=>"<li>"+esc(x)+"</li>").join("")}</ol><p class="mu">${esc(numeriTesto(d.numeri))}</p><p><b>${esc(d.prossimo)}</b> Punti presi: ${d.guadagnati}.</p>`);
 let h=`<div class="avanz"><b>${esc(b.gioco)} · Livello ${b.livello_n} di ${b.livelli}: ${esc(b.livello)}</b></div><p class="mu">${FONTE[b.fonte]}</p><h2>${esc(b.nome_tappa)} a ${esc(b.pista)}</h2>
 <p class="fai">${esc(b.auto)}, ${b.giri} giri</p>${carRiga("Obiettivo",b.obiettivo)}`;
 if(b.nota)h+=`<p class="mu">${esc(b.nota)}</p>`;
 if(b.manca_auto)h+=`<p class="misura">Per questo livello serve un'auto che hai detto di non avere: scegli un altro livello in «Carriera».</p>`;
 if(C.fatti)h+=`<p class="misura ${C.fatti>=b.giri?"si":""}">Giri fatti: ${C.fatti} di ${b.giri}.</p><p class="mu">${esc(numeriTesto(C.numeri))}</p><button class="pri grande avanti" data-car="chiudi">Ho finito: fammi il debrief</button>`;
 else h+=`<p><b>Vai in pista:</b> conto i giri da solo.</p>`;
 h+=piega("come","Come fare",`<ol>${b.passi.map(x=>"<li>"+esc(x)+"</li>").join("")}</ol><h3>${esc(b.setup)}</h3><p>${esc(b.setup_testo)}</p>${b.da_provare?carRiga("Modifica da provare",b.da_provare):""}${carRiga("Il coach",b.coach)}${carRiga("L'ingegnere guarda",b.guarda)}`);
 if(b.fonte!=="gioco")h+=`<div class="row"><button data-car="altra">${b.fonte==="tua"?"Consigliami tu":"Un'altra proposta"}</button></div>`+piega("scelgo","Scelgo io",`<div class="row">${menu("carPista","Pista",C.scelte.piste.map(x=>[x,x]),b.pista)}${menu("carClasse","Auto",C.scelte.classi.map(x=>[x,nomeClasse(x)]),b.classe)}${menu("carTipo","Sessione",Object.entries(TIPI),b.tappa)}<button data-scegli="1">Va bene questa</button></div>`);
 metti($("adCosa"),h);disegnaDomanda(C.domanda);
 const c=C.criteri,ultimo=b.livello_n===b.livelli;
 metti($("carLista"),`<div class="card"><h3>Livello ${b.livello_n}: ${esc(b.livello)} · ${C.punti} punti</h3><p class="misura ${c.buone>=c.servono?"si":""}">${ultimo?"Sei al livello più alto.":`Gare buone: ${c.buone} su ${c.servono} che servono per salire.`}</p><p class="mu">${esc(c.testo)} Nessuna scadenza: vai al tuo ritmo.</p></div>
 <div class="card"><h3>Traguardi</h3>${C.traguardi.length?"<ul>"+C.traguardi.map(x=>"<li>"+esc(x.quando+" · "+x.testo)+"</li>").join("")+"</ul>":'<p class="mu">Il primo arriva con il primo debrief.</p>'}</div>
 <div class="card">${piega("scala","La scala dei livelli",C.scala.map(x=>`<p><b>${x.fatto?"✓ ":x.ora?"▶ ":""}${x.n}. ${esc(x.nome)}</b> — ${esc(x.scopo)}<br><span class="mu">${esc(x.auto)} · ${esc(x.piste.join(", "))}</span></p>${x.ora?"":`<button data-livello="${x.n}">Passa a questo livello</button>`}`).join(""))}
 ${piega("storico","Sessioni fatte e setup provati",C.storico.length?C.storico.map(x=>`<div class="rich"><b>${esc(x.setup)}</b><div class="mu">${esc(x.quando)} · ${esc(TIPI[x.tappa]||x.tappa)} · ${x.centrato?"obiettivo centrato":"obiettivo non raggiunto"} · ${x.punti} punti</div><div>${esc(numeriTesto(x.numeri))}</div>${x.modifica?`<div>Provato: ${esc(x.modifica)} ${esc(x.verdetto)}</div>`:""}</div>`).join(""):'<p class="mu">Ancora nessuna sessione.</p>')}
 ${piega("risposte","Le tue risposte",`<p class="mu">${esc(Object.entries(C.profilo).map(([k,v])=>k+": "+(Array.isArray(v)?v.join(", "):v)).join(" · ")||"Nessuna ancora.")}</p><button data-car="rifai_domande">Rispondi di nuovo</button>`)}</div>`);}
["s-adesso","s-carriera"].forEach(i=>$(i).addEventListener("toggle",e=>{const id=e.target.dataset&&e.target.dataset.apri;if(id)e.target.open?carAperti.add(id):carAperti.delete(id)},true));
["s-adesso","s-carriera"].forEach(i=>$(i).addEventListener("click",e=>{const x=e.target.closest("button");if(!x)return;const C=AD&&AD.carriera;if(!C)return;
 if(x.dataset.car)carAzione(x.dataset.car);
 else if(x.dataset.scegli){carAperti.delete("scelgo");carAzione("scegli",{pista:$("carPista").value,classe:$("carClasse").value,tipo:$("carTipo").value})}
 else if(x.dataset.livello){carAzione("livello",+x.dataset.livello);vai("adesso")}
 else if(x.dataset.scelta){const q=C.domanda,v=x.dataset.scelta;if(!q)return;if(!q.multi)carAzione("risposta",{id:q.id,scelte:[v]});else{carSel.has(v)?carSel.delete(v):carSel.add(v);disegnaDomanda(q)}}
 else if(x.dataset.conferma&&C.domanda&&carSel.size)carAzione("risposta",{id:C.domanda.id,scelte:[...carSel]})}));
$("adDomVai").onclick=async()=>{const q=$("adDom").value.trim(),C=AD&&AD.carriera;if(!q||!C)return;const b=C.briefing,R=$("adRisp");R.textContent="Un attimo...";
 try{const j=await api("/api/ingegnere",{domanda:`Sessione proposta: ${b.nome_tappa} a ${b.pista}, ${b.auto}, ${b.giri} giri. Obiettivo: ${b.obiettivo} Domanda: ${q}`,dati:ST,piano:true});R.textContent=j.ok?j.risposta:j.errore}catch(e){R.textContent="Il programma non risponde."}};
