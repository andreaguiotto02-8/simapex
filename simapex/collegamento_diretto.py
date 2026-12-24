# -*- coding: utf-8 -*-
"""e03: collegamento DIRETTO telefono <-> PC sul Wi-Fi di casa (WebRTC DataChannel, sempre cifrato DTLS).

Perche': l'app sul telefono e' su https (GitHub Pages) e non puo' chiamare http://IP:8766 (contenuto misto, rete locale bloccata).
Come: telefono e PC si «presentano» (offer/answer con tutti i candidati dentro, niente scambio a pezzi) passando da ntfy.sh;
i messaggi di presentazione sono compressi, CIFRATI e AUTENTICATI (AES-256-GCM) con una chiave ricavata dalla chiave di abbinamento
che esiste gia' («Comanda il PC»). Chi non ha la chiave non legge e non puo' agganciarsi. I dati in diretta poi viaggiano
direttamente fra i due apparecchi, senza passare da internet.

Regole del progetto:
- il modulo NON tocca il ciclo di lettura del gioco: `fornisci()` deve solo restituire l'ultimo stato gia' pronto;
- tutto il lavoro e' in thread a parte a priorita' bassa; con nessun telefono collegato resta solo l'ascolto leggero della «buca» ntfy
  (nessun import di aiortc, nessun ciclo asyncio); il ciclo WebRTC nasce al primo aggancio e muore quando se ne va l'ultimo telefono;
- senza aiortc (o cryptography) il modulo dice «non disponibile» e non fa nulla.
Qui non c'e' rete a meno che non si passino `apri`/`server`: i test usano un ntfy finto."""
import base64
import hashlib
import json
import os
import secrets
import sys
import threading
import time
import urllib.request
import zlib

from . import canale_gare

# ntfy.sh BLOCCA (403 «blocked») chi pubblica da una pagina web di un altro sito (provato 24/12 dal Lenovo con Chrome:
# POST, PUT e GET /publish, con Origin/Referer/Sec-Fetch): il telefono non puo' lasciarci messaggi. Altri server ntfy pubblici
# li accettano. Dato che i messaggi sono cifrati da un capo all'altro il server e' solo un portalettere: il PC ascolta
# tutti questi, il telefono prova in quest'ordine e il PC risponde sullo stesso server da cui e' arrivata la proposta.
SERVER_DEFAULT = ["https://ntfy.envs.net", "https://ntfy.adminforge.de"]
FINESTRA_ASCOLTO = "1m"      # all'accensione guardo solo le proposte dell'ultimo minuto
FRESCHEZZA_S = 20            # e rispondo solo a quelle piu' giovani di 20 secondi (il telefono aspetta 15 s) (ora di ntfy): le altre il telefono le ha gia' abbandonate
SCARTO_ORA_S = 300           # l'ora scritta dentro la proposta deve essere entro 5 minuti da quella del PC
MAX_BYTE_MSG = 3800          # ntfy accetta 4096 byte per messaggio
MAX_TELEFONI = 3
ATTESA_CANDIDATI_S = 3.0
PEZZO = 12000               # e04: i testi lunghi viaggiano a pezzi da 12000 caratteri
MAX_RICHIESTA = 60000        # e04: una richiesta del telefono non supera 60000 caratteri
SILENZIO_TELEFONO_S = 8.0    # un telefono che non risponde ai messaggi per tanto tempo e' considerato perso
_SID = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


# ---------------------------------------------------------------- cifratura (uguale a telefono/diretto.js)

def argomento_su(chiave):
    """Buca telefono -> PC (le proposte)."""
    return canale_gare.argomento(chiave, "rtc-su")


def argomento_giu(chiave):
    """Buca PC -> telefono (le risposte)."""
    return canale_gare.argomento(chiave, "rtc-giu")


def _chiave_aes(chiave):
    return hashlib.sha256(("simapex-rtc-key|" + chiave).encode("utf-8")).digest()


def _b64(b):
    return base64.b64encode(b).decode("ascii")


