# -*- coding: utf-8 -*-
"""q29b: un obiettivo di tempo per ogni pista e auto («-0,5 s a Spa»), con i progressi sessione dopo sessione.

Realistico e a gradini, come gli obiettivi di q11: si crea dal giro migliore vero; quando e' raggiunto ne nasce uno nuovo, piu' alto.
MAI facilitato da solo (Otto, 14/12): se non si raggiunge resta com'e', non scende. Se per la pista c'e' il foglio della community
(Le Mans Ultimate, q17) l'obiettivo puo' essere «arrivare alla fascia successiva» con il tempo che serve, ma solo se e' vicino:
altrimenti si fa un passo alla volta verso quella fascia. Solo conti sui giri salvati e su un piccolo file nei dati privati."""
import json
import os
import threading
import time

from . import livelli, report
from .telemetria import formatta_tempo

PASSO_PCT = 0.4                 # un gradino = 0,4% del giro (0,55 s su 2:17, 0,38 s su 1:35)
PASSO_MIN, PASSO_MAX = 200, 1500
MIN_GIRI = 3                    # giri validi per cominciare
FASCIA_VICINA = 3               # la fascia e' «vicina» se mancano al massimo 3 gradini
_lock = threading.Lock()


def _file(cartella):
    return os.path.join(cartella, "obiettivi_tempo.json")


def carica(cartella):
    try:
        with open(_file(cartella), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def salva(cartella, d):
    try:
        tmp = _file(cartella) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, _file(cartella))
    except OSError:
        pass


def passo_ms(best):
    return max(PASSO_MIN, min(PASSO_MAX, int(round(best * PASSO_PCT / 100.0 / 100.0)) * 100))


def _sec(ms):
    return ("%.1f" % (abs(ms) / 1000.0)).replace(".", ",")


def nuovo(best, fascia=None, ora=None):
    """L'obiettivo successivo dal giro migliore `best` (ms). `fascia` = livelli.fascia_successiva(...) o None."""
    passo = passo_ms(best)
    o = {"da_ms": best, "creato": int(ora or time.time()), "passo_ms": passo}
    if fascia and 0 < best - fascia["tempo_ms"] <= passo * FASCIA_VICINA:
        o.update(target_ms=fascia["tempo_ms"], tipo="fascia", fascia=fascia["prossima"], da_fascia=fascia["ora"])
    else:
        o.update(target_ms=best - passo, tipo="passo")
        if fascia:
            o.update(verso=fascia["prossima"], verso_ms=fascia["tempo_ms"])
    return o


def giri_validi(giri, auto, pista):
    return sorted((g for g in giri if g.get("auto") == auto and g.get("pista") == pista and g.get("tempo_ms") and g.get("valido", True)),
                  key=lambda g: g.get("ts") or 0)


def progressi(validi, massimo=12):
    """Il giro migliore di ogni sessione, dalle piu' vecchie alle piu' recenti: [{ts, ms}]."""
    sess = report.tutte_le_sessioni(validi)
    out = [{"ts": s[0].get("ts") or 0, "ms": min(g["tempo_ms"] for g in s)} for s in reversed(sess)]
    return out[-massimo:]


def testo_obiettivo(o, best, nome_pista=""):
    """«-0,5 s a Spa: da 2:17.4 a 2:16.9» oppure «Arrivare in fascia Good: 1:35.020 (-0,6 s)»."""
    dove = (" a " + nome_pista) if nome_pista else ""
    manca = best - o["target_ms"]
    if o.get("tipo") == "fascia":
        return "Arrivare alla fascia %s%s: serve %s (%s s meno del tuo migliore)." % (o["fascia"], dove, formatta_tempo(o["target_ms"]), _sec(manca))
    t = "-%s s%s: da %s a %s." % (_sec(o["passo_ms"]), dove, formatta_tempo(o["da_ms"]), formatta_tempo(o["target_ms"]))
    if o.get("verso"):
        t += " Poi verso la fascia %s (%s)." % (o["verso"], formatta_tempo(o["verso_ms"]))
    return t


