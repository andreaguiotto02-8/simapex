# -*- coding: utf-8 -*-
"""Corso hypercar Le Mans Ultimate: lezioni numerate, ognuna con un criterio misurato dai giri veri.
Qui si tengono anche il nome del setup e i commenti, sempre con gioco, auto, pista, sessione e lezione."""
import json
import os
import time

from . import analisi

GIOCO = "Le Mans Ultimate"
PAUSA_SESSIONE_S = 1200

LEZIONI = [
    {"id": "giro", "titolo": "Prendi confidenza", "obiettivo": "Finire giri interi senza uscire di pista.",
     "fare": "5 giri a Le Mans con la hypercar, al 90%: guarda dove va la pista.", "criterio": "5 giri validi entro il 7% del tuo migliore.", "giri": 5},
    {"id": "frenata", "titolo": "Punti di frenata", "obiettivo": "Frenare sempre nello stesso punto.",
     "fare": "5 giri, pensa solo alla frenata: scegli un riferimento a bordo pista per ogni staccata.", "criterio": "Negli ultimi 5 giri freni entro 30 metri dallo stesso punto in quasi tutte le staccate.", "giri": 5},
    {"id": "trazione", "titolo": "Uscita di curva e trazione", "obiettivo": "Uscire dalle curve senza far pattinare il retrotreno.",
     "fare": "5 giri: gas progressivo, tutto gas solo a volante quasi dritto.", "criterio": "In 4 degli ultimi 5 giri al massimo 1 uscita con le ruote che pattinano.", "giri": 5},
    {"id": "centro", "titolo": "Velocità a centro curva", "obiettivo": "Rilasciare il freno piano e portare velocità in curva.",
     "fare": "5 giri: frena forte all'inizio e rilascia poco alla volta mentre giri.", "criterio": "Negli ultimi 5 giri la velocità minima cambia al massimo di 6 km/h per curva.", "giri": 5},
    {"id": "abs", "titolo": "Freni e ABS", "obiettivo": "Frenare al limite senza bloccare.",
     "fare": "5 giri. Se blocchi, alza l'ABS di uno scatto (o sposta la ripartizione indietro).", "criterio": "In 4 degli ultimi 5 giri al massimo 1 ruota bloccata.", "giri": 5},
    {"id": "tc", "titolo": "Controllo di trazione e mappa motore", "obiettivo": "Trovare il TC e la mappa che ti fanno uscire forte e tranquillo.",
     "fare": "6 giri: 3 con il TC di adesso, 3 con uno scatto in meno. Tieni quello dove pattini meno.", "criterio": "Negli ultimi 5 giri tempi entro il 2% e al massimo 4 uscite con le ruote che pattinano.", "giri": 5},
    {"id": "gomme", "titolo": "Gomme", "obiettivo": "Scaldare e usare le quattro gomme in modo uguale.",
     "fare": "6 giri di fila: primo giro con calma, poi ritmo costante senza strappi.", "criterio": "6 giri e negli ultimi 3 le quattro gomme entro 15 gradi tra loro.", "giri": 6},
    {"id": "costanza", "titolo": "Costanza", "obiettivo": "Fare tempi quasi uguali.",
     "fare": "8 giri allo stesso ritmo, senza cercare il tempo.", "criterio": "Ultimi 8 giri tutti entro il 2% tra loro.", "giri": 8},
    {"id": "carburante", "titolo": "Carburante ed energia", "obiettivo": "Sapere quanto consumi e risparmiare quando serve.",
     "fare": "5 giri normali, senza rientrare: alza il piede 50 metri prima delle staccate lunghe.", "criterio": "Consumo misurato su 4 giri di fila.", "giri": 5},
    {"id": "gara", "titolo": "Gara simulata", "obiettivo": "Arrivare in fondo puliti e veloci.",
     "fare": "10 giri di fila come in gara.", "criterio": "Negli ultimi 10 giri almeno 9 validi entro il 3% del migliore.", "giri": 10},
]


