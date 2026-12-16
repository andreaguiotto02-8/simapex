"use strict";
/* q29 «L'ingegnere migliora»: per ogni sessione quante domande ha capito e quante frasi erano inutili.
   Solo numeri (le frasi di Otto restano nei dati privati del PC). */
const MIG={dati:null};
function migData(ts){try{return new Date(ts*1000).toLocaleDateString("it-IT",{day:"numeric",month:"short"})}catch(e){return""}}
function migScrivi(j){const el=document.getElementById("migCorpo");if(!el)return;
 const esc=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
 if(!j||!j.ok){el.innerHTML='<div class="card"><h2>L\'ingegnere migliora</h2><p class="mu">Non riesco a leggere i dati: riprova tra poco.</p></div>';return}
 const ses=j.sessioni||[];
 let tit;
 if(!j.n_sessioni)tit='<p class="mu">Ancora niente da mostrare: dopo la prima sessione con la radio (o con i giudizi «inutile», «troppo lunga», «utile») l\'ingegnere si studia i numeri da solo, a gioco chiuso.</p>';
 else if(j.prima!=null&&j.ultima!=null&&j.n_sessioni>1)tit='<p class="migBig" id="migTit">Domande capite: <b>'+j.prima+'%</b> → <b>'+j.ultima+'%</b></p><p class="mu">dalla prima all\'ultima sessione ('+j.n_sessioni+' sessioni)</p>';
 else if(j.ultima!=null)tit='<p class="migBig" id="migTit">Domande capite: <b>'+j.ultima+'%</b></p><p class="mu">dopo la prima sessione: dalla prossima si vede come cambia.</p>';
 else tit='<p class="mu">Nelle sessioni fatte non ci sono state domande da contare.</p>';
 const righe=ses.slice().reverse().map(s=>{const p=s.pct;const barra=p==null?'<span class="mu">nessuna domanda</span>':'<span class="migBarra" role="img" aria-label="'+p+' per cento"><i style="width:'+p+'%"></i></span> <b>'+p+'%</b>';
  return'<tr><td>'+esc(migData(s.ts))+'</td><td>'+barra+'</td><td>'+esc(s.capite)+' su '+esc(s.domande)+'</td><td>'+esc(s.inutili)+'</td><td>'+esc(s.lunghe)+'</td><td>'+esc(s.utili)+'</td></tr>'}).join("");
 const tab=ses.length?'<table class="migTab"><thead><tr><th>Sessione</th><th>Domande capite</th><th>Capite / totali</th><th>Frasi inutili</th><th>Troppo lunghe</th><th>Utili</th></tr></thead><tbody>'+righe+'</tbody></table>':"";
 const imp=[];if(j.modi)imp.push('<b>'+j.modi+'</b> '+(j.modi===1?'modo nuovo':'modi nuovi')+' di capire le tue domande');
 if(j.silenziate)imp.push('<b>'+j.silenziate+'</b> '+(j.silenziate===1?'frase che non dice più':'frasi che non dice più')+' (le hai segnate inutili)');
 if(j.preferite)imp.push('<b>'+j.preferite+'</b> '+(j.preferite===1?'frase che dice più spesso':'frasi che dice più spesso')+' (le hai segnate utili)');
 const ric=j.ricordi||{};if(ric.problemi||ric.preferenze)imp.push('si ricorda <b>'+(ric.problemi||0)+'</b> '+(ric.problemi===1?'problema':'problemi')+' dell\'auto e <b>'+(ric.preferenze||0)+'</b> '+(ric.preferenze===1?'tua preferenza':'tue preferenze'));
 el.innerHTML='<div class="card"><h2>L\'ingegnere migliora</h2>'+tit+tab+'</div>'+
  '<div class="card"><h3>Cosa ha imparato</h3>'+(imp.length?'<ul class="migImp"><li>'+imp.join('</li><li>')+'</li></ul>':'<p class="mu">Ancora niente: servono almeno due giudizi uguali sulla stessa frase, o domande non capite da studiare.</p>')+
  (j.proposte?'<p class="mu">Ha anche '+j.proposte+(j.proposte===1?' idea':' idee')+' per te: la trovi in «Richieste».</p>':'')+
  '<p class="mu">Come funziona: a gioco chiuso l\'ingegnere conta le domande capite e non capite e i tuoi giudizi (a voce: «inutile», «troppo lunga», «utile»). Le correzioni sicure le applica da solo; il resto te lo chiede in «Richieste». Le tue frasi restano solo su questo PC.</p></div>'}
async function disegnaMigliora(){const el=document.getElementById("migCorpo");if(!el)return;
 try{const r=await fetch("/api/migliora");MIG.dati=await r.json()}catch(e){MIG.dati=null}
 migScrivi(MIG.dati)}
