"use strict";
/* q30 «Guida nei menu»: l'ingegnere ti dice dove cliccare per entrare in una gara online, in che sessione sei, e (a richiesta) guarda lo schermo.
   NON clicca mai al posto tuo. Lo schermo si guarda solo se lo chiedi e mai mentre guidi; l'immagine non si salva. Silenzioso: solo scritto. */
const GM={prima:null,fatto:null,faq:null,occ:false,sess:null};
const gmEsc=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const gmMuto=()=>typeof SIL!=="undefined"&&SIL.on;
const gmGuida=()=>!!ST.collegato&&!ST.in_box&&(ST.velocita||0)>20;
const gmNeiMenu=()=>!ST.collegato||ST.stato_codice!==2;
function gmDici(t){if(!t||gmMuto())return;try{rispondiVoce(t)}catch(e){}}
/* Silenzioso: niente voce, ma la risposta si deve poter leggere, quindi si apre la pagina */
function gmMostra(){if(gmMuto()&&schermo!=="guidam")vai("guidam")}
function gmGioco(){return(typeof GSEL!=="undefined"&&GSEL)||ST.gioco||""}
async function gmCarica(url,corpo){try{const r=await fetch(url,corpo?{method:"POST",body:JSON.stringify(corpo)}:undefined);return await r.json()}catch(e){return null}}
async function gmPrima(voce){const j=await gmCarica("/api/guida/prima?gioco="+encodeURIComponent(gmGioco()));GM.prima=j||{ok:false,testo:"Non riesco a leggere il calendario: riprova tra poco."};
 if(voce){gmDici(GM.prima.testo);gmMostra()}gmScrivi();return GM.prima}
function gmSessione(voce){const t=typeof window.sessioneAdesso==="function"?window.sessioneAdesso():"Non lo so.";GM.sess=t;if(voce){gmDici(t);gmMostra()}gmScrivi();return t}
/* «Cosa devo fare?»: una sola lettura dello schermo. Mai in guida (controllato qui e di nuovo sul PC). */
async function gmSchermo(voce){if(GM.occ)return;
 if(gmGuida()){GM.fatto={ok:false,testo:"Adesso stai guidando: non guardo lo schermo. Fermati ai box e chiedimelo di nuovo."};if(voce){gmDici(GM.fatto.testo);gmMostra()}gmScrivi();return}
 GM.occ=true;GM.fatto={ok:true,testo:"Guardo lo schermo…",attesa:true};gmScrivi();
 const j=await gmCarica("/api/guida/schermo",{gioco:gmGioco()});GM.occ=false;
 GM.fatto=j||{ok:false,testo:"Non riesco a guardare lo schermo adesso."};if(voce!==false){gmDici(GM.fatto.testo);gmMostra()}gmScrivi()}
/* col tasto (sul PC) il browser e' davanti al gioco: 6 secondi per tornare al gioco, poi si guarda. A voce e dal telefono si guarda subito. */
function gmSchermoTardi(sec){if(GM.occ||GM.conta)return;if(gmGuida()){gmSchermo(true);return}
 let n=sec||6;GM.conta=true;const giro=()=>{if(n<=0){GM.conta=false;GM.fatto=null;gmSchermo(true);return}
  GM.fatto={ok:true,testo:"Torna al gioco: guardo lo schermo tra "+n+" secondi…",attesa:true};gmScrivi();n--;setTimeout(giro,1000)};giro()}
