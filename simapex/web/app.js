"use strict";
const $=id=>document.getElementById(id);
const esc=t=>String(t==null?"":t).replace(/&/g,"&amp;").replace(/</g,"&lt;");
let tMappa=0, ST={}, FUN={}, SETUP={}, assId=null, schermo="guida", pistaMappa=null, tracciato=null, sesAperta=null, rifSel="precedente", ultimaSes=null;
let GSEL="";try{GSEL=localStorage.getItem("simapex_gioco")||""}catch(e){}
const giocoDi=x=>/^f1_/.test(x||"")?"F1 25":/^lmu_/.test(x||"")?"Le Mans Ultimate":"ACC";
const ACCG=()=>(GSEL||ST.gioco||"ACC")==="ACC", LMUG=()=>(GSEL||ST.gioco)==="Le Mans Ultimate";

let MAPPE=null,mappeAuto=null,mappeTentata={};
async function giroMappe(){const a=ST.auto;if(!a||mappeAuto===a)return;mappeAuto=a;MAPPE=null;
 try{MAPPE=(await api("/api/mappe?auto="+encodeURIComponent(a))).mappe}catch(e){}
 disegnaMappe();if(!MAPPE&&ST.gioco==="ACC"&&ST.claude_configurato&&!mappeTentata[a]){mappeTentata[a]=1;cercaMappe()}}
async function cercaMappe(){const a=ST.auto;if(!a)return;$("mappeTesto").textContent="Sto cercando online cosa fa ogni mappa motore di questa auto... (può volerci un minuto)";$("mappeCerca").disabled=true;
 try{const j=await api("/api/mappe/cerca",{auto:a});if(j.ok){MAPPE=j.mappe}else{$("mappeTesto").textContent="Non sono riuscito: "+j.errore;$("mappeCerca").disabled=false;return}}catch(e){$("mappeTesto").textContent="Il programma non risponde."}
 $("mappeCerca").disabled=false;disegnaMappe()}
function disegnaMappe(){const el=$("mappeTesto");if(!el)return;const m=MAPPE;
 if(!m){el.textContent=ST.auto?"Non ho ancora le mappe di questa auto. "+(ST.claude_configurato?"Tocca il tasto qui sotto.":"Prima collega Claude nelle Impostazioni."):"Entra in pista: appena il programma sa con che auto sei, cerca online cosa fa ogni mappa motore e te lo scrive qui.";return}
 const aff={alta:"affidabile",media:"abbastanza affidabile",bassa:"poco affidabile: controlla tu in pista"}[m.affidabilita]||"";
 el.innerHTML=`<div><b>${esc(m.auto_nome||m.auto)}</b> · <span class="mu">${esc(aff)}${m.ricerca_online?"":" · senza ricerca su internet"}</span></div>`+
 `<ul>${(m.mappe||[]).map(x=>`<li><b>Mappa ${x.numero}:</b> ${esc(x.cosa_fa)}</li>`).join("")}</ul>`+
 `<div><b>Passo costante:</b> ${m.mappa_giri_costanti?"mappa "+m.mappa_giri_costanti+". ":""}${esc(m.quando_passo_costante)}</div>`+
 `<div><b>Spingere:</b> ${m.mappa_spinta?"mappa "+m.mappa_spinta+". ":""}${esc(m.quando_spingere)}</div>`+
 (m.come_si_cambia?`<div><b>Come si cambia:</b> ${esc(m.come_si_cambia)}</div>`:"")+(m.nota?`<div class="mu">Nota: ${esc(m.nota)}</div>`:"")+
 `<div class="mu">Sono solo consigli: la mappa la cambi sempre tu.${(m.fonti||[]).length?" Fonti: "+m.fonti.map(u=>esc(u.replace(/^https?:\/\//,"").split("/")[0])).join(", "):""}</div>`}
$("mappeCerca").onclick=cercaMappe;

/* ---------- utilità ---------- */
function tempoMs(ms){if(!ms||ms<=0||ms>36000000)return "—";const m=Math.floor(ms/60000),r=(ms%60000)/1000;return m+":"+(r<10?"0":"")+r.toFixed(3)}
function bello(s){if(!s)return s;return String(s).replace(/^lmu_/,"").replace(/_/g," ").replace(/\b(gt\d|amg|bmw|ao|evo)\b/gi,m=>m.toUpperCase()).replace(/\b([a-z])/g,m=>m.toUpperCase())}
function dt(ts){return ts?new Date(ts*1000).toLocaleString("it-IT",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}):""}
function sec(ms,seg){const v=(ms/1000);return (seg&&v>0?"+":"")+v.toFixed(2).replace("-","−")}
async function api(url,corpo,_r){const r=await fetch(url,corpo!==undefined?{method:"POST",body:JSON.stringify(corpo)}:undefined);const j=await r.json();
 if(!_r&&j&&typeof j.errore==="string"&&j.errore.indexOf("LIMITE:")===0&&url!=="/api/autorizza-limite"){if(await chiediLimite()){await fetch("/api/autorizza-limite",{method:"POST",body:"{}"});return api(url,corpo,true)}j.errore="Richiesta annullata: limite mensile raggiunto."}
 return j}
const LIM={att:null};
function chiediLimite(){return new Promise(ris=>{if(LIM.att)LIM.att(false);let fatto=false;const box=document.createElement("div");box.style.cssText="position:fixed;left:50%;top:20px;transform:translateX(-50%);z-index:99999;background:var(--pop);border:2px solid var(--ko);border-radius:12px;padding:14px 18px;color:#fff;font:600 16px system-ui;text-align:center";
 box.innerHTML='Limite mensile raggiunto.<br>Autorizzi questa richiesta (costa pochi centesimi)?<br><button id="limSi" style="margin:10px 8px 0;padding:8px 18px">Sì</button><button id="limNo" style="margin:10px 8px 0;padding:8px 18px">No</button>';document.body.appendChild(box);
 const fine=v=>{if(fatto)return;fatto=true;LIM.att=null;clearTimeout(tm);box.remove();ris(v)};LIM.att=fine;const tm=setTimeout(()=>fine(false),30000);
 box.querySelector("#limSi").onclick=()=>fine(true);box.querySelector("#limNo").onclick=()=>fine(false);
 try{rispondiVoce("Limite raggiunto. Autorizzi? Di' sì o no.")}catch(e){}
 setTimeout(()=>{if(!fatto&&!MIC.on)try{micInizia()}catch(e){}},3500)})}

/* nota libera di Otto (salvata con gli esiti delle vecchie prove, che restano) */
async function setFun(id,d){try{const r=await api("/api/funzione",Object.assign({id},d));if(r.ok)FUN=r.funzioni}catch(e){}autoInvia()}
$("noteGen").onchange=e=>setFun("generale",{n:e.target.value});
function disegnaNota(){const t=$("noteGen");if(document.activeElement!==t)t.value=(FUN.generale||{}).n||""}

/* ---------- navigazione ---------- */
const PERCORSI={
"Le Mans Ultimate":[{t:"1 · Divertiti offline",p:["Una sola volta: in gioco Impostazioni → Gameplay → «Enable Plugins» su ON, poi riavvia il gioco (serve a Simapex per leggere i dati).","Gioca da solo (prove libere) con una GT3 su una pista che conosci, per esempio Monza o Spa. 20-30 minuti, senza pressione.","Tieni Simapex sulla Guida: tempi, gomme, carburante e mappa si riempiono da soli."]},
 {t:"2 · Migliora",p:["Stessa auto e stessa pista. Prima di uscire guarda «Prossima sessione».","Fai 8-10 giri allo stesso ritmo, senza uscire di pista.","Dopo, in «Confronto giri», guarda dove perdi di più e lavora su UNA curva alla volta. Il setup lo cambi nel garage del gioco: in «Box» chiedi un consiglio."]},
 {t:"3 · Gara online",p:["Quando i tuoi giri stanno entro un secondo l'uno dall'altro e non esci di pista, prova una gara giornaliera online (la più facile).","Prima della gara apri «Prossima sessione» per carburante (o energia) e gomme.","Primo giro senza rischi: in gara conta arrivare in fondo puliti."]}],
"ACC":[{t:"1 · Divertiti offline",p:["Ferrari 296 GT3 a Misano (o la pista che preferisci), prove libere da solo.","Tieni Simapex sulla Guida e guida per divertirti."]},
 {t:"2 · Migliora",p:["In «Box» crea il setup base e correggi le pressioni.","Fai 8 giri a ritmo costante, poi guarda «Confronto giri» e «Prossima sessione»."]},
 {t:"3 · Gara online",p:["Quando sei costante, prova una gara su un server pubblico o in un campionato italiano.","Prima della gara: «Prossima sessione» per carburante e gomme."]}],
"F1 25":[{t:"1 · Gioca",p:["In F1 25: Impostazioni → Telemetria → UDP On, 127.0.0.1, porta 20777, formato 2025.","Gioca come ti piace (prova a tempo o gran premio): Simapex raccoglie i dati da solo."]},
 {t:"2 · Raccogli i dati",p:["Le sessioni si salvano da sole in «Confronto giri».","Per ora F1 serve solo per giocare e raccogliere dati: i consigli arriveranno dopo."]}]};
function tappaGet(g){try{return +localStorage.getItem("simapex_tappa_"+g)||0}catch(e){return 0}}
function tappaSet(g,i){try{localStorage.setItem("simapex_tappa_"+g,String(i))}catch(e){}}
function disegnaPercorso(){const B=$("percorsoBox"),L=$("percorsoLista");if(!B)return;const P=PERCORSI[GSEL];B.hidden=!P||GSEL==="Le Mans Ultimate";if(B.hidden)return;const ora=Math.min(tappaGet(GSEL),P.length-1);
 L.innerHTML=P.map((x,i)=>`<div class="tappa ${i===ora?"ora":i<ora?"fatta":""}"><b>${i<ora?"✓ ":""}${esc(x.t)}</b>${i===ora?`<ol>${x.p.map(y=>"<li>"+esc(y)+"</li>").join("")}</ol>`+(i<P.length-1?`<button data-tappa="${i+1}">Fatto, passo alla tappa dopo</button>`:""):`<button data-tappa="${i}" style="margin-left:.6em">Vai qui</button>`}</div>`).join("");
 }
function disegnaGiochi(){$("giochiVai").textContent=GSEL?"Gioca a "+GSEL+": vai alla Guida ▶":"Vai alla Guida ▶";const n=$("giochiNota");if(n)n.textContent=GSEL?"Ultimo gioco scelto: "+GSEL+". Tocca un altro gioco per cambiare.":"Tocca il gioco per iniziare.";document.querySelectorAll("#giochiLista button").forEach(b=>b.classList.toggle("act",b.dataset.g===GSEL));disegnaPercorso()}
const GIOCHI3=["Le Mans Ultimate","ACC","F1 25"];
/* UN SOLO punto dove il gioco cambia (tasto in alto, lista, carriera, telefono, gioco aperto): da qui cambiano tutte le schermate */
function impostaGioco(g,da){if(!GIOCHI3.includes(g))return;const cambia=g!==GSEL;GSEL=g;if(cambia&&typeof P3!=="undefined")P3.azzera();try{localStorage.setItem("simapex_gioco",g)}catch(e){}
 if(!cambia){applicaGioco();return}
 sesAperta=null;pistaMappa=null;tracciato=null;applicaGioco();
 if(da!=="tel"&&typeof tvApplico!=="undefined"&&!tvApplico)tvDici({gioco:g});
 try{vai(schermo)}catch(e){}try{giroSetup()}catch(e){}if(window.disegnaAdesso)window.disegnaAdesso(true);if(window.disegnaDaFare)window.disegnaDaFare();if(typeof cfPcAggiorna==="function")cfPcAggiorna()}
function applicaGioco(){document.body.classList.toggle("g-f1",GSEL==="F1 25");document.body.classList.toggle("g-acc",GSEL==="ACC"||!GSEL);document.body.classList.toggle("g-lmu",GSEL==="Le Mans Ultimate");document.querySelectorAll("#giocoSel button").forEach(b=>{const su=b.dataset.g===GSEL;b.classList.toggle("act",su);b.setAttribute("aria-pressed",su)})}
function schedaPrimaVolta(k){try{const ch="simapex_scheda_"+k;if(localStorage.getItem(ch))return;localStorage.setItem(ch,"1");const e=$("prontoScheda");if(e&&k==="pronto")e.hidden=false}catch(e){}}
/* ---- PRONTO: controllo veloce prima di guidare ---- */
async function controlliPronto(){
 const r=[];const F1=GSEL==="F1 25"||(/^f1_/.test(ST.auto||""));const SOLO_ACC=!F1&&ACCG();
 const gioco=ST.gioco_aperto||"";
 r.push({t:"Gioco collegato",ok:!!ST.collegato,aiuto:gioco?"Il gioco è aperto ma non manda dati: entra in sessione (in macchina)."+(F1&&ST.f1_problema?" "+ST.f1_problema:""):"Apri il gioco ed entra in una sessione."});
 let mic={ok:false,aiuto:"Nessun microfono trovato: collega il microfono o scegli quello giusto in Windows (Impostazioni > Sistema > Suono)."};
 try{const d=await navigator.mediaDevices.enumerateDevices();const n=d.filter(x=>x.kind==="audioinput").length;
  if(n){let perm="granted";try{perm=(await navigator.permissions.query({name:"microphone"})).state}catch(e){}
   mic=perm==="denied"?{ok:false,aiuto:"Il microfono è bloccato per Simapex: nella barra del browser permetti il microfono."}:{ok:true,aiuto:""}}}catch(e){}
 r.push({t:"Microfono",ok:mic.ok,aiuto:mic.aiuto});
 if(LMUG()&&!ST.collegato&&ST.lmu_problema)r.push({t:"Le Mans Ultimate manda i dati",ok:false,aiuto:ST.lmu_problema});
 if(SOLO_ACC){const ferrari=(ST.auto||"")==="ferrari_296_gt3";
  r.push({t:"Auto: Ferrari 296 GT3",ok:!ST.collegato?null:ferrari,aiuto:ST.collegato?(ferrari?"":"Stai usando un'altra auto ("+bello(ST.auto||"")+"). Va bene se è voluto."):"Si controlla quando il gioco è collegato."});
  const p=(ST.pressioni||[]).filter(x=>x>0);
  r.push({t:"Pressioni gomme",ok:!ST.collegato?null:(p.length===4),aiuto:ST.collegato?(p.length===4?"":"Non leggo le pressioni: entra in macchina."):"Si controlla quando il gioco è collegato."});}
 r.push({t:"Tasto radio (volante o tastiera)",ok:!!(ST.ptt_tasto&&ST.ptt_tasto>0),aiuto:"Nessun tasto radio scelto: in «Pista» scegli il tasto da usare per parlare."});
 if(SOLO_ACC){let cm=null;try{cm=await (await fetch("/api/comandi")).json()}catch(e){}
  if(cm&&cm.ok){const n=(cm.conflitti||[]).length;r.push({t:"Comandi del volante",ok:n===0,aiuto:n?("Un tasto di Simapex coincide con un comando di ACC (tasto "+cm.conflitti[0].tasto+"): vedi «Comandi».") :""})}}
 let agg=null;try{const j=await (await fetch("/api/aggiornamenti")).json();agg=j.disponibile?("Versione nuova "+j.ultima+": chiudi e riapri Simapex."):""}catch(e){}
 r.push({t:"Simapex aggiornato ("+($("ver").textContent||"")+")",ok:agg===null?null:agg==="",aiuto:agg||"Non riesco a controllare gli aggiornamenti (internet?)."});
 const c=ST.costo_api;if(c)r.push({t:"Costo Claude questo mese",ok:c.dollari<c.limite*0.8?true:(c.dollari<c.limite?null:false),aiuto:"Hai usato $"+c.dollari.toFixed(2)+" su $"+c.limite+": "+(c.dollari<c.limite?"quasi al limite.":"limite raggiunto, ti chiedo l'autorizzazione per ogni richiesta.")});
 return r}
async function disegnaPronto(){const E=$("prontoEsito"),L=$("prontoLista");if(!E)return;
 try{const r=await controlliPronto();const ko=r.filter(x=>x.ok===false);
  E.className="prontoEsito "+(ko.length?"ko":"ok");E.textContent=ko.length?"Manca: "+ko.map(x=>x.t).join(", "):"Tutto pronto. Buona guida!";
  L.innerHTML=r.map(x=>'<div class="pr '+(x.ok===true?"ok":x.ok===false?"ko":"ne")+'"><i>'+(x.ok===true?"✓":x.ok===false?"✕":"–")+'</i><div><b>'+esc(x.t)+'</b>'+(x.ok!==true&&x.aiuto?'<small>'+esc(x.aiuto)+'</small>':"")+'</div></div>').join("");
  window.__PRONTO={ko:ko.length,tot:r.length}}catch(e){E.textContent="Non riesco a fare il controllo."}}
$("prontoRiprova").onclick=disegnaPronto;
function disegnaTasti(){const E=$("tastiUltimo"),P=$("tastiDettaglio"),R=ST.ultimi_tasti;if(!E||!R)return;
 const da=s=>s<60?s+(s===1?" secondo":" secondi")+" fa":s<3600?Math.floor(s/60)+" min fa":"più di un'ora fa";
 const riga=k=>R[k]?k+" "+R[k].testo+", "+da(R[k].secondi)+(R[k].usato?"":" (tasti spenti: tocca Maiusc)"):k+": nessun tasto da quando Simapex è aperto";
 E.textContent=R.ultimo?"Ultimo tasto: "+riga(R.ultimo):"Ultimo tasto: nessuno";E.className="prontoEsito "+(R.ultimo?"ok":"ko");
 const d=ST.ptt_diag||{},g=(d.grezzo||{}).dispositivi||[];
 P.innerHTML=[riga("volante"),riga("tastiera"),"Volante visto da Windows: "+(g.length?g.map(x=>x.slice(10)).join(", "):"nessuno (controlla cavo USB e G HUB)"),R.avviso_admin||""].filter(x=>x).map(esc).join("<br>")}
setInterval(()=>{if(schermo==="pronto")disegnaTasti()},500);
setInterval(()=>{if(schermo==="pronto")disegnaPronto()},3000);

/* ---- COMANDI di ACC ---- */
async function disegnaComandi(){const L=$("comLista");if(!L)return;
 try{const j=await (await fetch("/api/comandi")).json();
  if(!j.ok){L.innerHTML='<p class="mu">'+esc(j.errore||"Non riesco a leggere i comandi.")+'</p>';return}
  const conf=new Set((j.conflitti||[]).map(c=>c.tasto));
  $("comAvviso").innerHTML=(j.conflitti||[]).map(c=>'<div class="banner avviso">Il tasto '+c.tasto+' è usato da Simapex ('+esc(c.azione)+') e anche da ACC ('+esc(c.con)+'): scegli un tasto libero.</div>').join("");
  let g="",h="";for(const v of j.voci){if(v.gruppo!==g){g=v.gruppo;h+='<div class="cg">'+esc(g)+'</div>'}
   h+='<div class="cr'+(v.numero&&conf.has(v.numero)?" conf":"")+'"><b>'+esc(v.nome)+'</b><span>'+esc(v.tasto)+'</span></div>'}
  L.innerHTML=h;
  $("comLiberi").textContent=(j.liberi||[]).length?(j.liberi.join(", ")):"Nessuno: tutti i tasti sono già usati.";
  $("comIdee").innerHTML=(j.idee||[]).length?(j.idee.map(i=>"• "+esc(i.nome)+": "+esc(i.perche)).join("<br>")):"Niente da aggiungere.";
  const sel=$("comCopie");const v0=sel.value;sel.innerHTML=(j.copie||[]).map(c=>'<option>'+esc(c)+'</option>').join("")||'<option value="">Nessuna copia</option>';if(v0)sel.value=v0;
  $("comRip").disabled=!(j.copie||[]).length||j.acc_aperto;$("comRip").title=j.acc_aperto?"Chiudi prima ACC":"";
  $("comMsg").textContent=j.acc_aperto?"ACC è aperto: per ripristinare chiudilo prima.":""}
 catch(e){L.innerHTML='<p class="mu">Non riesco a leggere i comandi.</p>'}}
$("comSalva").onclick=async()=>{try{const j=await api("/api/comandi-copia",{});$("comMsg").textContent=j.nuova?"Copia salvata.":"Già salvata: i comandi non sono cambiati.";disegnaComandi()}catch(e){}};
$("comRip").onclick=async()=>{const c=$("comCopie").value;if(!c)return;try{const j=await api("/api/comandi-ripristina",{copia:c});$("comMsg").textContent=j.ok?"Comandi rimessi. Apri ACC.":(j.errore||"Non riuscito.");disegnaComandi()}catch(e){}};

/* ---- Imposta i tasti del volante a voce (la radio è fissa, vedi mappa_volante.py): avanti, indietro, ripeti, voce (senza usare tasti già usati da ACC) ---- */
let IMPOSTANDO=false;
async function impostaTasti(){if(IMPOSTANDO)return;IMPOSTANDO=true;
 const att=ms=>new Promise(r=>setTimeout(r,ms));
 try{let usati={};try{const c=await (await fetch("/api/comandi")).json();if(c.ok)for(const v of c.voci)if(v.numero)usati[v.numero]=v.nome}catch(e){}
  const passi=[["avanti","per la schermata successiva"],["indietro","per la schermata precedente"],["ripeti","per ripetere l'ultimo messaggio"],["voce","per accendere o spegnere la voce"],["ok","per dire Ok (chiudere le schede e confermare)"]];
  const presi=[];
  for(const [a,desc] of passi){let ok=false;
   for(let prova=0;prova<3&&!ok;prova++){rispondiVoce("Premi il tasto "+desc+".");
    let n=null;
    {await api("/api/tasti",{azione:a});for(let t=0;t<40&&n==null;t++){await att(500);if(ST.tasti&&ST.tasti[a])n=ST.tasti[a]}}
    if(n==null){rispondiVoce("Non ho visto nessun tasto.");continue}
    if(usati[n]||presi.includes(n)){rispondiVoce("Il tasto "+n+" è già usato"+(usati[n]?" da ACC":"")+". Scegline un altro.");await api("/api/tasti",{azione:a,togli:1});continue}
    presi.push(n);ok=true;rispondiVoce("Tasto "+n+".")}
   if(!ok){rispondiVoce("Salto questo.")}}
  rispondiVoce("Fatto. Tasti impostati.")}finally{IMPOSTANDO=false}}

const SCHEDE={pronto:["Un controllo veloce prima di guidare.","Guarda i colori: verde = ok, rosso = c'è una riga che dice cosa fare.","Vedrai gioco, microfono, auto, pressioni, tasto radio e costo."],
comandi:["Mostra i tasti del volante come nel gioco e ne tiene una copia.","Non devi fare niente: se il gioco li azzera, scegli una copia e premi «Ripristina» (con ACC chiuso).","Vedrai la lista, i tasti liberi e i conflitti."],
giochi:["Qui scegli il gioco e vedi il tuo percorso: divertirti, migliorare, gareggiare online.","Tocca il gioco, poi «vai alla Guida».","Passa alla tappa dopo quando ti senti pronto."],
brief:["Il briefing prima di uscire, come in una squadra di F1: il programma della sessione e il riepilogo di quella prima.","Segui le uscite: prima la base, poi cambia UNA cosa sola e confronta.","Vedrai obiettivo, giri, gomme, carburante, cosa tenere o annullare e i tuoi progressi ogni 5 sessioni."],
adesso:["Quattro passi brevi prima di guidare: pista, macchina, obiettivo, cosa tenere in testa.","Leggi, premi «Avanti» e alla fine «Vai in pista».","Finito di guidare premi «Ho finito»: ti dico cosa è andato bene e cosa provare."],
carriera:["La scala dei livelli: sei sul livello aperto.","Fai gli esercizi uno alla volta; l'ultimo è l'esame in gara.","Si segnano da soli dai tuoi giri."],
guida:["La schermata da tenere aperta mentre guidi.","Non devi toccare niente: l'ingegnere parla solo se serve.","Vedrai giro, benzina, gomme e l'ultimo messaggio radio."],
sessioni:["Confronta i tuoi giri, come Track Titan.","Tocca una sessione, scegli un tuo giro e con cosa confrontarlo.","Vedrai la mappa colorata, velocità, freno e gas dei due giri."],
setup:["Il tuo box: il setup della macchina.","Racconta come va la macchina e chiedi una modifica alla volta.","Il piano della sessione ora è in «Prossima sessione»."],
pista:["Il tuo ingegnere di pista.","Scegli voce, volume e tasti; puoi anche fargli una domanda.","Vedrai gli ultimi messaggi e la situazione in pista."],
community:["In alto le gare a cui sei iscritto.","Poi quelle che ti consiglio, con il perché.","Le altre sono chiuse in «Tutte le altre gare»."],
richieste:["Qui ti scrivo solo se mi serve qualcosa.","Fai i passi indicati, poche righe e pochi minuti.","Vedrai il numerino rosso quando c'è qualcosa da fare."],
aiuto:["Le risposte alle domande più comuni.","Cerca la voce che ti serve.","Vedrai spiegazioni brevi."],
impostazioni:["Le regole del programma: voce, volume, limiti.","Cambia solo se serve; le scelte si salvano da sole.","Vedrai volume, frequenza radio e costo del mese."]};
const SCHEDE_NUOVE={giochi:1,brief:2,sessioni:1,setup:1};
function mostraScheda(k){try{const d=SCHEDE[k];if(!d)return;const ch="simapex_scheda_"+k+(SCHEDE_NUOVE[k]===2?"_050":SCHEDE_NUOVE[k]?"_049":"");if(localStorage.getItem(ch))return;const sec=$("s-"+k);if(!sec||sec.querySelector(".scheda"))return;
 const e=document.createElement("div");e.className="scheda";e.innerHTML="<b>Novità qui</b><ol>"+d.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ol>";
 const b=document.createElement("button");b.textContent="Ok";b.onclick=()=>{try{localStorage.setItem(ch,"1")}catch(x){}e.remove()};e.appendChild(b);setTimeout(()=>{if(e.isConnected)b.click()},25000);sec.insertBefore(e,sec.firstChild)}catch(e){}}
function vai(s){schermo=s;$("titoloSes").hidden=s==="adesso"||s==="sessione"||s==="inpista"||s==="carriera"||s==="garage"||!$("titoloSes").innerHTML;document.querySelectorAll(".schermo").forEach(x=>x.hidden=x.id!=="s-"+s);document.querySelectorAll("#nav button").forEach(b=>b.classList.toggle("act",b.dataset.s===s));document.querySelectorAll("#barra .tab").forEach(b=>{if(b.dataset.s===voceMenu(s))b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});document.getElementById("menuBtn").classList.toggle("on",s==="impostazioni");menuNome(s);menuChiudi();
 if(s==="sessione"&&typeof disegnaSessione==="function")disegnaSessione();if(s==="inpista"&&typeof disegnaPista==="function")disegnaPista();if(s==="tcomm")disegnaTcomm();if(s==="allena")disegnaAllena();if(s==="comandi")disegnaComandi();if(s==="pronto")disegnaPronto();mostraScheda(s);if(s==="lezioni"&&typeof disegnaLezioni==="function")disegnaLezioni();if(s==="migliora"&&typeof disegnaMigliora==="function")disegnaMigliora();if(s==="prepost"&&typeof disegnaPrepost==="function")disegnaPrepost();if(s==="guidam"&&typeof disegnaGuidaMenu==="function")disegnaGuidaMenu();if(s==="giochi")disegnaGiochi();if(s==="sessioni")giroSessioni();if(s==="sessgioco"&&typeof disegnaSessGioco==="function")disegnaSessGioco();if(s==="setup"){giroQuaderno();riempiAss();disegnaLmuGomme()}if(s==="brief"){disegnaBrief();disegnaCoach();disegnaObiettivo();disegnaCommunity();sincPiano();disegnaProgramma(true)}if(s==="impostazioni")disegnaNota();if(s==="garage"&&typeof garageEssDisegna==="function")garageEssDisegna();if(s==="community"){disegnaEventi();if(typeof cdDisegna==="function")cdDisegna();disegnaCal()}if(s==="richieste")disegnaRichieste();if(s==="pronto")lmuAggiorna();if(s==="pista")disegnaBox();if(s==="guida")disegnaGuida();if((s==="adesso"||s==="corso"||s==="carriera")&&window.disegnaAdesso)window.disegnaAdesso(true);if(s==="dafare"&&window.disegnaDaFare)window.disegnaDaFare()}
$("aiutoVai").onclick=()=>{try{localStorage.setItem("simapex_aiuto_visto","1")}catch(e){}vai("guida")};
$("giochiLista").onclick=e=>{const b=e.target.closest("button[data-g]");if(!b)return;impostaGioco(b.dataset.g,"mano");disegnaGiochi()};
$("giocoSel").onclick=e=>{const b=e.target.closest("button[data-g]");if(b)impostaGioco(b.dataset.g,"mano")};
$("percorsoLista").onclick=e=>{const b=e.target.closest("button[data-tappa]");if(!b||!GSEL)return;tappaSet(GSEL,+b.dataset.tappa);disegnaPercorso()};
document.querySelectorAll("#barra .tab[data-s]").forEach(b=>b.onclick=()=>vai(b.dataset.s));$("giochiVai").onclick=()=>vai("guida");
$("nav").onclick=e=>{const b=e.target.closest("button[data-s]");if(b)vai(b.dataset.s)};
// Menu a tre lineette: l'elenco completo delle sezioni si apre sotto il tasto (mouse, touch, tastiera, telecomando)
const menuAperto=()=>$("nav").classList.contains("aperto");
const VOCI4={inpista:1,community:1,garage:1};
function menuNome(s){const b=document.querySelector('#nav [data-s="'+s+'"]'),T={giochi:"Scegli il gioco",corso:"Lezioni extra"};$("menuNome").textContent=VOCI4[s]?"":b?b.firstChild.textContent.trim():(T[s]||"")}
/* e02: la voce del menu in basso che resta accesa: le 4 voci per se', Impostazioni nessuna, tutte le altre schermate stanno sotto Sessione (tranne Box = Garage, Gare e calendario = Calendario) */
function voceMenu(s){return s==="garage"||s==="setup"?"garage":s==="community"?"community":s==="inpista"?"inpista":""}
function menuApri(){const n=$("nav"),r=$("top").getBoundingClientRect(),m=$("menuBtn").getBoundingClientRect();n.style.top=Math.round(r.bottom+4)+"px";n.style.maxHeight=Math.max(160,Math.round(innerHeight-r.bottom-12))+"px";n.classList.add("aperto");n.style.left=Math.round(Math.max(6,Math.min(m.left,innerWidth-n.offsetWidth-6)))+"px";$("menuVelo").hidden=false;$("menuBtn").setAttribute("aria-expanded","true");
 const a=n.querySelector("button.act");if(a)a.scrollIntoView({block:"nearest"});if(TEsel===$("menuBtn")&&a)teSegna(a)}
function menuChiudi(){if(!menuAperto())return;$("nav").classList.remove("aperto");$("menuVelo").hidden=true;$("menuBtn").setAttribute("aria-expanded","false");if(TEsel&&TEsel.closest&&TEsel.closest("#nav"))teSegna($("menuBtn"))}
$("menuBtn").onclick=()=>menuAperto()?menuChiudi():menuApri();
$("menuVelo").onclick=menuChiudi;
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&menuAperto()){menuChiudi();$("menuBtn").focus()}});
addEventListener("resize",()=>{if(menuAperto())menuApri()});
$("intero").onclick=()=>{try{if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen()}catch(e){}};
$("chiudi").onclick=async()=>{try{await fetch("/api/chiudi",{method:"POST"})}catch(e){}document.body.innerHTML="<p style='padding:30px'>Programma chiuso. Puoi chiudere questa pagina.</p>"};
try{window.moveTo(0,0);window.resizeTo(screen.availWidth,screen.availHeight)}catch(e){}

