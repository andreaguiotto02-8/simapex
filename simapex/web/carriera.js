"use strict";
/* PRIMA DELLA PISTA (schermata «adesso»): una cosa alla volta. LIVELLI (schermata «carriera»): la scala e gli esercizi.
   I conti stanno in carriera.py e scuola.py. */
let carSel=new Set(),carDom="",PASSO=1;const carAperti=new Set();
const TIPI={prove:"Prove libere",qualifica:"Qualifica",gara:"Gara"},nomeClasse=c=>c==="Hyper"?"Hypercar":c;
const piega=(id,titolo,corpo)=>`<details data-apri="${id}" ${carAperti.has(id)?"open":""}><summary>${titolo}</summary>${corpo}</details>`;
const menu=(id,nome,v,scelto)=>`<select id="${id}" aria-label="${nome}">${v.map(([k,t])=>`<option value="${esc(k)}" ${k===scelto?"selected":""}>${esc(t)}</option>`).join("")}</select>`;
async function carAzione(azione,valore){try{const j=await api("/api/carriera",{azione,valore,g:GSEL});if(j.ok){AD=j;disegnaCorsoDati();if(window.dopoAdesso)window.dopoAdesso();return j}}catch(e){$("adRisp").textContent="Il programma non risponde."}return null}
function numeriTesto(n){if(!n||!n.giri)return"";const t=ms=>{const m=Math.floor(ms/60000);return m+":"+((ms%60000)/1000).toFixed(3).padStart(6,"0")};
 const r=[n.giri+" giri",n.migliore?"migliore "+t(n.migliore):"nessun giro valido",n.passo?"passo "+t(n.passo):"",n.costanza!=null?"costanza "+n.costanza+"%":"",n.validi+"% nei limiti",n.errori+" errori a giro",n.consumo?n.consumo+" litri a giro":"",n.usura?"gomme "+n.usura+"% a giro":""];return r.filter(Boolean).join(" · ")}
function disegnaDomanda(q){const B=$("adDomanda");B.hidden=!q;if(!q){carDom="";return}
 if(carDom!==q.id){carDom=q.id;carSel=new Set(q.multi?q.gia:[])}
 metti(B,`<p class="mu">Prima di cominciare, una domanda per conoscerti</p><h2>${esc(q.testo)}</h2><div class="row">${q.scelte.map(x=>`<button class="grande ${carSel.has(x)?"sel":""}" data-scelta="${esc(x)}">${esc(x)}</button>`).join("")}</div>${q.multi?'<button class="pri grande avanti" data-conferma="1">Avanti</button>':""}`)}
const barraEs=e=>`<div class="prog" role="progressbar" aria-valuemin="0" aria-valuemax="${e.servono}" aria-valuenow="${e.fatti}"><i style="width:${Math.round(e.fatti/e.servono*100)}%"></i></div>`;
const elenco=v=>"<ul>"+v.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>";
function testoDebrief(d){return "Debrief. "+(d.bene&&d.bene.length?"Bene: "+d.bene[0]+" ":"")+(d.migliora&&d.migliora.length?"Da fare: "+d.migliora.join(" ")+" ":"")+"Prossimo esercizio: "+String(d.esercizio||"").split(". ")[0]+"."}
function htmlDebrief(d){return `<p class="mu">Com'è andata · ${esc(d.titolo)}</p>${d.promosso?`<h2 class="si">${esc(d.promosso)}</h2>`:""}
 <h3 class="bene">Andato bene</h3>${elenco(d.bene||[d.punti[0]])}<h3 class="male">Da migliorare</h3>${elenco(d.migliora&&d.migliora.length?d.migliora:["Niente di ripetuto: bene così."])}
 ${d.parole?`<p>${esc(d.parole)}</p>`:""}<h3>Prossimo esercizio</h3><p class="fai">${esc(d.esercizio||d.prossimo)}</p>${d.esercizio&&d.prossimo?`<p><b>${esc(d.prossimo)}</b></p>`:""}
 <button class="pri grande avanti" data-car="visto">Avanti</button><div class="row"><button data-voce="1">Dimmelo a voce</button></div>${piega("numeri","I numeri",`<p class="mu">${esc(numeriTesto(d.numeri))} · punti presi: ${d.guadagnati}</p>`)}`}
