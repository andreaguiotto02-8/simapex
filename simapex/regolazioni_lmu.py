# -*- coding: utf-8 -*-
"""q28: «cosa posso cambiare?» in pista, Le Mans Ultimate.
L'ingegnere risponde con 1-2 regolazioni che si cambiano DA DENTRO l'auto, con quanto e quale tasto, e cosa cambiare ai box dopo.
Niente inventato:
  - una regolazione si propone solo se il gioco dice che QUELL'auto ce l'ha (massimo > 0 nei dati letti dalla memoria del gioco);
  - i tasti sono quelli della tabella approvata (mappa_volante.py, colonna Le Mans Ultimate); le regolazioni «senza tasto» si
    fanno dal menu MFD con la croce;
  - le voci dei box sono quelle di squadra.MENU (le stesse del setup di Simapex).
Niente rete, niente IA: regole fisse."""
import re
import unicodedata

PROBLEMI = ("sotto", "sovra", "trazione", "blocco", "frenata", "generico")
FASI = ("ingresso", "centro", "uscita")
NOME = {"sotto": "Sottosterzo", "sovra": "Sovrasterzo", "trazione": "Pattinamento in uscita", "blocco": "Bloccaggio davanti",
        "frenata": "Dietro instabile in frenata"}
SENSAZIONE = {("sotto", "ingresso"): "sotto_ingresso", ("sotto", "centro"): "sotto_centro", ("sotto", "uscita"): "sotto_uscita",
              ("sovra", "ingresso"): "sovra_ingresso", ("sovra", "centro"): "sovra_centro", ("sovra", "uscita"): "sovra_uscita",
              ("trazione", None): "trazione", ("blocco", None): "blocco_ant", ("frenata", None): "instab_frenata"}


def _piano(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).split())


RX_GENERICO = re.compile(r"\b(cosa|che cosa|che|quale|quali|cos)\b.*\b(posso|potrei|devo|dovrei|si puo|puoi|c e da)?\s*(cambiare|regolare|toccare|modificare|cambio|regolo|tocco|regolazioni)\b")
RX_FRENATA = re.compile(r"\b(frenata|frenare|freno|staccata|frenando)\b")
RX_PROBLEMI = (
    ("blocco", re.compile(r"\b(bloccagg\w*|blocca\w*|bloccano|si chiude il davanti|bloccando)\b")),
    ("trazione", re.compile(r"\b(pattin\w*|spiattell\w*|trazione|scivola in uscita|perde trazione|slitta\w*)\b")),
    ("sotto", re.compile(r"\b(sottosterz\w*|non gira|va dritt\w*|tira dritt\w*|allarga|il muso non entra|muso non entra|davanti non (gira|entra|tiene)|non entra in curva)\b")),
    ("sovra", re.compile(r"\b(sovrasterz\w*|scappa (il )?(dietro|retro|posteriore)|(il )?(dietro|retro|posteriore) (scappa|parte|si muove|scivola|galleggia|si siede)|mi scappa|galleggia|si siede)\b")),
)
RX_FASE = (("ingresso", re.compile(r"\b(ingresso|entrata|inserimento|entro|in staccata|staccata|frenata)\b")),
           ("centro", re.compile(r"\b(centro|a meta curva|percorrenza|punto di corda)\b")),
           ("uscita", re.compile(r"\b(uscita|esco|in trazione|riaccelero|do gas|apro il gas)\b")))
RX_SOLO_FASE = re.compile(r"^(e |ma |solo |sempre |e solo |succede |capita |lo fa )*(in |a |all |nell |nella |durante la |durante l )?(ingresso|entrata|inserimento|centro( curva)?|uscita|frenata|staccata|in uscita|in ingresso)( di curva| curva)?( ma anche.*)?$")