/* ---------- GUIDA ---------- */
const NOMI_GOMME=["ant. sx","ant. dx","post. sx","post. dx"];
const FINESTRA_GOMME={"ACC":[70,100],"Le Mans Ultimate":[65,100],"F1 25":[80,110]};
function classeGomma(t){const[a,b]=FINESTRA_GOMME[GSEL||ST.gioco]||[70,100];return t<=1?"":t<a?"freddo":t<=b?"ok":t<=b+10?"caldo":"rovente"}
function costruisciGomme(){$("gomme4").innerHTML=NOMI_GOMME.map((n,i)=>`<div class="gomma" id="gm${i}"><small>${n}</small><b>—</b><div class="p">—</div><small class="fr"></small></div>`).join("")}
let rpmMax={};
function disegnaGuida(u,P){
 u=u||ST;P=P||"";const S=(e,t)=>{if(e.textContent!==String(t))e.textContent=t},T=(i,t)=>{const e=$(P+i);if(e)S(e,t)};if(!u.collegato){return}
 if(!P&&typeof CR!=="undefined")CR.sync();
 const t=u.temp_gomme||[],p=u.pressioni||[],fr=u.temp_freni||[];
 for(let i=0;i<4;i++){const g=$(P+"gm"+i);if(!g)continue;{const c="gomma "+classeGomma(t[i]||0);if(g.className!==c)g.className=c}S(g.querySelector("b"),t[i]?Math.round(t[i])+"°":"—");S(g.querySelector(".p"),p[i]?p[i].toFixed(1)+" psi":"—");S(g.querySelector(".fr"),fr[i]?"freno "+Math.round(fr[i])+"°":"")}
 T("gMarcia",u.marcia==null?"N":u.marcia);T("gVel",Math.round(u.velocita||0));
 const k=u.auto||"";rpmMax[k]=Math.max(rpmMax[k]||7000,u.giri_motore||0);$(P+"gRpm").style.width=Math.min(100,(u.giri_motore||0)/rpmMax[k]*100)+"%";T("gRpmN",(u.giri_motore||0)+" giri");
 $(P+"pFreno").style.height=Math.round((u.freno||0)*100)+"%";$(P+"pGas").style.height=Math.round((u.acceleratore||0)*100)+"%";
 $(P+"pSterzo").style.left=(50+Math.max(-1,Math.min(1,u.sterzo||0))*46)+"%";
 const inPista=u.stato_codice===2&&!u.in_box;
 T("tAttuale",inPista&&u.giro_corrente_ms>0?tempoMs(u.giro_corrente_ms):"—");T("tUltimo",u.ultimo_giro||"—");T("tMigliore",u.miglior_giro||"—");T("tGiro",(u.giri_completati||0)+1);
 const d=$(P+"gDelta");if(u.delta_ms==null){S(d,"—");d.className=""}else{S(d,sec(u.delta_ms,true));const c=u.delta_ms<0?"meglio":u.delta_ms>0?"peggio":"";if(d.className!==c)d.className=c}
 {const UC=u.gioco==="F1 25"?" kg":" L";T("cLitri",u.carburante!=null?u.carburante.toFixed(1)+UC:"—");T("cCons",u.consumo_giro?u.consumo_giro.toFixed(2)+UC:"—")}T("cGiri",u.giri_stimati!=null?u.giri_stimati.toFixed(1):"—");{const en=u.energia_virtuale;$(P+"cEnW").hidden=!(en>0);if(en>0)T("cEn",Math.round(en)+"%")}
 const b=$(P+"gBlocco")||document.createElement("i");if(u.blocco_ruota){b.textContent="BLOCCO "+u.blocco_ruota.replace("_"," ").replace("ant","ANT.").replace("post","POST.").toUpperCase();b.classList.add("on")}else b.classList.remove("on");
 if(!P&&typeof CR!=="undefined")CR.extra(u);
 if(!P)mappaGuida();
}
async function mappaGuida(){const u=ST;if(!u.pista)return;
 if(pistaMappa!==u.pista||(!tracciato&&u.pista&&Date.now()-tMappa>10000)){tMappa=Date.now();pistaMappa=u.pista;tracciato=null;try{tracciato=(await api("/api/pista?nome="+encodeURIComponent(u.pista))).pista}catch(e){}
  const s=$("gMappa");$("gMappaV").style.display=tracciato?"none":"block";
  if(!tracciato){s.innerHTML="";return}
  const rd=rotGet(u.pista);let [X,Z]=ruota(tracciato.x,tracciato.z,rd);tracciato._X=X;tracciato._Z=Z;if(tracciato.box){const q=ruota(tracciato.box.x,tracciato.box.z,rd);tracciato._bx=q[0];tracciato._bz=q[1]}tracciato._b=limiti(X,Z);
  s.innerHTML=`<polygon points="${punti(X,Z,tracciato._b)}" fill="none" stroke="#eef1f6" stroke-width="5" stroke-linejoin="round"/>${tracciato.box?`<polyline points="${punti(tracciato._bx,tracciato._bz,tracciato._b)}" fill="none" stroke="#4aa3ff" stroke-width="3" stroke-dasharray="6 5" stroke-linecap="round"/>`:""}${ConfrontoSX.numeriCurve(tracciato.curve,X.length,i=>xy(X[i],Z[i],tracciato._b),13,tracciato.curve_et)}<circle id="gAuto" r="9" fill="#ff5a1f" stroke="#fff" stroke-width="3"/>`}
 if(tracciato&&u.pos_norm!=null){const i=Math.min(tracciato.x.length-1,Math.max(0,Math.floor(u.pos_norm*tracciato.x.length)));const q=xy(tracciato._X[i],tracciato._Z[i],tracciato._b);const c=$("gAuto");if(c){c.setAttribute("cx",q[0]);c.setAttribute("cy",q[1])}}}
/* q10: la rotazione di ogni pista è la stessa su PC e telefono (telefono/confronto.js la salva, confronto-pc.js la manda al programma) */
function rotGet(p){return ConfrontoSX.rotGet(p)}
function rotSet(p,d){ConfrontoSX.rotSet(p,d)}
function ruota(X,Z,d){if(!d)return[X,Z];const r=d*Math.PI/180,c=Math.cos(r),sn=Math.sin(r);return[X.map((x,i)=>x*c-Z[i]*sn),X.map((x,i)=>x*sn+Z[i]*c)]}
function limiti(X,Z){const mx=Math.min(...X),Mx=Math.max(...X),mz=Math.min(...Z),Mz=Math.max(...Z),W=Math.max(Mx-mx,Mz-mz)||1;return{mx,Mz,W,ox:(W-(Mx-mx))/2,oz:(W-(Mz-mz))/2}}
function xy(x,z,b){return[((x-b.mx+b.ox)/b.W*270+15),((b.Mz-z+b.oz)/b.W*270+15)]}
function punti(X,Z,b){return X.map((x,i)=>xy(x,Z[i],b).map(v=>v.toFixed(1)).join(",")).join(" ")}

/* ---------- stato generale ---------- */
let ULTIMO_APERTO="";
/* quando si apre un gioco, la carriera mostrata diventa quella del gioco (poi si cambia col selettore) */
function seguiGiocoAperto(){const a=ST.collegato?ST.gioco:(ST.gioco_aperto||"");
 if(!a){ULTIMO_APERTO="";return}
 if(a===ULTIMO_APERTO)return;ULTIMO_APERTO=a;
 if(GIOCHI3.includes(a)&&GSEL!==a)impostaGioco(a,"auto")}
async function giro(){try{ST=await api("/api/stato");seguiGiocoAperto();if(GSEL&&ST.collegato&&ST.gioco!==GSEL){ST.altro_gioco=ST.gioco;ST.collegato=false;ST.gioco=GSEL}FUN=ST.funzioni||FUN;try{monitorFreno()}catch(e){}
 const a=$("acc");{const C={"Le Mans Ultimate":"LMU"},g=x=>C[x]||x;a.textContent=ST.collegato?g(ST.gioco||"ACC")+" · in diretta":ST.altro_gioco?g(ST.altro_gioco)+" attivo, hai scelto "+g(GSEL):ST.gioco_aperto&&(!GSEL||ST.gioco_aperto===GSEL)?g(ST.gioco_aperto)+" · aperto, entra in pista":"non in gioco";a.title=ST.collegato?"Il gioco manda i dati: tutto in diretta":"Il gioco non sta mandando dati"}a.className="pill"+(ST.collegato||ST.gioco_aperto?" on":"");{const tp=$("teleP");if(tp)tp.hidden=!ST.tele_acceso}$("ver").textContent="v"+ST.versione;{const F=F1G(),n=$("f1Nota");if(n)n.hidden=!F;["assFile","assBase","assVai","assPress","accNota"].forEach(i=>{const e=$(i);if(e)e.style.display=ACCG()?"":"none"})}
 if(schermo==="guida")disegnaGuida();try{spotter();radioPtt()}catch(e){}}catch(e){}}
let sigSetup=null;
async function giroSetup(){try{SETUP=await api("/api/setup?g="+encodeURIComponent(GSEL||""));riempiAss();listaSetup();if(ST.invio_configurato){const sg=(SETUP.file||[]).map(f=>f.auto+f.pista+f.nome+f.modificato).join("|");if(sigSetup===null||sg!==sigSetup)autoInvia();sigSetup=sg}}catch(e){}}

/* ---------- SESSIONI ---------- */
async function giroSessioni(){try{let l=(await api("/api/sessioni?g="+encodeURIComponent(GSEL||""))).sessioni||[];if(!l.length){$("sesLista").innerHTML=`<p class="mu">Nessuna sessione di ${esc(GSEL||"questo gioco")} ancora: dopo qualche giro compare qui.</p>`;$("rep").innerHTML="";return}
 $("sesLista").innerHTML=l.map(x=>`<div class="sess ${x.id===sesAperta?"act":""}" data-s="${x.id}"><b>${esc(bello(x.pista))}</b> · ${x.miglior_giro}${lvPill(x.livello)}${x.tipo?` <span class="pill">${esc(x.tipo)}</span>`:""}<small>${esc(bello(x.auto))}</small><small>${dt(x.data)} · ${x.giri} giri${x.blocchi?" · "+x.blocchi+" blocchi":""}</small></div>`).join("");
 if(sesAperta===null||sesAperta===l[0].id)apriSessione(sesAperta===null?l[0].id:sesAperta,true)}catch(e){}}
$("sesLista").onclick=e=>{const t=e.target.closest(".sess");if(t){apriSessione(parseInt(t.dataset.s));giroSessioni()}};
let CMP={a:"",b:""},FORZA=false;
async function apriSessione(id,silenzioso){sesAperta=id;let j;try{j=(await api("/api/sessione?id="+id+(CMP.a&&CMP.b?"&a="+encodeURIComponent(CMP.a)+"&b="+encodeURIComponent(CMP.b):""))).sessione}catch(e){return}
 if(!j){$("rep").innerHTML="";return}ultimaSes=j;disegnaReport(j);
 let t=null;try{t=(await api("/api/pista?nome="+encodeURIComponent(j.pista))).pista}catch(e){}j._t=t;disegnaReport(j);FORZA=false}
