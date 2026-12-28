# -*- coding: utf-8 -*-
"""Ingegnere di pista alla radio: l'audio del pilota va direttamente a Gemini (che trascrive e risponde in una sola
richiesta) e la risposta torna a pezzi, così la voce parte alla prima frase. Niente gira finché non si preme il tasto."""
import base64
import http.client
import json
import os
import queue
import re
import socket
import threading
import time
from urllib.parse import urlsplit

# in ordine: il più veloce che capisce bene (misure del 05/12/2026), poi i ripieghi se Google è occupato
MODELLI = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite"]      # 08/12: il 3.1 anche 20 s
TEMPO_MAX = 7          # secondi senza dati: oltre si prova il modello dopo
TEMPO_TOTALE = 4.0     # k03: una domanda libera aspetta l'IA al massimo 4 secondi, poi «Non ho il dato» (prima 20 s: in pista non serve a nessuno)
NON_HO_IL_DATO = "Non ho il dato."
ATTESA_RISERVA = 2.5   # niente risposta dopo tanti secondi: parte anche il modello di riserva e vince il primo
GIRI_MAX = 3           # se tutti i modelli falliscono prima di dire qualcosa, altri giri completi (collegamenti nuovi, pausa crescente)
PAUSA_GIRO = 0.6
NON_SENTITO = "Non ti ho sentito bene, ripeti."
ANCORA_NON_SENTITO = "Ancora non ti sento: tieni premuto il tasto mentre parli."
ANCORA_RICEVUTO = "Ricevuto ancora: è la prima cosa che sistemo ai box."
MEMORIA_TURNI = 3       # r03: ultime 3 frasi (erano 8)

SISTEMA = """Sei l'ingegnere di pista di Otto, pilota italiano di simulatori (GT3, WEC). Parli alla radio come un collega al muretto.
Ricevi l'audio di Otto e la SCHEDA con i dati veri del gioco.
- IN PISTA: 1 o 2 frasi corte, al massimo 15 parole in tutto. FERMO O AI BOX: al massimo 4 frasi, la prima ha già la risposta.
- Prima il numero o la decisione. Niente saluti, niente domande in coda, non ripetere le sue parole né la tua risposta di prima.
- Usa SOLO la scheda. Se il dato non c'è o non capisci cosa chiede: «Non lo so.» Mai inventare numeri, curve, danni o nomi di setup.
- Non prometti di controllare cose che la scheda non ha (freno, pedali, traiettorie): «Non ho il dato.» Avvisi solo su gomme, pressioni, tempi, carburante.
- Setup in uso: solo la riga SETUP IN USO; se non è letto: «Non so quale setup hai caricato.»
- Sosta: la riga SOSTA (litri e gomme sì o no). Mai «non posso».
- Dal volante Otto cambia solo TC, ABS, ripartizione freni, mappa motore: dì verso e scatti. Il resto lo sistemi ai box.
- Se descrive come va l'auto (sotto/sovrasterzo, pattina, bloccaggio) metti la SENSAZIONE e rispondi «Ricevuto, <problema>.»
- «perché?», «e dietro?», «quindi?» parlano della riga APPENA DETTO: una frase, con i dati. «ripeti» = ridi la risposta di prima. «stop», «basta», «zitto» = «Ok.»
Formato, una voce per riga:
CAPITO: <le sue parole; vuoto se è solo rumore>
TIPO: <risposta | domanda | non_capito>
RADIO: <quello che dici in cuffia>
Se servono:
SENSAZIONE: <sotto_ingresso sotto_centro sotto_uscita sovra_ingresso sovra_centro sovra_uscita instab_frenata blocco_ant blocco_post trazione nervosa_veloce pressioni_basse pressioni_alte tocca_ant tocca_post va_bene meglio peggio>
AZIONE: <prepara_setup (lo vuole adesso, fermo ai box) | annulla_setup>
AVVISA: <gomme pressioni tempi carburante stop>, solo se lo chiede.
BOX: <fermo: al massimo 4 righe brevi>
Rumore: CAPITO vuoto, TIPO non_capito. Non capisci: TIPO non_capito e chiedi con altre parole."""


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


