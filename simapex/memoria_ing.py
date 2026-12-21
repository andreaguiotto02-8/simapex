# -*- coding: utf-8 -*-
"""q29: l'ingegnere si ricorda di cosa ha detto Otto nelle sessioni passate (solo sul PC, file `memoria_ing.json`, mai online).

Si ricorda: i problemi dell'auto detti alla radio (per auto e pista, con la curva se l'ha nominata), le preferenze e quello che
ha gia' provato («preferisco...», «non mi piace...», «ho gia' provato...»). Le modifiche fatte al setup le legge dal setup stesso.
Le usa in due modi: una frase ai box («L'altra volta a Imola avevi sottosterzo in ingresso alla curva 2. Ho gia' tolto uno scatto
a «Ala posteriore».») e una riga di fatti per la radio, cosi' puo' riferirsi a quello che e' successo prima."""
import json
import os
import re
import threading
import time

from . import tutor

SINTOMI = {
    "sotto_ingresso": "sottosterzo in ingresso", "sotto_centro": "sottosterzo a centro curva", "sotto_uscita": "sottosterzo in uscita",
    "sovra_ingresso": "sovrasterzo in ingresso", "sovra_centro": "sovrasterzo a centro curva", "sovra_uscita": "sovrasterzo in uscita",
    "instab_frenata": "dietro instabile in frenata", "blocco_ant": "bloccaggi davanti", "blocco_post": "bloccaggi dietro",
    "trazione": "poca trazione in uscita", "nervosa_veloce": "auto nervosa nel veloce", "pressioni_basse": "pressioni basse",
    "pressioni_alte": "pressioni alte", "tocca_ant": "il muso che tocca", "tocca_post": "il dietro che tocca",
    "problema_auto": "un problema all'auto",
}
NUMERI = {"uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9, "dieci": 10,
          "undici": 11, "dodici": 12, "tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16, "diciassette": 17, "diciotto": 18}
STESSA_SESSIONE = 3 * 3600        # dentro tre ore e' ancora la stessa uscita: non e' «l'altra volta»
GIA_DETTO = 12 * 3600
MAX_VOCI = 300
MAX_PREF = 40
VITA = 150 * 86400
_lock = threading.Lock()
PREF = [("preferisce", re.compile(r"\b(?:preferisco|mi piace di piu|mi piacerebbe)\b\s+(.{4,90})")),
        ("non gli piace", re.compile(r"\bnon mi piace(?:no)?\b\s+(.{4,90})")),
        ("ha gia provato", re.compile(r"\bho gia provato\b\s+(.{4,90})"))]


def curva_da(testo):
    """Il numero di curva detto da Otto («curva 2», «alla curva due», «alla 5») oppure None."""
    t0 = re.sub(r"[^a-z0-9 ]+", " ", tutor.normalizza_semplice(testo))
    m = re.search(r"\bcurva (\d{1,2}|[a-z]+)\b", t0) or re.search(r"\balla (\d{1,2})\b", t0)
    if not m:
        return None
    v = m.group(1)
    n = int(v) if v.isdigit() else NUMERI.get(v)
    return n if n and 1 <= n <= 30 else None


def _chiave(info):
    return "%s|%s|%s" % (info.get("gioco") or "", info.get("auto") or "", info.get("pista") or "")


def _quando_passo(q, ora):
    """«dd/mm HH:MM» del setup -> secondi (anno: l'ultimo in cui non e' nel futuro)."""
    try:
        t = time.strptime(q, "%d/%m %H:%M")
        anno = time.localtime(ora).tm_year
        v = time.mktime((anno, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, 0, 0, 0, -1))
        return v if v <= ora + 86400 else time.mktime((anno - 1, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, 0, 0, 0, -1))
    except (ValueError, TypeError, OverflowError):
        return 0


def _voce_modifica(m):
    v = str(m.get("voce") or "").split("> ")[-1].split(" (")[0].strip()
    n = abs(int(m.get("passi") or 0))
    if not v or not n:
        return None
    return "%s %s a «%s»" % ("tolto" if m["passi"] < 0 else "aggiunto", "uno scatto" if n == 1 else "%d scatti" % n, v)


class MemoriaIng:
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

    # ---- cosa si ricorda ----
    def problema(self, info, sensazioni, testo="", ora=None, giro=None, curva=None, situazione=None):
        """Otto ha detto alla radio che l'auto fa qualcosa. Piu' note nella stessa uscita contano come una.
        r02: giro, curva (se nota, anche dalla posizione in pista) e situazione («in frenata», «in curva», «sul dritto»)."""
        ora = int(ora or time.time())
        info = info if isinstance(info, dict) else {}
        ids = [x for x in sensazioni or [] if x in SINTOMI]
        if not ids or not info.get("auto") or not info.get("pista"):
            return 0
        curva = curva_da(testo) or (curva if isinstance(curva, int) and 1 <= curva <= 40 else None)
        with _lock:
            d = self._leggi()
            voci = [v for v in d.get("problemi") or [] if ora - v.get("ts", 0) < VITA]
            for k in ids:
                v = next((x for x in reversed(voci) if x["k"] == k and x["combo"] == _chiave(info) and ora - x["ts"] < STESSA_SESSIONE), None)
                if v:
                    v["n"] = int(v.get("n") or 1) + 1      # s03: quante volte nella sessione (il debriefing le raggruppa)
                    if curva:
                        cl = list(v.get("curve_l") or ([v["curva"]] if v.get("curva") else []))
                        v["curve_l"] = (cl + [curva])[-8:]
                    v["ts"] = ora
                    v["curva"] = curva or v.get("curva")
                    if giro is not None:
                        v["giro"] = giro
                    if situazione:
                        v["situazione"] = str(situazione)[:30]
                else:
                    voci.append({"ts": ora, "k": k, "combo": _chiave(info), "nome_pista": str(info.get("nome_pista") or info.get("pista"))[:40],
                                 "curva": curva, "gioco": info.get("gioco") or "", "giro": giro, "situazione": str(situazione or "")[:30] or None,
                                 "n": 1, "t0": ora, "curve_l": [curva] if curva else []})
            d["problemi"] = voci[-MAX_VOCI:]
            self._scrivi(d)
        return len(ids)

    def della_sessione(self, info, da, a=None):
        """s03: le segnalazioni del pilota fatte tra `da` e `a` (secondi) su questa auto e pista, raggruppate per tipo:
        [{k, testo, n, curve}], le piu' ripetute prima."""
        a = a or time.time() + 60
        out = []
        for v in self._del_combo(info or {}, int(time.time())):
            t0 = v.get("t0") or v.get("ts", 0)
            if v.get("ts", 0) < da or t0 > a or v.get("k") not in SINTOMI:
                continue
            cl = v.get("curve_l") or ([v["curva"]] if v.get("curva") else [])
            curve = []
            for c in cl:
                if c not in curve:
                    curve.append(c)
            out.append({"k": v["k"], "testo": SINTOMI[v["k"]], "n": int(v.get("n") or 1), "curve": curve[:4]})
        out.sort(key=lambda x: -x["n"])
        return out

    def preferenza(self, testo, ora=None):
        """«preferisco...», «non mi piace...», «ho gia' provato...»: si ricorda il pezzo di frase che segue."""
        ora = int(ora or time.time())
        t = " ".join(re.sub(r"[^a-z0-9' ]+", " ", tutor.normalizza_semplice(testo)).split())
        for come, rx in PREF:
            m = rx.search(t)
            if m:
                resto = m.group(1).strip()
                if len(resto.split()) < 2:
                    continue
                with _lock:
                    d = self._leggi()
                    prefs = [p for p in d.get("preferenze") or [] if p.get("t") != resto]
                    prefs.append({"ts": ora, "come": come, "t": resto})
                    d["preferenze"] = prefs[-MAX_PREF:]
                    self._scrivi(d)
                return {"come": come, "t": resto}
        return None

    # ---- come lo si usa ----
    def _del_combo(self, info, ora, prima=0):
        k = _chiave(info)
        return [v for v in self._leggi().get("problemi") or [] if v.get("combo") == k and ora - v.get("ts", 0) >= prima]

    def recenti(self, info, entro, ora=None):
        """q30: i problemi (id) detti su questa auto e pista nelle ultime `entro` secondi, il piu' recente per primo."""
        ora = int(ora or time.time())
        vs = [v for v in self._del_combo(info or {}, ora) if ora - v.get("ts", 0) <= entro]
        vs.sort(key=lambda v: -v.get("ts", 0))
        out = []
        for v in vs:
            if v["k"] not in out:
                out.append(v["k"])
        return out

    def ricordo(self, info, passi, ora=None):
        """La frase da dire ai box: cosa aveva detto Otto l'altra volta su questa pista e, se c'e', cosa si e' gia' fatto. Oppure None."""
        ora = int(ora or time.time())
        vecchi = self._del_combo(info or {}, ora, STESSA_SESSIONE)
        if not vecchi:
            return None
        per = {}
        for v in vecchi:
            per.setdefault(v["k"], []).append(v)
        # il problema piu' ripetuto, a parita' il piu' recente
        k = max(per, key=lambda x: (len({int(v["ts"] // 43200) for v in per[x]}), max(v["ts"] for v in per[x])))
        v = max(per[k], key=lambda x: x["ts"])
        volte = len({int(x["ts"] // 43200) for x in per[k]})
        pista = v.get("nome_pista") or "questa pista"
        curva = next((x["curva"] for x in sorted(per[k], key=lambda y: -y["ts"]) if x.get("curva")), None)
        t = ("L'altra volta a %s avevi %s" if volte == 1 else "Le ultime volte a %s avevi %s") % (pista, SINTOMI[k])
        if curva:
            t += " alla curva %d" % curva
        t += "."
        mod = None
        for p in reversed(passi or []):
            if p.get("ritorno") or p.get("esito") == "peggio" or not p.get("modifiche"):
                continue
            if _quando_passo(p.get("quando"), ora) >= v["ts"] - 86400:
                mod = (_voce_modifica(p["modifiche"][0]), p.get("esito"))
            break
        if mod and mod[0]:
            t += " Ho già %s%s." % (mod[0], ": è andata meglio" if mod[1] == "meglio" else "")
        return t

    def per_radio(self, info, passi, livello="normale", ora=None):
        """Righe di fatti per l'ingegnere alla radio (Gemini): su questa auto e pista + preferenze di Otto."""
        ora = int(ora or time.time())
        r = []
        vecchi = self._del_combo(info or {}, ora)
        if vecchi:
            per = {}
            for v in vecchi:
                per.setdefault(v["k"], []).append(v)
            parti = []
            for k, lst in sorted(per.items(), key=lambda x: -max(v["ts"] for v in x[1]))[:4]:
                curve = sorted({v["curva"] for v in lst if v.get("curva")})
                parti.append("%s (%s%s, ultima il %s)" % (SINTOMI[k], "%d volte" % len(lst) if len(lst) > 1 else "1 volta",
                              ", curva %s" % "/".join(map(str, curve)) if curve else "", time.strftime("%d/%m", time.localtime(max(v["ts"] for v in lst)))))
            r.append("MEMORIA SU QUESTA PISTA E AUTO (cose che Otto ti ha detto altre volte): " + "; ".join(parti) +
                     ". Citala solo se c'entra con la domanda, in una frase («L'altra volta avevi...»), mai inventare.")
        mod = None
        for p in reversed(passi or []):
            if p.get("ritorno") or not p.get("modifiche"):
                continue
            mod = "; ".join(x for x in (_voce_modifica(m) for m in p["modifiche"][:3]) if x)
            if mod:
                r.append("GIÀ PROVATO SU QUESTA AUTO E PISTA: %s%s." % (mod, " (andata " + p["esito"] + ")" if p.get("esito") in ("meglio", "peggio") else ""))
            break
        prefs = sorted(self._leggi().get("preferenze") or [], key=lambda x: -x.get("ts", 0))[:4]
        if prefs or livello != "normale":
            frasi = ["%s %s" % (p["come"], p["t"]) for p in prefs]
            if livello != "normale":
                frasi.append("vuole che l'ingegnere parli %s" % ("meno" if livello == "meno" else "di più"))
            r.append("COSA PREFERISCE OTTO (detto da lui): " + "; ".join(frasi) + ".")
        return r

    def riepilogo(self):
        d = self._leggi()
        return {"problemi": len(d.get("problemi") or []), "preferenze": len(d.get("preferenze") or [])}
