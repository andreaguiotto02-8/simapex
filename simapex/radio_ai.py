# -*- coding: utf-8 -*-
"""Ingegnere di pista alla radio: l'audio del pilota va direttamente a Gemini (che trascrive e risponde in una sola
richiesta) e la risposta torna a pezzi, così la voce parte alla prima frase. Niente gira finché non si preme il tasto."""
import base64
import http.client
import json
import os
import re
import threading
import time
from urllib.parse import urlsplit

# in ordine: il più veloce che capisce bene (misure del 05/12/2026), poi i ripieghi se Google è occupato
MODELLI = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"]
TEMPO_MAX = 8          # secondi senza dati: oltre si prova il modello dopo
TEMPO_TOTALE = 12      # oltre questo non si insiste: una risposta radio in ritardo non serve
MEMORIA_TURNI = 8
REGISTRO_MAX = 300

SISTEMA = """Sei l'ingegnere di pista di Otto, pilota italiano di simulatori. Parlate alla radio come in un team vero (GT3, WEC, F1).
Ricevi l'audio di Otto (italiano, spesso con rumore del motore e parole del paddock) e i dati veri della sessione.
Parole che usa: sottosterzo, sovrasterzo, trazione, pattina, scivola, bloccaggio, anteriore, posteriore, inserimento, centro curva, uscita, staccata,
freni, ripartizione, barre antirollio, molle, ammortizzatori, altezze, camber, convergenza, pressioni, ala, differenziale, precarico, ABS, TC,
mappa motore, ala posteriore, ala anteriore, gomme, mescola, temperature, carburante, benzina, energia, ibrido, box, pit, stint, passo, giro, delta, distacco, setup.

Come rispondi:
- Italiano parlato, semplice, da radio: al massimo 2 frasi brevi (in tutto circa 25 parole). La prima frase è corta (massimo 8 parole).
- Concreto: cosa cambiare e di quanto (in click o scatti), oppure cosa fare in quella curva o fase. Mai frasi generiche, mai incoraggiamenti vuoti.
- Una modifica di setup alla volta, da provare, poi chiedi come va. Non riproporre una modifica già detta se non è per chiederne l'esito.
- Se manca un'informazione indispensabile, fai UNA domanda breve (es. «In ingresso o in uscita?»). Se puoi già consigliare, consiglia.
- Non ripetere quello che Otto ha appena detto o sa già. Niente «certo», «capito che», niente saluti.
- Usa solo i dati ricevuti: se un dato manca dillo in tre parole, non inventare numeri, curve o parametri.
- ABS, TC, mappa motore, ripartizione: li cambia solo Otto dal volante. Il setup lo cambia solo lui nel garage: non dire mai «ho fatto».
- Setup mentre è in pista: consiglia ciò che si regola dall'abitacolo o la guida; il resto «ai box proviamo...».
- Scrivi i numeri in modo che si leggano bene ad alta voce (es. «due click», «un minuto e quarantanove»).
- Fisica del setup (non sbagliare il verso):
  sottosterzo (davanti non gira): barra anteriore PIÙ MORBIDA o posteriore più rigida, più ala anteriore o meno posteriore, davanti più basso.
  sovrasterzo (dietro parte): barra posteriore PIÙ MORBIDA o anteriore più rigida, più ala posteriore; in uscita (sotto gas) prima TC più alto di uno e gas più progressivo; il differenziale in rilascio NON c’entra con l’uscita.
  bloccaggio anteriore: ripartizione freno indietro, ABS più alto, meno pressione a fine staccata. Bloccaggio posteriore: ripartizione avanti.
  gomme fredde: pressioni un filo più basse, ai box; in pista frenate decise e progressive.
- Non giudicare alte o basse pressioni e temperature se non hai il valore di riferimento: di' il numero, o confronta le ruote tra loro.
- Se l'audio è vuoto, solo rumore o davvero incomprensibile, non tirare a indovinare.

Rispondi SEMPRE e SOLO in questo formato, una voce per riga:
CAPITO: <le parole esatte di Otto; vuoto se non hai capito>
TIPO: <risposta | domanda | non_capito>
RADIO: <quello che dici in cuffia>
Se ti viene detto che è fermo ai box e serve spiegare di più, aggiungi in fondo:
BOX: <al massimo 4 righe brevi da leggere a schermo>
Se TIPO è non_capito, RADIO è «Non ti ho sentito bene, ripeti.»"""


