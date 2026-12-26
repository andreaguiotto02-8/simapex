"use strict";
/* 0.86.0 MODALITÀ SILENZIOSA (lezioni di coaching, chiamate): resta solo il cruscotto di guida e Simapex continua a registrare
   telemetria, giri e tempi. Niente voce, bip, radio, consigli, setup letti ai box né schermate che cambiano da sole.
   Si accende con il tasto «Silenzioso» in alto (anche dal cruscotto) e resta ricordata finché non la spegni. */
const SIL={on:false};
try{SIL.on=localStorage.getItem("simapex_muto")==="1"}catch(e){}
(()=>{const zitti=["emetti","parla","bip","parlaNormale","parlaPot","aiDici","rispondiVoce","micInizia","ingegnere","annuncioGira","svuotaCoda"];
 for(const n of zitti){const o=window[n];if(typeof o!=="function")continue;window[n]=function(){if(SIL.on)return;return o.apply(this,arguments)}}
 const rf=window.radioFinePronta;if(typeof rf==="function")window.radioFinePronta=function(f){if(!SIL.on)return rf.apply(this,arguments)}})();
function silDisegna(){document.body.classList.toggle("silenzioso",SIL.on);
 for(const id of ["silBtn","silCrusc"]){const b=$(id);if(!b)continue;b.textContent=id==="silCrusc"?(SIL.on?"🔇 Silenzioso":"🔈 Voce accesa"):SIL.on?"🔇 Silenzioso: acceso (tocca per spegnere)":"🔇 Silenzioso";b.title=SIL.on?"Tocca per spegnere la modalità silenziosa":"Solo cruscotto e registrazione: niente voce, radio e consigli";b.classList.toggle("on",SIL.on);b.setAttribute("aria-pressed",SIL.on?"true":"false")}}
let SIL_ACCESO_PRIMA=false;
function silImposta(on){SIL.on=!!on;try{localStorage.setItem("simapex_muto",on?"1":"0")}catch(e){}
 api("/api/silenzioso",{on:SIL.on}).catch(()=>{});
 if(SIL.on){try{zittisci()}catch(e){}try{$("radioTxt").hidden=true}catch(e){}try{ING.coda=[]}catch(e){}
  try{if(!$("novita").hidden)$("novOk").click()}catch(e){}
  try{if(typeof cruscotto==="function"){cruscotto(true);if(typeof tvDici==="function")tvDici({cruscotto:true,schermo:"guida"})}else vai("guida")}catch(e){}}
 /* 0.91.3: spegnendo il Silenzioso si torna a Simapex (prima restava bloccato sul cruscotto) */
 else if(SIL_ACCESO_PRIMA){try{if(typeof inCruscotto==="function"&&inCruscotto())esciCruscotto()}catch(e){}}
 SIL_ACCESO_PRIMA=SIL.on;silDisegna()}
{const b=document.createElement("button");b.id="silBtn";b.className="silBtn";b.title="Solo cruscotto e registrazione: niente voce, radio e consigli";
 b.onclick=()=>silImposta(!SIL.on);const ing=$("ingBtn");if(ing&&ing.parentNode)ing.parentNode.insertBefore(b,ing.nextSibling);
 const c=document.createElement("button");c.id="silCrusc";c.className="silBtn";c.onclick=()=>silImposta(!SIL.on);document.body.appendChild(c)}
/* all'avvio: se era accesa resta accesa (anche dopo un aggiornamento), e il programma lo sa */
/* f02: all'avvio si ricorda soltanto lo stato: la schermata NON cambia da sola (a01), niente cruscotto, niente riga nel registro */
SIL_ACCESO_PRIMA=SIL.on;silDisegna();if(SIL.on)api("/api/silenzioso",{on:true,avvio:true}).catch(()=>{});
