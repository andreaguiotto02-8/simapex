"use strict";
/* 0.90.0 (q21) CRUSCOTTO PERSONALIZZABILE.
   Otto sceglie quali riquadri vedere, dove metterli e quanto grandi, la grandezza dei numeri e i colori. Un cruscotto per gioco,
   con piu' versioni («Gara», «Prove», «Qualifica» o nomi suoi). La scelta sta in un piccolo file sul PC (/api/cruscotto).
   LINEA ROSSA: mentre si guida qui non gira niente di nuovo: la scelta si legge una volta (e quando cambia), si applica solo
   quando cambia gioco/versione, e per ogni aggiornamento dei dati si scrivono al massimo una decina di testi, solo nei riquadri visibili. */
const CR={stato:{giochi:{},rev:-1},chiave:"",ed:null,nomi:["Gara","Prove","Qualifica"],temi:{std:"Scuro (come prima)",alto:"Alto contrasto",giallo:"Giallo su nero",chiaro:"Chiaro"}};
/* riquadri: stessi nomi di simapex/cruscotto.py (un test li confronta). «dati» dice cosa fa vedere ogni gioco, solo cose che il gioco dà davvero */
CR.RQ={
 gomme:{n:"Gomme",d:"Temperatura, pressione e colore di ogni gomma, più la temperatura dei freni.",w:3,h:6},
 marcia:{n:"Marcia",d:"La marcia inserita.",w:2,h:4},
 velocita:{n:"Velocità",d:"Chilometri orari.",w:3,h:4},
 giri:{n:"Giri motore",d:"Barra dei giri: verde, gialla, rossa.",w:5,h:2},
 pedali:{n:"Freno, gas e sterzo",d:"Quanto premi i pedali e quanto giri il volante.",w:5,h:4},
 tempi:{n:"Tempi",d:"Giro in corso, ultimo, migliore e numero del giro.",w:4,h:3},
 delta:{n:"Delta sul tuo migliore",d:"Quanto sei avanti o indietro rispetto al tuo giro migliore.",w:4,h:2},
 mappa:{n:"Mappa con i numeri delle curve",d:"La pista con le curve numerate e la tua auto che si muove.",w:4,h:5},
 carburante:{n:"Carburante ed energia",d:"Litri, consumo, giri che restano (e l'energia virtuale, dove c'è).",w:4,h:2},
 posizione:{n:"Posizione e distacchi",d:"In che posizione sei e, dove il gioco lo dà, i distacchi da chi hai davanti e dietro.",w:4,h:3},
 meteo:{n:"Meteo e temperature",d:"Temperatura dell'aria e dell'asfalto, pioggia o cielo dove il gioco lo dà.",w:4,h:3},
 freni:{n:"Freni",d:"Temperatura dei dischi e, dove c'è, ripartizione, ABS e controllo di trazione.",w:4,h:3}};
/* cosa NON dà un gioco (il riquadro si vede lo stesso, ma la riga manca e l'elenco lo dice) */
CR.NOTE={
 "ACC":{posizione:"In ACC il gioco dà solo la posizione, non i distacchi.",meteo:"In ACC solo temperature di aria e asfalto.",carburante:"In ACC non c'è l'energia virtuale."},
 "F1 25":{freni:"In F1 25 solo le temperature dei dischi.",carburante:"In F1 25 il carburante è in kg."},
 "Le Mans Ultimate":{}};
CR.PRESET={
 "Gara":[["gomme",1,1,3,12],["marcia",4,1,3,5],["velocita",7,1,2,5],["giri",4,6,5,2],["pedali",4,8,5,5],["tempi",9,1,4,3],["delta",9,4,4,2],["mappa",9,6,4,5],["carburante",9,11,4,2]],
 "Prove":[["tempi",1,1,5,3],["delta",6,1,3,3],["carburante",9,1,4,3],["gomme",1,4,4,9],["mappa",5,4,4,9],["meteo",9,4,4,3],["freni",9,7,4,3],["marcia",9,10,2,3],["velocita",11,10,2,3]],
 "Qualifica":[["marcia",1,1,3,6],["velocita",4,1,3,6],["giri",1,7,6,2],["pedali",1,9,6,4],["tempi",7,1,6,4],["delta",7,5,6,3],["mappa",7,8,6,5]]};
