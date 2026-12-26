# -*- coding: utf-8 -*-
"""s03 «Debriefing in 3 punti»: a fine sessione, solo dai giri veri (mai frasi generiche).
  1) UNA cosa fatta bene, con un numero;
  2) UN errore che costa piu' tempo (curva o tratto e decimi persi, dal confronto col giro migliore);
  3) UN obiettivo per la prossima sessione (diventa l'obiettivo del prossimo foglio di lavoro).
Sotto: le segnalazioni del pilota (tasti e radio) raggruppate. La sessione si segna come fatta (serve al calendario).
Solo conti sui giri gia' salvati, a fine sessione: niente rete, niente IA, niente letture dal gioco."""
import json
import os
import statistics
import time

from . import curve_ufficiali as cu
from . import scheda_pista, tracce
from .telemetria import formatta_tempo

MIN_VALIDI = 2             # sotto: niente debriefing sui giri
METRI_MIN = 5              # frenata piu' tardi di almeno 5 m per dirlo
PERDITA_MIN_MS = 60        # sotto questa perdita per tratto non e' un errore
FILE_FATTE = "sessioni_fatte.json"
FILE_OBIETTIVO = "obiettivo_prossimo.json"
VITA_OBIETTIVO = 21 * 86400
MAX_FATTE = 300


def _dec(ms):
    return ("%.1f" % (abs(ms) / 1000.0)).replace(".", ",")


def _t(ms):
    return formatta_tempo(ms)


def _validi(giri):
    return [g for g in giri if g.get("tempo_ms") and g.get("valido", True)]


# ---------------------------------------------------------------- tracce della sessione
def tracce_sessione(lista, tempi_validi, da, a):
    """Giri con traccia (come li legge la scheda della pista: freno e gas 0-100) che stanno nella sessione e sono tra i giri validi."""
    out = []
    for g in lista or []:
        if len(g.get("t") or []) != tracce.N + 1 or len(g.get("v") or []) != tracce.N:
            continue
        if not (da - 5 <= g.get("ts", 0) <= a + 5) or g.get("tempo_ms") not in tempi_validi:
            continue
        out.append({"ts": g["ts"], "tempo_ms": int(g["tempo_ms"]), "t": list(g["t"]), "v": list(g["v"]),
                    "f": [x * 100 for x in g["f"]], "g": [x * 100 for x in g["g"]]})
    return out


# ---------------------------------------------------------------- 1) cosa e' andato bene
def _frenata_curva(giro, n, curve):
    """Posizione (0-1) dove inizia la frenata prima della curva n nel giro, o None."""
    if not curve or n > len(curve):
        return None
    c = curve[n - 1]
    ev = [f for f in (giro.get("frenate") or []) if c - 0.10 <= f.get("pos", -1) <= c + 0.003]
    if not ev:
        return None
    return ev[-1]


