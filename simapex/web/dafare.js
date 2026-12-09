"use strict";
/* SETUP DA FARE: carica, modifiche una per riga, salva come. Si usa senza mouse: Pag Su / «avanti» legge il passo dopo. */
let DF=null,dfPasso=-1,dfChiave="";
function passiDaFare(){const f=DF&&DF.da_fare;if(!f||f.errore)return[];
 const P=[{t:"Carica questo setup",v:f.carica,voce:"Carica il setup "+f.carica+"."}];
 f.modifiche.forEach((m,i)=>P.push({n:i+1,t:m.voce,v:m.attuale+" → "+m.nuovo,nota:m.motivo+(DF.gioco==="ACC"?(m.a_mano?" Questa la fai tu nel gioco.":" Già scritta nel file."):""),
  voce:DF.gioco==="ACC"&&!m.a_mano?`Modifica ${i+1}, già nel file: ${m.voce.replace(">",",")}.`:`Modifica ${i+1}. ${m.voce.replace(">",",")}: da ${m.attuale} a ${m.nuovo}.`,gia:DF.gioco==="ACC"&&!m.a_mano}));
 if(DF.gioco!=="ACC"&&f.modifiche.length)P.push(f.sovrascrive?{t:"Salva SOPRA, stesso nome",v:f.salva,nota:"Piccola correzione: sovrascrivi il setup attuale.",voce:"Salva sopra lo stesso nome, "+f.salva+"."}
  :{t:"Salva come NOME NUOVO",v:f.salva,nota:"Non sovrascrivere: così puoi tornare indietro.",voce:"Salva con nome nuovo: "+f.salva+"."});
 return P}
function daFareHtml(){const D=DF;if(!D||D.vuoto)return'<h2>Setup da fare</h2><div class="passo">Apri il gioco ed entra in pista: poi qui trovi cosa fare.</div>';
 const f=D.da_fare,P=passiDaFare();let h=`<h2>${esc(D.titolo)}</h2>`;
 if(f&&f.errore)h+=`<div class="passo ora">${esc(f.errore)}</div><button class="grande pri" data-df="partenza">Riprova</button>`;
 else if(f){if(f.nota)h+=`<p class="mu">${esc(f.nota)}</p>`;
  h+=P.map((p,i)=>`<div class="passo ${i===dfPasso?"ora":i<dfPasso?"fatta":""}">${p.gia?"<small>Già nel file</small>":""}${p.n?p.n+". ":""}${esc(p.t)}<br><b>${esc(p.v)}</b>${p.nota?`<small>${esc(p.nota)}</small>`:""}</div>`).join("");
  h+=`<div class="row"><button class="grande" data-df="leggi">▶ Avanti (leggi)</button><button class="grande pri" data-df="fatto">Fatto: l'ho nel gioco</button><button class="grande" data-df="salta">Non la faccio</button></div>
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
window.daFareTasto=si=>{if(!passiDaFare().length)return;if(si)daFareLeggi();else daFareAzione("salta")};
/* alla radio: «avanti» legge, «ripeti» rilegge. Vale con la schermata aperta; «leggi il setup» la apre */
window.daFareVoce=cm=>{if(/^(setup da fare|leggi (il )?setup)$/.test(cm)){vai("dafare");window.disegnaDaFare().then(()=>{dfPasso=-1;daFareLeggi()});return true}
 if(schermo!=="dafare"||!passiDaFare().length)return false;
 if(/^(avanti|prossima|continua)$/.test(cm))return daFareLeggi();
 if(/^(ripeti|ripetilo)$/.test(cm)&&dfPasso>=0){daFareDi(passiDaFare()[dfPasso].voce);return true}
 return false};
$("s-dafare").addEventListener("click",e=>{const b=e.target.closest("button[data-df]");if(!b)return;if(b.dataset.df==="leggi")daFareLeggi();else daFareAzione(b.dataset.df)});
setInterval(()=>{if(schermo==="dafare"&&!(ST.collegato&&!ST.in_box&&(ST.velocita||0)>20))window.disegnaDaFare()},4000);
/* AI BOX: da fermo l'ingegnere legge con calma il setup nuovo (o dice che va bene così) e sullo schermo compare la lista.
   Se si riparte smette subito; se premi la radio aspetta e riprende dalla stessa frase. */
let ANN={id:null,i:0,fine:0,fermoDa:0,detta:false,crusc:false,attesa:0};
const annFermo=()=>!ST.collegato||((ST.velocita||0)<5&&(ST.in_box||ST.stato_codice!==2));
const annVisto=id=>{try{return localStorage.getItem("simapex_ann")===String(id)}catch(e){return false}};
function annuncioAttivo(){return !!(ST.annuncio&&!annVisto(ST.annuncio.id))}
function annuncioGira(){const a=ST.annuncio,ora=Date.now();
 /* se era sul solo cruscotto di guida (telefono collegato), ripartendo torna lì */
 if(ANN.crusc&&(ST.velocita||0)>20&&!ST.in_box){ANN.crusc=false;cruscotto(true);tvDici({cruscotto:true})}
 if(!a||annVisto(a.id)||ora-a.id>600000){ANN.id=null;return}
 if(!annFermo()){ANN.fermoDa=0;if((ST.velocita||0)>20&&ANN.detta){zittisci();ANN.detta=false}return}
 ANN.fermoDa=ANN.fermoDa||ora;if(ora-ANN.fermoDa<1500)return;
 if(MIC.on){if(ANN.detta&&(ora<ANN.attesa||(parlaPot.fine||0)>0&&ora<ANN.fine))ANN.i=Math.max(0,ANN.i-1);ANN.detta=false;ANN.attesa=0;return}
 if(ora<ANN.fine||ora<ANN.attesa)return;
 if(window.speechSynthesis&&speechSynthesis.speaking){ANN.fine=ora+900;return}
 try{aiPrepara()}catch(e){return}
 if((parlaPot.fine||0)>AC.currentTime){ANN.fine=ora+((parlaPot.fine-AC.currentTime)*1000)+900;return}
 if(ANN.id!==a.id){ANN.id=a.id;ANN.i=0;ANN.attesa=0;dfPasso=-1;if(typeof inCruscotto==="function"&&inCruscotto())ANN.crusc=true;vai("dafare");window.disegnaDaFare();ANN.fine=ora+800;return}
 if(ANN.i>=a.righe.length){try{localStorage.setItem("simapex_ann",a.id)}catch(e){}api("/api/dafare",{azione:"sentito",id:a.id,g:GSEL}).catch(()=>{});ANN.detta=false;return}
 const r=a.righe[ANN.i++];ING.msgs.unshift({t:new Date(),testo:r.t});emetti.ultimo=ora;
 if(r.p!=null){dfPasso=r.p;daFareMostra();if(typeof tvDici==="function")tvDici({df_passo:dfPasso})}
 /* la frase dopo parte solo quando questa si è sentita, con una pausa: l'ingegnere parla con calma */
 ANN.detta=true;ANN.attesa=ora+20000;aiDici(r.t,AIR.gen,()=>{ANN.attesa=0;ANN.fine=Date.now()+600})}
setInterval(()=>{try{annuncioGira()}catch(e){}},400);
