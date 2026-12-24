# -*- coding: utf-8 -*-
"""q30: l'ingegnere «tutor» ti guida nei menu e nelle gare online (prima Le Mans Ultimate, poi ACC).

1) PRIMA DI COLLEGARTI: «Clicca Multiplayer in alto, cerca il server del tuo campionato... Ti servono l'auto GT3 e il setup che ti ho preparato»
   (campionato, auto e setup dal Calendario e da q26). Su richiesta.
2) COSA DEVO FARE?: UNA schermata dello schermo principale, solo quando Otto lo chiede e MAI durante la guida, letta da Gemini
   che dice dove cliccare. NON clicca mai al posto di Otto (questo modulo non ha nessun modo di mandare clic o tasti).
   L'immagine resta in memoria: non si salva, non si scrive nei registri, non va online oltre la richiesta a Gemini.
3) TUTOR DI SIMAPEX: risposte fisse (senza rete) a «dove vedo i tempi?», «come aggiungo una gara?»...
4) DOPO LA GARA: «prossima volta», setup e guida, brevi (usa solo i problemi che Otto ha detto lui e i dati dei giri).
Niente di tutto questo gira da solo: parte solo a richiesta."""
import base64
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request

from . import schermo

LMU = "Le Mans Ultimate"
PASSATA = 3 * 3600          # una gara iniziata da meno di 3 ore e' ancora «quella di oggi»
LIMITE_ORA = 12             # letture dello schermo all'ora al massimo (costano una richiesta a Gemini)
PAUSA = 4.0                 # secondi tra due letture


def _piano(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).split())


# ---------------------------------------------------------------- 1) prima di collegarti
def _minuti_da(quando, ora):
    try:
        return (time.mktime(time.strptime(str(quando)[:16], "%Y-%m-%d %H:%M")) - ora) / 60.0
    except Exception:
        return None


def prossima_gara(voci, ora=None, gioco=LMU):
    """La prima gara non ancora fatta del gioco: o ancora da correre, o partita da meno di 3 ore. Ritorna la voce o None."""
    ora = ora or time.time()
    migliori = []
    for v in voci or []:
        if v.get("fatto") or v.get("tipo") == "sessione" or (v.get("gioco") or LMU) != gioco:
            continue
        m = _minuti_da(v.get("quando"), ora)
        if m is not None and m >= -PASSATA / 60.0:
            migliori.append((m, v))
    migliori.sort(key=lambda x: x[0])
    return migliori[0][1] if migliori else None


def _nomi_auto(voce):
    out = []
    for a in voce.get("auto") or []:
        n = a.get("nome") if isinstance(a, dict) else a
        if n and str(n).strip():
            out.append(str(n).strip())
    return out


def classe_auto(voce):
    """«GT3», «Hypercar», «LMP2» dalle auto o dal titolo della gara; stringa vuota se non si capisce (mai a caso)."""
    t = _piano(" ".join(_nomi_auto(voce) + [str(voce.get("titolo") or "")]))
    if "hypercar" in t:
        return "Hypercar"
    if "lmp2" in t:
        return "LMP2"
    if "gt3" in t or "lmgt3" in t:
        return "GT3"
    return ""


def campionato_e_pista(voce):
    t = str(voce.get("titolo") or "")
    if " · " in t:
        a, b = t.rsplit(" · ", 1)
        return a.strip(), b.strip()
    return t.strip(), ""


def _quando_testo(voce, ora):
    m = _minuti_da(voce.get("quando"), ora)
    q = str(voce.get("quando") or "")
    if m is None or len(q) < 16:
        return ""
    hm = q[11:16]
    if m < 0:
        return "La gara è già partita (alle %s)." % hm
    if m < 24 * 60 and q[:10] == time.strftime("%Y-%m-%d", time.localtime(ora)):
        return "La gara è oggi alle %s." % hm
    try:
        giorno = time.strftime("%d/%m", time.strptime(q[:10], "%Y-%m-%d"))
    except Exception:
        return ""
    return "La gara è il %s alle %s." % (giorno, hm)


