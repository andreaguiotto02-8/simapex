"use strict";
/* 0.86.0 MODALITÀ SILENZIOSA (lezioni di coaching, chiamate): resta solo il cruscotto di guida e Simapex continua a registrare
   telemetria, giri e tempi. Niente voce, bip, radio, consigli, setup letti ai box né schermate che cambiano da sole.
   g01 (1.2.0): unica eccezione, il tasto radio ascolta SOLO per gli appunti («appunto: ...»): nessuna risposta, nessun consiglio, solo un bip corto quando l'appunto è segnato.
   Si accende con il tasto «Silenzioso» in alto (anche dal cruscotto) e resta ricordata finché non la spegni. */
const SIL={on:false};
const SIL_ORIG={mic:window.micInizia,chiedi:window.aiChiedi,bip:window.bip};
/* g01: bip dell'appunto (passa anche col Silenzioso); niente se Otto ha tolto la voce/i bip dell'ingegnere. ok=false: bip basso «non l'ho segnato» */
window.bipAppunto=function(ok){try{if(typeof ING!=="undefined"&&ING.voce===false)return;if(typeof SIL_ORIG.bip==="function")SIL_ORIG.bip(ok===false?420:1000,ok===false?150:70)}catch(e){}};
try{SIL.on=localStorage.getItem("simapex_muto")==="1"}catch(e){}
(()=>{const zitti=["emetti","parla","bip","parlaNormale","parlaPot","aiDici","rispondiVoce","ingegnere","annuncioGira","svuotaCoda"];
 for(const n of zitti){const o=window[n];if(typeof o!=="function")continue;window[n]=function(){if(SIL.on)return;return o.apply(this,arguments)}}
 const rf=window.radioFinePronta;if(typeof rf==="function")window.radioFinePronta=function(f){if(!SIL.on)return rf.apply(this,arguments)}})();
/* g01: col Silenzioso il tasto radio ascolta solo per gli appunti: il PC decide (solo_appunti), qui non si dice e non si esegue niente */
if(typeof SIL_ORIG.mic==="function")window.micInizia=function(){if(!SIL.on)return SIL_ORIG.mic.apply(this,arguments);
 try{if(ST.radio_ai&&navigator.mediaDevices)aiInizia()}catch(e){}};
if(typeof SIL_ORIG.chiedi==="function")window.aiChiedi=async function(audio,mic,t0,daTasto,gen,picco){
 if(!SIL.on)return SIL_ORIG.chiedi.apply(this,arguments);
 let esito=null;const ctl=new AbortController(),tm=setTimeout(()=>{try{ctl.abort()}catch(e){}},28000);
 try{const r=await fetch("/api/radio-ai",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({audio,mic,picco,solo_appunti:true}),signal:ctl.signal});
  const l=r.body.getReader(),dec=new TextDecoder();let resto="";
  for(;;){const{value,done}=await l.read();if(done)break;resto+=dec.decode(value,{stream:true});let i;
   while((i=resto.indexOf("\n"))>=0){const riga=resto.slice(0,i);resto=resto.slice(i+1);if(!riga.trim())continue;let ev=null;try{ev=JSON.parse(riga)}catch(e){continue}
    if(ev.appunto){esito=true;try{if(ev.appunto.scritta&&window.scrittaNota)window.scrittaNota(ev.appunto.scritta)}catch(e){}}else if(ev.appunto_no||(ev.errore&&ev.errore!=="niente")){if(esito===null)esito=false}}}
 }catch(e){if(esito===null)esito=false}
 clearTimeout(tm);if(esito!==null)window.bipAppunto(esito)};
function silDisegna(){document.body.classList.toggle("silenzioso",SIL.on);
 for(const id of ["silBtn","silCrusc"]){const b=$(id);if(!b)continue;b.textContent=id==="silCrusc"?(SIL.on?"🔇 Silenzioso":"🔈 Voce accesa"):SIL.on?"🔇 Silenzioso: acceso (tocca per spegnere)":"🔇 Silenzioso";b.title=SIL.on?"Tocca per spegnere la modalità silenziosa":"Solo cruscotto e registrazione: niente voce e consigli; il tasto radio ascolta solo per gli appunti";b.classList.toggle("on",SIL.on);b.setAttribute("aria-pressed",SIL.on?"true":"false")}}
let SIL_ACCESO_PRIMA=false;
function silImposta(on){SIL.on=!!on;try{localStorage.setItem("simapex_muto",on?"1":"0")}catch(e){}
 api("/api/silenzioso",{on:SIL.on}).catch(()=>{});
 if(SIL.on){try{zittisci()}catch(e){}try{$("radioTxt").hidden=true}catch(e){}try{ING.coda=[]}catch(e){}
  try{if(!$("novita").hidden)$("novOk").click()}catch(e){}
  try{if(typeof cruscotto==="function"){cruscotto(true);if(typeof tvDici==="function")tvDici({cruscotto:true,schermo:"guida"})}else vai("guida")}catch(e){}}
 /* 0.91.3: spegnendo il Silenzioso si torna a Simapex (prima restava bloccato sul cruscotto) */
 else if(SIL_ACCESO_PRIMA){try{if(typeof inCruscotto==="function"&&inCruscotto())esciCruscotto()}catch(e){}}
 SIL_ACCESO_PRIMA=SIL.on;silDisegna()}
{const b=document.createElement("button");b.id="silBtn";b.className="silBtn";b.title="Solo cruscotto e registrazione: niente voce e consigli; il tasto radio ascolta solo per gli appunti";
 b.onclick=()=>silImposta(!SIL.on);const ing=$("ingBtn");if(ing&&ing.parentNode)ing.parentNode.insertBefore(b,ing.nextSibling);
 const c=document.createElement("button");c.id="silCrusc";c.className="silBtn";c.onclick=()=>silImposta(!SIL.on);document.body.appendChild(c)}
/* all'avvio: se era accesa resta accesa (anche dopo un aggiornamento), e il programma lo sa */
/* f02: all'avvio si ricorda soltanto lo stato: la schermata NON cambia da sola (a01), niente cruscotto, niente riga nel registro */
SIL_ACCESO_PRIMA=SIL.on;silDisegna();if(SIL.on)api("/api/silenzioso",{on:true,avvio:true}).catch(()=>{});
