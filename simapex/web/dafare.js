"use strict";
/* SETUP DA FARE: carica, modifiche una per riga, salva come. Si usa senza mouse: Pag Su / «avanti» legge il passo dopo. */
let DF=null,dfPasso=-1,dfChiave="";
function passiDaFare(){const f=DF&&DF.da_fare;if(!f||f.errore)return[];
 const P=[{t:"Carica questo setup",v:f.carica,voce:"Carica il setup "+f.carica+"."}];
 f.modifiche.forEach((m,i)=>P.push({n:i+1,t:m.voce,v:m.attuale+" → "+m.nuovo,nota:m.motivo+(DF.gioco==="ACC"?(m.a_mano?" Questa la fai tu nel gioco.":" Già scritta nel file."):""),
  voce:DF.gioco==="ACC"&&!m.a_mano?`Modifica ${i+1}, già nel file: ${m.voce.replace(">",",")}.`:`Modifica ${i+1}. ${m.voce.replace(">",",")}: da ${m.attuale} a ${m.nuovo}.`,gia:DF.gioco==="ACC"&&!m.a_mano}));
 if(DF.gioco!=="ACC"&&f.modifiche.length)P.push(f.sovrascrive?{t:"Salva SOPRA, stesso nome",v:f.salva,nota:"Stesso nome di prima: salva sopra.",voce:"Salva sopra lo stesso nome, "+f.salva+"."}
  :{t:"Salva come NOME NUOVO",v:f.salva,nota:"Non sovrascrivere: così puoi tornare indietro.",voce:"Salva con nome nuovo: "+f.salva+"."});
 return P}
function daFareHtml(){const D=DF;if(!D||D.vuoto)return annPannello()+'<h2>Setup da fare</h2><div class="passo">Apri il gioco ed entra in pista: poi qui trovi cosa fare.</div>';
 const f=D.da_fare,P=passiDaFare();let h=annPannello()+`<h2>${esc(D.titolo)}</h2>`;
 if(f&&f.errore)h+=`<div class="passo ora">${esc(f.errore)}</div><button class="grande pri" data-df="partenza">Riprova</button>`;
 else if(f){if(f.nota)h+=`<p class="mu">${esc(f.nota)}</p>`;if(f.benzina)h+=`<p class="mu">${esc(f.benzina)}</p>`;
  h+=P.map((p,i)=>`<div class="passo ${i===dfPasso?"ora":i<dfPasso?"fatta":""}">${p.gia?"<small>Già nel file</small>":""}${p.n?p.n+". ":""}${esc(p.t)}<br><b>${esc(p.v)}</b>${p.nota?`<small>${esc(p.nota)}</small>`:""}</div>`).join("");
  h+=`<div class="row">${annAttivo()?"":'<button class="grande" data-df="leggi">▶ Avanti (leggi)</button>'}<button class="grande pri" data-df="fatto">Fatto: l'ho nel gioco</button><button class="grande" data-df="salta">Non la faccio</button></div>
  <p class="mu">Senza mouse: Pag Su (o «avanti» alla radio) legge il passo dopo; dopo l'ultimo segna «Fatto». Pag Giù = non la faccio.</p>`}
 else{if(D.detto)h+=`<div class="passo ora"><b>${esc(D.detto)}</b></div>`;else if(D.guidabile)h+='<div class="passo ora"><b>Auto guidabile.</b><br>Non cambiare niente.</div>';
  else h+=`<div class="passo">${D.giri_ora>=2?"Rientra ai box: preparo le modifiche.":"Fai 2 o 3 giri e rientra ai box. Giri di questa uscita: "+D.giri_ora+"."}</div>`;
  h+=`<div class="row">${D.storia.length?"":'<button class="grande pri" data-df="partenza">Prepara il setup di partenza</button>'}${D.giri_ora>=2?'<button class="grande" data-df="analizza">Analizza adesso</button>':""}</div>`}
 const g=D.diagnosi;if(g)h+=`<div class="card"><h3>Cosa ho letto (${esc(g.quando)}, ${g.giri} giri)</h3><ul>${g.problemi.map(x=>"<li>"+esc(x.testo)+"</li>").join("")||"<li>Nessun problema evidente.</li>"}</ul>${g.bilancio_letto?"":'<p class="mu">Sottosterzo e sovrasterzo non misurabili in questa uscita (dati insufficienti).</p>'}</div>`;
 h+=`<div class="card"><p><b>Cosa funziona:</b> ${esc(D.funziona)}</p><p><b>Cosa provare dopo:</b> ${esc(D.prova)}</p></div>`;
 if(D.storia.length)h+=`<div class="card"><h3>Cronologia</h3>${D.storia.map(x=>`<div class="rich"><b>${esc(x.nome)}</b> <span class="mu">${esc(x.quando)} · ${esc({meglio:"meglio",peggio:"peggio",uguale:"uguale",partenza:"partenza"}[x.esito]||"da provare")}</span><div>${esc(x.modifiche.join("; "))}</div>${x.migliorato.length?`<div>Risolto: ${esc(x.migliorato.join(" "))}</div>`:""}${x.peggiorato.length?`<div>Nuovo problema: ${esc(x.peggiorato.join(" "))}</div>`:""}</div>`).join("")}</div>`;
 return h}
