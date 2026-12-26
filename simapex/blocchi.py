# -*- coding: utf-8 -*-
"""g02 (26/12/2026): la sessione divisa in BLOCCHI (stint di lavoro), da sola. Serve solo per VEDERE i giri in Pista > Tempi:
non cambia i giri salvati ne' come si contano (17/12), e' un calcolo fatto al momento di mostrarli. Nessuna frase di Otto qui.

Un blocco nuovo inizia quando:
 - si esce dai box (tra due giri registrati manca almeno un giro: come per gli stint di Sessioni, q29c);
 - un giro e' MOLTO piu' lento del migliore del blocco: il «giro di separazione» (soglia sotto);
 - Otto lo dice in radio («inizio passo gara», «ora qualifica»): vale la sua parola, fino alla prossima volta che lo dice.
Il giro di separazione non e' mai il migliore e non entra mai nelle medie: sta tra un blocco e l'altro.
Anche il primo giro dopo i box (il giro di uscita) e' di separazione se e' molto piu' lento di quello dopo.

SOGLIA (scelta sui giri veri di simapex-data, 24 sessioni da 4 a 26 giri su 7 piste): +15% sul migliore del blocco. I giri normali stanno
entro +14% (traffico, errori); i giri di uscita dai box e quelli lenti di proposito stanno a +20..+40%. L'esempio di Otto a Imola (un giro
oltre 2 minuti con il migliore 1:46.9, cioe' oltre +12%) e' preso dalla seconda regola: da 2 minuti in su bastano +12%. Il «2 minuti» da solo
non va bene: a Spa e a Le Mans un giro normale dura piu' di 2 minuti. Un giro annullato dal gioco (sporco) non e' mai di separazione: resta nel suo blocco, come prima.

Tipo del blocco: «giri veloci» (fino a 7 giri validi) o «passo gara» (8 o piu' giri validi di fila); se Otto lo ha detto vale la sua parola.

Dati in entrata: giri in ordine di tempo, ognuno {"ms", "ts", "sp"(sporco), "sess"(opzionale)}; marche = [{"ts", "tipo"}] dette a voce."""
import json
import os
import re
import threading
import time

from . import risposte_radio

VELOCI, GARA = "giri veloci", "passo gara"
SOGLIA_RELATIVA = 115         # oltre +15% sul migliore del blocco (percentuali intere: niente arrotondamenti dei decimali)
LUNGO_MS = 120000             # da 2 minuti in su ...
SOGLIA_LUNGO = 112           # ... bastano +12% (l'esempio di Otto a Imola: oltre 2:00 con il migliore 1:46.9)
GIRI_PASSO_GARA = 8           # da 8 giri validi in su, se Otto non ha detto niente, e' passo gara
PAUSA_BOX_S = 25              # come gli stint di Sessioni (q29c): oltre 25 s ...
GIRI_MANCANTI = 1.6           # ... e oltre 1,6 giri di tempo: un giro solo mancante e' un giro annullato dal gioco (non salvato), non i box
MAX_MARCHE = 400
_lock = threading.Lock()


def troppo_lento(ms, rif):
    """Il giro `ms` e' di separazione rispetto al riferimento `rif` (il migliore del blocco, o il giro dopo)?"""
    if not rif or not ms:
        return False
    return ms * 100 > rif * SOGLIA_RELATIVA or (ms >= LUNGO_MS and ms * 100 > rif * SOGLIA_LUNGO)


def _box(prec, g):
    """Tra i due giri si e' passati dai box? Il giro registrato dura quanto il tempo tra i due; se manca piu' di un giro e mezzo si e' sostato
    (un giro solo mancante e' quasi sempre un giro annullato dal gioco, che non viene salvato: nei dati veri e' il caso piu' frequente)."""
    if g.get("sess") is not None and prec.get("sess") is not None and g["sess"] != prec["sess"]:
        return True
    if not g.get("ts") or not prec.get("ts"):
        return False
    extra = (g["ts"] - prec["ts"]) - g["ms"] / 1000.0
    return extra > max(float(PAUSA_BOX_S), g["ms"] / 1000.0 * GIRI_MANCANTI)


