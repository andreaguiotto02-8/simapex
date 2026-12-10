"use strict";
/* Confronto sulla pista, sul PC: sta in cima a «Confronto giri». Il disegno è in telefono/confronto.js. */
const cfPcAggiorna=ConfrontoSX.selettore($("cfPc"),url=>api(url.indexOf("/api/confronto/elenco")===0?url+"?g="+encodeURIComponent(GSEL||""):url));
{const prima=vai;vai=function(s){prima(s);if(s==="sessioni")cfPcAggiorna()}}
setInterval(()=>{if(schermo==="sessioni"&&!(ST.collegato&&!ST.in_box&&(ST.velocita||0)>20))cfPcAggiorna()},15000);

/* q10: ROTAZIONE DEI CIRCUITI uguale su PC e telefono. Il programma la tiene (rotazioni.json) e la mette in pari
   con i dati online; qui si legge ogni minuto e si manda subito quando la cambi. */
ConfrontoSX.onRot=(p,g)=>{api("/api/rotazioni",{pista:p,g}).catch(()=>{})};
async function rotLeggi(){try{const j=await api("/api/rotazioni");if(ConfrontoSX.rotUnisci(j)){tracciato=null;pistaMappa=null;if(schermo==="sessioni"&&sesAperta)apriSessione(sesAperta)}}catch(e){}}
rotLeggi();setInterval(()=>{if(!(ST.collegato&&!ST.in_box&&(ST.velocita||0)>20))rotLeggi()},60000);
$("rep").addEventListener("change",e=>{const r=e.target.closest&&e.target.closest("input[data-rotlib]");if(!r||!ultimaSes)return;rotSet(ultimaSes.pista,+r.value);tracciato=null;pistaMappa=null;apriSessione(sesAperta)});