def riconosci(testo):
    """(problema, fase) dalla frase di Otto, oppure None se non parla di regolazioni o di un difetto dell'auto."""
    t = _piano(testo)
    if not t:
        return None
    problema = None
    for nome, rx in RX_PROBLEMI:
        if rx.search(t):
            problema = nome
            break
    if problema is None:
        if RX_GENERICO.search(t) and re.search(r"\b(cambiare|regolare|toccare|modificare|cambio|regolo|tocco|regolazioni)\b", t) \
                and not re.search(r"\b(setup|assetto|file|pressioni)\b", t):
            return ("generico", None)
        return None
    fase = None
    for nome, rx in RX_FASE:
        if rx.search(t):
            fase = nome
            break
    if problema == "sovra" and fase == "ingresso" and RX_FRENATA.search(t):
        problema, fase = "frenata", None
    return (problema, fase)


def fase_da(testo):
    """Risposta breve alla domanda «in ingresso, a centro curva o in uscita?»."""
    t = _piano(testo)
    if not t or len(t.split()) > 7:
        return None
    for nome, rx in RX_FASE:
        if rx.search(t) and (RX_SOLO_FASE.match(t) or len(t.split()) <= 4):
            return nome
    return None


# ---- le singole regolazioni -------------------------------------------------------------------------------------------
def _riga(r, k):
    x = r.get(k)
    return x if isinstance(x, dict) and x.get("v") is not None else None


def _su_di(x):
    return "ora %d su %d" % (x["v"], x["max"])


def _rip(r, verso):
    x = r.get("ripartizione")
    if not x or x.get("v") is None:
        return None
    ora = "ora %s davanti" % str(round(x["v"])).replace(".", ",")
    if verso < 0:
        return "Ripartizione freni indietro di un tocco: tasto L3, %s" % ora, "bil", -1
    return "Ripartizione freni avanti di un tocco: tasto L2, %s" % ora, "bil", 1


def _tc(r, verso):
    x = _riga(r, "tc")
    if not x or x["max"] <= 0:
        return None
    if verso > 0 and x["v"] >= x["max"]:
        return None
    if verso < 0 and x["v"] <= 0:
        return None
    return ("Controllo di trazione un livello %s: tasto %s, %s" % ("in più" if verso > 0 else "in meno", "R2" if verso > 0 else "R3", _su_di(x)), "tc", verso)


def _barra(r, k, verso):
    x = _riga(r, k)
    if not x:
        return None
    if verso < 0 and x["v"] <= 1 or verso > 0 and x["v"] >= x["max"]:
        return None
    dove = "anteriore" if k == "barra_ant" else "posteriore"
    return ("Barra antirollio %s un livello %s: menu MFD con la croce, %s" % (dove, "più morbida" if verso < 0 else "più rigida", _su_di(x)), k, verso)


def _abs(r, verso):
    x = _riga(r, "abs")
    if not x or (verso > 0 and x["v"] >= x["max"]):
        return None
    return ("ABS un livello in più: menu MFD con la croce, %s" % _su_di(x), "abs", verso)


def _migrazione(r, verso):
    x = _riga(r, "migrazione")
    if not x or (verso < 0 and x["v"] <= 0):
        return None
    return ("Migrazione frenata un livello in meno: tasto Options, %s" % _su_di(x), None, verso)


# problema/fase -> (regolazioni in auto in ordine di preferenza, cosa fare ai box: (id del setup di Simapex, verso))
def _piano_problema(problema, fase, r):
    if problema == "sotto":
        if fase == "ingresso":
            return [_rip(r, -1), _barra(r, "barra_ant", -1)], ("barra_ant", -1)
        if fase == "uscita":
            return [_tc(r, 1), _barra(r, "barra_ant", -1)], ("barra_ant", -1)
        return [_barra(r, "barra_ant", -1), _barra(r, "barra_post", 1), _rip(r, -1)], ("barra_ant", -1)
    if problema == "sovra":
        if fase == "uscita":
            return [_tc(r, 1), _barra(r, "barra_post", -1)], ("barra_post", -1)
        if fase == "ingresso":
            return [_rip(r, 1), _migrazione(r, -1)], ("bil", 1)
        return [_barra(r, "barra_post", -1), _tc(r, 1), _barra(r, "barra_ant", 1)], ("barra_post", -1)
    if problema == "trazione":
        return [_tc(r, 1), _barra(r, "barra_post", -1)], ("barra_post", -1)
    if problema == "blocco":
        return [_rip(r, -1), _abs(r, 1)], ("bil", -1)
    if problema == "frenata":
        return [_rip(r, 1), _migrazione(r, -1)], ("bil", 1)
    return [], None


