# -*- coding: utf-8 -*-
"""q28: l'ingegnere come tutor. Tiene (nei dati privati, mai online):
  - quanto parlare, deciso da Otto a voce: «meno», «normale», «piu»;
  - i giudizi sulle frasi dell'ingegnere («inutile», «troppo lunga», «utile») con il momento in cui sono stati dati;
  - le domande che non ha capito (per imparare, q29).
Niente rete, niente IA: file `tutor.json` scritto per intero in modo sicuro."""
import json
import os
import re
import threading
import time
import unicodedata

LIVELLI = ("meno", "normale", "piu")
GIUDIZI = ("inutile", "troppo_lunga", "utile")
MAX_GIUDIZI = 600
MAX_NON_CAPITE = 300
_lock = threading.Lock()


def normalizza(t):
    """Frase senza accenti, senza numeri e punteggiatura: la stessa frase con numeri diversi resta la stessa."""
    t = unicodedata.normalize("NFD", str(t or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"\d+([.,]\d+)?", "#", t)
    return " ".join(re.sub(r"[^a-z# ]+", " ", t).split())


def normalizza_semplice(t):
    """Minuscolo e senza accenti (i numeri restano): per cercare parole in una frase detta da Otto."""
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _momento(m):
    m = m if isinstance(m, dict) else {}
    dove = "box" if str(m.get("dove")) == "box" else "pista"
    try:
        giro = int(m.get("giro")) if m.get("giro") is not None else None
    except (TypeError, ValueError):
        giro = None
    return {"dove": dove, "giro": giro, "sessione": str(m.get("sessione") or "")[:20], "gioco": str(m.get("gioco") or "")[:30],
            "pista": str(m.get("pista") or "")[:60], "situazione": str(m.get("situazione") or "")[:60]}


class Tutor:
    def __init__(self, percorso):
        self.percorso = percorso

    def _leggi(self):
        try:
            with open(self.percorso, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
        except Exception:
            pass
        return {}

    def _scrivi(self, d):
        try:
            tmp = self.percorso + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.percorso)
        except OSError:
            pass

    def livello(self):
        v = self._leggi().get("livello")
        return v if v in LIVELLI else "normale"

    def imposta_livello(self, livello):
        livello = {"minima": "meno", "alta": "piu", "più": "piu"}.get(livello, livello)
        if livello not in LIVELLI:
            return False
        with _lock:
            d = self._leggi()
            d["livello"] = livello
            self._scrivi(d)
        return True

    def giudica(self, frase, giudizio, chiave="", momento=None, ora=None):
        """Salva un giudizio sulla frase appena detta dall'ingegnere. Ritorna la voce salvata o None."""
        frase = str(frase or "").strip()[:400]
        giudizio = str(giudizio or "").replace(" ", "_")
        if not frase or giudizio not in GIUDIZI:
            return None
        voce = {"ts": int(ora or time.time()), "frase": frase, "chiave": re.sub(r"[^A-Za-z0-9_]", "", str(chiave or ""))[:30],
                "giudizio": giudizio, "momento": _momento(momento)}
        with _lock:
            d = self._leggi()
            d["giudizi"] = ((d.get("giudizi") or []) + [voce])[-MAX_GIUDIZI:]
            self._scrivi(d)
        return voce

    def non_capita(self, testo, momento=None, perche="", ora=None):
        """Una domanda che l'ingegnere non ha capito: si ricorda per migliorare (q29)."""
        testo = str(testo or "").strip()[:400]
        voce = {"ts": int(ora or time.time()), "testo": testo, "perche": str(perche or "")[:30], "momento": _momento(momento)}
        with _lock:
            d = self._leggi()
            d["non_capite"] = ((d.get("non_capite") or []) + [voce])[-MAX_NON_CAPITE:]
            self._scrivi(d)
        return voce

    def corte(self):
        """Chiavi (o frasi normalizzate) segnate «troppo lunga»: la prossima volta si dicono piu' corte."""
        out = []
        for g in self._leggi().get("giudizi") or []:
            if g.get("giudizio") == "troppo_lunga":
                k = g.get("chiave") or normalizza(g.get("frase"))
                if k and k not in out:
                    out.append(k)
        return out[-60:]

    # ---- q29: quello che l'ingegnere ha imparato dalle sessioni ----
    def imparato(self):
        v = self._leggi().get("imparato")
        return v if isinstance(v, dict) else {}

    def salva_imparato(self, imp):
        with _lock:
            d = self._leggi()
            d["imparato"] = imp
            self._scrivi(d)

    def eventi_dopo(self, ts):
        """(giudizi, non capite) piu' recenti di `ts`: quello che resta da imparare."""
        d = self._leggi()
        return ([g for g in d.get("giudizi") or [] if g.get("ts", 0) > ts], [n for n in d.get("non_capite") or [] if n.get("ts", 0) > ts])

    def tutti_i_giudizi(self):
        return list(self._leggi().get("giudizi") or [])

    def stato(self):
        d = self._leggi()
        imp = d.get("imparato") if isinstance(d.get("imparato"), dict) else {}
        return {"livello": self.livello(), "corte": self.corte(), "giudizi": len(d.get("giudizi") or []),
                "non_capite": len(d.get("non_capite") or []), "silenziate": list(imp.get("silenziate") or []),
                "preferite": list(imp.get("preferite") or []), "modi": list(imp.get("modi") or [])}

    def riepilogo(self):
        """Per q29: quante frasi per giudizio e quante non capite, senza le frasi."""
        d = self._leggi()
        per = {}
        for g in d.get("giudizi") or []:
            k = g.get("chiave") or "libera"
            per.setdefault(k, {"inutile": 0, "troppo_lunga": 0, "utile": 0})[g.get("giudizio")] += 1
        return {"per_chiave": per, "non_capite": len(d.get("non_capite") or [])}


# frasi naturali quando non ha capito una domanda (mai «comando non riconosciuto»)
NON_CAPITO = ("Scusa, non ho capito bene. Me lo dici con altre parole?",
              "Non ti seguo. Riprova con parole diverse.",
              "Mi è sfuggito. Puoi dirmelo in un altro modo?",
              "Non sono sicuro di aver capito. Lo ripeti con altre parole?")


def frase_non_capito(prima=""):
    """Una delle frasi, diversa dall'ultima detta (cosi' non suona come un disco rotto)."""
    p = normalizza(prima)
    scelte = [f for f in NON_CAPITO if normalizza(f) != p] or list(NON_CAPITO)
    return scelte[int(time.time()) % len(scelte)]
