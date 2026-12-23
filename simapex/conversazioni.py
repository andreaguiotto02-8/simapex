# -*- coding: utf-8 -*-
"""Conversazioni con l'ingegnere: si salvano per intero, a fine sessione si analizzano e solo dopo si eliminano.

Sul PC: `radio_ai.jsonl` (una riga aggiunta per volta, mai riscritta mentre si guida) e `radio_audio/` (solo le
registrazioni andate male, per capire perché). A fine sessione, a macchina ferma:
  1. numeri con `dialoghi.analizza`, testi (e audio andati male) con Gemini;
  2. conversazione grezza nei dati privati, ramo `radio-grezzo` (cancellando il ramo sparisce davvero);
  3. riassunto piccolo delle lezioni in `pc/radio/lezioni.json`, riletto per controllo;
  4. solo se tutto è riuscito, si cancella la copia sul PC."""
import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from . import dialoghi, invio

RAMO = "radio-grezzo"
LEZIONI = "pc/radio/lezioni.json"
ANALIZZATE = "pc/radio/analizzate.json"      # {"fino_a": "AAAA-MM-GG hh:mm:ss"}: già analizzate altrove, si possono cancellare
SILENZIO = 15 * 60       # gioco aperto ma radio ferma da un quarto d'ora: la sessione è finita
GIOCO_CHIUSO = 120
RIPROVA = 30 * 60
MAX_AUDIO = 20
MAX_AUDIO_ANALISI = 8
MAX_SESSIONI = 100
MAX_REGOLE = 5
MODELLI = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
PER_CLAUDE = re.compile(r"\bper (claude|clod|cloud)\b", re.I)
_lock = threading.Lock()      # chi scrive il registro e chi lo accorcia non si pestano


def aggiungi(percorso, voce):
    try:
        with _lock, open(percorso, "a", encoding="utf-8") as f:
            f.write(json.dumps(voce, ensure_ascii=False) + "\n")
    except OSError:
        pass


def leggi(percorso):
    out = []
    try:
        with open(percorso, "r", encoding="utf-8") as f:
            for riga in f.read().splitlines():
                try:
                    r = json.loads(riga)
                    if isinstance(r, dict):
                        out.append(r)
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def salva_audio(cartella, ident, wav):
    try:
        d = os.path.join(cartella, "radio_audio")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "%d.wav" % ident), "wb") as f:
            f.write(wav)
        for vecchio in sorted(os.listdir(d))[:-MAX_AUDIO]:
            os.remove(os.path.join(d, vecchio))
    except OSError:
        pass


def _audio(cartella, ids):
    out = {}
    for i in ids:
        try:
            with open(os.path.join(cartella, "radio_audio", "%d.wav" % i), "rb") as f:
                out[str(i)] = base64.b64encode(f.read()).decode("ascii")
        except (OSError, TypeError):
            pass
    return out


def elimina(cartella, fino_a):
    """Toglie dal PC tutto quello che è già stato analizzato (fino all'ora indicata, compresa)."""
    percorso = os.path.join(cartella, "radio_ai.jsonl")
    with _lock:
        righe = leggi(percorso)
        vecchi = {r.get("id") for r in righe if r.get("ora") and r["ora"] <= fino_a}
        if not vecchi:
            return 0
        restano = [r for r in righe if r.get("id") not in vecchi]
        tmp = percorso + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in restano))
        os.replace(tmp, percorso)
    for i in vecchi:
        try:
            os.remove(os.path.join(cartella, "radio_audio", "%d.wav" % i))
        except (OSError, TypeError):
            pass
    try:
        os.remove(os.path.join(cartella, "radio_memoria.json"))      # contiene le ultime frasi
    except OSError:
        pass
    return len(vecchi)


def finita(righe, collegato, in_movimento, ora=None):
    """True quando c'è qualcosa da analizzare e la sessione è chiusa."""
    if not righe or in_movimento:
        return False
    ora = ora or time.time()
    ultimo = max(dialoghi._quando(r) for r in righe)
    return ora - ultimo >= (SILENZIO if collegato else GIOCO_CHIUSO)


def _luogo(c):
    """d01: pista e sessione della STESSA frase (dal suo contesto), cosi' l'analisi non confronta una frase con la scheda di un'altra pista."""
    pista = str(c.get("pista") or "").replace("_", " ").strip()
    if pista.startswith("lmu "):
        pista = pista[4:]
    sess = c.get("sessione")
    return "%s%s" % (pista or "pista ?", " s%s" % sess if sess is not None else "")