function daFareMostra(){const el=$("dfCorpo"),h=daFareHtml();if(el.dataset.h!==h){el.innerHTML=h;el.dataset.h=h}}
function daFareRicevi(j){const k=JSON.stringify(j.da_fare||null)+j.titolo;if(k!==dfChiave){dfChiave=k;dfPasso=-1}DF=j;daFareMostra()}
window.disegnaDaFare=async function(){try{daFareRicevi(await api("/api/dafare?g="+encodeURIComponent(GSEL||"")))}catch(e){if(!DF)$("dfCorpo").textContent="Il programma non risponde."}};
async function daFareAzione(azione){try{const j=await api("/api/dafare",{azione,g:GSEL});if(j.ok)daFareRicevi(j)}catch(e){}}
function daFareDi(t){try{speechSynthesis.cancel()}catch(e){}parlaNormale(t,false)}
function daFareLeggi(){const P=passiDaFare();if(!P.length)return false;
 if(dfPasso>=P.length-1){daFareAzione("fatto");daFareDi("Segnato fatto. Fai due o tre giri e rientra.");return true}
 dfPasso++;daFareMostra();daFareDi(P[dfPasso].voce);const c=document.querySelector("#dfCorpo .passo.ora");if(c&&c.scrollIntoView)c.scrollIntoView({block:"center"});return true}
window.daFareTasto=si=>{if((annAttivo()||FINE.p)&&annDi(si?(annAttivo()?"avanti":"consiglio"):"stop"))return;if(!passiDaFare().length)return;if(si)daFareLeggi();else daFareAzione("salta")};
/* alla radio: «avanti» legge, «ripeti» rilegge. Vale con la schermata aperta; «leggi il setup» la apre */
window.daFareVoce=cm=>{if(!(typeof LIM!=="undefined"&&LIM.att)&&/^(stop|basta|ferma|fermati|fermo|stop ingegnere|aspetta)$/.test(cm)){try{zittisci()}catch(e){}annDi("stop");return true}
 if(/^(parla ingegnere|ingegnere parla|parla|dimmi il setup|consigli( di guida)?|dammi i consigli)$/.test(cm)&&(annAttivo()||FINE.p)){annDi(annAttivo()?"avanti":"consiglio");return true}
 if(annAttivo()||FINE.p&&FINE.i>0){if(/^(avanti|prossima|prossimo|continua|vai|dopo)$/.test(cm)){annDi(annAttivo()?"avanti":"consiglio");return true}
  if(/^(ripeti|ripetilo|ripeti la modifica|di nuovo)$/.test(cm)){annDi("ripeti");return true}}
 if(/^apri (il |lo |i )?(setup( da fare)?|consigli( di guida)?|avviso|fine sessione)$/.test(cm)){avvisoApri.vai();return true}
 if(/^(setup da fare|leggi (il )?setup)$/.test(cm)){vai("dafare");window.disegnaDaFare().then(()=>{dfPasso=-1;daFareLeggi()});return true}
 if(schermo!=="dafare"||!passiDaFare().length)return false;
 if(/^(avanti|prossima|continua)$/.test(cm))return daFareLeggi();
 if(/^(ripeti|ripetilo)$/.test(cm)&&dfPasso>=0){daFareDi(passiDaFare()[dfPasso].voce);return true}
 return false};