function coloreSeg(ms){return ms<=-20?"#2ecc71":ms>=20?"#ff4d4d":"#eef1f6"}
function disegnaReport(j){
 const c=j.confronto,rif=c&&c.rif&&(c.rif.scelto||c.rif[rifSel]||c.rif.precedente||c.rif.record),rifNome=c&&c.rif&&c.rif.scelto?"scelto":(c&&c.rif&&c.rif[rifSel]?rifSel:(c&&c.rif&&c.rif.precedente?"precedente":"record"));
 let h=`<div class="w intest" data-f="dettaglio" data-t="Report della sessione"><h2>${esc(bello(j.pista))} · ${esc(bello(j.auto))}</h2><span class="mu">${dt(j.data)}</span>${j.tipo?`<span class="pill on">${esc(j.tipo)}</span>`:""}<span>Miglior giro <b class="big">${esc(j.miglior_giro)}</b>${lvPill(j.livello)}</span><span class="mu">${j.giri} giri · costanza ${(j.costanza_ms/1000).toFixed(1)} s${j.blocchi_totali?" · "+j.blocchi_totali+" blocchi":""}</span></div>`;
 // mappa
 h+=`<div class="w mappa" data-f="confronto" data-t="Mappa e confronto"><div class="row"><b>Dove sei migliorato e peggiorato</b><span class="sw">${c&&c.rif&&c.rif.precedente?`<button data-r="precedente" class="${rifNome==="precedente"?"act":""}">Sessione precedente</button>`:""}${c&&c.rif&&c.rif.record?`<button data-r="record" class="${rifNome==="record"?"act":""}">Tuo record</button>`:""}</span></div>${(()=>{const D=(j.dettaglio_giri||[]).filter(x=>x.k);if(!D.length)return"";const mig=D.reduce((m,x)=>x.k&&(!m||x.k<m.k)?x:m,null),best=D.slice().sort((x,y)=>String(x.tempo).localeCompare(String(y.tempo)))[0],ka=CMP.a||best.k;
  const R=j.riferimenti||[],O=j.giri_confronto||[],kb=CMP.b||(R[0]?R[0].k:"");
  const opt=(k,t)=>`<option value="${esc(k)}"${k===kb?" selected":""}>${esc(t)}</option>`;
  return `<div class="cmpbox"><div><small class="mu">1) Scegli il tuo giro di questa sessione</small><table class="cmpt">${D.map(x=>`<tr><td><input type="radio" name="cmpA" value="${esc(x.k)}"${x.k===ka?" checked":""}></td><td>Giro ${x.giro}</td><td><b>${esc(x.tempo)}</b>${x.k===best.k?` <span title="Il tuo giro migliore">${CRONO}</span>`:""}</td><td class="mu">${x.pulito?"":"lento o sporco"}</td></tr>`).join("")}</table></div>
  <div><small class="mu">2) Confrontalo con</small><select id="cmpB"><optgroup label="Giri di riferimento">${R.map(r=>opt(r.k,r.nome+" · "+tempoMs(r.tempo_ms))).join("")}</optgroup><optgroup label="Altri tuoi giri su questa pista">${O.map(x=>opt(x.k,"Giro "+tempoMs(x.tempo_ms)+" · "+new Date(x.ts*1000).toLocaleString("it-IT",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"})+(x.record?" · il tuo migliore":""))).join("")}</optgroup></select>
  <div class="row"><small class="mu">Il confronto parte da solo quando scegli i giri.</small>${CMP.a?`<button data-cmp="auto">Confronti automatici</button>`:""}</div></div></div>`})()}`;
 if(j._t){const [X,Z]=ruota(j._t.x,j._t.z,rotGet(j.pista)),b=limiti(X,Z),n=X.length;let sv="";
  if(rif){const per=n/rif.segmenti.length;rif.segmenti.forEach((ms,s)=>{const a=Math.floor(s*per),e=Math.min(n,Math.floor((s+1)*per)+1);const pts=[];for(let i=a;i<=e;i++)pts.push(xy(X[i%n],Z[i%n],b).map(v=>v.toFixed(1)).join(","));sv+=`<polyline points="${pts.join(" ")}" fill="none" stroke="${coloreSeg(ms)}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`});
   [].concat(rif.guadagni,rif.perdite).forEach(s=>{const i=Math.floor((s+0.5)*n/rif.segmenti.length)%n,q=xy(X[i],Z[i],b);sv+=`<circle cx="${q[0]}" cy="${q[1]}" r="11" fill="#0b0e13" stroke="${coloreSeg(rif.segmenti[s])}" stroke-width="2"/><text x="${q[0]}" y="${q[1]+4}" text-anchor="middle" font-size="11" fill="#fff">${s+1}</text>`})}
  else sv=`<polygon points="${punti(X,Z,b)}" fill="none" stroke="#eef1f6" stroke-width="6" stroke-linejoin="round"/>`;
  sv+=ConfrontoSX.numeriCurve(j._t.curve,n,i=>xy(X[i],Z[i],b),12,j._t.curve_et);
  (j.blocchi_pos||[]).forEach(k=>{const i=Math.min(n-1,Math.floor(k.pos*n)),q=xy(X[i],Z[i],b);sv+=`<circle cx="${q[0]}" cy="${q[1]}" r="6" fill="#ffc233" stroke="#000" stroke-width="1.5"/>`});
  h+=`<svg viewBox="0 0 300 300">${sv}</svg><div class="leg"><span><i style="background:#2ecc71"></i>più veloce</span><span><i style="background:#ff4d4d"></i>più lento</span><span><i style="background:#ffc233"></i>blocco in frenata</span></div><div class="row"><button data-rot="-90">↺ 90°</button><button data-rot="90">↻ 90°</button><button data-rot="0">Originale</button><label class="mu">Libera <input type="range" min="0" max="359" value="${rotGet(j.pista)}" data-rotlib="1" aria-label="Rotazione libera, in gradi"></label></div>`}
 else h+=`<p class="mu">Il disegno della pista compare dopo un giro completo guidato su questa pista.</p>`;
 h+="</div>";
 // frasi
 h+=`<div class="w" data-f="confronto" data-t="Cosa è cambiato"><b>Cosa è cambiato</b>`;
 if(rif){const tot=c.mio.tempo_ms-rif.tempo_ms;h+=`<p>${rifNome==="scelto"?"Il giro A":"Il tuo miglior giro di questa sessione"} è <b class="${tot<0?"mig":"peg"}">${sec(tot,true)} s</b> rispetto ${rifNome==="precedente"?"alla sessione precedente":rifNome==="scelto"?"all'altro giro scelto":"al tuo record"} (${tempoMs(rif.tempo_ms)}).</p>`;
  const riga=(s)=>`<li>Microsettore ${s+1} (dal ${Math.round(s*100/rif.segmenti.length)}% al ${Math.round((s+1)*100/rif.segmenti.length)}% del giro): <b class="${rif.segmenti[s]<0?"mig":"peg"}">${sec(rif.segmenti[s],true)} s</b></li>`;
  h+=rif.guadagni.length?`<p class="mig">Dove sei migliorato</p><ul>${rif.guadagni.map(riga).join("")}</ul>`:`<p class="mu">Nessun tratto in cui sei migliorato in modo netto.</p>`;
  h+=rif.perdite.length?`<p class="peg">Dove sei peggiorato</p><ul>${rif.perdite.map(riga).join("")}</ul>`:`<p class="mu">Nessun tratto in cui sei peggiorato in modo netto.</p>`}
 else h+=`<p class="mu">Per il confronto servono giri registrati su questa pista in almeno due sessioni.</p>`;
 h+=`<ul>${j.note.map(n=>"<li>"+esc(n)+"</li>").join("")}</ul></div>`;
 // grafico
 if(c){const v=c.mio.v,m=Math.max(...v,...(rif?rif.v:[]),1);const lin=(a,col)=>`<polyline fill="none" vector-effect="non-scaling-stroke" stroke="${col}" stroke-width="2" points="${a.map((y,i)=>(i/(a.length-1)*600).toFixed(1)+","+(110-y/m*100).toFixed(1)).join(" ")}"/>`;
  let g=`<svg viewBox="0 0 600 120" preserveAspectRatio="none" style="width:100%;height:9em">${rif?lin(rif.v,"#8f9aae"):""}${lin(v,"#ff5a1f")}</svg>`;
  if(rif){const d=rif.delta,dm=Math.max(...d.map(Math.abs),100);g+=`<svg viewBox="0 0 600 80" preserveAspectRatio="none" style="width:100%;height:6em"><line x1="0" x2="600" y1="40" y2="40" stroke="#444" vector-effect="non-scaling-stroke"/><polyline fill="none" vector-effect="non-scaling-stroke" stroke="#ffc233" stroke-width="2" points="${d.map((y,i)=>(i/(d.length-1)*600).toFixed(1)+","+(40+y/dm*36).toFixed(1)).join(" ")}"/></svg><div class="leg"><span>Sopra: velocità lungo il giro (arancione = tu, grigio = riferimento)</span><span>Sotto: tempo perso (giù = più veloce)</span></div>`}
  if(rif&&rif.f){const l2=(a,col)=>`<polyline fill="none" vector-effect="non-scaling-stroke" stroke="${col}" stroke-width="2" points="${a.map((y,i)=>(i/(a.length-1)*600).toFixed(1)+","+(66-Math.min(1,y)*60).toFixed(1)).join(" ")}"/>`;
   const gr=(t,A,B)=>`<div class="mu" style="margin-top:.5em">${t}</div><svg viewBox="0 0 600 70" preserveAspectRatio="none" style="width:100%;height:5em">${l2(B,"#8f9aae")}${l2(A,"#ff5a1f")}</svg>`;
   g+=gr("Freno (arancione = il tuo giro, grigio = l'altro)",c.mio.f,rif.f)+gr("Gas",c.mio.g,rif.g)}
  h+=`<div class="w tab" data-f="confronto" data-t="Velocità lungo il giro"><b>Telemetria del confronto</b>${g}</div>`}
 // tabella
 h+=`<div class="w tab" data-f="dettaglio" data-t="Tabella dei giri"><b>Giri</b><table><tr><th>Giro</th><th>Tempo</th><th>Carburante</th><th></th></tr>${j.dettaglio_giri.map(x=>`<tr><td>${x.giro}</td><td>${x.tempo}</td><td>${x.carburante==null?"—":x.carburante}</td><td>${x.sporco?`<span class="sgsp" title="Giro sporco: il gioco l’ha annullato (limiti pista o altro). Non conta per i record.">sporco</span> `:x.lento?`<span class="sgln" title="Giro lento: oltre il 7% dal migliore della sessione.">lento</span> `:x.pulito?"":"lento o sporco "}${x.blocchi?"🔒 "+x.blocchi+" blocchi":""}</td></tr>`).join("")}</table>`;
 if(j.carburante_inizio!=null)h+=`<p class="mu">Carburante: da ${j.carburante_inizio} a ${j.carburante_fine} L.</p>`;
 if(j.gomme&&j.gomme.temperatura_media_C){const t=j.gomme.temperatura_media_C,p=j.gomme.pressione_media_psi;h+=`<p class="mu">Gomme (media): `+Object.keys(t).map(k=>`${bello(k)} ${t[k]}° / ${p[k]} psi`).join(" · ")+`</p>`}
 h+="</div>";
 {const fz=FORZA;const fa=document.activeElement;if(!fz&&fa&&$("rep").contains(fa)&&/^(SELECT|INPUT)$/.test(fa.tagName))return;if(!fz&&$("rep").dataset.h===h)return;$("rep").dataset.h=h}$("rep").innerHTML=h;
}
$("rep").onchange=e=>{const t=e.target;if(t&&(t.name==="cmpA"||t.id==="cmpB")){const r=document.querySelector("input[name=cmpA]:checked"),b=$("cmpB");if(r&&b&&b.value){CMP={a:r.value,b:b.value};FORZA=true;apriSessione(sesAperta)}}};
$("rep").onclick=e=>{const ro=e.target.closest("button[data-rot]");if(ro){const v=+ro.dataset.rot;rotSet(sesAperta&&ultimaSes?ultimaSes.pista:"",v===0?0:rotGet(ultimaSes.pista)+v);tracciato=null;pistaMappa=null;apriSessione(sesAperta);return}const c=e.target.closest("button[data-cmp]");if(c){if(c.dataset.cmp==="vai"){const r=document.querySelector("input[name=cmpA]:checked");if(!r)return;CMP={a:r.value,b:$("cmpB").value}}else CMP={a:"",b:""};apriSessione(sesAperta);return}
 const b=e.target.closest("button[data-r]");if(b&&ultimaSes){rifSel=b.dataset.r;if(CMP.a){CMP={a:"",b:""};apriSessione(sesAperta)}else disegnaReport(ultimaSes)}};

/* ---------- SETUP ---------- */
function listaSetup(){const f=(SETUP.file||[]);$("setupLista").innerHTML=f.length?"<table>"+f.map(x=>`<tr><td>${esc(bello(x.auto))}</td><td>${esc(bello(x.pista))}</td><td>${esc(x.nome)}</td><td class="${x.valido?"mig":"peg"}">${x.valido?"letto":"non letto"}</td></tr>`).join("")+"</table>":"Apri ACC e salva un setup."}
function riempiAss(){const s=$("assFile");const f=(SETUP.file||[]).filter(x=>x.valido);const sig=f.map(x=>x.auto+x.pista+x.nome).join("|");if(s.dataset.sig===sig)return;s.dataset.sig=sig;const cur=s.value;s.innerHTML=f.length?f.map(x=>`<option value="${esc(x.auto)}/${esc(x.pista)}/${esc(x.nome)}">${esc(bello(x.auto))} · ${esc(bello(x.pista))} · ${esc(x.nome)}</option>`).join(""):'<option value="">Nessun setup trovato: salvane uno in ACC</option>';if(cur)s.value=cur}
async function assChiedi(modo){const file=$("assFile").value;if(!file){$("assMsg").textContent="Salva prima un setup in ACC.";return}
 ricordaSens(modo);$("assMsg").textContent=modo==="pressioni"?"Controllo le pressioni a caldo dei tuoi ultimi giri...":"Claude sta lavorando (anche un minuto per il setup base)...";$("assRis").innerHTML="";let j;try{j=await api("/api/assistente/proponi",{file:file,sensazioni:$("assSens").value,modo:modo})}catch(e){$("assMsg").textContent="Il programma non risponde.";return}
 if(!j.ok){$("assMsg").textContent="Non riuscito: "+j.errore;return}
 $("assMsg").textContent="";assId=j.id||null;if(j.modifiche&&j.modifiche.length)$("assSens").value="";
 let h=`<div class="card"><b>${esc(j.problema||"Proposta")}</b><p class="mu">${esc(j.spiegazione||"")}</p>`;
 if(j.modifiche.length){h+="<table>"+j.modifiche.map(m=>`<tr><td>${esc(m.nome)}</td><td>${m.click>0?"+":""}${m.click} click</td><td>${esc(m.motivo)}</td></tr>`).join("")+"</table>";
  h+=`<p><b>Setup creato:</b> ${esc(j.nuovo_file)}<br>In ACC apri la lista dei setup, scegli questo nome e caricalo.</p><p class="mu">${esc(j.cosa_aspettarsi||"")}</p><p class="mu">Dopo almeno 4 giri puliti con questo setup il programma dice da solo se è andato meglio, uguale o peggio.</p>`}
 else h+=`<p>Nessuna modifica proposta.</p><p class="mu">${esc(j.cosa_aspettarsi||"")}</p>`;
 if((j.suggerimenti_pilota||[]).length)h+="<p><b>Da cambiare tu (ABS, controllo trazione, mappa motore):</b></p><ul>"+j.suggerimenti_pilota.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>";
 $("assRis").innerHTML=h+"</div>";giroQuaderno()}
$("assPress").onclick=()=>assChiedi("pressioni");$("assBase").onclick=()=>assChiedi("base");$("assVai").onclick=()=>assChiedi("migliora");
async function giroQuaderno(){try{const j=await api("/api/assistente");const q=(j.quaderno||[]).slice().reverse();
 $("assStile").textContent=j.giri_registrati?"Giri registrati per imparare il tuo stile: "+j.giri_registrati+(j.stile?" (profilo pronto)":" (ne servono almeno 3 puliti)"):"Guida con Simapex aperto: registra in silenzio il tuo stile di guida, giro per giro.";
 if(!q.length){$("quad").textContent="Ancora nessun setup creato.";return}
 $("quad").innerHTML="<table>"+q.map((x,i)=>`<tr><td>${esc(x.nuovo||"")}<small class="mu"><br>${esc(x.problema||"")}</small></td><td><b class="${x.esito==="meglio"?"mig":x.esito==="peggio"?"peg":""}">${esc(x.esito?x.esito.toUpperCase():"in attesa dei giri")}</b>${x.esito_motivo?`<small class="mu"><br>${esc(x.esito_motivo)}</small>`:""}${i===0&&x.esito&&x.esito_auto?`<br><small class="mu">Non sei d'accordo?</small> <button data-e="meglio" data-id="${x.id}">Meglio</button><button data-e="uguale" data-id="${x.id}">Uguale</button><button data-e="peggio" data-id="${x.id}">Peggio</button>`:""}</td></tr>`).join("")+"</table>"}catch(e){}}
$("quad").onclick=async e=>{const b=e.target.closest("button[data-e]");if(!b)return;await api("/api/assistente/esito",{id:parseInt(b.dataset.id),esito:b.dataset.e});giroQuaderno()};
async function micControllo(){try{const s=await navigator.mediaDevices.getUserMedia({audio:true});s.getTracks().forEach(t=>t.stop());return null}catch(e){const n=e&&e.name;
 if(n==="NotFoundError"||n==="OverconstrainedError")return"Windows non vede nessun microfono: controlla in Impostazioni → Sistema → Audio → Ingresso che le cuffie siano scelte come microfono.";
 if(n==="NotReadableError")return"Il microfono è occupato da un altro programma (Discord, il gioco, ecc.). Chiudi quello o scegli un altro ingresso.";
 if(n==="NotAllowedError"||n==="SecurityError")return"Il browser blocca il microfono (errore: "+n+"). Se Windows è già a posto, chiudi Simapex e riaprilo dopo l'aggiornamento: ora usa un profilo suo.";
 return"Errore del microfono: "+(n||e)}}
(function(){const R=window.SpeechRecognition||window.webkitSpeechRecognition;const M=t=>{$("assMsg").textContent=t};
 if(!R){$("assMic").onclick=()=>M("Questo browser non ha il riconoscimento vocale. Clicca nella casella e premi Windows + H per dettare.");return}
 let rec=null,on=false;
 $("assMic").onclick=async()=>{if(on){rec&&rec.stop();return}
  const er=await micControllo();if(er){M(er);return}
  try{rec=new R();rec.lang="it-IT";rec.continuous=true;rec.interimResults=false;
  rec.onstart=()=>{M("Sto ascoltando... parla pure.")};
  rec.onresult=ev=>{let t="";for(let i=ev.resultIndex;i<ev.results.length;i++)t+=ev.results[i][0].transcript+" ";$("assSens").value=($("assSens").value+" "+t).trim()};
  rec.onerror=ev=>{const e=ev.error;M(e==="not-allowed"||e==="service-not-allowed"?"Il microfono non parte (codice: "+e+"). In Windows apri Impostazioni → Privacy e sicurezza → Microfono e consenti anche le app desktop; poi Parlato → Riconoscimento vocale online: attivo. Intanto puoi dettare con Windows + H nella casella.":e==="audio-capture"?"Non trovo nessun microfono collegato.":e==="network"?"Il riconoscimento vocale non riesce a collegarsi a internet. Intanto puoi dettare con Windows + H nella casella.":e==="no-speech"?"Non ho sentito niente: riprova e parla più vicino al microfono.":"Microfono: errore "+e+". Puoi dettare con Windows + H nella casella.")};
  rec.onend=()=>{on=false;$("assMic").textContent="🎤 Parla"};rec.start();on=true;$("assMic").textContent="⏹ Stop"}catch(x){on=false;M("Microfono: "+x.message+". Puoi dettare con Windows + H nella casella.")}}})();

/* ---------- PERCORSO ---------- */
const AUTO={acc:()=>!!ST.collegato&&ST.stato_codice===2,gomme:()=>(ST.temp_gomme||[]).some(x=>x>0),giri:()=>(ST.giri_completati||0)>=3,delta:()=>ST.delta_ms!=null,carburante:()=>!!ST.consumo_giro,mappa:()=>!!tracciato,sessioni:()=>!!ultimaSes,apre:()=>!!ST.versione,
 ing_spotter:()=>(ST.vicini||[]).length>0,lmu_collega:()=>ST.gioco==="Le Mans Ultimate"&&!!ST.collegato,lmu_tempi:()=>ST.gioco==="Le Mans Ultimate"&&(ST.giri_completati||0)>=3,lmu_mappa:()=>ST.gioco==="Le Mans Ultimate"&&!!tracciato,f1_distacchi:()=>ST.gioco==="F1 25"&&ST.distacco_davanti_ms!=null,f1_udp:()=>ST.gioco==="F1 25"&&!!ST.collegato,f1_giri:()=>ST.gioco==="F1 25"&&(ST.giri_completati||0)>=3,f1_mappa:()=>ST.gioco==="F1 25"&&!!tracciato,f1_carb:()=>ST.gioco==="F1 25"&&!!ST.consumo_giro,f1_usura:()=>ST.gioco==="F1 25"&&!!ST.usura_gomme,f1_delta:()=>ST.gioco==="F1 25"&&ST.delta_ms!=null,ing_voce:()=>ING.voce,ing_giro:()=>ING.msgs.some(m=>/^Giro \d/.test(m.testo)),ing_blocco:()=>ING.msgs.some(m=>/Bloccaggio/.test(m.testo)),box:()=>BOXL.length>1};
function statoAuto(){const o={};for(const k in AUTO){try{o[k]=!!AUTO[k]()}catch(e){o[k]=false}}return o}
/* ---------- MONITOR FRENATE: avvisa se per diverse curve di fila freni meno del solito ---------- */
let MF={chiave:"",ev:[],dentro:false,pk:0,v0:0,bin:0};
function monitorFreno(){const u=ST;if(!u.collegato||u.stato_codice!==2||u.in_box||u.pos_norm==null)return;
 const k=(u.auto||"")+"|"+(u.pista||"")+"|"+u.sessione;if(MF.chiave!==k){MF={chiave:k,ev:[],dentro:false,pk:0,v0:0,bin:0}}
 const f=u.freno||0;
 if(!MF.dentro){if(f>0.25){MF.dentro=true;MF.pk=f;MF.v0=u.velocita||0;MF.bin=Math.floor(u.pos_norm*30)}}
 else{MF.pk=Math.max(MF.pk,f);if(f<0.08){MF.dentro=false;if(MF.v0>=110&&MF.pk>=0.3){
  const prima=MF.ev.filter(e=>Math.abs(e.b-MF.bin)<=1||Math.abs(e.b-MF.bin)>=29).map(e=>e.p).sort((a,b)=>a-b);
  MF.ev.push({b:MF.bin,p:MF.pk,r:prima.length>=3?prima[Math.floor(prima.length/2)]:null});if(MF.ev.length>400)MF.ev.shift();
  const ult=MF.ev.slice(-5);
  if((u.giri_completati||0)>=2&&ult.length===5&&ult.every(e=>e.r!=null&&e.r>=0.6&&e.p<e.r*0.85))0}}}}
/* ---------- INGEGNERE DI PISTA E ASSISTENTE AI BOX ---------- */
let SPOT={on:true,inv:false,prev:""};
try{SPOT.on=localStorage.getItem("simapex_spotter")!=="0";SPOT.inv=localStorage.getItem("simapex_spotter_inv")==="1"}catch(e){}
const TIPI_S={0:"prove libere",1:"qualifica",2:"gara",3:"giro lanciato"};
const RUOTE_IT={ant_sx:"anteriore sinistra",ant_dx:"anteriore destra",post_sx:"posteriore sinistra",post_dx:"posteriore destra"};
let ING={consigli:[],voce:false,msgs:[],ult:{},vv:{},prev:{},blocchi:0,sess:null,usura:[],coda:[],tempi:[],giriDaBox:0},BOXL=[];
try{if(!localStorage.getItem("simapex_voce_070")){localStorage.setItem("simapex_voce_070","1");localStorage.setItem("simapex_voce","1")}ING.voce=localStorage.getItem("simapex_voce")!=="0";$("ingVoce").checked=ING.voce}catch(e){}
/* Consigli di guida in tempo reale (0.83.0): una frase breve dopo il giro, legata all'esercizio scelto in Allenamento. Spenti con «consigli spenti», il tasto del volante o il bottone in Allenamento */
const consigliOn=()=>{try{return localStorage.getItem("simapex_tips")!=="0"}catch(e){return true}};
function consigliImposta(on){try{localStorage.setItem("simapex_tips",on?"1":"0")}catch(e){}if($("allenaCorpo")&&schermo==="allena")disegnaAllena()}
const F1G=()=>(GSEL||ST.gioco)==="F1 25";
const media=a=>a&&a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
/* si parla solo ai box, quasi da fermi, o in rettilineo da almeno 1 secondo e lontano dalla prossima staccata */
let drittoDa=0;
function dritto(){const u=ST;if(u.in_box||(u.velocita||0)<25)return true;
 if((u.freno||0)>=0.1||Math.abs(u.sterzo||0)>=0.12){drittoDa=0;return false}
 const s=u.staccate;if(s&&u.pos_norm!=null){const v=(u.velocita||0)/3.6;if(s.pos.some(p=>((p-u.pos_norm+1)%1)*s.lung<v*4))return false}
 if(!drittoDa)drittoDa=Date.now();return true}
function sicuro(){const u=ST;return dritto()&&(u.in_box||(u.velocita||0)<25||Date.now()-drittoDa>=1000)}
let AC=null;function volIng(){let v=1;try{const x=parseFloat(localStorage.getItem("simapex_vol"));if(x>=0&&x<=1)v=x}catch(e){}return v}
function bip(f,ms,gv){try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==="suspended")AC.resume();const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=f;g.gain.value=Math.min(1,(gv||0.08)*(arguments.length>2&&gv>0.1?volIng()*3.3:1));o.connect(g);g.connect(AC.destination);o.start();o.stop(AC.currentTime+ms/1000)}catch(e){}}
ING.freq="minima";try{ING.freq=localStorage.getItem("simapex_freq2")||"minima"}catch(e){}
function vociIt(){try{return speechSynthesis.getVoices().filter(x=>x.lang&&x.lang.toLowerCase().replace("_","-").startsWith("it"))}catch(e){return[]}}
function voceIng(){const L=vociIt();let n="";try{n=localStorage.getItem("simapex_voce_nome")||""}catch(e){}
 const sc=x=>(/natural/i.test(x.name)?4:0)+(/online/i.test(x.name)?2:0)+(x.localService?0:1)+(/diego|giuseppe|cosimo|luca|paolo|male|uomo/i.test(x.name)?8:0)-(/elsa|isabella|lucia|female|donna/i.test(x.name)?8:0);
 return L.find(x=>x.name===n)||L.slice().sort((a,b)=>sc(b)-sc(a))[0]||null}
function riempiVoci(){const e=$("ingVoceSel");if(!e)return;const L=vociIt(),v=voceIng();e.innerHTML=L.length?L.map(x=>`<option value="${esc(x.name)}"${v&&x.name===v.name?" selected":""}>${esc(x.name.replace(/^Microsoft /,""))}</option>`).join(""):"<option>Nessuna voce italiana trovata</option>"}
try{speechSynthesis.onvoiceschanged=riempiVoci}catch(e){}
function emetti(testo,grave){emetti.ultimo=Date.now();api("/api/radio-detto",{testo}).catch(()=>{});if(ING.voce){bip(880,90,0.3);setTimeout(()=>bip(1320,110,0.3),110)}try{const r=$("radioTxt");r.textContent=testo.replace(/^\s+/,"");r.hidden=guidando();clearTimeout(emetti.t);emetti.t=setTimeout(()=>{r.hidden=true},Math.min(12000,3500+testo.length*70))}catch(e){}ING.msgs.unshift({t:new Date(),testo});if(ING.msgs.length>30)ING.msgs.length=30;
 if(ING.voce&&potOn()){parlaPot(testo,grave,()=>parlaNormale(testo,grave));if(schermo==="pista")disegnaBox();return}
 if(ING.voce)parlaNormale(testo,grave);
 if(schermo==="pista")disegnaBox()}
function potOn(){try{return localStorage.getItem("simapex_pot")!=="0"}catch(e){return true}}
function parlaPot(testo,grave,fallback){try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==="suspended")AC.resume();
 fetch("/api/voce?t="+encodeURIComponent(testo)).then(r=>{if(!r.ok)throw 0;return r.arrayBuffer()}).then(b=>new Promise((ok,ko)=>AC.decodeAudioData(b,ok,ko))).then(buf=>{
  if(grave)zittisci();
  suonaPot(buf)}).catch(fallback)}catch(e){fallback()}}
function zittisci(){try{(parlaPot.lista||[]).forEach(s=>{try{s.stop()}catch(e){}})}catch(e){}parlaPot.lista=[];parlaPot.src=null;parlaPot.fine=0;try{speechSynthesis.cancel()}catch(e){}}
function suonaPot(buf){
  const src=AC.createBufferSource();src.buffer=buf;const g=AC.createGain();g.gain.value=Math.max(1,volIng()*16);
  const c=AC.createDynamicsCompressor();c.threshold.value=-24;c.knee.value=0;c.ratio.value=20;c.attack.value=0.002;c.release.value=0.1;
  const m=AC.createGain();m.gain.value=4;
  const w=AC.createWaveShaper(),cv=new Float32Array(2048);for(let i=0;i<2048;i++){const x=i/1024-1;cv[i]=Math.tanh(x*2.5)/Math.tanh(2.5)}w.curve=cv;w.oversample="2x";
  const o=AC.createGain();o.gain.value=0.97;src.connect(g);g.connect(c);c.connect(m);m.connect(w);w.connect(o);o.connect(AC.destination);
  const t0=Math.max(AC.currentTime+0.02,parlaPot.fine||0);src.start(t0);parlaPot.fine=t0+buf.duration+0.15;parlaPot.src=src;(parlaPot.lista=(parlaPot.lista||[]).slice(-6)).push(src)}
function parlaNormale(testo,grave){if(window.speechSynthesis){try{const u=new SpeechSynthesisUtterance(testo);u.lang="it-IT";const v=voceIng();if(v)u.voice=v;u.rate=0.97;u.volume=volIng();u.pitch=0.92;if(grave)speechSynthesis.cancel();speechSynthesis.speak(u)}catch(e){}}}
/* Ingegnere: al massimo un messaggio ogni 30 secondi, mai in curva o in staccata.
   Fanno eccezione lo spotter (macchina di fianco) e le risposte a una tua domanda. */
const PAUSA_RADIO=30000;
/* r01 (21/12): la finestra NON decide più quando parlare. parla() propone l'avviso alla regia del programma (/api/radio-evento: priorità, livello Muto/Essenziale/Coach,
   un solo avviso per giro, mai in frenata o curva, mai ripetuto) e regiaDice() pronuncia solo quello che la regia manda (campo radio_regia di /api/stato).
   Le risposte alle domande del pilota (nessuna chiave) non passano dalla regia e dal limite per giro. «cool» qui è solo un freno al numero di richieste. */
function koBenzina(){try{const c=margineCarb();return c.m==null?true:c.m<0}catch(e){return true}}
function proponiRegia(chiave,testo,grave){const c=String(chiave);let p=6,ko=false,subito=false,richiesto=false,nuovo=false;
 if(/^spot/.test(c)){p=1;subito=true;nuovo=true}
 else if(/^(bg|bb|sc)$/.test(c)){p=1;nuovo=true}
 else if(c==="promessa"){p=2;richiesto=true}
 else if(/^(carb2|carb1|save)/.test(c)){p=2;ko=koBenzina()}
 else if(/^boxcall/.test(c)){p=2;ko=/carburante|benzina/.test(testo);nuovo=true}
 else if(c==="us75"){p=2}
 else if(/^(ultimo|fine|via|ses_|tr\d|scf|meteo|avs)/.test(c)){p=3}
 else if(/^(dav1|dietro1)$/.test(c)){p=4}
 else if(c==="giro"||c==="giro_migliore"){p=5}
 api("/api/radio-evento",{tipo:c.replace(/\d+$/,""),priorita:p,testo,chiave:c,valore:nuovo?Date.now():(ING.sess||"")+"|"+testo,ko,subito,richiesto,migliore:c==="giro_migliore",grave:!!grave}).catch(()=>{})}
function parla(chiave,testo,cool,grave){const t=Date.now();if(!chiave){emetti(testo,grave);return}
 if(ING.ult[chiave]&&t-ING.ult[chiave]<(cool==null?60000:cool))return;ING.ult[chiave]=t;
 proponiRegia(chiave,testo,grave)}
function regiaDice(){const u=ST,r=u&&u.radio_regia;
 if(u&&u.radio_livello&&u.radio_livello!==ING.rl){ING.rl=u.radio_livello;try{const s=document.getElementById("ingFreq");if(s){const v={muto:"muto",essenziale:"minima",coach:"alta"}[ING.rl];if(v&&s.value!==v)s.value=v}}catch(e){}}
 if(!r||r.id===ING.regiaId)return;ING.regiaId=r.id;
 if(Date.now()-r.id<25000)emetti(r.testo,!!r.grave)}
function svuotaCoda(){dritto();regiaDice()}
/* dopo la sessione: 3 punti, mai di fila. Dalla 0.79 non partono da soli: si ascoltano uno alla volta dalla schermata del setup */
function radioFine(){const f=ST.radio_fine;if(!f||!(ST.in_box||!ST.collegato)||(ST.velocita||0)>25)return;
 try{if(localStorage.getItem("simapex_fine")===String(f.id)||Date.now()/1000-f.id>900)return}catch(e){return}
 if(window.radioFinePronta)radioFinePronta(f)}
function parlaTempo(t){const m=/^(\d+):(\d+)\.(\d+)/.exec(t||"");return m?`${+m[1]} ${+m[1]===1?"minuto":"minuti"} e ${+m[2]} secondi e ${+m[3]}`:(t||"")}
const decimi=ms=>{const d=Math.abs(ms)/100;return d<10?(Math.round(d)===1?"1 decimo":Math.round(d)+" decimi"):(Math.abs(ms)/1000).toFixed(1).replace(".",",")+" secondi"};
function ingegnere(){const u=ST;radioFine();if(!u.collegato||u.stato_codice!==2)return;
 const chiave=(u.auto||"")+"|"+(u.pista||"")+"|"+u.sessione,P=ING.prev;
 if(ING.sess!==chiave){ING.sess=chiave;ING.prev={};ING.blocchi=0;ING.usura=[];ING.ult={};ING.vv={};ING.coda=[];ING.tempi=[];ING.giriDaBox=0;ING.cbPrev=typeof u.carburante==="number"?u.carburante:null;ING.cbDa=u.giri_completati||0;/* d01: sessione nuova = consumo e avvisi benzina da capo */
  const tp=TIPI_S[u.sessione];let pj="";try{const a=datiAuto();if(u.sessione===2&&a&&u.consumo_giro&&!F1G()){const car=Math.ceil((a.giri+1.5)*u.consumo_giro);pj=" Gara di circa "+a.giri+" giri. Carica circa "+car+" litri (compreso il giro di formazione e un po' di margine)."}}catch(e){}
  ING.coachId=u.radio_coach?u.radio_coach.id:null;if(pj)parla("via",pj.trim(),0);return}
 const ra=u.radio_avviso;if(ra&&ra.id!==ING.avvisoId){ING.avvisoId=ra.id;if(Date.now()-ra.id<60000&&!u.in_box)parla("promessa",ra.testo,0,true)}
 const rc=u.radio_coach;if(rc&&rc.id!==ING.coachId){ING.coachId=rc.id;if(!u.in_box&&(!rc.tip||consigliOn()))parla("coach",rc.testo,0)}
 const U=F1G()?"chili":"litri";
 // consigli di guida dell'ultimo giro (microsettore dove hai perso di più)
 const cg=u.consiglio_guida;if(cg&&cg.testo&&cg.ts!==P.cgts&&P.cgts!==undefined){ING.consigli.unshift({t:new Date(),testo:cg.testo,micro:cg.micro,breve:cg.breve});if(ING.consigli.length>12)ING.consigli.length=12;ING.cg=cg;/* consiglio solo scritto: a voce era troppo e poco chiaro */}
 if(u.blocco_ruota&&!P.blocco)ING.blocchi++;
 // giro completato
 const gc=u.giri_completati||0;
 if(P.gc!=null&&gc>P.gc&&u.ultimo_giro_ms>0&&u.ultimo_giro_ms<36000000){
  if(u.giri_totali&&u.giri_totali-gc===1)parla("ultimo","Ultimo giro.",0);
  if(u.giri_totali&&gc>=u.giri_totali&&u.sessione===2)parla("fine","Gara finita, "+u.posizione+"°. Rallenta e rientra ai box.",0,true);
 }
 // radio da ingegnere: consigli a fine giro
 consigliGiro(u,gc);
 // carburante
 /* d01 (23/12): ogni volta che la benzina SALE (rifornimento) gli avvisi benzina ripartono da capo; mai da fermo o ai box; mai prima di un giro nuovo dopo il cambio */
 {const cb=typeof u.carburante==="number"?u.carburante:null;
  if(cb!=null&&ING.cbPrev!=null&&cb>ING.cbPrev+0.5){delete ING.vv.carb1;delete ING.vv.carb2;delete ING.ult.carb1;delete ING.ult.carb2;ING.cbDa=gc}
  if(cb!=null)ING.cbPrev=cb;if(ING.cbDa!=null&&gc<ING.cbDa)ING.cbDa=gc}
 const benzinaOk=(u.velocita||0)>=25&&(ING.cbDa==null||gc>ING.cbDa);
 const gf=F1G()&&u.giri_carburante_gioco!=null?u.giri_carburante_gioco:u.giri_stimati;
 if(gf!=null&&!u.in_box&&benzinaOk&&(F1G()?true:u.consumo_giro)){
  /* 21/12: lo stesso avviso non si ripete finché il numero non cambia (stesso giro, dati fermi: prima si sentiva ogni 1-2 minuti) */
  const nuovoV=(k,v)=>{if(ING.vv[k]===v)return false;ING.vv[k]=v;return true};
  if(gf<=1.5){if(nuovoV("carb2",gc))parla("carb2","Benzina per un giro: box adesso.",60000,true)}
  else if(gf<=3.2&&u.sessione!==3){if(nuovoV("carb1",Math.floor(gf)))parla("carb1","Benzina per "+Math.floor(gf)+" giri: prepara la sosta.",150000)}}
 // gomme: temperature
 const tg=media((u.temp_gomme||[]).filter(x=>x>5&&x<160));
 if(tg!=null&&tg>0&&(u.velocita||0)>60){const lmu=u.gioco==="Le Mans Ultimate",caldo=F1G()?118:lmu?105:100,freddo=F1G()?70:lmu?60:65;   /* LMU: carcassa (come nel gioco), soglie più larghe */
  if(tg>caldo)parla("g_caldo","Gomme a "+Math.round(tg)+" gradi: per un giro frena e accelera più dolce.",600000);
  else if(tg<freddo&&gc>=1&&u.sessione!==3)parla("g_freddo","Gomme a "+Math.round(tg)+" gradi: sono fredde, apri il gas con calma.",600000)}
 // gomme: pressioni a caldo (solo ACC)
 if(u.gioco==="ACC"&&gc>=3&&(u.velocita||0)>50&&(u.pressioni||[]).length===4){const n=["anteriore sinistra","anteriore destra","posteriore sinistra","posteriore destra"];
  const f=u.pressioni.map((x,i)=>x>0&&(x<26.4||x>27.0)?n[i]+" "+x.toFixed(1):null).filter(Boolean);
  if(f.length)parla("press","Pressione "+f[0].replace(".",",")+": correggila ai box.",1800000)}
 // usura F1
 if(F1G()&&u.usura_gomme){const m=Math.max(...u.usura_gomme);
  if(m>=75)parla("us75","Gomme al "+Math.round(m)+" per cento: box a questo giro.",120000,true);
  else if(m>=60)parla("us60","Gomme al "+Math.round(m)+" per cento: gestisci le uscite di curva.",180000)}
 // safety car e bandiere
 if(u.safety_car&&!P.sc)parla("sc",(u.safety_car==="safety car virtuale"?"Safety car virtuale":"Safety car in pista")+": se devi fermarti, fallo adesso.",0,true);
 else if(!u.safety_car&&P.sc)parla("scf","Si riparte: scalda le gomme prima di attaccare.",0);
 if(u.avviso_setup&&u.avviso_setup.id&&u.avviso_setup.id!==P.avs&&u.avviso_setup.id!==+(localStorage.getItem("simapex_avs")||0)){try{localStorage.setItem("simapex_avs",u.avviso_setup.id)}catch(e){}parla("avs",u.avviso_setup.testo,0,true)}
 if(u.bandiera==="gialla"&&P.band!=="gialla")parla("bg","Bandiera gialla: rallenta, niente sorpassi.",20000,true);
 if(u.bandiera==="blu"&&P.band!=="blu")parla("bb","Bandiera blu: lascia passare in rettilineo.",30000);
 // tempo rimasto (sessioni a tempo)
 const tr=u.tempo_rimasto_s;if(tr){for(const m of [600,300,60])if(P.tr>m&&tr<=m)parla("tr"+m,"Mancano "+(m/60)+(m===60?" minuto.":" minuti."),0)}
 radioF1(u);
 ING.prev={cgts:cg?cg.ts:null,da:u.distacco_davanti_ms,db:u.distacco_dietro_ms,meteo:u.meteo,ers:u.ers_pct,blocco:!!u.blocco_ruota,gc,pos:u.posizione,sc:u.safety_car,band:u.bandiera,tr,box:!!u.in_box,pn:u.pos_norm};
 // storico usura per giro (F1)
 if(F1G()&&u.usura_gomme&&(ING.usura.length===0||ING.usura[ING.usura.length-1].gc!==gc))ING.usura.push({gc,w:media(u.usura_gomme)});
}

const secs=ms=>(ms/1000).toFixed(1).replace(".",",")+" secondi";
function radioF1(u){const P=ING.prev;if(!F1G())return;
 const da=u.distacco_davanti_ms,db=u.distacco_dietro_ms,pa=P.da,pb=P.db;
 if(da!=null&&pa!=null&&da<1000&&pa>=1000)parla("dav1","Davanti a meno di un secondo: prepara il sorpasso.",20000);
 if(db!=null&&pb!=null&&db<1000&&pb>=1000)parla("dietro1","Dietro a meno di un secondo: copri l’interno in staccata.",20000);
 if(u.meteo&&P.meteo&&u.meteo!==P.meteo)parla("meteo","Meteo che cambia: ora "+u.meteo+(/pioggia|temporale/.test(u.meteo)?". Valuta le gomme da bagnato.":"."),0,true);
 if(u.ers_pct!=null&&u.ers_pct<8&&(P.ers==null||P.ers>=8))parla("ers","Batteria al "+Math.round(u.ers_pct)+" per cento: ricarica per un giro.",90000)}
function consigliGiro(u,gc){const P=ING.prev;if(P.gc==null||gc<=P.gc)return;
 const ok=u.ultimo_giro_ms>0&&u.ultimo_giro_ms<36000000;
 if(ok&&ING.giriDaBox>0)ING.tempi.push(u.ultimo_giro_ms);
 ING.giriDaBox++;
 if(ok&&gc>=2&&!u.in_box){const mg=u.miglior_giro_ms>0&&u.ultimo_giro_ms<=u.miglior_giro_ms+1;const tp=ms=>{const m=Math.floor(ms/60000),sec=(ms%60000)/1000;return(m?m+(m===1?" minuto e ":" minuti e "):"")+sec.toFixed(1).replace(".",",")+" secondi"};
  parla(mg?"giro_migliore":"giro",(mg?"Giro migliore: ":"Giro in ")+tp(u.ultimo_giro_ms)+".",0)}
 // chiamata ai box: carburante, gomme, pioggia, safety car (gara)
 if(u.sessione===2&&!u.in_box){const c=margineCarb();let mot=null,urg=false;
  if(c.rimasti>0&&c.m!=null&&c.m<0&&(u.giri_carburante_gioco!=null?u.giri_carburante_gioco:c.rimasti)<=1.5){mot="il carburante sta finendo";urg=true}
  else if(F1G()&&u.usura_gomme){const w=Math.max(...u.usura_gomme);if(w>=70){mot="le gomme sono al "+Math.round(w)+" per cento di usura";urg=w>=80}}
  if(!mot&&u.meteo&&/pioggia|temporale/i.test(u.meteo)&&/media|dura|morbida|soft|medium|hard/i.test(u.mescola||"")&&P.meteo&&!/pioggia|temporale/i.test(P.meteo)){mot="sta piovendo, serve la gomma da bagnato";urg=true}
  if(mot&&gc!==ING.boxCall){ING.boxCall=gc;parla("boxcall"+gc,(urg?"Box, box, box! ":"Box questo giro. ")+mot+".",0,true)}}
 if(u.sessione===2){const c=margineCarb();
  if(c.m!=null&&c.m<0)parla("save"+gc,"Mancano "+Math.abs(c.m).toFixed(1).replace(".",",")+" giri di benzina: alza il piede prima delle staccate.",0);
  else if(F1G()&&ING.usura.length>=3&&c.rimasti!=null){const x=ING.usura[0],b=ING.usura[ING.usura.length-1];if(b.gc>x.gc){const q=(b.w-x.w)/(b.gc-x.gc),fine=b.w+q*c.rimasti;
    if(fine>75&&q>0)parla("gestisci","Gomme al "+Math.round(fine)+" per cento a fine gara: apri il gas più piano.",120000)}}}}
function margineCarb(){const u=ST,gc=u.giri_completati||0;let gf=u.giri_stimati;if(F1G()&&u.giri_carburante_gioco!=null)gf=u.giri_carburante_gioco;
 let rimasti=null;if(u.giri_totali)rimasti=u.giri_totali-gc;else if(u.tempo_rimasto_s&&u.miglior_giro_ms>0&&u.miglior_giro_ms<36000000)rimasti=Math.ceil(u.tempo_rimasto_s/(u.miglior_giro_ms/1000))+1;
 return{gf,rimasti,m:(gf!=null&&rimasti!=null)?gf-rimasti:null}}
function strategia(){const u=ST,L=[];if(!u.collegato){return["Entra in pista: ti dico carburante, gomme e quando rientrare."]}
 const U=F1G()?"kg":"L",gc=u.giri_completati||0,tp=TIPI_S[u.sessione];
 L.push((tp?"Sessione: "+tp+". ":"")+(u.auto?bello(u.auto)+" a "+bello(u.pista||"")+".":""));
 const c=u.carburante,cons=u.consumo_giro;
 let gf=u.giri_stimati;if(F1G()&&u.giri_carburante_gioco!=null)gf=u.giri_carburante_gioco;
 if(c!=null)L.push("Carburante: "+c.toFixed(1)+" "+U+(cons?", consumo "+cons.toFixed(2)+" "+U+" a giro":" (il consumo si misura dopo 2-3 giri puliti)")+(gf!=null?", circa "+gf.toFixed(1)+" giri.":"."));
 let rimasti=null;
 if(u.giri_totali)rimasti=u.giri_totali-gc;
 else if(u.tempo_rimasto_s&&u.miglior_giro_ms>0&&u.miglior_giro_ms<36000000)rimasti=Math.ceil(u.tempo_rimasto_s/(u.miglior_giro_ms/1000))+1;
 if(u.sessione===2){
  if(rimasti!=null&&gf!=null){const m=gf-rimasti;
   if(m>=1)L.push("Gara: mancano circa "+rimasti+" giri. Il carburante basta con "+m.toFixed(1)+" giri di margine: nessun pit per il carburante.");
   else if(m>=0)L.push("Gara: mancano circa "+rimasti+" giri e il carburante basta di poco ("+m.toFixed(1)+" giri di margine). Risparmia un po' o aggiungi un minimo al pit.");
   else L.push("Gara: mancano circa "+rimasti+" giri e il carburante non basta (ne mancano "+Math.abs(m).toFixed(1)+"). Serve un pit"+(cons?": aggiungi almeno "+((Math.abs(m)+1)*cons).toFixed(0)+" "+U+" (un giro di margine incluso).":"."))}
  else if(rimasti==null)L.push("Gara: non so quanti giri mancano (il gioco non li dà): con il consumo qui sopra calcola tu quando rientrare.");
  if(F1G()&&u.usura_gomme){const w=media(u.usura_gomme),H=ING.usura;let r=null;if(H.length>=3){const a=H[0],b=H[H.length-1];if(b.gc>a.gc)r=(b.w-a.w)/(b.gc-a.gc)}
   L.push("Gomme"+(u.mescola?" "+u.mescola:"")+(u.eta_gomme!=null?" ("+u.eta_gomme+" giri)":"")+": usura "+Math.round(w)+"%"+(r>0?", circa "+r.toFixed(1)+"% a giro: al 70% tra "+Math.max(0,Math.floor((70-w)/r))+" giri"+(rimasti!=null&&w+r*rimasti>70?". Prevedi una sosta per le gomme.":"."):"."))}
  else if(!F1G()&&u.temp_gomme){const t=media(u.temp_gomme);if(t>0)L.push("Gomme: temperatura media "+Math.round(t)+" °C ("+(t>(u.gioco==="Le Mans Ultimate"?105:100)?"troppo calde: alleggerisci":t<(u.gioco==="Le Mans Ultimate"?60:65)?"ancora fredde":"nel campo giusto")+").")}
  if(u.posizione>0)L.push("Posizione: "+u.posizione+"°.")}
 else if(u.sessione===1||u.sessione===3){
  L.push("Qualifica: fai un giro di lancio per scaldare gomme e freni, poi il giro buono, poi rientra a raffreddare. Meno carburante = più veloce: "+(gf!=null?"ne hai per "+gf.toFixed(1)+" giri; per il giro secco ne bastano 3.":"tieni solo quello che serve."));
  if(F1G()&&u.usura_gomme)L.push("Usura gomme: "+Math.round(media(u.usura_gomme))+"%.")}
 else{
  L.push("Prove: fai almeno 5 giri puliti con lo stesso carburante e lo stesso ritmo, così misuro consumo e passo e ti dico la strategia di gara.");
  if(gc>=3&&cons&&F1G()===false)L.push("Con questo consumo, una gara da 10 giri richiede circa "+(cons*10+cons).toFixed(0)+" "+U+" (un giro di margine incluso).")}
 return L}
function disegnaBox(){const m=$("ingMsgs");if(!m)return;
 m.innerHTML=ING.msgs.length?ING.msgs.map(x=>`<div><small>${x.t.toLocaleTimeString("it-IT")}</small> ${esc(x.testo)}</div>`).join(""):"Nessun messaggio ancora: entra in pista.";
 const cl=$("consigliLista");if(cl&&ING.consigli.length)cl.innerHTML=ING.consigli.map(x=>`<div><small>${x.t.toLocaleTimeString("it-IT")}</small> ${esc(x.testo)}</div>`).join("");
 const bi=$("boxInfo"),bx=ST.box_info;if(bi)bi.textContent=bx?"Corsia box: "+(bx.perdita_ms/1000).toFixed(1)+" s persi rispetto alla pista"+(bx.perdita_con_sosta_ms?", circa "+(bx.perdita_con_sosta_ms/1000).toFixed(1)+" s con la sosta.":"."):"Corsia box non ancora misurata: passa dai box una volta.";
 BOXL=strategia();const b=$("boxLinee");if(b)b.innerHTML=BOXL.map(l=>`<div>${esc(l)}</div>`).join("")}
$("ingVoce").checked=ING.voce;
try{$("ingVoceBox").value=localStorage.getItem("simapex_voce_box")==="spenta"?"spenta":"richiesta"}catch(e){}
$("ingVoceBox").onchange=e=>{try{localStorage.setItem("simapex_voce_box",e.target.value)}catch(x){}if(e.target.value==="spenta"&&window.annDi)annDi("stop")};
$("ingVoce").onchange=e=>{ING.voce=e.target.checked;try{localStorage.setItem("simapex_voce",ING.voce?"1":"0")}catch(x){}};
if($("ingPot")){$("ingPot").checked=potOn();$("ingPot").onchange=e=>{try{localStorage.setItem("simapex_pot",e.target.checked?"1":"0")}catch(x){}$("ingProva").click()}}
if($("ingVol")){try{$("ingVol").value=Math.round(volIng()*100)}catch(e){}$("ingVol").onchange=e=>{try{localStorage.setItem("simapex_vol",String(e.target.value/100))}catch(x){}$("ingVolN").textContent=e.target.value+"%";$("ingProva").click()};$("ingVolN").textContent=Math.round(volIng()*100)+"%"}
if($("ingVoceSel"))$("ingVoceSel").onchange=e=>{try{localStorage.setItem("simapex_voce_nome",e.target.value)}catch(x){}$("ingProva").click()};
setTimeout(riempiVoci,800);
$("ingProva").onclick=()=>{const v=ING.voce;ING.voce=true;parla(null,"Prova radio. Qui è l'ingegnere di pista, mi senti?",0,true);ING.voce=v;if(!window.speechSynthesis)$("ingRis").textContent="Questo programma non ha la voce: puoi comunque leggere i messaggi qui."};

/* ---------- DOMANDE ALL'INGEGNERE ---------- */
/* ---------- q29 DIALOGO NATURALE: seguiti («perché?», «e dietro?»), situazione, «cosa faccio», risposte corte in pista ---------- */
const DIAL={storia:[],tema:null,motivo:null,t:0};
function ricordaDialogo(q,r){DIAL.storia.push({q:String(q).slice(0,160),r:String(r).slice(0,300),t:Date.now()});if(DIAL.storia.length>4)DIAL.storia.shift()}
function storiaRecente(){const t=Date.now();return DIAL.storia.filter(x=>t-x.t<180000).slice(-3).map(x=>({q:x.q,r:x.r}))}
/* stesso ordine delle regole di rispostaLocale: serve a sapere di cosa si sta parlando per un «perché?» di seguito */
function temaDomanda(q){q=String(q||"").toLowerCase();
 if(/perdo|perdita|costa|costo|quanto tempo.*(box|pit|sosta)|pit ?stop/.test(q))return"pit";
 if(/distacc|davanti|chi ho/.test(q)&&!/dietro/.test(q))return"davanti";
 if(/dietro|vantaggio|difend/.test(q))return"dietro";
 if(/ritmo|passo|differenza|veloc/.test(q))return"passo";
 if(/gomm|usura|pression/.test(q))return"gomme";
 if(/carburante|benzina|serbatoio/.test(q))return"benzina";
 if(/mete|piogg|bagnato|asciutto/.test(q))return"meteo";
 if(/posizion|che sono|in che/.test(q))return"posizione";
 if(/quanti giri|mancano|rimast/.test(q))return"giri";
 if(/box|rientr|pit|sosta/.test(q))return"box";
 return null}
function spiegaPerche(tema,u,F,c){const corto=guidando();
 if(tema==="situazione"||tema==="azione")return DIAL.motivo?"Perché "+DIAL.motivo+".":null;
 if(tema==="benzina"&&u.carburante!=null){const U=F?"chili":"litri";
  if(u.consumo_giro)return"Perché hai "+u.carburante.toFixed(1).replace(".",",")+" "+U+" e ne consumi circa "+u.consumo_giro.toFixed(1).replace(".",",")+" a giro"+(corto||c.gf==null?".":": bastano per "+c.gf.toFixed(1).replace(".",",")+" giri"+(c.rimasti!=null?" e ne mancano "+c.rimasti:"")+".");
  return"Perché è quello che leggo adesso nel serbatoio."}
 if(tema==="gomme"){const t=media(u.temp_gomme);if(t)return"Perché la media delle quattro gomme è "+Math.round(t)+" gradi"+(F&&u.usura_gomme?" e l'usura "+Math.round(media(u.usura_gomme))+" per cento":"")+"."}
 if(tema==="davanti"&&F&&u.ultimo_davanti_ms&&u.ultimo_giro_ms&&u.ultimo_giro_ms<36000000){const d=u.ultimo_giro_ms-u.ultimo_davanti_ms;return"Perché nell'ultimo giro lui ha fatto "+decimi(d)+(d>0?" meglio":" peggio")+" di te."}
 if(tema==="dietro"&&F&&u.ultimo_dietro_ms&&u.ultimo_giro_ms&&u.ultimo_giro_ms<36000000){const d=u.ultimo_giro_ms-u.ultimo_dietro_ms;return"Perché nell'ultimo giro quello dietro ha fatto "+decimi(d)+(d>0?" meglio":" peggio")+" di te."}
 if(tema==="passo"){const l=ING.tempi.slice(-3);if(l.length)return"Perché è la media dei tuoi ultimi "+l.length+(l.length===1?" giro.":" giri.")}
 if(tema==="posizione"||tema==="davanti"||tema==="dietro")return"Perché è quello che mi dà il gioco in questo momento."
 return null}
function ms1(x){return(x/1000).toFixed(1).replace(".",",")+" secondi"}
/* situazione (in pista: le due cose piu' urgenti; ai box: tutto) e «cosa faccio» (una cosa sola, col suo perché) */
function situazioneLocale(n,u,F){
 const c=margineCarb(),corto=guidando(),dv=F?u.distacco_davanti_ms:null,dt=F?u.distacco_dietro_ms:null,us=F&&u.usura_gomme?media(u.usura_gomme):null;
 if(/^(cosa faccio|che faccio|cosa devo fare|che devo fare|cosa mi consigli|che mi consigli|che si fa|e adesso|e ora|adesso cosa faccio|ora cosa faccio)$/.test(n)){
  let t,m;
  if(u.safety_car){t="C'è la "+u.safety_car+": tieni la posizione e rientra solo se serve";m="c'è la "+u.safety_car+" in pista"}
  else if(c.m!=null&&c.m<0){t="Risparmia carburante: ti mancano "+Math.abs(c.m).toFixed(1).replace(".",",")+" giri";m="il carburante non basta fino alla fine, ti mancano "+Math.abs(c.m).toFixed(1).replace(".",",")+" giri"}
  else if(us!=null&&us>=70){t="Gestisci le gomme e prepara il pit";m="le gomme sono al "+Math.round(us)+" per cento di usura"}
  else if(dt!=null&&dt<1000){t="Difenditi: quello dietro è a "+ms1(dt);m="hai quello dietro a "+ms1(dt)}
  else if(dv!=null&&dv<1500){t="Spingi: quello davanti è a "+ms1(dv);m="quello davanti è a "+ms1(dv)}
  else{t="Tieni il tuo passo, non c'è motivo di cambiare";m="non vedo carburante, gomme o avversari che richiedano altro"}
  DIAL.tema="azione";DIAL.motivo=m;return t+"."}
 if(/^(com e la situazione|la situazione|situazione|come sono messo|come siamo messi|come sta andando|come va la gara|come sta la gara|com e la gara|come e la gara|a che punto siamo|a che punto sono|fammi il punto|dammi la situazione|situazione gara)\b/.test(n)&&n.split(" ").length<=7){
  const L=[];
  if(u.safety_car)L.push("c'è la "+u.safety_car);
  if(c.m!=null&&c.m<0)L.push("benzina: ti mancano "+Math.abs(c.m).toFixed(1).replace(".",",")+" giri");
  if(us!=null&&us>=60)L.push("gomme consumate, "+Math.round(us)+" per cento");
  if(dt!=null&&dt<1000)L.push("quello dietro è a "+ms1(dt)+": difenditi");
  if(dv!=null&&dv<1500)L.push("quello davanti è a "+ms1(dv)+": spingi");
  const R=[];if(u.posizione>0)R.push("sei in posizione "+u.posizione);
  if(!corto){if(dv!=null&&dv>=1500)R.push("davanti hai "+ms1(dv));if(dt!=null&&dt>=1000)R.push("dietro hai "+ms1(dt)+" di vantaggio");
   if(c.m!=null&&c.m>=0)R.push("la benzina basta con "+c.m.toFixed(1).replace(".",",")+" giri di margine");else if(c.m==null&&c.gf!=null)R.push("benzina per "+c.gf.toFixed(1).replace(".",",")+" giri");
   if(us!=null&&us<60)R.push("gomme al "+Math.round(us)+" per cento di usura");else if(!F&&media(u.temp_gomme))R.push("gomme a "+Math.round(media(u.temp_gomme))+" gradi");
   if(c.rimasti!=null)R.push("mancano circa "+c.rimasti+" giri")}
  const tutto=L.concat(R).slice(0,corto?2:8);
  if(!tutto.length)return"Non ho ancora abbastanza dati per dirti come stai messo: fai qualche giro.";
  DIAL.tema="situazione";DIAL.motivo=L.length?L[0].replace(/^benzina: /,"la benzina: "):"questi sono i dati che leggo adesso";
  return tutto.map(x=>x.charAt(0).toUpperCase()+x.slice(1)).join(". ")+"."}
 return null}
/* seguiti di una risposta appena data; ritorna il testo oppure null (allora decide l'ingegnere online, con la storia) */
function dialogoLocale(q){if(!ST.collegato)return null;const n=VOCE.normalizza(q),u=ST,F=F1G();
 const s=situazioneLocale(n,u,F);if(s)return s;
 if(!DIAL.tema||Date.now()-DIAL.t>180000||n.split(" ").length>7)return null;
 if(/^(e |ma )?(perche|come mai)( lo dici| dici cosi| e cosi| cosi)?$/.test(n))return spiegaPerche(DIAL.tema,u,F,margineCarb());
 if(/^e (quello |chi ho |chi c e |chi e )?dietro$/.test(n)&&["davanti","dietro","posizione"].includes(DIAL.tema)){DIAL.tema="dietro";return rispostaLocale("vantaggio dietro")}
 if(/^e (quello |chi ho |chi c e |chi e )?davanti$/.test(n)&&["davanti","dietro","posizione"].includes(DIAL.tema)){DIAL.tema="davanti";return rispostaLocale("distacco davanti")}
 if(/^e (la |il )?(benzina|carburante)$/.test(n)){DIAL.tema="benzina";return rispostaLocale("benzina")}
 if(/^e (le )?gomme$/.test(n)){DIAL.tema="gomme";return rispostaLocale("gomme")}
 return null}
function rispostaLocale(q){q=q.toLowerCase();const u=ST,F=F1G();if(!u.collegato)return"Non sono collegato al gioco: entra in pista e chiedimelo.";
 const c=margineCarb(),gc=u.giri_completati||0,ms=x=>secs(x);
 if(/perdo|perdita|costa|costo|quanto tempo.*(box|pit|sosta)|pit ?stop/.test(q)){const b=u.box_info;if(!b)return"Non ho ancora misurato la corsia dei box su questa pista: fai un passaggio dai box (anche senza fermarti) e poi te lo dico.";
  const s1=x=>(x/1000).toFixed(1).replace(".",",");let t="La corsia box ti costa circa "+s1(b.perdita_ms)+" secondi rispetto alla pista"+(b.fermo_ms?"; con una sosta come le tue ("+s1(b.fermo_ms)+" secondi fermo) perdi circa "+s1(b.perdita_con_sosta_ms)+" secondi":"")+".";
  const loss=b.perdita_con_sosta_ms;if(F&&u.gap_leader_ms!=null&&u.gap_altri_ms){const nuovo=u.gap_leader_ms+loss,pos=1+u.gap_altri_ms.filter(g=>g<nuovo).length;t+=" Se rientri adesso e nessun altro rientra, torni in pista in posizione "+pos+(u.posizione>0?" (ora sei "+u.posizione+")":"")+"."}else if(!F)t+=" In ACC non conosco la posizione degli altri, quindi non so dove rientreresti.";return t}
 if(/distacc|davanti|chi ho/.test(q)&&!/dietro/.test(q))return F?(u.distacco_davanti_ms!=null?"Davanti hai "+ms(u.distacco_davanti_ms)+(u.distacco_davanti_ms<1000?". Sei in zona attacco.":"."):"Non ho il distacco: sei primo o non sono in gara."):"In ACC non ho i distacchi dagli avversari, solo i tuoi tempi.";
 if(/dietro|vantaggio|difend/.test(q))return F?(u.distacco_dietro_ms!=null?"Hai "+ms(u.distacco_dietro_ms)+" di vantaggio su quello dietro"+(u.distacco_dietro_ms<1000?": difenditi.":"."):"Non ho il dato: sei ultimo o non sono in gara."):"In ACC non ho i distacchi dagli avversari.";
 if(/ritmo|passo|differenza|veloc/.test(q)){const l=ING.tempi.slice(-3);let t=l.length?"Il tuo passo medio degli ultimi giri è "+tempoMs(media(l))+".":"Non ho ancora giri puliti per misurare il passo.";
  if(F&&u.ultimo_davanti_ms&&u.ultimo_giro_ms<36000000){const d=u.ultimo_giro_ms-u.ultimo_davanti_ms;t+=" Quello davanti ha fatto "+decimi(d)+(d>0?" meglio":" peggio")+" di te nell'ultimo giro."}
  if(F&&u.ultimo_dietro_ms&&u.ultimo_giro_ms<36000000){const d=u.ultimo_giro_ms-u.ultimo_dietro_ms;t+=" Quello dietro "+decimi(d)+(d>0?" meglio":" peggio")+"."}return t}
 if(/gomm|usura|pression/.test(q)){const t=media(u.temp_gomme);let r="Gomme: "+(t?Math.round(t)+" gradi di media":"temperature non disponibili");
  if(F&&u.usura_gomme)r+=", usura "+Math.round(media(u.usura_gomme))+" per cento"+(u.mescola?", mescola "+u.mescola:"")+(u.eta_gomme!=null?", "+u.eta_gomme+" giri":"");
  if(!F&&(u.pressioni||[]).length===4)r+=", pressioni "+u.pressioni.map(x=>x.toFixed(1)).join(" ");return r+"."}
 if(/carburante|benzina|serbatoio/.test(q))return u.carburante!=null?"Hai "+u.carburante.toFixed(1)+(F?" chili":" litri")+(c.gf!=null?", circa "+c.gf.toFixed(1)+" giri":"")+(c.m!=null?(c.m<0?". Non bastano: ti mancano "+Math.abs(c.m).toFixed(1)+" giri.":". Bastano fino alla fine con "+c.m.toFixed(1)+" giri di margine."):"."):"Non ho il dato del carburante.";
 if(/mete|piogg|bagnato|asciutto/.test(q))return F?"Meteo: "+(u.meteo||"non disponibile")+(u.temp_aria!=null?", aria "+Math.round(u.temp_aria)+", asfalto "+Math.round(u.temp_asfalto)+" gradi.":"."):"In ACC non ho il meteo. Asfalto "+Math.round(u.temp_asfalto||0)+" gradi.";
 if(/posizion|che sono|in che/.test(q))return u.posizione>0?"Sei in posizione "+u.posizione+".":"Non ho la posizione.";
 if(/quanti giri|mancano|rimast/.test(q))return c.rimasti!=null?"Mancano circa "+c.rimasti+" giri.":"Non so quanti giri mancano: la sessione non me lo dice.";
 if(/box|rientr|pit|sosta/.test(q)){const L=[];if(c.m!=null&&c.m<0)L.push("per il carburante serve un pit: ti mancano "+Math.abs(c.m).toFixed(1)+" giri");
  if(F&&u.usura_gomme){const w=media(u.usura_gomme);L.push(w>=60?"gomme al "+Math.round(w)+" per cento: rientra presto":"gomme al "+Math.round(w)+" per cento: per ora reggono")}
  if(u.safety_car)L.push("c'è la "+u.safety_car+": buon momento per rientrare");return L.length?"Box: "+L.join("; ")+".":"Per ora non serve rientrare."}
 if(/spingo|spingere|attacc|risparm|push/.test(q)){const L=[];if(c.m!=null&&c.m<0)L.push("risparmia carburante, ti mancano "+Math.abs(c.m).toFixed(1)+" giri");else if(c.m!=null&&c.m>=2)L.push("hai carburante in più, puoi spingere");
  if(F&&u.distacco_davanti_ms!=null&&u.distacco_davanti_ms<2500)L.push("quello davanti è a "+ms(u.distacco_davanti_ms)+": spingi per prenderlo");
  if(F&&u.distacco_dietro_ms!=null&&u.distacco_dietro_ms<1500)L.push("quello dietro è a "+ms(u.distacco_dietro_ms)+": non rilassarti");
  if(F&&u.usura_gomme&&media(u.usura_gomme)>=60)L.push("gomme consumate, gestiscile");
  return L.length?L.join(". ")+".":"Ritmo da mantenere: nessuna ragione per cambiare."}
 if(/ers|batteria/.test(q))return u.ers_pct!=null?"Batteria ERS al "+u.ers_pct+" per cento.":"Non ho il dato ERS.";
 return null}
async function chiediIng(q){q=(q||"").trim();if(!q)return;if(window.tutorVoce&&window.tutorVoce(VOCE.normalizza(q),false)){$("ingDom").value="";return}
 if(window.guidaVoce&&window.guidaVoce(VOCE.normalizza(q))){$("ingDom").value="";return}
 {const rf=await rispostaFissa(q,"pulsante");if(rf){$("ingDom").value="";DIAL.tema=temaDomanda(q);DIAL.motivo=null;DIAL.t=Date.now();ricordaDialogo(q,rf);$("ingRis").textContent="";parla(null,rf,0,true);disegnaBox();return}}
 if(window.guidaFaq&&!guidando()){const f=await window.guidaFaq(q);if(f){$("ingDom").value="";$("ingRis").textContent="";ricordaDialogo(q,f);parla(null,f,0,true);return}}$("ingDom").value=q;
 const dl=dialogoLocale(q);const l=dl||rispostaLocale(q);
 if(l){if(!dl){DIAL.tema=temaDomanda(q);DIAL.motivo=null}DIAL.t=Date.now();ricordaDialogo(q,l);$("ingRis").textContent="";parla(null,l,0,true);disegnaBox();return}
 $("ingRis").textContent="L'ingegnere sta guardando i dati...";
 try{const d=Object.assign({},ST,{blocchi:ING.blocchi});delete d.funzioni;const j=await api("/api/ingegnere",{domanda:q,dati:d,storia:storiaRecente(),momento:guidando()?"pista":"box"});
  if(j.ok){$("ingRis").textContent="";DIAL.tema=DIAL.tema&&Date.now()-DIAL.t<180000&&/^(e |ma |quindi )/.test(VOCE.normalizza(q))?DIAL.tema:"libero";DIAL.motivo=null;DIAL.t=Date.now();ricordaDialogo(q,j.risposta);parla(null,j.risposta,0,true);disegnaBox()}else $("ingRis").textContent="Non riesco: "+j.errore}catch(e){$("ingRis").textContent="Il programma non risponde."}}
$("ingChiedi").onclick=()=>chiediIng($("ingDom").value);
$("ingChips").onclick=e=>{const b=e.target.closest("button[data-q]");if(b)chiediIng(b.dataset.q)};
$("spotOn").checked=SPOT.on;$("spotInv").checked=SPOT.inv;
$("spotOn").onchange=e=>{SPOT.on=e.target.checked;try{localStorage.setItem("simapex_spotter",SPOT.on?"1":"0")}catch(x){}};
$("spotInv").onchange=e=>{SPOT.inv=e.target.checked;try{localStorage.setItem("simapex_spotter_inv",SPOT.inv?"1":"0")}catch(x){}};
/* ---------- RADIO A VOCE: tieni premuto il tasto, parla, rilascia ---------- */
const MIC={rec:null,on:false,t0:0,alt:[],err:null,fine:0,tm:null,annulla:false};
function guidando(){return !!ST.collegato&&!ST.in_box&&(ST.velocita||0)>20}
function micBadge(t,cl,ms){const b=$("micBadge");if(!b)return;if(guidando())t="";clearTimeout(micBadge.t);if(!t){b.hidden=true;return}b.textContent=t;b.className=cl||"";b.hidden=false;if(ms)micBadge.t=setTimeout(()=>{b.hidden=true},ms)}
function rispondiVoce(t){if(!t)return;const v=ING.voce;ING.voce=true;try{emetti(t,true)}catch(e){}ING.voce=v}
function rispostaVoce(k,q){const u=ST;if(k==="ripeti"){const m=ING.msgs[0];return m?m.testo.replace(/^\s+/,""):null}
 if(!u.collegato)return"Non sono collegato al gioco.";
 if(k==="carico"||k==="autonomia"){if(F1G())return null;
  if(k==="carico"){const b=u.benzina_sessione;return b&&b.testo?b.testo:"Non ho ancora il consumo di quest'auto su questa pista: fai due o tre giri di fila e te lo dico."}
  const cons=u.consumo_giro,c0=u.carburante,gm=u.miglior_giro_ms;if(c0==null||!cons||!(gm>0))return"Non ho ancora i dati per dirtelo: servono due o tre giri puliti.";
  const NUM={dieci:10,quindici:15,venti:20,trenta:30,quaranta:40,quarantacinque:45,cinquanta:50,sessanta:60,novanta:90};let mm=(q||"").match(/(\d+) minut/);if(!mm){const w=(q||"").match(/(dieci|quindici|venti|trenta|quaranta|quarantacinque|cinquanta|sessanta|novanta) minut/);mm=w?[0,NUM[w[1]]]:null}
  const reggi=c0/cons*gm/60000;
  if(mm){const v=+mm[1];return reggi>=v+gm/60000?"Sì, "+v+" minuti li fai: con la benzina che hai ne reggi circa "+Math.floor(reggi)+".":"No, con la benzina che hai reggi circa "+Math.floor(reggi)+" minuti: per "+v+" ne servono circa "+Math.ceil(cons*(v*60000/gm+1))+" litri in tutto."}
  return rispostaVoce("carburante",q)}
 if(F1G())return rispostaLocale(k==="distacco"&&/dietro|vantaggio/.test(q)?"vantaggio dietro":q);
 const c=margineCarb(),vg=x=>String(x).replace(".",",");
 if(k==="carburante"){if(u.carburante==null)return"Non ho il dato del carburante.";let t="Benzina "+Math.round(u.carburante)+" litri";if(c.gf!=null)t+=", "+Math.floor(c.gf)+" giri";
  return t+(c.m!=null?(c.m<0?". Non bastano: mancano "+vg(Math.abs(c.m).toFixed(1))+" giri.":". Bastano."):".")}
 if(k==="giri")return c.rimasti!=null?"Mancano "+c.rimasti+" giri.":"Non so quanti giri mancano.";
 if(k==="gomme"){const t=media(u.temp_gomme),p=u.pressioni||[];let r="Gomme "+(t?Math.round(t)+" gradi":"senza temperature");if(p.length===4)r+=", pressioni da "+vg(Math.min(...p).toFixed(1))+" a "+vg(Math.max(...p).toFixed(1));return r+"."}
 if(k==="posizione")return u.posizione>0?"Posizione "+u.posizione+".":"Non ho la posizione.";
 if(k==="meteo")return"Asfalto "+Math.round(u.temp_asfalto||0)+" gradi, aria "+Math.round(u.temp_aria||0)+".";
 if(k==="tempo"){if(!u.ultimo_giro)return"Ancora nessun giro completo.";return"Ultimo "+parlaTempo(u.ultimo_giro)+(u.miglior_giro?", migliore "+parlaTempo(u.miglior_giro):"")+"."}
 const m={distacco:/dietro|vantaggio/.test(q)?"vantaggio dietro":"distacco davanti",ritmo:"ritmo",spingere:"devo spingere",box:"quando rientro"}[k];return m?rispostaLocale(m):null}
/* r02: domande fisse (benzina, gomme, distacchi...) = risposta del programma, senza IA: le stesse per voce, pulsanti PC e telefono */
async function rispostaFissa(q,da){try{const j=await api("/api/radio-risposta",{testo:q,da:da||"tasto"});return j&&j.ok&&j.testo?j.testo:null}catch(e){return null}}
function micEsito(e){api("/api/micro",{esito:e}).catch(()=>{})}   /* suono, voce, cartello e registro li fa il programma */
/* ---------- RADIO CON L'INGEGNERE AI: l'audio va al programma, la risposta torna a frasi ---------- */
const AIR={flusso:null,ac:null,nodo:null,src:null,pezzi:[],stop:null,gen:0,coda:Promise.resolve(),chiudi:null,ricevuto:null};
function wavDa(pezzi,hz){const n=pezzi.reduce((a,p)=>a+p.length,0),v=new DataView(new ArrayBuffer(44+n*2)),s=(o,t)=>{for(let i=0;i<t.length;i++)v.setUint8(o+i,t.charCodeAt(i))};
 s(0,"RIFF");v.setUint32(4,36+n*2,true);s(8,"WAVEfmt ");v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,hz,true);v.setUint32(28,hz*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);s(36,"data");v.setUint32(40,n*2,true);
 let o=44;for(const p of pezzi)for(let i=0;i<p.length;i++,o+=2)v.setInt16(o,Math.max(-1,Math.min(1,p[i]))*32767,true);return new Uint8Array(v.buffer)}
function base64Di(u){let s="";for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)}
async function aiMicrofono(){clearTimeout(AIR.chiudi);if(AIR.flusso&&AIR.flusso.getAudioTracks()[0].readyState==="live")return AIR.flusso;
 AIR.flusso=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:false,noiseSuppression:true,autoGainControl:true}});return AIR.flusso}
