# -*- coding: utf-8 -*-
"""q23 (0.92.0): «Registra lezione». Registra la voce di Otto (microfono) e tutto quello che esce in cuffia (Discord col coach)
in UN SOLO file audio compresso, solo sul PC (cartella dati di Simapex, mai in git né online).

LINEA ROSSA: non rallentare il gioco. La registrazione gira in un PROCESSO A PARTE a priorità bassa (stesso programma lanciato con
«--lezione»), con un solo file mp3 mono a 16 kHz / 32 kbit/s (14 MB l'ora). Se Simapex si chiude o si blocca, il processo si ferma da solo
salvando quello che ha. Se una cuffia si scollega o cambia il dispositivo predefinito, il processo riapre il dispositivo da solo, senza fermarsi.
Dopo la lezione, a gioco chiuso: trascrizione con Gemini (gratis), riassunto breve e pagina «Lezioni col coach».

Parte A: registrazione (processo figlio). Parte B: gestione dal programma (avvio, stato, collegamento ai giri).
Parte C: dopo la lezione (trascrizione, riassunto)."""
import array
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import warnings

RATE = 16000
BITRATE = 32                  # kbit/s, mono: circa 4000 byte al secondo
MAX_ORE = 4                   # sicurezza: dopo 4 ore si ferma da solo
GUADAGNO_MIC = 1.5
CARTELLA = "lezioni"
BELOW_NORMAL = 0x4000
CREATE_NO_WINDOW = 0x08000000


# ------------------------------------------------------------------ Parte A: il processo che registra
def _audioop():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import audioop
    return audioop


