/* j03 (1.4.0): calendario a mese, uguale su PC e telefono (stesso file). Settimana da lunedì a domenica, oggi evidenziato,
   frecce mese prima/dopo, un tocco su un giorno mostra i suoi eventi. Solo gare online e lezioni di coaching:
   gli allenamenti messi a mano e le proposte non si vedono (restano salvati dove sono). Funzioni pure: nessuna rete, nessun dato scritto. */
(function(G){
 "use strict";
 const MESI=["gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre"];
 const GIORNI=["Lun","Mar","Mer","Gio","Ven","Sab","Dom"];
 const GIORNI_LUNGHI=["domenica","lunedì","martedì","mercoledì","giovedì","venerdì","sabato"];
 const p2=n=>(n<10?"0":"")+n;
 const chiave=(a,m,g)=>a+"-"+p2(m+1)+"-"+p2(g);          /* m = 0..11 */
 const esc=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
 /* stessa regola di piano.tipo_evento: 'lezione' | 'gara' | null (sessioni messe a mano e proposte: non si mostrano) */
 function tipo(v){
  const t=String((v&&v.tipo)||"").toLowerCase();
  if(t==="lezione"||t==="coach")return"lezione";
  if(t==="sessione"||t==="allenamento"||t==="proposta")return null;
  if(t==="gara"||t==="simgrid"||t==="online"||(v&&(v.online||v.sola_lettura)))return"gara";
  return null}
 function giornoDi(v){const m=String((v&&v.quando)||"").match(/^(\d{4})-(\d\d)-(\d\d)/);return m?m[1]+"-"+m[2]+"-"+m[3]:""}
 function oraDi(v){const m=String((v&&v.quando)||"").match(/[ T](\d\d):(\d\d)/);return m?m[1]+":"+m[2]:""}
 /* gare e lezioni, senza quelle già fatte, in ordine di data */
 function filtra(voci){
  return(Array.isArray(voci)?voci:[]).filter(v=>v&&!v.fatto&&tipo(v)&&giornoDi(v)).sort((x,y)=>String(x.quando).localeCompare(String(y.quando)))}
 function perGiorno(voci){const o={};filtra(voci).forEach(v=>{(o[giornoDi(v)]=o[giornoDi(v)]||[]).push(v)});return o}
 /* le caselle del mese: sempre settimane intere, lunedì in testa */
 function caselle(a,m){
  const primo=new Date(a,m,1),vuote=(primo.getDay()+6)%7,n=new Date(a,m+1,0).getDate(),c=[];
  for(let i=0;i<vuote;i++)c.push(null);for(let g=1;g<=n;g++)c.push(g);while(c.length%7)c.push(null);return c}
 function sposta(a,m,d){const x=new Date(a,m+d,1);return{a:x.getFullYear(),m:x.getMonth()}}
 function oggiChiave(adesso){const d=adesso||new Date();return chiave(d.getFullYear(),d.getMonth(),d.getDate())}
 function titoloMese(a,m){return MESI[m].charAt(0).toUpperCase()+MESI[m].slice(1)+" "+a}
 /* il disegno del mese. st = {a, m, sel} (sel = 'AAAA-MM-GG' o ''), rendi(voce) = come si scrive un evento nell'elenco del giorno */
 function html(voci,st,rendi,adesso){
  const per=perGiorno(voci),oggi=oggiChiave(adesso),sel=st.sel||"";
  let h='<div class="mese"><div class="meseTesta"><button type="button" class="meseFr" data-mese="prec" aria-label="Mese prima">‹</button>'+
   '<b class="meseTit" aria-live="polite">'+esc(titoloMese(st.a,st.m))+'</b><button type="button" class="meseFr" data-mese="succ" aria-label="Mese dopo">›</button></div>'+
   '<div class="meseGriglia" role="grid">'+GIORNI.map(g=>'<span class="meseGg" role="columnheader">'+g+'</span>').join("");
  caselle(st.a,st.m).forEach(g=>{
   if(g===null){h+='<span class="meseVuoto"></span>';return}
   const k=chiave(st.a,st.m,g),ev=per[k]||[],cl=["meseG"];
   if(k===oggi)cl.push("oggi");if(k===sel)cl.push("sel");if(ev.length)cl.push("conEv");
   const pt=ev.slice(0,3).map(v=>'<i class="mp '+tipo(v)+'"></i>').join("");
   h+='<button type="button" class="'+cl.join(" ")+'" data-mese="g:'+k+'" role="gridcell"'+(k===oggi?' aria-current="date"':"")+' aria-pressed="'+(k===sel?"true":"false")+'" aria-label="'+g+" "+MESI[st.m]+(ev.length?", "+ev.length+(ev.length===1?" evento":" eventi"):"")+'"><span class="meseN">'+g+'</span><span class="meseP">'+pt+'</span></button>'});
  h+='</div>';
  if(sel){
   const ev=per[sel]||[],d=new Date(+sel.slice(0,4),+sel.slice(5,7)-1,+sel.slice(8,10));
   h+='<div class="meseGiorno"><h3>'+esc(GIORNI_LUNGHI[d.getDay()].replace(/^./,c=>c.toUpperCase())+" "+d.getDate()+" "+MESI[d.getMonth()])+'</h3>'+
    (ev.length?ev.map(v=>rendi?rendi(v):base(v)).join(""):'<p class="mu meseNiente">Niente in programma.</p>')+'</div>'}
  else h+='<p class="mu meseNiente">Tocca un giorno per vedere cosa c’è.</p>';
  return h+'<p class="mu meseLeg"><i class="mp gara"></i> gara online · <i class="mp lezione"></i> lezione col coach</p></div>'}
 /* un evento nell'elenco del giorno, se chi chiama non ne scrive uno suo */
 function base(v){
  const t=tipo(v),ora=oraDi(v);
  return'<div class="meseEv '+t+'"><div class="mu">'+(t==="lezione"?"Lezione col coach":"Gara online")+(ora?" · "+esc(ora):"")+'</div><b>'+esc(v.titolo||"")+'</b>'+
   (v.link?' <a href="'+esc(v.link)+'" target="_blank" rel="noopener">Apri su SimGrid</a>':"")+'</div>'}
 /* un tocco sul disegno: ritorna il nuovo stato (o lo stesso se il tocco non era per il mese). Tocco sullo stesso giorno = si chiude. */
 function tocca(st,azione){
  const s=Object.assign({},st);
  if(azione==="prec"||azione==="succ"){const n=sposta(s.a,s.m,azione==="prec"?-1:1);s.a=n.a;s.m=n.m;s.sel="";return s}
  if(/^g:\d{4}-\d\d-\d\d$/.test(azione||"")){const k=azione.slice(2);s.sel=s.sel===k?"":k;return s}
  return s}
 function iniziale(adesso){const d=adesso||new Date();return{a:d.getFullYear(),m:d.getMonth(),sel:oggiChiave(d)}}
 const Mese={filtra,perGiorno,caselle,sposta,html,tocca,iniziale,tipo,chiave,titoloMese,oggiChiave};
 if(typeof module!=="undefined"&&module.exports)module.exports=Mese;
 G.Mese=Mese;
})(typeof window!=="undefined"?window:globalThis);