function aiLascia(){clearTimeout(AIR.chiudi);AIR.chiudi=setTimeout(()=>{if(MIC.on)return;try{AIR.flusso.getTracks().forEach(t=>t.stop())}catch(e){}AIR.flusso=null},60000)}
function aiPrepara(){AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==="suspended")AC.resume();
 if(!AIR.ricevuto)AIR.ricevuto=aiAudio("Ricevuto.").catch(()=>{AIR.ricevuto=null;return null});
 if(!AIR.attimo)AIR.attimo=aiAudio("Un attimo, ci sto lavorando.").catch(()=>{AIR.attimo=null;return null})}
/* 14/12: riconoscimento del browser in parallelo (solo supporto): risponde subito alle domande semplici sui dati e salva la radio quando la rete tarda */
function locAvvia(){AIR.alt=[];AIR.rec=null;AIR.altCb=null;const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R)return;
 try{const rec=new R();rec.lang="it-IT";rec.continuous=false;rec.interimResults=false;rec.maxAlternatives=3;
  rec.onresult=ev=>{const r=ev.results[ev.results.length-1];if(!r)return;const a=[];for(let i=0;i<r.length;i++)a.push({t:r[i].transcript,c:r[i].confidence||0});AIR.alt=a;try{AIR.altCb&&AIR.altCb()}catch(e){}};
  rec.onerror=()=>{};rec.onend=()=>{if(AIR.rec===rec)AIR.rec=null};rec.start();AIR.rec=rec}catch(e){AIR.rec=null}}
function locFerma(){try{AIR.rec&&AIR.rec.stop()}catch(e){}}
const LOCALI=["carburante","giri","gomme","tempo","posizione","ripeti","carico","autonomia"];
/* domanda semplice = una cosa sola, breve, senza descrizioni di guida: solo allora si risponde dai dati senza chiamare l'IA */
function domandaSemplice(s){if(!s||!s.k||!LOCALI.includes(s.k))return false;const n=VOCE.normalizza(s.testo);
 if(s.conf&&s.conf<0.7)return false;if(VOCE.parole(s.testo)>(s.k==="carico"||s.k==="autonomia"?9:6))return false;
 return !/\b(e|ma|perche|se|setup|sotto\w*|sovra\w*|pattin\w*|bloc\w*|scivol\w*|freni|frenata|curva|devo|dovrei|bisogna|appunto|ricordami|nota|piu|meno|troppo|tardi|presto|gas|stacc\w*|acceler\w*)\b/.test(n)}
/* g01: una frase che comincia come un appunto («appunto», «nota per me», «ricordami», «consiglio») non e' una domanda: la decide il programma, non il riconoscimento del browser */
const APPUNTO_RX=/^\s*(appunt[oi]|nota|note per me|promemoria|ricordami|consiglio)\b/i;
function aiAudio(t){return fetch("/api/voce?t="+encodeURIComponent(t)).then(r=>{if(!r.ok)throw 0;return r.arrayBuffer()}).then(b=>new Promise((ok,ko)=>AC.decodeAudioData(b,ok,ko)))}
/* le frasi si preparano insieme ma si sentono in ordine; se intanto si ripreme il tasto, le vecchie si buttano */
function aiDici(testo,gen,quando,pronto){const a=pronto||aiAudio(testo);a.catch(()=>{});
 AIR.coda=AIR.coda.then(()=>a).then(buf=>{if(gen!==AIR.gen)return;if(!buf)return;if(potOn())suonaPot(buf);else{const s=AC.createBufferSource(),g=AC.createGain();g.gain.value=volIng();s.buffer=buf;s.connect(g);g.connect(AC.destination);const t0=Math.max(AC.currentTime+0.02,parlaPot.fine||0);s.start(t0);parlaPot.fine=t0+buf.duration+0.15;(parlaPot.lista=parlaPot.lista||[]).push(s)}quando&&quando()})
  .catch(()=>{if(gen===AIR.gen){parlaNormale(testo,false);quando&&quando()}})}
async function aiInizia(){if(MIC.on||Date.now()-MIC.fine<300)return;MIC.on=true;MIC.t0=Date.now();AIR.pezzi=[];AIR.picco=0;AIR.stop=null;AIR.chiusura=false;AIR.gen++;zittisci();emetti.ultimo=Date.now();
 try{aiPrepara();const f=await aiMicrofono();if(!MIC.on){aiLascia();return}
  const ac=new (window.AudioContext||window.webkitAudioContext)({sampleRate:16000});AIR.ac=ac;if(ac.state==="suspended")ac.resume();
  const src=ac.createMediaStreamSource(f),nodo=ac.createScriptProcessor(1024,1,1);AIR.src=src;AIR.nodo=nodo;
  let primo=true,fondo=1,voce=false,zitto=0,picco=0,tocco=false;const inizio=Date.now();
  nodo.onaudioprocess=ev=>{if(!MIC.on)return;const x=new Float32Array(ev.inputBuffer.getChannelData(0));AIR.pezzi.push(x);
   if(primo){primo=false;micEsito("ascolto");micBadge("🎤 TI ASCOLTO","on")}
   let q=0;for(let i=0;i<x.length;i++)q+=x[i]*x[i];const r=Math.sqrt(q/x.length);picco=Math.max(picco,r);fondo=Math.min(fondo,Math.max(r,0.002));AIR.picco=picco;
   if(r>Math.max(0.015,fondo*3)){voce=true;zitto=0}else zitto+=x.length/16;
   /* tocco breve o pulsante a schermo: si chiude da solo quando smette di parlare */
   if(tocco&&((voce&&zitto>3500)||(!voce&&Date.now()-inizio>5000)))aiFerma()};
  AIR.tocco=()=>{tocco=true};if(AIR.stop==="tocco"||!ST.ptt)tocco=true;
  src.connect(nodo);nodo.connect(ac.destination);locAvvia();
  if(ST.ptt)fetch("/api/ptt-rilascio").then(r=>r.json()).then(j=>{if(!MIC.on||AIR.pezzi!==pz||j.premuto)return;if(Date.now()-MIC.t0<500)tocco=true;else{PTTp=false;aiFerma(true)}}).catch(()=>{});
  const pz=AIR.pezzi;
  clearTimeout(MIC.tm);MIC.tm=setTimeout(()=>aiFerma(),60000)}
 catch(e){MIC.on=false;const n=e&&e.name;micEsito(n==="NotAllowedError"?"bloccato":n==="NotFoundError"?"nessuno":n==="NotReadableError"?"occupato":"errore")}}
function aiFerma(daTasto){if(!MIC.on||AIR.chiusura)return;AIR.chiusura=true;const t=Date.now(),gen=AIR.gen;clearTimeout(MIC.tm);
 setTimeout(()=>{AIR.chiusura=false;MIC.on=false;MIC.fine=Date.now();micBadge("");locFerma();const pz=AIR.pezzi;let mic="";
  try{mic=AIR.flusso.getAudioTracks()[0].label;AIR.src.disconnect();AIR.nodo.disconnect();AIR.ac.close()}catch(e){}aiLascia();
  if(gen!==AIR.gen)return;
  const n=pz.reduce((a,p)=>a+p.length,0);
  if(n<6000||(AIR.picco||0)<0.006){micEsito("niente");return}   /* silenzio: nessuna richiesta inutile */
  micEsito("capito");aiChiedi(base64Di(wavDa(pz,16000)),mic,t,!!daTasto,gen,Math.round((AIR.picco||0)*1000)/1000)},120)}   /* un attimo in più per l'ultima sillaba */
