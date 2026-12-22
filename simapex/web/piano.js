/* u01 «Calendario dinamico» (PC): lezioni col coach e gare online a mano, allenamenti costruiti intorno, giorni e orari preferiti.
   Il piano si ricalcola ogni volta da oggi (nessun arretrato). Ogni allenamento apre il SUO foglio di lavoro. Mai la rete qui: legge /api/piano. */
const CD={d:null};
const cdE=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const CD_G=["Lun","Mar","Mer","Gio","Ven","Sab","Dom"];
function cdPrefsHtml(p){
 const ch=(l,arr)=>CD_G.map((n,i)=>'<label class="cdG"><input type="checkbox" data-pg="'+l+'" value="'+i+'"'+(arr.includes(i)?" checked":"")+'> '+n+'</label>').join("");
 return '<details class="cdPref"><summary><b>Giorni e orari preferiti</b></summary>'+
  '<p class="mu">In settimana giri la sera; nel weekend solo se serve a preparare una gara o una lezione.</p>'+
  '<div class="cdRiga"><span>In settimana</span>'+ch("giorni",p.giorni)+' <label>alle <input type="time" id="cdOraSera" value="'+cdE(p.ora_sera)+'"></label></div>'+
  '<div class="cdRiga"><span>Weekend (se hai tempo)</span>'+ch("weekend",p.weekend)+' <label>alle <input type="time" id="cdOraWe" value="'+cdE(p.ora_weekend)+'"></label></div>'+
  '<div class="cdRiga"><label>Al massimo <input type="number" min="1" max="7" id="cdMax" value="'+p.max_settimana+'" style="width:3.5em"> sessioni a settimana</label> '+
  '<label>da <select id="cdMin">'+[30,60,90].map(m=>'<option'+(m===p.minuti?" selected":"")+'>'+m+'</option>').join("")+'</select> minuti</label> <button id="cdSalva" class="pri">Salva</button> <span class="mu" id="cdMsg"></span></div></details>'}
function cdHtml(j){
 if(!j||!j.sessioni)return '<p class="mu">Non riesco a leggere il piano adesso.</p>';
 let h=(j.note||[]).map(n=>'<p class="cdNota">'+cdE(n)+'</p>').join("");
 if(!j.sessioni.length)h+='<p class="mu">Nessun allenamento in programma nei giorni scelti. Aggiungi una gara o una lezione qui sotto, oppure cambia i giorni preferiti.</p>';
 h+=j.sessioni.map(s=>{
  if(s.stato==="fatto")return '<div class="rich cdS fatto"><b>'+cdE(s.giorno_bello||s.data)+'</b> · fatto, bravo.</div>';
  return '<div class="rich cdS"><b>'+cdE(s.giorno_bello)+(s.ora?", "+cdE(s.ora):"")+'</b> · '+cdE(s.titolo)+(s.spostata?' <span class="pill">spostata</span>':"")+
   '<div class="mu">'+cdE(s.motivo||"")+(s.focus?". "+cdE(s.focus):"")+'</div>'+
   '<button class="pri" data-cdfoglio="'+cdE(s.data)+'">Apri il foglio di lavoro</button></div>'}).join("");
 return h+cdPrefsHtml(j.prefs)}
async function cdDisegna(){
 const B=$("cdLista");if(!B)return;
 try{CD.d=await api("/api/piano?g="+encodeURIComponent(GSEL||""));B.innerHTML=cdHtml(CD.d);cdLega()}
 catch(e){B.innerHTML='<p class="mu">Non riesco a leggere il piano adesso.</p>'}}
function cdLega(){
 const B=$("cdLista");if(!B)return;
 B.querySelectorAll("button[data-cdfoglio]").forEach(b=>b.onclick=()=>cdApri(b.dataset.cdfoglio));
 const s=$("cdSalva");if(s)s.onclick=async()=>{
  const g=l=>[...B.querySelectorAll('input[data-pg="'+l+'"]:checked')].map(x=>+x.value);
  const m=$("cdMsg");try{CD.d=await api("/api/piano",{gioco:GSEL||"",prefs:{giorni:g("giorni"),weekend:g("weekend"),ora_sera:$("cdOraSera").value,ora_weekend:$("cdOraWe").value,max_settimana:+$("cdMax").value,minuti:+$("cdMin").value}});
   B.innerHTML=cdHtml(CD.d);cdLega();const mm=$("cdMsg");if(mm)mm.textContent="Salvato."}catch(e){if(m)m.textContent="Non sono riuscito a salvare."}}}
/* l'allenamento del calendario apre la schermata Sessione › Prima con il suo foglio gia' pronto */
function cdApri(data){SF.data=data;SF.d=null;SF.fase="prima";vai("sessione")}
async function cdAggiungi(){
 const q=$("cdQ").value.replace("T"," "),k=$("cdK").value,t=$("cdT").value.trim(),m=$("cdAggMsg");
 if(!q){m.textContent="Scegli giorno e ora.";return}
 const titolo=t||(k==="lezione"?"Lezione col coach":"Gara online");
 try{const r=await fetch("/api/calendario",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({azione:"aggiungi",quando:q,titolo:titolo,tipo:k,online:true,gioco:GSEL||""})}).then(x=>x.json());
  if(r.ok){$("cdT").value="";m.textContent="Aggiunta. Il piano si è aggiornato.";cdDisegna();if(typeof disegnaCal==="function")disegnaCal(r.voci)}else m.textContent="Non sono riuscito ad aggiungerla."}catch(e){m.textContent="Non sono riuscito ad aggiungerla."}}
document.addEventListener("DOMContentLoaded",()=>{const b=$("cdAdd");if(b)b.onclick=cdAggiungi});
