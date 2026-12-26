"use strict";
/* CONFRONTO GIRI sul disegno della pista. Lo stesso file serve al PC, al telefono collegato e al telefono fuori casa.
   Dati (confronto.py): a = il tuo giro, b = il riferimento; passo[i] > 0 = in quel punto perdi. */
const ConfrontoSX=(function(){
 const CSS=`.cf{display:grid;gap:10px}.cf-tempi{display:flex;gap:16px;flex-wrap:wrap;align-items:baseline}.cf-tempi b{font-size:1.5em;font-variant-numeric:tabular-nums}
 .cf-tot{font-size:2em;font-weight:800;font-variant-numeric:tabular-nums}.cf-tot.ko{color:var(--ko)}.cf-tot.ok{color:var(--ok)}
 .cf-pista{background:var(--track);border:1px solid var(--line);border-radius:14px;padding:6px}.cf-pista svg{display:block;width:100%;height:auto;max-height:52vh;touch-action:manipulation;cursor:pointer}
 .cf-leg{display:flex;gap:14px;flex-wrap:wrap;font-size:.85em;color:var(--mu)}.cf-leg i{display:inline-block;width:18px;border-radius:3px;margin-right:6px;vertical-align:middle}
 .cf-peg{display:flex;flex-direction:column;gap:8px}.cf-peg button{text-align:left;min-height:52px;display:flex;gap:10px;align-items:center}.cf-peg button.sel{outline:2px solid var(--ac)}
 .cf-peg em{font-style:normal;font-weight:800;color:var(--ko);font-variant-numeric:tabular-nums;white-space:nowrap}.cf-peg small{display:block;color:var(--mu)}
 .cf-det{background:var(--pan2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;font-variant-numeric:tabular-nums}
 .cf-det table{width:100%;border-collapse:collapse}.cf-det td,.cf-det th{text-align:right;padding:3px 0}.cf-det td:first-child,.cf-det th:first-child{text-align:left;color:var(--mu)}.cf-det th{color:var(--mu);font-weight:600}
 .cf-gr{background:var(--track);border:1px solid var(--line);border-radius:10px;padding:4px 6px;touch-action:pan-y;cursor:crosshair}.cf-gr span{font-size:13px;color:var(--mu)}.cf-gr svg{display:block;width:100%}
 .cf-a{color:var(--ac)}.cf-b{color:var(--bl)}`;
 const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
 const tempo=ms=>{if(!ms||ms<=0)return"-";const m=Math.floor(ms/60000);return m+":"+((ms%60000)/1000).toFixed(3).padStart(6,"0")};
 const diff=(ms,cifre)=>(ms>0?"+":ms<0?"−":"")+(Math.abs(ms)/1000).toFixed(cifre==null?3:cifre).replace(".",",");
 const marcia=m=>m==null?"-":m<0?"R":m===0?"N":m;
 /* quanto si perde (+) o si guadagna (-) attorno al punto i, in ms su un 2,5% di giro */
 const attorno=(p,i)=>{let s=0;for(let k=-2;k<=2;k++)s+=p[(i+k+p.length)%p.length]||0;return s};
 const tono=v=>v>=12?["var(--ko)",9]:v<=-12?["var(--ok)",6]:["var(--neutro)",4];

 /* q10: ROTAZIONE DEI CIRCUITI, una per pista, uguale su PC e telefono. Si salva qui (stessa chiave che usava il PC)
    con l'ora della modifica; chi usa questo file decide come mandarla online (onRot). Per pista vince la più recente. */
 const RK="simapex_rot_",RT="simapex_rot_t";
 const gradi=v=>((Math.round(+v||0)%360)+360)%360;
 function rotTempi(){try{return JSON.parse(localStorage.getItem(RT)||"{}")||{}}catch(e){return{}}}
 function rotGet(p){try{return gradi(localStorage.getItem(RK+p))}catch(e){return 0}}
 function rotSet(p,d,t){if(!p)return;d=gradi(d);try{localStorage.setItem(RK+p,String(d));const T=rotTempi();T[p]=t||Date.now();localStorage.setItem(RT,JSON.stringify(T))}catch(e){}
  if(!t&&api.onRot)try{api.onRot(p,d)}catch(e){}}
 /* tutte le rotazioni di questo apparecchio, nel formato dei dati online: {piste:{pista:{g,t}}} */
 function rotTutte(){const T=rotTempi(),o={};try{for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k&&k.indexOf(RK)===0&&k!==RT){const p=k.slice(RK.length);o[p]={g:rotGet(p),t:+T[p]||0}}}}catch(e){}return{piste:o}}
 /* unisce rotazioni arrivate da fuori (PC o dati online): cambia solo le piste modificate più di recente altrove. true = qualcosa è cambiato */
 function rotUnisci(d){const P=d&&d.piste,T=rotTempi();let cambiato=false;if(!P||typeof P!=="object")return false;
  Object.keys(P).forEach(p=>{const v=P[p];if(!v||typeof v!=="object")return;const t=+v.t||0;if(t>(+T[p]||0)||(T[p]==null&&rotGet(p)!==gradi(v.g))){if(rotGet(p)!==gradi(v.g))cambiato=true;rotSet(p,v.g,t||1)}});return cambiato}
 function ruota(X,Z,d){if(!d)return[X,Z];const r=d*Math.PI/180,c=Math.cos(r),sn=Math.sin(r);return[X.map((x,i)=>x*c-Z[i]*sn),X.map((x,i)=>x*sn+Z[i]*c)]}
 /* tasti sotto un disegno: ↺ 90° · ↻ 90° · Originale, più un cursore per la rotazione libera */
 function tastiRot(p){const g=rotGet(p);return`<div class="cf-rot" data-rotp="${esc(p)}" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:6px">
  <button type="button" data-rotd="-90" aria-label="Ruota a sinistra di 90 gradi">↺ 90°</button><button type="button" data-rotd="90" aria-label="Ruota a destra di 90 gradi">↻ 90°</button>
  <button type="button" data-rotd="0"${g?"":" disabled"}>Originale</button>
  <label style="flex:1 1 140px;display:flex;gap:8px;align-items:center;font-size:.85em;color:var(--mu)">Libera<input type="range" min="0" max="359" step="1" value="${g}" data-rotr="1" aria-label="Rotazione libera, in gradi" style="flex:1"></label><span class="num" style="min-width:3.2em;text-align:right">${g}°</span></div>`}
 /* collega i tasti di rotazione dentro el; ridisegna(p) viene chiamata dopo ogni cambio */
 function legaRot(el,ridisegna){el._rotFai=ridisegna;if(el.dataset.rotLegato)return;el.dataset.rotLegato="1";
  el.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("[data-rotd]"),box=b&&b.closest("[data-rotp]");if(!box||e._rot)return;e._rot=1;const p=box.dataset.rotp,v=+b.dataset.rotd;
   rotSet(p,v===0?0:rotGet(p)+v);el._rotFai(p)});
  el.addEventListener("input",e=>{const r=e.target.closest&&e.target.closest("[data-rotr]"),box=r&&r.closest("[data-rotp]");if(!box||e._rot)return;e._rot=1;
   const p=box.dataset.rotp,s=box.querySelector(".num");if(s)s.textContent=gradi(r.value)+"°";try{localStorage.setItem(RK+p,String(gradi(r.value)))}catch(x){}el._rotFai(p,true)});
  el.addEventListener("change",e=>{const r=e.target.closest&&e.target.closest("[data-rotr]"),box=r&&r.closest("[data-rotp]");if(!box||e._rot)return;e._rot=1;rotSet(box.dataset.rotp,r.value);el._rotFai(box.dataset.rotp)})}

 /* q14: NUMERI DELLE CURVE sulla mappa (1, 2, 3... dalla partenza, come li dici all'ingegnere). curve = posizioni 0..1 del giro;
    pt(i) = [x,y] del punto i del disegno di n punti; dim = grandezza del numero. Il numero ha un contorno scuro per leggersi su ogni colore. */
 function numeriCurve(curve,n,pt,dim,et){if(!curve||!curve.length||!n)return"";return curve.map((f,j)=>{const q=pt(Math.min(n-1,Math.max(0,Math.round(f*n)%n)));if(!q)return"";
   return`<text class="cf-curva" x="${(+q[0]).toFixed(1)}" y="${(+q[1]+dim*0.36).toFixed(1)}" text-anchor="middle" font-size="${dim}" font-weight="800" fill="#ffffff" stroke="#0b0e13" stroke-width="${(dim/4).toFixed(1)}" paint-order="stroke" stroke-linejoin="round" pointer-events="none">${et&&et[j]&&et[j].num!=null?et[j].num:j+1}</text>`}).join("")}
 /* g01c: la pista in piccolo con i numeri delle curve (ufficiali se la pista li ha) e l'elenco sotto. m = {x,z,curve,et,ufficiale,avviso}; pista = nome per la rotazione scelta. */
 function mappaCurve(m,pista,alt,compatta){
  if(!m||!m.x||m.x.length<10||!m.curve||!m.curve.length)return"";
  const R=ruota(m.x,m.z,pista?rotGet(pista):0),X=R[0],Z=R[1],n=X.length,mx=Math.min(...X),Mx=Math.max(...X),mz=Math.min(...Z),Mz=Math.max(...Z),k=200/Math.max(Mx-mx,Mz-mz,1);
  const svg=`<svg viewBox="-12 -12 ${((Mx-mx)*k+24).toFixed(0)} ${((Mz-mz)*k+24).toFixed(0)}" style="width:100%;max-height:${alt||190}px;display:block;margin:6px auto" aria-label="Mappa della pista con i numeri delle curve"><polygon points="${X.map((x,i)=>((x-mx)*k).toFixed(1)+","+((Mz-Z[i])*k).toFixed(1)).join(" ")}" fill="none" stroke="#eef1f6" stroke-width="3" stroke-linejoin="round"/><rect x="${((X[0]-mx)*k-4).toFixed(1)}" y="${((Mz-Z[0])*k-4).toFixed(1)}" width="8" height="8" fill="#ff5a1f"/>${numeriCurve(m.curve,n,i=>[(X[i]-mx)*k,(Mz-Z[i])*k],12,m.et)}</svg>`;
  const el=(m.et||[]).filter(e=>e.nome).map(e=>`<span style="white-space:nowrap"><b>${esc(e.num)}</b> ${esc(e.nome)}</span>`).join(" · ");
  if(compatta)return`<div class="cf-mappa">${svg}<div class="mu" style="font-size:.75em">${m.ufficiale?"Numeri ufficiali del circuito":"Numeri non ufficiali (punti più lenti dalla partenza)"}</div></div>`;
  return`<div class="cf-mappa">${svg}${el?`<div class="mu" style="font-size:.85em;line-height:1.5">${el}</div>`:""}<div class="mu" style="font-size:.8em;margin-top:2px">${esc(m.avviso||"")} Il quadratino arancione è la partenza.</div></div>`}
 function disegnoPista(c){
  const d=c.disegno,N=c.passo.length;
  if(!d||!d.x||d.x.length<10){      // senza disegno della pista: il giro steso in una riga
   let r="";for(let i=0;i<N;i++){const t=tono(attorno(c.passo,i));r+=`<rect x="${i*3}" y="${20-t[1]}" width="3.4" height="${t[1]*2}" fill="${t[0]}"/>`}
   const nu=c.peggiori.map((p,k)=>`<text x="${(p.da+p.a)*N*1.5}" y="52" text-anchor="middle" fill="var(--tx)" font-size="16" font-weight="800">${k+1}</text>`).join("");
   return{svg:`<svg viewBox="0 0 ${N*3} 58" aria-label="Il giro dall'inizio alla fine">${r}${nu}<line class="cf-cur" x1="0" x2="0" y1="0" y2="40" stroke="var(--tx)" stroke-width="3"/></svg>`,
    nota:"Disegno della pista non ancora disponibile: il giro è steso in una riga, dalla partenza all'arrivo.",
    punto:(svg,e)=>{const r=svg.getBoundingClientRect();return Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))},
    segna:(svg,f)=>{const l=svg.querySelector(".cf-cur");l.setAttribute("x1",f*N*3);l.setAttribute("x2",f*N*3)}}}
  const R=ruota(d.x,d.z,c.pista?rotGet(c.pista):0),X=R[0],Z=R[1],n=X.length,mx=Math.min(...X),Mx=Math.max(...X),mz=Math.min(...Z),Mz=Math.max(...Z);
  const k=560/Math.max(Mx-mx,Mz-mz,1),W=(Mx-mx)*k+60,H=(Mz-mz)*k+60;
  const P=X.map((x,i)=>[+((x-mx)*k+30).toFixed(1),+((Mz-Z[i])*k+30).toFixed(1)]);
  const at=f=>P[Math.max(0,Math.min(n-1,Math.round(f*n)%n))];
  let s="";for(let i=0;i<n;i+=2){const t=tono(attorno(c.passo,Math.floor(i/n*N))),p=[P[i],P[(i+1)%n],P[(i+2)%n]];s+=`<polyline points="${p.join(" ")}" fill="none" stroke="${t[0]}" stroke-width="${t[1]*1.6}" stroke-linecap="round"/>`}
  const nu=c.peggiori.map((p,j)=>{const q=at((p.da+p.a)/2);return`<g><circle cx="${q[0]}" cy="${q[1]}" r="17" fill="var(--bg)" stroke="var(--tx)" stroke-width="2"/><text x="${q[0]}" y="${q[1]+7}" text-anchor="middle" fill="var(--tx)" font-size="20" font-weight="800">${j+1}</text></g>`}).join("");
  const o=P[0],cur=numeriCurve(d.curve,n,i=>P[i],28,d.curve_et);
  return{svg:`<svg viewBox="0 0 ${W.toFixed(0)} ${H.toFixed(0)}" aria-label="Disegno della pista colorato per differenza, con i numeri delle curve"><polyline points="${P.join(" ")} ${P[0]}" fill="none" stroke="var(--line)" stroke-width="22" stroke-linejoin="round"/>${s}<rect x="${o[0]-6}" y="${o[1]-6}" width="12" height="12" fill="var(--tx)"/>${cur}${nu}<circle class="cf-cur" r="11" cx="${o[0]}" cy="${o[1]}" fill="none" stroke="var(--tx)" stroke-width="4"/></svg>`,
   nota:"Tocca un punto della pista per i dettagli. Il quadratino bianco è la partenza"+(d.curve&&d.curve.length?"; i numeri senza cerchio sono le curve, "+(d.curve_ufficiali?"con i numeri ufficiali del circuito":"non ufficiali, contate dalla partenza")+" (di' «curva 3» all'ingegnere); i numeri nei cerchi sono i punti dove perdi di più.":"."),
   punto:(svg,e)=>{const m=svg.getScreenCTM();if(!m)return null;const q=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.inverse());let best=0,db=1e18;for(let i=0;i<n;i++){const dx=P[i][0]-q.x,dy=P[i][1]-q.y,v=dx*dx+dy*dy;if(v<db){db=v;best=i}}return best/n},
   segna:(svg,f)=>{const q=at(f),l=svg.querySelector(".cf-cur");l.setAttribute("cx",q[0]);l.setAttribute("cy",q[1])}}}

 function grafico(nome,va,vb,h,min,max,scalini){
  const W=600,linea=v=>{if(!v)return"";let d="";v.forEach((y,i)=>{const px=(i/(v.length-1)*W).toFixed(1),py=(h-3-(y-min)/((max-min)||1)*(h-6)).toFixed(1);d+=i?(scalini?`H${px}V${py}`:`L${px} ${py}`):`M${px} ${py}`});return d};
  return`<div class="cf-gr"><span>${nome}</span><svg viewBox="0 0 ${W} ${h}" height="${h}" preserveAspectRatio="none">
  <path d="${linea(vb)}" fill="none" stroke="var(--bl)" stroke-width="2" vector-effect="non-scaling-stroke"/><path d="${linea(va)}" fill="none" stroke="var(--ac)" stroke-width="2" vector-effect="non-scaling-stroke"/>
  <line class="cf-vl" x1="0" x2="0" y1="0" y2="${h}" stroke="var(--tx)" stroke-width="1" vector-effect="non-scaling-stroke"/></svg></div>`}

 /* q14: «alla curva 5, » se il tratto cade vicino a una curva numerata (entro il 4% del giro) */
 function vicinaCurva(c,f){const cu=c.disegno&&c.disegno.curve;if(!cu||!cu.length)return"";let j=-1,db=0.04;cu.forEach((q,i)=>{const d=Math.min(Math.abs(q-f),1-Math.abs(q-f));if(d<=db){db=d;j=i}});const et=c.disegno.curve_et;return j<0?"":"vicino alla curva "+(et&&et[j]?et[j].num+(et[j].nome?" "+et[j].nome:""):(j+1))+", "}
 function monta(el,c){
  if(!document.getElementById("cfCss")){const s=document.createElement("style");s.id="cfCss";s.textContent=CSS;document.head.appendChild(s)}
  if(!c){el.innerHTML='<p class="mu">Questi due giri non si possono confrontare: scegline altri.</p>';return}
  const N=c.passo.length,P=disegnoPista(c),tot=c.totale_ms,a=c.a,b=c.b,v=[...a.v,...b.v];
  const peg=c.peggiori.length?c.peggiori.map((p,i)=>`<button data-peg="${i}"><b>${i+1}</b><em>${diff(p.ms,2)} s</em><span>${esc(p.testo)}${c.lunghezza_m?`<small>${vicinaCurva(c,(p.da+p.a)/2)}a circa ${Math.round(p.da*c.lunghezza_m/10)*10} m dalla partenza</small>`:""}</span></button>`).join(""):'<p class="mu">Nessun punto dove perdi in modo netto.</p>';
  const marce=a.m||b.m;
  el.innerHTML=`<div class="cf">
  <div class="cf-tempi"><div><span class="cf-a">● Giro A</span><br><b>${tempo(a.tempo_ms)}</b></div><div><span class="cf-b">● Giro B (confronto)</span><br><b>${tempo(b.tempo_ms)}</b></div><div class="cf-tot ${tot>0?"ko":"ok"}">${diff(tot)} s</div></div>
  <div class="cf-pista">${P.svg}${c.pista&&c.disegno&&c.disegno.x&&c.disegno.x.length>=10?tastiRot(c.pista):""}</div>
  <div class="cf-leg"><span><i style="height:8px;background:var(--ko)"></i>A perde</span><span><i style="height:5px;background:var(--ok)"></i>A guadagna</span><span><i style="height:3px;background:var(--neutro)"></i>uguale</span></div>
  <div class="cf-det" aria-live="polite"></div>
  <h3 style="margin:4px 0 0">Dove perdi di più</h3><div class="cf-peg">${peg}</div>
  ${grafico("Velocità (km/h)",a.v,b.v,110,Math.min(...v),Math.max(...v))}
  ${grafico("Freno",a.f,b.f,60,0,1)}${grafico("Acceleratore",a.g,b.g,60,0,1)}
  ${marce?grafico("Marcia",a.m,b.m,70,0,Math.max(1,...(a.m||[0]),...(b.m||[0])),true):'<p class="mu">Marcia non registrata in questi giri: compare nei giri fatti da questa versione in poi.</p>'}
  <p class="mu">${P.nota}</p></div>`;
  const svg=el.querySelector(".cf-pista svg"),det=el.querySelector(".cf-det");
  if(c.pista)legaRot(el,(p,solo)=>{const box=el.querySelector(".cf-pista");if(!box)return;const Q=disegnoPista(c);
   const vecchio=box.querySelector("svg");vecchio.outerHTML=Q.svg;const nuovo=box.querySelector("svg");Object.assign(P,Q);nuovo.addEventListener("click",e=>{const f=P.punto(nuovo,e);if(f!=null)vai(f)});
   if(!solo){const r=box.querySelector(".cf-rot");if(r)r.outerHTML=tastiRot(p)}vai(ultimo)});
  let ultimo=0;
  function vai(f){f=Math.max(0,Math.min(0.999,f));ultimo=f;const svg=el.querySelector(".cf-pista svg");const i=Math.floor(f*N),seg=c.segmenti[Math.floor(f*c.segmenti.length)]||0;
   P.segna(svg,f);el.querySelectorAll(".cf-vl").forEach(l=>{l.setAttribute("x1",f*600);l.setAttribute("x2",f*600)});
   let fin=0;for(let k=0;k<=i;k++)fin+=c.passo[k];
   const riga=(n,x,y)=>`<tr><td>${n}</td><td>${x}</td><td>${y}</td></tr>`,pc=x=>Math.round((x||0)*100)+"%";
   det.innerHTML=`<b>${c.lunghezza_m?"A "+Math.round(f*c.lunghezza_m)+" m":"Al "+Math.round(f*100)+"% del giro"}</b> · in questo tratto ${diff(seg,2)} s · fin qui ${diff(fin,2)} s
   <table><tr><th></th><th class="cf-a">A</th><th class="cf-b">B</th></tr>${riga("km/h",a.v[i],b.v[i])}${riga("Freno",pc(a.f[i]),pc(b.f[i]))}${riga("Gas",pc(a.g[i]),pc(b.g[i]))}${riga("Marcia",marcia(a.m&&a.m[i]),marcia(b.m&&b.m[i]))}</table>`}
  svg.addEventListener("click",e=>{const f=P.punto(el.querySelector(".cf-pista svg"),e);if(f!=null)vai(f)});
  el.querySelectorAll(".cf-gr").forEach(g=>{const sposta=e=>{const r=g.querySelector("svg").getBoundingClientRect();vai((e.clientX-r.left)/r.width)};g.addEventListener("click",sposta);g.addEventListener("pointermove",e=>{if(e.pointerType==="mouse")sposta(e)})});
  el.querySelectorAll("[data-peg]").forEach(btn=>btn.addEventListener("click",()=>{const p=c.peggiori[+btn.dataset.peg];el.querySelectorAll("[data-peg]").forEach(x=>x.classList.toggle("sel",x===btn));vai((p.da+p.a)/2);el.querySelector(".cf-pista svg").scrollIntoView({block:"nearest",behavior:"smooth"})}));
  const p0=c.peggiori[0];vai(p0?(p0.da+p0.a)/2:0)}

 /* q09: lo stesso conto di confronto.py, fatto qui (anche fuori casa) con i giri scaricati: f e g arrivano in centesimi */
 function consiglio(a,b,s,PER){const i0=s*PER,i1=(s+1)*PER,sl=x=>x.slice(i0,i1),som=x=>x.reduce((p,q)=>p+q,0);
  const dmin=Math.min(...sl(a.v))-Math.min(...sl(b.v)),dfre=(som(sl(a.f))-som(sl(b.f)))/PER,dgas=(som(sl(a.g))-som(sl(b.g)))/PER;
  if(dfre>0.12)return"Freni più a lungo del riferimento: prova a staccare un po' più tardi e a lasciare il freno prima.";
  if(dmin<=-4)return"Al punto più lento hai "+Math.abs(Math.round(dmin))+" km/h meno: porta più velocità al centro curva.";
  if(dgas<-0.12)return"Dai gas più tardi o meno deciso: prova a riaprire prima in uscita.";
  if(dmin>=4&&dfre<-0.05)return"Qui sei più veloce e freni meno: vedi se puoi tenerlo anche negli altri punti.";
  return"Differenza piccola e distribuita: guarda i grafici qui sotto."}
 function calcola(ga,gb,disegno,lunghezza){
  const sc=g=>({tempo_ms:g.tempo_ms,ts:g.ts||0,t:g.t,v:g.v,f:g.f.map(x=>x/100),g:g.g.map(x=>x/100),m:g.m||null});
  const a=sc(ga),b=sc(gb),N=a.v.length,S=25,PER=Math.floor(N/S),passo=[],seg=[];
  if(!N||a.t.length!==N+1||b.t.length!==N+1)return null;
  for(let i=0;i<N;i++)passo.push((a.t[i+1]-a.t[i])-(b.t[i+1]-b.t[i]));
  for(let s=0;s<S;s++)seg.push(Math.round((a.t[(s+1)*PER]-a.t[s*PER])-(b.t[(s+1)*PER]-b.t[s*PER])));
  const peggiori=[];for(const s of [...seg.keys()].sort((x,y)=>seg[y]-seg[x]).slice(0,3)){if(seg[s]<10)break;peggiori.push({seg:s,da:s/S,a:(s+1)/S,ms:seg[s],testo:consiglio(a,b,s,PER)})}
  return{lunghezza_m:lunghezza||(disegno&&disegno.lunghezza_m)||0,a,b,passo,segmenti:seg,peggiori,totale_ms:a.tempo_ms-b.tempo_ms,disegno:disegno||null}}

 const bello=s=>String(s||"").replace(/^(lmu|f1)_/,"").replace(/_/g," ").replace(/\b([a-z])/g,m=>m.toUpperCase()).replace(/\b(Gt\d|Lmgt3|Lmp2|Bmw|Amg|Evo)\b/g,m=>m.toUpperCase());
 const gioco=a=>/^f1_/.test(a||"")?"F1 25":/^lmu_/.test(a||"")?"Le Mans Ultimate":"ACC";
 const quando=ts=>ts?new Date(ts*1000).toLocaleString("it-IT",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}):"";

 /* Scelta di auto/pista e dei due giri. leggi(url) -> dati JSON dal PC. */
 function selettore(el,leggi){
  let coppie=[],sel={p:0,a:"",b:""},giro=0;
  el.innerHTML='<div class="cf-scelta" style="display:grid;gap:8px"></div><div class="cf-corpo" style="margin-top:10px"></div>';
  const S=el.querySelector(".cf-scelta"),C=el.querySelector(".cf-corpo");
  const voci=p=>{const v=[];p.giri.forEach((g,i)=>v.push([g.k,(i===0?"Ultimo giro · ":g.record?"Giro migliore · ":"")+tempo(g.tempo_ms)+" · "+quando(g.ts)]));
   p.riferimenti.forEach(r=>v.push([r.k,r.nome+" · "+tempo(r.tempo_ms)]));p.sessioni.forEach((s,i)=>v.push([s.k,(i===0?"Migliore dell'ultima sessione":"Migliore della sessione del "+quando(s.id))+" · "+tempo(s.tempo_ms)]));return v};
  function pronti(p){const L=[],u=p.giri[0]&&p.giri[0].k,rec=(p.riferimenti.find(r=>r.k==="@record")||{}).k,rg=p.giri.find(g=>g.record);
   if(u&&rec&&!(rg&&rg.k===u))L.push(["Ultimo contro migliore",u,rec]);else if(p.giri.length>1)L.push(["Ultimo contro il giro prima",u,p.giri[1].k]);
   if(p.sessioni.length>1&&p.sessioni[0].k!==p.sessioni[1].k)L.push(["Questa sessione contro la scorsa",p.sessioni[0].k,p.sessioni[1].k]);
   if(u&&p.riferimenti.some(r=>r.k==="@ideale"))L.push(["Ultimo contro il giro ideale",u,"@ideale"]);return L}
  async function mostra(){const p=coppie[sel.p],n=++giro;if(!p||!sel.a||!sel.b){C.innerHTML='<p class="mu">Servono almeno due giri registrati su questa pista.</p>';return}
   C.innerHTML='<p class="mu">Un attimo...</p>';
   try{const j=await leggi("/api/confronto?auto="+encodeURIComponent(p.auto)+"&pista="+encodeURIComponent(p.pista)+"&a="+encodeURIComponent(sel.a)+"&b="+encodeURIComponent(sel.b));if(n!==giro)return;
    if(j.occupato)C.innerHTML='<p class="mu">Sei in pista: il confronto si apre ai box, per non pesare sul gioco.</p>';else monta(C,j.confronto?Object.assign({},j.confronto,{pista:p.pista}):j.confronto)}catch(e){C.innerHTML='<p class="mu">Il PC non risponde.</p>'}}
  function scelte(){const p=coppie[sel.p],v=voci(p),pr=pronti(p);if(!sel.a){sel.a=pr[0]?pr[0][1]:"";sel.b=pr[0]?pr[0][2]:""}
   const opz=(s)=>v.map(([k,t])=>`<option value="${esc(k)}"${k===s?" selected":""}>${esc(t)}</option>`).join("");
   S.innerHTML=`<select data-x="p" aria-label="Auto e pista">${coppie.map((c,i)=>`<option value="${i}"${i===sel.p?" selected":""}>${esc(bello(c.pista))} · ${esc(bello(c.auto))} · ${gioco(c.auto)}</option>`).join("")}</select>
   <div style="display:flex;gap:8px;flex-wrap:wrap">${pr.map((x,i)=>`<button data-pr="${i}" class="${x[1]===sel.a&&x[2]===sel.b?"pri":""}">${x[0]}</button>`).join("")}</div>
   <details><summary style="min-height:48px">Scelgo io i due giri</summary><div style="display:grid;gap:6px;margin-top:6px"><label class="cf-a">Giro A<select data-x="a">${opz(sel.a)}</select></label><label class="cf-b">Giro B (confronto)<select data-x="b">${opz(sel.b)}</select></label></div></details>`;
   S.querySelectorAll("[data-pr]").forEach(btn=>btn.onclick=()=>{const x=pr[+btn.dataset.pr];sel.a=x[1];sel.b=x[2];scelte();mostra()});
   S.querySelectorAll("select").forEach(s=>s.onchange=()=>{if(s.dataset.x==="p"){sel={p:+s.value,a:"",b:""};scelte()}else sel[s.dataset.x]=s.value;mostra()})}
  return async function(){try{const j=await leggi("/api/confronto/elenco");
    if(j.occupato){if(!coppie.length)C.innerHTML='<p class="mu">Sei in pista: il confronto si apre ai box, per non pesare sul gioco.</p>';return}
    const prima=coppie[sel.p],firma=JSON.stringify(j.coppie);if(el.dataset.firma===firma)return;el.dataset.firma=firma;coppie=j.coppie||[];
    if(!coppie.length){S.innerHTML="";C.innerHTML='<p class="mu">Ancora nessun giro registrato: fai qualche giro completo, poi torna qui.</p>';return}
    const i=prima?coppie.findIndex(c=>c.auto===prima.auto&&c.pista===prima.pista):-1;sel={p:i<0?0:i,a:"",b:""};scelte();mostra()}
   catch(e){if(!coppie.length)C.innerHTML='<p class="mu">Il PC non risponde.</p>'}}}
 const api={numeriCurve,mappaCurve,monta,selettore,calcola,tempo,bello,gioco,quando,esc,rotGet,rotSet,rotTutte,rotUnisci,ruota,tastiRot,legaRot,onRot:null};
 return api})();