def prima_di_collegarti(voce, setup_nome=None, setup_spiega="", gioco=LMU, ora=None):
    """{testo, righe, campionato, pista, auto, classe, setup}. Senza gara in calendario dice cosa fare lo stesso, senza inventare."""
    ora = ora or time.time()
    if not voce:
        if gioco == LMU:
            t = ("Non vedo gare in calendario. Se ti serve una gara online: nel gioco clicca Multiplayer in alto e cerca il server del tuo campionato. "
                 "Se mi dici quale, la metto nel calendario.")
        else:
            t = ("Non vedo gare in calendario. Se ti serve una gara online: dal menu principale del gioco apri Multiplayer e cerca il server del tuo campionato.")
        return {"ok": True, "testo": t, "righe": [t], "campionato": "", "pista": "", "auto": "", "classe": "", "setup": None, "gara": False}
    camp, pista = campionato_e_pista(voce)
    classe = classe_auto(voce)
    auto = (_nomi_auto(voce) or [""])[0]
    cosa_auto = ("l'auto %s" % classe) if classe else "l'auto della gara"
    if auto and classe:
        cosa_auto += " (%s)" % auto
    elif auto:
        cosa_auto = "l'auto %s" % auto
    if gioco == LMU:
        r1 = "Clicca Multiplayer in alto, cerca il server del tuo campionato: «%s»." % camp
    else:
        r1 = "Dal menu principale apri Multiplayer e cerca il server del tuo campionato: «%s»." % camp
    if setup_nome:
        r2 = "Ti servono %s e il setup «%s» che ti ho preparato." % (cosa_auto, setup_nome)
    else:
        r2 = "Ti servono %s e un setup per questa pista." % cosa_auto
    righe = [r1, r2]
    if pista:
        righe.append("Pista: %s." % pista)
    q = _quando_testo(voce, ora)
    if q:
        righe.append(q)
    if setup_spiega and not setup_nome:
        righe.append(setup_spiega)
    return {"ok": True, "testo": " ".join(righe), "righe": righe, "campionato": camp, "pista": pista, "auto": auto, "classe": classe,
            "setup": setup_nome, "gara": True}