def _bene(ok, prima, curve):
    nome = ok[-1].get("nome_pista") or "la pista"
    mig = min(ok, key=lambda g: g["tempo_ms"])
    mio = mig["tempo_ms"]
    if prima:
        pm = min(g["tempo_ms"] for g in prima)
        if mio < pm - 50:
            return {"tipo": "record", "numero": _dec(pm - mio), "testo": "Nuovo giro migliore a %s: %s, %s s meglio di prima." % (nome, _t(mio), _dec(pm - mio))}
    primo = ok[0]
    # frenata piu' tardi del primo giro, curva per curva (senza bloccare)
    if primo is not mig and curve:
        best = None
        for n in range(1, len(curve) + 1):
            a, b = _frenata_curva(primo, n, curve), _frenata_curva(mig, n, curve)
            if not a or not b or b.get("blocco") is not None:
                continue
            m = (b["pos"] - a["pos"]) * (mig.get("lung") or primo.get("lung") or 0)
            if m >= METRI_MIN and (best is None or m > best[0]):
                best = (m, n)
        if best:
            return {"tipo": "frenata", "numero": int(round(best[0])), "curva": best[1],
                    "testo": "%s: frenata %d m più tardi del primo giro, senza bloccare." % (cu.Cv(curve, best[1]), int(round(best[0])))}
    if primo is not mig and primo["tempo_ms"] - mio >= 100:
        return {"tipo": "guadagno", "numero": _dec(primo["tempo_ms"] - mio),
                "testo": "Dal primo giro (%s) al migliore (%s) hai guadagnato %s s." % (_t(primo["tempo_ms"]), _t(mio), _dec(primo["tempo_ms"] - mio))}
    puliti = sorted(g["tempo_ms"] for g in ok if g["tempo_ms"] <= mio * 1.04)
    if len(puliti) >= 3:
        k = min(4, len(puliti))
        return {"tipo": "costanza", "numero": _dec(puliti[k - 1] - puliti[0]),
                "testo": "Giri costanti: i %d migliori stanno in %s s (migliore %s)." % (k, _dec(puliti[k - 1] - puliti[0]), _t(mio))}
    if prima:
        pm = min(g["tempo_ms"] for g in prima)
        if mio <= pm + 300:
            return {"tipo": "vicino", "numero": _dec(mio - pm), "testo": "Sei a %s s dal tuo migliore: %s contro %s." % (_dec(mio - pm), _t(mio), _t(pm))}
    return {"tipo": "validi", "numero": len(ok), "testo": "Giro migliore %s a %s, su %d giri validi." % (_t(mio), nome, len(ok))}


# ---------------------------------------------------------------- 2) l'errore che costa di piu'
def _perdita_tratti(buoni, curve):
    """Il tratto dove il giro tipico perde piu' tempo del giro migliore: {i, ms, causa, curva} o None. Servono almeno 3 giri con traccia."""
    if len(buoni) < 3:
        return None
    mig = min(buoni, key=lambda g: g["tempo_ms"])
    altri = [g for g in buoni if g is not mig and g["tempo_ms"] <= mig["tempo_ms"] * 1.07]
    if len(altri) < 2:
        return None
    best = None
    for i in range(tracce.SEGMENTI):
        p = statistics.median(scheda_pista._tratto(g, i) for g in altri) - scheda_pista._tratto(mig, i)
        if best is None or p > best[1]:
            best = (i, p)
    if best[1] < PERDITA_MIN_MS:
        return None
    i = best[0]
    return {"i": i, "ms": best[1], "causa": scheda_pista._causa(altri, mig, i), "curva": scheda_pista._dove_curva(i, curve),
            "parte": scheda_pista._parte(i)}


_CAUSE = {"gas": "riapri il gas più tardi che nel giro migliore", "freno": "freni più forte o più a lungo che nel giro migliore",
          "curva": "porti meno velocità in curva che nel giro migliore", "lenta": "curva lenta: perdi in uscita", "generica": "frenata e ripresa del gas"}