function htmlInPista(C){const e=C.scuola.ora,b=C.briefing;return `<p class="mu">Sessione in corso · ${esc(b.pista)}</p><h2>${esc(e.titolo)}</h2><p class="fai">${e.fatti} di ${e.servono}</p>${barraEs(e)}<p>${esc(e.testa)}</p><p class="mu">Giri fatti: ${C.fatti}. Quando smetti, premi il tasto qui sotto.</p><button class="pri grande avanti" data-car="chiudi">Ho finito: com'è andata?</button><div class="row"><button data-vai="guida">Dati in diretta</button></div>`}
/* q06: la scheda dell'insegnante «Oggi ti consiglio» (prova libera o weekend di gara) */
function htmlConsiglio(k){return `<p class="mu">Cosa fare adesso · oggi ti consiglio</p><h2 class="consiglio">${esc(k.titolo)}</h2><p class="fai">${esc(k.obiettivo)}</p><p><b>Pista:</b> ${esc(k.pista)}<br><b>Auto:</b> ${esc(k.auto)}</p><p>${k.durata.map(([a,v])=>`<b>${esc(a)}:</b> ${esc(v)}`).join("<br>")}</p><p class="mu">${esc(k.come)}</p>${piega("perche","Perché?",`<p>${k.perche.map(esc).join("<br>")}</p>`)}`}
const TITOLI=["Cosa fare oggi","La macchina","Il tuo obiettivo","In pista"];
function htmlPasso(C){const b=C.briefing,e=C.scuola.ora;let c="";
 if(PASSO===1){c=b.consiglio&&b.fonte!=="gioco"?htmlConsiglio(b.consiglio):`<p class="fai">${esc(b.pista)}<br>${esc(b.auto)}</p>`;c+=`<p>Nel gioco scegli: <b>${b.fonte==="gioco"?esc(b.nome_tappa):esc(e.sessione)}</b>.</p>`;
  if(b.nota)c+=`<p class="mu">${esc(b.nota)}</p>`;
  if(b.manca_auto)c+=`<p class="misura">Per questo livello serve un'auto che hai detto di non avere: cambia livello in «Livelli».</p>`;
  c+=b.fonte==="gioco"?'<p class="mu">Lo vedo dal gioco aperto.</p>':piega("scelgo","Voglio cambiare",`<div class="row">${menu("carPista","Pista",C.scelte.piste.map(x=>[x,x]),b.pista)}${menu("carClasse","Auto",C.scelte.classi.map(x=>[x,nomeClasse(x)]),b.classe)}${menu("carTipo","Sessione",Object.entries(TIPI),b.tappa)}<button data-scegli="1">Usa questa</button></div><div class="row"><button data-car="altra">Proponimene un'altra</button></div>`)}
 else if(PASSO===2)c=`<p class="fai">${esc(b.setup_testo)}</p>${b.da_provare?`<p><b>Cambia solo questo:</b> ${esc(b.da_provare)}</p>`:""}<p class="mu">Se la macchina ti dà fastidio dillo all'ingegnere alla radio: prepara lui la modifica.</p><div class="row"><button data-vai="setup">Ho un problema con la macchina</button></div>`;
 else if(PASSO===3)c=`<p class="mu">Livello ${b.livello_n}: ${esc(b.livello)} · esercizio ${e.n} di ${C.scuola.totale}</p><p class="fai">${esc(e.titolo)}</p><p>${esc(e.fare)}</p><p class="mu">${esc(e.misura)}</p>${e.fatti?`<p class="mu">Il tuo meglio finora: ${e.fatti} di ${e.servono}.</p>`:""}`;
 else c=`<p class="mu">Tieni in testa una cosa sola:</p><p class="fai">${esc(e.testa)}</p><p>L'ingegnere ti parla in cuffia, solo in rettilineo. Per chiedergli qualcosa tieni premuto il tasto radio del volante. Per zittirlo: «Ingegnere» in alto.</p>`;
 return `<div class="avanz"><b>Prima di entrare in pista · passo ${PASSO} di 4</b><div class="prog"><i style="width:${PASSO*25}%"></i></div></div><h2>${TITOLI[PASSO-1]}</h2>${c}
 ${PASSO<4?'<button class="pri grande avanti" data-passo="1">Avanti</button>':'<button class="pri grande avanti" data-via="1">Vai in pista</button>'}${PASSO>1?'<div class="row"><button data-passo="-1">Indietro</button></div>':""}`}
