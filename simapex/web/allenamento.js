/* Allenamento (q11): scegli un tema, Simapex propone un esercizio di 5-10 minuti con un obiettivo misurabile.
   Stessa funzione sul PC e sul telefono: AllenaHtml(dati, schede, {puoScegliere, aperto}). Nessun testo lungo: frasi brevi. */
function AllenaHtml(d,schede,o){o=o||{};const e=t=>String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;');
 if(!d||!d.temi||!d.temi.length)return '<div class="card"><h2>Allenamento</h2><p class="mu">Gli esercizi arrivano dal PC: apri Simapex a casa e guida qualche giro.</p></div>';
 const scheda=k=>{const s=(schede||{})[k];return s?`<details class="alle-scheda"><summary>Cos’è: ${e(s.titolo)}</summary><svg viewBox="0 0 160 90" width="100%" style="max-width:260px;display:block;margin:6px 0" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true">${s.svg}</svg><ol style="margin:0;padding-left:1.2em">${s.righe.map(r=>'<li>'+e(r)+'</li>').join('')}</ol></details>`:''};
 let h='';const u=d.ultimo;
 if(u)h+=`<div class="card"><h2>Com’è andata: ${e(u.titolo)}</h2><p class="mu" style="margin:0 0 6px">${e(u.quando)} · ${e(u.pista)} · ${u.giri} giri</p>
  <p style="margin:0 0 6px"><b>${u.raggiunto?'Obiettivo raggiunto.':'Obiettivo non ancora raggiunto.'}</b> ${e(u.misura)}</p>
  ${u.migliorato&&u.migliorato.length?'<p class="mu" style="margin:6px 0 2px">È migliorato</p><ul style="margin:0;padding-left:1.2em">'+u.migliorato.map(x=>'<li>'+e(x)+'</li>').join('')+'</ul>':''}
  ${u.lavorare&&u.lavorare.length?'<p class="mu" style="margin:6px 0 2px">Da lavorare</p><ul style="margin:0;padding-left:1.2em">'+u.lavorare.map(x=>'<li>'+e(x)+'</li>').join('')+'</ul>':''}
  <p style="margin:8px 0 0"><b>Un consiglio:</b> ${e(u.consiglio)}</p><p class="mu" style="margin:6px 0 0">${e(u.gradino||'')}</p></div>`;
 if(o.consigli!==undefined)h+=`<div class="card"><h2>Consigli mentre guidi</h2><p class="mu" style="margin:0 0 6px">Una frase breve dopo il giro, legata al tuo obiettivo. Mai in frenata e mai di fila. Anche a voce: «consigli spenti» / «consigli accesi».</p><button class="${o.consigli?'':'pri'} largo" data-consigli="${o.consigli?'0':'1'}">${o.consigli?'Consigli accesi · tocca per spegnerli':'Consigli spenti · tocca per accenderli'}</button></div>`;
 h+='<div class="card"><h2>Scegli cosa allenare</h2><p class="mu" style="margin:0">Un tema alla volta: 5-10 minuti di simulatore.</p></div>';
 d.temi.forEach(t=>{const sel=d.scelta===t.tema,ap=o.aperto===t.tema||(sel&&!o.aperto);
  h+=`<div class="card" ${sel?'style="border-color:var(--ar,#f90)"':''}><button class="vriga alle-tema" data-alle="${e(t.tema)}" style="width:100%;text-align:left"><b>${e(t.titolo)}</b><span>${sel?'scelto ':''}${ap?'▾':'›'}</span></button><p class="mu" style="margin:4px 0 0">${e(t.breve)}</p>`;
  if(ap)h+=`<div style="margin-top:8px"><p style="margin:0 0 4px"><b>${e(t.nome_pista)}</b> · ${t.minuti} minuti · ${t.giri} giri</p>
   <p style="margin:4px 0"><b>Cosa fare:</b> ${e(t.fare)}</p><p style="margin:4px 0"><b>Obiettivo:</b> ${e(t.obiettivo)}</p>
   ${t.perche?'<p class="mu" style="margin:4px 0">'+e(t.perche)+'</p>':''}<p class="mu" style="margin:4px 0">Come misuro: ${e(t.misura)}</p>${scheda(t.scheda)}
   ${o.puoScegliere?`<button class="${sel?'':'pri'} largo" data-alle-scegli="${e(t.tema)}" style="margin-top:8px">${sel?'Scelto: guida e poi guarda qui':'Scegli questo allenamento'}</button>`
   :'<p class="mu" style="margin:6px 0 0">Per farlo misurare, scegli l’esercizio da Simapex sul PC (a casa).</p>'}</div>`;
  h+='</div>'});
 h+=`<div class="card"><h2>Schede brevi</h2>${['frenata','corda','trazione','pedali','sottosterzo','costanza','qualifica','setup'].map(k=>scheda(k)).join('')}</div>`;
 return h}

/* Scelta a voce del tema (q11, 3b): «lavoriamo sul passo gara», «adesso giro veloce», «voglio imparare a guidare».
   cm = frase già in minuscolo e senza accenti. Ritorna l'id del tema, «guida» (sceglie il sottotema da solo) o "".
   Serve una parola d'invito (lavoriamo, adesso, voglio...) così una domanda all'ingegnere («come sono i freni») non cambia il tema. */
function AllenaTemaVoce(cm){cm=String(cm||'').toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
 cm=cm.replace(/\b(pasto|basso|paso|passo di|ritmo di) gara\b/g,'passo gara').replace(/\b(sul|nel|al) (giro )?(piu )?veloce\b/g,'giro veloce');
 if(!cm||cm.split(' ').length>9)return '';
 if(!/\b(lavor\w*|allen\w*|passiamo|passare|adesso|ora|facciamo|proviamo|provare|concentr\w*|voglio|vorrei|cambia\w*|imparare|impariamo|studiamo)\b/.test(cm))return '';
 if(/\b(imparare|impariamo|imparo)\b.*\bguid\w*|\bguidare meglio\b|\btecnica di guida\b|\bguida base\b/.test(cm))return 'guida';
 if(/\b(freno e (acceleratore|gas)|gas e freno|acceleratore|pedali|uso dei pedali)\b/.test(cm))return 'pedali';
 if(/\b(corda|punto di corda|apice)\b/.test(cm))return 'corda';
 if(/\b(trazione|uscita|uscite)\b/.test(cm))return 'trazione';
 if(/\b(frenata|frenate|frenare|staccata|staccate)\b/.test(cm))return 'frenata';
 if(/\b(setup|assetto)\b/.test(cm))return 'setup';
 if(/\b(giro (veloce|secco|lanciato)|qualifica|qualifiche|giro di qualifica)\b/.test(cm))return 'veloce';
 if(/\b(passo|ritmo|costanza)\b/.test(cm)&&!/\bpassi\b/.test(cm))return 'passo';
 if(/\bgara\b/.test(cm)&&/\b(lavor\w*|allen\w*|concentr\w*)\b/.test(cm))return 'passo';
 return ''}
if(typeof module!=='undefined')module.exports={AllenaTemaVoce};
