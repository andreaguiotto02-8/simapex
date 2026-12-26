"use strict";
/* s01 «Sessione» (e02: una pagina sola, niente tasti Prima / In pista / Dopo / Run; In pista e' diventata la voce Pista, pistapc.js). Foglio di lavoro (leggibile in 2 minuti), calcolato dal programma sui giri salvati.
   In pista e Dopo riusano le schermate che c'erano gia'. Mai niente di pesante: il foglio si calcola solo quando lo apri. */
const SF={min:60,d:null,t:0,data:null};      /* data = allenamento del calendario (u01) di cui si apre il foglio */
try{SF.min=+localStorage.getItem("simapex_sess_min")||60}catch(e){}      /* la fase NON si ricorda: aprendo Simapex si parte sempre da «Prima» */
if(![30,60,90].includes(SF.min))SF.min=60;
const sfE=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function sfFoglioHtml(f){
 if(!f||!f.ok)return '<div class="card"><h2>Foglio di lavoro</h2><p>Non riesco a prepararlo adesso. Apri il gioco su una pista, poi riprova.</p></div>';
 const c=f.carburante||{};
 const riga=(k,v)=>'<div class="fRiga"><span class="fK">'+sfE(k)+'</span><span class="fV">'+v+'</span></div>';
 let h='<div class="card foglio"><div class="fTesta"><h2>Foglio di lavoro</h2><span class="mu">'+sfE(f.gioco)+'</span></div>';
 if(f.piano)h+='<div class="fGara">Dal calendario: <b>'+sfE(f.piano.titolo)+'</b>. '+sfE(f.piano.motivo||"")+'</div>';
 if(f.gara)h+='<div class="fGara">Gara a breve: <b>'+sfE(f.gara.nome||"")+'</b> ('+sfE(f.gara.quando||"")+'). Il foglio prepara quella gara.</div>';
 h+=riga("Auto",'<b>'+sfE(f.auto)+'</b>')+riga("Pista",'<b>'+sfE(f.pista)+'</b>')+riga("Meteo",sfE(f.meteo))+riga("Da impostare nel gioco",sfE(f.imposta))+
   riga("Carburante",'<b>'+sfE(c.testo)+'</b><br><span class="mu">'+sfE(c.base||"")+'</span>')+riga("Gomme",'<b>'+sfE(f.gomme)+'</b>');
 if(f.mappa&&typeof ConfrontoSX!=="undefined")h+=riga("Curve della pista",ConfrontoSX.mappaCurve(f.mappa,f.pista_file||""));
 h+='<div class="fRun"><span class="fK">Run plan</span><ol>'+(f.run||[]).map(r=>'<li><b>'+sfE(r.nome)+':</b> '+sfE(r.testo)+'</li>').join("")+'</ol></div>';
 h+='<div class="fOb"><span class="fK">Un solo obiettivo</span><p>'+sfE(f.obiettivo)+'</p></div>';
 if(f.focus)h+='<div class="fOb"><span class="fK">Focus del coach · gradino '+f.focus.gradino+' ('+sfE(f.focus.nome_gradino)+')</span><p>'+sfE(f.focus.testo)+'</p></div>';
 (f.avvisi||[]).forEach(a=>{h+='<p class="fAvv">'+sfE(a)+'</p>'});
 return h+'</div>'}
function sfDisegna(){
 const el=$("sessPrima");if(!el)return;
 const sc='<div class="fTempo" role="group" aria-label="Quanto tempo hai">'+[30,60,90].map(m=>'<button data-min="'+m+'" class="'+(m===SF.min?"on":"")+'" aria-pressed="'+(m===SF.min)+'">'+m+' minuti</button>').join("")+'</div>';
 el.innerHTML=(SF.data?'<div class="card fCal">Allenamento del calendario: <b>'+sfE(SF.data)+'</b> <button id="fCalOggi">Foglio di oggi</button></div>':'')+'<div class="card fScelta"><b>Quanto tempo hai?</b>'+sc+'</div><div id="fOra">'+(SF.d?sfFoglioHtml(SF.d):'<div class="card">Preparo il foglio...</div>')+'</div>'+
  '<div class="card fBrief"><button class="pri grande" id="fBrief">Briefing a voce (3 frasi)</button><span class="mu" id="fBriefTxt"></span></div>'}
