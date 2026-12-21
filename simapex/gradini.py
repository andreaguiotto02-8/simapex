# -*- coding: utf-8 -*-
"""t01 - La scuola a 5 gradini. Il coach sceglie il gradino dai punteggi (punteggi.py) e da' UN solo focus per sessione.
Si sale quando i numeri lo dicono (porte qui sotto), mai prima; un brutto giorno non fa scendere."""
from . import punteggi

GRADINI = [
    {"n": 1, "nome": "Hardware e visuale", "cosa": "Sedile, volante, campo visivo e pedali a posto; qualche giro pulito senza cambiare niente.",
     "porta": "5 giri in una sessione"},
    {"n": 2, "nome": "Riferimenti e costanza", "cosa": "Gli stessi punti di staccata e di gas a ogni giro, tempi regolari.",
     "porta": "Costanza 65 o più, in almeno 2 sessioni"},
    {"n": 3, "nome": "Pedali", "cosa": "Freno al 100% subito, trail braking (rilascio dolce mentre giri), gas progressivo in uscita.",
     "porta": "Frenata 70 e Trail braking 50"},
    {"n": 4, "nome": "Bilanciamento e trasferimento di carico", "cosa": "Sentire dove va il peso (frenata, curva, uscita) e dire all'ingegnere sottosterzo e sovrasterzo.",
     "porta": "6 sessioni e Gestione gomme 60 (se misurata)"},
    {"n": 5, "nome": "Gara", "cosa": "Gomme, traffico e, in LMU, le altre classi (multiclasse).", "porta": "Ultimo gradino"},
]
# punteggio -> tipi di consiglio della radio che ne parlano (chiavi senza numero, come in app.js)
TIPI = {
    "frenata": ("blocco", "presto", "tardi", "frenata"),
    "trail": ("lento", "trail"),
    "costanza": ("costanza", "regolari"),
    "gas": ("gas", "pattina"),
    "gomme": ("gomme", "gomma"),
    "racecraft": ("traffico", "sorpasso", "racecraft"),
    "base": (),
    "bilanciamento": ("sottosterzo", "sovrasterzo"),
}
FOCUS_TESTO = {
    "base": "Oggi solo guida: 5 giri puliti, stesso ritmo, senza cambiare niente.",
    "costanza": "Cinque giri puliti di fila entro mezzo secondo: stessi punti di staccata a ogni giro.",
    "frenata": "Freno al 100% subito all'inizio, poi alleggerisci: nessun bloccaggio.",
    "trail": "Rilascia il freno piano mentre giri in curva (trail braking).",
    "gas": "Gas progressivo in uscita: apri piano, solo con il volante quasi dritto.",
    "bilanciamento": "Una sola curva: senti dove va il peso e segnala sottosterzo o sovrasterzo con i tasti.",
    "gomme": "Passo costante per tutto il run: non spingere i primi giri, le gomme devono arrivare in fondo.",
    "racecraft": "In gara: giri puliti nel traffico, passa solo dove c'e' spazio, senza bloccare.",
}


def _porta(n, att, n_sess, n_puliti):
    if n == 1:
        return n_puliti >= 5
    if n == 2:
        return (att.get("costanza") or 0) >= 65 and n_sess >= 2
    if n == 3:
        return (att.get("frenata") or 0) >= 70 and (att.get("trail") or 0) >= 50
    if n == 4:
        return n_sess >= 6 and (att.get("gomme") is None or att["gomme"] >= 60)
    return False


def gradino_dai_dati(att, n_sess, n_puliti, minimo=1):
    """Il primo gradino la cui porta non e' ancora aperta (mai sotto `minimo`: non si scende)."""
    n = 1
    while n < 5 and _porta(n, att, n_sess, n_puliti):
        n += 1
    return max(n, minimo)


def _peggiore(att, chiavi):
    """La chiave col punteggio piu' basso; non misurato = da misurare prima (vale -1)."""
    return min(chiavi, key=lambda k: -1 if att.get(k) is None else att[k])


def focus_per(n, att):
    k = {1: "base", 2: "costanza", 3: _peggiore(att, ("frenata", "trail")), 4: "bilanciamento", 5: _peggiore(att, ("gomme", "racecraft"))}[n]
    if n == 3 and (att.get("frenata") or 0) >= 70 and (att.get("trail") or 0) >= 50:
        k = "gas"
    g = GRADINI[n - 1]
    return {"k": k, "gradino": n, "nome_gradino": g["nome"], "testo": FOCUS_TESTO[k], "tipi": list(TIPI[k]),
            "voce": "Focus di oggi: " + FOCUS_TESTO[k][0].lower() + FOCUS_TESTO[k][1:]}


def costruisci(storico, minimo=1):
    """Tutto per lo schermo: gradino, focus, punteggi. `storico` = lista di sessioni di punteggi.aggiorna()."""
    att = punteggi.attuali(storico)
    n_puliti = max([x.get("giri") or 0 for x in storico] or [0])
    n = gradino_dai_dati(att, len(storico), n_puliti, minimo)
    return {"ok": True, "gradino": n, "gradini": [dict(g, fatto=g["n"] < n, ora=g["n"] == n) for g in GRADINI],
            "focus": focus_per(n, att), "punti": punteggi.punti(storico), "sessioni": len(storico)}