$("s-dafare").addEventListener("click",e=>{const a=e.target.closest("button[data-ann]");if(a){annDi(a.dataset.ann);return}const b=e.target.closest("button[data-df]");if(!b)return;if(b.dataset.df==="leggi")daFareLeggi();else daFareAzione(b.dataset.df)});
setInterval(()=>{if(schermo==="dafare"&&!(ST.collegato&&!ST.in_box&&(ST.velocita||0)>20))window.disegnaDaFare()},4000);
/* AI BOX (0.79, richiesta di Otto): l'ingegnere NON parte da solo. Da fermo compare la lista e il tasto grande
   «Parla ingegnere»: ogni tocco (o «avanti» a voce, o il tasto) dice UNA frase; «ripeti» la ridice; «stop» lo zittisce subito.
   I consigli di guida di fine sessione si ascoltano allo stesso modo, uno alla volta.
   Impostazione «Voce automatica ai box»: «richiesta» (predefinita) oppure «spenta» (solo scritto, anche sul telefono). */
let ANN={id:null,i:0,fermoDa:0,detta:false,crusc:false,ult:""},FINE={id:null,p:null,i:0};
const annModo=()=>{try{return localStorage.getItem("simapex_voce_box")==="spenta"?"spenta":"richiesta"}catch(e){return"richiesta"}};
const annFermo=()=>!ST.collegato||((ST.velocita||0)<5&&(ST.in_box||ST.stato_codice!==2));
const annVisto=id=>{try{return localStorage.getItem("simapex_ann")===String(id)}catch(e){return false}};
function annuncioAttivo(){return !!(ST.annuncio&&!annVisto(ST.annuncio.id))}
const annAttivo=()=>!!(ST.annuncio&&ANN.id===ST.annuncio.id&&!annVisto(ST.annuncio.id));
function annFerma(){try{AIR.gen++}catch(e){}try{zittisci()}catch(e){}ANN.detta=false}
function annDici(t){annFerma();ANN.ult=t;ING.msgs.unshift({t:new Date(),testo:t});if(ING.msgs.length>30)ING.msgs.length=30;emetti.ultimo=Date.now();ANN.detta=true;
 try{aiPrepara();aiDici(t,AIR.gen,null)}catch(e){parlaNormale(t,true)}}
/* cosa: avanti | ripeti | stop | consiglio | chiudi */
function annDi(cosa){const a=ST.annuncio;
 if(cosa==="stop"){annFerma();bip(600,80);daFareMostra();return true}
 if(cosa==="chiudi"){if(annAttivo()){try{localStorage.setItem("simapex_ann",a.id)}catch(e){}ANN.id=null}else{FINE.p=null}daFareMostra();return true}
 if(annModo()==="spenta")return false;
 if(cosa==="ripeti"){if(ANN.ult)annDici(ANN.ult);return !!ANN.ult}
 if(cosa==="avanti"&&annAttivo()){
  if(ANN.i>=a.righe.length)return annDi("chiudi");
  const r=a.righe[ANN.i++];
  if(r.p!=null){dfPasso=r.p;if(typeof tvDici==="function")tvDici({df_passo:dfPasso})}
  annDici(r.t);if(ANN.i>=a.righe.length)api("/api/dafare",{azione:"sentito",id:a.id,g:GSEL}).catch(()=>{});
  daFareMostra();const c=document.querySelector("#dfCorpo .passo.ora");if(c&&c.scrollIntoView)c.scrollIntoView({block:"center"});return true}
 if(!FINE.p)return false;
 if(FINE.i>=FINE.p.length)return annDi("chiudi");
 annDici(FINE.p[FINE.i++]);if(FINE.i>=FINE.p.length)try{localStorage.setItem("simapex_fine",FINE.id)}catch(e){}daFareMostra();return true}
const annTasti=(az,i,n,primo,prossimo,secondo)=>`<button class="grande${secondo?"":" pri"} annParla" data-ann="${az}">${i>=n?"✓ Finito, chiudi":i===0?primo:prossimo+" ("+(i+1)+" di "+n+")"}</button>
 <div class="row"><button class="grande" data-ann="ripeti"${ANN.ult?"":" disabled"}>↻ Ripeti</button><button class="grande" data-ann="stop">■ Stop</button></div>`;
