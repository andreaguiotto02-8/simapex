# -*- coding: utf-8 -*-
"""k09 (29/12/2026): la voce «Orus» di Gemini per l'ingegnere di pista, SENZA ritardi in pista.

Regole:
  - Mai nel ciclo di lettura del gioco: tutto qui gira in thread a parte (o nel thread della richiesta voce), con tempo massimo.
  - Archivio locale: ogni frase fatta con Orus resta in un file sul PC (nome = testo normalizzato); la volta dopo si suona da li', senza internet.
  - In pista: in archivio -> Orus. Non in archivio -> Orus parte in parallelo e la voce di Windows e' gia' in preparazione;
    se Orus non e' arrivato quando Windows e' pronta, parla Windows SUBITO (Orus continua e si salva per la prossima volta).
    Cosi' la radio non parla mai piu' tardi di prima.
  - Alla rete vanno SOLO frasi dell'ingegnere (mai parole di Otto, nomi, indirizzi, numeri lunghi): vedi inviabile().
  - Limite gratuito (429): ci si ferma fino al giorno dopo.
"""
import base64
import hashlib
import http.client
import io
import json
import os
import re
import struct
import threading
import time
import unicodedata
import wave
from urllib.parse import urlsplit

MODELLO = "gemini-2.5-flash-preview-tts"
VOCE = "Orus"
ATTESA_ORUS = 0.8          # secondi: quanto si aspetta Orus quando Windows non puo' parlare subito
TEMPO_RETE = 15            # secondi: tempo massimo di una richiesta a Google (in sottofondo; la radio non aspetta)
PAUSA_PRECARICA = 21.0     # secondi tra due frasi preparate in anticipo (il livello gratuito e' molto stretto)
MAX_CARATTERI = 200
HZ_PREDEFINITO = 24000
MOTORI = ("orus", "windows")


def normalizza(testo):
    """Testo come chiave dell'archivio: minuscolo, spazi singoli."""
    return " ".join(str(testo or "").lower().split())


def nome_file(testo):
    n = normalizza(testo)
    liscio = unicodedata.normalize("NFD", n)
    liscio = "".join(c for c in liscio if unicodedata.category(c) != "Mn")
    liscio = re.sub(r"[^a-z0-9]+", "-", liscio).strip("-")[:70]
    return "%s-%s.wav" % (liscio or "frase", hashlib.sha1(n.encode("utf-8")).hexdigest()[:8])


_NOMI_PRIVATI = re.compile(r"\b(otto|andrea|guiotto)\b", re.I)


def inviabile(testo):
    """True se la frase puo' andare a Google: breve, senza indirizzi, nomi di persona o numeri lunghi."""
    t = str(testo or "").strip()
    if not t or len(t) > MAX_CARATTERI:
        return False
    if "@" in t or "http" in t.lower() or "www." in t.lower() or "\\" in t or "/" in t:
        return False
    if re.search(r"\d{5,}", t.replace(" ", "")) or _NOMI_PRIVATI.search(t):
        return False
    return True


def pcm_a_wav(pcm, hz=HZ_PREDEFINITO):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(hz))
        w.writeframes(pcm)
    return b.getvalue()


class Limite(Exception):
    """Il livello gratuito risponde «troppe richieste»."""