async function aiChiedi(audio,mic,t0,daTasto,gen,picco){let ctl=new AbortController();let id=0,capito="",frasi=[],detto=false,ricevuto=false,finito=false;
 const misura=x=>id?api("/api/radio-ai-misura",Object.assign({id,capito},x)).catch(()=>{}):null;
 /* 14/12: «Ricevuto» dopo 2 s; se la risposta tarda ancora una frase onesta; mai «radio lenta» */
 const filler=setTimeout(()=>{if(!frasi.length&&!finito&&gen===AIR.gen&&AIR.ricevuto){ricevuto=true;aiDici("Ricevuto.",gen,null,AIR.ricevuto)}},2000);
 const filler2=setTimeout(()=>{if(!frasi.length&&!finito&&gen===AIR.gen)aiDici("Un attimo, ci sto lavorando.",gen,null,AIR.attimo||undefined)},7000);
 const ferma=()=>{clearTimeout(filler);clearTimeout(filler2)};
 /* risposta dai dati locali con il testo del riconoscimento del browser: semplice=subito senza IA, salva=quando l'IA non risponde */
 const fissaDaBrowser=async salva=>{if(finito&&!salva||frasi.length||gen!==AIR.gen||!AIR.alt||!AIR.alt.length)return false;
  const s=VOCE.scegli(AIR.alt);if(!s||APPUNTO_RX.test(s.testo)||(salva&&s.conf&&s.conf<0.5))return false;if(!salva&&!(s.k&&domandaSemplice(s)))return false;
  if(!salva){if(AIR.fissa===s.testo)return false;AIR.fissa=s.testo}
  const rf=await rispostaFissa(s.testo,"browser");if(!rf||finito&&!salva||frasi.length||gen!==AIR.gen)return false;
  finito=true;capito=s.testo;ferma();rispondiVoce(rf);misura({comando:true});try{ctl.abort()}catch(e){}return true};
 const dalLocale=salva=>{if(!salva){fissaDaBrowser(false);return false}
  if(finito&&!salva||frasi.length||gen!==AIR.gen||!AIR.alt||!AIR.alt.length)return false;
  const s=VOCE.scegli(AIR.alt);if(!s||APPUNTO_RX.test(s.testo)||(s.conf&&s.conf<0.5))return false;
  if(!comandiVoce(s.testo,true))return false;
  finito=true;capito=s.testo;ferma();misura({comando:true});try{ctl.abort()}catch(e){}return true};
 AIR.altCb=()=>dalLocale(false);
 const guasto=c=>{ferma();if(gen!==AIR.gen)return;if(c==="niente"){bip(740,70);return}if(dalLocale(true))return;
  fissaDaBrowser(true).then(ok=>{if(!ok&&gen===AIR.gen)aiDici(c==="chiave"?"La chiave Gemini non va, controllala nelle impostazioni.":"Non sono riuscito a risponderti. Riprova tra poco.",gen)})};
 const evento=ev=>{if(gen!==AIR.gen)return;
  if(ev.id)id=ev.id;
  else if(ev.bip){ferma();finito=true;bip(740,70)}
  else if(ev.appunto||ev.appunto_no){ferma();finito=true;try{bipAppunto(!ev.appunto_no)}catch(e){}try{if(ev.appunto&&ev.appunto.scritta)scrittaNota(ev.appunto.scritta)}catch(e){}}      /* g01: appunto segnato = bip corto (livello Muto), appunto non segnato = bip basso */
  else if(ev.capito!=null){capito=ev.capito;if(capito&&comandiVoce(capito,true)){ferma();finito=true;misura({comando:true});ctl.abort()}}
  else if(ev.frase){ferma();frasi.push(ev.frase);emetti.ultimo=Date.now();
   aiDici(ev.frase,gen,()=>{if(!detto){detto=true;misura({ms:Date.now()-t0,tasto:daTasto,ricevuto})}})}
  else if(ev.fine){finito=true;ferma();const t=frasi.join(" ");if(t){ING.msgs.unshift({t:new Date(),testo:t});if(ING.msgs.length>30)ING.msgs.length=30}
   const c=$("radioBoxCard");if(c){c.hidden=!ev.fine.box;$("radioBoxTxt").textContent=ev.fine.box||""}if(schermo==="pista")disegnaBox()}
  else if(ev.errore){finito=true;guasto(ev.errore)}};
 const tm=setTimeout(()=>{try{ctl.abort()}catch(e){}},28000);
 try{dalLocale(false);
  for(let prova=1;!finito;prova++){
   try{const r=await fetch("/api/radio-ai",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({audio,mic,picco}),signal:ctl.signal});
    const l=r.body.getReader(),dec=new TextDecoder();let resto="";
    for(;;){const{value,done}=await l.read();if(done)break;resto+=dec.decode(value,{stream:true});let i;while((i=resto.indexOf("\n"))>=0){const riga=resto.slice(0,i);resto=resto.slice(i+1);if(riga.trim())evento(JSON.parse(riga))}}
    if(!finito&&!frasi.length)throw 0;break}
   catch(e){if(finito||gen!==AIR.gen||frasi.length)break;
    /* secondo tentativo automatico (una sola volta, se è passato poco): Otto non deve ripetere la frase */
    if(prova<2&&Date.now()-t0<9000){ctl=new AbortController();await new Promise(r=>setTimeout(r,400));continue}
    finito=true;guasto("occupato");break}}}
 finally{AIR.altCb=null;clearTimeout(tm);ferma()}}
/* 10/12: «ripeti per favore», «repeti», «ho chiesto di ripetere», «non ho capito cosa hai detto prima» = ridici l'ultimo messaggio */
function VUOLE_RIPETI(cm){cm=String(cm||"").replace(/^(no |ma |e |si )+/,"");return cm.split(" ").length<=9&&(/^(ripet\w*|repet\w*|ridill\w*|ridic\w*|ridire|dillo (di nuovo|ancora|un altra volta)|puoi (ripetere|ridirlo)|come hai detto|cosa hai detto|che hai detto|non ho sentito|ho chiesto (a te )?di ripetere)\b/.test(cm)||/^(come|scusa|scusami|eh|prego|cosa|che)$/.test(cm)||/^non ho (sentito|capito) (cosa|quello che|che) hai detto\b/.test(cm))}
/* Comandi al programma (non domande per l'ingegnere). stretto = frase intera, per non scambiare «controllo di trazione» per «controllo». */
function comandiVoce(testo,stretto){let cm=VOCE.normalizza(testo).replace(/^(puoi |potresti |mi |per favore )+/,"").replace(/^aprire\b/,"apri").replace(/^mostrar(e|mi)\b/,"mostra");
 if(/\b(personalizz\w*|modific\w*|cambi\w*)\b.*\b(dashboard|cruscotto)\b/.test(cm))cm="apri crusc";
 else if(/\bmodalita guida$|^(apri|mostra|vai)\b.*\b(dashboard|cruscotto)$/.test(cm))cm="apri guida";
 if(window.daFareVoce&&window.daFareVoce(cm))return true;
 if(window.ipVoce&&window.ipVoce(cm))return true;      /* c01: «tempi», «telemetria», «guida» quando In pista e' aperta */
 if(LIM.att){if(/\b(si|ok|autorizzo|va bene|certo|procedi)\b/.test(cm)){LIM.att(true);return true}if(/\b(no|non|annulla|stop|basta)\b/.test(cm)){LIM.att(false);return true}}
 if(window.tutorVoce&&window.tutorVoce(cm,stretto))return true;
 if(!stretto&&window.guidaVoce&&window.guidaVoce(cm))return true;      /* q30: «come mi collego», «cosa devo fare» (nei menu), «che sessione è» */
 if(stretto){
  if(VUOLE_RIPETI(cm)){const m=ING.msgs[0];if(m)rispondiVoce(m.testo.replace(/^\s+/,""));return !!m}
  if(/^(ok|va bene|chiudi|capito|avanti|continua|vai avanti|ok avanti|ok vai)$/.test(cm))return okSchede();
  /* 14/12: «stop» da solo = smetti di parlare adesso (i consigli si spengono con «stop consigli») */
  if(/^(stop|basta|fermo|ferma|ferma tutto|zitto|stai zitto|silenzio|basta cosi|ok stop|ok basta)$/.test(cm)){zittisci();rispondiVoce("Ok.");return true}
  if(/^(controllo|sono pronto|tutto pronto|tutto a posto)$/.test(cm))return comandiProgramma(cm);
  if(typeof AllenaTemaVoce==='function'&&AllenaTemaVoce(cm))return comandiProgramma(cm);
  /* «lavoriamo su...» ma non so su cosa: conferma brevissima invece di rispondere a caso */
  if(/^(lavoriamo|lavorare|allen\w*|concentriamoci|passiamo)\b/.test(cm)&&cm.split(" ").length<=7&&!/\bconsigli\b/.test(cm)){rispondiVoce("Su cosa lavoriamo? Passo gara, giro veloce o imparare a guidare?");return true}
  if(/^(stop|senza|zero) (ai )?consigli\b/.test(cm))return comandiProgramma(cm);
  if(!/^(apri|vai|mostra|schermata|portami|correggi|regola|aggiusta|sistema|imposta|assegna|configura|alza il volume|aumenta il volume|volume|parla|parli|zitto|silenzio|fatto|funziona|non funziona|salta|coach|riepilogo|com e andata|consigli|niente consigli|basta consigli|spegni i consigli|accendi i consigli|dammi i consigli|metti i consigli)\b/.test(cm))return false;
  if(cm.split(" ").length>6)return false}
 else if(/^(ok|va bene|chiudi|capito|avanti|continua)\b/.test(cm)&&okSchede())return true;
 return comandiProgramma(cm)}
function micInizia(){if(ST.radio_ai&&navigator.mediaDevices){aiInizia();return}const R=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!R){micBadge("Microfono non disponibile","err",4000);micEsito("voce");return}
 if(MIC.on||Date.now()-MIC.fine<300)return;
 MIC.alt=[];MIC.err=null;MIC.t0=Date.now();MIC.annulla=false;
 try{const rec=new R();rec.lang="it-IT";rec.continuous=false;rec.interimResults=true;rec.maxAlternatives=3;MIC.rec=rec;
  rec.onstart=()=>{micEsito("ascolto");micBadge("🎤 TI ASCOLTO","on");const b=$("ingMic");if(b)b.textContent="⏹"};
  rec.onresult=ev=>{const r=ev.results[ev.results.length-1];if(!r)return;const a=[];for(let i=0;i<r.length;i++)a.push({t:r[i].transcript,c:r[i].confidence||0});MIC.alt=a};
  rec.onerror=ev=>{MIC.err=ev.error};
  rec.onend=()=>{clearTimeout(MIC.tm);MIC.on=false;MIC.fine=Date.now();MIC.rec=null;const b=$("ingMic");if(b)b.textContent="🎤";try{micElabora()}catch(e){micBadge("")}};
  MIC.on=true;rec.start();
  clearTimeout(MIC.tm);MIC.tm=setTimeout(micFerma,12000)}
 catch(x){MIC.on=false;MIC.rec=null;micBadge("Microfono non parte","err",4000);micEsito("non_parte")}}
function micFerma(){if(MIC.on&&!MIC.rec){if(Date.now()-MIC.t0<500){AIR.stop="tocco";AIR.tocco&&AIR.tocco()}else aiFerma();return}if(!MIC.rec)return;try{MIC.rec.stop()}catch(e){try{MIC.rec.abort()}catch(x){}}}
function micElabora(){micBadge("");if(MIC.annulla){MIC.annulla=false;micEsito("annullato");return}
 const e=MIC.err;if(e&&e!=="no-speech"&&e!=="aborted"){micEsito({"not-allowed":"bloccato","service-not-allowed":"voce","language-not-supported":"voce","audio-capture":"occupato",network:"rete"}[e]||"errore");micBadge(e==="not-allowed"||e==="service-not-allowed"?"Microfono bloccato":e==="audio-capture"?"Nessun microfono":e==="network"?"Voce: manca internet":"Microfono: errore","err",4000);return}
 const s=VOCE.scegli(MIC.alt);if(!s||(s.conf&&s.conf<0.35)){micEsito("niente");return}
 micEsito("capito");
 if(s.k&&!LIM.att){const r=rispostaVoce(s.k,VOCE.normalizza(s.testo));if(r)rispondiVoce(r);return}
 if(comandiVoce(s.testo,false))return;
 if(VOCE.parole(s.testo)<2||(s.conf&&s.conf<0.5))return;
 if(!ST.in_box&&(ST.velocita||0)>20){rispondiVoce(window.tutorNonCapito?tutorNonCapito(s.testo):"Non ho capito.");return}
 chiediIng(s.testo)}
function comandiProgramma(cm){
 if(typeof prepostVoce==="function"&&prepostVoce(cm))return true;      /* q29b: «giro guidato», «checklist», «riassunto», «obiettivo di tempo» */
 const NAVV={crusc:"crusc",personalizza:"crusc",pronto:"pronto",controllo:"pronto",comandi:"comandi",guida:"guida",sessioni:"sessioni",box:"setup",richieste:"richieste",aiuto:"aiuto",impostazioni:"impostazioni",giochi:"giochi",percorso:"carriera",carriera:"carriera",corso:"corso",adesso:"adesso",pista:"pista",community:"community",gare:"community",calendario:"community",volante:"volante"};
 const mn=cm.match(/\b(apri|vai|mostra|schermata|portami)\b.*\b(pronto|comandi|crusc|guida|sessioni|box|richieste|aiuto|impostazioni|giochi|percorso|pista|community|gare|calendario|volante|adesso|corso|carriera)\b/);
 if(mn){const b=document.querySelector('#nav [data-s="'+NAVV[mn[2]]+'"]');if(navVisibile(b)){b.click();rispondiVoce("Ok, "+mn[2]+".")}else rispondiVoce("Non c'è.");return true}
 if(/\b(sono pronto|tutto pronto|tutto a posto|controllo(?! di| della| trazione))\b|\bpronto\b.*\?/.test(cm)){controlliPronto().then(r=>{const ko=r.filter(x=>x.ok===false);rispondiVoce(ko.length?"Manca: "+ko.map(x=>x.t).join(", ")+".":"Tutto pronto.")}).catch(()=>rispondiVoce("Non riesco a controllare."));return true}
 if(/\b(coach|com e andata|come e andata|riepilogo)\b/.test(cm)){if(!ST.in_box&&(ST.velocita||0)>20){rispondiVoce("Dopo la sessione.");return true}api("/api/coach?g="+encodeURIComponent(GSEL||"")).then(j=>rispondiVoce(j.coach?j.coach.righe.slice(0,3).join(" "):"Pochi giri per dirti qualcosa.")).catch(()=>rispondiVoce("Non riesco."));return true}
 if(/\b(imposta|assegna|configura)\b.*\btasti\b/.test(cm)){impostaTasti();return true}
 if(schermo==="richieste"&&/\b(fatto|funziona|non funziona|salta)\b/.test(cm)){const e=/non funziona/.test(cm)?"non_funziona":/salta/.test(cm)?"salta":/funziona/.test(cm)?"funziona":"fatto";const b=document.querySelector('#richLista .rich button[data-e="'+e+'"],#richLista .rich button[data-a="'+e+'"]');if(b){b.click();rispondiVoce("Ok.")}else rispondiVoce("Nessuna richiesta.");return true}
 if(/\b(correggi|sistema|regola|metti a posto|aggiusta)\b.*\bpressioni\b|\bpressioni\b.*\b(correggi|sistema|regola|aggiusta)\b/.test(cm)){api("/api/pressioni-ora",{}).then(j=>{if(!j||!j.ok)return rispondiVoce("Non riesco.");rispondiVoce(j.esito==="fatto"?j.testo:j.esito==="ok"?"Pressioni già giuste.":"Servono più giri puliti.")}).catch(()=>rispondiVoce("Non riesco."));return true}
 if(/\b(volume|voce)\b.*\b(alza|su|piu forte|aumenta)\b|\b(alza|aumenta)\b.*\bvolume\b/.test(cm)){const v=Math.min(1,(+(volIng())||0.8)+0.2);try{localStorage.setItem("simapex_vol",v)}catch(e){}rispondiVoce("Volume alzato.");return true}
 {const tv=typeof AllenaTemaVoce==='function'?AllenaTemaVoce(cm):'';if(tv){scegliTemaVoce(tv);return true}}
 if(/\bconsigli\b/.test(cm)&&!/\bcoach\b/.test(cm)){const spegni=/\b(spent\w*|spegn\w*|basta|niente|no|non|off|stop|senza|zitt\w*)\b/.test(cm);consigliImposta(!spegni);rispondiVoce(spegni?"Ok, niente consigli di guida.":"Ok, consigli di guida accesi.");return true}
 if(/\bzitto\b|\bsilenzio\b/.test(cm)&&window.TUT){TUT.imposta("meno");api("/api/radio-livello",{livello:"muto"}).catch(()=>{});rispondiVoce("Ok, muto. Ti dico solo le cose di sicurezza.");return true}
 return false}
(function(){const b=$("ingMic");if(!b)return;if(!(window.SpeechRecognition||window.webkitSpeechRecognition||navigator.mediaDevices)){b.hidden=true;return}b.onclick=()=>{MIC.on?micFerma():micInizia()}})();
$("ingDom").onkeydown=e=>{if(e.key==="Enter")chiediIng($("ingDom").value)};
setInterval(()=>{try{const c=ST.costo_api;if(c&&$("costoApi")){const e=$("costoApi");e.hidden=c.dollari<0.005;e.textContent="API mese: $"+c.dollari.toFixed(2)+" / "+c.limite.toFixed(0);e.style.color=c.dollari>=c.limite?"#ff4d4d":c.dollari>=c.limite*0.8?"#ffc233":""}}catch(e){}},2000);
setInterval(()=>{try{ingegnere();if(schermo==="pista")disegnaBox();else BOXL=strategia()}catch(e){}},1000);
setInterval(()=>{try{svuotaCoda()}catch(e){}},300);
if(window.speechSynthesis)try{speechSynthesis.getVoices()}catch(e){}



/* ---------- SPOTTER (ACC): macchine vicine ---------- */
function spotter(){const u=ST;if(F1G()||!SPOT.on||!ING.voce||!u.collegato||u.stato_codice!==2||u.in_box){SPOT.prev="";return}
 let dx=false,sx=false;(u.vicini||[]).forEach(c=>{if(Math.abs(c.lon)<=5.5&&Math.abs(c.lat)>=1.2&&Math.abs(c.lat)<=4.5){const dest=SPOT.inv?c.lat<0:c.lat>0;if(dest)dx=true;else sx=true}});
 const k=(dx?"D":"")+(sx?"S":"");
 if(k!==SPOT.prev){if(dx&&sx)parla("spot",k!==SPOT.prev?"Macchine da entrambi i lati.":"",1200,true);else if(dx)parla("spot","Attenzione, macchina a destra.",1200,true);else if(sx)parla("spot","Attenzione, macchina a sinistra.",1200,true);
  else if(SPOT.prev)parla("spotl","Libero.",1200,true);SPOT.prev=k}}


/* ---------- RADIO: tasto sul volante per parlare ---------- */
let PTTp=false,PTTn=null;
function radioPtt(){try{scorciatoie()}catch(e){}try{tastiVolante()}catch(e){}try{telecomando()}catch(e){}const n=ST.ptt_n||0,nuova=PTTn!==null&&n>PTTn;PTTn=n;
 if(nuova){PTTp=true;if(MIC.on){micFerma()}else{AIR.gen++;zittisci();micInizia()}}
 else if(!ST.ptt&&PTTp){PTTp=false;if(Date.now()-MIC.t0>=500)micFerma()/* tocco breve: resta in ascolto e si ferma da solo quando smetti di parlare */}
 if(ST.ptt_tasto&&ST.ptt_tasto<1000&&!$("pttN").value&&document.activeElement!==$("pttN"))$("pttN").value=ST.ptt_tasto;try{const sl=$("pttTast");if(sl&&document.activeElement!==sl)sl.value=ST.ptt_tasto>=1000?String(ST.ptt_tasto):"0"}catch(e){}const el=$("pttSt");if(el&&schermo==="pista"){el.textContent=(ST.ptt_tasto?"Tasto radio: "+(ST.ptt_tasto>=1000?"della tastiera":ST.ptt_tasto)+". ":"Tasto radio non impostato. ")+((ST.ptt_visti||[]).length?"Pulsanti premuti ora: "+ST.ptt_visti.filter(x=>x<1000).join(", ")+".":"")}}
const TASTI_AZ={avanti:"Schermata successiva",indietro:"Schermata precedente",ripeti:"Ripeti l'ultimo messaggio dell'ingegnere",voce:"Voce accesa/spenta",consigli:"Consigli di guida accesi/spenti",ok:"Ok / conferma"};let TC=null,TCnt=0;
function tastiVolante(){const T=ST.tasti||{},C=ST.tasti_conta||{};
 if(TC){for(const a in TASTI_AZ){if((C[a]||0)>(TC[a]||0)){azioneVolante(a)}}}TC=Object.assign({},C);
 const el=$("tastiAz");if(!el||schermo!=="pista")return;const k=JSON.stringify([T,ST.tasti_assegna,C]);if(el.dataset.k===k)return;el.dataset.k=k;
 el.innerHTML=Object.keys(TASTI_AZ).map(a=>`<div class="row"><span style="flex:1">${TASTI_AZ[a]}: <b>${ST.tasti_assegna===a?"premi il tasto sul volante…":(T[a]?"tasto "+T[a]+" (visto "+(C[a]||0)+" volte)":"non assegnato")}</b></span><button data-az="${a}">Assegna</button>${T[a]?`<button data-azt="${a}">Togli</button>`:""}</div>`).join("")}
let SC=null;
function scorciatoie(){const C=ST.scorciatoie;if(!C)return;const P=$("tastiP");if(P){const on=!!ST.tastiera_attiva;P.textContent="Tasti "+(on?"ACCESI":"SPENTI")+" (Maiusc)";P.classList.toggle("on",on)}if(SC){for(const a in C){if(C[a]>(SC[a]||0))azioneScorciatoia(a)}}SC=Object.assign({},C)}
function azioneScorciatoia(a){
 if(a==="tastiera"){const on=!!ST.tastiera_attiva;bip(on?1200:500,120);try{speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(on?"Tasti accesi":"Tasti spenti"),{lang:"it-IT"}))}catch(e){}return}
 if(a==="avanti"||a==="indietro")return azioneVolante(a);
 if(a==="richieste"){if(!$("novita").hidden)$("novOk").click();const b=$("navRich");if(b)b.click();return}
 if(a!=="conferma"&&a!=="ignora")return;
 const si=a==="conferma",lim=$(si?"limSi":"limNo");if(lim){lim.click();return}
 if(okSchede())return;
 if(schermo==="dafare"&&window.daFareTasto){window.daFareTasto(si);bip(si?1200:600,80);return}
 if(schermo==="volante"&&volantePag){volantePag(si);return}
 if(schermo==="richieste"){const b=document.querySelector('#richLista .rich button[data-a="'+(si?"fatto":"salta")+'"],#richLista .rich button[data-e="'+(si?"non_funziona":"no")+'"]');if(b){b.click();bip(si?1200:600,80)}return}
 if(!si){try{speechSynthesis.cancel()}catch(e){}try{if(parlaPot.src){parlaPot.src.stop();parlaPot.fine=0}}catch(e){}$("radioTxt").hidden=true;bip(600,80)}}
function okSchede(){const nv=$("novita");if(nv&&!nv.hidden){$("novOk").click();return true}const sc=document.querySelector("#s-"+schermo+" .scheda button");if(sc){sc.click();return true}return false}
function azioneVolante(a){
 /* ai box con l'ingegnere in attesa: Avanti = frase dopo, Ripeti = ridici, Voce = stop (0.79). «stop» arriva anche dal telefono */
 if(a==="stop"){if(window.annDi)annDi("stop");else zittisci();return}
 if(window.annDi&&(annAttivo()||FINE.p)&&((a==="avanti"&&annDi(annAttivo()?"avanti":"consiglio"))||(a==="ripeti"&&annDi("ripeti"))||(a==="voce"&&ANN.detta&&annDi("stop"))))return;
 if(a==="ok"){if(!okSchede()){if(schermo==="dafare"&&window.daFareTasto){window.daFareTasto(true);return}const b=document.querySelector("#s-"+schermo+" #prontoRiprova");if(schermo==="pronto"&&b)b.click()}return}
 if((a==="avanti"||a==="indietro")&&okSchede())return;
 if(a==="avanti"||a==="indietro"){const B=navVisibili(),i=B.findIndex(b=>b.dataset.s===schermo),n=B[(i+(a==="avanti"?1:B.length-1))%B.length];if(n)n.click()}
 else if(a==="ripeti"){const m=ING.msgs[0];if(m){const v=ING.voce;ING.voce=true;try{speechSynthesis.cancel()}catch(e){}emetti(m.testo.replace(/^\s+/,""),true);ING.voce=v}}
 else if(a==="consigli"){const on=!consigliOn();consigliImposta(on);bip(on?1200:600,80);rispondiVoce(on?"Consigli accesi.":"Consigli spenti.")}
 else if(a==="voce"){ING.voce=!ING.voce;$("ingVoce").checked=ING.voce;try{localStorage.setItem("simapex_voce",ING.voce?"1":"0")}catch(x){}bip(ING.voce?1200:600,80)}}
$("tastiAz").onclick=async e=>{const b=e.target.closest("button");if(!b)return;try{if(b.dataset.az)await api("/api/tasti",{azione:b.dataset.az});else if(b.dataset.azt)await api("/api/tasti",{azione:b.dataset.azt,togli:1})}catch(x){}};
$("pttSalva").onclick=async()=>{try{await api("/api/ptt",{tasto:+$("pttN").value||0});$("pttSt").textContent="Salvato."}catch(e){}};
if($("pttTast"))$("pttTast").onchange=async e=>{try{await api("/api/ptt",{tasto:+e.target.value||0});$("pttN").value=e.target.value>0?"":"";$("pttSt").textContent="Salvato."}catch(x){}};
$("ingFreq").value=ING.freq;$("ingFreq").onchange=e=>{ING.freq=e.target.value;try{localStorage.setItem("simapex_freq2",ING.freq)}catch(x){}};

async function f1Chiedi(modo){if(!ST.setup_f1){$("assMsg").textContent="Non vedo ancora il tuo setup: apri F1 25 ed entra in pista (o ai box).";return}
 $("assMsg").textContent="La squadra sta guardando il tuo setup (anche un minuto per quello base)...";$("assRis").innerHTML="";let j;
 ricordaSens(modo);try{j=await api("/api/assistente/f1",{sensazioni:$("assSens").value,modo})}catch(e){$("assMsg").textContent="Il programma non risponde.";return}
 if(!j.ok){$("assMsg").textContent="Non riuscito: "+j.errore;return}
 $("assMsg").textContent="";F1P=j;if(j.modifiche&&j.modifiche.length)$("assSens").value="";disegnaF1();giroQuaderno()}
let F1P=null;
function disegnaF1(){const j=F1P;if(!j)return;const S=ST.setup_f1||{};
 let h=`<div class="card"><b>${esc(j.problema||"Proposta")}</b><p class="mu">${esc(j.spiegazione||"")}</p>`;
 if(j.modifiche.length){h+="<p><b>Cambia questi valori nel gioco (Setup della macchina):</b></p><table><tr><th>Parametro</th><th>Ora</th><th></th><th>Metti</th><th>Perché</th></tr>"+j.modifiche.map(m=>{const att=S[m.parametro],fatto=att!=null&&Math.abs(att-m.a)<=0.051;return `<tr><td>${esc(m.parametro)}</td><td>${m.da}</td><td>→</td><td><b>${m.a}</b> ${fatto?'<span class="mig">✓ fatto</span>':""}</td><td>${esc(m.motivo)}</td></tr>`}).join("")+"</table>";
  h+=`<p class="mu">${esc(j.cosa_aspettarsi||"")}</p><p class="mu">Quando i valori nel gioco coincidono il programma lo vede da solo. Dopo almeno 4 giri puliti dice se è andato meglio, uguale o peggio.</p>`}
 else h+=`<p>Nessuna modifica proposta.</p><p class="mu">${esc(j.cosa_aspettarsi||"")}</p>`;
 if((j.suggerimenti_pilota||[]).length)h+="<p><b>Da decidere tu (ABS, controllo trazione, mappa motore):</b></p><ul>"+j.suggerimenti_pilota.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>";
 $("assRis").innerHTML=h+"</div>"}
$("f1Base").onclick=()=>f1Chiedi("base");$("f1Vai").onclick=()=>f1Chiedi("migliora");
setInterval(()=>{try{if(F1P&&schermo==="setup")disegnaF1()}catch(e){}},2000);
/* ---------- PIANO PER LA SESSIONE (Box) ---------- */
let PN={auto:true};
function passoMs(){const ok=x=>x>0&&x<36000000;return ok(ST.miglior_giro_ms)?ST.miglior_giro_ms:ok(ST.ultimo_giro_ms)?ST.ultimo_giro_ms:ok(ST.passo_storico_ms)?ST.passo_storico_ms:0}
function datiAuto(){const u=ST;if(!u.collegato)return null;const tipo=u.sessione===2?2:u.sessione===0?0:u.sessione>=1?1:2;
 let giri=u.giri_totali||0;if(!giri&&u.tempo_rimasto_s&&passoMs())giri=Math.ceil(u.tempo_rimasto_s/(passoMs()*(tipo===2?1.03:1)/1000))+(tipo===2?1:0);
 if(!giri)giri=tipo===1?4:tipo===0?8:10;return{tipo,giri}}
function sincPiano(){if(!PN.auto)return;const a=datiAuto();if(!a)return;if(document.activeElement&&/^pn/.test(document.activeElement.id||""))return;
 $("pnTipo").value=String(a.tipo);$("pnGiri").value=String(a.giri);if(ST.tempo_rimasto_s>0)$("pnMin").value=String(Math.round(ST.tempo_rimasto_s/60));else if(passoMs())$("pnMin").value=String(Math.max(1,Math.round(a.giri*passoMs()/60000)));if(ST.consumo_giro)$("pnCons").value=String(+ST.consumo_giro.toFixed(2));$("pnNota").textContent="Dati presi dal gioco: "+({0:"prove libere",1:"qualifica",2:"gara"}[a.tipo])+", "+a.giri+" giri"+($("pnMin").value?" (circa "+$("pnMin").value+" minuti)":"")+(ST.giri_totali||ST.tempo_rimasto_s?"":" (stimati: la sessione non li dice)")+(ST.consumo_giro?", consumo "+ST.consumo_giro.toFixed(2)+" a giro (misurato)":", consumo ancora sconosciuto: dopo qualche giro lo imposto io")+". Se vuoi cambiare, modifica i campi."; disegnaPiano(pianoLocale())}
function pianoLocale(){const tipo=+$("pnTipo").value,giri=Math.max(1,+$("pnGiri").value||1),F=F1G(),U=F?"kg":"L",L=[];
 const inp=parseFloat($("pnCons").value),cons=inp>0?inp:(ST.consumo_giro||null),tg=ST.temp_asfalto;
 const nome={0:"Prove libere",1:"Qualifica",2:"Gara"}[tipo];
 L.push({t:"Sessione",v:nome+", "+giri+" giri"+(ST.pista?" a "+bello(ST.pista):"")+(ST.auto?" con "+bello(ST.auto):"")+"."});
 // carburante
 if(cons){const marg=tipo===1?0.7:1.0,carico=(giri+marg)*cons;
  L.push({t:"Carburante",v:"Carica circa "+carico.toFixed(F?1:0)+" "+U+" ("+giri+" giri × "+cons.toFixed(2)+" "+U+" + margine di sicurezza). "+(tipo===1?"In qualifica meno benzina vuol dire più velocità: non caricare oltre il necessario. ":tipo===2?"In gara aggiungi qualcosa se pensi di attaccare molto. ":"")+"Controlla che entri nel serbatoio."})}
 else L.push({t:"Carburante",v:"Non conosco ancora il consumo di questa auto su questa pista. Fai 3 giri puliti (o scrivilo tu qui sopra) e te lo calcolo; per ora parti con più carburante del necessario."});
 // gomme
 if(F){const hot=tg!=null&&tg>=38;let g;
  if(tipo===1)g="Morbida, nuova. Una o due uscite brevi.";
  else if(tipo===0)g="Gomme usate della mescola che userai in gara, per non sprecare quelle nuove.";
  else if(giri<=12)g=(hot?"Media":"Morbida")+" nuova: la gara è corta, una sola sosta non serve.";
  else if(giri<=30)g=(hot?"Dura":"Media")+" nuova, poi "+(hot?"media":"dura")+" alla sosta (circa al giro "+Math.round(giri*0.45)+").";
  else g="Partenza con "+(hot?"dura":"media")+", sosta intorno al giro "+Math.round(giri*0.35)+" e ripartenza con "+(hot?"dura":"media")+"; valuta una seconda sosta.";
  L.push({t:"Gomme",v:g+(tg!=null?" Asfalto a "+Math.round(tg)+" °C"+(hot?": caldo, meglio una mescola più dura.":"."):"")+" (Consiglio di massima: controlla le mescole permesse nel gioco.)"})}
 else if(LMUG())L.push({t:"Gomme",v:(tipo===1?"Gomme nuove: un giro di lancio per scaldarle, poi il giro buono.":tipo===0?"Gomme usate se le hai; i primi 2 giri servono a scaldarle (guarda i colori nella Guida).":"Gomme nuove; nei primi 2 giri niente attacchi, sono fredde.")+" Le pressioni si cambiano nel garage del gioco: se le gomme diventano rosse (troppo calde) chiedi un consiglio in «Box»."+(giri>25?" Gara lunga: pianifica una sosta.":"")});
 else L.push({t:"Gomme",v:(tipo===1?"Gomme nuove da asciutto: scaldale con un giro di lancio, poi giro buono.":tipo===0?"Gomme usate se le hai (risparmi quelle nuove) e pressioni di partenza da setup; dopo 3 giri correggile con «Correggi le pressioni».":"Gomme nuove con le pressioni a freddo del setup; a caldo devono stare tra 26,4 e 27,0 psi.")+(giri>25?" Gara lunga: pianifica una sosta con cambio gomme e carburante.":"")});
 // mappa motore
 const mc=MAPPE&&MAPPE.mappa_giri_costanti,mS=MAPPE&&MAPPE.mappa_spinta;
 if(LMUG()){if(ST.energia_virtuale>0)L.push({t:"Energia",v:"La tua auto ha l'energia virtuale (ora "+Math.round(ST.energia_virtuale)+"%): deve bastare fino alla fine come il carburante. Se cala troppo in fretta, alza il piede un attimo prima delle frenate."})}
 else L.push({t:"Mappa motore",v:(tipo===1?(mS?"Mappa "+mS+" (spinta)":"quella di spinta"):(mc?"Mappa "+mc+" (passo costante)":"quella di passo costante"))+(tipo===2&&mS?"; "+mS+" solo per gli attacchi":"")+(MAPPE?"":" (apri la scheda Percorso per le note sulla mappa di questa auto)")+". La cambi tu, io ti ricordo quando."});
 // come guidare
 L.push({t:"Piano di guida",v:tipo===0?"Primi 2 giri per scaldare, poi almeno 5 giri puliti allo stesso ritmo: così misuro consumo e passo. Poi qualche giro al limite per provare i blocchi.":tipo===1?"Giro di lancio, giro buono, giro di rientro. Se le gomme sono ancora in temperatura puoi fare un secondo giro buono.":"Giri iniziali puliti e senza rischi, poi ritmo costante. Ti dico io quando spingere e quando risparmiare."});
 return L}
