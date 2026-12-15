# -*- coding: utf-8 -*-
"""0.90.0 (q21): cruscotto di guida personalizzabile.

Qui si salva SOLO la scelta di Otto (quali riquadri, dove, quanto grandi, colori), un cruscotto per gioco con piu' versioni
(«Gara», «Prove», ...). Non tocca mai i dati del gioco e non gira mentre si guida: si legge e si scrive solo quando
Otto apre la schermata o sceglie una versione. Il disegno vero e le preimpostazioni stanno in web/cruscotto.js.
"""
import json
import os
import threading
import time

FILE = "cruscotto.json"
GIOCHI = ("Le Mans Ultimate", "ACC", "F1 25")
COLONNE, RIGHE = 12, 12
# stessi nomi di web/cruscotto.js (un test li confronta)
RIQUADRI = ("gomme", "marcia", "velocita", "giri", "pedali", "tempi", "delta", "mappa", "carburante", "posizione", "meteo", "freni")
TEMI = ("std", "alto", "chiaro", "giallo")
MAX_VERSIONI = 6
SCALA_MIN, SCALA_MAX = 0.7, 1.6
_blocco = threading.Lock()


def _percorso(cartella):
    return os.path.join(cartella, FILE)


def pulisci_versione(v):
    """Una versione di cruscotto controllata e con numeri nei limiti. None se non e' una versione.
    Senza «riquadri» (la salva il telefono: solo numeri e colori) vale la disposizione della preimpostata con quel nome."""
    if not isinstance(v, dict):
        return None
    ris = None
    if isinstance(v.get("riquadri"), list):
        visti, ris = set(), []
        for r in v["riquadri"]:
            if not isinstance(r, dict) or r.get("id") not in RIQUADRI or r["id"] in visti:
                continue
            try:
                x, y, w, h = (int(r.get(k)) for k in ("x", "y", "w", "h"))
            except (TypeError, ValueError):
                continue
            w, h = max(1, min(COLONNE, w)), max(1, min(RIGHE, h))
            x, y = max(1, min(COLONNE - w + 1, x)), max(1, min(RIGHE - h + 1, y))
            visti.add(r["id"])
            ris.append({"id": r["id"], "x": x, "y": y, "w": w, "h": h})
    try:
        scala = max(SCALA_MIN, min(SCALA_MAX, float(v.get("scala", 1))))
    except (TypeError, ValueError):
        scala = 1.0
    tema = v.get("tema") if v.get("tema") in TEMI else "std"
    out = {"scala": round(scala, 2), "tema": tema, "blocco": bool(v.get("blocco", True))}
    if ris is not None:
        out["riquadri"] = ris
    return out


def _nome(n):
    n = " ".join(str(n or "").split())[:20]
    return n


def carica(cartella):
    """Lo stato salvato: per gioco la versione attiva (anche solo il nome di una preimpostata mai modificata) e le versioni modificate."""
    try:
        with open(_percorso(cartella), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    ris = {}
    for g in GIOCHI:
        e = (d.get("giochi") or {}).get(g)
        if not isinstance(e, dict):
            continue
        vs = {}
        for n, v in list((e.get("versioni") or {}).items())[:MAX_VERSIONI]:
            n, v = _nome(n), pulisci_versione(v)
            if n and v is not None:
                vs[n] = v
        ris[g] = {"attiva": _nome(e.get("attiva")), "versioni": vs}
    try:
        rev = int(d.get("rev") or 0)
    except (TypeError, ValueError):
        rev = 0
    return {"giochi": ris, "rev": rev}


def _scrivi(cartella, d):
    p = _percorso(cartella)
    tmp = "%s.%d.tmp" % (p, threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    for _ in range(40):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.025)
    os.replace(tmp, p)


def applica(cartella, c):
    """Una modifica chiesta dalla schermata o dal telefono. Restituisce lo stato nuovo, o None se la richiesta non e' valida.
    c: {gioco, versione, dati[, attiva]} salva una versione (e la sceglie se attiva=True o se non ce n'era una);
       {gioco, attiva: nome} sceglie la versione (anche una preimpostata mai modificata);
       {gioco, togli: nome} dimentica la versione modificata: la pagina torna alla preimpostata con quel nome."""
    if not isinstance(c, dict) or c.get("gioco") not in GIOCHI:
        return None
    with _blocco:
        d = carica(cartella)
        e = d["giochi"].setdefault(c["gioco"], {"attiva": "", "versioni": {}})
        if "dati" in c:
            n, v = _nome(c.get("versione")), pulisci_versione(c.get("dati"))
            if not n or v is None:
                return None
            if n not in e["versioni"] and len(e["versioni"]) >= MAX_VERSIONI:
                return None
            e["versioni"][n] = v
            if c.get("attiva") or not e["attiva"]:
                e["attiva"] = n
        elif c.get("attiva") is not None:
            n = _nome(c.get("attiva"))
            if not n:
                return None
            e["attiva"] = n
        elif c.get("togli") is not None:
            e["versioni"].pop(_nome(c.get("togli")), None)
        else:
            return None
        d["rev"] += 1
        _scrivi(cartella, d)
        return d