async function sfCarica(forza){
 if(!forza&&SF.d&&Date.now()-SF.t<8000)return;
 try{const j=await api("/api/foglio?minuti="+SF.min+(GSEL?"&g="+encodeURIComponent(GSEL):"")+(SF.data?"&d="+encodeURIComponent(SF.data):""));SF.d=j;SF.t=Date.now();
  const o=$("fOra");if(o&&schermo==="sessione")o.innerHTML=sfFoglioHtml(j)}catch(e){const o=$("fOra");if(o)o.innerHTML=sfFoglioHtml(null)}}
/* s03: Dopo = Debriefing in 3 punti (dai giri veri, calcolato a fine sessione: qui si legge soltanto) */
const DB={d:null,t:0};
function dbCard(j){
 if(!j||!j.ok||!j.debrief)return '<div class="card debrief"><h2>Debriefing</h2><p class="mu">Compare a fine sessione, con almeno 2 giri validi: una cosa fatta bene, l&rsquo;errore che costa di più, un obiettivo per la prossima volta.</p></div>';
 const d=j.debrief;
 return '<div class="card debrief"><div class="fTesta"><h2>Debriefing</h2><span class="mu">'+sfE(d.pista||"")+' · '+d.validi+' giri validi su '+d.giri+'</span></div>'+dbPunti(d)+
  '<div class="row"><button class="pri" data-dbvoce="1">&#9654; Debriefing a voce</button><span class="mu">Sessione segnata come fatta.</span></div></div>'}
async function dbCarica(){
 try{const j=await api("/api/debriefing");DB.d=j;DB.t=Date.now();const e=$("dbOra");if(e)e.innerHTML=dbCard(j)}
 catch(x){const e=$("dbOra");if(e)e.innerHTML=dbCard(null)}}
/* g03: «Appunti per ...» in Prima e «I tuoi appunti» in Dopo (dagli appunti detti a voce; i numeri li calcola il programma, qui si scrive soltanto) */
const AP={p:null,d:null,occ:false};
async function apCarica(){
 try{const[p,d]=await Promise.all([api("/api/m/appunti?q=prima"),api("/api/m/appunti?q=dopo")]);
  if(p&&p.occupato)return;AP.p=p;AP.d=d;apDisegna()}catch(e){}}
function apDisegna(){const a=$("apPrimaS"),b=$("apDopoS");const h1=AP.p?AppUI.primaHtml(AP.p,"sess"):"",h2=AP.d?AppUI.dopoHtml(AP.d):"";
 if(a&&a.dataset.h!==h1){a.innerHTML=h1;a.dataset.h=h1}if(b&&b.dataset.h!==h2){b.innerHTML=h2;b.dataset.h=h2}}
function apAgisci(id,az){return api("/api/m/appunti",{id,azione:az})}
AppUI.aggancia($("apPrimaS"),apAgisci,apCarica);AppUI.aggancia($("apDopoS"),apAgisci,apCarica);
function disegnaSessione(){sfDisegna();sfCarica(true);dbCarica();apCarica()}
async function sfBriefing(){
 const t=$("fBriefTxt");if(t)t.textContent="";
 try{const j=await api("/api/radio-risposta",{codice:"briefing",da:"pulsante"});
  if(j&&j.ok&&j.testo){if(t)t.textContent=j.testo;try{parla(null,j.testo,0,true)}catch(e){}}else if(t)t.textContent="Non riesco a leggere il foglio adesso."}
 catch(e){if(t)t.textContent="Non riesco a leggere il foglio adesso."}}
$("s-sessione").addEventListener("click",e=>{
 if(e.target.closest("#sessArchivio")){menuApri();return}
 if(e.target.closest("#fCalOggi")){SF.data=null;SF.d=null;sfDisegna();sfCarica(true);return}
 const m=e.target.closest("button[data-min]");if(m){SF.min=+m.dataset.min;try{localStorage.setItem("simapex_sess_min",String(SF.min))}catch(x){}SF.d=null;sfDisegna();sfCarica(true);return}
 const v=e.target.closest("button[data-vai]");if(v){vai(v.dataset.vai);return}
 const dv=e.target.closest("button[data-dbvoce]");if(dv){if(DB.d&&DB.d.debrief){try{parla(null,DB.d.debrief.voce,0,true)}catch(x){}}return}
 if(e.target.closest("#fBrief"))sfBriefing()});
setInterval(()=>{if(schermo==="sessione"&&!document.hidden){dbCarica();apCarica()}},10000);
setInterval(()=>{if(schermo==="sessione"&&!document.hidden)sfCarica(false)},15000);
if(schermo==="sessione")disegnaSessione();      /* il primo vai("sessione") parte prima che questo file sia caricato */