def _voce_box(id_, verso):
    """Frase per i box con il nome vero della voce del setup di Simapex per Le Mans Ultimate."""
    from . import squadra
    voce = squadra.MENU[squadra.LMU].get(id_)
    if not voce:
        return ""
    nome = voce[1].replace(" > ", ", ")
    if id_ == "bil":
        return "%s: %s di un punto" % (nome.split(" (")[0], "più avanti" if verso > 0 else "più indietro")
    return "%s: un livello %s" % (nome, "più rigida" if verso > 0 else "più morbida")


def _elenco(r):
    """«cosa posso cambiare?»: solo quello che l'auto ha davvero, dal volante e dal menu."""
    volante, menu = [], []
    if "ripartizione" in r:
        volante.append("ripartizione freni")
    x = _riga(r, "tc")
    if x:
        volante.append("controllo di trazione, ora %d su %d" % (x["v"], x["max"]))
    x = _riga(r, "mappa")
    if x:
        volante.append("mappa motore, ora %d su %d" % (x["v"], x["max"]))
    if _riga(r, "migrazione"):
        volante.append("migrazione frenata")
    if _riga(r, "abs"):
        menu.append("ABS")
    if _riga(r, "tc_cut"):
        menu.append("taglio del controllo di trazione")
    if _riga(r, "tc_slip"):
        menu.append("scivolamento del controllo di trazione")
    if _riga(r, "barra_ant") or _riga(r, "barra_post"):
        menu.append("barre antirollio")
    if not volante and not menu:
        return ""
    t = ""
    if volante:
        t += "Dal volante: " + ", ".join(volante) + ". "
    if menu:
        t += "Dal menu MFD con la croce: " + ", ".join(menu) + ". "
    return t + "Dimmi cosa fa l'auto e ti dico quale."


def box_per_sintomo(k):
    """q30: per un problema segnalato da Otto (id come in memoria_ing.SINTOMI) la frase per i box con la voce vera del setup, o ''."""
    inverso = {v: c for c, v in SENSAZIONE.items()}
    if k not in inverso:
        return ""
    problema, fase = inverso[k]
    try:
        _, box = _piano_problema(problema, fase, {})
    except Exception:
        return ""
    return _voce_box(*box) if box else ""


def consiglia(testo, st, problema=None, fase=None):
    """Risposta dell'ingegnere. `st` = stato del gioco (con «regolazioni»). Ritorna un dizionario o None (non è una domanda per noi
    o non è Le Mans Ultimate): in quel caso risponde il solito ingegnere."""
    st = st or {}
    if st.get("gioco") != "Le Mans Ultimate" or not st.get("collegato"):
        return None
    if problema is None:
        rec = riconosci(testo)
        if not rec:
            return None
        problema, fase = rec
    r = st.get("regolazioni") or {}
    if problema == "generico":
        t = _elenco(r)
        return {"testo": t or "Su questa auto non leggo regolazioni da cambiare in pista.", "problema": "generico", "fase": None, "azioni": [], "sensazioni": []}
    az, box = _piano_problema(problema, fase, r)
    az = [a for a in az if a][:2]
    parti = [NOME[problema] + (" " + {"ingresso": "in ingresso", "centro": "a centro curva", "uscita": "in uscita"}[fase] if fase and problema != "trazione" else "") + "."]
    if az:
        parti += [a[0] + "." for a in az]
    else:
        parti.append("Da dentro l'auto non c'è una regolazione adatta.")
    b = _voce_box(*box) if box else ""
    if b:
        parti.append("Ai box: " + b + ".")
    if problema in ("sotto", "sovra") and not fase:
        parti.append("In ingresso, a centro curva o in uscita? Così lo segno per i box.")
    sens = SENSAZIONE.get((problema, fase)) or SENSAZIONE.get((problema, None))
    return {"testo": " ".join(parti), "problema": problema, "fase": fase, "azioni": [a[1] for a in az if a[1]],
            "sensazioni": [sens] if sens else [], "box": b, "chiede_fase": problema in ("sotto", "sovra") and not fase}