CR.preset=nome=>{const p=CR.PRESET[nome]||CR.PRESET.Gara;return{riquadri:p.map(([id,x,y,w,h])=>({id,x,y,w,h})),scala:1,tema:"std",blocco:true}};
CR.copia=v=>JSON.parse(JSON.stringify(v));
CR.gioco=()=>{const g=(typeof GSEL!=="undefined"&&GSEL)||(typeof ST!=="undefined"&&ST.gioco)||"Le Mans Ultimate";return["Le Mans Ultimate","ACC","F1 25"].includes(g)?g:"Le Mans Ultimate"};
CR.nomi_gioco=g=>{const e=CR.stato.giochi[g]||{versioni:{}};const t=CR.nomi.slice();for(const n of Object.keys(e.versioni||{}))if(!t.includes(n))t.push(n);return t};
CR.attiva=g=>{const e=CR.stato.giochi[g];const n=e&&e.attiva;return n&&(CR.nomi.includes(n)||(e.versioni||{})[n])?n:"Gara"};
CR.versione=(g,n)=>{const e=CR.stato.giochi[g];const v=e&&e.versioni&&e.versioni[n];if(!v)return CR.preset(n);const c=CR.copia(v);if(!c.riquadri)c.riquadri=CR.preset(n).riquadri;return c};
/* lettura/scrittura sul PC (stesse funzioni dal PC e dal telefono) */
CR.leggi=async()=>{try{const j=await api("/api/cruscotto");if(j&&j.giochi){CR.stato=j;CR.chiave="";CR.sync(true);CR.disegnaScelta();if(CR.ed&&schermo==="crusc")CR.edCarica(true)}}catch(e){}};
CR.manda=async c=>{try{const j=await api("/api/cruscotto",c);if(j&&j.ok){CR.stato=j;CR.chiave="";CR.sync(true);CR.disegnaScelta();return true}}catch(e){}return false};
/* applicare la scelta a una griglia: posto, grandezza, colori */
CR.disponibili=g=>Object.keys(CR.RQ);
/* i numeri si adattano alla grandezza del riquadro: la misura si legge solo quando cambia (non a ogni aggiornamento dei dati) */
CR.ro=typeof ResizeObserver==="function"?new ResizeObserver(es=>{for(const e of es){const t=e.target,r=e.contentRect;if(r.width>0){t.style.setProperty("--cw",(r.width/100).toFixed(3)+"px");t.style.setProperty("--ch",(r.height/100).toFixed(3)+"px")}}}):null;
CR.osserva=radice=>{if(CR.ro)radice.querySelectorAll(":scope>.w[data-w]").forEach(w=>CR.ro.observe(w))};
CR.applicaA=(radice,v,live)=>{
 const mappa={};for(const r of v.riquadri)mappa[r.id]=r;
 radice.querySelectorAll(":scope>.w[data-w]").forEach(w=>{const r=mappa[w.dataset.w];
  if(!r){if(!w.hidden)w.hidden=true;return}
  if(w.hidden)w.hidden=false;
  const c=r.x+" / span "+r.w,f=r.y+" / span "+r.h;if(w.style.gridColumn!==c)w.style.gridColumn=c;if(w.style.gridRow!==f)w.style.gridRow=f});
 radice.style.setProperty("--cr",String(v.scala||1));
 for(const t of Object.keys(CR.temi))radice.classList.toggle("cr-"+t,t===v.tema&&t!=="std");
 if(live)document.body.classList.toggle("cr-senza-blocco",v.blocco===false)};
