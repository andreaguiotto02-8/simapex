"use strict";
/* s01 «Sessione»: Prima / In pista / Dopo. Prima = Foglio di lavoro (leggibile in 2 minuti), calcolato dal programma sui giri salvati.
   In pista e Dopo riusano le schermate che c'erano gia'. Mai niente di pesante: il foglio si calcola solo quando lo apri. */
const SF={min:60,fase:"prima",d:null,t:0,data:null};      /* data = allenamento del calendario (u01) di cui si apre il foglio */
try{SF.min=+localStorage.getItem("simapex_sess_min")||60}catch(e){}      /* la fase NON si ricorda: aprendo Simapex si parte sempre da «Prima» */
if(![30,60,90].includes(SF.min))SF.min=60;
if(!["prima","pista","dopo","run"].includes(SF.fase))SF.fase="prima";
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
  const o=$("fOra");if(o&&SF.fase==="prima")o.innerHTML=sfFoglioHtml(j)}catch(e){const o=$("fOra");if(o)o.innerHTML=sfFoglioHtml(null)}}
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
function sfFase(f,salva){
 SF.fase=f;
 document.querySelectorAll("#s-sessione .fase").forEach(b=>{const on=b.dataset.fase===f;b.classList.toggle("on",on);b.setAttribute("aria-selected",on?"true":"false")});
 $("sessPrima").hidden=f!=="prima";$("sessPista").hidden=f!=="pista";$("sessDopo").hidden=f!=="dopo";$("sessRun").hidden=f!=="run";
 if(f!=="pista")P3M.menu=false;      /* c01: ogni volta che si entra In pista, il menu parte nascosto */
 if(f==="prima"){sfDisegna();sfCarica(true)}else if(f==="pista"){P3.disegna();P3.tick()}else if(f==="run")ipCarica();else if(f==="dopo")dbCarica();
 p3Modo()}
function disegnaSessione(){sfFase(SF.fase,false)}
async function sfBriefing(){
 const t=$("fBriefTxt");if(t)t.textContent="";
 try{const j=await api("/api/radio-risposta",{codice:"briefing",da:"pulsante"});
  if(j&&j.ok&&j.testo){if(t)t.textContent=j.testo;try{parla(null,j.testo,0,true)}catch(e){}}else if(t)t.textContent="Non riesco a leggere il foglio adesso."}
 catch(e){if(t)t.textContent="Non riesco a leggere il foglio adesso."}}
$("s-sessione").addEventListener("click",e=>{
 const f=e.target.closest(".fase");if(f){sfFase(f.dataset.fase);return}
 if(e.target.closest("#fCalOggi")){SF.data=null;SF.d=null;sfDisegna();sfCarica(true);return}
 const m=e.target.closest("button[data-min]");if(m){SF.min=+m.dataset.min;try{localStorage.setItem("simapex_sess_min",String(SF.min))}catch(x){}SF.d=null;sfDisegna();sfCarica(true);return}
 const v=e.target.closest("button[data-vai]");if(v){vai(v.dataset.vai);return}
 const dv=e.target.closest("button[data-dbvoce]");if(dv){if(DB.d&&DB.d.debrief){try{parla(null,DB.d.debrief.voce,0,true)}catch(x){}}return}
 if(e.target.closest("#fBrief"))sfBriefing()});
/* c01: In pista = tre schermate (Guida, Tempi, Telemetria), disegnate da pista3.js (lo stesso file del telefono).
   Col gioco collegato si vede SOLO questa vista (niente menu): un tocco sulla barra in alto (pista e sessione) mostra o nasconde il menu.
   La sezione cambia solo con un gesto di Otto (tocco, tasti 1-2-3, voce): nessun timer la cambia. La vista vecchia (run, obiettivo, gomme) e' la fase «Run». */
const P3M={menu:false};
function p3Aperta(){return schermo==="sessione"&&SF.fase==="pista"}
function p3Modo(){const on=p3Aperta()&&P3.collegato()&&!P3M.menu;document.body.classList.toggle("p3on",on);return on}
P3.monta($("p3Vista"),{ogni:1000,attivo:p3Aperta,carica:sez=>api("/api/m/inpista?minuti="+SF.min+"&sez="+sez),menu:()=>{P3M.menu=!P3M.menu;p3Modo()}});
setInterval(p3Modo,500);
/* s02: la vista scura di prima (fase «Run»). Solo numeri gia' letti dal PC: una richiesta al secondo, e solo se la schermata e' aperta. */
const IP={t:0,occ:false};
function ipHtml(v){
 if(!v||!v.ok)return '<p class="ipVuoto">Non riesco a leggere la pista adesso.</p>';
 const g=v.gomme||{},b=v.benzina||{};
 const num=(x,u)=>x==null?'<span class="mu">non letto</span>':sfE(String(x).replace('.',','))+(u?'<small> '+u+'</small>':'');
 let h='<div class="ipRun">'+sfE(v.etichetta)+(v.collegato?'':'<small>Il gioco non &egrave; collegato: apri il gioco su una pista.</small>')+(v.rientro_chiesto?'<small class="ipAvv">Rientro ai box segnato</small>':'')+'</div>';
 h+='<div class="ipRiga"><div class="ipBox"><span class="ipK">Delta</span><span class="ipV ipDelta '+(v.delta_segno||'')+'">'+(v.delta==null?'--':sfE(v.delta))+'</span></div>'+
  '<div class="ipBox"><span class="ipK">Obiettivo</span><span class="ipOb">'+sfE(v.obiettivo)+'</span></div></div>';
 h+='<div class="ipRiga"><div class="ipBox"><span class="ipK">Gomme'+(g.giudizio?' &middot; <span class="ipGom">'+sfE(g.giudizio)+'</span>':'')+'</span>'+
  '<span class="ipV">Davanti '+num(g.temp_ant,'&deg;')+'</span><span class="ipV">Dietro '+num(g.temp_post,'&deg;')+'</span></div>'+
  '<div class="ipBox"><span class="ipK">Pressioni</span><span class="ipV">Davanti '+num(g.p_ant)+'</span><span class="ipV">Dietro '+num(g.p_post)+'</span></div>'+
  '<div class="ipBox"><span class="ipK">Benzina</span><span class="ipV">'+num(b.litri,b.unita)+'</span><span class="ipV">'+num(b.giri,'giri')+'</span></div></div>';
 if(v.prossimo&&!v.in_pista)h+='<div class="ipBox"><span class="ipK">Prossimo run</span><span class="ipOb">'+sfE(v.prossimo)+'</span></div>';
 return h}
async function ipCarica(){
 if(IP.occ)return;IP.occ=true;
 try{const j=await api("/api/m/inpista?minuti="+SF.min);IP.t=Date.now();const e=$("ipVista");if(e)e.innerHTML=ipHtml(j)}
 catch(x){const e=$("ipVista");if(e)e.innerHTML=ipHtml(null)}
 IP.occ=false}
setInterval(()=>{if(schermo==="sessione"&&SF.fase==="run"&&!document.hidden)ipCarica()},1000);
setInterval(()=>{if(schermo==="sessione"&&SF.fase==="dopo"&&!document.hidden)dbCarica()},10000);
setInterval(()=>{if(schermo==="sessione"&&SF.fase==="prima"&&!document.hidden)sfCarica(false)},15000);
if(schermo==="sessione")disegnaSessione();      /* il primo vai("sessione") parte prima che questo file sia caricato */