function disegnaPiano(L,extra){$("pnRis").innerHTML=L.map(x=>`<div><b>${esc(x.t)}:</b> ${esc(x.v)}</div>`).join("")+(extra?`<div style="margin-top:.5em"><b>La squadra dice:</b> ${esc(extra)}</div>`:"")}
$("pnCalcola").onclick=()=>disegnaPiano(pianoLocale());
$("pnMin").addEventListener("input",()=>{const m=parseFloat($("pnMin").value),p=passoMs();if(m>0&&p)$("pnGiri").value=String(Math.max(1,Math.ceil(m*60000/p)))});
$("pnGiri").addEventListener("input",()=>{const g=parseFloat($("pnGiri").value),p=passoMs();if(g>0&&p)$("pnMin").value=String(Math.max(1,Math.round(g*p/60000)))});
["pnTipo","pnGiri","pnCons","pnMin"].forEach(i=>$(i).addEventListener("input",()=>{PN.auto=false;$("pnNota").textContent="Dati modificati da te.";$("pnAuto").hidden=false}));
$("pnAuto").onclick=()=>{PN.auto=true;$("pnAuto").hidden=true;sincPiano()};
setInterval(()=>{try{if(schermo==="brief"){sincPiano();disegnaBrief();disegnaProgramma()}if(schermo==="setup")disegnaLmuGomme()}catch(e){}},3000);
$("pnClaude").onclick=async()=>{const L=pianoLocale();disegnaPiano(L);$("pnRis").insertAdjacentHTML("beforeend",'<div class="mu" id="pnAtt">La squadra sta ragionando...</div>');
 try{const d=Object.assign({},ST);delete d.funzioni;const dom="Sono ai box e devo fare: "+L[0].v+" Questo è il piano base calcolato dal programma:\n"+L.slice(1).map(x=>x.t+": "+x.v).join("\n")+"\nDammi il piano finale in al massimo 6 righe brevi, una per voce: carburante, gomme (nuove o usate, mescola), mappa motore, quando spingere e quando risparmiare. Correggi il piano base se serve.";
  const j=await api("/api/ingegnere",{domanda:dom,dati:d,piano:true});const a=$("pnAtt");if(a)a.remove();
  if(j.ok)disegnaPiano(L,j.risposta);else $("pnRis").insertAdjacentHTML("beforeend",'<div class="st ko">Non riesco a chiedere alla squadra: '+esc(j.errore)+"</div>")}catch(e){const a=$("pnAtt");if(a)a.remove()}};

/* ---------- invio a Claude ---------- */
function istantanea(){const u=ST;return {collegato:u.collegato,auto:u.auto,pista:u.pista,velocita:u.velocita,marcia:u.marcia,giri_motore:u.giri_motore,carburante:u.carburante,pressioni:u.pressioni,temp_gomme:u.temp_gomme,ultimo_giro:u.ultimo_giro,miglior_giro:u.miglior_giro,delta_ms:u.delta_ms}}
let ASSST=[];try{ASSST=JSON.parse(localStorage.getItem("simapex_ass_storia")||"[]")}catch(e){}
function ricordaSens(modo){const t=($("assSens").value||"").trim();if(!t)return;ASSST.push(Object.assign({ora:new Date().toISOString(),modo:modo||"",testo:t},window.contestoSes?contestoSes():{}));if(window.salvaCommento)salvaCommento(t);ASSST=ASSST.slice(-15);try{localStorage.setItem("simapex_ass_storia",JSON.stringify(ASSST))}catch(e){}}
function raccogli(){return {setup_commenti:ASSST.slice(-8),setup_commento_attuale:($("assSens")||{}).value||"",telecomando_log:TL.slice(-40),ora:new Date().toISOString(),versione:$("ver").textContent,auto:statoAuto(),commento_generale:(FUN.generale||{}).n||"",prove:Object.keys(FUN).filter(k=>k!=="generale").map(k=>{const x=FUN[k]||{};return {id:k,stato:x.s==="ok"?"funziona":x.s==="ko"?"non funziona":"non provata",nota:x.n||"",dati_al_momento:null}})}}
let tAuto=null;function autoInvia(){if(!ST.invio_configurato)return;clearTimeout(tAuto);tAuto=setTimeout(async()=>{try{const p=raccogli();p.automatico=true;p.istantanea=istantanea();const j=await api("/api/invia",p);if($("invioSt"))$("invioSt").textContent=j.ok?"Inviato a Claude da solo alle "+new Date().toLocaleTimeString("it-IT"):"Invio non riuscito: "+j.errore}catch(e){}},4000)}
$("invia").onclick=async()=>{if(!ST.invio_configurato){$("copiato").textContent="Prima serve la chiave di accesso (qui sopra).";return}
 $("copiato").textContent="Invio in corso...";try{const j=await api("/api/invia",raccogli());$("copiato").textContent=j.ok?"Inviato a Claude. Scrivi «controlla» nella chat.":"Invio non riuscito: "+j.errore}catch(e){$("copiato").textContent="Invio non riuscito: il programma non risponde."}};
$("salvaChiave").onclick=async()=>{const v=$("chiave").value.trim();if(!v){$("chiaveMsg").textContent="Incolla prima la chiave.";return}
 try{const j=await api("/api/chiave",{token:v});if(j.ok){$("chiave").value="";ST.invio_configurato=true;$("chiaveMsg").textContent="Chiave salvata."}else $("chiaveMsg").textContent=j.errore}catch(e){$("chiaveMsg").textContent="Non sono riuscito a salvare."}};
function aggiornaClaudeSt(){$("claudeSt").textContent=ST.claude_configurato?"Chiave salvata su questo PC. Tocca Prova per controllare che funzioni.":"Non collegato. Incolla qui la chiave che inizia con sk-ant- (resta solo su questo PC)."}
$("claudeSalva").onclick=async()=>{const v=$("claudeChiave").value.trim();if(!v){$("claudeMsg").textContent="Incolla prima la chiave.";return}
 try{const j=await api("/api/claude-chiave",{chiave:v});if(j.ok){$("claudeChiave").value="";ST.claude_configurato=true;aggiornaClaudeSt();$("claudeMsg").textContent="Chiave salvata. Ora tocca Prova."}else $("claudeMsg").textContent=j.errore}catch(e){$("claudeMsg").textContent="Non sono riuscito a salvare."}};
function aggiornaMotore(){const g=ST.motore==="gemini";$("motoreSt").textContent=(g?"In uso: Gemini (gratis). ":"In uso: Claude. ")+(ST.gemini_configurato?"Chiave Gemini salvata: puoi passare da uno all'altro quando vuoi.":"Per usare Gemini serve prima la sua chiave.");$("motoreClaude").className=g?"":"pri";$("motoreGemini").className=g?"pri":""}
async function scegliMotore(m){try{const j=await api("/api/motore",{motore:m});if(j.ok){ST.motore=j.motore;aggiornaMotore();$("motoreMsg").textContent=j.motore==="gemini"?"Ora i consigli li dà Gemini. Tocca Prova qui sopra per controllare.":"Tornato a Claude."}else $("motoreMsg").textContent=j.errore}catch(e){$("motoreMsg").textContent="Il programma non risponde."}}
$("motoreClaude").onclick=()=>scegliMotore("claude");$("motoreGemini").onclick=()=>scegliMotore("gemini");
$("geminiSalva").onclick=async()=>{const v=$("geminiChiave").value.trim();if(!v){$("motoreMsg").textContent="Incolla prima la chiave.";return}
 try{const j=await api("/api/gemini-chiave",{chiave:v});if(j.ok){$("geminiChiave").value="";ST.gemini_configurato=true;aggiornaMotore();$("motoreMsg").textContent=j.prova_ok?"Chiave salvata e provata: Gemini funziona e risponde: "+j.prova+" Il motore resta quello di prima finché non tocchi Gemini.":"Chiave salvata. "+j.prova}else $("motoreMsg").textContent=j.errore}catch(e){$("motoreMsg").textContent="Non sono riuscito a salvare."}};
$("claudeProva").onclick=async()=>{$("claudeMsg").textContent="Sto chiamando Claude...";try{const j=await api("/api/claude-prova",{});$("claudeMsg").textContent=j.ok?"Funziona! Claude risponde: "+j.risposta:"Non funziona: "+j.errore}catch(e){$("claudeMsg").textContent="Il programma non risponde."}};
async function controllaAgg(){try{const j=await api("/api/aggiornamenti");if(j.disponibile){$("aggv").textContent="v"+j.ultima;$("agg").hidden=false;$("aggb").onclick=()=>window.open(j.scarica,"_blank")}}catch(e){}}
if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(()=>{})}

costruisciGomme();applicaGioco();
giro();giroSetup();controllaAgg();
setInterval(()=>{fetch('/api/vivo').catch(()=>{})},20000);setInterval(giro,200);setInterval(giroMappe,2000);setInterval(giroSetup,5000);setInterval(controllaAgg,3600000);
setInterval(()=>{if(schermo==="sessioni")giroSessioni();if(schermo==="setup")giroQuaderno();aggiornaClaudeSt();aggiornaMotore()},5000);

// Telecomando a tastiera (frecce, Invio, Cancella; si accende con Bloc Maiusc): contorno arancione che si muove come col mouse
let TE=null,TEsel=null,TEmod=false;const TL=[];
const teNome=e=>e?((e.id?"#"+e.id+" ":"")+(e.dataset&&e.dataset.s?"["+e.dataset.s+"] ":"")+(e.textContent||e.value||e.tagName).trim().slice(0,30)):"-";
const teXY=e=>{if(!e)return null;const r=e.getBoundingClientRect();return [Math.round(r.left+r.width/2),Math.round(r.top+r.height/2)]};
function teElementi(){const nv=document.getElementById("novOk");if(nv&&!document.getElementById("novita").hidden)return [nv];const sc=document.getElementById("s-"+schermo);const a=[$("menuBtn")];if(menuAperto())a.push(...document.querySelectorAll("#nav button"));
 else if(sc)a.push(...sc.querySelectorAll("button,input:not([type=hidden]),select,textarea,.sess,summary,a[href]"));
 return a.filter(e=>e.offsetParent!==null&&!e.disabled&&getComputedStyle(e).visibility!=="hidden")}
function teSegna(e){document.querySelectorAll(".tele").forEach(x=>x.classList.remove("tele"));TEsel=e;TEmod=false;if(e){e.classList.add("tele");e.scrollIntoView({block:"center",behavior:"smooth"})}}
let teT=null;
function teAuto(e){clearTimeout(teT);if(e&&e.matches(".sess"))teT=setTimeout(()=>{if(TEsel===e)e.click()},300)}
function teDir(d){const L=teElementi();if(!L.length)return;if(!TEsel||!document.contains(TEsel)||L.indexOf(TEsel)<0){teSegna(L[0]);return}
 const r=TEsel.getBoundingClientRect(),cx=r.left+r.width/2,cy=r.top+r.height/2;let best=null,bs=1e9;
 for(const e of L){if(e===TEsel)continue;const q=e.getBoundingClientRect(),x=q.left+q.width/2-cx,y=q.top+q.height/2-cy;
  const av=d==="giu"?y:d==="su"?-y:d==="dx"?x:-x,la=(d==="giu"||d==="su")?Math.abs(x):Math.abs(y);if(av<=2)continue;const sc=av+la*2.2;if(sc<bs){bs=sc;best=e}}
 if(best){teSegna(best);teAuto(best)}
 else{const i=L.indexOf(TEsel),k=(d==="giu"||d==="dx")?1:-1,n=L[i+k];if(n){teSegna(n);teAuto(n)}}}
function teAzione(n){const da=TEsel;try{teAzione2(n)}finally{TL.push({t:new Date().toLocaleTimeString("it-IT"),tasto:n,da:teNome(da),da_xy:teXY(da),a:teNome(TEsel),a_xy:teXY(TEsel),schermo});if(TL.length>60)TL.shift()}}
function teAzione2(n){
 if(/^[np][1-9]$/.test(n)){const ae=document.activeElement;if(ae&&/^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName))return;const b=navVisibili()[+n[1]-1];if(b){b.click();teSegna(null)}return}
 if(n==="canc")n="indietro";
 if(TEmod&&TEsel){const e=TEsel;if(n==="indietro"||n==="invio"){TEmod=false;e.classList.remove("tele-mod");return}
  if(e.tagName==="SELECT"&&(n==="su"||n==="giu")){const k=e.options.length;e.selectedIndex=(e.selectedIndex+(n==="giu"?1:k-1))%k;e.dispatchEvent(new Event("change",{bubbles:true}));return}
  if((e.type==="number"||e.type==="range")&&(n==="su"||n==="giu"||n==="sx"||n==="dx")){(n==="su"||n==="dx")?e.stepUp():e.stepDown();e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}));return}}
 if(n==="su"||n==="giu"||n==="sx"||n==="dx")return teDir(n);
 if(n==="invio"){const e=TEsel&&document.contains(TEsel)?TEsel:null;if(!e)return teDir("giu");
  if(e.tagName==="SELECT"||e.type==="number"||e.type==="range"){TEmod=true;e.classList.add("tele-mod");return}
  e.click();return}
 if(n==="indietro"){if(menuAperto())menuChiudi();teSegna($("menuBtn"))}}
function navVisibile(b){return !!b&&!b.hidden&&getComputedStyle(b).display!=="none"}
function navVisibili(){return[...document.querySelectorAll("#nav button")].filter(navVisibile)}
function numeraNav(){navVisibili().forEach((b,i)=>{if(i<9)b.dataset.n=i+1;else delete b.dataset.n})}
function telecomando(){numeraNav();const T=ST.tele;if(!T)return;if(TE){for(const n in T){const dig=/^[np][1-9]$/.test(n);if(!dig&&ST.tele_acceso===false)continue;let k=Math.min(6,(T[n]||0)-(TE[n]||0));while(k-->0)teAzione(n)}}TE=Object.assign({},T);
 if(ST.tele_acceso===false&&TEsel){document.querySelectorAll(".tele").forEach(x=>x.classList.remove("tele"));TEsel=null}}
// Invio automatico dei dati: ogni giro nuovo (al massimo ogni 2 minuti) e quando il gioco si chiude, senza toccare niente
let INV={g:null,t:0,col:false};
setInterval(()=>{try{if(!ST.invio_configurato)return;const col=!!ST.collegato,ora=Date.now();
 if(col&&ST.giri_completati!==INV.g&&ora-INV.t>120000){INV.g=ST.giri_completati;INV.t=ora;autoInvia()}
 else if(!col&&INV.col){INV.t=ora;autoInvia()}
 INV.col=col}catch(e){}},5000);

/* ---------- PROSSIMA SESSIONE (briefing) ---------- */
const BRM={pista:null,t:null,tm:0};
function disegnaBrief(){const B=$("brLista");if(!B)return;const u=ST,G=GSEL||u.gioco||"",R=[];
 if(u.collegato)R.push(["Dove",[G,bello(u.nome_auto||u.auto),bello(u.nome_pista||u.pista)].filter(Boolean).join(" · ")]);
 else R.push(["Dove",(G?G+": ":"")+"apri il gioco ed entra in macchina (anche ai box): il resto si compila da solo."]);
 const P=PERCORSI[G];if(AD&&AD.carriera&&AD.carriera.gioco===G)R.push(["Tappa",AD.titolo.tappa+" (carriera)"]);else if(P){const i=Math.min(tappaGet(G),P.length-1);R.push(["Tappa",P[i].t+" (la cambi nella scelta del gioco)"])}
 const cg=u.consiglio_guida||ING.cg;
 R.push(["Su cosa lavorare",cg&&cg.testo?cg.testo:(ING.consigli[0]&&ING.consigli[0].testo)||"Fai 3 giri puliti allo stesso ritmo: poi ti dico il tratto dove perdi di più."]);
 if(G!=="F1 25"||u.collegato){try{const L=pianoLocale();for(const x of L)if(/^(Carburante|Energia|Gomme)$/.test(x.t))R.push([x.t,x.v])}catch(e){}}
 R.push(["Setup",G==="Le Mans Ultimate"?"Si cambia nel garage del gioco. Se la macchina non ti piace, in «Box» scrivi cosa non va e chiedi un consiglio: una modifica alla volta.":G==="F1 25"?"Per ora in F1 Simapex raccoglie solo i dati: usa il setup che preferisci.":"In «Box» controlla di aver caricato il setup giusto e le pressioni."]);
 if(u.collegato&&(u.temp_aria!=null||u.temp_asfalto!=null))R.push(["Meteo",(u.temp_aria!=null?"aria "+Math.round(u.temp_aria)+" °C":"")+(u.temp_asfalto!=null?", asfalto "+Math.round(u.temp_asfalto)+" °C":"")+(u.pioggia>0.1?", pioggia: gomme da bagnato e frenate più dolci":"")]);
 const h=R.map(r=>`<div class="brr"><b>${esc(r[0])}</b><span>${esc(r[1])}</span></div>`).join("");if(B.dataset.h!==h){B.innerHTML=h;B.dataset.h=h}
 mappaBrief(cg)}
async function mappaBrief(cg){const p=ST.pista,s=$("brMappa"),T=$("brMappaT");if(!s||!p)return;
 if(BRM.pista!==p||(!BRM.t&&Date.now()-BRM.tm>15000)){BRM.pista=p;BRM.tm=Date.now();BRM.t=null;try{BRM.t=(await api("/api/pista?nome="+encodeURIComponent(p))).pista}catch(e){}}
 const t=BRM.t;if(!t){s.innerHTML="";T.textContent="La mappa compare dopo un giro completo su questa pista.";return}
 const [X,Z]=ruota(t.x,t.z,rotGet(p)),b=limiti(X,Z),n=X.length;let sv=`<polygon points="${punti(X,Z,b)}" fill="none" stroke="#eef1f6" stroke-width="5" stroke-linejoin="round"/>`;
 const m=cg&&cg.micro;if(m>=1&&m<=25){const a=Math.floor((m-1)*n/25),e=Math.min(n-1,Math.floor(m*n/25));const pts=[];for(let i=a;i<=e;i++)pts.push(xy(X[i],Z[i],b).map(v=>v.toFixed(1)).join(","));sv+=`<polyline points="${pts.join(" ")}" fill="none" stroke="#ff4d4d" stroke-width="10" stroke-linecap="round"/>`;
  T.textContent="In rosso il tratto dove nell'ultimo giro hai perso di più (microsettore "+m+" di 25)."}else T.textContent="Dopo qualche giro segno in rosso il tratto dove perdi di più.";
 if(s.dataset.h!==sv){s.innerHTML=sv;s.dataset.h=sv}}