/* sul cruscotto vero: si rifa solo se e' cambiato gioco, versione o salvataggio */
CR.sync=forza=>{const g=CR.gioco(),n=CR.attiva(g),k=g+"|"+n+"|"+CR.stato.rev;if(!forza&&k===CR.chiave)return;CR.chiave=k;
 const gr=$("guidaGrid");if(gr)CR.applicaA(gr,CR.versione(g,n),true);CR.disegnaScelta()};
CR.disegnaScelta=()=>{const g=CR.gioco(),n=CR.attiva(g),s=$("crScelta");if(!s)return;
 const nomi=CR.nomi_gioco(g),k=g+"|"+n+"|"+nomi.join("/");if(s.dataset.k===k)return;s.dataset.k=k;
 s.innerHTML=nomi.map(x=>`<button data-n="${esc(x)}" class="${x===n?"on":""}" aria-pressed="${x===n}">${esc(x)}</button>`).join("")};
/* dati degli altri riquadri (posizione, meteo, freni): solo testo, solo se il riquadro si vede, solo se il testo cambia */
CR.t=(id,tx)=>{const e=$(id);if(e&&e.textContent!==tx)e.textContent=tx};
CR.nasc=(id,si)=>{const e=$(id);if(e&&e.hidden!==si)e.hidden=si};
CR.gap=ms=>ms>0&&ms<600000?"+"+(ms/1000).toFixed(1)+" s":"—";
CR.extra=(u,P)=>{P=P||"";const vis=n=>{const e=document.querySelector((P?"#crPrev":"#guidaGrid")+' [data-w="'+n+'"]');return e&&!e.hidden};const g=u.gioco||CR.gioco();
 if(vis("posizione")){const p=u.posizione;CR.t(P+"xPos",p>0?"P"+p:"—");
  const dav=g==="F1 25"?u.distacco_davanti_ms:u.gap_lmu_davanti_ms,die=g==="F1 25"?u.distacco_dietro_ms:u.gap_lmu_dietro_ms,ha=g!=="ACC";
  CR.nasc(P+"xDavW",!ha);CR.nasc(P+"xDieW",!ha);if(ha){CR.t(P+"xDav",CR.gap(dav));CR.t(P+"xDie",CR.gap(die))}}
 if(vis("meteo")){const f=x=>x==null||isNaN(x)?"—":Math.round(x)+"°";CR.t(P+"xAria",f(u.temp_aria));CR.t(P+"xAsf",f(u.temp_asfalto));
  const cielo=g==="F1 25"?u.meteo||"":g==="Le Mans Ultimate"?(u.pioggia==null?"":u.pioggia>0.05?"pioggia "+Math.round(u.pioggia*100)+"%":"asciutto"):"";
  CR.nasc(P+"xMetW",g==="ACC");CR.t(P+"xMet",cielo||"—")}
 if(vis("freni")){const t=u.temp_freni||[],m=(a,b)=>{const x=[t[a],t[b]].filter(v=>v>0);return x.length?Math.round(Math.max(...x))+"°":"—"};
  CR.t(P+"xFrA",m(0,1));CR.t(P+"xFrP",m(2,3));
  const rip=u.ripartizione_freno,ha=rip!=null&&rip>0;CR.nasc(P+"xRipW",!ha);if(ha)CR.t(P+"xRip",(rip<=1?Math.round(rip*100):Math.round(rip))+"%");
  const ha2=u.abs_livello!=null||u.tc!=null;CR.nasc(P+"xAbsW",!ha2);if(ha2)CR.t(P+"xAbs",(u.abs_livello!=null?u.abs_livello:"–")+" / "+(u.tc!=null?u.tc:"–"))}};
