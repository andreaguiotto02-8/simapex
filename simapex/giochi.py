# -*- coding: utf-8 -*-
"""I tre giochi (LMU, ACC, F1 25) e la divisione dei dati: ogni giro, setup, nota e sessione appartiene a UN gioco.

Il profilo da pilota (come guidi, punto debole, costanza) invece resta unico e vale in tutti i giochi (carriera.py).
Questo modulo non legge niente dal gioco: sono solo regole di assegnazione e una migrazione una tantum dei dati già salvati."""
import json
import os
import shutil
import time

LMU, ACC, F1 = "Le Mans Ultimate", "ACC", "F1 25"
GIOCHI = (LMU, ACC, F1)
BREVI = {LMU: "LMU", ACC: "ACC", F1: "F1 25"}
VERSIONE_DATI = 1
FILE_MIGRAZIONE = "giochi_migrazione.json"


def normalizza(x):
    """Nome completo del gioco da qualunque scrittura (LMU, lmu, Le Mans, acc, F1, F1 25...); '' se non si capisce."""
    t = str(x or "").strip().lower()
    if not t:
        return ""
    if t in ("lmu", "le mans ultimate", "le mans", "lemans") or t.startswith("le mans"):
        return LMU
    if t == "acc" or t.startswith("assetto corsa competizione"):
        return ACC
    if t in ("f1", "f1 25", "f1 2025", "f1_25") or t.startswith("f1 "):
        return F1
    return ""


def da_chiavi(auto, pista=None):
    """Il gioco dall'identificativo di auto o pista: LMU e F1 hanno un prefisso, ACC no. '' se mancano entrambi."""
    for v in (auto, pista):
        t = str(v or "").lower()
        if t.startswith("f1_"):
            return F1
        if t.startswith("lmu_"):
            return LMU
    return ACC if (auto or pista) else ""


def di(rec):
    """Il gioco di un record salvato (giro, nota, setup...). '' se non c'è modo di capirlo."""
    if not isinstance(rec, dict):
        return ""
    return normalizza(rec.get("gioco")) or da_chiavi(rec.get("auto"), rec.get("pista"))


def di_testo(testo):
    """Per voci scritte a mano (calendario): cerca parole che dicono il gioco; '' se non si capisce."""
    t = str(testo or "").lower()
    if "lmu_" in t or "le mans" in t or "hypercar" in t or "lmp2" in t or "lmgt3" in t or " lmu" in t or t.startswith("lmu"):
        return LMU
    if "f1_" in t or "f1 " in t or t.startswith("f1") or "formula" in t:
        return F1
    if "acc" in t.split() or "gt3" in t or "gt4" in t or "kunos" in t:
        return ACC
    return ""


def filtra(lista, gioco, chiave=di):
    """Solo gli elementi del gioco; senza gioco (o gioco sconosciuto) restano tutti."""
    g = normalizza(gioco)
    return [x for x in (lista or []) if chiave(x) == g] if g else list(lista or [])


# ---------------------------------------------------------------- migrazione dei dati già salvati
FILE_DA_COPIARE = ("stile.json", "giri_coach.json", "carriera.json", "corso.json", "commenti.json", "quaderno.json", "calendario.json",
                   "setup_squadra.json", "obiettivi.json", "radio_ai.jsonl", "radio_memoria.json", "impostazioni.json", "riepilogo.json")


def _leggi(percorso, vuoto):
    try:
        with open(percorso, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(vuoto)) else vuoto
    except Exception:
        return vuoto


def _scrivi(percorso, dati):
    with open(percorso + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    os.replace(percorso + ".tmp", percorso)


def stato_migrazione(cartella):
    return _leggi(os.path.join(cartella, FILE_MIGRAZIONE), {})


def _etichetta(lista, per_testo=None):
    """Aggiunge «gioco» a ogni elemento che non lo ha. Ritorna (modificata, assegnati, incerti)."""
    mod = ass = inc = 0
    for x in lista:
        if not isinstance(x, dict) or normalizza(x.get("gioco")):
            continue
        g = di(x) if per_testo is None else (per_testo(x) or "")
        if not g:
            g = LMU
            x["gioco_incerto"] = True
            inc += 1
        x["gioco"] = g
        ass += 1
        mod = 1
    return bool(mod), ass, inc


def migra(cartella, versione="", adesso=None):
    """Una sola volta: copia di sicurezza dei dati, poi ogni voce senza gioco riceve il suo (dalle auto e piste salvate).
    Se non si capisce, va a LMU e il numero finisce in «da_rivedere» (si legge nelle Novità). Non cancella e non sposta niente."""
    adesso = adesso or time.time()
    vecchio = stato_migrazione(cartella)
    if vecchio.get("dati") == VERSIONE_DATI and vecchio.get("copia") and os.path.isdir(os.path.join(cartella, vecchio["copia"])):
        return vecchio
    nome_copia = "copia_prima_della_divisione_giochi"
    cop = os.path.join(cartella, nome_copia)
    if not os.path.isdir(cop):
        os.makedirs(cop, exist_ok=True)
        for n in FILE_DA_COPIARE:
            p = os.path.join(cartella, n)
            if os.path.isfile(p):
                try:
                    shutil.copy2(p, os.path.join(cop, n))
                except OSError:
                    pass
    rep = {"dati": VERSIONE_DATI, "versione": versione, "ts": int(adesso), "copia": nome_copia, "assegnati": {}, "da_rivedere": 0, "visto": False}

    def lista(nome, per_testo=None, chiave=None):
        p = os.path.join(cartella, nome)
        if not os.path.isfile(p):
            return
        d = _leggi(p, [])
        mod, ass, inc = _etichetta(d, per_testo)
        if mod:
            _scrivi(p, d)
        rep["assegnati"][nome] = ass
        rep["da_rivedere"] += inc

    lista("stile.json")
    lista("giri_coach.json")
    lista("quaderno.json")
    lista("commenti.json")
    lista("calendario.json", per_testo=lambda x: di_testo((x.get("titolo") or "") + " " + (x.get("nota") or "")))
    rep["conteggi"] = {}
    for g in GIOCHI:
        rep["conteggi"][g] = len([x for x in _leggi(os.path.join(cartella, "stile.json"), []) if di(x) == g])
    _scrivi(os.path.join(cartella, FILE_MIGRAZIONE), rep)
    return rep


def segna_vista(cartella):
    """Otto ha letto la nota nelle Novità: non va riproposta."""
    d = stato_migrazione(cartella)
    if d and not d.get("visto"):
        d["visto"] = True
        _scrivi(os.path.join(cartella, FILE_MIGRAZIONE), d)


def nota_novita(cartella):
    """La riga da mostrare nelle Novità se qualcosa è stato assegnato a LMU senza esserne sicuri; '' altrimenti."""
    d = stato_migrazione(cartella)
    n = d.get("da_rivedere") or 0
    if n and not d.get("visto"):
        return ("I dati di prima sono stati divisi per gioco (con una copia di sicurezza). %d voci non dicevano il gioco: le ho messe in "
                "Le Mans Ultimate." % n)
    return ""