/* ---------- PROGRAMMA e RIEPILOGO (squadra F1 + accademia) ---------- */
const PRG={t:0,tipo:null};
async function disegnaProgramma(forza){const B=$("prgTesto");if(!B)return;
 if(!forza&&ST.collegato&&!ST.in_box&&(ST.velocita||0)>20)return; // in pista non si calcola niente: il gioco ha la precedenza
 if(!forza&&Date.now()-PRG.t<30000)return;PRG.t=Date.now();
 const tp=(ST.collegato||PN.auto===false)&&$("pnTipo")?$("pnTipo").value:""; // senza gioco aperto e senza scelta tua: prove libere
 try{const j=await api("/api/programma?t="+encodeURIComponent(tp)+"&g="+encodeURIComponent(GSEL||ST.gioco||""));if(!j.ok){B.textContent="Non riesco a preparare il programma.";return}
  const p=j.programma;let h=`<span class="tipo">${esc(p.nome_tipo)}</span><p><b>Obiettivo:</b> ${esc(p.obiettivo)}</p>`;
  h+=p.uscite.map(u=>`<div class="usc"><b>${esc(u.nome)}</b><span>Giri: ${esc(u.giri)}</span><span>Gomme: ${esc(u.gomme)}</span><span>Carburante: ${esc(u.carburante)}</span><span>${esc(u.nota)}</span></div>`).join("");
  h+=`<p class="mu">${esc(p.coaching)}</p>`;B.innerHTML=h;B.classList.remove("mu");
  const R=$("riepTesto"),u=j.ultimo;
  if(!u)R.textContent="Dopo la prima sessione qui trovi uscita per uscita cosa ha funzionato.";
  else{let r=`<p class="mu">${esc(u.quando||"")}: ${esc(String(u.giri))} giri, migliore ${esc(u.migliore)}</p><ol>`+u.uscite.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ol>";
   r+=u.decisioni.map(d=>`<div class="dec ${esc(d.verdetto)}">${esc(d.testo)}</div>`).join("");
   if(u.lezione.length)r+="<p><b>Per la prossima volta</b></p><ul>"+u.lezione.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>";
   R.innerHTML=r}
  const V=$("rivTesto"),v=j.rivalutazione;V.innerHTML=v?`<p><b>Progressi</b> · ${esc(v.testo)}</p>`+(v.righe.length?"<ul>"+v.righe.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ul>":""):""}
 catch(e){B.textContent="Il programma non risponde."}}
$("pnTipo").addEventListener("change",()=>disegnaProgramma(true));
/* ---------- BOX per Le Mans Ultimate ---------- */
function disegnaLmuGomme(){const E=$("lmuGomme");if(!E||!LMUG())return;const u=ST;if(!u.collegato){E.textContent="Entra in pista: qui vedi pressioni e temperature delle gomme.";return}
 const t=u.temp_gomme||[],p=u.pressioni||[],k=u.pressioni_kpa||[],w=u.usura_gomme||[];
 E.innerHTML="Gomme adesso: "+NOMI_GOMME.map((n,i)=>esc(n)+" "+(t[i]?Math.round(t[i])+"°":"—")+" / "+(k[i]?Math.round(k[i])+" kPa":p[i]?p[i].toFixed(1)+" psi":"—")+(w[i]!=null?" ("+Math.round(w[i])+"% usata)":"")).join(" · ")}
$("lmuChiedi").onclick=async()=>{const sens=($("assSens").value||"").trim();if(!sens){$("assMsg").textContent="Prima rispondi alle domande qui sopra, oppure scrivi come va la macchina.";return}
 ricordaSens("lmu");$("assMsg").textContent="La squadra sta guardando i tuoi dati...";$("assRis").innerHTML="";
 try{const d=Object.assign({},ST);delete d.funzioni;delete d.ptt_diag;delete d.tele;
  const j=await api("/api/ingegnere",{domanda:"Come va la macchina: "+sens,dati:d,modo:"setup_lmu"});
  $("assMsg").textContent="";$("assRis").innerHTML=j.ok?`<div class="card"><b>Consiglio di setup</b><p style="white-space:pre-line">${esc(j.risposta)}</p><p class="mu">Fai la modifica nel garage del gioco, poi 4-5 giri e torna qui se serve.</p></div>`:`<div class="st ko">Non riesco a chiedere alla squadra: ${esc(j.errore)}</div>`}
 catch(e){$("assMsg").textContent="Il programma non risponde."}};

/* ---------- VOLANTE: gioco scelto e tasto toccato ---------- */
// con i tasti accesi il browser non deve usare per sé F6, F7, F10, F11 e le pagine su/giù
document.addEventListener("keydown",e=>{if(ST.tastiera_attiva&&!e.ctrlKey&&!e.altKey&&/^(F6|F7|F8|F9|F10|F11|PageUp|PageDown)$/.test(e.key))e.preventDefault()});
let volantePag=null;   // Pag Su / Pag Giù nella schermata Volante
(function(){const F=$("volanteFig");if(!F)return;let g=0,riga=null,tasto=0,FATTI={};
 const L=$("daLista"),righe=()=>[...F.querySelectorAll('.daGioco[data-g="'+g+'"] .daRiga')];
 const nome=()=>F.querySelector('.vg[data-g="'+g+'"]').dataset.nome;
 const fatto=r=>(FATTI[nome()]||[]).includes(r.dataset.k);
 function disegna(){F.querySelectorAll(".vg").forEach(b=>b.classList.toggle("act",+b.dataset.g===g));
  F.querySelectorAll(".daGioco").forEach(d=>d.hidden=+d.dataset.g!==g);
  const R=righe();R.forEach(r=>{const f=fatto(r);r.classList.toggle("fatto",f);r.classList.toggle("scelto",r===riga);const b=r.querySelector(".daSpunta");b.setAttribute("aria-pressed",f);b.textContent=f?"✓":""});
  F.querySelectorAll(".vt").forEach(t=>{const r=R.find(x=>x.dataset.n===t.dataset.f);t.setAttribute("class","vt "+(r?r.className.match(/gr-\w+/)[0]:"gr-altro")+(+t.dataset.f===tasto?" scelto":""))});
  const n=R.filter(fatto).length;$("daConta").textContent=n===R.length?nome()+": tutto assegnato ("+n+" di "+R.length+")":nome()+": fatti "+n+" di "+R.length+", mancano "+(R.length-n);
  const t=F.querySelector('#volanteTesti [data-f="'+tasto+'"]');$("volanteScelto").textContent=t?t.dataset.t+": "+t.getAttribute("data-g"+g):"Tocca una riga per vedere il tasto."}
 function scegli(r){riga=r;tasto=r?+r.dataset.n:0;disegna();if(r)L.scrollTop+=r.getBoundingClientRect().top-L.getBoundingClientRect().top-r.offsetHeight}
 function prossima(da){const R=righe(),i=R.indexOf(da);for(let k=1;k<=R.length;k++){const r=R[(i+k)%R.length];if(!fatto(r))return r}return null}
 async function segna(r,si){const gioco=nome(),k=r.dataset.k,v=new Set(FATTI[gioco]||[]);si?v.add(k):v.delete(k);FATTI[gioco]=[...v];disegna();
  let ok=false;try{ok=(await api("/api/assegnati",{gioco,comando:k,fatto:si})).ok}catch(e){}
  if(!ok){await carica();$("volanteScelto").textContent="Non sono riuscito a salvare la spunta."}}
 async function carica(){try{const j=await api("/api/assegnati");if(j.ok)FATTI=j.assegnati}catch(e){}disegna()}
 volantePag=si=>{if(!riga||riga.closest(".daGioco").hidden){scegli(prossima(null));bip(900,60);return}
  const r=riga;if(si)segna(r,true);scegli(prossima(r));bip(si?1200:600,80)};
 F.addEventListener("click",e=>{const b=e.target.closest(".vg"),s=e.target.closest(".daSpunta"),v=e.target.closest(".daVedi"),t=e.target.closest(".vt");
  if(b){g=+b.dataset.g;scegli(prossima(null))}
  else if(s){const r=s.closest(".daRiga"),si=!fatto(r);riga=r;tasto=+r.dataset.n;segna(r,si)}
  else if(v){riga=v.closest(".daRiga");tasto=+riga.dataset.n;disegna()}
  else if(t){const r=righe().find(x=>x.dataset.n===t.dataset.f);if(r)scegli(r);else{riga=null;tasto=+t.dataset.f;disegna()}}
  else if(e.target.closest("#daFatto"))volantePag(true);
  else if(e.target.closest("#daSalta"))volantePag(false)});
 const nav=document.querySelector('#nav [data-s="volante"]');if(nav)nav.addEventListener("click",async()=>{const G=GSEL||ST.gioco||"";g=G==="Le Mans Ultimate"?1:G==="F1 25"?2:0;await carica();scegli(prossima(null))});
 carica()})();

/* ---------- Novità, Richieste, avviso F1 ---------- */
const NOVITA=["1.4.2: Nuovo «Carburante» nel menu: scegli pista, auto, durata e tipo di sessione e vedi quanti litri (e quanta energia) imbarcare, dai tuoi giri puliti.","1.4.1: I giri della Qualifica di Le Mans Ultimate arrivano anche se il gioco ne cancella il tempo, e la lista va dal primo all’ultimo giro, con una riga a ogni cambio di sessione.","1.4.0: Simapex più semplice: sessioni, una lista dei tempi e la telemetria dei giri che scegli.","1.3.1: Simapex non si chiude più mentre giochi a LMU e i giri arrivano subito al telefono.","1.3.0: App più ordinata: il telefono ha in alto lo stato del gioco e la scelta dell’ingegnere (Parla, Solo appunti, Muto) e un menu con Gioco, Collega al PC, Registra lezione, Archivio e Impostazioni; sul PC il menu è più pulito. Le curve ufficiali di Imola, Spa e Portimão ora hanno i numeri della mappa.","1.2.0: Appunti a voce: tieni premuto il tasto radio e di’ quello che vuoi ricordarti, anche senza dire «appunto»: l’ingegnere capisce da solo se è una domanda, un comando, un problema dell’auto o un consiglio per te. Il consiglio lo segna con giro, curva e tempi; se non è sicuro lo segna «da confermare» senza interromperti, e a fine sessione lo tieni o lo scarti. Tra «appunto», «nota per me» e «ricordami» funziona ancora tutto. Anche col Silenzioso: il tasto radio ascolta solo per gli appunti. In Pista, nei Tempi, i giri sono divisi in blocchi: giri veloci e passo gara, con il giro lento di separazione a parte (anche «inizio passo gara» detto a voce). A fine sessione, in Sessione, trovi «I tuoi appunti» divisi per blocco e curva, con i numeri veri di quel punto prima e dopo l’appunto; la volta dopo, a gioco spento, «Appunti per Imola (3)». Ogni appunto si segna «fatto» o si toglie con un tocco.","1.1.3: Se l’elenco delle sessioni non si legge, Simapex riprova da solo e c’è il tasto Riprova; all’apertura il Silenzioso non cambia più schermata.","1.1.2: A gioco spento Pista si apre con l’elenco delle sessioni: scegli quella che vuoi rivedere e guarda tempi e telemetria; con «Sessioni» in alto la cambi.","1.1.1: Simapex è una sola app, uguale su PC e telefono: Pista, Sessione, Calendario e Garage. Le impostazioni sono nella rotellina in alto a destra.","1.1.1: Pista è la prima schermata: a gioco spento mostra l’ultima sessione salvata, a gioco acceso gli stessi numeri in diretta. Il menu non sparisce mai da solo.","1.1.1: Collega il telefono una volta (Impostazioni › Telefono): poi l’app online si aggancia da sola al PC, anche per mandare una gara con Condividi.","1.1.0: Mentre guidi Simapex non cambia più schermata da solo: la cambi solo tu.","1.1.0: In pista: tre schermate Guida, Tempi e Telemetria, anche sul telefono girato.","1.1.0: Le prove ora si controllano da sole mentre giochi; le poche domande arrivano nella Centrale.","1.1.0: Simapex ora legge tutti i dati dei giochi: settori, limiti della pista e molto altro.","1.1.0: Corretti gli avvisi della benzina e i Run sbagliati visti nella sessione del 22/12.","1.0.1: Richieste: ora la lista delle prove può avere fino a 10 voci (prima 5), in ordine di importanza.","1.0.0: Squadra nuova. L'ingegnere ora parla in fretta e non ti disturba: avvisi scelti da un solo posto, mai in frenata o in curva, risposte subito.","1.0.0: Sessione in 3 passi: Prima (foglio di lavoro), In pista (secondo schermo, il telefono fa da telecomando) e Dopo (3 punti: cosa è andato bene, l'errore, l'obiettivo).","1.0.0: Progressi a 5 gradini con 5 punteggi, un solo obiettivo per sessione e un ingegnere di setup che dopo la sessione propone 1-2 modifiche col perché.","1.0.0: Calendario che si adatta (lezioni e gare, allenamenti intorno) e Garage con campo visivo per LMU, ACC e F1 25, guida del volante G29 e storico dei setup.","0.96.1: L'ingegnere ora tace davvero quando gli dici di stare zitto o «niente più consigli»; lo stesso avviso di benzina non si ripete finché il numero non cambia; i consigli sulle curve non si dicono più quando il giro è sballato (scarti impossibili).","0.96: Guida nei menu e nelle gare online. Nel menu «Guida nei menu»: «Prima di collegarti» ti dice dove cliccare per entrare nella gara del tuo campionato (Multiplayer, il server, l'auto e il setup pronto); «Che sessione è?» dice quanto manca e cosa viene dopo; «Cosa devo fare?» (tasto o voce, quando ti perdi nei menu) guarda lo schermo UNA volta e ti dice dove cliccare: non clicca mai al posto tuo, mai mentre guidi, e l'immagine non si salva. Puoi chiedere anche «come aggiungo una gara?» o «dove vedo i tempi?». Dopo la gara il riassunto dice anche cosa cambiare la prossima volta, nella guida e nel setup.","0.96: L'ingegnere tutor. A voce «parla meno», «parla di più», «inutile», «troppo lunga», «utile»; ti dice i tempi della sessione («Prove libere, mancano 18 minuti»); «cosa posso cambiare?» in pista con il tasto giusto del volante; impara da ogni sessione (pagina «L'ingegnere migliora»), ricorda cosa avevi detto l'altra volta su quella pista e risponde ai «perché?» e «e dietro?».","0.96: Prima e dopo la gara. Su una pista nuova l'ingegnere ti offre il «giro guidato» (circa 3 minuti, curva per curva: dove frenare, che marcia, punti di riferimento) da leggere o ascoltare ai box; 5 minuti prima di una gara ti mostra un controllo breve (benzina, gomme, setup, regole); a fine sessione ti dice in 30 secondi cosa è andato bene e su cosa lavorare; per ogni pista e auto c'è un obiettivo di tempo realistico con i progressi. Tutto anche a voce («giro guidato», «checklist», «riassunto») e col Silenzioso solo scritto.","0.96: Benzina giusta per ogni sessione. Prima di partire, ai box, l'ingegnere ti dice quanta benzina caricare in base ai minuti e al tuo consumo vero (es. gara di 15 minuti: circa 28 litri, non 85). Puoi anche chiedere a voce «quanta benzina devo caricare?» o «riesco a fare 20 minuti?». Nel Calendario ogni gara ha «Benzina per la gara» (Imola: 60 minuti, serve 1 sosta). «Oggi ti consiglio» prepara la pista della prossima gara in calendario, e «Dove perdi di più» dice la curva col numero della mappa.","0.95: Prima di uscire dai box in Le Mans Ultimate (anche la prima volta su quell'auto e quella pista) «Setup ai box» ti dice quale setup caricare (uno tuo salvato per quella pista, altrimenti il setup di base del gioco) e da 3 a 6 modifiche per il tipo di circuito, nell'ordine del menu, con il motivo. Mette l'auto stabile e guidabile, non cerca il tempo. In Calendario ogni gara di Le Mans Ultimate ha il suo «Setup consigliato».","0.94: le gare a cui sei iscritto vanno da sole nel tuo Google Calendar, con ora italiana, pista, programma e link. Se SimGrid cambia data o ora si aggiornano, se togli il campionato quelle future spariscono, e le 4 gare già messe non si duplicano. Lo colleghi una volta sola in Calendario › «Le mie gare nel Google Calendar» (nessuna password: solo un piccolo script nel tuo account). Mentre guidi non fa niente.","0.93: le gare SimGrid condivise dal telefono (Condividi › Simapex) ora arrivano qui SUBITO, anche se sei fuori casa: Simapex le legge appena le riceve, le mette in Calendario e risponde al telefono. Se il PC è spento la gara aspetta e parte all'accensione. Mentre guidi non legge niente: aspetta la fine. Nessuna chiave nuova.",
"0.92.1: «Gare e calendario» più chiaro: in alto «Le tue gare», poi «Ti consiglio» (al massimo 3, con il perché, solo gare a cui fai in tempo a iscriverti), le altre chiuse in «Tutte le altre gare». Nel calendario data in italiano e pista in grande.","0.92: «⏺ Registra lezione» accanto a «Silenzioso» (anche nel cruscotto): registra la tua voce e l'audio in cuffia (il coach su Discord) in un solo file, solo su questo PC. AVVISA IL COACH CHE REGISTRI. Si può tenere acceso col Silenzioso; il lavoro è fatto da un programmino a parte, a priorità bassa, che non pesa sul gioco. Dopo la lezione, a gioco chiuso, Simapex trascrive (Gemini, gratis), scrive un riassunto breve e lo mette in «Lezioni col coach» (menu › Dopo e altro, e sul telefono in Altro): consigli per giro e curva, errori che tornano, esercizi e cosa Simapex dovrebbe fare come il coach. L'audio resta sul PC finché non lo cancelli tu.","0.91: gare SimGrid dal telefono. Sulla pagina di una gara in SimGrid (sito o app) tocca Condividi › Simapex, oppure incolla il link in «Gare e calendario» › «Aggiungi una gara SimGrid». Leggo tutte le gare del campionato (pista, giorno, ora italiana), le segno «Iscritto» e le metto in Calendario e Prossima gara; se SimGrid cambia un orario lo aggiorno da solo. Ogni gara ha «Aggiungi al mio calendario» (Google Calendar). In Gare ogni tanto trovi 2-3 gare adatte a te. Il vecchio «Collega SimGrid» è stato tolto: SimGrid non dà più quel link.","0.90: nuova sezione «Personalizza cruscotto» (menu › Mentre guidi, oppure il bottone sopra la Guida): scegli tu cosa vedere (tempi, delta, gomme, carburante, mappa con i numeri delle curve, marcia, velocità, giri, freni, meteo, posizione e distacchi), sposta e ingrandisci i riquadri trascinandoli, ingrandisci i numeri e scegli i colori. Un cruscotto per ogni gioco, con le versioni «Gara», «Prove», «Qualifica» (o nomi tuoi) che scegli con un tocco; «Torna come prima» rimette tutto com'era. L'anteprima usa dati finti. Dal telefono, a casa, scegli la versione e cosa mostrare (Altro › Cruscotto). Non pesa sul gioco: la scelta si legge una volta sola.","0.89: Collega SimGrid. In Impostazioni incolli una volta il link del tuo calendario SimGrid: le gare a cui ti iscrivi, di tutti i giochi, compaiono da sole in «Gare e calendario» con ora italiana, senza doppioni. Il link resta solo su questo PC e non serve la password. Si aggiorna ogni qualche ora, mai mentre guidi.","0.88: Gare online anche per Le Mans Ultimate e F1 25. In «Gare e calendario» scegli il gioco in alto: vedi le gare dei prossimi giorni con pista, classe, ora italiana e se sei iscritto (tocca «Sono iscritto»). Fonte: calendario pubblico di SimGrid, scaricato al massimo ogni 3 ore e mai mentre guidi; senza rete resta l’ultima copia. Se non c’è niente, la pagina lo dice e spiega perché.","0.87: Le Mans Ultimate: accanto al giro migliore (nell’elenco delle sessioni e nel report) vedi a che livello sei rispetto ai tempi di una community di piloti: una percentuale e una parola del foglio (Alien, Competitive, Good, Midpack, Tail-ender, Offline). Nuova pagina «Tempi community» per consultare a mano le fasce, anche senza rete. Se pista o auto non si riconoscono con sicurezza, non si mostra niente. Mai sopra il gioco mentre guidi.","0.86: nuovo tasto «🔇 Silenzioso» in alto (e nell’angolo del cruscotto): resta solo il cruscotto di guida e Simapex registra giri, tempi e telemetria come sempre, ma non parla, non suona, non dà consigli e non cambia schermata. Comodo per lezioni e chiamate. Si spegne con lo stesso tasto.","0.85: sulla mappa della pista ci sono i numeri delle curve (1, 2, 3... dalla partenza), nel Confronto giri, nel riepilogo della sessione, sul cruscotto in guida e sul telefono; «Dove perdi di più» dice anche vicino a quale curva. L'ingegnere conosce gli stessi numeri: puoi dire «curva 5». Non ripete più «primi due giri prudenti».","0.84.1: il telefono trova il PC anche se cambia indirizzo nella rete di casa («Comanda il PC»).","0.83 radio: l'ingegnere è più affidabile: se la rete tarda ritenta da solo e dice «Un attimo, ci sto lavorando» invece di «radio lenta»; risponde subito dai dati a domande semplici (benzina, gomme, tempi); capisce meglio i modi di dire («scappa il dietro», «sono lungo», «ripeti», «stop», «lavoriamo sul passo gara») e se non è sicuro ti fa una domanda breve.","0.83: nuova sezione «Allenamento»: scegli un tema (passo gara, giro veloce, setup, frenata, punto di corda, trazione, freno e acceleratore) e Simapex ti dà un esercizio di 5-10 minuti con un obiettivo misurabile; a fine sessione ti dice cosa è migliorato, cosa lavorare e un solo consiglio. Schede brevi con disegno spiegano le parole della guida. In pista l'ingegnere dice una frase breve dopo il giro per aiutarti con l'obiettivo (mai in frenata, mai di fila, al massimo una ogni 30 secondi): si spegne con «consigli spenti», con un tasto del volante o dal bottone in Allenamento. Mentre guidi puoi dire a voce su cosa lavorare: «lavoriamo sul passo gara», «adesso giro veloce», «voglio imparare a guidare»; l'ingegnere risponde «Ok» e i consigli parlano solo di quel tema.","0.82.1: gli obiettivi non diventano più facili da soli: restano impegnativi ma realistici e salgono solo dopo 2 volte riusciti.","0.82: obiettivi a gradini. Partono da ciò che fai davvero (es. 3 giri su 5 con qualche pattinamento), mai zero errori; se riesci due volte salgono, e durano 5-10 minuti.","0.81: sul telefono tutto si legge dai dati online, anche fuori casa e a PC spento (Sessioni passate di tutti i giochi, Gare online, giri, Richieste). Ruota i disegni dei circuiti a passi di 90° o liberamente: ogni pista ricorda la sua rotazione, uguale su PC e telefono.","0.80: le «Richieste» si rispondono anche dal telefono, anche fuori casa (Sì, No o Più tardi): una risposta data di là qui compare come «già risposta». Sul telefono scegli tu 2, 3 o 4 giri da confrontare, anche di giorni diversi. Il cronometro viola segna il giro migliore.","0.79: a fine sessione il telefono mostra «Com'è andata»: progressi, cosa abbiamo concluso, due righe dell'ingegnere e cosa fare la prossima volta (tutte in Altro › Sessioni passate). L'ingegnere capisce «ripeti» detto in tanti modi, non taglia le frasi lunghe, dice «non lo so» invece di inventare e ti dice subito in pista cosa cambiare dal volante. Setup di Simapex: lo salvi sopra con lo stesso nome.","0.79: l'ingegnere ai box non parla più da solo. Tocca «Parla ingegnere» (o di' «avanti», o il tasto Avanti): una frase alla volta. «Ripeti» la ridice, «Stop» lo zittisce subito. I consigli di guida si ascoltano uno alla volta. In «Ingegnere di pista» scegli: voce ai box a richiesta o spenta.","0.79: sul telefono la nuova schermata «Setup ai box»: tutte le modifiche in ordine come nel gioco (prima → nuovo, e il motivo), con una casella da spuntare. Resta anche dopo i box. Vale per LMU, ACC e F1 25.","0.78: Simapex fa da insegnante. In «Adesso» la scheda «Oggi ti consiglio»: PROVA LIBERA da solo per correggere un punto debole o imparare una pista nuova, oppure WEEKEND DI GARA (prove, qualifica, gara) quando i giri sono regolari. Con pista, auto, durata, obiettivo in una frase e il tasto «Perché?». Vale per LMU, ACC e F1 25.","0.77: nuovo «Profilo pilota», uguale per tutti i giochi: ore di guida, giri, chilometri, stile di guida con barre semplici, progressi e curiosità. Sul telefono: Carriera › Profilo pilota; qui un riassunto in «Il tuo profilo da pilota».","0.76: sul telefono la carriera di LMU, ACC e F1 25 si vede subito (livelli, auto, piste, primo passo), anche prima di giocare. Il PC ora manda anche auto, piste e soglie di ogni livello.","In alto, sempre, i tre tasti LMU / ACC / F1 25: un tocco e tutto quello che vedi è di quel gioco. La scelta resta ricordata; quando apri un gioco, si mette da sola.","Dati divisi per gioco: carriera, livello, sessioni, giri, piste, setup, note dell'ingegnere, confronti e analisi. Un giro ACC non conta più per Le Mans Ultimate.","Il tuo profilo da pilota resta uno solo (come guidi, punti deboli, costanza) e vale in tutti i giochi.","I dati di prima sono stati assegnati al gioco giusto, con una copia di sicurezza. Sul telefono, anche fuori casa, c'è lo stesso selettore in alto.","Una carriera per ogni gioco: Le Mans Ultimate, ACC e F1 25 hanno livelli, auto e piste propri. Quando apri un gioco vedi la sua carriera; in alto un selettore la cambia.","Il tuo profilo da pilota è uno solo: punto debole in frenata o in uscita, costanza e storico valgono in tutti i giochi e l’ingegnere li usa ovunque.","ACC: quattro livelli fino alla GT3 da campionato. F1 25: all’inizio solo guida e raccolta dati, senza setup da toccare.","Ingegnere: se Google tarda ne chiede subito un secondo, e una domanda nuova non resta in coda dietro la vecchia.","F1: in gara ora dice giusto se la benzina basta, e legge i danni all’auto.","Non risponde più a caso se non ti ha sentito, non si ripete e non finge di aprire schermate.","La radio viene salvata, analizzata a fine sessione e poi cancellata: restano solo le lezioni.","Prima di entrare in pista: 4 passi brevi, uno per schermata, e alla fine «Vai in pista».","Livelli: ogni livello ha pochi esercizi misurati dai tuoi giri. Ne vedi uno alla volta, l’ultimo è l’esame.","Dopo la sessione: cosa è andato bene, cosa migliorare e il prossimo esercizio.","Ingegnere: ora parla da subito (era spento). In alto vedi quando parla e lo zittisci con un tocco. Corretti benzina e colori delle gomme in F1.","Telefono: sono tornate Oggi, Piste con i tempi della community e Calendario, con un menu a tre lineette. Il comando del PC resta.","Un programma solo: niente più «Gioca» e «Sviluppo», né pallini «funziona / non funziona». Vedi sempre tutto.","Nel menu ci sono «Pista» (il tuo ingegnere) e «Gare e calendario».","In «Prossima sessione» trovi l’obiettivo sulla pista e il tempo da raggiungere. In Le Mans Ultimate la prova dei dati è in «Controllo».","«Qualcosa non va?» in Impostazioni: scrivilo lì. I tuoi dati restano tutti.","Radio rifatta: risposte brevi con i dati veri (gomme, benzina, tempi, posizione, dove perdi). Se un dato non c’è lo dice, non inventa.","Digli come va la macchina mentre guidi: quando rientri e ti fermi il setup nuovo è pronto e l’ingegnere te lo legge con calma, con cosa dovresti sentire.","In ACC scrive il file nuovo da caricare (il tuo non lo tocca). In Le Mans Ultimate e F1 25 compare la lista, anche sul telefono. Se non serve cambiare, ti dice di uscire tranquillo.","«Avvisami quando le gomme sono calde» o «dimmi i tempi a ogni giro»: adesso lo fa davvero.","Il telefono comanda Simapex: Box, Setup da fare, Carriera e Impostazioni. Per collegarlo apri Impostazioni → Telefono e inquadra il codice.","Con il telefono collegato qui resta solo il cruscotto di guida (Esc per uscire). Tastiera e volante come prima.","In «Confronto giri» c’è il disegno della pista colorato dove perdi e dove guadagni, con i 3 punti peggiori.","Fuori casa o a PC spento l’app sul telefono mostra piste, giri, carriera e setup salvati.","Nuova schermata «Setup da fare»: dopo 2 o 3 giri e il rientro ai box ti dico al massimo 3 modifiche, in grande.","In ACC scrivo io un setup nuovo (SMX-pista-numero): tu lo carichi. In Le Mans Ultimate e F1 25 segui l’elenco.","Di’ «avanti» alla radio (o Pag Su) e ti leggo una modifica alla volta. Pag Giù = non la faccio.","La correzione automatica delle pressioni in ACC è spenta: riscriveva i tuoi file.","Le frasi che dici alla radio restano solo nei tuoi dati privati e servono a migliorare l’ingegnere.","Radio nuova: parla all’ingegnere come a una persona («scivola in uscita») e risponde in cuffia in un paio di secondi.","Si ricorda cosa vi siete detti nella sessione e, se serve, ti fa una domanda breve.","Mentre guidi niente scritte: senti solo le note e la voce.","La carriera ora ti segue: guida quello che vuoi, Simapex vede auto e pista e adatta obiettivo e consigli.","Se non sai cosa fare c’è il consiglio, «Un’altra proposta» o «Scelgo io».","Niente calendario né scadenze: sali di livello quando i numeri ci sono.","«Adesso» è più pulita: i dettagli stanno in «Come fare».","Nasce la carriera: «Adesso» ti dice auto, pista, quanti giri e cosa provare, come un ingegnere vero.","Dopo la sessione trovi il debrief di 3 punti e la sessione dopo è già pronta.","«La mia carriera»: livelli fino alle hypercar, weekend con prove, qualifica e gara, punti e traguardi.","In «Adesso» rispondi a 6 domande veloci (una alla volta): serve a darti consigli su misura.","Radio: l’ingegnere dice una cosa misurata e cosa fare (es. «Frenata 3: 15 metri troppo presto»).","Parla al massimo ogni 30 secondi, mai in curva o in staccata. Se non ha dati, tace.","Appena rientri ai box: fino a 3 punti da correggere, a voce e nella schermata «Adesso».","In alto vedi sempre gioco, auto, pista, setup, numero della sessione e lezione.","Box: sopra ogni commento c’è scritto per quale setup e sessione vale, e resta salvato così.","Box: invece del foglio bianco ti faccio domande semplici (Sì/No e 3 scelte). Scrivere e parlare restano.","Si apre su «Adesso»: una sola cosa da fare, con il tasto grande «Fatto, avanti». Tutto il resto è sotto «Altro».","Nuovo «Corso»: 10 lezioni per le hypercar di Le Mans Ultimate, con barra di avanzamento.","Ogni lezione si controlla da sola con i dati dei tuoi giri. Se vai avanti prima, resta scritto che l’hai segnata tu.","Tasti: in «Controllo» (prima «Pronto») ora vedi l'ultimo tasto arrivato dal volante e dalla tastiera, e da quanto. Il volante si legge anche in un secondo modo. Il Cerchio e il tasto radio che hai scelto funzionano anche a tasti spenti.","Schermata «Volante»: nuova lista «Da assegnare nel gioco», con il numero del tasto grande e un quadrato da spuntare. Simapex ricorda cosa hai fatto in ogni gioco. Tocca una riga e il tasto si accende sul disegno. Senza mouse: Pag Su = fatto, Pag Giù = salta.","Tocca Maiusc da solo per accendere o spegnere i tasti di Simapex (F9 va ancora). Maiusc insieme a un altro tasto non conta.","Radio: quando premi il tasto per parlare senti un suono e in alto, anche sopra il gioco, compare «SIMAPEX TI ASCOLTA». Se il microfono non va, una voce ti dice perché. Chiudi e riapri Simapex una volta.","Tasti della tastiera, uno alla volta (niente Ctrl o Alt). F9 = accende o spegne i tasti di Simapex. F6 = apre o chiude Simapex. F7 = schermata prima. F8 = schermata dopo. F10 = Richieste. F11 = radio (tieni premuto e parla). Pag Su = conferma. Pag Giù = ignora. A gioco aperto partono spenti: premi F9 (senti un suono). In alto vedi sempre se sono accesi.","La schermata «Volante» ora mostra il G29 come è fatto davvero: scegli il gioco e tocca un tasto per vedere cosa fa.","Comandi del volante: nella schermata «Volante» c'è la disposizione dei tasti uguale per i 3 giochi; la radio di Simapex ora è sul Cerchio (tasto 5).","Nuovo aspetto, uguale a tutte le app di Otto: stessi colori, schede e bottoni. Sul tablet o telefono compare una barra in basso con le 4 sezioni principali (Guida, Box, Sessione, Giri) a un solo tocco. Sulla prima schermata il tasto per andare alla Guida è subito sotto i giochi. Funzioni e dati restano uguali.","Gemini occupato: se Google è sovraccarico, Simapex riprova da solo con altri modelli gratuiti (con una breve attesa) e ti dice «Gemini è occupato, riprovo da solo» invece di un numero d'errore. Se la chiave non va, lo dice in chiaro.","Gemini: Simapex non controlla più come è scritta la chiave: incolli quella che hai e viene salvata così com'è. Dopo Salva fa subito una prova vera con Google e ti dice chiaramente se la chiave funziona o se Google la rifiuta.","Nuovo menu: in alto a sinistra c'è il tasto con le tre lineette e il nome della schermata in cui sei. Toccalo per vedere tutte le sezioni, Impostazioni comprese, su qualsiasi schermo. Si chiude toccando fuori o con Esc.","Prossima sessione, come una squadra di F1: un programma prima di uscire (obiettivo, uscite, giri, gomme, carburante). Prima un'uscita base, poi cambi UNA cosa sola e confronti.","Dopo la sessione: riepilogo uscita per uscita con TIENI o ANNULLA per ogni modifica, e cosa fare la volta dopo. Prove libere = test, qualifica = giro secco, gara = passo e strategia.","Ogni 5 sessioni sulla stessa pista Simapex rifà il punto dei tuoi progressi: giro migliore, costanza e giri puliti.","Le Mans Ultimate: prima versione da giocare. Scegli il gioco all'apertura: Guida, tempi, gomme, carburante, mappa e confronto giri ora funzionano anche con LMU.","Nuovo ordine: 4 sezioni principali in alto, Guida, Box, Prossima sessione (il briefing prima di uscire) e Confronto giri.","All'apertura scegli il gioco e vedi il tuo percorso: prima ti diverti, poi migliori, poi gara online.","In Box, per Le Mans Ultimate: scrivi come va la macchina e chiedi un consiglio di setup.","Pressioni: se per sbaglio Simapex era aperto due volte, le pressioni venivano corrette due volte di fila. Ora si apre una sola copia e ogni sessione viene corretta una volta sola. Dopo una correzione, la successiva conta solo i giri fatti con le pressioni nuove (prima poteva correggere di nuovo gli stessi click).","Impostazioni: nuova scheda «Motore dei consigli» per scegliere tra Claude e Gemini (gratis). Resta su Claude finché non incolli una chiave Gemini e scegli tu di cambiare; si torna indietro con un tocco.","Le Mans Ultimate: Simapex ora legge davvero i dati del gioco (velocità, marcia, benzina, giri, tempi, posizione, pressioni) e li mostra nella schermata «LMU». Solo lettura: il gioco non rallenta. Non serve più la registrazione di 2 minuti.","F1 25: invio dei dati sistemato. Simapex non scambia più i menu o la pausa del gioco per guida in diretta (prima restavano dati vecchi), non perde più gli invii quando due partono insieme, e anche a gioco chiuso manda gli ultimi dati F1 (setup, giri, pista) per l'analisi.","Pagina per il telefono: nuovo aspetto uguale al programma per PC, con tre schermate (Oggi, Piste, Calendario) e la barra in basso. Cambia solo la grafica.","F1 25: se TrackTitan occupa il collegamento mentre il gioco è aperto, Simapex lo chiude da solo.","Le Mans Ultimate (Sviluppo, in preparazione): nuova schermata «LMU» per registrare 2 minuti di guida, così imparo a leggere i dati del gioco.","Controllo del volante: il programma ora registra quali controller vede Windows, per capire perché un tasto non viene letto.","Tasti numerici 1-9: aprono subito la schermata con quel numero (il numero è scritto sul pulsante). Funzionano da soli quando un gioco è aperto, senza accendere niente.","Ai box il programma ora riconosce anche la corsia box, così le funzioni «ai box» partono anche quando sei fermo.","Puoi usare Simapex senza mouse: un tasto «Ok» del volante (e dire «ok») chiude le schede; avanti/indietro del volante cambiano schermata. Le schede si chiudono anche da sole dopo 25 secondi.","Il piano gara ora conta anche il giro di formazione nella benzina da caricare.","Ogni schermata ha una scheda di 3 righe la prima volta che la apri (a cosa serve, cosa fare, cosa vedrai) con il pulsante Ok.","Nuova schermata «Community» (Sviluppo): le gare ACC in arrivo (italiane per prime) con «fattibile / tosta / fuori orario», e il tuo calendario che propone la prossima sessione.","Pagina per il telefono: piano della sera, piste, giri migliori e progressi. Simapex le manda i dati da solo ogni pochi minuti.","Nuova scheda «Tempo da raggiungere» (Percorso): primo, mediana e ultimo della community e a che percentuale sei tu.","Nuovo «Coach» (schermata Percorso): a fine sessione ti dice in poche righe dove perdi tempo e UNA cosa da migliorare. In pista resta zitto; a voce puoi chiedere «coach» ai box.","Nuovo obiettivo per ogni pista (schermata Percorso): prima 5 giri puliti per memorizzare, poi UNA parte del giro da migliorare, poi giri veloci. A fine sessione ti dico se l'hai raggiunto.","Se un tasto del volante dato a Simapex è già usato da ACC per guidare (es. «voce» sul tasto 9 = Mappa motore +), Simapex lo toglie da solo: guidare ha la precedenza. Con «imposta i tasti» scegli quelli liberi.","Tutto a voce: «apri comandi», «apri pronto», «sono pronto?», «imposta i tasti» (ti guida passo passo a scegliere i tasti del volante senza toccare quelli di ACC), «ok» per chiudere le Novità. Tasto radio di partenza: F9 sulla tastiera.","Nuova schermata «Comandi»: vedi i tasti di ACC come nel gioco, i tasti liberi del volante, i conflitti con i tasti di Simapex, e una copia di sicurezza che si fa da sola (puoi ripristinarla con ACC chiuso).","Nuova schermata «Pronto»: un controllo veloce prima di guidare (gioco collegato, microfono, auto, pressioni, tasto radio, aggiornamenti, costo). Verde = ok, rosso = ti dice cosa fare.","In pista l'ingegnere parla meno di pressioni e gomme: un solo avviso ogni tanto, niente ripetizioni.","Simapex non si chiude più da solo mentre un gioco è aperto (anche se la finestra è nascosta o ridotta).","F1 25: se TrackTitan occupa il collegamento, nella schermata F1 compare il pulsante «Chiudi TrackTitan»: lo chiude e Simapex si collega da solo.","Oltre il limite mensile l'API non si blocca: Simapex ti chiede l'autorizzazione per ogni richiesta, a schermo (Sì/No) o a voce («sì» / «no»).","Limite API: massimo 2 dollari al mese (il banner parte da 1,04 già spesi). Arrivati al 80% diventa arancione, al limite le funzioni con Claude si fermano fino al 1° del mese.","In alto vedi «API mese»: il costo stimato di Claude dal 1° del mese (in dollari), sale quando usi voce libera, setup o piani. «Parla più» e «parla meno» funzionano anche in pista.","Parla all'ingegnere in modo libero, anche ai box: capisce domande normali (risponde in 2 frasi) e comandi come «correggi le pressioni», «parla meno», «parla di più». In pista, se vai veloce, risponde solo alle domande semplici (benzina, giri, gomme, posizione...).","Pressioni ai box: se a caldo sono fuori, Simapex le corregge da solo nello stesso setup (tiene una copia di sicurezza) e ti dice a voce il nome del setup da ricaricare prima di uscire. Non conta i giri con bloccaggi, fuori pista o lenti.","Ingegnere riscritto sul modello dei team radio veri di F1: frasi cortissime, solo informazioni che servono (benzina, gomme, box, bandiere), niente commenti. Giri sporchi o lenti di fila contano come calo di concentrazione: «Testa bassa. Un giro pulito.»","Radio: puoi anche toccare il tasto una volta (senza tenerlo premuto): ascolta finché parli e si ferma da solo. Un secondo tocco lo ferma.","Microfono: tieni premuto il tasto radio (volante o tastiera), parla e rilascia. Compare «TI ASCOLTO» e l'ingegnere risponde in poche parole: benzina, giri, gomme, posizione, meteo, ultimo giro. Se c'è solo rumore non dice niente.","Controllo di stabilità per la gara: meno scritte inutili nel registro e meno controlli in sottofondo mentre guidi.","Concentrazione: l'avviso arriva solo se i tempi salgono per 3 giri puliti di fila, senza contare incidenti e traffico.","L'ingegnere ora parla a frasi brevi, ti avvisa se per diverse curve di fila freni meno del solito e se perdi concentrazione (tempi che salgono).","Voce potenziata ancora più forte.","L'ingegnere parla molto meno: niente consigli a voce sui microsettori, solo l'essenziale (si può cambiare in Pista, «Frequenza radio»).","Gara a tempo: i giri si calcolano dal tuo passo storico anche prima del primo giro, e l'ingegnere ti dice quanto carburante caricare.","Piano sessione: puoi impostare anche i minuti della sessione (si compilano da soli dal gioco) e si collegano ai giri.","Voce dell'ingegnere potenziata: molto più forte (si può spegnere nella schermata Pista).","I commenti che scrivi per il setup ora arrivano a Claude insieme ai dati.","Sessioni: una stellina viola segna il tuo giro migliore, e il menu per scegliere il confronto non si chiude più da solo.","Piano sessione: il consumo a giro si compila da solo.","Nella schermata Pista trovi il regolatore del volume dell'ingegnere. La voce ora è maschile e più naturale.","Nuova schermata «Richieste»: ti scrivo lì, solo se serve davvero (con il numerino rosso).","Se F1 25 non si collega, Simapex ti dice chi occupa il collegamento e riprova da solo.","L'ingegnere fa un suono più forte prima di parlare e scrive anche il messaggio grande sullo schermo.","Il circuito si disegna con i giri puliti e il confronto giri parte da solo."];
(function(){try{const v=$("ver").textContent;if(localStorage.getItem("simapex_novita_vista")!==v){$("novV").textContent=v;$("novL").innerHTML=NOVITA.slice(0,3).map(x=>"<li>"+esc(x)+"</li>").join("");$("novita").hidden=false;document.addEventListener("keydown",e=>{if(!$("novita").hidden&&(e.key==="Escape"||e.key==="Enter"))$("novOk").click()});$("novita").onclick=e=>{if(e.target.id==="novita")$("novOk").click()};$("novOk").onclick=()=>{$("novita").hidden=true;try{localStorage.setItem("simapex_novita_vista",v)}catch(e){}}}}catch(e){}})();
function aggiornaAvvisi(){const n=ST.richieste_aperte||0,b=$("richN");b.textContent=n;b.hidden=!n;$("menuBtn").classList.toggle("avviso",!!n);
 const f=$("f1av");const m=GSEL==="F1 25"&&ST.f1_problema&&!ST.collegato?ST.f1_problema:(GSEL==="Le Mans Ultimate"&&ST.lmu_problema&&!ST.collegato?ST.lmu_problema:"");f.hidden=!m;
 if(m){const tt=/TrackTitan/i.test(m);if(f.dataset.m!==m){f.dataset.m=m;f.innerHTML="";const t=document.createElement("div");t.textContent=m;f.appendChild(t);
  if(tt){const b=document.createElement("button");b.className="pri";b.textContent="Chiudi TrackTitan";b.style.marginTop="8px";
   b.onclick=async()=>{b.disabled=true;b.textContent="Un attimo...";try{await fetch("/api/f1-libera",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})}catch(e){}b.disabled=false;b.textContent="Chiudi TrackTitan"};f.appendChild(b)}}}}
let NOTA_GIOCHI="";
function notaGiochi(){const n=ST.nota_giochi||"";if(!n||NOTA_GIOCHI===n)return;NOTA_GIOCHI=n;const li=document.createElement("li");li.textContent=n;$("novL").prepend(li);
 if($("novita").hidden){$("novV").textContent=$("ver").textContent;$("novita").hidden=false}
 const ok=$("novOk"),prima=ok.onclick;ok.onclick=()=>{api("/api/giochi-visto",{}).catch(()=>{});if(prima)prima();else $("novita").hidden=true}}
setInterval(()=>{aggiornaAvvisi();notaGiochi()},1000);
/* q09: stessa lista del telefono; le risposte date di là compaiono qui come «già risposta» (mai due risposte diverse) */
const CRONO='<svg class="crono" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="14" r="7.5"/><path d="M12 14V9.5M10 2.8h4M12 2.8v3.7M18.2 7.2l1.4-1.4"/></svg>';
const ESITO_T={si:"Sì",no:"No",funziona:"Funziona",non_funziona:"Non funziona",fatto:"Sì",salta:"No"};
const richDopo=()=>{try{return JSON.parse(localStorage.getItem("simapex_rich_dopo")||"{}")}catch(e){return{}}};
async function disegnaRichieste(){const L=$("richLista");try{const j=await api("/api/richieste");const T=j.tutte||j.aperte.map(r=>Object.assign({risposta:null},r)),dopo=richDopo();
 const aperte=T.filter(r=>!r.risposta),fatte=T.filter(r=>r.risposta);
 if(!aperte.length&&!fatte.length){L.innerHTML='<p>Nessuna richiesta: puoi solo guidare.</p>';return}
 const tasti=r=>(r.tipo==="prova"?'<button class="pri" data-e="funziona" data-a="fatto">Funziona</button><button data-e="non_funziona">Non funziona</button>':'<button class="pri" data-e="si" data-a="fatto">Sì</button><button data-e="no" data-a="salta">No</button>')+'<button data-e="dopo">Più tardi</button>';
 L.innerHTML=(aperte.length?aperte.map(r=>'<div class="rich'+(dopo[r.id]>Date.now()?' dopo':'')+'" data-id="'+esc(r.id)+'"><b>'+esc(r.titolo)+'</b><ol>'+r.passi.map(p=>"<li>"+esc(p)+"</li>").join("")+'</ol>'+(r.riga||r.tipo==="domanda"?'<input class="richRiga" maxlength="200" placeholder="Una riga, se vuoi (facoltativa)" style="width:100%;margin:0 0 .6em">':'')+'<div class="row">'+tasti(r)+'</div></div>').join(""):'<p>Nessuna richiesta aperta: puoi solo guidare.</p>')
  +(fatte.length?'<h3 style="margin:1em 0 .3em">Già risposte</h3>'+fatte.map(r=>'<div class="rich fatta"><b>'+esc(r.titolo)+'</b><div class="mu">Risposta: <b>'+esc(ESITO_T[r.risposta.esito]||r.risposta.esito)+'</b>'+(r.risposta.testo?' · «'+esc(r.risposta.testo)+'»':'')+' · dal '+(r.risposta.da==="telefono"?"telefono":"PC")+'</div></div>').join(""):"");
 L.querySelectorAll("button[data-e]").forEach(b=>b.onclick=async()=>{const c=b.closest(".rich"),id=c.dataset.id;
  if(b.dataset.e==="dopo"){const d=richDopo();d[id]=Date.now()+12*3600e3;try{localStorage.setItem("simapex_rich_dopo",JSON.stringify(d))}catch(e){}disegnaRichieste();return}
  const t=c.querySelector(".richRiga"),r=await api("/api/richieste/risposta",{id,esito:b.dataset.e,testo:t?t.value.trim():""});
  if(r&&r.gia)alert("Questa richiesta era già stata risposta dal "+(r.gia.da==="telefono"?"telefono":"PC")+": "+(ESITO_T[r.gia.esito]||r.gia.esito)+".");
  autoInvia();await giro();disegnaRichieste()})}catch(e){L.textContent="Non riesco a leggere le richieste."}}
async function disegnaObiettivo(){const B=$("obTesto");try{const j=await api("/api/obiettivo?g="+encodeURIComponent(GSEL||""));const o=j.obiettivo;if(!o){B.textContent="Entra in pista: ti dico l'obiettivo.";return}
 B.innerHTML="<b>Fase "+esc(String(o.fase))+": "+esc(o.titolo)+"</b><p>"+esc(o.testo)+"</p>"+(o.esito?"<p class=\"mu\">Ultima sessione: "+esc(o.esito)+"</p>":"")}catch(e){B.textContent="Non riesco a leggere l'obiettivo."}}
async function disegnaCoach(){const B=$("coachTesto");try{const j=await api("/api/coach?g="+encodeURIComponent(GSEL||""));const c=j.coach;if(!c){B.textContent="Dopo aver guidato qualche giro ti dico dove perdi tempo e UNA cosa da migliorare.";return}
 B.innerHTML="<ol>"+c.righe.map(x=>"<li>"+esc(x)+"</li>").join("")+"</ol>"}catch(e){B.textContent="Non riesco a leggere il coach."}}
function tms(x){const m=/^(\d):(\d\d)[.,](\d{3})$/.exec((x||"").trim());return m?(+m[1])*60000+(+m[2])*1000+(+m[3]):null}
let COM={};
async function disegnaCommunity(){const B=$("comTesto");try{const j=await api("/api/community?g="+encodeURIComponent(GSEL||""));COM=j;const c=j.community;B.textContent=c?c.testo:"Ancora nessun tempo salvato per "+(j.pista||"questa pista")+". Incolla la pagina dei risultati o scrivi i tre tempi."}catch(e){B.textContent="Non riesco a leggere i tempi."}}
async function salvaCommunity(body){const r=await fetch("/api/community",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.assign({auto:COM.auto,pista:COM.pista},body))}).then(x=>x.json());if(!r.ok)$("comTesto").textContent=r.errore||"Non riuscito.";else disegnaCommunity()}
$("comLeggi").addEventListener("click",()=>{const u=$("comUrl").value.trim();if(u)salvaCommunity({url:u})});
$("comSalva").addEventListener("click",()=>{const p=tms($("comP").value),m=tms($("comM").value),u=tms($("comU").value);if(p&&m&&u)salvaCommunity({primo_ms:p,mediana_ms:m,ultimo_ms:u});else $("comTesto").textContent="Scrivi i tempi così: 1:34.500"});

