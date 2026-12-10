# -*- coding: utf-8 -*-
"""Rotazione dei disegni dei circuiti, una per pista (q10).
La stessa su PC e telefono: si salva sul PC (rotazioni.json nella cartella dati) e nei dati privati
(pc/rotazioni.json), che il telefono legge e scrive anche fuori casa. Per ogni pista vince la modifica più recente."""
import json
import os
import threading
import time

FILE = "rotazioni.json"
ONLINE = "pc/rotazioni.json"
MAX_PISTE = 300
_LOCK = threading.Lock()


def gradi(v):
    """Un angolo qualsiasi portato fra 0 e 359 (intero)."""
    try:
        return int(round(float(v))) % 360
    except (TypeError, ValueError):
        return 0


def pulisci(d):
    """Solo voci valide: {pista: {"g": 0-359, "t": millisecondi}}."""
    piste = d.get("piste") if isinstance(d, dict) else None
    out = {}
    if isinstance(piste, dict):
        for k, v in list(piste.items())[:MAX_PISTE]:
            if not isinstance(k, str) or not k or len(k) > 120 or not isinstance(v, dict):
                continue
            t = v.get("t")
            if not isinstance(t, (int, float)) or isinstance(t, bool):
                t = 0
            out[k] = {"g": gradi(v.get("g")), "t": int(t)}
    return {"piste": out}


def unisci(a, b):
    """Per ogni pista tiene la rotazione cambiata per ultima."""
    a, b = pulisci(a), pulisci(b)
    out = dict(a["piste"])
    for k, v in b["piste"].items():
        if k not in out or v["t"] > out[k]["t"]:
            out[k] = v
    return {"piste": out}


def leggi(cartella):
    try:
        with open(os.path.join(cartella, FILE), encoding="utf-8") as f:
            return pulisci(json.load(f))
    except (OSError, ValueError):
        return {"piste": {}}


def scrivi(cartella, d):
    d = pulisci(d)
    p = os.path.join(cartella, FILE)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)
    return d


def imposta(cartella, pista, g, t=None):
    """Cambia la rotazione di una pista (dal PC o dal telefono collegato in casa)."""
    with _LOCK:
        d = leggi(cartella)
        d["piste"][str(pista)[:120]] = {"g": gradi(g), "t": int(t or time.time() * 1000)}
        return scrivi(cartella, d)


def sincronizza(cartella, testo_online):
    """Unisce le rotazioni del PC con quelle online. Ritorna (unite, testo da scrivere online oppure None se uguale)."""
    try:
        online = pulisci(json.loads(testo_online)) if testo_online else {"piste": {}}
    except ValueError:
        online = {"piste": {}}
    with _LOCK:
        unite = unisci(leggi(cartella), online)
        scrivi(cartella, unite)
    if unite == online:
        return unite, None
    return unite, json.dumps(unite, ensure_ascii=False, separators=(",", ":"))