def _errore(sess, ok, curve, buoni):
    p = _perdita_tratti(buoni, curve)
    invalidi = len(sess) - len(ok)
    if p and (p["ms"] >= 100 or invalidi < 2):
        dove = cu.Cv(curve, p["curva"]) if p["curva"] else p["parte"].capitalize()
        return {"tipo": "tratto", "ms": int(p["ms"]), "curva": p["curva"], "dove": cu.alla(curve, p["curva"]) if p["curva"] else None, "causa": p["causa"],
                "testo": "%s: perdi %s s a giro rispetto al tuo giro migliore (%s)." % (dove, _dec(p["ms"]), _CAUSE.get(p["causa"], _CAUSE["generica"]))}
    if invalidi >= 2:
        return {"tipo": "invalidi", "n": invalidi, "testo": "%d giri su %d non validi: ogni giro annullato costa un giro intero, più di qualsiasi decimo." % (invalidi, len(sess))}
    conta = {}
    for g in ok:
        for f in g.get("frenate") or []:
            if f.get("blocco") is not None:
                for n in range(1, len(curve or []) + 1):
                    if -0.01 <= curve[n - 1] - f["pos"] <= 0.10:
                        conta[n] = conta.get(n, 0) + 1
                        break
    if conta:
        n, k = max(conta.items(), key=lambda x: x[1])
        if k >= 2:
            return {"tipo": "bloccaggi", "curva": n, "n": k, "dove": cu.Cv(curve, n), "testo": "%s: hai bloccato le ruote in %d giri su %d." % (cu.Cv(curve, n), k, len(ok))}
    t = sorted(g["tempo_ms"] for g in ok)
    mio = t[0]
    puliti = [x for x in t if x <= mio * 1.04]
    if len(puliti) >= 3 and puliti[-1] - puliti[0] >= 800:
        return {"tipo": "costanza", "ms": puliti[-1] - puliti[0], "testo": "I giri puliti vanno da %s a %s: %s s di differenza tra un giro e l'altro." % (_t(puliti[0]), _t(puliti[-1]), _dec(puliti[-1] - puliti[0]))}
    if p:
        dove = cu.Cv(curve, p["curva"]) if p["curva"] else p["parte"].capitalize()
        return {"tipo": "tratto", "ms": int(p["ms"]), "curva": p["curva"], "dove": cu.alla(curve, p["curva"]) if p["curva"] else None, "causa": p["causa"],
                "testo": "%s: il punto dove perdi di più, %s s a giro rispetto al giro migliore." % (dove, _dec(p["ms"]))}
    return {"tipo": "pochi", "testo": "Giri troppo pochi o troppo uguali per dire dove perdi tempo: servono almeno 3 giri puliti, con traccia."}


# ---------------------------------------------------------------- 3) l'obiettivo per la prossima volta
def _obiettivo(err, ok):
    t = err.get("tipo")
    mig = min(g["tempo_ms"] for g in ok)
    if t == "tratto":
        dove = err.get("dove") or ("alla curva %d" % err["curva"] if err.get("curva") else "in quel tratto")
        meta = max(0.0, err["ms"] / 2000.0)
        return {"tipo": t, "testo": "Recupera metà del tempo perso %s: da %s s a %s s a giro." % (dove, _dec(err["ms"]), ("%.1f" % meta).replace(".", ","))}
    if t == "invalidi":
        return {"tipo": t, "testo": "Fai 5 giri validi di fila, anche se un po' più lenti del migliore (%s)." % _t(mig)}
    if t == "bloccaggi":
        return {"tipo": t, "testo": "%s: 5 frenate di fila senza bloccare le ruote." % (err.get("dove") or "Curva %d" % err["curva"])}
    if t == "costanza":
        return {"tipo": t, "testo": "Quattro giri di fila entro 0,5 s dal tuo migliore (%s)." % _t(mig)}
    return {"tipo": "ritmo", "testo": "Fai 5 giri puliti di fila: servono per capire dove perdi tempo (migliore di oggi %s)." % _t(mig)}


# ---------------------------------------------------------------- segnalazioni
def _volte(n):
    return "1 volta" if n == 1 else "%d volte" % n


def segnalazioni_testo(lista, curve=None):
    """[{k, testo, n, curve}] -> [{testo, n}] come «3 volte sottosterzo in ingresso (curve 4, 7)»."""
    out = []
    for s in lista or []:
        c = s.get("curve") or []
        extra = (" (%s)" % cu.cv(curve, c[0]) if len(c) == 1 else " (curve %s)" % ", ".join(cu.numero(curve, x) for x in c)) if c else ""
        out.append({"k": s.get("k"), "n": s["n"], "testo": "%s %s%s" % (_volte(s["n"]), s["testo"], extra)})
    return out