def _testo_righe(righe):
    out, ultimo = [], None
    for r in sorted(righe, key=lambda x: str(x.get("ora", ""))):
        c = r.get("contesto") or {}
        ora = str(r.get("ora", ""))[11:]
        luogo = _luogo(c) if c else ""
        if c and ultimo is not None and luogo.split(" s")[0] != ultimo:
            out.append("=== da qui la pista e' cambiata: %s (le schede di prima non valgono piu') ===" % luogo)
        if c:
            ultimo = luogo.split(" s")[0]
        if r.get("tipo") == "detto":
            out.append("%s [ingegnere da solo, %s km/h, %s] %s" % (ora, c.get("velocita", "?"), luogo, r.get("radio", "")))
            continue
        out.append("%s id=%s %s %s giro %s %s | pilota: %s | ingegnere: %s | attesa voce ms: %s%s" % (
            ora, r.get("id"), c.get("gioco") or r.get("gioco") or "", luogo, c.get("giro", "?"), "in pista" if r.get("in_pista") else "fermo",
            r.get("capito") or "(niente)", r.get("radio") or r.get("errore") or r.get("tipo") or "",
            r.get("ms_voce") or r.get("ms_totale") or "?", "\n   scheda dati (di questa frase, %s): " % luogo + r["scheda"][:900] if r.get("scheda") else ""))
    return "\n".join(out)[:120000]


ISTRUZIONI = """Analizzi la radio tra un pilota di simulatore e il suo ingegnere di pista (un assistente automatico).
Nel testo, «rete» e «occupato» sono guasti del servizio (il pilota ha parlato, non è arrivata risposta); «silenzio» è il tasto premuto
senza voce; «(niente)» è una frase non capita. Parla di registrazioni solo se sono allegate.
Ogni frase porta la sua pista e sessione e la sua scheda dati: confrontala SOLO con la scheda della stessa frase, mai con quella di una frase di prima o di dopo
(la pista puo' cambiare durante la serata: dove vedi «la pista e' cambiata» le schede di prima non valgono piu').
Cerca gli errori dell'ingegnere: non capisce, risponde sbagliato o contro i dati della scheda, in ritardo, parla nel momento sbagliato, si ripete,
promette cose che non fa. Le registrazioni allegate sono quelle andate male: per ognuna di' se c'è una voce e che parole sono.
Rispondi SOLO con un JSON:
{"errori": [{"tipo": "...", "quante": 1, "esempio": "max 80 caratteri", "correzione": "cosa cambiare, in breve"}],
 "regole": ["al massimo 3 regole brevi e generali che l'ingegnere deve seguire dalla prossima volta"],
 "richieste": ["richieste del pilota sul programma, in breve"],
 "audio": [{"id": "...", "voce": true, "parole": "...", "problema": "..."}]}"""


def chiedi_gemini(chiave, testo, audio, istruzioni=None):
    parti = [{"text": testo}]
    for ident, dati in list(audio.items())[-MAX_AUDIO_ANALISI:]:
        parti += [{"text": "Registrazione id=%s:" % ident}, {"inlineData": {"mimeType": "audio/wav", "data": dati}}]
    corpo = json.dumps({"systemInstruction": {"parts": [{"text": istruzioni or ISTRUZIONI}]}, "contents": [{"role": "user", "parts": parti}],
                        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}).encode("utf-8")
    base = os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com")
    for modello in MODELLI:
        try:
            req = urllib.request.Request("%s/v1beta/models/%s:generateContent" % (base, modello), data=corpo,
                                         headers={"x-goog-api-key": chiave, "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.loads(r.read().decode("utf-8"))
            return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))
        except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError):
            continue
    raise RuntimeError("Gemini non risponde")


def controlla_analisi(testo):
    """L'analisi vale solo se è completa nella forma: altrimenti la conversazione NON si cancella."""
    d = json.loads(testo[testo.index("{"):testo.rindex("}") + 1])
    if not isinstance(d, dict) or not all(isinstance(d.get(k), list) for k in ("errori", "regole", "richieste")):
        raise ValueError("analisi incompleta")
    corto = lambda v, n: " ".join(str(v or "").split())[:n]
    return {"errori": [{"tipo": corto(e.get("tipo"), 60), "quante": e.get("quante") if isinstance(e.get("quante"), int) else 1,
                        "esempio": corto(e.get("esempio"), 80), "correzione": corto(e.get("correzione"), 160)}
                       for e in d["errori"] if isinstance(e, dict)][:12],
            "regole": [corto(x, 140) for x in d["regole"] if str(x).strip()][:3],
            "richieste": [corto(x, 200) for x in d["richieste"] if str(x).strip()][:10],
            "audio": [{"voce": bool(a.get("voce")), "parole": corto(a.get("parole"), 80), "problema": corto(a.get("problema"), 100)}
                      for a in d.get("audio") or [] if isinstance(a, dict)][:MAX_AUDIO_ANALISI]}