def sigilla(chiave, tipo, sid, sdp, ora=None):
    """Messaggio di presentazione pronto per ntfy (testo JSON). tipo: 'o' proposta, 'a' risposta."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    chiaro = zlib.compress(json.dumps({"sid": sid, "ts": int(ora if ora is not None else time.time()), "sdp": sdp},
                                      separators=(",", ":")).encode("utf-8"), 9)
    nonce = secrets.token_bytes(12)
    cifrato = AESGCM(_chiave_aes(chiave)).encrypt(nonce, chiaro, (tipo + "|" + sid).encode("utf-8"))
    msg = json.dumps({"v": 1, "t": tipo, "s": sid, "n": _b64(nonce), "c": _b64(cifrato)}, separators=(",", ":"))
    if len(msg.encode("utf-8")) > MAX_BYTE_MSG:
        raise ValueError("presentazione troppo lunga per ntfy")
    return msg


def apri_sigillo(chiave, tipo, testo, ora=None):
    """Legge un messaggio di presentazione. Restituisce (sid, sdp) oppure None se: formato sbagliato, chiave sbagliata,
    messaggio manomesso, tipo diverso, ora troppo lontana. Mai eccezioni."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        if not isinstance(testo, str) or len(testo.encode("utf-8")) > MAX_BYTE_MSG:
            return None
        m = json.loads(testo)
        if not isinstance(m, dict) or m.get("v") != 1 or m.get("t") != tipo:
            return None
        sid = m.get("s")
        if not isinstance(sid, str) or not (6 <= len(sid) <= 40) or any(c not in _SID for c in sid):
            return None
        chiaro = AESGCM(_chiave_aes(chiave)).decrypt(base64.b64decode(m["n"]), base64.b64decode(m["c"]),
                                                     (tipo + "|" + sid).encode("utf-8"))
        d = json.loads(zlib.decompress(chiaro, 15, 20000).decode("utf-8"))
        if d.get("sid") != sid or not isinstance(d.get("sdp"), str) or not isinstance(d.get("ts"), int):
            return None
        if abs((ora if ora is not None else time.time()) - d["ts"]) > SCARTO_ORA_S:
            return None
        return sid, d["sdp"]
    except Exception:
        return None


def _priorita_bassa():
    """Il thread corrente passa a priorita' leggermente bassa (Windows); altrove non fa nulla."""
    if sys.platform == "win32":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.SetThreadPriority(k.GetCurrentThread(), -1)   # THREAD_PRIORITY_BELOW_NORMAL
        except Exception:
            pass


def disponibile():
    """True se aiortc e cryptography si possono importare (senza importarli davvero)."""
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in ("aiortc", "cryptography"))


# ---------------------------------------------------------------- il collegamento

