# -*- coding: utf-8 -*-
"""q18: gare online anche per Le Mans Ultimate e F1 25.

Fonte: il calendario pubblico di SimGrid (la stessa pagina gia' letta per ACC) e la pagina pubblica di ogni campionato
(pista di ogni turno e classi). Niente accessi, niente login, niente trucchi: solo pagine aperte a tutti.
Le Mans Ultimate: il programma delle gare giornaliere del gioco (Race Control) e' dentro il gioco, non e' una pagina pubblica leggibile.
F1 25: il gioco non ha un programma pubblico delle gare online.
Low Fuel Motorsport: nessuna interfaccia pubblica documentata, quindi non usato."""
import datetime
import json
import os
import re
import time
import urllib.request

from . import calendario, giochi

OGNI_CAMPIONATO = 24 * 3600     # la pagina di un campionato si rilegge al massimo una volta al giorno
MAX_PAGINE_PER_VOLTA = 10       # mai decine di richieste insieme: le altre arrivano alla volta dopo
_ETICHETTA = re.compile(r'<span class="text-gray-400">\s*(LMU|F1 2025|F1 25)\s*-\s*(PC|Crossplay|PlayStation|Xbox)\s*</span>', re.I)
_ORGANIZZATORE = re.compile(r'<a class="text-gray-400"[^>]*>(.*?)</a>', re.S)
_ID = re.compile(r"/championships/(\d+)")
_TURNO = re.compile(r'<div class="schedule-date">.*?<time datetime="([^"]+)"[^>]*>.*?<div class="schedule-track">(.*?)</div>', re.S)
_CLASSE = re.compile(r'fa-shield-halved[^>]*></i>\s*([^<]+?)\s*</span>', re.S)
_SIGLA = {"LMU": giochi.LMU, "F1 2025": giochi.F1, "F1 25": giochi.F1}


def parse(html_testo):
    """Gare di Le Mans Ultimate e F1 25 dal calendario SimGrid: stessi campi di calendario.parse + gioco e id del campionato."""
    out = []
    for b in calendario._BLOCCO.findall(html_testo or ""):
        et, t, l = _ETICHETTA.search(b), calendario._TIME.search(b), calendario._LINK.search(b)
        if not (et and t and l):
            continue
        try:
            dt = datetime.datetime.strptime(t.group(1)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        org = _ORGANIZZATORE.search(b)
        nome = calendario._testo(l.group(2))
        organizz = calendario._testo(org.group(1)) if org else ""
        s = (nome + " " + organizz).upper()
        out.append({"gioco": _SIGLA[et.group(1).upper()],
                    "inizio_utc": dt.isoformat(), "quando": calendario._ora_italiana(dt).strftime("%Y-%m-%d %H:%M"),
                    "nome": nome, "link": "https://www.thesimgrid.com" + l.group(1), "id": _ID.search(l.group(1)).group(1),
                    "piattaforma": et.group(2).upper(), "organizzatore": organizz,
                    "italiana": any(k in s for k in calendario.ITALIANE)})
    return out


def parse_campionato(html_testo):
    """Pagina di un campionato: {'classi': [...], 'turni': {'2026-12-16T18:30': 'Azerbaijan Grand Prix'}} (orari UTC)."""
    t = html_testo or ""
    turni = {}
    for dt, pista in _TURNO.findall(t):
        p = calendario._testo(pista)
        if p:
            turni[dt[:16]] = p
    classi = []
    for c in _CLASSE.findall(t):
        c = calendario._testo(c)
        if c and c not in classi:
            classi.append(c)
    return {"classi": classi[:6], "turni": turni}


def _leggi(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Simapex"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3000000).decode("utf-8", "replace")


def _file(cartella, nome):
    return os.path.join(cartella, nome)


def _carica_json(p):
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def filtra(eventi, gioco, adesso=None, giorni=14):
    """Le gare di UN gioco nei prossimi giorni (solo PC/crossplay), italiane per prime, poi quelle nei tuoi orari."""
    adesso = adesso or datetime.datetime.utcnow()
    lim = adesso + datetime.timedelta(days=giorni)
    out = []
    for e in eventi:
        if e.get("gioco") != gioco or e.get("piattaforma") not in ("PC", "CROSSPLAY"):
            continue
        try:
            d = datetime.datetime.strptime(e["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        if adesso <= d <= lim:
            x = dict(e)
            x["etichetta"] = calendario.etichetta(e)
            out.append(x)
    out.sort(key=lambda x: (not x["italiana"], x["etichetta"] != "fattibile", x["inizio_utc"]))
    return out[:30]


def arricchisci(cartella, gare, ora=None, scarica=_leggi):
    """Aggiunge pista e classi a ogni gara dalla pagina del suo campionato (copia di un giorno, al massimo
    MAX_PAGINE_PER_VOLTA richieste alla volta). Se la rete non va si usa la copia che c'e'; se non c'e', la gara resta senza pista."""
    ora = ora or time.time()
    p = _file(cartella, "gare_campionati.json")
    cache = _carica_json(p)
    nuove, cambiato = 0, False
    for e in gare:
        c = cache.get(e["id"])
        if (not c or ora - c.get("t", 0) > OGNI_CAMPIONATO) and nuove < MAX_PAGINE_PER_VOLTA:
            nuove += 1
            try:
                d = parse_campionato(scarica(e["link"]))
                d["t"] = ora
                cache[e["id"]] = c = d
                cambiato = True
            except Exception:
                if not c:
                    cache[e["id"]] = c = {"classi": [], "turni": {}, "t": ora - OGNI_CAMPIONATO + 1800}   # riprova fra mezz'ora
                    cambiato = True
        c = c or {}
        e["classi"] = c.get("classi") or []
        e["pista"] = (c.get("turni") or {}).get(e["inizio_utc"][:16], "")
    if cambiato:
        try:
            for k in [k for k, v in cache.items() if ora - v.get("t", 0) > 14 * 24 * 3600]:
                del cache[k]
            os.makedirs(cartella, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
        except Exception:
            pass
    return gare


# ---- «sono iscritto»: SimGrid mostra gli iscritti solo a chi ha fatto il login, quindi lo dice Otto con un tocco ----
def iscritti(cartella):
    return _carica_json(_file(cartella, "gare_iscritto.json"))


def segna_iscritto(cartella, id_campionato, si):
    d = iscritti(cartella)
    if si:
        d[str(id_campionato)] = int(time.time())
    else:
        d.pop(str(id_campionato), None)
    os.makedirs(cartella, exist_ok=True)
    with open(_file(cartella, "gare_iscritto.json"), "w", encoding="utf-8") as f:
        json.dump(d, f)
    return d


def con_iscrizione(cartella, gare):
    isc = iscritti(cartella)
    for e in gare:
        e["iscritto"] = str(e.get("id", "")) in isc
    return gare