/* ------------------------------ schermata «Personalizza cruscotto» ------------------------------ */
CR.FINTI={collegato:true,auto:"anteprima",marcia:4,velocita:187,giri_motore:6400,freno:0.35,acceleratore:0.8,sterzo:-0.3,
 temp_gomme:[88,91,84,86],pressioni:[27.1,27.3,26.8,26.9],temp_freni:[520,540,410,430],stato_codice:2,in_box:false,giro_corrente_ms:63450,
 ultimo_giro:"1:42.318",miglior_giro:"1:41.902",giri_completati:4,delta_ms:-180,carburante:42.5,consumo_giro:3.1,giri_stimati:13.7,
 posizione:5,gap_lmu_davanti_ms:1450,gap_lmu_dietro_ms:820,distacco_davanti_ms:1450,distacco_dietro_ms:820,temp_aria:23,temp_asfalto:31,
 pioggia:0.1,meteo:"sereno",ripartizione_freno:0.56,tc:3,abs_livello:2};
CR.occupato=(v,escludi)=>{const m=Array.from({length:12},()=>Array(12).fill(null));for(const r of v.riquadri){if(r.id===escludi)continue;for(let y=r.y;y<r.y+r.h&&y<=12;y++)for(let x=r.x;x<r.x+r.w&&x<=12;x++)m[y-1][x-1]=r.id}return m};
CR.libero=(m,x,y,w,h)=>{if(x<1||y<1||x+w>13||y+h>13||w<1||h<1)return false;for(let j=y;j<y+h;j++)for(let i=x;i<x+w;i++)if(m[j-1][i-1])return false;return true};
CR.trovaPosto=(v,id)=>{const m=CR.occupato(v,id),d=CR.RQ[id];for(let w=d.w,h=d.h;w>=2&&h>=2;w=Math.max(2,w-1),h=Math.max(2,h-1)){for(let y=1;y+h<=13;y++)for(let x=1;x+w<=13;x++)if(CR.libero(m,x,y,w,h))return{id,x,y,w,h};if(w===2&&h===2)break}return null};
CR.edCarica=(soloVista)=>{const g=CR.gioco(),n=CR.attiva(g);CR.ed=CR.ed||{};
 if(!soloVista||CR.ed.gioco!==g||CR.ed.nome!==n){Object.assign(CR.ed,{gioco:g,nome:n,v:CR.versione(g,n),prima:null})}
 CR.edDisegna()};
CR.edSalva=(msg)=>{const e=CR.ed;clearTimeout(CR._t);CR._t=setTimeout(async()=>{const ok=await CR.manda({gioco:e.gioco,versione:e.nome,dati:e.v,attiva:true});CR.edMsg(ok?(msg||"Salvato: questo cruscotto è già in uso."):"Non riesco a salvare: controlla che Simapex sia aperto.",!ok)},350)};
CR.edMsg=(t,ko)=>{const m=$("crMsg");if(m){m.textContent=t;m.className="st "+(ko?"ko":"ok")}};
CR.edDisegna=()=>{const e=CR.ed;if(!e)return;const g=e.gioco;
 $("crGioco").textContent="Stai modificando il cruscotto di "+(g==="ACC"?"Assetto Corsa Competizione":g)+". Ogni gioco ha il suo; qui sotto le versioni (per esempio «Gara» e «Prove»).";
 const nomi=CR.nomi_gioco(g);$("crVersioni").innerHTML=nomi.map(x=>`<button data-n="${esc(x)}" class="${x===e.nome?"on":""}" aria-pressed="${x===e.nome}">${esc(x)}</button>`).join("")+`<input id="crNomeV" maxlength="20" value="${esc(e.nome)}" aria-label="Nome della versione" style="flex:none;min-width:8em;max-width:12em">`;
 $("crCancella").hidden=CR.nomi.includes(e.nome);
 const base=$("crPrev");
 if(!base.dataset.pronta){base.dataset.pronta="1";base.classList.add("crPrevGrid");
  base.innerHTML=$("guidaGrid").innerHTML.replace(/ id="(\w+)"/g,' id="p$1"');
  base.querySelectorAll(".w").forEach(w=>{w.tabIndex=0;w.removeAttribute("data-f");const t=CR.RQ[w.dataset.w];w.setAttribute("aria-label",(t?t.n:"Riquadro")+": trascina per spostare, tira l'angolo per ingrandire");
   const nm=document.createElement("span");nm.className="crNome";nm.textContent=t?t.n:"";w.appendChild(nm);
   const mn=document.createElement("span");mn.className="crManico";mn.dataset.m="1";w.appendChild(mn)});
  CR.osserva(base);base.querySelector('[data-w="mappa"] svg').innerHTML=CR.mappaFinta();const vv=base.querySelector("#pgMappaV");if(vv)vv.style.display="none"}
 CR.applicaA(base,e.v,false);CR.edDati();
 $("crScala").value=Math.round((e.v.scala||1)*100);$("crScalaV").textContent=Math.round((e.v.scala||1)*100)+"%";
 $("crTemi").innerHTML=Object.keys(CR.temi).map(t=>`<button data-t="${t}" class="${t===e.v.tema?"on":""}" aria-pressed="${t===e.v.tema}">${CR.temi[t]}</button>`).join("");
 $("crBlocco").checked=e.v.blocco!==false;
 const on=new Set(e.v.riquadri.map(r=>r.id));
 $("crElenco").innerHTML=CR.disponibili(g).map(id=>{const d=CR.RQ[id],nota=(CR.NOTE[g]||{})[id];return`<label><input type="checkbox" data-r="${id}" ${on.has(id)?"checked":""}><span><b>${d.n}</b><small>${d.d}${nota?" "+nota:""}</small></span></label>`}).join("");
 $("crAnnulla").hidden=!e.prima};