def _leggi(cartella, nome, vuoto):
    try:
        with open(os.path.join(cartella, nome), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(vuoto)) else vuoto
    except Exception:
        return vuoto


def _scrivi(cartella, nome, dati):
    p = os.path.join(cartella, nome)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def carica(cartella):
    s = _leggi(cartella, "corso.json", {})
    s.setdefault("lezione", 0)
    s.setdefault("iniziata", 0)
    s.setdefault("esiti", {})
    s.setdefault("setup", {})
    return s


def hypercar(g):
    """Giro in Le Mans Ultimate con una hypercar (se il gioco non dice la classe, si accetta)."""
    classe = str(g.get("classe") or "").lower()
    return g.get("gioco") == GIOCO and (not classe or "hyper" in classe or "lmh" in classe or "lmdh" in classe)


def conta_sessioni(giri):
    n, prima = 0, None
    for g in sorted(giri, key=lambda x: x.get("ts") or 0):
        if prima is None or (g.get("auto"), g.get("pista"), g.get("sess")) != (prima.get("auto"), prima.get("pista"), prima.get("sess")) \
                or g["ts"] - prima["ts"] > PAUSA_SESSIONE_S:
            n += 1
        prima = g
    return n


def _spread(ultimi, campo, scala, limite):
    """Quota di staccate in cui il valore resta entro il limite in tutti i giri."""
    lung = ultimi[-1].get("lung")
    if not lung:
        return None
    buone = totali = 0
    for f in ultimi[-1].get("frenate") or []:
        v = [x[campo] for x in (analisi.stessa(f, g, lung) for g in ultimi) if x]
        if len(v) < len(ultimi) - 1:
            continue
        totali += 1
        buone += (max(v) - min(v)) * (lung if scala else 1) <= limite
    return (buone, totali) if totali >= 3 else None


def _quante(giro, campo):
    return sum(1 for f in giro.get("frenate") or [] if f.get(campo) not in (None, False))


