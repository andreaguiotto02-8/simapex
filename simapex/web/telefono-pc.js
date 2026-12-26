"use strict";
/* IL TELEFONO COMANDA: il PC ascolta i comandi (arrivano subito, senza controllare in continuazione) e tiene allineata la vista.
   Tastiera e volante restano come prima: quello che si fa qui viene raccontato al telefono. */
let TV=null,tvApplico=false,tvEs=null;
const tvDici=patch=>api("/api/m/vista",patch).catch(()=>{});
function cruscotto(si){document.body.classList.toggle("cruscotto",si);$("cruscEsci").hidden=!si;
 if(si){if(!$("novita").hidden)$("novOk").click();if(schermo!=="guida")vai("guida");okSchede()}}
const inCruscotto=()=>document.body.classList.contains("cruscotto");
function esciCruscotto(){cruscotto(false);tvDici({cruscotto:false})}
$("cruscEsci").onclick=esciCruscotto;
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&inCruscotto())esciCruscotto()});
{const prima=vai;vai=function(s){prima(s);if(s==="dafare"&&typeof avvisoNascondi==="function")avvisoNascondi();if(inCruscotto()&&s!=="guida")cruscotto(false);if(!tvApplico)tvDici(inCruscotto()?{schermo:s}:{schermo:s,cruscotto:false})}}
{const prima=daFareLeggi;daFareLeggi=function(){const r=prima();if(!tvApplico)tvDici({df_passo:dfPasso});return r}}
$("ingVoce").addEventListener("change",()=>tvDici({voce:$("ingVoce").checked}));
async function tvRisposta(q,id){let t=null;
 try{t=await rispostaFissa(q,"telefono")||rispostaLocale(q);if(!t){const d=Object.assign({},ST,{blocchi:ING.blocchi});delete d.funzioni;const j=await api("/api/ingegnere",{domanda:q,dati:d});t=j.ok?j.risposta:"Non riesco: "+j.errore}}catch(e){t="Non riesco a rispondere adesso."}
 if(TV&&TV.voce)rispondiVoce(t);else{ING.msgs.unshift({t:new Date(),testo:t})}
 tvDici({box:{q,id,r:t}})}
async function tvSetup(passo,leggi){if(!DF||!passiDaFare().length)await window.disegnaDaFare();
 const P=passiDaFare();dfPasso=Math.max(-1,Math.min(P.length-1,passo));if(DF)daFareMostra();
 if(leggi&&TV.voce&&P[dfPasso])daFareDi(P[dfPasso].voce)}
function tvRicevi(v){const p=TV;TV=v;
 if(!p){/* appena aperta: non si ripetono domande vecchie. a01: e la schermata non cambia da sola (prima qui si apriva il cruscotto) */if(v.da!=="tel")tvDici({voce:ING.voce,ing:window.ingStato?window.ingStato():""});return}
 if(v.da!=="tel")return;
 tvApplico=true;
 try{
  if(v.gioco&&v.gioco!==p.gioco)impostaGioco(v.gioco,"tel");
  if(v.voce!==p.voce){ING.voce=v.voce;$("ingVoce").checked=v.voce;try{localStorage.setItem("simapex_voce",v.voce?"1":"0")}catch(e){}}
  if(v.ing&&v.ing!==p.ing&&window.ingScegli&&(!window.ingStato||window.ingStato()!==v.ing))window.ingScegli(v.ing);   // h01: l'Ingegnere scelto dal telefono
  if(v.cruscotto!==p.cruscotto)cruscotto(v.cruscotto);
  if(v.segui&&!v.cruscotto&&(v.schermo!==p.schermo||v.cruscotto!==p.cruscotto||v.segui!==p.segui)&&v.schermo!==schermo){vai(v.schermo);okSchede()}
  if(v.leggi!==p.leggi||v.df_passo!==p.df_passo)tvSetup(v.df_passo,v.leggi!==p.leggi);
  if(v.aggiorna!==p.aggiorna){if(typeof CR!=="undefined")CR.leggi();if(window.disegnaDaFare)window.disegnaDaFare();if(window.disegnaAdesso)window.disegnaAdesso(true)}
  const b=v.box||{};
  if(b.id&&b.id!==(p.box||{}).id){if(b.cmd)azioneVolante(b.cmd);else if(b.q&&!b.r)tvRisposta(b.q,b.id)}
 }finally{tvApplico=false}}
function tvAscolta(){tvEs=new EventSource("/api/m/eventi");
 tvEs.addEventListener("vista",e=>tvRicevi(JSON.parse(e.data)));
 tvEs.onerror=()=>{if(tvEs.readyState===2){tvEs.close();setTimeout(tvAscolta,3000)}}}
tvAscolta();
/* nel cruscotto si segue il gioco che sta girando davvero, anche se ne era scelto un altro */
setInterval(()=>{if(inCruscotto()&&ST.altro_gioco)impostaGioco(ST.altro_gioco,"auto")},2000);
/* scheda «Telefono» nelle Impostazioni */
let tvInfo=null;
function tvDisegnaInfo(i){tvInfo=i;const q=$("telQr");if(q.dataset.s!==(i.attiva?i.qr:"")){q.dataset.s=i.attiva?i.qr:"";q.innerHTML=i.attiva?i.qr||"":""}
 $("telSt").textContent=!i.attiva?"Collegamento spento.":!i.in_ascolto?"Non riesco ad aprire il collegamento: chiudi e riapri Simapex.":!i.indirizzi.length?"Il PC non è collegato alla rete di casa.":i.telefoni?"✓ Telefono collegato.":"In attesa del telefono.";
 $("telUrl").textContent=i.url||"-";$("telOnOff").textContent=i.attiva?"Spegni il collegamento":"Accendi il collegamento"}
async function tvLeggiInfo(){try{tvDisegnaInfo(await api("/api/m/info"))}catch(e){}}
$("telOnOff").onclick=async()=>{if(!tvInfo)return;try{tvDisegnaInfo(await api("/api/m/rete",{attiva:!tvInfo.attiva}))}catch(e){}};
$("telNuovo").onclick=async()=>{try{tvDisegnaInfo(await api("/api/m/rete",{nuova_chiave:true}))}catch(e){}};
$("telCrusc").onclick=()=>{cruscotto(true);tvDici({cruscotto:true,schermo:"guida"})};
{const prima=vai;vai=function(s){prima(s);if(s==="dafare"&&typeof avvisoNascondi==="function")avvisoNascondi();if(s==="impostazioni")tvLeggiInfo()}}
setInterval(()=>{if(schermo==="impostazioni")tvLeggiInfo()},4000);
