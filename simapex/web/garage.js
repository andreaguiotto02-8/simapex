/* v01 «Garage» (PC): campo visivo, guida del volante G29 a passi, storico delle modifiche al setup.
   La formula del FOV è la stessa di simapex/garage.py (controllata da tests/test_v01_garage.py). Legge /api/garage; il freno dal vivo da ST.freno. */
const GA={d:null,passo:0,max:0,min:1,visto:false};
const gaE=t=>String(t==null?"":t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const GA_FORM={"16:9":[16,9],"16:10":[16,10],"21:9":[21,9],"32:9":[32,9],"4:3":[4,3]};
function gaFov(diag,formato,dist,n){
 diag=+diag;dist=+dist;n=+n;const f=GA_FORM[formato];
 if(!f||!(diag>=10&&diag<=100)||!(dist>=20&&dist<=300)||![1,2,3].includes(n))return null;
 const k=diag*2.54/Math.hypot(f[0],f[1]),w=f[0]*k,h=f[1]*k,ang=l=>Math.atan(l/(2*dist))*360/Math.PI;
 const v=ang(h),o1=ang(w),o=o1*n,p=(o-77)/2,cl=(x,a,b)=>Math.max(a,Math.min(b,x)),r=x=>Math.round(x);
 return{verticale:Math.round(v*10)/10,orizzontale:Math.round(o*10)/10,lmu:r(cl(v,10,100)),acc:r(cl(v,10,120)),f1:r(cl(p,-20,20)),f1_fuori:p<-20||p>20,n:n}}
function gaFreno(max,min){
 if(max<=0.02)return{ok:false,t:"Il freno non si muove: premilo, e controlla che il volante sia collegato."};
 if(min>0.03)return{ok:false,t:"A piede sollevato il freno legge già "+Math.round(min*100)+"%: riduci la zona morta in basso o ricalibra."};
 if(max<0.98)return{ok:false,t:"Premendo a fondo il gioco legge solo il "+Math.round(max*100)+"%: nel software Logitech porta la forza del freno a 100% e la zona morta in alto a zero, poi riprova."};
 return{ok:true,t:"Il 100% del freno viene letto bene."}}
function gaPref(){try{return JSON.parse(localStorage.getItem("simapex_garage")||"{}")}catch(e){return{}}}
function gaSalva(o){try{localStorage.setItem("simapex_garage",JSON.stringify(Object.assign(gaPref(),o)))}catch(e){}}
function gaFovHtml(){const p=Object.assign({diag:27,formato:"16:9",dist:70,n:1},gaPref().fov||{});
 const op=(l,v)=>l.map(x=>"<option"+(String(x)===String(v)?" selected":"")+">"+x+"</option>").join("");
 return '<div class="w"><h3>Campo visivo (FOV)</h3><p class="mu">Scrivi lo schermo e dove siedi: ti dico il numero per ogni gioco.</p>'+
 '<div class="row gaR"><label>Diagonale (pollici) <input type="number" id="gaDiag" min="10" max="100" step="0.5" value="'+p.diag+'" style="width:5em"></label>'+
 '<label>Formato <select id="gaForm">'+op(Object.keys(GA_FORM),p.formato)+'</select></label>'+
 '<label>Occhi-schermo (cm) <input type="number" id="gaDist" min="20" max="300" value="'+p.dist+'" style="width:5em"></label>'+
 '<label>Schermi <select id="gaN">'+op([1,2,3],p.n)+'</select></label></div><div id="gaRis" class="gaRis"></div>'+
 '<p class="mu">Formula: angolo = 2 · arctan(lato / (2 · distanza)); con l\'altezza è il verticale, con la larghezza l\'orizzontale (×3 con tre schermi).</p></div>'}
function gaFovDisegna(){const r=$("gaRis");if(!r)return;const f=gaFov($("gaDiag").value,$("gaForm").value,$("gaDist").value,$("gaN").value);
 if(!f){r.innerHTML='<p class="mu">Controlla i numeri (diagonale 10-100, distanza 20-300 cm).</p>';return}
 gaSalva({fov:{diag:+$("gaDiag").value,formato:$("gaForm").value,dist:+$("gaDist").value,n:+$("gaN").value}});
 r.innerHTML='<table><tr><td><b>Le Mans Ultimate</b></td><td><b>'+f.lmu+'°</b> verticale</td></tr><tr><td><b>ACC</b></td><td><b>'+f.acc+'°</b> verticale</td></tr>'+
 '<tr><td><b>F1 25</b></td><td><b>'+f.f1+'</b> (scala del gioco, da -20 a +20)</td></tr></table>'+
 '<p class="mu">F1 25 non usa i gradi: il numero è una stima della comunità (0 = 77° orizzontali, 2° a passo), non di EA: provalo e correggilo a occhio.'+(f.f1_fuori?' Era fuori scala: ho messo il limite.':'')+(f.n>1?' Con '+f.n+' schermi vale il verticale di UNO schermo.':'')+'</p>'}
function gaGuidaHtml(){const P=(GA.d&&GA.d.guida)||[];if(!P.length)return"";const i=Math.min(GA.passo,P.length-1),p=P[i],fatti=gaPref().g29||[];
 let h='<div class="w"><h3>Volante G29 · passo '+(i+1)+' di '+P.length+': '+gaE(p.titolo)+'</h3><p>'+gaE(p.testo)+'</p><p class="mu"><b>Dove:</b> '+gaE(p.dove)+'</p><p class="mu"><b>Prova:</b> '+gaE(p.prova)+'</p>';
 if(p.telemetria==="freno")h+='<div class="card" id="gaFreno"><b>Freno letto dal gioco: <span id="gaFrenoV">–</span></b><div class="gaBar"><i id="gaFrenoB"></i></div><p id="gaFrenoT" class="mu">Premi a fondo il pedale e mollalo.</p><button id="gaFrenoZ">Riprova da capo</button></div>';
 h+='<div class="row"><button data-gap="-1"'+(i?"":" disabled")+'>‹ Indietro</button><button class="pri" data-gap="ok">'+(fatti.includes(p.id)?"✓ Fatto":"Fatto")+'</button></div>'+
 '<p class="mu">'+P.map((q,k)=>(fatti.includes(q.id)?"✓ ":(k===i?"● ":"○ "))+gaE(q.titolo)).join(" · ")+'</p></div>';return h}
function gaStoricoHtml(){const S=(GA.d&&GA.d.storico)||[];
 return '<div class="w"><h3>Cosa hai già cambiato</h3>'+(S.length?'<ul>'+S.map(x=>'<li>'+gaE(x.quando)+' · '+gaE(x.auto)+' · '+gaE(x.pista)+': '+x.modifiche.map(y=>gaE(y.cosa)+(y.perche?' ('+gaE(y.perche)+')':'')).join('; ')+' — <b>'+gaE(x.risultato)+'</b></li>').join('')+'</ul>':'<p class="mu">Ancora nessuna modifica fatta: dopo la prima sessione con un setup cambiato, qui vedi se ha tenuto o se sei tornato indietro.</p>')+'</div>'}
function gaDisegna(){const B=$("garageBox");if(!B)return;B.innerHTML=gaFovHtml()+gaGuidaHtml()+gaStoricoHtml();gaFovDisegna();GA.max=0;GA.min=1;GA.visto=false}
async function gaCarica(){try{GA.d=await api("/api/garage")}catch(e){GA.d=GA.d||{guida:[],storico:[]}}gaDisegna()}
function gaFrenoTick(){const v=$("gaFrenoV");if(!v||typeof ST==="undefined"||ST.freno==null)return;const f=+ST.freno;if(isNaN(f))return;
 GA.visto=true;GA.max=Math.max(GA.max,f);GA.min=Math.min(GA.min,f);v.textContent=Math.round(f*100)+"% (massimo "+Math.round(GA.max*100)+"%)";$("gaFrenoB").style.width=Math.round(f*100)+"%";
 if(GA.max>0.02&&f<0.05){const r=gaFreno(GA.max,GA.min);$("gaFrenoT").textContent=r.t;$("gaFrenoT").className=r.ok?"st ok":"st"}}
document.addEventListener("DOMContentLoaded",()=>{const B=$("garageBox");if(!B)return;
 B.addEventListener("input",e=>{if(e.target.closest("#gaDiag,#gaForm,#gaDist,#gaN"))gaFovDisegna()});
 B.addEventListener("click",e=>{const b=e.target.closest("[data-gap]");if(b){const P=(GA.d&&GA.d.guida)||[],a=b.dataset.gap;
  if(a==="ok"){const f=gaPref().g29||[],id=P[GA.passo]&&P[GA.passo].id;if(id&&!f.includes(id))f.push(id);gaSalva({g29:f});if(GA.passo<P.length-1)GA.passo++}else GA.passo=Math.max(0,GA.passo+(+a));gaDisegna();return}
  if(e.target.closest("#gaFrenoZ")){GA.max=0;GA.min=1;$("gaFrenoT").textContent="Premi a fondo il pedale e mollalo.";$("gaFrenoT").className="mu"}});
 setInterval(gaFrenoTick,200);
 document.querySelectorAll('[data-s="setup"]').forEach(x=>x.addEventListener("click",()=>{if(!GA.d)gaCarica()}));gaCarica()});