/* ---------- COMMUNITY + CALENDARIO ---------- */
const ETI={"fattibile":"ok","tosta":"tosta","fuori orario":"fuori"};
const VUOTO_GARE={"ACC":["Nessuna gara ACC adatta nei prossimi giorni.","Riprova più avanti: l'elenco cambia ogni giorno."],
 "Le Mans Ultimate":["Nessuna gara di Le Mans Ultimate trovata nei prossimi giorni.","Qui vedo solo i campionati pubblici di SimGrid. Le gare giornaliere del gioco si vedono dentro Le Mans Ultimate (Race Control): da fuori non si leggono. Riprova più avanti."],
 "F1 25":["Nessuna gara F1 25 trovata nei prossimi giorni.","F1 25 non ha un programma pubblico delle gare online: qui compaiono solo i campionati su SimGrid. Riprova più avanti o chiedi a una lega di piloti."]};
const SIGLE_GIOCO={"ACC":"ACC","Le Mans Ultimate":"LMU","F1 25":"F1 25"};
/* q22: «Aggiungi al mio calendario» = apre Google Calendar con la gara gia' compilata (un tocco su «Salva»; nessun accesso, nessuna chiave) */
function linkGoogle(e){const iso=e.inizio_utc;if(!iso)return"";const d=new Date(iso+"Z"),f=x=>x.toISOString().replace(/[-:]/g,"").slice(0,15)+"Z",fine=new Date(d.getTime()+(e.durata_min||90)*60000);
 const t=e.titolo||e.nome||"Gara SimGrid";return"https://calendar.google.com/calendar/render?action=TEMPLATE&text="+encodeURIComponent(t)+"&dates="+f(d)+"/"+f(fine)+"&details="+encodeURIComponent([e.sigla||e.gioco||"",(e.classi||[]).join(", "),e.link||""].filter(Boolean).join("\n"))+"&location="+encodeURIComponent(e.pista||"")}
const bottoneGoogle=e=>"";      // 16/12: le gare vanno nel calendario Google da sole, niente tasto
/* 16/12: Gare e calendario riscritte per Otto: «Le tue gare», «Ti consiglio» (max 3, col perché), poi tutte le altre chiuse */
const GG=["dom","lun","mar","mer","gio","ven","sab"],MM=["gen","feb","mar","apr","mag","giu","lug","ago","set","ott","nov","dic"];
function quandoBello(q,corto){const m=String(q||"").match(/^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/);if(!m)return esc(q||"");const d=new Date(+m[1],m[2]-1,+m[3]),o=new Date();o.setHours(0,0,0,0);
 const n=Math.round((d-o)/864e5);return(n===0?"Oggi":n===1?"Domani":GG[d.getDay()]+" "+(+m[3])+" "+MM[m[2]-1])+(corto?" · ":" alle ")+m[4]+":"+m[5]}
const pistaCorta=p=>String(p||"").replace(/\s*\((WEC|ELMS|IMSA)\)\s*$/i,"");
const doveTxt=e=>[(e.classi||[]).join(", "),pistaCorta(e.pista)].filter(Boolean).join(" a ");
function perche(e){const m=e.motivi||[],r=[];
 if(m.includes("pista che conosci"))r.push("conosci "+(pistaCorta(e.pista)||"la pista"));
 if(m.includes("classe che hai guidato"))r.push("hai già guidato "+((e.classi||[]).length===1?"la "+e.classi[0]:"una di queste auto"));
 if(m.includes("di sera"))r.push("è di sera, dopo il lavoro");
 if(m.includes("italiana"))r.push("è organizzata da italiani");
 if(!r.length)r.push("è sul gioco che usi");const t=r.join(", ");return t.charAt(0).toUpperCase()+t.slice(1)+"."}
async function disegnaEventi(forza){const B=$("evLista"),M=$("evMie");try{const j=await api("/api/eventi?g="+encodeURIComponent(GSEL||"")+(forza?"&forza=1":""));if(j.occupato){B.textContent=M.textContent="Sei in pista: le gare si aprono ai box, per non pesare sul gioco.";return}
 const ev=j.eventi||[],mie=ev.filter(e=>e.iscritto),altre=ev.filter(e=>!e.iscritto),cons=(j.consigli||[]).filter(e=>!e.iscritto&&(!e.inizio_utc||new Date(e.inizio_utc+"Z")-Date.now()>=864e5));
 if(mie.length){const gr={};mie.forEach(e=>{const k=e.campionato||e.link||e.id||e.nome;(gr[k]=gr[k]||[]).push(e)});
  M.innerHTML=Object.values(gr).map(L=>{const e0=L[0];return`<div class="rich"><b>${esc(String(e0.nome||"").replace(/\s*·\s*gara \d+ di \d+$/,""))}</b>${e0.simgrid&&e0.campionato?` <button data-x="${esc(e0.campionato)}">Togli</button>`:(!e0.simgrid?` <button data-i="${esc(e0.id)}" data-s="0">Non sono più iscritto</button>`:"")}`+
   L.map(e=>`<div>${quandoBello(e.quando)}${e.pista?" · "+esc(pistaCorta(e.pista)):""} ${bottoneGoogle(e)}</div>`).join("")+"</div>"}).join("")}
 else M.innerHTML="Nessuna gara a cui sei iscritto. Quando ti iscrivi su SimGrid, incolla il link qui sotto (o dal telefono: Condividi › Simapex).";
 $("evConsigliCard").hidden=!cons.length;
 $("evConsigli").innerHTML=cons.map(e=>`<div class="rich"><b>${quandoBello(e.quando)}</b> · ${esc(e.nome)}<div class="mu">${esc(doveTxt(e))}</div><div><b>Perché:</b> ${esc(perche(e))}</div>${e.link?`<a class="bott" href="${esc(e.link)}" target="_blank" rel="noopener">Apri su SimGrid per iscriverti</a> `:""}<button data-i="${esc(e.id)}" data-s="1">Mi sono iscritto</button></div>`).join("");
 $("evQuante").textContent=altre.length?"("+altre.length+")":"";
 if(!altre.length){const v=VUOTO_GARE[GSEL]||["Nessuna gara nei prossimi giorni.","Riprova più avanti: l'elenco cambia ogni giorno."];B.innerHTML=j.online?`<b>${esc(v[0])}</b><br>${esc(v[1])}`:"Non riesco a leggere il calendario (internet?). Riprova quando torna la rete."}
 else B.innerHTML=altre.map(e=>`<div class="rich"><b>${quandoBello(e.quando)}</b>${e.etichetta&&e.etichetta!=="fattibile"?` <span class="pill">${e.etichetta==="tosta"?"lunga":"orario scomodo"}</span>`:""}${e.italiana?" 🇮🇹":""}<div>${e.link?`<a href="${esc(e.link)}" target="_blank" rel="noopener">${esc(e.nome)}</a>`:esc(e.nome)}</div><div class="mu">${esc(doveTxt(e))}</div><button data-i="${esc(e.id)}" data-s="1">Mi sono iscritto</button> <button data-q="${esc(e.quando)}" data-t="${esc(e.nome)}" data-g="${esc(e.gioco)}">Metti nel mio calendario</button></div>`).join("");
 const S=$("s-community");
 S.querySelectorAll("button[data-q]").forEach(b=>b.onclick=()=>calPost({azione:"aggiungi",quando:b.dataset.q,titolo:b.dataset.t,tipo:"gara",online:true,gioco:b.dataset.g}));
 S.querySelectorAll("button[data-x]").forEach(b=>b.onclick=async()=>{if(!confirm("Tolgo questo campionato da Simapex? Su SimGrid non cambia niente."))return;try{await api("/api/gara-link",{togli:b.dataset.x});disegnaEventi();disegnaCal()}catch(e){}});
 S.querySelectorAll("button[data-i]").forEach(b=>b.onclick=async()=>{try{await fetch("/api/iscrizione",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:b.dataset.i,si:b.dataset.s==="1"})});disegnaEventi()}catch(e){}})}catch(e){B.textContent=M.textContent="Non riesco a leggere le gare."}}
async function calPost(body){try{const r=await fetch("/api/calendario",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.assign({gioco:GSEL},body))}).then(x=>x.json());if(r.ok)disegnaCal(r.voci)}catch(e){}}
async function disegnaCal(v){const B=$("calLista");try{if(!v)v=(await api("/api/calendario?g="+encodeURIComponent(GSEL||""))).voci;if(!v.length){B.textContent="Vuoto. Tocca «Proponi la prossima» o «Segna» su una gara.";return}
 const MMF=["gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre"],GGF=["Dom","Lun","Mar","Mer","Gio","Ven","Sab"];
 const dataIt=q=>{const m=String(q||"").match(/^(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d))?/);if(!m)return esc(q||"");const d=new Date(+m[1],m[2]-1,+m[3]);return GGF[d.getDay()]+" "+(+m[3])+" "+MMF[m[2]-1]+(m[4]?", "+m[4]+":"+m[5]:"")};
 B.innerHTML=v.map(x=>{if(x.sola_lettura){const p=String(x.titolo||"").split(" · "),pista=pistaCorta(p.length>1?p[p.length-1]:x.titolo),camp=p.length>1?p.slice(0,-1).join(" · "):"";
   return`<div class="rich"><div class="mu">${dataIt(x.quando)} · ${esc(x.sigla||"SimGrid")}</div><div style="font-size:1.25em;font-weight:700">${esc(pista)}</div>${camp?`<div class="mu">${esc(camp)}</div>`:""}${x.benzina&&x.benzina.testo?`<details open><summary>Benzina per la gara</summary><div>${esc(x.benzina.testo)}</div><small class="mu">${esc(x.benzina.base||"")}${x.benzina.nome_auto?" · "+esc(x.benzina.nome_auto):""}. Il giorno della gara Simapex lo ricalcola in garage.</small></details>`:""}${x.setup&&x.setup.righe&&x.setup.righe.length?`<details><summary>Setup consigliato</summary><div class="mu">Circuito ${esc(x.setup.circuito)}. Prima carica ${esc(x.setup.carica)}.</div><ul>${x.setup.righe.map(r=>"<li><b>"+esc(r.voce)+"</b>: "+esc(r.cosa)+"<br><small>"+esc(r.motivo)+"</small></li>").join("")}</ul><small>${esc(x.setup.nota)}</small></details>`:""}${x.link?`<a href="${esc(x.link)}" target="_blank" rel="noopener">Apri su SimGrid</a>`:""}</div>`}
  return`<div class="rich${x.fatto?" fatto":""}"><b>${dataIt(x.quando)}</b> ${esc(x.titolo)} ${x.online?"(online)":""}${x.tipo==="proposta"?" <i>proposta</i>":""}${x.nota?"<div class=mu>"+esc(x.nota)+"</div>":""} <button data-f="${x.id}">Fatto</button> <button data-d="${x.id}">Togli</button></div>`}).join("");
 B.querySelectorAll("button[data-f]").forEach(b=>b.onclick=()=>calPost({azione:"fatto",id:+b.dataset.f}));B.querySelectorAll("button[data-d]").forEach(b=>b.onclick=()=>calPost({azione:"togli",id:+b.dataset.d}))}catch(e){B.textContent="Non riesco a leggere il calendario."}}
async function aggiungiGara(){const v=$("gcLink").value.trim(),m=$("gcMsg");if(!v){m.textContent="Incolla prima il link della gara.";return}m.textContent="Leggo la gara...";
 try{const j=await api("/api/gara-link",{link:v});if(j.ok){$("gcLink").value="";m.textContent="Aggiunta: "+j.nome+" ("+j.gare+(j.gare===1?" gara":" gare")+" in calendario, ora italiana). Sei segnato «Iscritto».";disegnaEventi();disegnaCal()}else m.textContent=j.errore||"Non riesco a leggere quel link."}catch(e){m.textContent="Non sono riuscito ad aggiungere la gara."}}
async function gcalVedi(){const st=$("gcalSt");try{const j=await (await fetch("/api/gcal")).json();$("gcalInizia").hidden=j.collegato;$("gcalOra").hidden=!j.collegato;$("gcalToglie").hidden=!j.collegato;if(j.collegato){$("gcalPassi").hidden=true;st.textContent=j.errore?j.errore:(j.ultimo_ok?"Collegato: "+j.n+(j.n===1?" gara futura è":" gare future sono")+" nel tuo Google Calendar e si aggiornano da sole (ora, pista, programma). Ultimo controllo: "+new Date(j.ultimo_ok*1000).toLocaleString("it-IT",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"})+".":"Collegato: sto mettendo le gare nel calendario...")}else st.textContent="Ogni gara a cui sei iscritto finisce da sola nel tuo Google Calendar, con ora italiana, pista e programma. Lo colleghi una volta sola."}catch(e){st.textContent="Non riesco a leggere lo stato."}}
$("gcalInizia").onclick=()=>{$("gcalPassi").hidden=false;$("gcalInizia").hidden=true};
$("gcalCopia").onclick=async()=>{const m=$("gcalMsg");try{const j=await api("/api/gcal",{azione:"prepara"});await navigator.clipboard.writeText(j.script);m.textContent="Codice copiato. Ora incollalo nello script di Google (passo 2)."}catch(e){m.textContent="Non sono riuscito a copiare il codice."}};
$("gcalCollega").onclick=async()=>{const m=$("gcalMsg"),u=$("gcalUrl").value.trim();if(!u){m.textContent="Incolla prima l'indirizzo.";return}m.textContent="Provo lo script...";try{const j=await api("/api/gcal",{azione:"collega",url:u});if(j.ok){$("gcalUrl").value="";m.textContent="Fatto: le tue gare vanno nel Google Calendar.";gcalVedi();setTimeout(gcalVedi,2000);setTimeout(gcalVedi,8000)}else m.textContent=j.errore||"Non riesco a collegarlo."}catch(e){m.textContent="Non sono riuscito a collegarlo."}};
$("gcalOra").onclick=async()=>{await api("/api/gcal",{azione:"ora"});$("gcalMsg").textContent="Aggiorno il calendario...";setTimeout(gcalVedi,6000)};
$("gcalToglie").onclick=async()=>{await api("/api/gcal",{azione:"scollega"});$("gcalMsg").textContent="Scollegato. Le gare già nel calendario restano.";gcalVedi()};
gcalVedi();
$("gcAggiungi").onclick=aggiungiGara;$("gcLink").addEventListener("keydown",e=>{if(e.key==="Enter")aggiungiGara()});
$("evAgg").onclick=()=>disegnaEventi(true);$("calProp").onclick=()=>calPost({azione:"proponi"});
$("calAdd").onclick=()=>{const q=$("calQ").value.replace("T"," "),t=$("calT").value.trim();if(q&&t){calPost({azione:"aggiungi",quando:q,titolo:t});$("calT").value=""}};

function lmuTempo(x){if(!x)return"-";const m=Math.floor(x/60),s=(x%60).toFixed(3);return m+":"+(s<10?"0":"")+s}
function lmuDisegna(d){const E=$("lmuDati");if(!d||!d.aperto){E.className="st";E.textContent="Le Mans Ultimate non è aperto.";return}
 if(d.problema){E.className="st ko";E.textContent=d.problema;return}
 if(!d.mappa_trovata){E.className="st";E.textContent="Gioco aperto, in attesa dei dati...";return}
 if(!d.in_pista){E.className="st ok";E.textContent="Collegato. Entra in macchina per vedere i dati."+(d.pista?" Pista: "+d.pista:"");return}
 const g=(d.gomme||[]).map(w=>w.pressione==null?"-":Math.round(w.pressione)).join(" / ");
 E.className="st "+(d.dubbi&&d.dubbi.length?"ko":"ok");
 E.innerHTML=esc((d.auto||"")+" - "+(d.pista||""))+"<br>"+esc(d.sessione||"")+(d.posizione?" · P"+d.posizione:"")+" · giro "+(d.giri_fatti??d.giro??"-")
  +"<br>"+(d.velocita??"-")+" km/h · marcia "+(d.marcia===-1?"R":d.marcia===0?"N":d.marcia)+" · "+(d.giri_motore??"-")+" giri/min"
  +"<br>Benzina "+(d.benzina??"-")+" l"+(d.energia_virtuale?" · energia "+d.energia_virtuale+"%":"")+" · ultimo "+lmuTempo(d.ultimo_giro)+" · migliore "+lmuTempo(d.miglior_giro)
  +"<br>Pressioni (kPa) "+g+(d.ai_box?" · ai box":"")+(d.dubbi&&d.dubbi.length?"<br>Alcuni numeri sembrano strani: lo controllo io.":"")}
async function lmuAggiorna(){if(!LMUG())return;try{const j=await api("/api/lmu-stato");lmuDisegna(j.dati);const p=j.prova;if(p&&p.stato!=="fermo")$("lmuMsg").textContent=(p.stato==="in corso"?p.n+"/30 - ":"")+p.msg}catch(e){}}
setInterval(()=>{if(schermo==="pronto"&&LMUG())lmuAggiorna()},2000);
$("lmuVer").onclick=async()=>{try{await fetch("/api/lmu-verifica",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})}catch(e){}$("lmuMsg").textContent="Avvio...";lmuAggiorna()};

/* Allenamento (q11): scegli un tema, esercizio di 5-10 minuti con obiettivo misurabile */
let ALLENA={d:null,aperto:""};
/* Scelta a voce del tema (3b): conferma brevissima, tema sullo schermo, consigli accesi. Vale per questa sessione e per le prossime finché Otto non lo cambia */
function temaChip(d){const c=$("temaChip");if(!c)return;const t=d&&d.scelta&&(d.temi||[]).find(x=>x.tema===d.scelta);c.hidden=!t;if(t)c.textContent="Allenamento: "+(d.area?d.area+" · ":"")+t.titolo}
async function scegliTemaVoce(tv){try{const g=(typeof GSEL!=="undefined"&&GSEL)||"";const d=await api("/api/allenamento",{g,tema:tv});ALLENA.d=d;ALLENA.aperto=d.scelta||"";consigliImposta(true);temaChip(d);
 const t=(d.temi||[]).find(x=>x.tema===d.scelta);if(!t){rispondiVoce("Non riesco.");return}
 rispondiVoce("Ok, "+(tv==="guida"?"guida: ":"")+t.titolo.toLowerCase()+".");if($("allenaCorpo")&&schermo==="allena")disegnaAllena()}catch(x){rispondiVoce("Non riesco.")}}
setTimeout(()=>{try{const g=(typeof GSEL!=="undefined"&&GSEL)||"";api("/api/allenamento"+(g?"?g="+encodeURIComponent(g):"")).then(d=>{ALLENA.d=d;temaChip(d)}).catch(()=>{})}catch(e){}},4000);
async function disegnaAllena(){const el=$("allenaCorpo");if(!el)return;try{const g=(typeof GSEL!=="undefined"&&GSEL)||"";
 ALLENA.d=await api("/api/allenamento"+(g?"?g="+encodeURIComponent(g):""));el.innerHTML=AllenaHtml(ALLENA.d,ALLENA.d.schede,{puoScegliere:true,aperto:ALLENA.aperto,consigli:consigliOn()})}catch(x){el.innerHTML='<div class="card"><p class="mu">Il programma non risponde.</p></div>'}}
document.addEventListener("click",async ev=>{const b=ev.target.closest&&ev.target.closest("#allenaCorpo [data-alle],#allenaCorpo [data-alle-scegli],#allenaCorpo [data-consigli]");if(!b)return;
 if(b.dataset.consigli){consigliImposta(b.dataset.consigli==="1");return}
 if(b.dataset.alle){ALLENA.aperto=ALLENA.aperto===b.dataset.alle?"":b.dataset.alle;$("allenaCorpo").innerHTML=AllenaHtml(ALLENA.d,ALLENA.d.schede,{puoScegliere:true,aperto:ALLENA.aperto,consigli:consigliOn()});return}
 try{const g=(typeof GSEL!=="undefined"&&GSEL)||"";ALLENA.d=await api("/api/allenamento",{g,tema:b.dataset.alleScegli});temaChip(ALLENA.d);ALLENA.aperto=b.dataset.alleScegli;$("allenaCorpo").innerHTML=AllenaHtml(ALLENA.d,ALLENA.d.schede,{puoScegliere:true,aperto:ALLENA.aperto,consigli:consigliOn()})}catch(x){}});

/* ---------- q17: TEMPI COMMUNITY (Le Mans Ultimate) ---------- */
function lvPill(l){return l?` <span class="pill on" title="Livello rispetto ai tempi della community (foglio di terzi, uso personale)">${esc(Number(l.pct).toFixed(1).replace(".",","))}% · ${esc(l.sigla)}</span>`:""}
const TCM={d:null,cl:"",p:"",q:""};
const tcT=x=>{const t=x/1000,m=Math.floor(t/60);return m+":"+(t-m*60).toFixed(2).padStart(5,"0")};
const tcData=ts=>ts?new Date(ts*1000).toLocaleDateString("it-IT",{day:"2-digit",month:"2-digit",year:"numeric"}):"";
async function disegnaTcomm(){try{const j=await api("/api/m/livelli");
 if(!j||!j.classi){$("tcRis").innerHTML='<p class="mu">Non ho ancora i tempi della community: Simapex li scarica da solo (una volta a settimana) quando il gioco non è in pista. Il foglio originale: <a href="'+esc((j&&j.link)||"#")+'" target="_blank" rel="noopener">aprilo qui</a>.</p>';return}
 TCM.d=j;tcmDisegna()}catch(e){if(!TCM.d)$("tcRis").innerHTML='<p class="mu">Non riesco a leggere i tempi.</p>'}}
function tcmPiste(){const d=TCM.d,tutte=Object.keys(d.classi[TCM.cl]||{}),q=TCM.q.trim().toLowerCase();let p=q?tutte.filter(x=>x.toLowerCase().includes(q)):tutte;return p.length?p:tutte}
function tcmRis(){const d=TCM.d,R=(d.classi[TCM.cl]||{})[TCM.p];if(!R){$("tcRis").innerHTML='<div class="card"><p class="mu">Per questa pista non ci sono tempi in questa classe.</p></div>';return}
 const q=TCM.q.trim().toLowerCase();
 let h=`<div class="card"><h2>${esc(TCM.p)} · ${esc(TCM.cl)}</h2><p class="mu">Fasce di livello del foglio e tempo da cui iniziano.</p><table class="cmpt">`+(d.fasce||[]).map(f=>`<tr><td><b>${esc(f.nome)}</b> <span class="mu">${f.da===100?"~100%":f.da===f.a?f.da+"%":f.da+"–"+f.a+"%"}</span></td><td>${esc(tcT(R.t[d.pct.indexOf(f.da)]))}</td></tr>`).join("")+"</table></div>";
 let A=R.auto||[];if(q){const m=A.filter(x=>x[0].toLowerCase().includes(q));if(m.length)A=m}
 if(A.length)h+=`<div class="card"><h2>Auto di questa classe</h2><p class="mu">Il giro più veloce di ognuna nel foglio.</p><table class="cmpt">`+A.map(x=>`<tr><td>${esc(x[0])}</td><td>${esc(tcT(x[1]))}</td></tr>`).join("")+"</table></div>";
 $("tcRis").innerHTML=h}
function tcmDisegna(){const d=TCM.d,cls=Object.keys(d.classi);if(!TCM.cl||!d.classi[TCM.cl])TCM.cl=d.classi.LMGT3?"LMGT3":cls[0];
 $("tcClassi").innerHTML=cls.map(c=>`<button data-tcc="${esc(c)}" class="${c===TCM.cl?"act":""}">${esc(c)}</button>`).join("");
 const piste=tcmPiste();if(!TCM.p||!piste.includes(TCM.p))TCM.p=piste[0];
 $("tcPista").innerHTML=piste.map(x=>`<option${x===TCM.p?" selected":""}>${esc(x)}</option>`).join("");tcmRis();
 $("tcPiede").innerHTML=`Fonte: ${esc(d.fonte||"")}. Foglio aggiornato il ${esc(d.foglio||"?")}; copia sul PC scaricata il ${esc(tcData(d.scaricato))}. Funziona anche senza rete (si usa l'ultima copia). Dati di terzi, solo per uso personale. <a href="${esc(d.link||"#")}" target="_blank" rel="noopener">Apri il foglio originale</a>`}
$("tcClassi").onclick=e=>{const b=e.target.closest("button[data-tcc]");if(b&&TCM.d){TCM.cl=b.dataset.tcc;TCM.p="";tcmDisegna()}};
$("tcPista").onchange=e=>{TCM.p=e.target.value;tcmRis()};
$("tcQ").oninput=e=>{if(!TCM.d)return;TCM.q=e.target.value;const piste=tcmPiste();if(!piste.includes(TCM.p))TCM.p=piste[0];
 $("tcPista").innerHTML=piste.map(x=>`<option${x===TCM.p?" selected":""}>${esc(x)}</option>`).join("");tcmRis()};

/* g01d: conferma di un appunto nei livelli Muto e Solo appunti: una scritta piccola per 3 secondi in basso, senza cambiare schermata */
window.scrittaNota=function(t){try{let e=document.getElementById("notaScritta");if(!e){e=document.createElement("div");e.id="notaScritta";e.setAttribute("role","status");e.setAttribute("aria-live","polite");
 e.style.cssText="position:fixed;left:50%;bottom:14px;transform:translateX(-50%);background:rgba(20,24,32,.92);color:#fff;padding:5px 12px;border-radius:14px;font-size:13px;z-index:9999;pointer-events:none;display:none";document.body.appendChild(e)}
 e.textContent=String(t||"");e.style.display="block";clearTimeout(e._t);e._t=setTimeout(()=>{e.style.display="none"},3000)}catch(x){}};
