/* e03: collegamento DIRETTO telefono <-> PC sul Wi-Fi di casa (WebRTC DataChannel, cifrato DTLS).
   La «presentazione» (offer/answer con i candidati dentro) passa da ntfy.sh ed e' compressa, cifrata e autenticata
   (AES-256-GCM) con la chiave di abbinamento: chi non ha la chiave non legge e non si aggancia.
   Uguale a simapex/collegamento_diretto.py. e04: collegato all'app; oltre allo stato in diretta porta le chiamate
   dell'app al PC (chiama), cosi' l'app online funziona come quella servita dal PC.
   Uso: const c = SxDiretto.collega(chiave, {server, alStato, alCambio, inPausa}); c.chiama('GET','/api/m/ping').then(...); c.chiudi(); c.stats */
(function (G) {
  'use strict';
  var enc = new TextEncoder(), dec = new TextDecoder();
  function hex(buf) { return Array.prototype.map.call(new Uint8Array(buf), function (b) { return ('0' + b.toString(16)).slice(-2); }).join(''); }
  function b64(buf) { var s = '', a = new Uint8Array(buf); for (var i = 0; i < a.length; i++) s += String.fromCharCode(a[i]); return btoa(s); }
  function deb64(t) { var s = atob(t), a = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return a; }
  async function sha(testo) { return crypto.subtle.digest('SHA-256', enc.encode(testo)); }
  async function argomento(chiave, scopo) { return 'sx' + hex(await sha('simapex-' + scopo + '|' + chiave)).slice(0, 40); }
  async function chiaveAes(chiave) { return crypto.subtle.importKey('raw', await sha('simapex-rtc-key|' + chiave), 'AES-GCM', false, ['encrypt', 'decrypt']); }
  async function comprimi(bytes) { var s = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate')); return new Uint8Array(await new Response(s).arrayBuffer()); }
  async function decomprimi(bytes) { var s = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate')); return new Uint8Array(await new Response(s).arrayBuffer()); }
  function nuovoSid() { var a = new Uint8Array(9); crypto.getRandomValues(a); return b64(a).replace(/\+/g, '-').replace(/\//g, '_'); }

  async function sigilla(chiave, tipo, sid, sdp) {
    var chiaro = await comprimi(enc.encode(JSON.stringify({ sid: sid, ts: Math.floor(Date.now() / 1000), sdp: sdp })));
    var nonce = crypto.getRandomValues(new Uint8Array(12));
    var cifrato = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce, additionalData: enc.encode(tipo + '|' + sid) }, await chiaveAes(chiave), chiaro);
    var msg = JSON.stringify({ v: 1, t: tipo, s: sid, n: b64(nonce), c: b64(cifrato) });
    if (msg.length > 3800) throw new Error('presentazione troppo lunga');
    return msg;
  }
  async function apri(chiave, tipo, testo, sidAtteso) {
    try {
      var m = JSON.parse(testo);
      if (!m || m.v !== 1 || m.t !== tipo || m.s !== sidAtteso) return null;
      var chiaro = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: deb64(m.n), additionalData: enc.encode(tipo + '|' + m.s) }, await chiaveAes(chiave), deb64(m.c));
      var d = JSON.parse(dec.decode(await decomprimi(new Uint8Array(chiaro))));
      if (d.sid !== sidAtteso || typeof d.sdp !== 'string' || Math.abs(Date.now() / 1000 - d.ts) > 300) return null;
      return d.sdp;
    } catch (e) { return null; }
  }
  function dormi(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function raccogli(pc, ms) {
    return new Promise(function (ok) {
      if (pc.iceGatheringState === 'complete') return ok();
      var t = setTimeout(ok, ms);
      pc.addEventListener('icegatheringstatechange', function () { if (pc.iceGatheringState === 'complete') { clearTimeout(t); ok(); } });
    });
  }

  /* Un tentativo: proposta -> ntfy -> risposta -> canale aperto. Restituisce {pc, canale} o lancia. */
  async function tentativo(chiave, o) {
    var sid = nuovoSid(), su = await argomento(chiave, 'rtc-su'), giu = await argomento(chiave, 'rtc-giu');
    var pc = new RTCPeerConnection({ iceServers: [] });           // stessa rete: nessun STUN/TURN
    var canale = pc.createDataChannel('sx', { ordered: true });
    var chiusoDa = null;
    var ctl = new AbortController();
    try {
      await pc.setLocalDescription(await pc.createOffer());
      await raccogli(pc, 3000);
      var msg = await sigilla(chiave, 'o', sid, pc.localDescription.sdp);
      // ntfy.sh blocca chi pubblica da pagine di altri siti: provo i server in ordine, il primo che accetta
      var server = null;
      for (var k = 0; k < o.servers.length && !server; k++) {
        try { var r = await fetch(o.servers[k] + '/' + su, { method: 'POST', body: msg }); if (r.ok) server = o.servers[k]; } catch (_) {}
      }
      if (!server) throw new Error('nessun server ntfy raggiungibile');
      var risposta = new Promise(function (ok, ko) {
        fetch(server + '/' + giu + '/json?since=1m', { signal: ctl.signal }).then(async function (r) {
          var rd = r.body.getReader(), resto = '';
          for (;;) {
            var x = await rd.read(); if (x.done) break;
            resto += dec.decode(x.value, { stream: true });
            var righe = resto.split('\n'); resto = righe.pop();
            for (var i = 0; i < righe.length; i++) {
              if (!righe[i].trim()) continue;
              var e; try { e = JSON.parse(righe[i]); } catch (_) { continue; }
              if (e.event !== 'message') continue;
              var sdp = await apri(chiave, 'a', e.message, sid);
              if (sdp) return ok(sdp);
              o.rifiutati++;
            }
          }
          ko(new Error('flusso chiuso'));
        }).catch(function (er) { if (!ctl.signal.aborted) ko(er); });
      });
      var sdp = await Promise.race([risposta, dormi(o.attesaRisposta).then(function () { throw new Error('nessuna risposta'); })]);
      await pc.setRemoteDescription({ type: 'answer', sdp: sdp });
      await new Promise(function (ok, ko) {
        if (canale.readyState === 'open') return ok();
        canale.onopen = ok;
        setTimeout(function () { ko(new Error('canale non aperto')); }, o.attesaCanale);
      });
      ctl.abort();
      return { pc: pc, canale: canale };
    } catch (e) { ctl.abort(); try { pc.close(); } catch (_) {} throw e; }
  }

  function collega(chiave, opz) {
    var o = Object.assign({ servers: ['https://ntfy.envs.net', 'https://ntfy.adminforge.de'], attesaRisposta: 15000, attesaCanale: 15000, silenzio: 8000, alStato: null, alCambio: null, ritardoMax: 30000 }, opz || {});
    o.rifiutati = 0;
    var st = { stato: 'cerco', agganci: 0, tentativi: 0, errori: [], ricevuti: 0, ritardi: [], ultimo: 0, rifiutati: 0 };
    var chiuso = false, corrente = null, ritardo = 2000, nq = 0, attese = {};
    function fallisci(m) { var a = attese; attese = {}; Object.keys(a).forEach(function (k) { clearTimeout(a[k].t); a[k].ko(new Error(m)); }); }
    function cambia(s) { st.stato = s; if (o.alCambio) try { o.alCambio(s, st); } catch (_) {} }
    async function ciclo() {
      while (!chiuso) {
        if (o.inPausa && o.inPausa()) { cambia('pausa'); await dormi(3000); continue; }      // fuori casa o senza rete: niente tentativi
        cambia('cerco'); st.tentativi++;
        var c;
        try { c = await tentativo(chiave, o); }
        catch (e) {
          st.errori.push(String(e && e.message || e)); st.rifiutati = o.rifiutati;
          if (chiuso) return;
          cambia('attesa'); await dormi(ritardo); ritardo = Math.min(ritardo * 2, o.ritardoMax); continue;
        }
        if (chiuso) { try { c.pc.close(); } catch (_) {} return; }
        corrente = c; ritardo = 2000; st.agganci++; st.ultimo = Date.now();
        cambia('collegato');
        await new Promise(function (fine) {
          var ok = false;
          function esci() { if (ok) return; ok = true; clearInterval(guardia); fine(); }
          c.canale.onclose = esci;
          c.pc.onconnectionstatechange = function () { if (['failed', 'closed', 'disconnected'].indexOf(c.pc.connectionState) >= 0) esci(); };
          c.canale.onmessage = function (m) {
            var d; try { d = JSON.parse(m.data); } catch (_) { return; }
            st.ultimo = Date.now();
            if (d && d.r !== undefined) {                       // risposta a una chiamata (a pezzi)
              var a = attese[d.r]; if (!a) return;
              a.pezzi[d.i] = d.d; a.visti++; a.codice = d.c;
              if (a.visti >= d.n) { delete attese[d.r]; clearTimeout(a.t); a.ok({ stato: a.codice, testo: a.pezzi.join('') }); }
              return;
            }
            st.ricevuti++;
            var rit = Date.now() - d.t; st.ritardi.push(rit);
            try { c.canale.send(JSON.stringify({ e: d.n, t: d.t })); } catch (_) {}      // eco: il PC misura l'andata e ritorno
            if (o.alStato) try { o.alStato(d.s, rit, d.n); } catch (_) {}
          };
          var guardia = setInterval(function () { if (chiuso || Date.now() - st.ultimo > o.silenzio) esci(); }, 1000);
        });
        try { c.pc.close(); } catch (_) {}
        corrente = null; fallisci('collegamento chiuso');
        if (!chiuso) { cambia('attesa'); await dormi(1000); }
      }
    }
    ciclo();
    return {
      stats: st,
      aperto: function () { return !!corrente && corrente.canale.readyState === 'open'; },
      /* una chiamata all'app sul PC: risponde {stato, testo}; se il canale non c'e' fallisce subito */
      chiama: function (metodo, url, corpo, ms) {
        return new Promise(function (ok, ko) {
          if (!corrente || corrente.canale.readyState !== 'open') return ko(new Error('PC non raggiungibile'));
          var id = ++nq, msg = JSON.stringify({ q: id, m: metodo, u: url, b: corpo === undefined ? null : corpo });
          if (msg.length > 61000) return ko(new Error('richiesta troppo lunga'));
          attese[id] = { ok: ok, ko: ko, pezzi: [], visti: 0, t: setTimeout(function () { delete attese[id]; ko(new Error('PC non risponde')); }, ms || 20000) };
          try { corrente.canale.send(msg); } catch (e) { clearTimeout(attese[id].t); delete attese[id]; ko(e); }
        });
      },
      chiudi: function () { chiuso = true; fallisci('chiuso'); if (corrente) try { corrente.pc.close(); } catch (_) {} cambia('chiuso'); }
    };
  }
  G.SxDiretto = { collega: collega, _sigilla: sigilla, _apri: apri, _argomento: argomento };
})(typeof window !== 'undefined' ? window : globalThis);