class CollegamentoDiretto:
    """Un ascoltatore leggero (thread) + un ciclo WebRTC che esiste solo con un telefono collegato.

    fornisci() -> dict con l'ultimo stato (deve essere istantaneo). intervallo = secondi fra un invio e l'altro.
    server = base di ntfy (per i test, un ntfy finto)."""

    def __init__(self, chiave, fornisci, server=None, intervallo=1.0, log=None, gestisci=None):
        self.chiave = chiave
        self.fornisci = fornisci
        self.gestisci = gestisci      # e04: richieste del telefono (dict m/u/b) -> dict (c=codice, t=testo); gira in un thread a parte
        self.server = [x.rstrip("/") for x in ([server] if isinstance(server, str) else (server or SERVER_DEFAULT))]
        self.intervallo = intervallo
        self._log = log or (lambda *a: None)
        self._ferma = threading.Event()
        self._ascolti = []
        self._lock = threading.Lock()
        self._loop = None
        self._thread_rtc = None
        self._pronto = threading.Event()
        self._spegni = False
        self._peers = {}          # sid -> dict(pc, canale, ultimo)
        self._visti = []          # sid gia' trattati
        self.statistiche = {"agganci": 0, "rifiutati": 0, "inviati": 0, "rtt_ms": [], "persi": 0}

    # ----- ascolto leggero della buca ntfy (nessun aiortc)
    def avvia(self):
        if not self.chiave or self._ascolti or not disponibile():
            return False
        self._ferma.clear()
        for i, srv in enumerate(self.server):
            t = threading.Thread(target=self._ciclo_ascolto, args=(srv,), name="sx-diretto-ascolto-%d" % i, daemon=True)
            t.start()
            self._ascolti.append(t)
        return True

    def ferma(self):
        self._ferma.set()
        loop = self._loop
        if loop is not None:
            try:
                loop.call_soon_threadsafe(lambda: self._chiudi_tutto_sync())
            except RuntimeError:
                pass
        t = self._thread_rtc
        if t is not None:
            t.join(5)
        self._ascolti = []

    def telefoni(self):
        with self._lock:
            return len([p for p in self._peers.values() if p.get("aperto")])

    def _ciclo_ascolto(self, srv):
        _priorita_bassa()
        attesa = 2
        while not self._ferma.is_set():
            try:
                canale_gare.ascolta_su(srv, argomento_su(self.chiave), lambda riga: self._riga(riga, srv), self._ferma.is_set, FINESTRA_ASCOLTO)
                attesa = 2
            except Exception as e:
                self._log("ascolto", repr(e)[:120])
            if self._ferma.wait(attesa):
                return
            attesa = min(attesa * 2, 30)

    def _riga(self, riga, srv):
        try:
            e = json.loads(riga)
        except Exception:
            return
        if not isinstance(e, dict) or e.get("event") != "message":
            return
        quando = e.get("time")
        if isinstance(quando, (int, float)) and time.time() - quando > FRESCHEZZA_S:
            return
        r = apri_sigillo(self.chiave, "o", e.get("message"))
        if r is None:
            self.statistiche["rifiutati"] += 1
            return
        sid, sdp = r
        with self._lock:
            if sid in self._visti or len(self._peers) >= MAX_TELEFONI:
                return
            self._visti.append(sid)
            self._visti = self._visti[-100:]
        loop = self._prenota(sid)
        if loop is None:
            return
        import asyncio
        asyncio.run_coroutine_threadsafe(self._rispondi(sid, sdp, srv), loop)

    # ----- ciclo WebRTC: nasce al primo telefono, muore all'ultimo
    def _prenota(self, sid):
        """Segna il telefono come presente (cosi' il ciclo non si spegne) e restituisce il ciclo, avviandolo se serve."""
        for _ in range(3):
            vecchio = None
            with self._lock:
                t = self._thread_rtc
                if self._spegni and t is not None and t.is_alive():
                    vecchio = t
                else:
                    if t is None or not t.is_alive():
                        self._spegni = False
                        self._pronto.clear()
                        self._thread_rtc = threading.Thread(target=self._corpo_rtc, name="sx-diretto-rtc", daemon=True)
                        self._thread_rtc.start()
                    self._peers[sid] = {"pc": None, "canale": None, "aperto": False, "ultimo": time.time(), "task": None}
            if vecchio is not None:
                vecchio.join(5)
                continue
            self._pronto.wait(10)
            return self._loop
        return None

    def _corpo_rtc(self):
        import asyncio
        _priorita_bassa()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.set_exception_handler(lambda l, c: self._log("asyncio", str(c.get("message"))[:120]))   # il rumore di aiortc alla chiusura non va in giro
        self._loop = loop
        self._pronto.set()
        try:
            loop.run_forever()
        finally:
            try:
                import asyncio
                resto = [t for t in asyncio.all_tasks(loop) if not t.done()]
                for t in resto:
                    t.cancel()
                if resto:
                    loop.run_until_complete(asyncio.gather(*resto, return_exceptions=True))
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:
                pass
            loop.close()
            with self._lock:
                if self._loop is loop:
                    self._loop = None
                self._thread_rtc = None
                self._spegni = False

    def _chiudi_tutto_sync(self):
        import asyncio
        asyncio.ensure_future(self._chiudi_tutto())

    async def _chiudi_tutto(self):
        for sid in list(self._peers):
            await self._chiudi(sid)
        self._loop.stop()

    async def _rispondi(self, sid, sdp_testo, srv):
        import asyncio
        from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration
        pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))     # stessa rete: nessun STUN/TURN
        with self._lock:
            peer = self._peers.get(sid)
        if peer is None:
            await pc.close()
            return
        peer["pc"] = pc

        @pc.on("datachannel")
        def _canale(ch):
            peer["canale"] = ch

            def _aperto():
                peer["aperto"] = True
                peer["ultimo"] = time.time()
                self.statistiche["agganci"] += 1
                peer["task"] = asyncio.ensure_future(self._invia(sid))

            if ch.readyState == "open":
                _aperto()
            else:
                ch.on("open", _aperto)

            @ch.on("message")
            def _msg(m):
                peer["ultimo"] = time.time()
                try:
                    d = json.loads(m)
                    if isinstance(d, dict) and "q" in d:          # e04: una richiesta del telefono (come una chiamata all'app sul PC)
                        asyncio.ensure_future(self._servi(peer, d))
                        return
                    if isinstance(d, dict) and isinstance(d.get("e"), (int, float)) and isinstance(d.get("t"), (int, float)):
                        rtt = time.time() * 1000 - d["t"]
                        if 0 <= rtt < 60000:
                            self.statistiche["rtt_ms"].append(round(rtt, 2))
                            del self.statistiche["rtt_ms"][:-5000]
                except Exception:
                    pass

        @pc.on("connectionstatechange")
        async def _cambio():
            if pc.connectionState in ("failed", "closed", "disconnected"):
                await self._chiudi(sid)

        try:
            await pc.setRemoteDescription(RTCSessionDescription(sdp=sdp_testo, type="offer"))
            await pc.setLocalDescription(await pc.createAnswer())     # aiortc raccoglie tutti i candidati prima di tornare
            msg = sigilla(self.chiave, "a", sid, pc.localDescription.sdp)
            ok = await asyncio.get_running_loop().run_in_executor(None, self._pubblica, srv, argomento_giu(self.chiave), msg)
            if not ok:
                self._log("risposta non consegnata a ntfy")
                await self._chiudi(sid)
                return
            # se il telefono non apre il canale entro 30 s lasciamo perdere
            asyncio.get_running_loop().call_later(30, lambda: asyncio.ensure_future(self._scaduto(sid)))
        except Exception as e:
            self._log("risposta", repr(e)[:160])
            await self._chiudi(sid)

    async def _servi(self, peer, d):
        """e04: esegue la richiesta in un thread a parte (mai nel ciclo di lettura del gioco) e risponde a pezzi."""
        import asyncio
        q = d.get("q")
        if not isinstance(q, (int, float)) or self.gestisci is None:
            return
        try:
            ris = await asyncio.get_running_loop().run_in_executor(None, self._esegui, d)
        except Exception as e:
            self._log("richiesta", repr(e)[:120])
            ris = {"c": 500, "t": "{}"}
        testo = ris.get("t") or ""
        pezzi = [testo[i:i + PEZZO] for i in range(0, len(testo), PEZZO)] or [""]
        ch = peer.get("canale")
        try:
            for i, z in enumerate(pezzi):
                if ch is None or ch.readyState != "open":
                    return
                ch.send(json.dumps({"r": q, "c": ris.get("c", 200), "i": i, "n": len(pezzi), "d": z}, separators=(",", ":")))
                if i % 8 == 7:
                    await asyncio.sleep(0.01)      # niente raffiche: il canale respira
            self.statistiche["richieste"] = self.statistiche.get("richieste", 0) + 1
        except Exception as e:
            self._log("risposta-richiesta", repr(e)[:120])

    def _esegui(self, d):
        _priorita_bassa()
        m, u, b = d.get("m"), d.get("u"), d.get("b")
        if m not in ("GET", "POST") or not isinstance(u, str) or not u.startswith("/api/") or len(u) > 400 or ".." in u:
            return {"c": 400, "t": "{}"}
        if b is not None and (not isinstance(b, str) or len(b) > MAX_RICHIESTA):
            return {"c": 413, "t": "{}"}
        return self.gestisci({"m": m, "u": u, "b": b})

    async def _scaduto(self, sid):
        p = self._peers.get(sid)
        if p is not None and not p["aperto"]:
            await self._chiudi(sid)

    async def _invia(self, sid):
        import asyncio
        n = 0
        peer = self._peers.get(sid)
        while peer is not None and self._peers.get(sid) is peer:
            ch = peer["canale"]
            if ch is None or ch.readyState != "open":
                break
            if time.time() - peer["ultimo"] > SILENZIO_TELEFONO_S:
                self.statistiche["persi"] += 1
                break
            n += 1
            try:
                stato = self.fornisci()
                ch.send(json.dumps({"n": n, "t": time.time() * 1000, "s": stato}, separators=(",", ":")))
                self.statistiche["inviati"] += 1
            except Exception as e:
                self._log("invio", repr(e)[:120])
                break
            await asyncio.sleep(self.intervallo)
        await self._chiudi(sid)

    async def _chiudi(self, sid):
        with self._lock:
            peer = self._peers.pop(sid, None)
        if peer is None:
            return
        peer["aperto"] = False
        try:
            if peer["pc"] is not None:
                await peer["pc"].close()
        except Exception:
            pass
        with self._lock:
            if self._peers or self._ferma.is_set():
                return
            self._spegni = True          # nessun telefono: il ciclo WebRTC si spegne (resta solo l'ascolto leggero)
            loop = self._loop
        if loop is not None:
            loop.call_soon(loop.stop)

    def _pubblica(self, srv, argomento, testo):
        req = urllib.request.Request("%s/%s" % (srv, argomento), data=testo.encode("utf-8"), method="POST",
                                     headers={"Content-Type": "text/plain; charset=utf-8", "User-Agent": "Simapex"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return 200 <= getattr(r, "status", 200) < 300
        except Exception:
            return False
