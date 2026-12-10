# -*- coding: utf-8 -*-
"""Le classi di auto di ogni gioco (Piste divise per classe, richiesta di Otto del 10/12).

LMU: Hypercar, LMP2, LMP3, LMGT3, GTE. ACC: GT3, GT4, GT2, Cup e trofei, TCX. F1: F1 25, F1 26.
La classe si prende da quella letta dal gioco (LMU la dice, F1 dal formato dei dati); se manca, dal nome dell'auto.
Se non si capisce va in «Altre»: non si indovina mai. Niente qui legge dal gioco: sono solo regole sui dati salvati.
La stessa regola è copiata nella pagina del telefono (classeDi in telefono/index.html) per i pacchetti vecchi."""
import json
import os
import re
import shutil
import time

from . import giochi

ALTRE = "Altre"
CLASSI = {giochi.LMU: ["Hypercar", "LMP2", "LMP3", "LMGT3", "GTE"],
          giochi.ACC: ["GT3", "GT4", "GT2", "Cup e trofei", "TCX"],
          giochi.F1: ["F1 25", "F1 26"]}
# squadre di F1 25 (f1.SQUADRE): con queste il giro è di F1 25 anche se il gioco non ha detto il formato
SQUADRE_F1_25 = ("mercedes", "ferrari", "red_bull", "williams", "aston_martin", "alpine", "racing_bulls", "haas", "mclaren",
                 "sauber", "generica", "personalizzata")
IPER = ("499p", "963", "9x8", "gr010", "v_series", "vseries", "valkyrie", "sc63", "a424", "m_hybrid", "hybrid_v8", "tipo_6",
        "vanwall", "glickenhaus", "scg_007", "007_lmh", "hypercar", "lmh", "lmdh")
GTE = ("gte", "corvette_c8r", "c8_r", "911_rsr", "rsr_19", "vantage_amr")
LMP3 = ("lmp3", "js_p3", "duqueine", "ginetta_g61")
GT3_ACC = ("jaguar_g3", "gallardo_rex", "audi_r8_lms", "bmw_m6", "mclaren_650s", "mclaren_720s", "honda_nsx", "lexus_rc_f",
           "amr_v8_vantage", "amr_v12_vantage", "bentley_continental", "nissan_gt_r", "mercedes_amg_gt3", "ferrari_488",
           "ferrari_296", "huracan_gt3", "porsche_991", "porsche_992", "ford_mustang", "bmw_m4_gt3")


def _t(x):
    return re.sub(r"[^a-z0-9]+", "_", str(x or "").lower()).strip("_")


def _da_testo(gioco, t):
    """La classe da un testo già pulito (nome auto o classe letta); '' se non si capisce."""
    if not t:
        return ""
    if gioco == giochi.F1:
        if re.search(r"(^|_)(f1_)?26($|_)|2026", t):
            return "F1 26"
        if re.search(r"(^|_)(f1_)?25($|_)|2025", t):
            return "F1 25"
        return ""
    if gioco == giochi.ACC:
        if "gt4" in t:
            return "GT4"
        if "gt2" in t or "porsche_935" in t:
            return "GT2"
        if "cup" in t or "challenge" in t or re.search(r"(^|_)st($|_)", t) or "st_evo" in t:
            return "Cup e trofei"
        if "m2_cs" in t or "tcx" in t:
            return "TCX"
        if "gt3" in t or any(k in t for k in GT3_ACC):
            return "GT3"
        return ""
    if gioco == giochi.LMU:
        if "gt3" in t:
            return "LMGT3"
        if "lmp2" in t or "oreca" in t:
            return "LMP2"
        if any(k in t for k in LMP3):
            return "LMP3"
        if any(k in t for k in GTE):
            return "GTE"
        if t in ("hyper", "hy") or any(k in t for k in IPER):
            return "Hypercar"
    return ""