# ---------------------------------------------------------------- 3) tutor di Simapex (risposte fisse, senza rete)
# (parole che devono esserci tutte in una variante, risposta PC, risposta telefono). Si prova in ordine.
FAQ = [
    ((("dove", "tempi"), ("vedo", "tempi"), ("miei", "tempi"), ("tempi", "giri")),
     "I tempi dei giri: menu «Confronto giri» (lista delle sessioni) o «Dati della sessione» per l'ultima. Il giro migliore di ogni pista è anche in «Progressi».",
     "I tempi: Altro › «Sessioni passate», oppure il tasto «Tempi» in basso. La classifica per pista è nei «Tempi»."),
    ((("aggiung", "gara"), ("nuova", "gara"), ("inserisc", "gara"), ("segn", "gara"), ("metto", "gara"), ("mettere", "gara")),
     "Per aggiungere una gara: menu «Gare e calendario», poi «Aggiungi gara» (nome, giorno e ora). Oppure condividi il link della gara di SimGrid con Simapex dal telefono.",
     "Per aggiungere una gara: Altro › «Calendario» › «Aggiungi gara», oppure condividi il link della gara di SimGrid con Simapex."),
    ((("calendario",), ("prossima", "gara")),
     "Il calendario è in «Gare e calendario». Le gare di Le Mans Ultimate hanno anche il setup consigliato e la benzina.",
     "Il calendario è in Altro › «Calendario». Le gare di Le Mans Ultimate hanno anche il setup consigliato."),
    ((("setup", "box"), ("setup", "dove"), ("modific", "setup"), ("cambiare", "setup"), ("setup", "preparato")),
     "I setup si preparano nel menu «Box» (modifiche in ordine come nel gioco) e «Setup da fare» ti dice cosa resta. Prima di uscire dai box l'ingegnere dice quale caricare.",
     "Il setup: Altro › «Setup ai box» (tutte le modifiche, in ordine) e «Setup provati» per quelli già fatti."),
    ((("cruscotto",), ("riquadri",), ("numeri", "grandi")),
     "Il cruscotto si cambia da «Personalizza cruscotto» (sposti e ingrandisci i riquadri) o a voce: «personalizza il cruscotto».",
     "Dal telefono: Altro › «Cruscotto di guida» (versione, grandezza dei numeri, colori). I riquadri si spostano solo sul PC."),
    ((("parla", "meno"), ("parla", "troppo"), ("silenzioso",), ("meno", "radio")),
     "Per far parlare meno l'ingegnere di' «parla meno» (o «parla di più»). Per il silenzio totale c'è il tasto Silenzioso: resta solo lo scritto.",
     "Il livello di parlato si cambia dal PC a voce: «parla meno», «normale», «parla di più»."),
    ((("lezione",), ("coach",), ("registra", "lezione")),
     "Le lezioni col coach: menu «Lezioni col coach» (accendi «Registra lezione» prima di cominciare). La registrazione resta sul PC.",
     "Cosa ha detto il coach: Altro › «Lezioni col coach». La registrazione si accende dal PC."),
    ((("obiettiv",), ("traguard",), ("migliorare", "tempo")),
     "L'obiettivo di tempo è in «Prima e dopo la gara»; i livelli e i traguardi sono in «Progressi». Salgono solo dopo i successi.",
     "L'obiettivo di tempo: Altro › «Prima e dopo la gara». I livelli sono in Sessione › «Progressi»."),
    ((("pista", "nuova"), ("giro", "guidato"), ("impar", "pista"), ("conosco", "pista")),
     "Su una pista nuova c'è il «giro guidato»: menu «Prima e dopo la gara», oppure a voce «giro guidato».",
     "Il giro guidato di ogni pista: Altro › «Prima e dopo la gara». Si legge a voce dal PC."),
    ((("telefono",), ("collego", "telefono"), ("abbino",)),
     "Per usare il telefono: menu «Impostazioni» › Telefono, poi inquadra il codice dal telefono. A casa comanda il PC, fuori casa consulta.",
     "Il telefono si abbina dal PC: Impostazioni › Telefono, poi inquadra il codice."),
    ((("volante",), ("tasti", "volante"), ("pulsanti",)),
     "I tasti del volante sono nel menu «Volante»: la tabella dice cosa fa ogni tasto in ogni gioco.",
     "I tasti del volante sono nel PC, menu «Volante»."),
    ((("aiuto",), ("non so", "usare"), ("come", "funziona"), ("cosa", "puoi", "fare")),
     "Il menu «Aiuto» spiega tutto. In breve: «Prima della pista» ti dice cosa fare, «Box» prepara il setup, «Guida» è il cruscotto, «Dopo e altro» ha giri, lezioni e calendario.",
     "Altro › «Come funziona» spiega tutto in poche schermate."),
]


def risposta_simapex(domanda, telefono=False):
    """Risposta fissa a una domanda su come si usa Simapex, o None se non e' una domanda che conosco (decide l'ingegnere online)."""
    t = " " + _piano(domanda) + " "
    if not t.strip():
        return None
    parole = set(t.split())

    def c(p):
        return any(w.startswith(p) for w in parole)
    chiede = bool(parole & {"dove", "come", "quando", "cosa", "che", "posso", "vedo", "aggiungo", "metto", "cambio", "faccio", "funziona", "serve", "trovo", "uso", "usare", "apro"})
    if not chiede:
        return None
    for varianti, pc, tel in FAQ:
        for v in varianti:
            if all(c(p) for p in v):
                return tel if telefono else pc
    return None