CR.edDati=()=>{const e=CR.ed,u=Object.assign({},CR.FINTI,{gioco:e.gioco});
 if(e.gioco==="ACC"){delete u.gap_lmu_davanti_ms}
 disegnaGuida(u,"p");CR.extra(u,"p")};
CR.mappaFinta=()=>{const pts=[[40,200],[40,90],[90,40],[170,50],[200,110],[250,100],[265,190],[200,250],[110,262],[70,235]];
 const l=pts.map(p=>p.join(",")).join(" ");return`<polygon points="${l}" fill="none" stroke="#eef1f6" stroke-width="5" stroke-linejoin="round"/>`+pts.map((p,i)=>`<g><circle cx="${p[0]}" cy="${p[1]}" r="13" fill="#0b0e13" stroke="#8f9aae" stroke-width="2"/><text x="${p[0]}" y="${p[1]+5}" text-anchor="middle" font-size="14" fill="#eef1f6" font-family="sans-serif">${i+1}</text></g>`).join("")+`<circle cx="170" cy="50" r="9" fill="#ff5a1f" stroke="#fff" stroke-width="3"/>`};
/* trascinare e ridimensionare: si lavora sulle celle della griglia, un riquadro non puo' coprirne un altro */
CR.edMuovi=(id,x,y,w,h,salva)=>{const e=CR.ed,r=e.v.riquadri.find(q=>q.id===id);if(!r)return false;
 w=Math.max(1,Math.min(12,w));h=Math.max(1,Math.min(12,h));x=Math.max(1,Math.min(13-w,x));y=Math.max(1,Math.min(13-h,y));
 if(!CR.libero(CR.occupato(e.v,id),x,y,w,h))return false;
 Object.assign(r,{x,y,w,h});if(salva)CR.edSalva("Salvato.");return true};
