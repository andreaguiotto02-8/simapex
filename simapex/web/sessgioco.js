"use strict";
/* q29c «Sessioni di gioco»: ogni sessione (stessa auto e pista, senza pause lunghe) e' una riga; aperta, i giri sono divisi per stint
   (uscita dai box > rientro) con tempi, settori, «sporco», benzina e gomme. Solo da vedere: non cambia come si salvano i giri. */
const SGS={lista:[],aperta:null,det:null};
const sgT=ms=>{const t=ms/1000,m=Math.floor(t/60);return m+":"+(t-m*60).toFixed(3).padStart(6,"0")};
const sgS=ms=>(ms/1000).toFixed(3).replace(".",",");
const sgData=ts=>ts?new Date(ts*1000).toLocaleDateString("it-IT",{weekday:"short",day:"2-digit",month:"2-digit"}):"";
const sgOra=ts=>ts?new Date(ts*1000).toLocaleTimeString("it-IT",{hour:"2-digit",minute:"2-digit"}):"";
const sgNome=s=>s&&s.nome_auto?String(s.nome_auto):bello(s.auto);
const SG_TIPI={0:"Prove",1:"Qualifica",2:"Gara"};
/* la scritta accanto al tempo: «sporco» = il gioco ha annullato il giro; «lento» = oltre il 7% dal migliore pulito */
function sgSegno(g){return g.sp?'<span class="sgsp" title="Giro sporco: il gioco l’ha annullato (limiti pista o altro). Non conta per i record.">sporco</span>':g.ln?'<span class="sgln" title="Giro lento: oltre il 7% dal tuo migliore pulito della sessione.">lento</span>':""}
async function disegnaSessGioco(){const el=$("sgCorpo");if(!el)return;
 try{SGS.lista=(await api("/api/sessioni-gioco?g="+encodeURIComponent(typeof GSEL!=="undefined"?GSEL||"":""))).sessioni||[]}catch(e){el.innerHTML='<p class="mu">Non riesco a leggere le sessioni adesso.</p>';return}
 if(!SGS.lista.length){el.innerHTML='<div class="card"><h2>Sessioni</h2><p class="mu">Nessuna sessione ancora: dopo qualche giro compare qui.</p></div>';return}
 if(SGS.aperta!==null&&SGS.lista.some(x=>x.id===SGS.aperta)){await sgApri(SGS.aperta);return}
 SGS.aperta=null;SGS.det=null;sgElenco()}
function sgElenco(){const el=$("sgCorpo");
 el.innerHTML=`<div class="card"><h2>Sessioni</h2><p class="mu">Ogni riga è una sessione di gioco: la stessa auto e pista, senza una pausa lunga in mezzo. Toccala per vedere i giri divisi per stint.</p></div>`+
  `<div class="sgl">`+SGS.lista.map(x=>`<button class="sgr" data-sg="${x.id}"><span><b>${esc(bello(x.pista))}</b><small>${esc(sgNome(x))}</small></span><span class="sgq"><b>${esc(sgData(x.id))}</b> ${esc(sgOra(x.id))}<small>${x.giri} ${x.giri===1?"giro":"giri"}${x.stint>1?" · "+x.stint+" stint":""}${x.sporchi?" · "+x.sporchi+" sporc"+(x.sporchi===1?"o":"hi"):""}</small></span><span class="sgm">${esc(x.miglior_giro)}<small>miglior giro</small></span></button>`).join("")+`</div>`}
async function sgApri(id){const el=$("sgCorpo");SGS.aperta=id;
 try{SGS.det=(await api("/api/sessione-gioco?id="+id)).sessione}catch(e){SGS.det=null}
 const s=SGS.det;if(!s){SGS.aperta=null;sgElenco();return}
 let h=`<button class="sgind" data-sg="">‹ Tutte le sessioni</button><div class="card"><h2>${esc(bello(s.pista))} · ${esc(sgNome(s))}</h2><p class="mu" style="margin:0">${esc(sgData(s.id))} dalle ${esc(sgOra(s.id))} alle ${esc(sgOra(s.fine))} · ${s.giri} ${s.giri===1?"giro":"giri"} · ${s.dettaglio.length} ${s.dettaglio.length===1?"stint":"stint"} · miglior giro <b>${esc(s.miglior_giro)}</b></p>
  <p class="mu" style="font-size:.85em;margin:.4em 0 0">Stint = dall’uscita dai box al rientro. <span class="sgsp">sporco</span> = il gioco ha annullato il giro. <span class="sgln">lento</span> = oltre il 7% dal migliore pulito. Chi è in viola è il migliore dello stint.</p></div>`;
 h+=s.dettaglio.map(st=>{const tipo=SG_TIPI[st.sess]||"";const haS=st.giri.some(g=>g.s),haC=st.giri.some(g=>g.c!=null),haE=st.giri.some(g=>g.e!=null),haU=st.giri.some(g=>g.u!=null);
  return `<div class="card sgst"><h2>Stint ${st.n}${tipo?` <span class="pill">${tipo}</span>`:""}</h2><p class="mu" style="margin:0 0 .4em">${esc(sgOra(st.inizio))}–${esc(sgOra(st.fine))} · ${st.giri.length} ${st.giri.length===1?"giro":"giri"} · migliore dello stint <b>${esc(sgT(st.miglior_ms))}</b>${st.tutti_sporchi?" (tutti i giri sporchi)":""}</p>
  <table><tr><th>Ora</th><th>Tempo</th><th></th>${haS?"<th>Settori</th>":""}${haC?"<th>Benzina</th>":""}${haE?"<th>Energia</th>":""}${haU?"<th>Gomme</th>":""}</tr>`+
  st.giri.map(g=>`<tr class="${g.ts===st.miglior_ts?"sgbest":""}"><td>${esc(sgOra(g.ts))}</td><td class="num">${g.ts===st.miglior_ts?'<b class="viola">'+esc(sgT(g.ms))+"</b>":esc(sgT(g.ms))}</td><td>${sgSegno(g)}</td>${haS?`<td class="num">${g.s?g.s.map(sgS).join(" · "):"—"}</td>`:""}${haC?`<td>${g.c!=null?g.c+" L":"—"}</td>`:""}${haE?`<td>${g.e!=null?g.e+" %":"—"}</td>`:""}${haU?`<td>${g.u!=null?"usura "+g.u+"%":"—"}</td>`:""}</tr>`).join("")+`</table></div>`}).join("");
 el.innerHTML=h;window.scrollTo(0,0)}
(function(){const el=document.getElementById("sgCorpo");if(!el)return;el.onclick=e=>{const b=e.target.closest("button[data-sg]");if(!b)return;if(b.dataset.sg==="")disegnaSessGioco(SGS.aperta=null);else sgApri(parseInt(b.dataset.sg))}})();