async function gmFaq(q){const j=await gmCarica("/api/guida/faq?q="+encodeURIComponent(q));GM.faq=j&&j.ok?{q:q,t:j.testo}:{q:q,t:"Non lo so: guarda in Aiuto."};gmScrivi();return GM.faq}
function gmScrivi(){const el=document.getElementById("gmCorpo");if(!el)return;const P=GM.prima,F=GM.fatto,muto=gmMuto();
 const voceBtn=(a,t)=>muto?"":`<button data-gm="${a}">▶ ${t}</button>`;
 el.innerHTML=`<div class="card"><h2>Prima di collegarti</h2><p class="mu">Dove cliccare per entrare nella gara online del tuo campionato, con l'auto e il setup giusti.</p>
  ${P?`<ul>${(P.righe||[P.testo]).map(r=>"<li>"+gmEsc(r)+"</li>").join("")}</ul>`:'<p class="mu">Tocca il bottone per vedere cosa fare.</p>'}
  <div class="row"><button class="pri" data-gm="prima">Dimmi cosa fare</button>${P?voceBtn("prima-voce","Leggi a voce"):""}</div></div>
 <div class="card"><h2>Dove sono nella gara?</h2><p class="mu">Quale sessione è e quanto manca (Le Mans Ultimate).</p>${GM.sess?"<p>"+gmEsc(GM.sess)+"</p>":""}
  <div class="row"><button data-gm="sess">Che sessione è?</button></div></div>
 <div class="card"><h2>Cosa devo fare?</h2><p class="mu">Se ti sei perso nei menu: tocca il bottone, torna al gioco e dopo 6 secondi guardo lo schermo una volta (a voce: «cosa devo fare?», subito) e ti dico dove cliccare. Clicchi tu, io non tocco niente. L'immagine non si salva e va solo a Gemini per la lettura. Mai mentre guidi.</p>
  ${F?`<p class="${F.ok?"":"mu"}">${gmEsc(F.testo)}</p>`:""}${F&&F.ok&&F.misura?`<p class="mu">Lettura: ${F.misura.ms} ms sul PC, ${F.misura.cpu_ms} ms di lavoro del processore.</p>`:""}
  <div class="row"><button class="pri" data-gm="schermo"${GM.occ||GM.conta?" disabled":""}>Cosa devo fare? (guardo tra 6 secondi)</button></div></div>
 <div class="card"><h2>Come si usa Simapex</h2><p class="mu">Chiedi, per esempio: «dove vedo i tempi?», «come aggiungo una gara?».</p>
  <div class="row"><input id="gmQ" type="text" placeholder="La tua domanda" aria-label="Domanda su Simapex" style="flex:1;min-width:12rem"><button data-gm="faq">Chiedi</button></div>
  ${GM.faq?`<p><b>${gmEsc(GM.faq.q)}</b><br>${gmEsc(GM.faq.t)}</p>`:""}</div>`}
async function disegnaGuidaMenu(){gmScrivi();if(!GM.prima)await gmPrima(false);gmScrivi()}
document.addEventListener("click",e=>{const b=e.target.closest("button[data-gm]");if(!b)return;const a=b.dataset.gm;
 if(a==="prima")gmPrima(false);else if(a==="prima-voce"&&GM.prima)gmDici(GM.prima.testo);
 else if(a==="sess")gmSessione(false);
 else if(a==="schermo")gmSchermoTardi(6);
 else if(a==="faq"){const q=(document.getElementById("gmQ")||{}).value||"";if(q.trim())gmFaq(q.trim())}});
document.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target&&e.target.id==="gmQ"){const q=e.target.value.trim();if(q)gmFaq(q)}});
/* ---------- a voce (e nella casella scritta dell'ingegnere) ---------- */
window.sessioneAdesso=()=>typeof TUTP!=="undefined"&&TUTP.sessioneAdesso?TUTP.sessioneAdesso(TUT.ses,ST):"Non lo so.";
window.guidaVoce=function(cm){
 if(/\bcome (mi )?collego\b|\bprima di collegarmi\b|\bcome (entro|accedo)\b.*\b(gara|server|campionato|multiplayer)\b|\bcome (faccio a )?(entrare|partecipare)\b.*\b(gara|server|campionato)\b|\bguidami (nei )?menu\b|\bdove (devo )?(andare|vado)\b.*\b(gara|campionato|server|multiplayer)\b/.test(cm)){
  gmPrima(true);return true}
 if(/\b(che|quale) sessione\b|\bin che sessione\b|\ba che punto (siamo|sono)\b|\bquanto manca (alla fine )?(della |delle |alla )?(sessione|prove|qualifica|gara)\b|\bcosa c e dopo\b/.test(cm)){gmSessione(true);return true}
 if(/\bdove (devo )?(clicco|cliccare|premo|premere)\b|\b(mi )?sono perso\b|\bnon so (cosa|dove) (fare|cliccare|andare|premere)\b|\bcosa devo fare nel menu\b|\bguarda lo schermo\b/.test(cm)||(/^(cosa devo fare|che devo fare)$/.test(cm.trim())&&gmNeiMenu())){gmSchermo(true);return true}
 return false};
/* domanda su come si usa Simapex: risposta fissa dal PC (senza rete). null = non la conosco, decide l'ingegnere */
window.guidaFaq=async function(q){try{const r=await fetch("/api/guida/faq?q="+encodeURIComponent(q));const j=await r.json();if(j&&j.ok){GM.faq={q:q,t:j.testo};try{if(schermo==="guidam")gmScrivi()}catch(e){}return j.testo}}catch(e){}return null};