def _tempo(ms):
    return "%d:%06.3f" % (ms // 60000, ms % 60000 / 1000.0) if ms else ""


# r03: righe della scheda che servono sempre; le altre solo se si è fermi (in pista sono rumore e rallentano)
RIGHE_SEMPRE = ("GOMME", "BENZINA", "TEMPI", "DELTA", "DOVE PERDE", "AVVERSARI", "DANNI", "SOSTA", "SETUP IN USO", "SETUP NUOVO", "DAL VOLANTE",
                "METEO", "DATI DAL GIOCO", "LIVELLO RADIO", "COSA PREFERISCE", "GIÀ PROVATO", "APPENA")
RIGHE_RIPOSO = ("FRENATE", "ESERCIZIO", "ALLENAMENTO", "MEMORIA SU", "GIÀ ANNOTATO", "MISURATO", "ULTIME MODIFICHE", "PARCO CHIUSO", "MODI DI DIRE", "CURVE",
                "CARRIERA")


def righe_utili(righe, in_pista):
    """Solo le righe che servono: in pista le essenziali, fermo anche lavoro, memoria e modifiche. Le altre non entrano."""
    ok = RIGHE_SEMPRE if in_pista else RIGHE_SEMPRE + RIGHE_RIPOSO
    return [x for x in righe if str(x).startswith(ok)]


def contesto(stato, fatti=(), setup=(), turni=(), regole=(), ora=None):
    """Testo breve con la situazione vera: più è corto, più la risposta è veloce.
    `regole` (le «regole imparate» scritte dall'IA) resta nella firma ma NON entra più nelle istruzioni: sta solo nel registro per Claude."""
    d = stato or {}
    in_pista = bool(d.get("collegato")) and not d.get("in_box") and (d.get("velocita") or 0) > 20
    r = ["Situazione: %s" % ("IN PISTA, sta guidando: brevissimo." if in_pista else "fermo o ai box: puoi aggiungere BOX se serve.")]
    testa = []
    for k, n in (("gioco", "gioco"), ("nome_auto", "auto"), ("nome_pista", "pista"), ("giri_completati", "giri fatti")):
        v = d.get(k) or d.get({"nome_auto": "auto", "nome_pista": "pista"}.get(k, k))
        if v not in (None, ""):
            testa.append("%s %s" % (n, v))
    if d.get("sessione") in (0, 1, 2, 3):
        testa.append("sessione %s" % ("prove libere", "qualifica", "gara", "giro lanciato")[d["sessione"]])
    r.append("SCHEDA: " + ", ".join(testa))
    r.append("ORA DI CASA: " + time.strftime("%H:%M"))
    r += righe_utili(list(fatti) + list(setup), in_pista)
    if turni:       # poco e tagliato: se vede le sue frasi intere il modello veloce le ricopia
        ora = ora or time.time()
        ultimo = turni[-1]
        recente = ora - ultimo.get("ts", 0) <= 120        # q29: un «perché?» o «e se invece...?» di seguito parla dell'ultima risposta, che serve intera
        prima = turni[-3:-1] if recente else turni[-3:]
        if prima:
            r.append("Detto poco fa (solo per capire a cosa si riferisce):")
            r += ["- Otto: %s | tu avevi risposto: %s..." % (t["pilota"][:120], " ".join(t["ingegnere"].split()[:6])) for t in prima]
        if recente:
            r.append("APPENA DETTO (se la domanda è un seguito come «perché?», «e se invece...?», «e dietro?», parla di questo; non ripeterlo uguale): Otto: %s | tu: %s"
                     % (ultimo["pilota"][:160], ultimo["ingegnere"][:300]))
    return "\n".join(r), in_pista


# domande di riempimento in coda: non servono a niente e mentre si guida disturbano
# un avviso si attiva solo se Otto l'ha chiesto o l'ingegnere l'ha promesso a voce
CHIESTO = re.compile(r"avvis|aggiorn|tieni|ogni|quando|fammi (sapere|da )|navigat|basta|smett|stop|zitto", re.I)
PROMESSO = re.compile(r"ti (avviso|dico|aggiorno)|a ogni giro", re.I)
# parole con cui un pilota descrive l'auto: senza, la frase non è una sensazione da portare nel setup
SULL_AUTO = re.compile(r"sotto|sovra|scivol|pattin|trazion|blocc|fren|gir[ao]|entra|dritt|allarg|nervos|instab|dietro|davanti|posteriore|anteriore|"
                       r"muso|tocc|pression|gomm|megli|peggi|bene|male|inguidab|curva|uscita|ingresso|stabil|ball|perd|parte|molle|dur[ao]|"
                       r"morbid|salt|rimbalz|veloc|lent|macchina|auto|aderenza|grip", re.I)
FFB = re.compile(r"force ?feed|feedback", re.I)
VUOLE_SETUP = re.compile(r"setup|assetto|prepara|modific|cambia|sistema|regola", re.I)
# r03: frasi fisse senza contenuto: non si dicono mai
VIETATE = re.compile(r"^(annotato per il programma|ricevuto,? annotato per il programma|come (va|vanno)[^.]*\?|certo|concentrati)[.!?]*$", re.I)
PAROLE_IN_PISTA = 15        # r03: in pista al massimo 15 parole in tutto
VUOTE = re.compile(r"^(e )?(come (va|vanno|ti senti|la senti|ti sembra)\b[^?]{0,30}|tutto (ok|bene)|sei pronto[^?]{0,20})\?$", re.I)


class Lettore:
    """Legge la risposta mentre arriva e restituisce gli eventi: ("capito", testo), ("frase", testo), ("tipo", t)."""

    def __init__(self, in_pista, prima=None):
        self.prima = prima or {}      # l'ultima risposta data, per non ripetersi: {"tipo", "radio"}
        self.max_frasi = 2 if in_pista else 4
        self.in_pista = in_pista
        self.testo = ""
        self.capito = None
        self.tipo = ""
        self.frasi = []
        self.box = ""
        self.sensazione, self.azione, self.avvisa = [], "", ""
        self._dette = 0       # frasi tolte perché vuote
        self._fatto = 0       # caratteri di RADIO già trasformati in frasi

    def _voce(self, nome, chiuso):
        m = re.search(r"(?m)^[ \t*]*%s[ \t*]*:[ \t]*" % nome, self.testo)
        if not m:
            return None, False
        resto = self.testo[m.end():]
        if nome == "BOX":
            return resto, chiuso
        if nome == "RADIO":      # la frase può andare a capo: finisce solo alla voce successiva
            m = re.search(r"\n[ \t*]*[A-Z][A-Z ]{2,}[ \t*]*:", resto)      # anche righe della scheda ricopiate
            if m:
                return " ".join(resto[:m.start()].split()), True
            return resto.replace("\n", " "), chiuso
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
        if v is not None and self.capito == "":      # non ha sentito niente: non si risponde a caso
            if not self.frasi:
                self.tipo = "non_capito"
                self.frasi.append(ANCORA_NON_SENTITO if self.prima.get("tipo") == "non_capito" else NON_SENTITO)
                ev.append(("frase", self.frasi[0]))
        elif v is not None and self.tipo == "non_capito" and self.capito:     # q28: ha sentito parole ma non le ha capite: lo dice con naturalezza
            if not self.frasi and ok:
                from . import tutor
                frase = tutor.frase_non_capito(self.prima.get("radio", ""))
                self.frasi.append(frase)
                self._fatto = len(v)
                ev.append(("frase", frase))
        elif v is not None:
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
                if not self.frasi and frase.startswith("Annotato") and self.prima.get("radio", "").startswith(frase) and "programma" not in frase:
                    self.frasi.append(ANCORA_RICEVUTO)      # insiste sullo stesso problema: non la stessa frase
                    ev.append(("frase", ANCORA_RICEVUTO))
                    self.max_frasi = 1
                elif frase and self.frasi and self.tipo != "domanda" and VUOTE.match(frase):
                    self._dette += 1
                elif frase and VIETATE.match(frase):
                    self._dette += 1
                elif frase and self.in_pista and self.frasi and sum(len(x.split()) for x in self.frasi) + len(frase.split()) > PAROLE_IN_PISTA:
                    self.max_frasi = len(self.frasi)      # r03: la seconda frase non entra nelle 15 parole
                    break
                elif frase:
                    self.frasi.append(frase)
                    ev.append(("frase", frase))
        if chiuso:
            parole = lambda n: re.findall(r"[a-z_]+", (self._voce(n, True)[0] or "").lower())
            self.sensazione = parole("SENSAZIONE")[:6]
            self.azione = next((x for x in parole("AZIONE") if x in ("prepara_setup", "annulla_setup")), "")
            self.avvisa = next((x for x in parole("AVVISA") if x in ("gomme", "pressioni", "tempi", "carburante", "stop")), "")
            if not (CHIESTO.search(self.capito or "") or PROMESSO.search(" ".join(self.frasi))):
                self.avvisa = ""
            # sta ancora chiarendo, o è Otto che chiede: niente da annotare
            detto = self.capito or ""
            if self.tipo == "domanda" or detto.rstrip().endswith("?") or not SULL_AUTO.search(detto) or FFB.search(detto):
                self.sensazione = []
            if self.azione == "prepara_setup" and not (self.sensazione or VUOLE_SETUP.search(detto)):
                self.azione = ""
            v, _ = self._voce("BOX", True)
            if v and not self.in_pista:
                self.box = v.replace("*", "").strip()[:600]
        return ev


class _Rete:
    """Un collegamento tenuto pronto: si risparmia la stretta di mano. Ogni richiesta usa il suo, nessuna fa la coda."""

    def __init__(self):
        self.pronto = None
        self.da = None            # indirizzo del collegamento pronto
        self.usato = 0.0
        self.lock = threading.Lock()      # solo per prendere e rendere, mai durante una richiesta

    def prendi(self, tempo):
        """(collegamento, già aperto da poco)."""
        u = urlsplit(os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com"))
        cl = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        with self.lock:
            c, self.pronto = self.pronto, None
        if c is not None and (time.time() - self.usato > 45 or self.da != u.netloc):
            c.close()
            c = None
        caldo = c is not None
        if c is None:
            c = cl(u.netloc, timeout=tempo)
            c.indirizzo = u.netloc
        c.timeout = tempo
        if c.sock:
            c.sock.settimeout(tempo)
        return c, caldo

    def rendi(self, c):
        with self.lock:
            if self.pronto is None:
                self.pronto, self.da, self.usato = c, c.indirizzo, time.time()
                return
        c.close()


RETE = _Rete()


def scalda(chiave):
    """Alla pressione del tasto apre il collegamento, mentre il pilota sta ancora parlando."""
    if not chiave:
        return
    c, caldo = RETE.prendi(5)
    try:
        if not caldo:
            c.request("GET", "/v1beta/models/%s" % MODELLI[0], headers={"x-goog-api-key": chiave})
            c.getresponse().read()
        RETE.rendi(c)
    except Exception:
        c.close()


def corpo(testo_contesto, wav):
    parti = [{"text": testo_contesto}, {"text": "Audio di Otto alla radio:"},
             {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}}]
    return {"systemInstruction": {"parts": [{"text": SISTEMA}]}, "contents": [{"role": "user", "parts": parti}],
            "generationConfig": {"maxOutputTokens": 800, "temperature": 0.3, "thinkingConfig": {"thinkingLevel": "minimal"}}}


class Errore(Exception):
    """codice: chiave, occupato, rete."""

    def __init__(self, codice, stato=None):
        Exception.__init__(self, codice)
        self.codice = codice
        self.stato = stato        # numero della risposta di Google, per capire dal registro cosa è successo


def _flusso(chiave, modello, dati, aperti=None):
    """Pezzi di testo man mano che Gemini li scrive. `aperti` riceve il collegamento, per poterlo interrompere."""
    for tentativo in (1, 2):
        c, _ = RETE.prendi(TEMPO_MAX)
        if aperti is not None:
            aperti.append(c)
        try:
            c.request("POST", "/v1beta/models/%s:streamGenerateContent?alt=sse" % modello, body=dati,
                      headers={"x-goog-api-key": chiave, "content-type": "application/json"})
            r = c.getresponse()
            break
        except (http.client.HTTPException, OSError, AttributeError) as e:
            c.close()
            if tentativo == 2 or isinstance(e, TimeoutError) or "timed out" in str(e).lower():
                raise Errore("rete")
    intera = False
    try:
        if r.status != 200:
            testo = r.read().decode("utf-8", "replace")
            if r.status in (401, 403) or "API_KEY_INVALID" in testo:
                raise Errore("chiave")
            raise Errore("occupato", r.status)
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
        intera = True
    except (http.client.HTTPException, OSError, ValueError, AttributeError):
        raise Errore("rete")
    finally:
        if intera and r.isclosed() and not r.will_close:
            RETE.rendi(c)
        else:                     # risposta lasciata a metà: il collegamento non si può riusare
            c.close()


def _interrompi(aperti):
    for c in aperti:
        try:
            if c.sock:
                c.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def commento(chiave, dati):
    """Due frasi dell'ingegnere sul debrief (solo testo, nessun numero nuovo)."""
    richiesta = {"systemInstruction": {"parts": [{"text": "Sei l'ingegnere di pista di Otto, principiante. Dai dati del debrief scrivi al massimo 2 frasi "
                                                          "in italiano semplice, senza gergo: perché la cosa da migliorare conta e come provarci. Non inventare numeri o curve."}]},
                 "contents": [{"role": "user", "parts": [{"text": dati}]}],
                 "generationConfig": {"maxOutputTokens": 400, "temperature": 0.4, "thinkingConfig": {"thinkingLevel": "minimal"}}}
    return "".join(_flusso(chiave, MODELLI[0], json.dumps(richiesta).encode("utf-8"))).replace("*", "").strip()


def chiedi(chiave, wav, testo_contesto, in_pista, prima=None, tentativi=None):
    """Generatore di eventi: capito, frase..., fine (con il riassunto). Alza Errore se nessun modello risponde.

    Se il primo modello tarda parte anche la riserva e si ascolta chi risponde prima. `tentativi` si riempie con
    [modello, esito, millisecondi] di ogni richiesta."""
    inizio = time.time()
    dati = json.dumps(corpo(testo_contesto, wav)).encode("utf-8")
    tentativi = [] if tentativi is None else tentativi
    coda = queue.Queue()
    prossimi = list(MODELLI)
    vivi = {}           # numero -> collegamenti aperti
    ms = lambda: int((time.time() - inizio) * 1000)

    def lancia():
        n, modello, aperti = len(tentativi), prossimi.pop(0), []
        tentativi.append([modello, "in attesa", ms()])
        vivi[n] = aperti

        def lavoro():
            try:
                for pezzo in _flusso(chiave, modello, dati, aperti):
                    coda.put((n, "pezzo", pezzo))
                coda.put((n, "chiuso", None))
            except Errore as e:
                coda.put((n, "errore", e))
            except Exception:
                coda.put((n, "errore", Errore("rete")))

        threading.Thread(target=lavoro, daemon=True).start()
        return time.time()

    ultimo = Errore("rete")
    lanciato = lancia()
    scelto, lettore, ms_primo, ms_frase, detto = None, None, None, None, False
    giro = 1
    try:
        while True:
            if not vivi and not prossimi:
                if scelto is None and not detto and giro < GIRI_MAX and ultimo.codice != "chiave" and TEMPO_TOTALE - (time.time() - inizio) > 3:
                    giro += 1          # secondo tentativo automatico: Otto non deve ripetere la frase
                    prossimi = list(MODELLI)
                    time.sleep(PAUSA_GIRO * (giro - 1))
                else:
                    break
            if not vivi:
                lanciato = lancia()
            if scelto is None:
                resto = TEMPO_TOTALE - (time.time() - inizio)
                if resto <= 0:
                    break
                attesa = min(resto, max(0.0, lanciato + ATTESA_RISERVA - time.time())) if prossimi else resto
            else:
                attesa = TEMPO_MAX
            try:
                n, cosa, v = coda.get(timeout=attesa + 0.01)
            except queue.Empty:
                if scelto is None and prossimi and time.time() >= lanciato + ATTESA_RISERVA:
                    lanciato = lancia()
                    continue
                ultimo = Errore("rete")
                break
            if n not in vivi:
                continue
            if cosa == "errore":
                tentativi[n][1:] = ["%s %s" % (v.codice, v.stato) if v.stato else v.codice, ms()]
                del vivi[n]
                ultimo = v
                if v.codice == "chiave" or detto:
                    break
                if scelto == n:
                    scelto = None
                if scelto is None and prossimi:
                    lanciato = lancia()
                continue
            if scelto is None:
                scelto, lettore, ms_primo = n, Lettore(in_pista, prima), ms()
                for altro in [k for k in vivi if k != n]:
                    tentativi[altro][1:] = ["lasciato", ms()]
                    _interrompi(vivi.pop(altro))
            for ev in lettore.aggiungi(v or "", chiuso=cosa == "chiuso"):
                detto = True
                if ev[0] == "frase" and ms_frase is None:
                    ms_frase = ms()
                yield ev
            if cosa != "chiuso":
                continue
            tentativi[n][1:] = ["ok" if lettore.frasi else "vuoto", ms()]
            del vivi[n]
            if not lettore.frasi:
                ultimo = Errore("occupato")
                if detto:
                    break
                scelto = None
                continue
            yield ("fine", {"capito": lettore.capito or "", "tipo": lettore.tipo or "risposta", "radio": " ".join(lettore.frasi),
                            "box": lettore.box, "sensazione": lettore.sensazione, "azione": lettore.azione,
                            "avvisa": lettore.avvisa, "modello": tentativi[n][0], "ms_primo": ms_primo, "ms_frase": ms_frase,
                            "ms_totale": ms()})
            return
    finally:
        for k, aperti in list(vivi.items()):
            if tentativi[k][1] == "in attesa":
                tentativi[k][1:] = ["interrotto", ms()]
            _interrompi(aperti)
    raise ultimo


# ---- r02: Gemini solo per trascrivere e dare il codice della domanda (la risposta la costruisce il programma) ----
CODIFICA_SCADENZA = 3.5      # secondi al massimo per le domande brevi (poi il programma dice «Ripeti, non ti ho sentito.»); d01: era 2,4 e tagliava Gemini ancora al lavoro
CODIFICA_TARDI = 6.0         # d01: se la risposta arriva dopo il «ripeti» ma entro tanti secondi dall'inizio, si dice lo stesso
CODIFICA_RISERVA = 1.0       # niente risposta dopo tanto: parte anche il secondo modello
CODICI_SPECIALI = ("libera", "niente", "appunto", "dubbio")      # g01: appunto = nota o consiglio che il pilota detta a se stesso; g01b: dubbio = forse una nota


def istruzioni_codifica():
    """Istruzioni cortissime (meno di 600 caratteri): l'attesa di Gemini cresce con il testo che deve leggere."""
    from . import risposte_radio
    return ("Radio di un pilota di simulatori. Trascrivi e scegli il codice. Rispondi SOLO: CODICE|trascrizione. Codici: "
            + " ".join(risposte_radio.CODICI) + ". libera = domanda o altro; niente = silenzio o rumore. "
            "trazione = pattina in uscita. appunto = nota o consiglio di guida a se stesso, anche senza «appunto»; dubbio = forse nota.")


def corpo_codifica(wav):
    parti = [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}}]
    return {"systemInstruction": {"parts": [{"text": istruzioni_codifica()}]}, "contents": [{"role": "user", "parts": parti}],
            "generationConfig": {"maxOutputTokens": 60, "temperature": 0, "thinkingConfig": {"thinkingLevel": "minimal"}}}