# ---------------------------------------------------------------- tutto insieme
def costruisci(sess, storico, curve=None, buoni=None, segnalazioni=None, ora=None, focus=None):
    """Il debriefing della sessione `sess` (giri in ordine di tempo) o None se i giri validi sono meno di due."""
    ok = _validi(sess)
    if len(ok) < MIN_VALIDI:
        return None
    u = sess[-1]
    prima = [g for g in storico if g.get("auto") == u.get("auto") and g.get("pista") == u.get("pista") and g.get("valido", True) and g.get("tempo_ms")
             and g not in sess and (g.get("ts") or 0) < (sess[0].get("ts") or 0)]
    bene = _bene(ok, prima, curve)
    err = _errore(sess, ok, curve, buoni or [])
    ob = _obiettivo(err, ok)
    seg = segnalazioni_testo(segnalazioni, curve)
    d = {"ok": True, "pista": u.get("nome_pista") or u.get("pista"), "auto": u.get("nome_auto") or u.get("auto"), "gioco": u.get("gioco"),
         "giri": len(sess), "validi": len(ok), "migliore_ms": min(g["tempo_ms"] for g in ok),
         "bene": bene, "errore": err, "obiettivo": ob, "segnalazioni": seg, "ts": int(ora or time.time())}
    d["focus"] = focus      # t01: il focus del coach di questa sessione e come e' andato (o None)
    d["voce"] = voce(d)
    return d


def voce(d):
    """Il riassunto a voce: questi 3 punti, una frase ciascuno (circa 20 secondi), poi una riga sulle segnalazioni."""
    t = "Sessione finita. Bene: %s Errore che costa di più: %s Obiettivo per la prossima volta: %s" % (
        d["bene"]["testo"], d["errore"]["testo"], d["obiettivo"]["testo"])
    if d.get("focus") and d["focus"].get("esito"):
        t += " Focus del coach: " + d["focus"]["esito"]
    su = d.get("setup") or {}
    if su.get("modifiche"):
        t += " Setup: " + " ".join(m["frase"] for m in su["modifiche"][:2] if m.get("frase"))
    seg = d.get("segnalazioni") or []
    if seg:
        t += " Mi hai segnalato: " + "; ".join(s["testo"] for s in seg[:3]) + "."
    return t


# ---------------------------------------------------------------- sessione fatta + obiettivo per il foglio
def _leggi(cartella, nome, vuoto):
    try:
        with open(os.path.join(cartella, nome), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(vuoto)) else vuoto
    except Exception:
        return vuoto


def _scrivi(cartella, nome, d):
    try:
        os.makedirs(cartella, exist_ok=True)
        p = os.path.join(cartella, nome)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def segna_fatta(cartella, d, id_sessione):
    """La sessione e' fatta: una riga per sessione (mai doppia). Il calendario (u01) la legge con fatte_il()."""
    lista = _leggi(cartella, FILE_FATTE, [])
    if any(x.get("id") == id_sessione for x in lista):
        return False
    t = int(d.get("ts") or time.time())
    lista.append({"id": id_sessione, "ts": t, "giorno": time.strftime("%Y-%m-%d", time.localtime(t)), "gioco": d.get("gioco"), "pista": d.get("pista"),
                  "auto": d.get("auto"), "giri": d.get("giri"), "validi": d.get("validi"), "migliore_ms": d.get("migliore_ms")})
    _scrivi(cartella, FILE_FATTE, lista[-MAX_FATTE:])
    return True


def fatte_il(cartella, giorno):
    """Le sessioni fatte in un giorno ('AAAA-MM-GG'): per il calendario."""
    return [x for x in _leggi(cartella, FILE_FATTE, []) if x.get("giorno") == giorno]


def salva_obiettivo(cartella, d):
    """L'obiettivo del debriefing diventa quello del prossimo foglio di lavoro (uno per gioco)."""
    tutti = _leggi(cartella, FILE_OBIETTIVO, {})
    tutti[d.get("gioco") or ""] = {"testo": d["obiettivo"]["testo"], "ts": d["ts"], "pista": d.get("pista")}
    _scrivi(cartella, FILE_OBIETTIVO, tutti)


def obiettivo_salvato(cartella, gioco, ora=None):
    """Il testo dell'obiettivo lasciato dall'ultimo debriefing di quel gioco (non piu' vecchio di 3 settimane), o None."""
    o = _leggi(cartella, FILE_OBIETTIVO, {}).get(gioco or "")
    if not o or (ora or time.time()) - o.get("ts", 0) > VITA_OBIETTIVO:
        return None
    return o.get("testo")