CR.edDrag=(ev)=>{const w=ev.target.closest(".w[data-w]");if(!w||ev.button>0)return;const base=$("crPrev"),id=w.dataset.w,e=CR.ed,r=e.v.riquadri.find(q=>q.id===id);if(!r)return;
 const rect=base.getBoundingClientRect(),cw=rect.width/12,ch=rect.height/12,ridim=!!ev.target.closest(".crManico"),o={x:r.x,y:r.y,w:r.w,h:r.h},x0=ev.clientX,y0=ev.clientY;
 let ok=true;ev.preventDefault();try{w.setPointerCapture(ev.pointerId)}catch(_){}w.classList.add("crPrendi");
 const muovi=m=>{const dx=Math.round((m.clientX-x0)/cw),dy=Math.round((m.clientY-y0)/ch);
  let n=ridim?{x:o.x,y:o.y,w:Math.max(1,o.w+dx),h:Math.max(1,o.h+dy)}:{x:o.x+dx,y:o.y+dy,w:o.w,h:o.h};
  n.w=Math.min(n.w,13-n.x);n.h=Math.min(n.h,13-n.y);n.x=Math.max(1,Math.min(13-n.w,n.x));n.y=Math.max(1,Math.min(13-n.h,n.y));
  ok=CR.libero(CR.occupato(e.v,id),n.x,n.y,n.w,n.h);w.classList.toggle("crNo",!ok);
  if(ok){w.style.gridColumn=n.x+" / span "+n.w;w.style.gridRow=n.y+" / span "+n.h;w._n=n}};
 const fine=()=>{w.removeEventListener("pointermove",muovi);w.removeEventListener("pointerup",fine);w.removeEventListener("pointercancel",fine);w.classList.remove("crPrendi","crNo");
  if(ok&&w._n){const n=w._n;w._n=null;CR.edPrima();CR.edMuovi(id,n.x,n.y,n.w,n.h,true)}
  CR.applicaA(base,e.v,false);CR.edDati();$("crAnnulla").hidden=!e.prima};
 w.addEventListener("pointermove",muovi);w.addEventListener("pointerup",fine);w.addEventListener("pointercancel",fine)};
CR.edTasto=ev=>{const w=ev.target.closest&&ev.target.closest(".w[data-w]");if(!w||!$("crPrev").contains(w))return;
 const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[ev.key];if(!d)return;ev.preventDefault();
 const r=CR.ed.v.riquadri.find(q=>q.id===w.dataset.w);if(!r)return;CR.edPrima();
 const ok=ev.shiftKey?CR.edMuovi(r.id,r.x,r.y,r.w+d[0],r.h+d[1],true):CR.edMuovi(r.id,r.x+d[0],r.y+d[1],r.w,r.h,true);
 if(!ok)CR.edMsg("Lì non c'è posto: c'è un altro riquadro.",true);CR.applicaA($("crPrev"),CR.ed.v,false);CR.edDati();$("crAnnulla").hidden=!CR.ed.prima;
 const nw=$("crPrev").querySelector('[data-w="'+r.id+'"]');if(nw)nw.focus()};