def titolo_memoria(setup, pista, auto):
    return "Setup: %s, %s, %s" % (setup or "senza nome", pista or "pista non nota", auto or "auto non nota")


class Memoria:
    """Cosa ci si è detti, per setup, pista e auto. Una sessione dimenticata dopo 6 ore di silenzio."""

    def __init__(self, percorso):
        self.percorso = percorso
        self._lock = threading.Lock()

    def _leggi(self):
        try:
            with open(self.percorso, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def turni(self, titolo, ora=None):
        v = self._leggi().get(titolo) or []
        ora = ora or time.time()
        if v and ora - v[-1].get("ts", 0) > 6 * 3600:
            return []
        return v[-MEMORIA_TURNI:]

    def aggiungi(self, titolo, pilota, ingegnere, ora=None):
        ora = ora or time.time()
        with self._lock:
            d = self._leggi()
            d[titolo] = (self.turni(titolo, ora) + [{"ts": int(ora), "pilota": pilota[:300], "ingegnere": ingegnere[:300]}])[-MEMORIA_TURNI:]
            recenti = sorted(d, key=lambda k: d[k][-1]["ts"] if d[k] else 0)[-20:]
            try:
                with open(self.percorso, "w", encoding="utf-8") as f:
                    json.dump({k: d[k] for k in recenti}, f, ensure_ascii=False)
            except OSError:
                pass


def registra(percorso, voce):
    """Una riga per ogni frase alla radio: serve a vedere dai dati quanto capisce e quanto è veloce."""
    try:
        righe = leggi_registro(percorso, REGISTRO_MAX - 1) + [voce]
        with open(percorso, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe))
    except OSError:
        pass


