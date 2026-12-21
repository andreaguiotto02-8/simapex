# -*- coding: utf-8 -*-
"""t01 - Punteggi da 0 a 100 (Frenata, Trail braking, Costanza, Gestione gomme, Racecraft) e scuola a 5 gradini.

Solo conti sui giri gia' salvati (registro dello stile), a fine sessione o quando si apre la schermata: niente letture dal gioco, niente IA.
Un punteggio manca (None, «serve ...») quando i giri non bastano: mai inventato. Lo storico per sessione resta in punteggi.json."""
import json
import os
import statistics
import time

NOMI = {"frenata": "Frenata", "trail": "Trail braking", "costanza": "Costanza", "gomme": "Gestione gomme", "racecraft": "Racecraft"}
ORDINE = ("frenata", "trail", "costanza", "gomme", "racecraft")
COME = {      # UNA riga ciascuno: come si calcola
    "frenata": "70% giri senza bloccaggi + 30% giri in cui premi il freno a fondo (almeno 95%).",
    "trail": "Quanta frenata fai con il volante già girato (trail braking): 35% della frenata = 100.",
    "costanza": "100 meno 25 per ogni 1% di distanza media dei tuoi giri puliti dal giro migliore della sessione.",
    "gomme": "Quanto cala il passo dai primi agli ultimi giri puliti di un run di 5 o più giri: calo dell'1,5% = 0.",
    "racecraft": "Metà dalle posizioni guadagnate in gara (50 = stessa posizione, ±10 a posizione), metà dai giri senza bloccaggi nel traffico.",
}
SERVE = {
    "frenata": "servono 3 giri con i dati della frenata",
    "trail": "servono 3 giri con staccate",
    "costanza": "servono 3 giri puliti in una sessione",
    "gomme": "serve un run di almeno 5 giri puliti",
    "racecraft": "serve una sessione con altre auto in pista (posizione)",
}
PULITO = 1.07           # un giro e' pulito se entro il 107% del migliore della sessione
TRAIL_BUONO = 0.35
FILE = "punteggi.json"
PAUSA_SESSIONE = 1800   # mezz'ora senza giri = un'altra sessione
ULTIME = 3              # il punteggio di adesso e' la media delle ultime 3 sessioni che lo misurano
MAX_SESSIONI = 120


def _clip(x):
    return int(max(0, min(100, round(x))))


def sessioni(giri):
    """Divide i giri (in ordine) in sessioni: cambia auto o pista, o piu' di mezz'ora senza giri."""
    out, cur = [], []
    for g in sorted(giri or [], key=lambda x: x.get("ts") or 0):
        if not g.get("tempo_ms"):
            continue
        if cur and (g.get("auto") != cur[-1].get("auto") or g.get("pista") != cur[-1].get("pista")
                    or (g.get("ts") or 0) - (cur[-1].get("ts") or 0) > PAUSA_SESSIONE):
            out.append(cur)
            cur = []
        cur.append(g)
    if cur:
        out.append(cur)
    return out


def punteggio_sessione(sess):
    return punteggi_sessione(sess)


