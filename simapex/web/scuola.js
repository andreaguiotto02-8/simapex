"use strict";
/* t01 «Coach e ingegnere»: Progressi = scuola a 5 gradini + 5 punteggi da 0 a 100 + il focus di oggi.
   I conti li fa il PC sui giri gia' salvati (/api/scuola): qui si legge e si disegna soltanto. */
const SCU={d:null,t:0};
function scuolaSpark(v){if(!v||v.length<2)return"";const a=Math.min(...v,0),b=Math.max(...v,100);
 const p=v.map((x,i)=>(i*200/(v.length-1)).toFixed(1)+","+(30-(x-a)*28/(b-a||1)).toFixed(1)).join(" ");
 return '<svg class="scSp" viewBox="0 0 200 32" width="120" height="24" role="img" aria-label="Andamento: da '+v[0]+' a '+v[v.length-1]+'"><polyline fill="none" stroke="currentColor" stroke-width="2" points="'+p+'"/></svg>'}
function scuolaHtml(j){
 if(!j||!j.ok)return '<div class="card"><h2>La scuola del coach</h2><p class="mu">Non riesco a leggere i tuoi giri adesso. Riprova tra poco.</p></div>';
 const f=j.focus||{};
 let h='<div class="card scuola"><div class="fTesta"><h2>La scuola del coach</h2><span class="mu">'+sfE(j.gioco||"")+' · '+j.sessioni+(j.sessioni===1?' sessione':' sessioni')+'</span></div>'+
  '<ol class="scGrad">'+(j.gradini||[]).map(g=>'<li class="'+(g.ora?"ora":g.fatto?"fatto":"")+'"><b>'+sfE(g.nome)+'</b>'+(g.ora?'<br><span class="mu">'+sfE(g.cosa)+'<br>Per salire: '+sfE(g.porta)+'</span>':g.fatto?' <span class="mu">✓ fatto</span>':'')+'</li>').join("")+'</ol>'+
  '<div class="fOb"><span class="fK">Focus di oggi (uno solo)</span><p><b>'+sfE(f.testo||"")+'</b></p></div></div>';
 h+='<div class="card scuola"><h2>I tuoi punteggi (0-100)</h2>'+(j.punti||[]).map(x=>
  '<div class="scP"><div class="fTesta"><b>'+sfE(x.nome)+'</b><span>'+(x.p==null?'<span class="mu">non ancora</span>':'<b>'+x.p+'</b>'+(x.diff!=null&&x.diff!==0?' <span class="mu">('+(x.diff>0?'+':'')+x.diff+')</span>':''))+'</span></div>'+
  (x.p==null?'<p class="mu">'+sfE(x.serve||"")+'</p>':'<div class="prog" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+x.p+'"><i style="width:'+x.p+'%"></i></div>'+scuolaSpark(x.andamento))+
  '<p class="mu scC">'+sfE(x.come)+'</p></div>').join("")+'</div>';
 return h+'<div class="card scuola"><b>Archivio</b><p class="mu">Le vecchie schermate Livelli, Corso, Allenamento e Carriera funzionano come prima: Menu › Archivio. I tuoi dati e lo storico sono tutti lì.</p></div>'}
async function scuolaCarica(){
 const e=$("scuolaBox");if(!e)return;if(SCU.d&&Date.now()-SCU.t<8000){e.innerHTML=scuolaHtml(SCU.d);return}
 e.innerHTML='<div class="card">Preparo la scuola...</div>';
 try{const j=await api("/api/scuola"+(GSEL?"?g="+encodeURIComponent(GSEL):""));SCU.d=j;SCU.t=Date.now();e.innerHTML=scuolaHtml(j)}catch(x){e.innerHTML=scuolaHtml(null)}}
{const prima=vai;vai=function(s){prima(s);if(s==="carriera")scuolaCarica()}}
