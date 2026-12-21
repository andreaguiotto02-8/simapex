"use strict";
/* q28 TUTOR: l'ingegnere si fa guidare da Otto.
   1) quanto parla: «parla meno» / «normale» / «parla di più» (3 livelli, ricordati sul PC)
   2) giudizi sulle frasi: «inutile», «troppo lunga», «utile» (salvati con il momento: base di q29)
   3) tempi della sessione online (Le Mans Ultimate) in radio
   4) «cosa posso cambiare?» in pista: regolazioni da dentro l'auto (le calcola il programma sui dati veri dell'auto)
   5) «non ho capito» naturale, registrato.
   Le parti pure (senza finestra) stanno in TUTP e si provano con node. */
(function(g){
const LIV=["meno","normale","piu"];
const IDX={meno:0,normale:1,piu:2};
const FREQ={meno:"minima",normale:"normale",piu:"alta"};
const DAFREQ={minima:"meno",normale:"normale",alta:"piu"};
/* livello minimo con cui una frase automatica si sente. 0 = anche con «meno» (bandiere, tempi sessione, benzina critica, risposte) */
const MINIMO={carb2:0,bg:0,bb:0,sc:0,scf:0,us75:0,fine:0,ultimo:0,promessa:0,tr60:0,
 ses_inizio:0,ses_t120:0,ses_gara_p60:0,ses_t60:2,ses_t900:2,ses_t600:1,ses_t300:1,ses_gara_p300:1,cgvoce:2};
function minimo(chiave){if(!chiave)return 0;if(MINIMO[chiave]!==undefined)return MINIMO[chiave];if(/^(boxcall|spot)/.test(chiave))return 0;return 1}
function ammesso(chiave,livello){return minimo(chiave)<=(IDX[livello]===undefined?1:IDX[livello])}
/* mai zittite da «inutile»: sicurezza (bandiere, safety car, benzina critica, box urgente, macchine di fianco) */
const CRITICHE=/^(carb2|bg|sc|us75|boxcall|spot)/;
const SPIEGA={g_caldo:" Gomme troppo calde consumano e perdono aderenza.",g_freddo:" Con le gomme fredde c'è poca aderenza.",carb1:" Così non resti senza benzina in pista.",
 press:" Pressioni giuste: più aderenza e meno usura.",us60:" Con l'usura alta il tempo sul giro sale.",dav1:" Così sfrutti la scia.",dietro1:" Così non ti passa all'interno.",ers:" Senza batteria perdi velocità in uscita."};

function normFrase(t){t=String(t||"").toLowerCase();try{t=t.normalize("NFD").replace(/[̀-ͯ]/g,"")}catch(e){}
 return t.replace(/\d+([.,]\d+)?/g,"#").replace(/[^a-z# ]+/g," ").replace(/\s+/g," ").trim()}
function accorcia(t){t=String(t||"").replace(/\s+/g," ").trim();if(!t)return t;
 let r=t.split(/(?<=[.!?])\s+/)[0];const w=r.split(" ");
 if(w.length>9){const c=r.search(/[,:;]/);if(c>=12)r=r.slice(0,c)}
 if(r.length>=t.length||r===t){const c=r.search(/[,:;]/);if(c>=8)r=r.slice(0,c);else if(w.length>4)r=w.slice(0,Math.max(3,Math.ceil(w.length*0.6))).join(" ")}
 r=r.replace(/[,:;\s]+$/,"");return /[.!?]$/.test(r)?r:r+"."}
const FILL=new Set("questa quella frase e era ok no ma la di proprio per niente sempre qui adesso davvero che molto cosa una un il lo mi".split(" "));
function soloFill(t,chiave){const r=t.replace(chiave,"").split(" ").filter(Boolean);return r.every(x=>FILL.has(x))}
/* giudizio a voce sull'ultima frase: solo frasi corte fatte quasi solo di quella parola */
function giudizioDa(cm){cm=String(cm||"");const n=cm.split(" ").filter(Boolean).length;if(!n||n>7)return null;
 let m;
 if((m=/\btroppo (lunga|lungo|lunghe)\b|\blunghissim[ao]\b|\b(piu|molto) (corta|breve)\b|\bsii breve\b/.exec(cm))&&soloFill(cm,m[0]))return"troppo_lunga";
 if((m=/\binutile\b|\bnon (mi )?serv(e|iva)( a niente)?\b|\bserve a niente\b|\bnon e utile\b|\bnon mi interessa\b/.exec(cm))&&soloFill(cm,m[0]))return"inutile";
 if((m=/\b(e |era )?utile\b|\bbravo\b|\bbrava\b|\bbravissimo\b|\b(questa|mi) serve\b|\bottima (frase|questa)\b/.exec(cm))&&soloFill(cm,m[0]))return"utile";
 return null}
/* 21/12: «puoi stare zitto da questo momento», «non darmi consigli», «niente più consigli»: spegne davvero i consigli di guida e passa a «parla meno»
   (prima rispondeva «Ok, niente consigli» ma continuava a darli). Solo frasi corte e non domande. */
function silenzioDa(cm){cm=String(cm||"").trim();const n=cm.split(" ").filter(Boolean).length;if(!n||n>9)return false;
 if(/\b(come|quando|perche|cosa|che)\b.*\b(consigli|zitto)\b/.test(cm)&&!/\b(stare|stai|state) zitt/.test(cm))return false;
 return /\b(stare|stai|state|resta|restare|rimani|rimanere) (zitt[oa]|in silenzio|muto)\b/.test(cm)||/\b(non|smetti di|basta) (parlare|parlarmi|darmi consigli|dirmi (niente|nulla))\b/.test(cm)||
  /\bniente (piu )?consigli\b|\bnon voglio (piu )?(consigli|sentirti)\b|\bnon (darmi|dirmi|dare) (piu )?consigli\b/.test(cm)}
/* r01: «muto», «essenziale», «coach» (anche «livello coach», «passa a muto»): i tre livelli della regia della radio */
const CONFERMA_REGIA={muto:"Ok, muto. Ti dico solo le cose di sicurezza.",essenziale:"Ok, essenziale. Solo le cose importanti.",coach:"Ok, coach. Ti parlo di più, una frase per giro."};
function regiaLivelloDa(cm){cm=String(cm||"").replace(/^((ok|allora|senti|passa|passare|metti|mettiti|modalita|livello|radio|in|a|su) )+/,"").replace(/ (grazie|per favore)$/,"").trim();
 const m=/^(muto|essenziale|coach)$/.exec(cm);return m?m[1]:null}
function livelloDa(cm){cm=String(cm||"").replace(/^(ok |allora |senti )+/,"").trim();const n=cm.split(" ").filter(Boolean).length;if(!n||n>7)return null;
 if(/\b(parla|parli)\b.*\b(meno|poco|di meno)\b/.test(cm)&&!/\bpiu\b/.test(cm))return"meno";
 if(/\b(parla|parli)\b.*\b(piu|di piu|molto|spesso)\b/.test(cm)&&!/\b(meno|poco)\b/.test(cm))return"piu";
 if(/^(parla |parli )?(normale|normalmente|come prima|livello normale|parla come prima)( grazie)?$/.test(cm)||/^(torna|tornare|ritorna) (normale|come prima)$/.test(cm))return"normale";
 return null}
/* q29: modi di dire imparati dalle domande non capite: «modi» = [{n: frase normalizzata, q: domanda che il programma gia' capisce}].
   Stessa frase, oppure quasi (almeno 80% di parole in comune su due o piu' parole). */
function modoDa(cm,modi){const n=normFrase(cm);if(!n||!modi||!modi.length)return null;const t=new Set(n.split(" "));if(t.size<2)return null;
 let q=null,bs=0;for(const m of modi){if(!m||!m.n)continue;if(m.n===n)return m.q;const u=new Set(m.n.split(" "));let i=0;t.forEach(x=>{if(u.has(x))i++});
  const j=i/(t.size+u.size-i);if(j>bs){bs=j;q=m.q}}
 return bs>=0.8?q:null}
/* q29: frase da non dire piu' / da dire piu' spesso, decise dal PC dai giudizi di Otto (mai le frasi di sicurezza) */
function zittaPerSempre(chiave,silenziate){return!!chiave&&silenziate&&silenziate.has(chiave)&&!CRITICHE.test(chiave)&&minimo(chiave)>0}
function pausaFrase(chiave,cool,preferite){if(!chiave||!preferite||!preferite.has(chiave))return cool;return Math.round((cool==null?60000:cool)*0.5)}
const CONFERMA_LIVELLO={meno:"Ok, parlo meno.",normale:"Ok, livello normale.",piu:"Ok, parlo di più."};
const CONFERMA_GIUDIZIO={inutile:"Ok, non la ripeto.",troppo_lunga:"Ok, più breve.",utile:"Bene."};
const NON_CAPITO=["Scusa, non ho capito bene. Me lo dici con altre parole?","Non ti seguo. Riprova con parole diverse.","Mi è sfuggito. Puoi dirmelo in un altro modo?","Non sono sicuro di aver capito. Lo ripeti con altre parole?"];

/* ---- regolazioni da dentro l'auto: stesse regole di simapex/regolazioni_lmu.py (provate con le stesse frasi) ---- */
const RG_GENERICO=/\b(cosa|che cosa|che|quale|quali|cos)\b.*\b(posso|potrei|devo|dovrei|si puo|puoi|c e da)?\s*(cambiare|regolare|toccare|modificare|cambio|regolo|tocco|regolazioni)\b/;
const RG_PROBLEMI=[["blocco",/\b(bloccagg\w*|blocca\w*|bloccano|si chiude il davanti|bloccando)\b/],
 ["trazione",/\b(pattin\w*|spiattell\w*|trazione|scivola in uscita|perde trazione|slitta\w*)\b/],
 ["sotto",/\b(sottosterz\w*|non gira|va dritt\w*|tira dritt\w*|allarga|il muso non entra|muso non entra|davanti non (gira|entra|tiene)|non entra in curva)\b/],
 ["sovra",/\b(sovrasterz\w*|scappa (il )?(dietro|retro|posteriore)|(il )?(dietro|retro|posteriore) (scappa|parte|si muove|scivola|galleggia|si siede)|mi scappa|galleggia|si siede)\b/]];
const RG_FASI=[["ingresso",/\b(ingresso|entrata|inserimento|entro|in staccata|staccata|frenata)\b/],["centro",/\b(centro|a meta curva|percorrenza|punto di corda)\b/],["uscita",/\b(uscita|esco|in trazione|riaccelero|do gas|apro il gas)\b/]];
const RG_FRENATA=/\b(frenata|frenare|freno|staccata|frenando)\b/;
const RG_SOLO_FASE=/^(e |ma |solo |sempre |e solo |succede |capita |lo fa )*(in |a |all |nell |nella |durante la |durante l )?(ingresso|entrata|inserimento|centro( curva)?|uscita|frenata|staccata|in uscita|in ingresso)( di curva| curva)?( ma anche.*)?$/;
function regolazioneDa(cm){cm=String(cm||"");if(!cm)return null;let p=null;
 for(const[n,rx]of RG_PROBLEMI)if(rx.test(cm)){p=n;break}
 if(p===null){if(RG_GENERICO.test(cm)&&/\b(cambiare|regolare|toccare|modificare|cambio|regolo|tocco|regolazioni)\b/.test(cm)&&!/\b(setup|assetto|file|pressioni)\b/.test(cm))return{problema:"generico",fase:null};return null}
 let f=null;for(const[n,rx]of RG_FASI)if(rx.test(cm)){f=n;break}
 if(p==="sovra"&&f==="ingresso"&&RG_FRENATA.test(cm)){p="frenata";f=null}
 return{problema:p,fase:f}}
function faseDa(cm){cm=String(cm||"");if(!cm||cm.split(" ").length>7)return null;
 for(const[n,rx]of RG_FASI)if(rx.test(cm)&&(RG_SOLO_FASE.test(cm)||cm.split(" ").length<=4))return n;return null}

/* ---- tempi della sessione (Le Mans Ultimate) ---- */
const NOMI_SESS={0:"prove libere",1:"qualifica",2:"gara"};
function nomeSess(u){const t=String(u.tipo_sessione||"").toLowerCase();if(/warm/.test(t))return"warm-up";return NOMI_SESS[u.sessione]||"sessione"}
function nomeFine(u){return u.sessione===2?"della gara":u.sessione===1?"della qualifica":/warm/i.test(u.tipo_sessione||"")?"del warm-up":"delle prove"}
function minuti(s){const m=Math.max(1,Math.round(s/60));return m+(m===1?" minuto":" minuti")}
function soglie(livello){return livello==="meno"?[120]:livello==="piu"?[900,600,300,120,60]:[600,300,120]}
/* S = memoria della sessione e del fine settimana (si salva a parte); ritorna le frasi da dire: [{chiave,testo,grave}] */
function tickSessione(S,u,livello,ora){const out=[];
 if(!u||!u.collegato||u.gioco!=="Le Mans Ultimate"||u.stato_codice!==2)return out;
 const rim=u.tempo_rimasto_s,pre=u.sessione===2&&u.tempo_alla_partenza_s>0?u.tempo_alla_partenza_s:null;
 if(!(rim>0)&&pre==null)return out;
 const ch=u.sessione+"|"+(u.tipo_sessione||"")+"|"+(u.pista||"");
 const nuova=S.ch!==ch||(rim>0&&S.rim!=null&&rim>S.rim+30);
 const trasc=u.tempo_sessione_s;
 if(nuova){
  const lung=rim>0&&trasc!=null&&trasc>=0?Math.round((rim+trasc)/60):null;
  const prima=S.corrente;
  S.ch=ch;S.fatte={};S.rim=null;
  S.corrente=lung?{ch:u.sessione+"|"+(u.pista||""),tipo:u.sessione,nome:nomeSess(u),min:lung,t:ora}:null;
  if(S.corrente&&prima&&prima.ch.split("|")[1]===(u.pista||"")&&ora-prima.t<4*3600*1000&&(prima.tipo!==S.corrente.tipo||prima.min!==S.corrente.min)){
   (S.prog[u.pista]=S.prog[u.pista]||{})[prima.tipo+":"+prima.min]={tipo:S.corrente.tipo,nome:S.corrente.nome,min:S.corrente.min};S.cambiato=true}
  let t;
  if(pre!=null)t="Gara, parte tra "+minuti(pre)+".";
  else{t=nomeSess(u);t=t.charAt(0).toUpperCase()+t.slice(1)+", mancano "+minuti(rim)+".";
   const k=S.corrente&&(S.prog[u.pista]||{})[S.corrente.tipo+":"+S.corrente.min];
   if(k)t+=" Poi "+k.nome+", "+minuti(k.min*60)+"."}
  out.push({chiave:"ses_inizio",testo:t,grave:false});
  if(pre!=null)S.fatte.pre=pre;
 }
 if(pre!=null){const p=S.fatte.pre;
  for(const m of[300,60])if(p>m&&pre<=m&&!S.fatte["p"+m])S.fatte["p"+m]=1,out.push({chiave:"ses_gara_p"+m,testo:"La gara parte tra "+minuti(m)+".",grave:false});
  S.fatte.pre=pre}
 else if(S.rim!=null&&!nuova){
  for(const m of soglie(livello))if(S.rim>m&&rim<=m&&!S.fatte[m])S.fatte[m]=1,
   out.push({chiave:"ses_t"+m,testo:"Mancano "+minuti(m)+" alla fine "+nomeFine(u)+(m===120&&u.sessione===0?", rientra ai box.":"."),grave:false})}
 if(rim>0)S.rim=rim;
 return out}
/* q30 «Nel server»: a richiesta dice in che sessione e' e quanto manca, e cosa c'e' dopo se l'ha gia' visto nello stesso fine settimana */
function sessioneAdesso(S,u){
 if(!u||!u.collegato)return"Non sono collegato al gioco.";
 if(u.gioco!=="Le Mans Ultimate")return"Il tempo della sessione lo leggo solo in Le Mans Ultimate.";
 if(u.stato_codice!==2)return"Non sei ancora in una sessione: sei nei menu o ai box del gioco.";
 const rim=u.tempo_rimasto_s,pre=u.sessione===2&&u.tempo_alla_partenza_s>0?u.tempo_alla_partenza_s:null;
 if(pre!=null)return"Sei in gara, parte tra "+minuti(pre)+".";
 if(!(rim>0))return"Non leggo il tempo di questa sessione.";
 const n=nomeSess(u),dove=n==="prove libere"?"nelle prove libere":n==="warm-up"?"nel warm-up":n==="gara"?"in gara":n==="qualifica"?"in qualifica":"in "+n;
 let t="Sei "+dove+", mancano "+minuti(rim)+".";
 const k=S&&S.corrente&&(S.prog[u.pista]||{})[S.corrente.tipo+":"+S.corrente.min];
 if(k)t+=" Poi "+k.nome+", "+minuti(k.min*60)+".";
 return t}
function nuovoStatoSessione(prog){return{ch:null,fatte:{},rim:null,corrente:null,prog:prog||{},cambiato:false}}

const PURO={regiaLivelloDa,modoDa,zittaPerSempre,pausaFrase,LIV,minimo,ammesso,CRITICHE,SPIEGA,normFrase,accorcia,giudizioDa,livelloDa,silenzioDa,regolazioneDa,faseDa,tickSessione,nuovoStatoSessione,soglie,minuti,sessioneAdesso,
 CONFERMA_LIVELLO,CONFERMA_GIUDIZIO,NON_CAPITO,CONFERMA_REGIA};
if(typeof module!=="undefined"&&module.exports){module.exports=PURO}
g.TUTP=PURO;
if(typeof document==="undefined"||typeof ING==="undefined"||typeof parla!=="function")return;

/* ================= parte nella finestra ================= */
const TUT={livello:"normale",vietate:new Set(),silenziate:new Set(),preferite:new Set(),modi:[],inModo:false,corte:new Set(),brevita:0,chiavi:{},sessKey:null,attesaFase:null,nc:0,ses:null};
g.TUT=TUT;TUT.imposta=l=>applicaLivello(l,true);
const $$=id=>document.getElementById(id);
function postJ(u,c){try{return api(u,c||{}).catch(()=>null)}catch(e){return Promise.resolve(null)}}
function applicaLivello(l,salva){if(!LIV.includes(l))return;TUT.livello=l;ING.freq=FREQ[l];
 try{localStorage.setItem("simapex_freq2",FREQ[l]);localStorage.setItem("simapex_tut_liv","1")}catch(e){}
 const s=$$("ingFreq"),sv=l==="normale"?"minima":FREQ[l];if(s&&s.value!==sv&&s.value!=="muto")s.value=sv;
 if(salva)postJ("/api/tutor/livello",{livello:l})}
try{const f=localStorage.getItem("simapex_freq2");if(localStorage.getItem("simapex_tut_liv")==="1"&&DAFREQ[f])applicaLivello(DAFREQ[f],false);else applicaLivello("normale",false)}catch(e){applicaLivello("normale",false)}
/* il PC ricorda anche se la finestra viene azzerata */
fetch("/api/tutor").then(r=>r.json()).then(j=>{if(!j||!j.ok)return;if(LIV.includes(j.livello))applicaLivello(j.livello,false);(j.corte||[]).forEach(k=>TUT.corte.add(k));(j.silenziate||[]).forEach(k=>TUT.silenziate.add(k));(j.preferite||[]).forEach(k=>TUT.preferite.add(k));TUT.modi=j.modi||[]}).catch(()=>{});
{const s=$$("ingFreq");if(s)s.addEventListener("change",e=>{if(e.target.value==="muto"){postJ("/api/radio-livello",{livello:"muto"});return}const l=DAFREQ[e.target.value];if(l){TUT.livello=l;postJ("/api/tutor/livello",{livello:l})}})}

/* ---- filtro: ogni frase automatica passa da qui ---- */
const parlaO=g.parla;
g.parla=function(chiave,testo,cool,grave){
 if(zittaPerSempre(chiave,TUT.silenziate))return;      /* q29: segnata «inutile» piu' volte, mai «utile» */
 cool=pausaFrase(chiave,cool,TUT.preferite);
 const gioco=ST&&ST.gioco;
 if(chiave&&/^tr(600|300|60)$/.test(chiave)&&gioco==="Le Mans Ultimate")return;      /* i tempi della sessione in LMU li dice tickSessione */
 /* r01: il livello (muto/essenziale/coach) lo decide la regia nel programma, non più la finestra */
 const nf=normFrase(testo);
 if(TUT.vietate.has(nf)||(chiave&&!CRITICHE.test(chiave)&&TUT.vietate.has(chiave)))return;       /* segnata «inutile» in questa sessione */
 if(chiave&&TUT.livello==="piu"&&SPIEGA[chiave])testo=testo+SPIEGA[chiave];
 if(chiave&&(TUT.corte.has(chiave)||TUT.corte.has(nf)||(TUT.brevita>=3&&!CRITICHE.test(chiave))))testo=accorcia(testo);
 if(chiave){TUT.chiavi[normFrase(testo)]=chiave;const k=Object.keys(TUT.chiavi);if(k.length>60)delete TUT.chiavi[k[0]]}
 return parlaO.call(this,chiave,testo,cool,grave)};

/* ---- nuova sessione: i «niente più questa» valgono solo per quella sessione ---- */
function sincronizzaSessione(){try{if(ING.sess!==TUT.sessKey){TUT.sessKey=ING.sess;TUT.vietate.clear();TUT.brevita=0}}catch(e){}}
setInterval(sincronizzaSessione,700);

/* ---- «più»: il consiglio del giro anche a voce ---- */
let cgUlt=null;
setInterval(()=>{try{const c=ING.consigli&&ING.consigli[0];if(!c||c===cgUlt)return;cgUlt=c;
 if(TUT.livello==="piu"&&typeof consigliOn==="function"&&consigliOn()&&ST&&ST.collegato)parla("cgvoce",c.breve||c.testo,0)}catch(e){}},1200);

/* ---- tempi della sessione ---- */
let PROG={};try{PROG=JSON.parse(localStorage.getItem("simapex_prog_lmu")||"{}")||{}}catch(e){}
TUT.ses=nuovoStatoSessione(PROG);
setInterval(()=>{try{const f=tickSessione(TUT.ses,ST,TUT.livello,Date.now());
 if(TUT.ses.cambiato){TUT.ses.cambiato=false;try{localStorage.setItem("simapex_prog_lmu",JSON.stringify(TUT.ses.prog))}catch(e){}}
 for(const x of f)parla(x.chiave,x.testo,0,x.grave)}catch(e){}},1000);

/* ---- giudizi sulle frasi ---- */
const CONF=new Set([].concat(Object.values(CONFERMA_LIVELLO),Object.values(CONFERMA_GIUDIZIO),["Non ho detto niente da poco.","Ok."]).map(normFrase));
function ultimaFrase(){const m=(ING.msgs||[]).find(x=>!CONF.has(normFrase(x.testo)));if(!m||Date.now()-m.t.getTime()>180000)return null;const t=m.testo.replace(/^\s+/,"");return{testo:t,chiave:TUT.chiavi[normFrase(t)]||""}}
function momento(chiave){const u=ST||{};return{dove:(typeof guidando==="function"&&guidando())?"pista":"box",giro:u.giri_completati,sessione:(typeof TIPI_S!=="undefined"&&TIPI_S[u.sessione])||"",
 gioco:u.gioco,pista:u.nome_pista||u.pista,situazione:chiave||"risposta"}}
function giudica(gd){sincronizzaSessione();const f=ultimaFrase();if(!f){rispondiVoce("Non ho detto niente da poco.");return true}
 const k=f.chiave,nf=normFrase(f.testo);
 postJ("/api/tutor/giudizio",{frase:f.testo,chiave:k,giudizio:gd,momento:momento(k)});
 if(gd==="inutile"){if(k&&CRITICHE.test(k)){rispondiVoce("Segnato. Questa però la dico sempre: è di sicurezza.");return true}
  TUT.vietate.add(nf);if(k)TUT.vietate.add(k)}
 else if(gd==="troppo_lunga"){TUT.corte.add(k||nf);TUT.brevita++}
 rispondiVoce(CONFERMA_GIUDIZIO[gd]);return true}

/* ---- regolazioni da dentro l'auto ---- */
function regola(r){if(!(ST&&ST.collegato&&ST.gioco==="Le Mans Ultimate"))return false;
 TUT.attesaFase=null;
 postJ("/api/tutor/setup-guida",{problema:r.problema,fase:r.fase,testo:r.problema}).then(j=>{
  if(!j||!j.ok){rispondiVoce("Non riesco a leggere le regolazioni dell'auto. Lo segno per i box.");return}
  if(j.chiede_fase)TUT.attesaFase={problema:j.problema,t:Date.now()};
  rispondiVoce(j.testo)});return true}

/* ---- punto d'ingresso per la voce: prima dei comandi del programma ---- */
g.tutorVoce=function(cm,stretto){
 const rl=regiaLivelloDa(cm);if(rl){if(rl==="muto"&&typeof consigliImposta==="function")consigliImposta(false);const tl=rl==="coach"?"piu":"meno";applicaLivello(tl,false);postJ("/api/tutor/livello",{livello:tl}).then(()=>postJ("/api/radio-livello",{livello:rl}));rispondiVoce(CONFERMA_REGIA[rl]);return true}
 if(silenzioDa(cm)){if(typeof consigliImposta==="function")consigliImposta(false);applicaLivello("meno",false);postJ("/api/tutor/livello",{livello:"meno"}).then(()=>postJ("/api/radio-livello",{livello:"muto"}));rispondiVoce("Ok, muto. Niente consigli, ti dico solo le cose di sicurezza.");return true}
 const lv=livelloDa(cm);if(lv){applicaLivello(lv,true);rispondiVoce(lv==="piu"?CONFERMA_REGIA.coach:CONFERMA_REGIA.essenziale);return true}
 const gd=giudizioDa(cm);if(gd)return giudica(gd);
 if(TUT.attesaFase&&Date.now()-TUT.attesaFase.t<25000){const f=faseDa(cm);if(f){const p=TUT.attesaFase.problema;TUT.attesaFase=null;return regola({problema:p,fase:f})}}
 const r=regolazioneDa(cm);if(r&&(!stretto||cm.split(" ").length<=18))return regola(r);
 /* q29: una domanda che prima non capiva e ora conosce: si risponde come alla domanda giusta */
 if(!TUT.inModo&&typeof chiediIng==="function"){const q=modoDa(cm,TUT.modi);if(q){TUT.inModo=true;try{chiediIng(q)}finally{TUT.inModo=false}return true}}
 return false};

/* ---- «non ho capito» naturale, registrato per imparare ---- */
g.tutorNonCapito=function(testo){const f=NON_CAPITO[TUT.nc++%NON_CAPITO.length];
 postJ("/api/tutor/non-capita",{testo:String(testo||"").slice(0,300),perche:"voce",momento:momento("non_capito")});return f};
})(typeof window!=="undefined"?window:globalThis);