def chiedi_a_gemini(chiave, testo, tempo=TEMPO_RETE):
    """Una richiesta di voce a Gemini. Ritorna WAV (bytes). Limite se 429; altre eccezioni se rete o risposta strane."""
    u = urlsplit(os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com"))
    cl = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    c = cl(u.netloc, timeout=tempo)
    corpo = {"contents": [{"parts": [{"text": testo}]}],
             "generationConfig": {"responseModalities": ["AUDIO"],
                                  "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOCE}}}}}
    try:
        c.request("POST", "/v1beta/models/%s:generateContent" % MODELLO, json.dumps(corpo).encode("utf-8"),
                  {"x-goog-api-key": chiave, "Content-Type": "application/json"})
        r = c.getresponse()
        dati = r.read()
        if r.status == 429:
            raise Limite()
        if r.status != 200:
            raise OSError("voce: risposta %d" % r.status)
        parte = json.loads(dati.decode("utf-8"))["candidates"][0]["content"]["parts"][0]["inlineData"]
        pcm = base64.b64decode(parte["data"])
        m = re.search(r"rate=(\d+)", parte.get("mimeType", ""))
        if not pcm:
            raise OSError("voce: audio vuoto")
        return pcm_a_wav(pcm, int(m.group(1)) if m else HZ_PREDEFINITO)
    finally:
        c.close()


class Archivio:
    """Frasi gia' fatte con Orus: un file WAV ciascuna."""

    def __init__(self, cartella):
        self.cartella = cartella

    def _p(self, testo):
        return os.path.join(self.cartella, nome_file(testo))

    def prendi(self, testo):
        try:
            with open(self._p(testo), "rb") as f:
                b = f.read()
            return b if b[:4] == b"RIFF" else None
        except OSError:
            return None

    def ce(self, testo):
        return os.path.exists(self._p(testo))

    def metti(self, testo, wav):
        try:
            os.makedirs(self.cartella, exist_ok=True)
            p = self._p(testo)
            with open(p + ".tmp", "wb") as f:
                f.write(wav)
            os.replace(p + ".tmp", p)
            return True
        except OSError:
            return False

    def quante(self):
        try:
            return sum(1 for n in os.listdir(self.cartella) if n.endswith(".wav"))
        except OSError:
            return 0


class Orus:
    """chiave(): chiave Gemini o ''; motore(): 'orus' o 'windows'; chiama(chiave, testo, tempo) -> WAV (sostituibile nelle prove)."""

    def __init__(self, cartella, chiave, motore=lambda: "orus", log=lambda m: None, chiama=chiedi_a_gemini, oggi=lambda: time.strftime("%Y-%m-%d")):
        self.archivio = Archivio(os.path.join(cartella, "orus"))
        self._file_limite = os.path.join(cartella, "orus", "limite.txt")
        self.chiave = chiave
        self.motore = motore
        self.log = log
        self.chiama = chiama
        self.oggi = oggi
        self.rete_s = []                # secondi di ogni risposta da internet
        self.archivio_s = []            # secondi di ogni lettura dall'archivio
        self.limiti = 0
        self._in_corso = {}             # testo normalizzato -> evento (una sola richiesta per frase)
        self._lock = threading.Lock()
        self._max_vive = threading.Semaphore(2)
        self.precarica_attiva = False

    # ---- stato ----
    def attiva(self):
        return self.motore() == "orus" and bool(self.chiave())

    def bloccata_oggi(self):
        try:
            with open(self._file_limite, "r", encoding="utf-8") as f:
                return f.read().strip() == self.oggi()
        except OSError:
            return False

    def _blocca(self):
        self.limiti += 1
        try:
            os.makedirs(os.path.dirname(self._file_limite), exist_ok=True)
            with open(self._file_limite, "w", encoding="utf-8") as f:
                f.write(self.oggi())
        except OSError:
            pass
        self.log("voce Orus: limite gratuito raggiunto, riprovo domani")

    def misure(self):
        def m(v):
            return {"n": len(v), "medio_s": round(sum(v) / len(v), 3) if v else None, "max_s": round(max(v), 3) if v else None}
        return {"rete": m(self.rete_s), "archivio": m(self.archivio_s), "in_archivio": self.archivio.quante(), "limiti": self.limiti}

    # ---- una frase da internet, salvata in archivio ----
    def _genera(self, testo):
        """Ritorna WAV o None. Mai eccezioni."""
        if not inviabile(testo) or self.bloccata_oggi():
            return None
        k = self.chiave()
        if not k:
            return None
        t0 = time.time()
        try:
            wav = self.chiama(k, testo, TEMPO_RETE)
        except Limite:
            self._blocca()
            return None
        except Exception as e:
            self.log("voce Orus: non riuscita (%s)" % type(e).__name__)
            return None
        self.rete_s.append(time.time() - t0)
        self.log("voce Orus: da internet in %.2f s" % self.rete_s[-1])
        self.archivio.metti(testo, wav)
        return wav

    def _avvia(self, testo):
        """Avvia (se non c'e' gia') la richiesta in un thread; ritorna (evento, risultato[0])."""
        n = normalizza(testo)
        with self._lock:
            if n in self._in_corso:
                return self._in_corso[n]
            ev, ris = threading.Event(), [None]
            self._in_corso[n] = (ev, ris)

        def lavoro():
            try:
                if self._max_vive.acquire(blocking=False):
                    try:
                        ris[0] = self._genera(testo)
                    finally:
                        self._max_vive.release()
            finally:
                ev.set()
                with self._lock:
                    self._in_corso.pop(n, None)
        threading.Thread(target=lavoro, daemon=True).start()
        return ev, ris

    # ---- in pista ----
    def voce(self, testo, windows):
        """WAV da suonare. `windows(testo)` e' la voce di Windows (puo' dare None). Non aspetta mai piu' di Windows."""
        if not self.attiva():
            return windows(testo)
        t0 = time.time()
        b = self.archivio.prendi(testo)
        if b:
            self.archivio_s.append(time.time() - t0)
            return b
        if not inviabile(testo) or self.bloccata_oggi():
            return windows(testo)
        ev, ris = self._avvia(testo)          # parte subito, in parallelo
        w = windows(testo)                    # Windows e' gia' una voce pronta: si prepara mentre Orus viaggia
        if w is None:
            ev.wait(ATTESA_ORUS)              # niente Windows (altro sistema): Orus ha al massimo 0,8 s
        if ev.is_set() and ris[0]:
            return ris[0]
        return w

    # ---- frasi fisse in anticipo ----
    def precarica(self, frasi, pausa=PAUSA_PRECARICA, fermo=None):
        """Una frase alla volta, con calma. Si ferma al limite gratuito; ritorna quante ne ha fatte."""
        fatte = 0
        for f in frasi:
            if fermo is not None and fermo():
                break
            if not self.attiva() or self.bloccata_oggi():
                break
            if self.archivio.ce(f) or not inviabile(f):
                continue
            if self._genera(f):
                fatte += 1
            if self.bloccata_oggi():
                break
            time.sleep(pausa)
        return fatte

    def avvia_precarica(self, frasi, pausa=PAUSA_PRECARICA, controllo=1800):
        """Thread a parte: dopo un po' dall'avvio prepara le frasi mancanti; se il limite lo ferma, riprova il giorno dopo."""
        if self.precarica_attiva:
            return
        self.precarica_attiva = True

        def giro():
            time.sleep(30)
            while True:
                try:
                    if self.attiva() and not self.bloccata_oggi() and any(not self.archivio.ce(f) and inviabile(f) for f in frasi):
                        self.precarica(frasi, pausa)
                except Exception as e:
                    self.log("voce Orus: preparazione fermata (%s)" % type(e).__name__)
                time.sleep(controllo)
        threading.Thread(target=giro, daemon=True).start()


def frasi_fisse():
    """Le frasi che la radio 1.5.x dice con parole sempre uguali (avvisi spontanei e risposte senza IA), in ordine di importanza."""
    from . import radio, radio_ai, risposte_radio as rr, regia_radio, appunti
    f = []
    f += ["Benzina per un giro: box adesso.", "Benzina per 2 giri: box adesso."]
    f += ["Benzina per %d giri." % n for n in range(2, 41)]
    f += ["Benzina non basta: mancano %d giri." % n for n in range(1, 11)]
    f += ["Bandiera gialla: rallenta.", "Bandiera blu: lascia passare.", "Safety car virtuale.", "Safety car in pista.",
          "Hai una penalità.", "Penalità per track limits.", "Track limits: un altro e prendi la penalità.", "Track limits: attenzione, avviso 1.",
          "Track limits: attenzione, avviso 3.", "Track limits: attenzione, avviso 4.",
          "Mancano 5 minuti.", "Mancano 2 minuti.", "Ultimo giro.", "Finestra box aperta: rientra questo giro."]
    f += [radio_ai.NON_HO_IL_DATO, radio_ai.NON_SENTITO, radio_ai.ANCORA_NON_SENTITO, radio_ai.ANCORA_RICEVUTO]
    f += [rr.NON_DATO, rr.NON_MISURATO, rr.NON_COLLEGATO, rr.RIPETI_NON_SENTITO, rr.SENZA_RETE]
    f += list(regia_radio.PAROLE_LIVELLO.values()) + list(rr.RISPOSTA_VOCE.values())
    f += [appunti.CONFERMA_VOCE] + ["Segnato, curva %d." % n for n in range(1, 31)]
    f += [fr for _, fr in radio.GUASTI.values()]
    visti, out = set(), []
    for x in f:
        k = normalizza(x)
        if k not in visti:
            visti.add(k)
            out.append(x)
    return out