def dividi(giri, marche=None):
    """Lista in ordine di tempo di elementi {"k": "blocco", "i": [indici dei giri], "tipo", "dich": True/False}
    e {"k": "sep", "i": indice del giro di separazione}. I giri sono quelli dati, nello stesso ordine (non si perde ne' si cambia niente)."""
    n = len(giri)
    marche = sorted([m for m in marche or [] if isinstance(m, dict) and isinstance(m.get("ts"), (int, float)) and m.get("tipo") in (VELOCI, GARA)],
                    key=lambda m: m["ts"])
    out, cur, best, dich = [], [], None, None
    mi = 0

    def chiudi():
        nonlocal cur, best
        if cur:
            out.append({"k": "blocco", "i": cur, "tipo": None, "dich": dich})
        cur, best = [], None

    for i, g in enumerate(giri):
        # la marca di Otto vale dal primo giro che finisce dopo che l'ha detta
        nuova = None
        while mi < len(marche) and marche[mi]["ts"] <= (g.get("ts") or 0):
            nuova = marche[mi]["tipo"]
            mi += 1
        if nuova is not None and nuova != dich:
            chiudi()
            dich = nuova
        elif i > 0 and _box(giri[i - 1], g):
            chiudi()
        sp = bool(g.get("sp"))
        if not sp:
            if best is not None and troppo_lento(g["ms"], best):
                chiudi()
                out.append({"k": "sep", "i": i})
                continue
            if not cur and i + 1 < n and not giri[i + 1].get("sp") and not _box(g, giri[i + 1]) and troppo_lento(g["ms"], giri[i + 1]["ms"]):
                out.append({"k": "sep", "i": i})        # il giro di uscita dai box
                continue
            best = g["ms"] if best is None else min(best, g["ms"])
        cur.append(i)
    chiudi()
    for b in out:
        if b["k"] == "blocco":
            validi = sum(1 for j in b["i"] if not giri[j].get("sp"))
            b["tipo"] = b["dich"] or (GARA if validi >= GIRI_PASSO_GARA else VELOCI)
    return out


def _tempo1(ms):
    """1:46.9 (un decimale)."""
    d = int(round(ms / 100.0))
    return "%d:%02d.%d" % (d // 600, d % 600 // 10, d % 10)


def titolo(giri, b):
    """«Giri veloci · 6 giri · migliore 1:46.9» / «Passo gara · 14 giri · media 1:48.3, costanza ±0,4». Medie solo sui giri validi."""
    tutti = [giri[j] for j in b["i"]]
    v = [g["ms"] for g in tutti if not g.get("sp")]
    n = len(tutti)
    t = ("Passo gara" if b["tipo"] == GARA else "Giri veloci") + " · %d %s" % (n, "giro" if n == 1 else "giri")
    if not v:
        return t + " · nessun giro pulito"
    if b["tipo"] == GARA:
        t += " · media " + _tempo1(sum(v) / len(v))
        if len(v) >= 2:
            m = sum(v) / len(v)
            sd = (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5 / 1000.0
            t += ", costanza ±%.1f" % sd
            t = t.replace("±%.1f" % sd, ("±%.1f" % sd).replace(".", ","))
        return t
    return t + " · migliore " + _tempo1(min(v))


# ---------------------------------------------------------------- le frasi dette in radio
_RX_GARA = re.compile(r"^(?:inizio|inizia|parte|parto con|comincio|comincia|ora|adesso|simulazione di|simulazione|ritmo|test di)?\s*"
                      r"(?:il\s+|la\s+|un\s+)?(?:passo gara|passo di gara|ritmo gara|ritmo di gara|simulazione gara|simulazione di gara|long run|stint di gara)$")
_RX_VELOCI = re.compile(r"^(?:inizio|inizia|parte|parto con|comincio|comincia|ora|adesso|simulazione di|simulazione|test di)?\s*"
                        r"(?:il\s+|la\s+|un\s+|i\s+)?(?:qualifica|qualifiche|giri veloci|giro veloce|simulazione qualifica|simulazione di qualifica|time attack)$")


def riconosci(testo):
    """«inizio passo gara», «ora qualifica», «giri veloci»: ritorna "passo gara" / "giri veloci" se la frase detta e' SOLO quello, altrimenti None."""
    n = risposte_radio.normalizza(str(testo or "")).strip()
    n = re.sub(r"\s+", " ", n)
    if not n or len(n.split()) > 6 or "?" in str(testo or ""):
        return None
    if _RX_GARA.match(n):
        return GARA
    if _RX_VELOCI.match(n):
        return VELOCI
    return None


class Marche:
    """Le volte che Otto ha detto «inizio passo gara» / «ora qualifica»: file privato blocchi.json sul PC (solo momento, auto, pista, tipo)."""
    def __init__(self, percorso):
        self.percorso = percorso

    def _leggi(self):
        try:
            with open(self.percorso, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("marche"), list):
                return d
        except Exception:
            pass
        return {"marche": []}

    def aggiungi(self, tipo, auto, pista, ora=None):
        if tipo not in (VELOCI, GARA):
            return None
        ora = time.time() if ora is None else ora
        with _lock:
            d = self._leggi()
            v = {"ts": int(ora), "tipo": tipo, "auto": auto or None, "pista": pista or None}
            d["marche"].append(v)
            del d["marche"][:-MAX_MARCHE]
            try:
                tmp = self.percorso + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
                os.replace(tmp, self.percorso)
            except OSError:
                return None
            return v

    def per(self, auto, pista):
        """Le marche di quell'auto e pista (corte, per il telefono): [{"ts", "tipo"}]. Una marca senza auto/pista (gioco spento) non si usa."""
        with _lock:
            return [{"ts": m["ts"], "tipo": m["tipo"]} for m in self._leggi()["marche"]
                    if m.get("auto") == auto and m.get("pista") == pista and isinstance(m.get("ts"), int)]