# ---------------------------------------------------------------- 2) «cosa devo fare?» - lettura dello schermo
ISTRUZIONI_SCHERMO = """Sei l'ingegnere di pista di un pilota italiano di simulatori. Il pilota si e' perso nei menu del gioco (Le Mans Ultimate oppure Assetto Corsa Competizione) e ti mostra UNA schermata.
Dimmi dove cliccare, come lo direbbe un amico accanto a lui. NON puoi cliccare tu: spiega solo.
Rispondi SOLO con un JSON: {"schermata": "nome della schermata in 2-5 parole", "passi": ["max 3 passi brevi"], "dubbio": false}
Regole:
- Usa SOLO quello che vedi: i nomi dei pulsanti come sono scritti sulla schermata, e dove stanno («in alto», «a sinistra», «in basso a destra»).
- Se non e' chiaro cosa deve fare o la schermata non si legge, metti "dubbio": true e un solo passo: «Non riesco a leggere bene: dimmi cosa vuoi fare.».
- Se la schermata non e' di un gioco di guida (e' un altro programma, una pagina web, una chat), rispondi con "schermata": "non e' il gioco", un solo passo che lo dice, "dubbio": true. Non descrivere altro.
- Ignora e non ripetere nomi di persone, email, indirizzi, password, chat o qualsiasi dato personale che compaia sullo schermo.
- Se il pilota e' in pista a guidare, il passo e' «Rallenta e fermati ai box, poi dimmelo di nuovo.»
- Italiano semplice, frasi brevi, niente termini tecnici."""


def _corto(v, n):
    return " ".join(str(v or "").split())[:n]


def valida_schermo(testo):
    """Il JSON di Gemini -> {schermata, passi[1-3], dubbio, testo} oppure solleva ValueError. Mai testo lungo, mai niente di strano."""
    s = str(testo or "")
    if "{" not in s or "}" not in s:
        raise ValueError("risposta senza JSON")
    d = json.loads(s[s.index("{"):s.rindex("}") + 1])
    if not isinstance(d, dict):
        raise ValueError("risposta non valida")
    passi = [_corto(p, 140) for p in (d.get("passi") if isinstance(d.get("passi"), list) else []) if str(p).strip()][:3]
    if not passi:
        raise ValueError("nessun passo")
    scher = _corto(d.get("schermata"), 50)
    dubbio = bool(d.get("dubbio"))
    parti = []
    if scher and not dubbio:
        parti.append("Sei nella schermata «%s»." % scher)
    parti += [p if p.endswith((".", "!", "?")) else p + "." for p in passi]
    return {"schermata": scher, "passi": passi, "dubbio": dubbio, "testo": " ".join(parti)}


def chiedi_gemini_immagine(chiave, png, contesto="", istruzioni=ISTRUZIONI_SCHERMO, tempo=40):
    """UNA richiesta a Gemini con l'immagine (in memoria) e il contesto. E' l'unico posto in cui l'immagine esce dal PC."""
    from . import conversazioni
    parti = [{"text": contesto or "Il pilota chiede cosa deve fare."},
             {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(png).decode("ascii")}}]
    corpo = json.dumps({"systemInstruction": {"parts": [{"text": istruzioni}]}, "contents": [{"role": "user", "parts": parti}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600, "responseMimeType": "application/json"}}).encode("utf-8")
    base = os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com")
    ultimo = None
    for modello in conversazioni.MODELLI:
        try:
            req = urllib.request.Request("%s/v1beta/models/%s:generateContent" % (base, modello), data=corpo,
                                         headers={"x-goog-api-key": chiave, "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=tempo) as r:
                d = json.loads(r.read().decode("utf-8"))
            return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))
        except urllib.error.HTTPError as e:
            ultimo = e.code
            if e.code in (400, 401, 403):
                raise RuntimeError("la chiave Gemini non va")
        except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as e:
            ultimo = e
    raise RuntimeError("Gemini non risponde (%s)" % (ultimo if isinstance(ultimo, int) else "rete"))