def sicura(rec):
    """(classe, sicura): sicura=False vuol dire «Altre» perché non si capisce."""
    if not isinstance(rec, dict):
        return ALTRE, False
    gioco = giochi.di(rec)
    c = str(rec.get("classe") or "")
    if c in CLASSI.get(gioco, []):
        return c, True
    for testo in (c, rec.get("auto"), rec.get("nome_auto")):
        k = _da_testo(gioco, _t(testo))
        if k:
            return k, True
    if gioco == giochi.F1:
        squadra = _t(rec.get("auto"))
        squadra = squadra[3:] if squadra.startswith("f1_") else squadra
        if squadra in SQUADRE_F1_25:      # tutti i dati F1 visti finora sono del formato 2025 (diagnostica dell'8/12)
            return "F1 25", True
    return ALTRE, False


def di(rec):
    return sicura(rec)[0]


def ordine(gioco):
    return list(CLASSI.get(giochi.normalizza(gioco), [])) + [ALTRE]


# ---------------------------------------------------------------- assegnazione dei giri già salvati (una volta sola)
FILE_MIGRAZIONE = "classi_migrazione.json"
COPIA = "copia_prima_delle_classi"
VERSIONE_DATI = 1


def _leggi(p, vuoto):
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(vuoto)) else vuoto
    except Exception:
        return vuoto


def _scrivi(p, d, indent=None):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=indent)
    os.replace(p + ".tmp", p)


def stato_migrazione(cartella):
    return _leggi(os.path.join(cartella, FILE_MIGRAZIONE), {})


def migra(cartella, versione="", adesso=None):
    """Copia di sicurezza di stile.json, poi a ogni giro senza classe si scrive quella sicura (si AGGIUNGE un campo, non si
    toglie niente). I giri incerti restano senza: si vedono in «Altre» e le auto finiscono nella nota delle Novità."""
    vecchio = stato_migrazione(cartella)
    if vecchio.get("dati") == VERSIONE_DATI:
        return vecchio
    p = os.path.join(cartella, "stile.json")
    cop = os.path.join(cartella, COPIA)
    if os.path.isfile(p) and not os.path.isdir(cop):
        os.makedirs(cop, exist_ok=True)
        shutil.copy2(p, os.path.join(cop, "stile.json"))
    giri = _leggi(p, [])
    assegnati, incerte = 0, {}
    for g in giri:
        if not isinstance(g, dict) or g.get("classe"):
            continue
        c, ok = sicura(g)
        if ok:
            g["classe"] = c
            assegnati += 1
        else:
            nome = str(g.get("nome_auto") or g.get("auto") or "?")
            k = (giochi.di(g), nome)
            incerte[k] = incerte.get(k, 0) + 1
    if assegnati:
        _scrivi(p, giri)
    rep = {"dati": VERSIONE_DATI, "versione": versione, "ts": int(adesso or time.time()), "copia": COPIA if os.path.isdir(cop) else "",
           "assegnati": assegnati, "giri_altre": sum(incerte.values()),
           "auto_altre": [{"gioco": g, "auto": a, "giri": n} for (g, a), n in sorted(incerte.items())][:10], "visto": False}
    _scrivi(os.path.join(cartella, FILE_MIGRAZIONE), rep, indent=1)
    return rep


def segna_vista(cartella):
    d = stato_migrazione(cartella)
    if d and not d.get("visto"):
        d["visto"] = True
        _scrivi(os.path.join(cartella, FILE_MIGRAZIONE), d, indent=1)


def _bello(a):
    a = re.sub(r"^(lmu|f1)_", "", str(a or ""))
    return a.replace("_", " ").strip()


def nota_novita(cartella):
    """Riga per le Novità se qualche auto non diceva la classe; '' altrimenti."""
    d = stato_migrazione(cartella)
    auto = d.get("auto_altre") or []
    if not auto or d.get("visto"):
        return ""
    nomi = ", ".join("%s (%s)" % (_bello(x["auto"]), giochi.BREVI.get(x["gioco"], x["gioco"])) for x in auto[:4])
    return ("Piste divise per classe di auto (con una copia di sicurezza dei dati). Non ho capito la classe di %d auto: "
            "le trovi in «Altre». %s." % (len(auto), nomi))