def punteggi_sessione(sess):
    """{chiave: 0-100 o None} per una sessione di giri."""
    p = {k: None for k in ORDINE}
    if not sess:
        return p
    mig = min(g["tempo_ms"] for g in sess)
    puliti = [g for g in sess if g["tempo_ms"] <= mig * PULITO]
    con_freno = [g for g in sess if g.get("freno_max") is not None]
    if len(con_freno) >= 3:
        senza = sum(1 for g in con_freno if not g.get("blocchi")) / float(len(con_freno))
        pieno = sum(1 for g in con_freno if (g.get("freno_max") or 0) >= 0.95) / float(len(con_freno))
        p["frenata"] = _clip(100 * (0.7 * senza + 0.3 * pieno))
    tr = [g["frenata_con_sterzo"] for g in sess if g.get("frenata_con_sterzo") is not None and (g.get("tempo_in_frenata") or 0) > 0]
    if len(tr) >= 3:
        p["trail"] = _clip(100 * statistics.mean(tr) / TRAIL_BUONO)
    if len(puliti) >= 3:
        scarto = statistics.mean((g["tempo_ms"] - mig) * 100.0 / mig for g in puliti)
        p["costanza"] = _clip(100 - 25 * scarto)
    if len(puliti) >= 5:
        a = statistics.mean(g["tempo_ms"] for g in puliti[:2])
        b = statistics.mean(g["tempo_ms"] for g in puliti[-2:])
        calo = max(0.0, (b - a) * 100.0 / a)
        p["gomme"] = _clip(100 - 100 * calo / 1.5)
    pos = [g.get("pos") for g in sess if isinstance(g.get("pos"), (int, float)) and g.get("pos") > 0]
    if len(pos) >= 3 and max(pos) > 1:
        guad = max(-5, min(5, pos[0] - pos[-1]))
        senza = sum(1 for g in sess if not g.get("blocchi")) / float(len(sess))
        p["racecraft"] = _clip(0.5 * (50 + 10 * guad) + 0.5 * 100 * senza)
    return p


# ---------------------------------------------------------------- storico su file
def _leggi(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _scrivi(cartella, d):
    try:
        os.makedirs(cartella, exist_ok=True)
        p = os.path.join(cartella, FILE)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def aggiorna(cartella, gioco, giri):
    """Ricalcola le sessioni dei giri salvati di quel gioco e le unisce allo storico (id = ts del primo giro: mai doppie, mai perse).
    Ritorna la lista dello storico del gioco."""
    tutto = _leggi(cartella)
    storico = {x["id"]: x for x in tutto.get(gioco) or [] if isinstance(x, dict) and "id" in x}
    cambiato = False
    for s in sessioni(giri):
        if len(s) < 3:
            continue
        i = int(s[0].get("ts") or 0)
        nuovo = {"id": i, "ts": int(s[-1].get("ts") or 0), "giri": len(s), "pista": s[0].get("pista"), "auto": s[0].get("auto"),
                 "p": punteggi_sessione(s)}
        if storico.get(i) != nuovo:
            storico[i] = nuovo
            cambiato = True
    lista = sorted(storico.values(), key=lambda x: x["id"])[-MAX_SESSIONI:]
    if cambiato:
        tutto[gioco] = lista
        _scrivi(cartella, tutto)
    return lista


def attuali(storico):
    """Punteggio di adesso = media delle ultime 3 sessioni che lo misurano. None se mai misurato."""
    out = {}
    for k in ORDINE:
        v = [x["p"].get(k) for x in storico if x.get("p", {}).get(k) is not None][-ULTIME:]
        out[k] = _clip(statistics.mean(v)) if v else None
    return out


def andamento(storico, k):
    """I punteggi di quel tipo, sessione dopo sessione (solo dove misurati), al massimo gli ultimi 20."""
    return [x["p"][k] for x in storico if x.get("p", {}).get(k) is not None][-20:]


def punti(storico):
    """Elenco per lo schermo: nome, punteggio, spiegazione in una riga, andamento."""
    att = attuali(storico)
    out = []
    for k in ORDINE:
        a = andamento(storico, k)
        out.append({"k": k, "nome": NOMI[k], "p": att[k], "come": COME[k], "serve": None if att[k] is not None else SERVE[k],
                    "andamento": a, "diff": (a[-1] - a[0]) if len(a) >= 2 else None})
    return out


def gradino_salvato(cartella, gioco):
    try:
        return int((_leggi(cartella).get("_gradino") or {}).get(gioco) or 1)
    except (TypeError, ValueError):
        return 1


def salva_gradino(cartella, gioco, n):
    tutto = _leggi(cartella)
    g = tutto.get("_gradino") if isinstance(tutto.get("_gradino"), dict) else {}
    if g.get(gioco, 1) != n:
        g[gioco] = n
        tutto["_gradino"] = g
        _scrivi(cartella, tutto)