def valuta(lezione, giri):
    """giri: giri hypercar LMU fatti dall'inizio della lezione, sulla stessa auto e pista.
    Ritorna (superata, frase con il numero misurato)."""
    n = LEZIONI_ID[lezione]["giri"]
    if len(giri) < n:
        return False, "Giri fatti: %d di %d." % (len(giri), n)
    u = giri[-n:]
    best = min(g["tempo_ms"] for g in giri)
    puliti = lambda lista, pct: [g for g in lista if g.get("valido", True) and g["tempo_ms"] <= best * (1 + pct)]
    if lezione == "giro":
        k = len(puliti(giri, 0.07))
        return k >= n, "Giri validi: %d di %d." % (k, n)
    if lezione in ("frenata", "centro"):
        r = _spread(u, "pos", True, 30) if lezione == "frenata" else _spread(u, "vmin", False, 6)
        if not r:
            return False, "Non ho ancora abbastanza dati sulle staccate."
        return r[0] >= r[1] * 0.8, "%s costanti: %d su %d (ne servono %d)." % ("Staccate" if lezione == "frenata" else "Curve", r[0], r[1], -(-r[1] * 4 // 5))
    if lezione == "trazione":
        k = sum(1 for g in u if _quante(g, "pattina") <= 1)
        return k >= 4, "Giri con buona trazione: %d degli ultimi 5 (ne servono 4)." % k
    if lezione == "abs":
        k = sum(1 for g in u if _quante(g, "blocco") <= 1)
        return k >= 4, "Giri con al massimo 1 ruota bloccata: %d degli ultimi %d (ne servono 4)." % (k, n)
    if lezione == "tc":
        sp = (max(g["tempo_ms"] for g in u) - min(g["tempo_ms"] for g in u)) / float(best)
        p = sum(_quante(g, "pattina") for g in u)
        return sp <= 0.02 and p <= 4, "Differenza tra i tempi %.1f%% (massimo 2), uscite con pattinamento %d (massimo 4)." % (sp * 100, p)
    if lezione == "gomme":
        t = [g["temp"] for g in u[-3:] if g.get("temp")]
        if len(t) < 3:
            return False, "Non ho ancora le temperature delle gomme."
        d = max(max(x) - min(x) for x in t)
        return d <= 15, "Differenza massima tra le gomme: %d gradi (massimo 15)." % d
    if lezione == "costanza":
        sp = (max(g["tempo_ms"] for g in u) - min(g["tempo_ms"] for g in u)) / float(best)
        return sp <= 0.02, "Differenza tra i tuoi ultimi 8 giri: %.1f%% (massimo 2)." % (sp * 100)
    if lezione == "carburante":
        c = [g.get("carburante") for g in u]
        if any(x is None for x in c):
            return False, "Il gioco non mi dà ancora il carburante."
        d = [c[i - 1] - c[i] for i in range(1, len(c)) if c[i - 1] > c[i]]
        return len(d) >= 4, ("Consumo medio: %.2f litri a giro." % (sum(d) / len(d))) if d else "Consumo non ancora misurato."
    k = len(puliti(u, 0.03))
    return k >= 9, "Giri puliti: %d degli ultimi 10 (ne servono 9)." % k


LEZIONI_ID = {x["id"]: x for x in LEZIONI}


def stato(cartella, giri):
    """Tutto quello che serve a «Adesso» e al corso. giri = misure di analisi.py."""
    s = carica(cartella)
    miei = [g for g in giri if hypercar(g)]
    i = min(s["lezione"], len(LEZIONI))
    lista = [dict(l, n=k + 1, esito=s["esiti"].get(l["id"])) for k, l in enumerate(LEZIONI)]
    out = {"totale": len(LEZIONI), "indice": i, "finito": i >= len(LEZIONI), "lezioni": lista,
           "sessioni": conta_sessioni(miei), "superata": False, "misura": ""}
    if not out["finito"]:
        dopo = [g for g in miei if g.get("ts", 0) > s["iniziata"]]
        if dopo:      # le misure si confrontano solo tra giri della stessa auto sulla stessa pista
            dopo = [g for g in dopo if (g["auto"], g["pista"]) == (dopo[-1]["auto"], dopo[-1]["pista"])]
        out["superata"], out["misura"] = valuta(LEZIONI[i]["id"], dopo)
    return out


def muovi(cartella, giri, verso, lezione=None, adesso=None):
    """«Fatto, avanti» / «Torna indietro» / «Rifai da qui». L'esito dice se è stata misurata o solo segnata a mano.
    lezione = l'indice che si vedeva sullo schermo: un secondo tocco non salta una lezione."""
    st = stato(cartella, giri)
    s = carica(cartella)
    i = st["indice"]
    if lezione is not None and lezione != i:
        return st
    if verso == "avanti" and i < len(LEZIONI):
        s["esiti"][LEZIONI[i]["id"]] = {"misurata": st["superata"], "frase": st["misura"], "quando": time.strftime("%d/%m %H:%M")}
        i += 1
    elif verso == "indietro" and i > 0:
        i -= 1
        s["esiti"].pop(LEZIONI[i]["id"], None)
    else:
        return st
    s["lezione"], s["iniziata"] = i, int(adesso or time.time())
    _scrivi(cartella, "corso.json", s)
    return stato(cartella, giri)


def nome_setup(cartella, gioco):
    return carica(cartella)["setup"].get(gioco) or ""


def salva_setup(cartella, gioco, nome):
    s = carica(cartella)
    s["setup"][str(gioco)[:40]] = str(nome).strip()[:60]
    _scrivi(cartella, "corso.json", s)


def commenti(cartella):
    return _leggi(cartella, "commenti.json", [])


def aggiungi_commento(cartella, testo, contesto):
    testo = str(testo or "").strip()[:2000]
    if not testo:
        return None
    v = {k: str((contesto or {}).get(k) or "")[:80] for k in ("gioco", "auto", "pista", "setup", "sessione", "lezione")}
    v.update(testo=testo, ora=time.strftime("%Y-%m-%d %H:%M"))
    _scrivi(cartella, "commenti.json", (commenti(cartella) + [v])[-200:])
    return v