def _ramo(repo, token):
    base = "%s/repos/%s/git" % (invio.base_api(), repo)
    codice, _ = invio._richiesta("GET", base + "/ref/heads/" + RAMO, token)
    if codice == 200:
        return
    codice, info = invio._richiesta("GET", base + "/ref/heads/main", token)
    if codice != 200:
        raise RuntimeError("non trovo il deposito dati (errore %s)" % codice)
    codice, _ = invio._richiesta("POST", base + "/refs", token, {"ref": "refs/heads/" + RAMO, "sha": info["object"]["sha"]})
    if codice not in (201, 422):
        raise RuntimeError("non riesco a creare il ramo delle conversazioni (errore %s)" % codice)


def chiudi_sessione(cartella, chiave, repo, token, versione, ora=None):
    """Analizza e archivia quello che c'è nel registro. Alza un errore (e non cancella niente) se un passo non riesce."""
    righe = dialoghi.unisci(leggi(os.path.join(cartella, "radio_ai.jsonl")))
    righe = [r for r in righe if r.get("ora")]
    if not righe:
        return None
    fino_a = max(r["ora"] for r in righe)
    nome = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(ora or time.time()))
    audio = _audio(cartella, [r["id"] for r in righe if r.get("audio")])
    numeri = dialoghi.analizza(righe)
    scambi = [r for r in righe if r.get("tipo") != "detto"]
    analisi = controlla_analisi(chiedi_gemini(chiave, "NUMERI: %s\n\nCONVERSAZIONE:\n%s" % (
        json.dumps(numeri, ensure_ascii=False), _testo_righe(righe)), audio))
    if not audio:
        analisi["audio"] = []
    _ramo(repo, token)
    invio.carica_file(repo, token, "pc/radio/grezzo/%s.json" % nome,
                      json.dumps({"versione": versione, "radio_ai": righe, "audio": audio}, ensure_ascii=False),
                      "radio: conversazione " + nome, ramo=RAMO)
    note = [" ".join(r["capito"].split())[:200] for r in scambi if PER_CLAUDE.search(r.get("capito") or "")]
    voce = {"sessione": nome, "versione": versione, "scambi": len(scambi), "numeri": numeri, "errori": analisi["errori"],
            "regole": analisi["regole"], "richieste": analisi["richieste"], "note_per_claude": note, "audio": analisi["audio"]}
    vecchio = invio.leggi_file(repo, token, LEZIONI)
    try:
        tutte = json.loads(vecchio) if vecchio else {}
    except ValueError:
        tutte = {}
    tutte["sessioni"] = (tutte.get("sessioni") or [])[-(MAX_SESSIONI - 1):] + [voce]
    invio.carica_file(repo, token, LEZIONI, json.dumps(tutte, ensure_ascii=False, indent=1), "radio: lezioni " + nome)
    riletto = invio.leggi_file(repo, token, LEZIONI)
    if not riletto or nome not in riletto:
        raise RuntimeError("le lezioni non risultano salvate: non cancello la conversazione")
    salva_regole(cartella, analisi["regole"])
    elimina(cartella, fino_a)
    return voce


def salva_regole(cartella, nuove):
    tutte = [r for r in regole(cartella) if r not in nuove] + list(nuove)
    try:
        with open(os.path.join(cartella, "radio_regole.json"), "w", encoding="utf-8") as f:
            json.dump(tutte[-MAX_REGOLE:], f, ensure_ascii=False)
    except OSError:
        pass


def regole(cartella):
    try:
        with open(os.path.join(cartella, "radio_regole.json"), "r", encoding="utf-8") as f:
            return [str(x)[:140] for x in json.load(f)][-MAX_REGOLE:]
    except (OSError, ValueError, TypeError):
        return []


def pulisci_analizzate(cartella, repo, token):
    """Quello che Claude ha già analizzato e verificato dal Lenovo si può cancellare anche qui."""
    testo = invio.leggi_file(repo, token, ANALIZZATE)
    fino_a = str((json.loads(testo) if testo else {}).get("fino_a") or "")
    return elimina(cartella, fino_a) if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$", fino_a) else 0