function annPannello(){const spenta=annModo()==="spenta";let h="";
 if(annAttivo()){const a=ST.annuncio,n=a.righe.length,i=ANN.i;
  h+=spenta?`<div class="card annBox"><b>Ai box (voce spenta): leggi con calma.</b><ol>${a.righe.map(r=>"<li>"+esc(r.t)+"</li>").join("")}</ol><button data-ann="chiudi">Chiudi</button></div>`
  :`<div class="card annBox">${annTasti("avanti",i,n,"▶ Parla ingegnere","▶ Avanti")}
   ${i>0?`<p class="annDetto">${esc(a.righe[i-1].t)}</p>`:""}<p class="mu">Una frase alla volta. Anche a voce: «avanti», «ripeti», «stop». Volante: Avanti e Ripeti. Pag Su = avanti, Pag Giù = stop.</p></div>`}
 if(FINE.p){const n=FINE.p.length,i=FINE.i;
  h+=spenta?`<div class="card annBox"><b>Consigli di guida</b><ol>${FINE.p.map(x=>"<li>"+esc(x)+"</li>").join("")}</ol><button data-ann="chiudi">Chiudi</button></div>`
  :`<div class="card annBox"><b>Consigli di guida</b> <span class="mu">uno alla volta, quando vuoi tu</span>${annTasti("consiglio",i,n,"▶ Primo consiglio","▶ Consiglio",annAttivo())}
   ${i>0?`<p class="annDetto">${esc(FINE.p[i-1])}</p>`:""}</div>`}
 return h}
/* a01 (22/12, Otto): mentre si gioca la schermata cambia SOLO per un'azione di Otto (tocco, tasto, voce, telefono).
   Quello che prima apriva una schermata da solo ora mostra un piccolo avviso in un angolo con «Apri» (o a voce «apri setup da fare»). */
function avvisoApri(testo){let e=document.getElementById("avvisoApri");
 if(!e){e=document.createElement("div");e.id="avvisoApri";e.setAttribute("role","status");e.hidden=true;
  e.innerHTML='<span class="avT"></span><button type="button" class="pri" data-av="apri">Apri</button><button type="button" data-av="chiudi" aria-label="Chiudi">✕</button>';
  e.onclick=ev=>{const b=ev.target.closest("button[data-av]");if(!b)return;if(b.dataset.av==="apri")avvisoApri.vai();else avvisoNascondi()};
  document.body.appendChild(e)}
 e.querySelector(".avT").textContent=testo;e.hidden=false;clearTimeout(avvisoApri.t);avvisoApri.t=setTimeout(avvisoNascondi,120000)}
avvisoApri.vai=()=>{avvisoNascondi();vai("dafare");if(window.disegnaDaFare)window.disegnaDaFare()};
function avvisoNascondi(){const e=document.getElementById("avvisoApri");if(e)e.hidden=true;clearTimeout(avvisoApri.t)}
/* consigli di fine sessione: non si dicono più da soli, si preparano qui */
window.radioFinePronta=f=>{if(FINE.id===f.id)return;if(!annAttivo()&&schermo!=="dafare")avvisoApri("Sessione finita: i consigli di guida sono pronti.");FINE={id:f.id,p:f.punti.map((p,i)=>(i===0?"Sessione finita. ":"")+(i+1)+": "+p.replace(/ \(\d+ giri su \d+\)$/,"")),i:0};window.disegnaDaFare()};
function annuncioGira(){const a=ST.annuncio,ora=Date.now();
 if((ST.velocita||0)>20&&ST.collegato&&!ST.in_box){if(ANN.detta)annFerma();if(FINE.p){FINE.p=null;daFareMostra()}}   /* si riparte: zitto subito */
 if(!a||annVisto(a.id)||ora-a.id>600000){if(ANN.id!==null){ANN.id=null;daFareMostra();avvisoNascondi()}return}
 if(!annFermo()){ANN.fermoDa=0;return}
 ANN.fermoDa=ANN.fermoDa||ora;if(ora-ANN.fermoDa<1500)return;
 if(ANN.id!==a.id){ANN.id=a.id;ANN.i=0;dfPasso=-1;/* a01 (22/12): la schermata NON cambia da sola: solo un avviso con «Apri» */if(schermo!=="dafare")avvisoApri("Ho un setup da fare: i passi sono pronti.");window.disegnaDaFare()}}
setInterval(()=>{try{annuncioGira()}catch(e){}},400);
