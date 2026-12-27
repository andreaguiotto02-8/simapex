/* k02 (1.4.2): calcolatore di carburante, uguale su PC e telefono (stesso file, anche a PC spento).
   Input: pista, auto, durata in minuti, tipo (Gara / Qualifica / Prove). I numeri (consumo a giro, energia a giro, tempo medio)
   arrivano dal riassunto del PC (`piste[].carb`, calcolati sui giri PULITI salvati): qui si fa solo il conto, nessuna rete, niente salvato tranne
   l'ultima durata e l'ultimo tipo scelti. Mai usato mentre si guida: e' una schermata del menu. */
(function(G){
 "use strict";
 const esc=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
 const virg=n=>String(n).replace(".",",");
 const su=x=>Math.ceil(x-1e-9);                                    /* per eccesso, senza errori da virgola mobile (10 x 3,7 = 37,00000001) */
 const giu=x=>Math.floor(x+1e-9);
 const TIPI=[["gara","Gara"],["qualifica","Qualifica"],["prove","Prove"]];
 const RAPIDI=[20,30,45,60];
 function tempo(s){const t=Math.round(s*10)/10,m=Math.floor(t/60),r=t-m*60;return m+":"+(r<10?"0":"")+r.toFixed(1).replace(".",",")}
 function minutiValidi(m){m=Number(String(m==null?"":m).replace(",","."));return isFinite(m)&&m>=1&&m<=1440?Math.round(m*10)/10:null}

 /* Il conto. c = {giro_s, consumo, energia, serbatoio, n, stima}. Gara a tempo: giri = intero superiore (durata / tempo medio)
    + 1 (si finisce il giro in corso alla bandiera) + 1 di scorta. Qualifica e prove: intero superiore + 1.
    Litri e energia per eccesso. Se il pieno non basta: soste e quanto mettere in ogni stint. */
 function calcola(c,minuti,tipo){
  const m=minutiValidi(minuti);
  if(!c||!(c.giro_s>=30))return{ok:false,motivo:"giri"};
  if(m==null)return{ok:false,motivo:"durata"};
  if(!(c.consumo>0)&&!(c.energia>0))return{ok:false,motivo:"consumo",giro_s:c.giro_s};
  const gara=String(tipo||"gara").toLowerCase()==="gara";
  const giri=su(m*60/c.giro_s)+(gara?2:1);
  const cons=c.consumo>0?c.consumo:null,en=c.energia>0?c.energia:null,serb=c.serbatoio>0?c.serbatoio:null;
  const caps=[];if(cons&&serb)caps.push(giu(serb/cons));if(en)caps.push(giu(100/en));
  const cap=caps.length?Math.max(1,Math.min.apply(null,caps)):null;
  const stints=cap&&giri>cap?su(giri/cap):1;
  const lista=[];let resto=giri;
  for(let i=0;i<stints;i++){const g=Math.floor(resto/(stints-i))+(resto%(stints-i)?1:0);resto-=g;
   const l=cons?su(g*cons):null,e=en?su(g*en):null;
   lista.push({giri:g,litri:l!=null&&serb?Math.min(l,Math.floor(serb)):l,energia:e!=null?Math.min(e,100):null})}
  return{ok:true,giri,soste:stints-1,stint:lista,litri:lista[0].litri,energia:lista[0].energia,
   consumo:cons,energia_giro:en,giro_s:c.giro_s,n:c.n||0,stima:!!c.stima||!(c.n>0),serbatoio:serb,minuti:m,tipo:gara?"gara":String(tipo||"").toLowerCase()}}

 /* ---- schermata ---- */
 function elencoPiste(piste){
  const per={};(piste||[]).forEach(p=>{if(p&&p.pista&&p.carb&&p.carb.giro_s)(per[p.pista]=per[p.pista]||[]).push(p)});
  return Object.keys(per).map(k=>({pista:k,auto:per[k].sort((a,b)=>(b.ultimo_ts||0)-(a.ultimo_ts||0)),ts:Math.max.apply(null,per[k].map(x=>x.ultimo_ts||0))})).sort((a,b)=>b.ts-a.ts)}
 function iniziale(piste,salvato){
  const e=elencoPiste(piste),s=salvato||{};
  return{pista:e.length?e[0].pista:"",auto:e.length?e[0].auto[0].auto:"",minuti:minutiValidi(s.m)||30,tipo:TIPI.some(t=>t[0]===s.t)?s.t:"gara"}}
 function voce(piste,st){return(piste||[]).find(p=>p.pista===st.pista&&p.auto===st.auto&&p.carb)||null}
 function aggiusta(piste,st){
  const e=elencoPiste(piste);if(!e.length)return Object.assign({},st,{pista:"",auto:""});
  const p=e.find(x=>x.pista===st.pista)||e[0];
  return Object.assign({},st,{pista:p.pista,auto:(p.auto.find(a=>a.auto===st.auto)||p.auto[0]).auto})}

 function risultato(r,v,st){
  if(!r.ok){
   const t={giri:"Su questa pista non ho ancora giri puliti: fai qualche giro e torna qui.",durata:"Scrivi la durata in minuti (da 1 a 1440).",
    consumo:"Non ho ancora misurato il consumo di questa auto su questa pista: servono almeno due giri puliti di fila, senza passare dai box."}[r.motivo];
   return'<div class="cbVuoto">'+esc(t)+'</div>'}
  let h='<div class="cbGrande">'+(r.litri!=null?(r.soste?"Al via ":"Imbarca ")+'<b>'+r.litri+' L</b>':"")+'</div>';
  if(r.energia!=null)h+='<div class="cbEn">Energia virtuale <b>'+r.energia+'%</b></div>';
  if(r.soste){h+='<div class="cbSosta">Serve '+(r.soste===1?"1 sosta":r.soste+" soste")+'</div><ol class="cbStint">'+
   r.stint.map(s=>'<li>'+s.giri+' giri'+(s.litri!=null?': <b>'+s.litri+' L</b>':"")+(s.energia!=null?' · energia <b>'+s.energia+'%</b>':"")+'</li>').join("")+'</ol>'}
  const parti=["~"+r.giri+" giri"];
  if(r.consumo)parti.push(virg(r.consumo)+" L a giro");
  if(r.energia_giro)parti.push(virg(r.energia_giro)+"% a giro");
  parti.push("giro medio "+tempo(r.giro_s));
  parti.push(r.stima?"stima":"misurato su "+r.n+(r.n===1?" giro":" giri"));
  h+='<div class="cbPiccolo">'+esc(parti.join(" · "))+'</div>';
  if(r.stima&&v&&v.carb&&v.carb.stima)h+='<div class="cbPiccolo">Stima dal consumo della stessa auto su altre piste: dopo due giri puliti qui diventa un numero misurato.</div>';
  else if(r.stima)h+='<div class="cbPiccolo">Pochi dati: dopo due giri puliti di fila qui il numero diventa misurato.</div>';
  return h}

 const CSS=".cb select,.cb input{font:inherit;color:var(--tx);background:var(--pan2);border:1px solid var(--line);border-radius:10px;padding:10px 12px;min-height:44px;max-width:100%}"+
  ".cb label{display:block;margin:10px 0 4px;color:var(--mu);font-size:.9em}.cb select{width:100%}"+
  ".cbRiga{display:flex;gap:8px;flex-wrap:wrap}.cb .cbRiga button{flex:1 1 0;min-width:56px;min-height:44px;font:inherit;font-weight:700;color:var(--tx);background:var(--btn);border:1px solid var(--line);border-radius:10px;cursor:pointer}"+
  ".cb .cbRiga button[aria-pressed=true]{background:var(--ac);border-color:var(--ac);color:var(--on-ac,#fff)}.cb input[type=number]{width:7em}"+
  ".cbRis{margin-top:14px;text-align:center}.cbGrande{font-size:2.6em;line-height:1.1;font-weight:800}.cbGrande b{color:var(--ac)}.cbEn{font-size:1.4em;margin-top:4px}"+
  ".cbSosta{margin-top:10px;font-size:1.25em;font-weight:700;color:var(--ye)}.cbStint{display:inline-block;text-align:left;margin:6px 0 0;padding-left:1.4em}"+
  ".cbPiccolo{margin-top:10px;font-size:.85em;color:var(--mu)}.cbVuoto{margin:14px 0;color:var(--mu)}";
 function stile(){if(typeof document==="undefined"||document.getElementById("cbStile"))return;const s=document.createElement("style");s.id="cbStile";s.textContent=CSS;document.head.appendChild(s)}

 /* Corpo della schermata (selezioni + risultato). `nome` = {pista(id), auto(voce)} dalla pagina che la ospita. */
 function html(piste,st,nome){
  const e=elencoPiste(piste);
  if(!e.length)return'<div class="card cb"><h2>Carburante</h2><p class="mu">Non vedo ancora giri su cui calcolare. Guida qualche giro pulito (anche in prove libere): poi qui trovi quanta benzina imbarcare per una gara, una qualifica o delle prove.</p></div>';
  const p=e.find(x=>x.pista===st.pista)||e[0],v=voce(piste,st)||p.auto[0],r=calcola(v.carb,st.minuti,st.tipo);
  const opt=(val,txt,sel)=>'<option value="'+esc(val)+'"'+(sel?" selected":"")+'>'+esc(txt)+'</option>';
  return'<div class="card cb"><h2>Carburante</h2>'+
   '<label for="cbPista">Pista</label><select id="cbPista">'+e.map(x=>opt(x.pista,nome.pista(x.pista),x.pista===p.pista)).join("")+'</select>'+
   '<label for="cbAuto">Auto</label><select id="cbAuto">'+p.auto.map(a=>opt(a.auto,nome.auto(a),a.auto===v.auto)).join("")+'</select>'+
   '<label>Durata</label><div class="cbRiga">'+RAPIDI.map(m=>'<button type="button" data-cbm="'+m+'" aria-pressed="'+(Number(st.minuti)===m)+'">'+m+'</button>').join("")+
   '<input id="cbMin" type="number" inputmode="decimal" min="1" max="1440" step="1" value="'+esc(st.minuti)+'" aria-label="Minuti"></div>'+
   '<label>Tipo</label><div class="cbRiga">'+TIPI.map(t=>'<button type="button" data-cbt="'+t[0]+'" aria-pressed="'+(st.tipo===t[0])+'">'+t[1]+'</button>').join("")+'</div>'+
   '<div class="cbRis" id="cbRis" aria-live="polite">'+risultato(r,v,st)+'</div></div>'}

 /* Monta la schermata dentro `el`. opz = {piste:()=>[...], nome:{pista,auto}, memoria:{leggi(),scrivi(o)}} */
 function monta(el,opz){
  if(!el)return null;stile();
  const piste=opz.piste(),mem=opz.memoria||{leggi:()=>null,scrivi:()=>{}};
  let st=aggiusta(piste,Object.assign(iniziale(piste,mem.leggi()),el._cbSt?{pista:el._cbSt.pista,auto:el._cbSt.auto}:{}));
  if(el._cbSt){st.minuti=el._cbSt.minuti;st.tipo=el._cbSt.tipo}
  el._cbSt=st;
  const giu_=()=>{el.innerHTML=html(opz.piste(),st,opz.nome);el._cbSt=st};
  const solo=()=>{const P=opz.piste(),v=voce(P,st),r=document.getElementById("cbRis");if(r)r.innerHTML=risultato(calcola(v&&v.carb,st.minuti,st.tipo),v,st);
   el._cbSt=st;mem.scrivi({m:st.minuti,t:st.tipo})};
  el.onchange=e=>{const t=e.target;if(!t)return;
   if(t.id==="cbPista"){st=aggiusta(opz.piste(),Object.assign({},st,{pista:t.value,auto:""}));giu_();return}
   if(t.id==="cbAuto"){st=Object.assign({},st,{auto:t.value});solo();return}
   if(t.id==="cbMin"){const m=minutiValidi(t.value);if(m!=null){st=Object.assign({},st,{minuti:m});document.querySelectorAll("[data-cbm]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.cbm)===m)))}solo()}};
  el.oninput=e=>{const t=e.target;if(t&&t.id==="cbMin"){const m=minutiValidi(t.value);if(m!=null){st=Object.assign({},st,{minuti:m});document.querySelectorAll("[data-cbm]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.cbm)===m)));solo()}}};
  el.onclick=e=>{const b=e.target.closest&&e.target.closest("button");if(!b)return;
   if(b.dataset.cbm){st=Object.assign({},st,{minuti:Number(b.dataset.cbm)});const i=document.getElementById("cbMin");if(i)i.value=st.minuti;
    document.querySelectorAll("[data-cbm]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));solo()}
   else if(b.dataset.cbt){st=Object.assign({},st,{tipo:b.dataset.cbt});document.querySelectorAll("[data-cbt]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));solo()}};
  giu_();return st}

 const Carburante={calcola,elencoPiste,iniziale,aggiusta,html,risultato,monta,tempo,minutiValidi};
 if(typeof module!=="undefined"&&module.exports)module.exports=Carburante;
 G.Carburante=Carburante;
})(typeof window!=="undefined"?window:globalThis);
