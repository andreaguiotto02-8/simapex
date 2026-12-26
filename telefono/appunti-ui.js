"use strict";
/* g03 (26/12/2026): gli appunti detti a voce, resi utili. UN solo file per PC e telefono (stesso disegno, stessi numeri).
   - «I tuoi appunti» a fine sessione: divisi per blocco (giri veloci / passo gara) e curva, ognuno con i numeri di quel punto.
   - «Appunti per Imola (3)»: una riga, i piu' utili per primi; si apre con un tocco.
   Ogni appunto si segna «fatto» o si toglie con un tocco. Niente cambia da solo: ne' la schermata, ne' l'ordine mentre lo guardi.
   I numeri li calcola il PC (appunti_uso.py): qui si scrive soltanto quello che arriva. Il testo di Otto resta nei suoi dati privati. */
var AppUI=(function(){
const E=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const CHIP={meglio:["✔ Ha funzionato","apOk"],peggio:["✖ Peggio","apKo"],uguale:["= Uguale","apMu"],pochi:["Troppo pochi giri","apMu"],
 nodati:["Senza numeri","apMu"],separazione:["Giro lento","apMu"],chiarire:["? Da scegliere","apAv"]};
const aperto={};
function scelta(r){
 if(!r.da_chiarire)return"";
 const det=r.curva_et||r.curva_num,pos=r.curva_posizione_et;
 return'<div class="apSc"><span class="apQ">Quale curva intendevi?</span>'+
  (det?'<button data-apaz="detta" data-apid="'+r.id+'">Curva '+E(det)+' (quella che hai detto)</button>':"")+
  (pos?'<button data-apaz="posizione" data-apid="'+r.id+'">Curva '+E(pos)+' (dove eri)</button>':"")+"</div>"}
function conferma(r){
 if(!r.confermare)return"";
 return'<div class="apSc"><span class="apQ">Non ero sicuro che fosse un appunto. Lo tieni?</span>'+
  '<button data-apaz="tieni" data-apid="'+r.id+'">Tienilo</button><button data-apaz="scarta" data-apid="'+r.id+'">Scartalo</button></div>'}
function riga(r,prima,sola){
 const ch=CHIP[r.esito]||CHIP.nodati,id=r.id;
 const testa=prima?r.contesto:(r.giro_intero?"Giro intero":"Curva "+(r.curva_et||r.curva_num||"?"))+(r.dettaglio?" · "+r.dettaglio.replace(/, curva .*$/,"").replace(/,\s*/g," · "):"");
 const numeri=r.frase&&r.esito!=="chiarire"?'<div class="apNum">'+E(r.frase)+"</div>":"";
 return'<li class="apRiga'+(r.fatto?" apFatto":"")+'" data-apid="'+id+'"><div class="apCtx">'+E(testa)+"</div>"+
  '<div class="apTxt">'+E(r.testo)+"</div>"+
  '<div class="apEs"><span class="apChip '+ch[1]+'">'+E(ch[0])+"</span>"+(r.fatto?'<span class="apChip apOk">✓ Fatto</span>':"")+"</div>"+numeri+(sola?"":scelta(r)+conferma(r)+
  '<div class="apBt">'+(r.fatto?'<button data-apaz="riapri" data-apid="'+id+'">Riapri</button>':'<button data-apaz="fatto" data-apid="'+id+'">✓ Fatto</button>')+
  '<button data-apaz="togli" data-apid="'+id+'">Togli</button></div>')+'</li>'}
/* fine sessione */
function dopoHtml(d,sola){
 if(!d||!d.ok)return'<div class="card apDopo"><h2>I tuoi appunti</h2><p class="mu">Non riesco a leggerli adesso. Riprova tra poco.</p></div>';
 if(d.occupato)return"";
 if(!d.n)return'<div class="card apDopo"><h2>I tuoi appunti</h2><p class="mu">Nessun appunto in questa sessione. In pista, tieni premuto il tasto radio e dillo a voce: lo ritrovi qui.</p></div>';
 return'<div class="card apDopo"><div class="apTesta"><h2>I tuoi appunti</h2><span class="mu">'+E(d.nome_pista||"")+" · "+d.n+(d.n===1?" appunto":" appunti")+"</span></div>"+
  (d.da_decidere?'<p class="mu">'+d.da_decidere+(d.da_decidere===1?" appunto aspetta":" appunti aspettano")+" una tua scelta, qui sotto.</p>":"")+
  d.blocchi.map(b=>'<h3 class="apBl">'+E(b.titolo)+' <span class="mu">· '+b.n+"</span></h3><ul class=\"apLista\">"+b.righe.map(r=>riga(r,false,sola)).join("")+"</ul>").join("")+
  '<p class="mu apNota">Numeri veri dei tuoi giri puliti: servono almeno 2 prima e 2 dopo l’appunto, nello stesso blocco. Qualifica e passo gara non si mescolano.'+(sola?' Per segnare «fatto» o togliere un appunto serve il PC acceso.':'')+'</p></div>'}
/* la volta dopo */
function primaHtml(d,chiave,sola){
 if(!d||!d.ok||d.occupato||!d.n)return"";
 const k=chiave||"p";
 return'<details class="apPrima" data-apk="'+E(k)+'"'+(aperto[k]?" open":"")+"><summary>"+E(d.titolo)+(d.da_decidere?" · "+d.da_decidere+" da scegliere":"")+"</summary>"+
  '<ul class="apLista">'+d.lista.map(r=>riga(r,true,sola)).join("")+"</ul></details>"}
/* i tocchi: agisci(id, azione) deve ritornare una promessa; dopo il tocco si chiama ridisegna() */
function aggancia(radice,agisci,ridisegna){
 if(!radice||radice.dataset.apOk)return;radice.dataset.apOk="1";
 radice.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("button[data-apaz]");if(!b||!radice.contains(b))return;
  e.preventDefault();b.disabled=true;
  Promise.resolve(agisci(+b.dataset.apid,b.dataset.apaz)).catch(()=>{}).then(()=>{if(ridisegna)return ridisegna()}).catch(()=>{})});
 radice.addEventListener("toggle",e=>{const d=e.target;if(d&&d.classList&&d.classList.contains("apPrima"))aperto[d.dataset.apk||"p"]=d.open},true)}
return{dopoHtml,primaHtml,aggancia,riga}})();
