"use strict";
/* Confronto sulla pista, sul PC: sta in cima a «Confronto giri». Il disegno è in telefono/confronto.js. */
const cfPcAggiorna=ConfrontoSX.selettore($("cfPc"),url=>api(url.indexOf("/api/confronto/elenco")===0?url+"?g="+encodeURIComponent(GSEL||""):url));
{const prima=vai;vai=function(s){prima(s);if(s==="sessioni")cfPcAggiorna()}}
setInterval(()=>{if(schermo==="sessioni"&&!(ST.collegato&&!ST.in_box&&(ST.velocita||0)>20))cfPcAggiorna()},15000);