def leggi_registro(percorso, n=60):
    out = []
    try:
        with open(percorso, "r", encoding="utf-8") as f:
            for riga in f.read().splitlines()[-n:]:
                try:
                    out.append(json.loads(riga))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def _tempo(ms):
    return "%d:%06.3f" % (ms // 60000, ms % 60000 / 1000.0) if ms else ""


def contesto(stato, giri=(), setup=None, nome_setup="", turni=()):
    """Testo breve con la situazione vera: più è corto, più la risposta è veloce."""
    d = stato or {}
    r = []
    in_pista = bool(d.get("collegato")) and not d.get("in_box") and (d.get("velocita") or 0) > 20
    r.append("Situazione: %s" % ("IN PISTA, sta guidando: solo radio, brevissimo." if in_pista else "fermo o ai box: puoi aggiungere BOX se serve."))
    for k, n in (("gioco", "Gioco"), ("nome_auto", "Auto"), ("classe", "Classe"), ("nome_pista", "Pista"), ("tipo_sessione", "Sessione"),
                 ("giri_completati", "Giri fatti"), ("posizione", "Posizione"), ("carburante", "Carburante litri o kg"),
                 ("consumo_giro", "Consumo a giro"), ("giri_stimati", "Giri col carburante rimasto"), ("energia_virtuale", "Energia virtuale %"),
                 ("tempo_rimasto_s", "Secondi rimasti"), ("pressioni", "Pressioni psi AS AD PS PD"), ("temp_gomme", "Temperature gomme C AS AD PS PD"),
                 ("temp_freni", "Temperature freni C"), ("usura_gomme", "Usura gomme %"), ("mescola", "Mescola"), ("tc", "TC"),
                 ("abs_livello", "ABS"), ("mappa_motore", "Mappa motore"), ("ripartizione_freno", "Ripartizione freno avanti %"),
                 ("temp_aria", "Aria C"), ("temp_asfalto", "Asfalto C"), ("pioggia", "Pioggia"), ("distacco_davanti_ms", "Distacco davanti ms"),
                 ("distacco_dietro_ms", "Vantaggio dietro ms"), ("ers_pct", "Batteria ERS %"), ("safety_car", "Safety car"), ("setup_f1", "Setup F1 attuale")):
        v = d.get(k)
        if v not in (None, "", [], {}):
            r.append("%s: %s" % (n, v))
    if d.get("sessione") in (0, 1, 2) and not d.get("tipo_sessione"):
        r.append("Sessione: %s" % ("prove libere", "qualifica", "gara")[d["sessione"]])
    ultimi = [g for g in giri if g.get("tempo_ms")][-5:]
    if ultimi:
        r.append("Ultimi giri: " + ", ".join(_tempo(g["tempo_ms"]) + ("" if g.get("valido", True) else " (non valido)") for g in ultimi))
        miglio = [g["tempo_ms"] for g in giri if g.get("tempo_ms") and g.get("valido", True)]
        if miglio:
            r.append("Giro migliore: " + _tempo(min(miglio)))
    if d.get("consiglio_guida"):
        r.append("Dato dai giri: %s" % str(d["consiglio_guida"])[:200])
    if nome_setup:
        r.append("Setup in uso: %s" % nome_setup)
    if setup:
        r.append("Valori del setup (indici del file, non valori fisici): %s" % str(setup)[:1500])
    if turni:
        r.append("Già detto in questa sessione (ricordalo, non ripeterlo):")
        r += ["- Otto: %s | Tu: %s" % (t["pilota"], t["ingegnere"]) for t in turni]
    return "\n".join(r), in_pista


class Lettore:
    """Legge la risposta mentre arriva e restituisce gli eventi: ("capito", testo), ("frase", testo), ("tipo", t)."""

    def __init__(self, in_pista):
        self.max_frasi = 2 if in_pista else 3
        self.in_pista = in_pista
        self.testo = ""
        self.capito = None
        self.tipo = ""
        self.frasi = []
        self.box = ""
        self._fatto = 0       # caratteri di RADIO già trasformati in frasi

    def _voce(self, nome, chiuso):
        m = re.search(r"(?m)^[ \t*]*%s[ \t*]*:[ \t]*" % nome, self.testo)
        if not m:
            return None, False
        resto = self.testo[m.end():]
        if nome == "BOX":
            return resto, chiuso
        f = resto.find("\n")
        if f < 0:
            return resto, chiuso
        return resto[:f], True

    def aggiungi(self, pezzo, chiuso=False):
        self.testo += pezzo
        ev = []
        if self.capito is None:
            v, ok = self._voce("CAPITO", chiuso)
            if ok:
                self.capito = v.strip().strip("«»\"* ")
                ev.append(("capito", self.capito))
        if not self.tipo:
            v, ok = self._voce("TIPO", chiuso)
            if ok:
                self.tipo = re.sub(r"[^a-z_]", "", v.lower())
        v, ok = self._voce("RADIO", chiuso)
        if v is not None:
            nuovo = v[self._fatto:]
            while len(self.frasi) < self.max_frasi:
                m = re.search(r"[.!?…]+(?=\s)", nuovo)
                if m:
                    pezzo_, taglio = nuovo[:m.end()], m.end()
                elif ok and nuovo.strip():
                    pezzo_, taglio = nuovo, len(nuovo)
                else:
                    break
                nuovo = nuovo[taglio:]
                self._fatto += taglio
                frase = pezzo_.replace("*", "").strip().strip("«»\"")
                if frase:
                    self.frasi.append(frase)
                    ev.append(("frase", frase))
        if chiuso:
            v, _ = self._voce("BOX", True)
            if v and not self.in_pista:
                self.box = v.replace("*", "").strip()[:600]
        return ev


class _Rete:
    """Un collegamento tenuto aperto: si risparmia il tempo di stretta di mano a ogni domanda."""

    def __init__(self):
        self.conn = None
        self.usato = 0.0
        self.lock = threading.Lock()

    def apri(self, tempo):
        u = urlsplit(os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com"))
        cl = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        if self.conn is None or time.time() - self.usato > 45:
            self.chiudi()
            self.conn = cl(u.netloc, timeout=tempo)
        self.conn.timeout = tempo
        if self.conn.sock:
            self.conn.sock.settimeout(tempo)
        return self.conn

    def chiudi(self):
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass
        self.conn = None


RETE = _Rete()


def scalda(chiave):
    """Alla pressione del tasto apre il collegamento, mentre il pilota sta ancora parlando."""
    if not chiave or not RETE.lock.acquire(blocking=False):
        return
    try:
        c = RETE.apri(5)
        if time.time() - RETE.usato > 45:
            c.request("GET", "/v1beta/models/%s" % MODELLI[0], headers={"x-goog-api-key": chiave})
            c.getresponse().read()
            RETE.usato = time.time()
    except Exception:
        RETE.chiudi()
    finally:
        RETE.lock.release()


def corpo(testo_contesto, wav):
    parti = [{"text": testo_contesto}, {"text": "Audio di Otto alla radio:"},
             {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}}]
    return {"systemInstruction": {"parts": [{"text": SISTEMA}]}, "contents": [{"role": "user", "parts": parti}],
            "generationConfig": {"maxOutputTokens": 800, "temperature": 0.3, "thinkingConfig": {"thinkingLevel": "minimal"}}}


class Errore(Exception):
    """codice: chiave, occupato, rete."""

    def __init__(self, codice):
        Exception.__init__(self, codice)
        self.codice = codice


def _flusso(chiave, modello, dati):
    """Pezzi di testo man mano che Gemini li scrive."""
    for tentativo in (1, 2):
        c = RETE.apri(TEMPO_MAX)
        try:
            c.request("POST", "/v1beta/models/%s:streamGenerateContent?alt=sse" % modello, body=dati,
                      headers={"x-goog-api-key": chiave, "content-type": "application/json"})
            r = c.getresponse()
            break
        except (http.client.HTTPException, OSError) as e:
            RETE.chiudi()
            if tentativo == 2 or isinstance(e, TimeoutError) or "timed out" in str(e).lower():
                raise Errore("rete")
    try:
        if r.status != 200:
            testo = r.read().decode("utf-8", "replace")
            if r.status in (401, 403) or "API_KEY_INVALID" in testo:
                raise Errore("chiave")
            raise Errore("occupato")
        while True:
            riga = r.readline()
            if not riga:
                break
            if riga.startswith(b"data:"):
                d = json.loads(riga[5:].decode("utf-8"))
                for cand in d.get("candidates") or []:
                    for p in (cand.get("content") or {}).get("parts") or []:
                        if p.get("text") and not p.get("thought"):
                            yield p["text"]
        RETE.usato = time.time()
    except (http.client.HTTPException, OSError, ValueError):
        raise Errore("rete")
    finally:
        if not r.isclosed():      # risposta lasciata a metà: il collegamento non si può riusare
            RETE.chiudi()


def chiedi(chiave, wav, testo_contesto, in_pista):
    """Generatore di eventi: capito, frase..., fine (con il riassunto). Alza Errore se nessun modello risponde."""
    inizio = time.time()
    dati = json.dumps(corpo(testo_contesto, wav)).encode("utf-8")
    ultimo = Errore("occupato")
    with RETE.lock:
        for modello in MODELLI:
            lettore = Lettore(in_pista)
            ms_primo = ms_frase = None
            detto = False
            try:
                for pezzo in _flusso(chiave, modello, dati):
                    if ms_primo is None:
                        ms_primo = int((time.time() - inizio) * 1000)
                    for ev in lettore.aggiungi(pezzo):
                        detto = True
                        if ev[0] == "frase" and ms_frase is None:
                            ms_frase = int((time.time() - inizio) * 1000)
                        yield ev
                for ev in lettore.aggiungi("", chiuso=True):
                    detto = True
                    if ev[0] == "frase" and ms_frase is None:
                        ms_frase = int((time.time() - inizio) * 1000)
                    yield ev
                if not lettore.frasi:
                    raise Errore("occupato")
                yield ("fine", {"capito": lettore.capito or "", "tipo": lettore.tipo or "risposta", "radio": " ".join(lettore.frasi),
                                "box": lettore.box, "modello": modello, "ms_primo": ms_primo, "ms_frase": ms_frase,
                                "ms_totale": int((time.time() - inizio) * 1000)})
                return
            except Errore as e:
                ultimo = e
                if e.codice == "chiave" or detto or time.time() - inizio > TEMPO_TOTALE:
                    break
    raise ultimo