def leggi_codice(testo):
    """('codice', 'trascrizione') dalla risposta «CODICE|frase»; un codice sconosciuto vale «libera» (la domanda va all'ingegnere)."""
    from . import risposte_radio
    m = re.match(r"\s*`*\s*([A-Za-z_]+)\s*\|\s*(.*)", (testo or "").strip(), re.S)
    if not m:
        return None
    cod = m.group(1).lower()
    if cod not in risposte_radio.CODICI and cod not in CODICI_SPECIALI:
        cod = "libera"
    return cod, " ".join(m.group(2).replace("`", "").split())[:300]


def codifica(chiave, wav, scadenza=None, tentativi=None, tardi=None):
    """(codice, trascrizione) in pochi decimi di secondo. Alza Errore («scaduto» se non risponde in tempo).
    d01: con `tardi` (funzione che riceve (codice, trascrizione)) una risposta che arriva dopo la scadenza ma entro CODIFICA_TARDI secondi non si butta: si consegna a `tardi`."""
    scadenza = CODIFICA_SCADENZA if scadenza is None else scadenza
    inizio = time.time()
    dati = json.dumps(corpo_codifica(wav)).encode("utf-8")
    tentativi = [] if tentativi is None else tentativi
    coda = queue.Queue()
    prossimi = list(MODELLI[:2])
    vivi = {}
    ms = lambda: int((time.time() - inizio) * 1000)
    ultimo = [Errore("scaduto")]
    lanciato = [0.0]

    def lancia():
        n, modello, aperti = len(tentativi), prossimi.pop(0), []
        tentativi.append([modello, "in attesa", ms()])
        vivi[n] = aperti
        lanciato[0] = time.time()

        def lavoro():
            try:
                coda.put((n, "ok", "".join(_flusso(chiave, modello, dati, aperti))))
            except Errore as e:
                coda.put((n, "errore", e))
            except Exception:
                coda.put((n, "errore", Errore("rete")))
        threading.Thread(target=lavoro, daemon=True).start()

    scaduto = [False]

    def attendi_tardi():
        """Dopo la scadenza i tentativi ancora vivi hanno tempo fino a CODIFICA_TARDI: la prima risposta buona va a `tardi`."""
        try:
            while vivi:
                resto = CODIFICA_TARDI - (time.time() - inizio)
                if resto <= 0:
                    break
                try:
                    n, cosa, v = coda.get(timeout=resto)
                except queue.Empty:
                    break
                if n not in vivi:
                    continue
                del vivi[n]
                if cosa == "errore":
                    tentativi[n][1:] = [v.codice, ms()]
                    continue
                r = leggi_codice(v)
                tentativi[n][1:] = ["ok-tardi" if r else "vuoto", ms()]
                if r:
                    try:
                        tardi(*r)
                    except Exception:
                        pass
                    break
        finally:
            for k, aperti in list(vivi.items()):
                if tentativi[k][1] == "in attesa":
                    tentativi[k][1:] = ["interrotto", ms()]
                _interrompi(aperti)

    lancia()
    try:
        while True:
            resto = scadenza - (time.time() - inizio)
            if resto <= 0:
                scaduto[0] = True
                break
            attesa = min(resto, max(0.0, lanciato[0] + CODIFICA_RISERVA - time.time())) if prossimi else resto
            try:
                n, cosa, v = coda.get(timeout=attesa + 0.01)
            except queue.Empty:
                if prossimi and time.time() >= lanciato[0] + CODIFICA_RISERVA:
                    lancia()
                continue
            if n not in vivi:
                continue
            del vivi[n]
            if cosa == "errore":
                tentativi[n][1:] = [v.codice, ms()]
                ultimo[0] = v
                if v.codice == "chiave":
                    raise v
            else:
                r = leggi_codice(v)
                tentativi[n][1:] = ["ok" if r else "vuoto", ms()]
                if r:
                    return r
                ultimo[0] = Errore("occupato")
            if prossimi:
                lancia()
            elif not vivi:
                break
    finally:
        if tardi is not None and scaduto[0] and vivi:
            threading.Thread(target=attendi_tardi, daemon=True).start()      # i tentativi vivi restano aperti fino a CODIFICA_TARDI
        else:
            for k, aperti in list(vivi.items()):
                if tentativi[k][1] == "in attesa":
                    tentativi[k][1:] = ["interrotto", ms()]
                _interrompi(aperti)
    raise ultimo[0]