class LettoreSchermo:
    """Tiene solo i contatori (quante letture e quando), mai l'immagine."""

    def __init__(self, cattura=None, gemini=None):
        self.cattura = cattura
        self.gemini = gemini or chiedi_gemini_immagine
        self.tempi = []
        self.ultima = 0.0
        self.misura = None

    def leggi(self, chiave, contesto="", in_pista=False, ora=None):
        """{ok, testo, ...}. Controlli IN QUEST'ORDINE, prima di toccare lo schermo: guida in corso, chiave, pausa, limite orario."""
        t = ora if ora is not None else time.time()
        if in_pista:
            return {"ok": False, "motivo": "guida", "testo": "Adesso stai guidando: non guardo lo schermo. Fermati ai box e chiedimelo di nuovo."}
        if not chiave:
            return {"ok": False, "motivo": "chiave", "testo": "Per leggere lo schermo mi serve la chiave Gemini (gratis): la metti in Impostazioni."}
        if t - self.ultima < PAUSA:
            return {"ok": False, "motivo": "pausa", "testo": "Un attimo: sto ancora guardando la schermata di prima."}
        self.tempi = [x for x in self.tempi if t - x < 3600]
        if len(self.tempi) >= LIMITE_ORA:
            return {"ok": False, "motivo": "limite", "testo": "Ho già guardato lo schermo %d volte nell'ultima ora: riprova più tardi." % LIMITE_ORA}
        self.ultima = t
        self.tempi.append(t)
        try:
            foto, misura = schermo.fotografa(cattura=self.cattura)
        except RuntimeError as e:
            return {"ok": False, "motivo": "schermo", "testo": "Non riesco a guardare lo schermo: %s." % e}
        t1 = time.perf_counter()
        try:
            risposta = self.gemini(chiave, foto["png"], contesto)
        except RuntimeError as e:
            return {"ok": False, "motivo": "gemini", "testo": "Non riesco a leggere la schermata adesso (%s). Riprova tra poco." % e, "misura": misura}
        finally:
            foto["png"] = b""          # l'immagine non serve piu': si butta
        misura["gemini_ms"] = int((time.perf_counter() - t1) * 1000)
        self.misura = misura
        try:
            r = valida_schermo(risposta)
        except (ValueError, KeyError):
            return {"ok": False, "motivo": "formato", "testo": "Non ho capito bene la schermata. Dimmi cosa vuoi fare e ti dico dove andare.", "misura": misura}
        r.update(ok=True, misura=misura)
        return r


def contesto_schermo(gioco, voce=None):
    """Quello che si dice a Gemini oltre all'immagine: solo il gioco e, se c'e', nome del campionato e classe (niente nomi di persone)."""
    r = ["Gioco: %s." % (gioco or "Le Mans Ultimate o Assetto Corsa Competizione")]
    if voce:
        camp, pista = campionato_e_pista(voce)
        if camp:
            r.append("Il pilota deve entrare nel server del campionato «%s»." % camp[:80])
        c = classe_auto(voce)
        if c:
            r.append("Classe dell'auto: %s." % c)
    r.append("Il pilota chiede: cosa devo fare?")
    return " ".join(r)


# ---------------------------------------------------------------- 4) dopo la gara: cosa cambiare la prossima volta
def prossima_volta(guida=None, setup=None):
    """{guida, setup} brevi. guida = prima cosa da lavorare (gia' scritta dal riassunto), setup = solo se Otto ha detto un problema dell'auto."""
    g = _corto(guida, 160) if guida else ""
    s = _corto(setup, 160) if setup else ""
    return {"guida": g, "setup": s or "Setup: nessun problema segnalato, lascialo com'è."}