CR.edPrima=()=>{CR.ed.prima=CR.copia(CR.ed.v)};
CR.edScegli=async n=>{const e=CR.ed;if(!n||n===e.nome)return;await CR.manda({gioco:e.gioco,attiva:n});CR.edCarica();CR.edMsg("Ora usi «"+n+"».")};
CR.edAzioni=()=>{
 $("crPrev").addEventListener("pointerdown",CR.edDrag);document.addEventListener("keydown",CR.edTasto);
 $("crVersioni").onclick=e=>{const b=e.target.closest("button[data-n]");if(b)CR.edScegli(b.dataset.n)};
 $("crElenco").onchange=e=>{const c=e.target.closest("input[data-r]");if(!c)return;const id=c.dataset.r,v=CR.ed.v;CR.edPrima();
  if(c.checked){const p=CR.trovaPosto(v,id);if(!p){c.checked=false;CR.ed.prima=null;CR.edMsg("Non c'è posto: togli un riquadro o rimpicciolisci quelli che hai.",true);return}v.riquadri.push(p)}
  else v.riquadri=v.riquadri.filter(r=>r.id!==id);
  CR.edSalva();CR.edDisegna()};
 const scala=x=>{CR.edPrima();CR.ed.v.scala=Math.max(0.7,Math.min(1.6,Math.round(x*10)/10));CR.edSalva();CR.edDisegna()};
 $("crScala").oninput=()=>scala($("crScala").value/100);$("crMeno").onclick=()=>scala((CR.ed.v.scala||1)-0.1);$("crPiu").onclick=()=>scala((CR.ed.v.scala||1)+0.1);
 $("crTemi").onclick=e=>{const b=e.target.closest("button[data-t]");if(!b)return;CR.edPrima();CR.ed.v.tema=b.dataset.t;CR.edSalva();CR.edDisegna()};
 $("crBlocco").onchange=()=>{CR.edPrima();CR.ed.v.blocco=$("crBlocco").checked;CR.edSalva();CR.edDisegna()};
 $("crTorna").onclick=async()=>{const e=CR.ed;CR.edPrima();const era=e.prima;
  if(CR.nomi.includes(e.nome)){await CR.manda({gioco:e.gioco,togli:e.nome});await CR.manda({gioco:e.gioco,attiva:e.nome});e.v=CR.preset(e.nome)}
  else{e.v=CR.preset("Gara");CR.edSalva("Come prima.")}
  e.prima=era;CR.edDisegna();CR.edMsg("Il cruscotto è tornato come prima. Puoi annullare.")};
 $("crAnnulla").onclick=()=>{const e=CR.ed;if(!e.prima)return;e.v=e.prima;e.prima=null;CR.edSalva("Annullato.");CR.edDisegna()};
 $("crSalva").onclick=()=>{vai("guida")};
 $("crDuplica").onclick=async()=>{const e=CR.ed,n=($("crNomeV").value||"").replace(/\s+/g," ").trim().slice(0,20);
  if(!n||n===e.nome){CR.edMsg("Scrivi un nome nuovo nella casella accanto ai bottoni, poi tocca «Salva come nuova versione».",true);return}
  if(CR.nomi_gioco(e.gioco).length>=6&&!CR.nomi_gioco(e.gioco).includes(n)){CR.edMsg("Ci sono già 6 versioni: eliminane una prima.",true);return}
  const ok=await CR.manda({gioco:e.gioco,versione:n,dati:e.v,attiva:true});if(ok){CR.edCarica();CR.edMsg("Creata la versione «"+n+"»: la stai usando.")}else CR.edMsg("Non riesco a salvare.",true)};
 $("crRinomina").onclick=async()=>{const e=CR.ed,n=($("crNomeV").value||"").replace(/\s+/g," ").trim().slice(0,20);
  if(CR.nomi.includes(e.nome)){CR.edMsg("«Gara», «Prove» e «Qualifica» hanno sempre questo nome: per un nome tuo usa «Salva come nuova versione».",true);return}
  if(!n||n===e.nome||CR.nomi_gioco(e.gioco).includes(n)){CR.edMsg("Scrivi un nome diverso e non già usato.",true);return}
  const vecchio=e.nome;if(await CR.manda({gioco:e.gioco,versione:n,dati:e.v,attiva:true})){await CR.manda({gioco:e.gioco,togli:vecchio});CR.edCarica();CR.edMsg("Nome cambiato in «"+n+"».")}};
 $("crCancella").onclick=async()=>{const e=CR.ed;if(CR.nomi.includes(e.nome))return;await CR.manda({gioco:e.gioco,togli:e.nome});await CR.manda({gioco:e.gioco,attiva:"Gara"});CR.edCarica();CR.edMsg("Versione eliminata.")};
 $("crScelta").onclick=async e=>{const b=e.target.closest("button[data-n]");if(!b)return;await CR.manda({gioco:CR.gioco(),attiva:b.dataset.n})};
 $("crPers").onclick=()=>vai("crusc")};
CR.edAzioni();
/* si aggancia a «vai»: aprendo Guida o Personalizza si rilegge la scelta (utile se l'ha cambiata il telefono) */
{const prima=vai;vai=function(s){prima(s);if(s==="guida"){CR.sync();CR.leggi()}if(s==="crusc"){CR.edCarica();CR.leggi()}}}
CR.osserva($("guidaGrid"));
CR.leggi();