def _priorita_bassa():
    """Il processo di registrazione cede sempre il passo al gioco."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), BELOW_NORMAL)
    except Exception:
        pass


def _vivo(pid):
    """True finché il programma che ci ha lanciati è in vita (senza mai toccarlo)."""
    if not pid:
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, int(pid))      # SYNCHRONIZE
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102     # WAIT_TIMEOUT = ancora vivo
        finally:
            k.CloseHandle(h)
    except Exception:
        return True


def _memoria_mb():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(c)
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        f = ctypes.windll.psapi.GetProcessMemoryInfo
        f.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        f(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return round(c.PeakWorkingSetSize / 1048576, 1)
    except Exception:
        return None


def a_mono(dati, canali):
    """Audio a 16 bit con N canali -> mono (media dei primi due canali)."""
    ao = _audioop()
    if canali == 1:
        return dati
    if canali == 2:
        return ao.tomono(dati, 2, 0.5, 0.5)
    a = array.array("h")
    a.frombytes(dati[:len(dati) - len(dati) % (2 * canali)])
    sx, dx = a[0::canali], a[1::canali]
    st = array.array("h", [0]) * (2 * len(sx))
    st[0::2], st[1::2] = sx, dx
    return ao.tomono(st.tobytes(), 2, 0.5, 0.5)


class Sorgente:
    """Un ingresso audio (microfono oppure uscita di Windows): tiene l'audio ricevuto, già a 16 kHz mono. Lo apre e lo chiude `Gestore`."""

    def __init__(self, tipo):
        self.tipo = tipo
        self.buf = bytearray()
        self.lock = threading.Lock()
        self.livello = 0          # volume massimo sentito (0-32767)
        self.nome = ""
        self.vivo = False
        self.interruzioni = 0
        self.ultimo_errore = ""
        self.st = None
        self.flusso = None
        self.riprova_dopo = 0.0

    def scegli(self, pa, p):
        if self.tipo == "uscita":
            return p.get_default_wasapi_loopback()
        h = p.get_host_api_info_by_type(pa.paWASAPI)
        return p.get_device_info_by_index(h["defaultInputDevice"])

    def preleva(self, byte):
        """Prende fino a «byte» di audio (il resto lo riempie di silenzio). Se è rimasto troppo indietro, scarta il vecchio."""
        with self.lock:
            n = min(len(self.buf), byte) // 2 * 2
            out = bytes(self.buf[:n])
            del self.buf[:n]
            if len(self.buf) > RATE * 4:               # più di 2 s di anticipo: i due orologi si sono sfasati
                del self.buf[:len(self.buf) - RATE // 2 * 2]
        return out + bytes(byte - n)

    def apri(self, pa, p):
        ao = _audioop()
        info = self.scegli(pa, p)
        canali, rate = max(1, int(info["maxInputChannels"])), int(info["defaultSampleRate"])
        self.st = None

        def cb(dati, frames, tempo, stato):
            try:
                mono = a_mono(dati, canali)
                out, self.st = ao.ratecv(mono, 2, 1, rate, RATE, self.st)
                liv = ao.rms(out, 2) if out else 0
                with self.lock:
                    self.buf += out
                    if len(self.buf) > RATE * 2 * 20:
                        del self.buf[:len(self.buf) - RATE * 2 * 5]
                    if liv > self.livello:
                        self.livello = liv
            except Exception:
                pass
            return (None, pa.paContinue)

        self.flusso = p.open(format=pa.paInt16, channels=canali, rate=rate, input=True, input_device_index=info["index"],
                             frames_per_buffer=rate // 10, stream_callback=cb)
        self.flusso.start_stream()
        self.nome, self.vivo, self.ultimo_errore = info["name"], True, ""

    def chiudi(self):
        self.vivo = False
        f, self.flusso = self.flusso, None
        try:
            if f is not None:
                f.stop_stream()
                f.close()
        except Exception:
            pass


class Gestore(threading.Thread):
    """UN solo filo apre, controlla e chiude tutti i flussi audio (PortAudio non regge due fili che lo fanno insieme).
    Se una cuffia si scollega o cambia il dispositivo predefinito riapre da solo, senza fermare la registrazione."""

    def __init__(self, sorgenti, stop):
        super().__init__(daemon=True, name="audio")
        self.sorgenti, self.stop = sorgenti, stop

    def run(self):
        import pyaudiowpatch as pa
        p = None
        controllo = time.monotonic()
        try:
            while not self.stop.is_set():
                try:
                    if p is None:
                        p = pa.PyAudio()
                    for s in self.sorgenti:
                        if s.flusso is not None and not s.flusso.is_active():
                            s.ultimo_errore = "il flusso si è fermato"
                            s.chiudi()
                            s.interruzioni += 1
                        if s.flusso is None and time.monotonic() >= s.riprova_dopo:
                            try:
                                s.apri(pa, p)
                            except Exception as e:
                                s.ultimo_errore = str(e)[:120]
                                s.chiudi()
                                s.riprova_dopo = time.monotonic() + 3
                    if time.monotonic() - controllo >= 10:      # ogni 10 s: un dispositivo predefinito è cambiato?
                        controllo = time.monotonic()
                        q = pa.PyAudio()
                        try:
                            cambiato = False
                            for s in self.sorgenti:
                                try:
                                    if s.flusso is not None and s.scegli(pa, q)["name"] != s.nome:
                                        cambiato = True
                                except Exception:
                                    cambiato = cambiato or s.flusso is not None
                        finally:
                            q.terminate()
                        if cambiato:
                            for s in self.sorgenti:
                                s.chiudi()
                                s.interruzioni += 1
                            p.terminate()
                            p = None
                except Exception as e:
                    for s in self.sorgenti:
                        s.ultimo_errore = str(e)[:120]
                        s.chiudi()
                    try:
                        if p is not None:
                            p.terminate()
                    except Exception:
                        pass
                    p = None
                    self.stop.wait(3)
                self.stop.wait(1.0)
        finally:
            for s in self.sorgenti:
                s.chiudi()
            try:
                if p is not None:
                    p.terminate()
            except Exception:
                pass


class _Scrittore:
    """Scrive l'audio compresso (mp3). Se manca il codificatore, ripiega su un file wav (più grande, ma si salva lo stesso)."""

    def __init__(self, base):
        self.enc = None
        try:
            import lameenc
            self.enc = lameenc.Encoder()
            self.enc.set_bit_rate(BITRATE)
            self.enc.set_in_sample_rate(RATE)
            self.enc.set_channels(1)
            self.enc.set_quality(7)
            self.percorso = base + ".mp3"
            self.f = open(self.percorso, "wb")
        except Exception:
            self.enc = None
            import wave
            self.percorso = base + ".wav"
            self.f = wave.open(self.percorso, "wb")
            self.f.setnchannels(1)
            self.f.setsampwidth(2)
            self.f.setframerate(RATE)

    def scrivi(self, pcm):
        if self.enc is not None:
            self.f.write(self.enc.encode(pcm))
            self.f.flush()
        else:
            self.f.writeframes(pcm)

    def chiudi(self):
        try:
            if self.enc is not None:
                self.f.write(self.enc.flush())
            self.f.close()
        except Exception:
            pass


def scrivi_json(percorso, d):
    tmp = percorso + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, percorso)


def figlio(args):
    """Processo di registrazione: args = [base_file_senza_estensione, file_meta, pid_del_programma]."""
    base, meta_p = args[0], args[1]
    pid = int(args[2]) if len(args) > 2 and str(args[2]).isdigit() else 0
    fermo = meta_p + ".stop"
    _priorita_bassa()
    ao = _audioop()
    try:
        with open(meta_p, "r", encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {}
    stop = threading.Event()
    mic, usc = Sorgente("mic"), Sorgente("uscita")
    gestore = Gestore([mic, usc], stop)
    w = None
    t0 = time.monotonic()
    cpu0 = time.process_time()
    scritti = 0
    ultimo_meta = 0.0
    avvisi = []

    def aggiorna(stato):
        durata = scritti / RATE
        wall = max(1.0, time.monotonic() - t0)
        meta.update({"stato": stato, "durata_s": round(durata, 1), "fine": round(time.time(), 1) if stato != "in corso" else None,
                     "file": os.path.basename(w.percorso) if w else None, "livello_mic": mic.livello, "livello_uscita": usc.livello,
                     "mic_attivo": mic.vivo, "uscita_attiva": usc.vivo, "dispositivo_mic": mic.nome, "dispositivo_uscita": usc.nome,
                     "interruzioni_mic": mic.interruzioni, "interruzioni_uscita": usc.interruzioni,
                     "errore_mic": mic.ultimo_errore, "errore_uscita": usc.ultimo_errore,
                     "cpu_s": round(time.process_time() - cpu0, 2), "cpu_percento_di_un_core": round((time.process_time() - cpu0) / wall * 100, 2),
                     "memoria_picco_mb": _memoria_mb(), "battito": round(time.time(), 1), "avvisi": avvisi[:5]})
        if w is not None and os.path.exists(w.percorso):
            meta["byte"] = os.path.getsize(w.percorso)
        try:
            scrivi_json(meta_p, meta)
        except OSError:
            pass

    try:
        w = _Scrittore(base)
        gestore.start()
        aggiorna("in corso")
        while True:
            fine = stop.wait(0.5)
            if os.path.exists(fermo) or not _vivo(pid) or scritti / RATE > MAX_ORE * 3600:
                stop.set()
                fine = True
            n = int((time.monotonic() - t0) * RATE) - scritti
            if n >= RATE // 4 or (fine and n > 0):
                byte = n * 2
                a, b = mic.preleva(byte), usc.preleva(byte)
                w.scrivi(ao.add(ao.mul(a, 2, GUADAGNO_MIC), b, 2))
                scritti += n
            if time.monotonic() - ultimo_meta >= 5 or fine:
                ultimo_meta = time.monotonic()
                if scritti / RATE > 90 and mic.livello < 30 and "mic" not in " ".join(avvisi):
                    avvisi.append("Il microfono non ha sentito niente nel primo minuto e mezzo.")
                aggiorna("in corso")
            if fine:
                break
    except Exception as e:
        avvisi.append("Errore: " + str(e)[:100])
    finally:
        stop.set()
        if w is not None:
            w.chiudi()
        aggiorna("finita")
        try:
            os.remove(fermo)
        except OSError:
            pass
    os._exit(0)          # i flussi audio con una cuffia appena scollegata a volte non si chiudono: il file è già al sicuro


# ------------------------------------------------------------------ Parte B: dal programma
def cartella(cart_dati):
    p = os.path.join(cart_dati, CARTELLA)
    os.makedirs(p, exist_ok=True)
    return p


def _comando(base, meta):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--lezione", base, meta, str(os.getpid())]
    return [sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "avvia.py"),
            "--lezione", base, meta, str(os.getpid())]


def disponibile():
    """True se la registrazione dell'uscita di Windows è installata (nel programma .exe lo è sempre)."""
    try:
        import pyaudiowpatch    # noqa: F401
        return True
    except Exception:
        return False


def leggi_meta(percorso):
    try:
        with open(percorso, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


class Registratore:
    """Avvia e ferma il processo di registrazione e ne dice lo stato. Non tocca mai il gioco."""

    def __init__(self, cart_dati, gioco=lambda: ""):
        self._cart = cart_dati          # un percorso oppure una funzione che lo dà
        self.gioco = gioco
        self.proc = None
        self.meta_p = None
        self.lock = threading.Lock()

    @property
    def cart(self):
        return self._cart() if callable(self._cart) else self._cart

    def attiva(self):
        return bool(self.proc is not None and self.proc.poll() is None)

    def avvia(self):
        with self.lock:
            if self.attiva():
                return self.stato()
            if not disponibile() and not getattr(sys, "frozen", False):
                return {"ok": False, "errore": "La registrazione dell'audio non è installata su questo PC."}
            ora = time.time()
            nome = "lezione_" + time.strftime("%Y-%m-%d_%H%M%S", time.localtime(ora))
            d = cartella(self.cart)
            self.meta_p = os.path.join(d, nome + ".json")
            scrivi_json(self.meta_p, {"nome": nome, "inizio": round(ora, 1), "inizio_txt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ora)),
                                      "gioco": self.gioco() or "", "stato": "in corso", "versione_formato": 1})
            flags = (CREATE_NO_WINDOW | BELOW_NORMAL) if os.name == "nt" else 0
            try:
                self.proc = subprocess.Popen(_comando(os.path.join(d, nome), self.meta_p), creationflags=flags, close_fds=True,
                                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as e:
                self.proc = None
                return {"ok": False, "errore": "Non riesco ad avviare la registrazione (%s)." % str(e)[:80]}
            return self.stato()

    def ferma(self, attesa=15):
        """Chiede di fermarsi e aspetta che il file sia chiuso. Se non risponde, lo lascia comunque com'è (il file è già valido)."""
        with self.lock:
            p, meta_p = self.proc, self.meta_p
            if p is None:
                return self.stato()
            try:
                open(meta_p + ".stop", "w").close()
            except OSError:
                pass
            t = time.time()
            while p.poll() is None and time.time() - t < attesa:
                time.sleep(0.2)
            if p.poll() is None:
                try:
                    p.kill()
                except OSError:
                    pass
            self.proc = None
            m = leggi_meta(meta_p) or {}
            if m.get("stato") != "finita":
                m.update(stato="finita", fine=round(time.time(), 1))
                m.setdefault("durata_s", round(m["fine"] - m.get("inizio", m["fine"]), 1))
                try:
                    scrivi_json(meta_p, m)
                except OSError:
                    pass
            return self.stato()

    def stato(self):
        m = leggi_meta(self.meta_p) if self.meta_p else None
        att = self.attiva()
        out = {"ok": True, "attiva": att, "disponibile": disponibile() or bool(getattr(sys, "frozen", False))}
        if m:
            durata = max(0, time.time() - m.get("inizio", time.time())) if att else m.get("durata_s") or 0
            out.update(nome=m.get("nome"), inizio=m.get("inizio"), secondi=round(durata), mic_attivo=m.get("mic_attivo"),
                       uscita_attiva=m.get("uscita_attiva"), avvisi=m.get("avvisi") or [], livello_mic=m.get("livello_mic"),
                       livello_uscita=m.get("livello_uscita"))
            if att and time.time() - m.get("inizio", 0) > 20 and m.get("battito") and time.time() - m["battito"] > 30:
                out["avvisi"] = out["avvisi"] + ["La registrazione non risponde da più di 30 secondi."]
            if att and m.get("mic_attivo") is False and time.time() - m.get("inizio", 0) > 10:
                out["avvisi"] = out["avvisi"] + ["Non trovo il microfono: sto riprovando."]
        return out


# ------------------------------------------------------------------ collegamento ai giri
def collega(giri, inizio, fine):
    """Trova la sessione di guida (stessi orari) e per ogni giro dà inizio e fine: [{id, auto, pista, giri:[{giro, da, a, tempo_ms}]}]."""
    from . import report
    best, miglior = None, 0
    for s in report.tutte_le_sessioni(giri):
        try:
            primo = s[0]
            da = (primo.get("ts") or 0) - (primo.get("tempo_ms") or 0) / 1000.0
            a = s[-1].get("ts") or 0
        except (TypeError, IndexError):
            continue
        if not a:
            continue
        sovrapposto = min(fine, a + 120) - max(inizio, da - 120)
        if sovrapposto > miglior:
            best, miglior = (s, da, a), sovrapposto
    if not best:
        return None
    s, da, a = best
    elenco = []
    for g in s:
        fine_g = g.get("ts") or 0
        elenco.append({"giro": g.get("giro"), "da": fine_g - (g.get("tempo_ms") or 0) / 1000.0, "a": fine_g, "tempo_ms": g.get("tempo_ms")})
    return {"id": s[0].get("ts") or 0, "auto": s[0].get("auto"), "pista": s[0].get("pista"), "da": da, "a": a, "giri": elenco}


def giro_a(sessione, epoch):
    """Numero del giro in corso a quell'ora (None se fuori dalla sessione)."""
    if not sessione:
        return None
    for g in sessione["giri"]:
        if g["da"] - 1 <= epoch <= g["a"] + 1:
            return g.get("giro")
    return None


# ------------------------------------------------------------------ Parte C: dopo la lezione
MODELLI = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest"]
PAUSA = 4
PEZZO_S = 12 * 60          # la trascrizione si fa a pezzi da 12 minuti


def _gemini(chiave, sistema, parti, tempo=180, max_tentativi=2):
    corpo = json.dumps({"systemInstruction": {"parts": [{"text": sistema}]}, "contents": [{"role": "user", "parts": parti}],
                        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}).encode("utf-8")
    base = os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com")
    ultimo = None
    for giro in range(max_tentativi):
        for modello in MODELLI:
            try:
                req = urllib.request.Request("%s/v1beta/models/%s:generateContent" % (base, modello), data=corpo,
                                             headers={"x-goog-api-key": chiave, "content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=tempo) as r:
                    d = json.loads(r.read().decode("utf-8"))
                return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))
            except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as e:
                ultimo = e
        if giro < max_tentativi - 1:
            time.sleep(8 + 8 * giro)
    raise RuntimeError("Gemini non risponde (%s)" % str(ultimo)[:80])


def _json(testo):
    try:
        return json.loads(testo[min(i for i in (testo.find("["), testo.find("{")) if i >= 0):max(testo.rfind("]"), testo.rfind("}")) + 1])
    except (ValueError, TypeError):
        raise ValueError("risposta non leggibile")


ISTR_TRASCRIVI = """Trascrivi in italiano questa registrazione di una lezione di guida al simulatore: parlano Otto (il pilota, con il microfono) e un coach
(voce al telefono/Discord). Si sente anche il rumore del gioco: ignoralo. Scrivi ogni frase con l'istante in cui inizia, contato in secondi
dall'inizio di QUESTO audio. Distingui chi parla: «Otto» (il pilota) oppure «Coach» (l'altra persona); se non sei sicuro, scrivi «Coach» per
chi dà consigli e «Otto» per chi risponde o guida. Non inventare parole: se non si capisce scrivi «(non si capisce)».
Rispondi SOLO con un JSON: [{"t": secondi (numero), "chi": "Otto" o "Coach", "testo": "frase"}]. Se c'è solo silenzio o rumore rispondi []."""

ISTR_RIASSUNTO = """Sei l'analista di una squadra di corse. Ti do la trascrizione di una lezione di guida al simulatore tra Otto (pilota) e un coach vero,
con accanto il giro in cui si trovava Otto quando la frase è stata detta (se c'è). Scrivi un riassunto BREVE in italiano semplice, senza inventare niente
che non sia stato detto. Rispondi SOLO con un JSON:
{"sintesi": "2-3 frasi su com'è andata la lezione",
 "consigli": [{"testo": "consiglio del coach, breve", "giro": numero o null, "curva": "curva o zona se detta, altrimenti vuoto"}],
 "errori_ricorrenti": ["errori che il coach ha ripetuto a Otto, brevi"],
 "esercizi": ["esercizi o cose da provare proposti dal coach, brevi"],
 "come_il_coach": [{"idea": "cosa Simapex o l'ingegnere dovrebbero fare come il coach (frase breve, concreta)", "perche": "cosa ha fatto il coach che lo mostra"}]}
Al massimo 10 consigli, 6 errori, 6 esercizi, 6 idee. Se la lezione è quasi vuota, dillo nella sintesi e lascia gli elenchi vuoti."""


def pezzi(percorso, durata_s):
    """Divide il file in pezzi da PEZZO_S secondi (taglio sui byte: l'mp3 a bit costante si rilegge benissimo). [(inizio_s, byte)]"""
    dim = os.path.getsize(percorso)
    if percorso.endswith(".wav") or not durata_s or dim < 1000:
        return [(0.0, open(percorso, "rb").read())] if dim < 12 * 1024 * 1024 else []
    bps = dim / float(durata_s)
    passo = int(bps * PEZZO_S)
    out = []
    with open(percorso, "rb") as f:
        i = 0
        while True:
            dati = f.read(passo)
            if not dati:
                break
            out.append((i * PEZZO_S, dati))
            i += 1
    return out


def trascrivi(chiave, percorso, durata_s, avanza=lambda *_: None):
    """Trascrizione completa: [{t, chi, testo}] con t in secondi dall'inizio. Alza un errore se un pezzo non riesce."""
    mime = "audio/wav" if percorso.endswith(".wav") else "audio/mp3"
    righe = []
    elenco = pezzi(percorso, durata_s)
    if not elenco:
        raise RuntimeError("registrazione troppo lunga per il formato di riserva")
    for n, (da, dati) in enumerate(elenco):
        avanza(n, len(elenco))
        testo = _gemini(chiave, ISTR_TRASCRIVI, [{"inlineData": {"mimeType": mime, "data": base64.b64encode(dati).decode("ascii")}}])
        for r in _json(testo) if testo.strip() else []:
            if isinstance(r, dict) and str(r.get("testo", "")).strip():
                try:
                    t = float(r.get("t", 0))
                except (TypeError, ValueError):
                    t = 0.0
                righe.append({"t": round(da + t, 1), "chi": "Otto" if str(r.get("chi", "")).lower().startswith("o") else "Coach",
                              "testo": " ".join(str(r["testo"]).split())[:400]})
        time.sleep(PAUSA)          # il servizio gratuito ha un limite di richieste al minuto
    righe.sort(key=lambda r: r["t"])
    return righe


def ora_txt(secondi):
    secondi = int(max(0, secondi))
    return "%d:%02d" % (secondi // 60, secondi % 60)


def testo_con_giri(righe, inizio, sessione):
    out = []
    for r in righe:
        g = giro_a(sessione, inizio + r["t"])
        out.append("[%s%s] %s: %s" % (ora_txt(r["t"]), " · giro %s" % g if g else "", r["chi"], r["testo"]))
    return "\n".join(out)


def riassumi(chiave, righe, inizio, sessione):
    if not righe:
        return {"sintesi": "Nella registrazione non si sente nessuna conversazione.", "consigli": [], "errori_ricorrenti": [], "esercizi": [], "come_il_coach": []}
    cont = ""
    if sessione:
        cont = "Sessione di guida: %s a %s, giri %s.\n\n" % (sessione.get("auto"), sessione.get("pista"), len(sessione["giri"]))
    d = _json(_gemini(chiave, ISTR_RIASSUNTO, [{"text": cont + testo_con_giri(righe, inizio, sessione)[:150000]}]))
    if not isinstance(d, dict):
        raise ValueError("riassunto incompleto")
    breve = lambda v, n: " ".join(str(v or "").split())[:n]
    lista = lambda k, n: [breve(x, 200) for x in (d.get(k) or []) if str(x).strip()][:n]
    consigli = []
    for c in (d.get("consigli") or [])[:10]:
        if isinstance(c, dict) and str(c.get("testo", "")).strip():
            consigli.append({"testo": breve(c["testo"], 220), "giro": c.get("giro") if isinstance(c.get("giro"), int) else None, "curva": breve(c.get("curva"), 40)})
    idee = []
    for c in (d.get("come_il_coach") or [])[:6]:
        if isinstance(c, dict) and str(c.get("idea", "")).strip():
            idee.append({"idea": breve(c["idea"], 200), "perche": breve(c.get("perche"), 200)})
    return {"sintesi": breve(d.get("sintesi"), 500), "consigli": consigli, "errori_ricorrenti": lista("errori_ricorrenti", 6),
            "esercizi": lista("esercizi", 6), "come_il_coach": idee}


def elenco(cart_dati):
    """Le lezioni sul PC, dalla più recente: meta + se c'è la trascrizione e il riassunto."""
    d = cartella(cart_dati)
    out = []
    for f in sorted(os.listdir(d), reverse=True):
        if f.startswith("lezione_") and f.endswith(".json") and ".riassunto" not in f and ".trascrizione" not in f:
            m = leggi_meta(os.path.join(d, f))
            if not m:
                continue
            base = os.path.join(d, f[:-5])
            m["trascritta"] = os.path.exists(base + ".trascrizione.json")
            m["audio"] = next((x for x in (f[:-5] + ".mp3", f[:-5] + ".wav") if os.path.exists(os.path.join(d, x))), None)
            riass = leggi_meta(base + ".riassunto.json")
            if riass:
                m["riassunto"] = riass
            out.append(m)
    return out


def da_elaborare(cart_dati):
    """La prima lezione finita con audio ma senza riassunto (e non troppo breve)."""
    for m in reversed(elenco(cart_dati)):
        if m.get("stato") == "finita" and m.get("audio") and not m.get("riassunto") and (m.get("durata_s") or 0) >= 30 and not m.get("saltata"):
            return m
    return None


def elabora(cart_dati, m, chiave, giri, avanza=lambda *_: None):
    """Trascrizione + riassunto di una lezione. Scrive i file accanto all'audio (sul PC) e restituisce il riassunto pubblico."""
    d = cartella(cart_dati)
    base = os.path.join(d, m["nome"])
    inizio = float(m["inizio"])
    fine = float(m.get("fine") or inizio + (m.get("durata_s") or 0))
    sessione = collega(giri, inizio, fine) if giri else None
    tr = leggi_meta(base + ".trascrizione.json")
    if tr and isinstance(tr.get("righe"), list):
        righe = tr["righe"]
    else:
        righe = trascrivi(chiave, os.path.join(d, m["audio"]), m.get("durata_s") or 0, avanza)
        scrivi_json(base + ".trascrizione.json", {"nome": m["nome"], "inizio": inizio, "righe": righe})
        with open(base + ".trascrizione.txt", "w", encoding="utf-8") as f:
            f.write(testo_con_giri(righe, inizio, sessione) + "\n")
    r = riassumi(chiave, righe, inizio, sessione)
    pub = {"nome": m["nome"], "inizio": inizio, "inizio_txt": m.get("inizio_txt"), "durata_s": m.get("durata_s"), "gioco": m.get("gioco") or "",
           "sessione": {k: sessione[k] for k in ("id", "auto", "pista")} if sessione else None, "giri_sessione": len(sessione["giri"]) if sessione else 0,
           "frasi": len(righe), "carico": {"cpu_percento_di_un_core": m.get("cpu_percento_di_un_core"), "memoria_picco_mb": m.get("memoria_picco_mb")}}
    pub.update(r)
    scrivi_json(base + ".riassunto.json", pub)
    return pub


def righe_con_giri(cart_dati, nome, giri):
    """La trascrizione di una lezione con il giro di ciascuna frase (per la pagina sul PC)."""
    if not re.match(r"^lezione_[0-9_-]+$", nome or ""):
        return None
    base = os.path.join(cartella(cart_dati), nome)
    tr = leggi_meta(base + ".trascrizione.json")
    if not tr:
        return None
    m = leggi_meta(base + ".json") or {}
    fine = float(m.get("fine") or tr["inizio"])
    sessione = collega(giri, float(tr["inizio"]), fine) if giri else None
    return [dict(r, ora=ora_txt(r["t"]), giro=giro_a(sessione, float(tr["inizio"]) + r["t"])) for r in tr["righe"]]


def cancella_audio(cart_dati, nome):
    """Cancella SOLO l'audio (e solo se Otto lo chiede). Trascrizione e riassunto restano."""
    if not re.match(r"^lezione_[0-9_-]+$", nome or ""):
        return False
    d = cartella(cart_dati)
    ok = False
    for ext in (".mp3", ".wav"):
        try:
            os.remove(os.path.join(d, nome + ext))
            ok = True
        except OSError:
            pass
    return ok


def pubblico_per_telefono(cart_dati):
    """Solo i riassunti (mai audio né trascrizioni): è quello che va nei dati privati e si legge sul telefono."""
    out = []
    for m in elenco(cart_dati):
        r = m.get("riassunto")
        if r:
            out.append(r)
    return {"aggiornato": time.strftime("%Y-%m-%d %H:%M:%S"), "lezioni": out[:30]}
