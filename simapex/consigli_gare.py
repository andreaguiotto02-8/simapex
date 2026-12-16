# -*- coding: utf-8 -*-
"""q22: ogni tanto 2-3 gare adatte a Otto, scelte dall'elenco pubblico di SimGrid (q18).

Cosa conta: il gioco che usa (dai giri registrati), la pista e la classe/auto che conosce, l'orario serale compatibile col lavoro
(«fattibile» di calendario.etichetta), l'orario vicino. Solo calcoli leggeri sull'elenco gia' scaricato: nessuna rete, nessun dato personale
fuori dal PC. Se niente e' davvero adatto non propone niente (nessun elenco riempitivo, nessuna notifica)."""
import datetime
import re

SOGLIA = 4          # sotto questo punteggio non si propone
MOLTO = 6           # da qui la gara e' «davvero adatta»
QUANTI = 3
_VUOTE = {"lmu", "f1", "wec", "gp", "grand", "prix", "circuit", "circuito", "autodromo", "speedway", "international", "park", "course"}


def _parole(s):
    return {w for w in re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).split() if len(w) >= 3 and w not in _VUOTE}


def _sigla(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def conosciuto(giri):
    """Cosa Otto conosce, dai giri: {gioco: numero giri}, parole delle piste, classi/auto per gioco."""
    n, piste, classi = {}, {}, {}
    for g in giri or []:
        gi = g.get("gioco") or ""
        n[gi] = n.get(gi, 0) + 1
        piste.setdefault(gi, set()).update(_parole(g.get("pista")))
        c = classi.setdefault(gi, set())
        for x in (g.get("classe"), g.get("auto")):
            if x:
                c.add(_sigla(x))
    return n, piste, classi


def punteggio(e, cono, adesso):
    """(punti, motivi) per una gara; (0, []) se non va bene."""
    n, piste, classi = cono
    g = e.get("gioco")
    if e.get("iscritto") or e.get("etichetta") != "fattibile" or not n.get(g):
        return 0, []
    try:
        d = datetime.datetime.strptime(e["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return 0, []
    if d - adesso < datetime.timedelta(hours=24):      # 16/12: serve il tempo per iscriversi
        return 0, []
    punti, motivi = 2 + (1 if n[g] >= 30 else 0), ["gioco che usi"]
    if _parole(e.get("pista")) & piste.get(g, set()):
        punti += 2
        motivi.append("pista che conosci")
    mie = classi.get(g, set())
    cl = [_sigla(c) for c in e.get("classi") or []]
    if any(c and (c in mie or any(c in m for m in mie)) for c in cl):
        punti += 2
        motivi.append("classe che hai guidato")
    punti += 1       # orario serale compatibile (gia' verificato da «fattibile»)
    motivi.append("di sera")
    if e.get("italiana"):
        punti += 1
        motivi.append("italiana")
    if d - adesso <= datetime.timedelta(days=5):
        punti += 1
    return punti, motivi


def consiglia(gare, giri, adesso=None, quanti=QUANTI):
    """Fino a `quanti` gare adatte, dalla piu' adatta: [{...gara, punti, motivi, motivo (frase breve), molto}]. [] se nessuna lo e' davvero."""
    adesso = adesso or datetime.datetime.utcnow()
    cono = conosciuto(giri)
    visti, out = set(), []
    for e in gare:
        p, m = punteggio(e, cono, adesso)
        if p < SOGLIA:
            continue
        k = str(e.get("id", ""))
        if k in visti:
            continue
        visti.add(k)
        out.append(dict(e, punti=p, motivi=m, motivo=", ".join(m).capitalize() + ".", molto=p >= MOLTO))
    out.sort(key=lambda x: (-x["punti"], x["inizio_utc"]))
    return out[:quanti]