const GIOCHI_CAR=[["Le Mans Ultimate","Le Mans Ultimate"],["ACC","ACC"],["F1 25","F1 25"]];
function htmlSelettore(C){return `<p class="mu">Carriera di: <b>${esc(C.gioco)}</b> · livello ${C.briefing.livello_n} di ${C.briefing.livelli}</p><div class="row" role="group" aria-label="Scegli la carriera">${GIOCHI_CAR.map(([k,n])=>{const x=(C.carriere||[]).find(y=>y.gioco===k);return `<button class="grande ${k===C.gioco?"sel pri":""}" data-cg="${esc(k)}" aria-pressed="${k===C.gioco}">${esc(n)}${x?`<small> · livello ${x.livello_n}</small>`:""}</button>`}).join("")}</div>`}
function htmlPilota(C){const p=C.pilota||{},q=AD&&AD.profilo;return `<p class="mu">Uno solo, vale in tutti i giochi.</p>${q&&q.giri?`<p>Ore di guida: <b>${esc(q.ore)}</b> · ${q.giri} giri${q.km?" · "+q.km+" km":""}${q.forte?" · punto di forza: "+esc(q.forte.toLowerCase()):""}</p><p class="mu">Conteggio dal ${esc(q.dal)}. Cosa l'ingegnere sa di te:</p><ul>${q.ingegnere.map(x=>"<li>"+esc(x)+"</li>").join("")}</ul><p class="mu">Il profilo completo (stile di guida, progressi, curiosità) è sul telefono: Carriera › Profilo pilota.</p>`:""}<p>Punto debole: <b>${esc(p.debole||"ancora nessuno: servono più sessioni")}</b></p>${p.costanza!=null?`<p>Costanza media: ${p.costanza}%</p>`:""}<p class="mu">Sessioni guardate: ${p.sessioni||0}${p.giochi&&p.giochi.length?" ("+esc(p.giochi.join(", "))+")":""}</p>${p.consiglio?`<p>${esc(p.consiglio)}</p>`:""}`}
function disegnaCarriera(){const C=AD&&AD.carriera;if(!C)return;const b=C.briefing,d=C.debrief,sc=C.scuola;
 ["adGioco","carGioco"].forEach(i=>metti($(i),htmlSelettore(C)));$("carTitolo").textContent="Livelli · "+C.gioco;
 const debrief=d&&d.visto===false&&!C.fatti,domanda=!debrief&&!C.fatti?C.domanda:null;
 disegnaDomanda(domanda);$("adDebrief").hidden=!debrief;if(debrief)metti($("adDebrief"),htmlDebrief(d));
 $("adCosa").hidden=!!(debrief||domanda);if(!debrief&&!domanda)metti($("adCosa"),C.fatti?htmlInPista(C):htmlPasso(C));
 $("adChiedi").hidden=!!(debrief||domanda||C.fatti);
 const c=C.criteri;
 metti($("carLista"),C.scala.map(x=>x.ora?`<div class="card lez ora"><p class="mu">Sei qui · livello ${x.n} di ${C.scala.length}</p><h2>${esc(x.nome)}</h2><p><b>Obiettivo:</b> ${esc(x.scopo)}</p><p class="mu">${esc(x.auto)} · ${esc(x.piste.join(", "))}</p>
  ${sc.lista.map(e=>`<div class="es ${e.stato}"><b>${e.stato==="fatto"?"✓":e.n} · ${esc(e.titolo)}</b>${e.stato==="ora"?`<p>${esc(e.fare)}</p><p class="mu">${esc(e.misura)}</p>${barraEs(e)}<p class="mu">${e.fatti} di ${e.servono}</p>`:""}</div>`).join("")}
  <p class="mu">${esc(sc.supera)}</p><button class="pri grande avanti" data-fai="1">Fai l'esercizio ${sc.ora.n}</button></div>`
  :`<div class="card lez ${x.fatto?"fatta":""}"><b>${x.fatto?"✓ ":""}${x.n}. ${esc(x.nome)}</b><div class="mu">${esc(x.scopo)}</div>${piega("liv"+x.n,"Cambia livello",`<button data-livello="${x.n}">Passa a questo livello</button>`)}</div>`).join("")
 +`<div class="card">${piega("pilota","Il tuo profilo da pilota (in tutti i giochi)",htmlPilota(C))}</div>`
 +`<div class="card">${piega("storico","Sessioni fatte e setup provati",C.storico.length?C.storico.map(x=>`<div class="rich"><b>${esc(x.setup)}</b><div class="mu">${esc(x.quando)} · ${esc(TIPI[x.tappa]||x.tappa)} · ${x.punti} punti</div><div>${esc(numeriTesto(x.numeri))}</div>${x.modifica?`<div>Provato: ${esc(x.modifica)} ${esc(x.verdetto)}</div>`:""}</div>`).join(""):'<p class="mu">Ancora nessuna sessione.</p>')}
 ${piega("trag",`Traguardi · ${C.punti} punti`,C.traguardi.length?elenco(C.traguardi.map(x=>x.quando+" · "+x.testo)):'<p class="mu">Il primo arriva con il primo debrief.</p>')}
 ${piega("esame","Come funziona l'esame",`<p class="mu">${esc(c.testo)} Gare buone adesso: ${c.buone} su ${c.servono}. Nessuna scadenza.</p>`)}
 ${piega("risposte","Le tue risposte",`<p class="mu">${esc(Object.entries(C.profilo).map(([k,v])=>k+": "+(Array.isArray(v)?v.join(", "):v)).join(" · ")||"Nessuna ancora.")}</p><button data-car="rifai_domande">Rispondi di nuovo</button>`)}
 ${b.gioco==="Le Mans Ultimate"?'<div class="row"><button data-vai="corso">Lezioni extra sulle hypercar</button></div>':""}</div>`);}
["s-adesso","s-carriera"].forEach(i=>$(i).addEventListener("toggle",e=>{const id=e.target.dataset&&e.target.dataset.apri;if(id)e.target.open?carAperti.add(id):carAperti.delete(id)},true));
["s-adesso","s-carriera"].forEach(i=>$(i).addEventListener("click",async e=>{const x=e.target.closest("button");if(!x)return;const C=AD&&AD.carriera;if(!C)return;
 if(x.dataset.cg){if(x.dataset.cg!==GSEL){PASSO=1;impostaGioco(x.dataset.cg,"mano")}return}
 if(x.dataset.car){const a=x.dataset.car;if(a==="visto")PASSO=1;const j=await carAzione(a);if(a==="chiudi"&&j&&j.carriera.debrief)emetti(testoDebrief(j.carriera.debrief),false)}
 else if(x.dataset.passo){PASSO=Math.max(1,Math.min(4,PASSO+ +x.dataset.passo));disegnaCarriera();scrollTo(0,0)}
 else if(x.dataset.via){const s=C.scuola.ora;PASSO=1;emetti("Briefing. "+C.briefing.pista+". Obiettivo: "+s.titolo+". "+s.testa+" Ti parlo in rettilineo.",false);vai("guida")}
 else if(x.dataset.fai){PASSO=1;vai("adesso");disegnaCarriera()}
 else if(x.dataset.voce&&C.debrief)rispondiVoce(testoDebrief(C.debrief))
 else if(x.dataset.vai)vai(x.dataset.vai);
 else if(x.dataset.scegli){carAperti.delete("scelgo");carAzione("scegli",{pista:$("carPista").value,classe:$("carClasse").value,tipo:$("carTipo").value})}
 else if(x.dataset.livello){PASSO=1;carAzione("livello",+x.dataset.livello)}
 else if(x.dataset.scelta){const q=C.domanda,v=x.dataset.scelta;if(!q)return;if(!q.multi)carAzione("risposta",{id:q.id,scelte:[v]});else{carSel.has(v)?carSel.delete(v):carSel.add(v);disegnaDomanda(q)}}
 else if(x.dataset.conferma&&C.domanda&&carSel.size)carAzione("risposta",{id:C.domanda.id,scelte:[...carSel]})}));
$("adDomVai").onclick=async()=>{const q=$("adDom").value.trim(),C=AD&&AD.carriera;if(!q||!C)return;const b=C.briefing,R=$("adRisp");R.textContent="Un attimo...";
 try{const j=await api("/api/ingegnere",{domanda:`Sessione proposta: ${b.nome_tappa} a ${b.pista}, ${b.auto}. Esercizio: ${C.scuola.ora.titolo}.${C.pilota&&C.pilota.debole?` Punto debole del pilota (in ogni gioco): ${C.pilota.debole}.`:""} Domanda: ${q}`,dati:ST,piano:true});R.textContent=j.ok?j.risposta:j.errore}catch(e){R.textContent="Il programma non risponde."}};
/* il tasto «Ingegnere» in alto: si vede quando parla e si zittisce con un tocco */
function disegnaIngBtn(){const b=$("ingBtn");b.textContent=ING.voce?"Ingegnere: acceso":"Ingegnere: zitto";b.classList.toggle("zitto",!ING.voce);b.classList.toggle("parla",ING.voce&&Date.now()-(emetti.ultimo||0)<6000)}
$("ingBtn").onclick=()=>{ING.voce=!ING.voce;$("ingVoce").checked=ING.voce;try{localStorage.setItem("simapex_voce",ING.voce?"1":"0")}catch(x){}if(!ING.voce){zittisci();$("radioTxt").hidden=true}disegnaIngBtn()};
setInterval(disegnaIngBtn,700);disegnaIngBtn();