def stato(cartella, giri, auto, pista, dati_community=None, classe="", nome_pista="", ora=None, scrivi=True):
    """Lo stato dell'obiettivo di questa pista e auto, e lo aggiorna: raggiunto -> ne nasce uno nuovo (piu' alto). None se i giri validi sono pochi.
    {obiettivo, target_ms, best_ms, manca_ms, testo, progressi, raggiunto_ora (se appena raggiunto), raggiunti}"""
    validi = giri_validi(giri, auto, pista)
    if len(validi) < MIN_GIRI:
        return None
    best = min(g["tempo_ms"] for g in validi)
    k = "%s|%s" % (auto, pista)
    with _lock:
        d = carica(cartella)
        v = d.get(k) or {}
        o = v.get("obiettivo")
        esisteva = bool(o)
        raggiunto = None
        cambiato = False
        fascia = livelli.fascia_successiva(dati_community, pista, classe, auto, best) if dati_community and str(pista).startswith("lmu_") else None
        if o and best <= o["target_ms"]:
            raggiunto = {"ms": best, "target_ms": o["target_ms"], "ts": int(ora or time.time()), "tipo": o.get("tipo")}
            v["raggiunti"] = (v.get("raggiunti") or [])[-19:] + [raggiunto]
            o = None
            cambiato = True
        if not o:
            o = nuovo(best, fascia, ora)
            cambiato = True
        elif fascia and o.get("tipo") == "passo" and (o.get("verso") != fascia["prossima"]):
            o["verso"], o["verso_ms"] = fascia["prossima"], fascia["tempo_ms"]       # cambia solo la scritta «poi verso», mai il tempo da fare
            cambiato = True
        v["obiettivo"] = o
        v["nome_pista"] = nome_pista or v.get("nome_pista") or ""
        d[k] = v
        if cambiato and (scrivi or not esisteva):      # guardare la pagina non consuma un «raggiunto»: lo scrive solo la fine sessione
            salva(cartella, d)
    return {"auto": auto, "pista": pista, "obiettivo": o, "target_ms": o["target_ms"], "best_ms": best, "manca_ms": best - o["target_ms"],
            "testo": testo_obiettivo(o, best, nome_pista), "progressi": progressi(validi), "raggiunto_ora": raggiunto,
            "raggiunti": len(v.get("raggiunti") or []), "giri": len(validi)}


def lista(cartella, giri, dati_community=None, massimo=12, scrivi=True):
    """Tutte le combinazioni auto+pista con abbastanza giri, dalla piu' recente. Per la pagina «Obiettivi di tempo»."""
    viste, out = {}, []
    for g in reversed(giri):
        k = (g.get("auto"), g.get("pista"))
        if k[0] and k[1] and k not in viste:
            viste[k] = g
    for (auto, pista), g in list(viste.items())[:massimo * 2]:
        try:
            s = stato(cartella, giri, auto, pista, dati_community, g.get("classe") or "", g.get("nome_pista") or pista, scrivi=scrivi)
        except Exception:
            s = None
        if s:
            s.update(nome_auto=g.get("nome_auto") or auto, nome_pista=g.get("nome_pista") or pista, gioco=g.get("gioco") or "ACC", ts=g.get("ts") or 0)
            out.append(s)
        if len(out) >= massimo:
            break
    return out


def frase_sessione(s, prima_best=None):
    """Per il riassunto dopo la sessione: {"testo", "fatto"} sull'obiettivo di questa pista."""
    if not s:
        return None
    if s.get("raggiunto_ora"):
        return {"fatto": True, "testo": "Obiettivo raggiunto: %s. Nuovo obiettivo: %s" % (formatta_tempo(s["raggiunto_ora"]["ms"]), s["testo"])}
    if s["manca_ms"] <= 150:
        return {"fatto": False, "testo": "Obiettivo di tempo quasi preso: ti mancano %s secondi per %s." % (_sec(s["manca_ms"]), formatta_tempo(s["target_ms"]))}
    return {"fatto": False, "testo": "Obiettivo di tempo: ti mancano %s secondi per %s." % (_sec(s["manca_ms"]), formatta_tempo(s["target_ms"]))}
