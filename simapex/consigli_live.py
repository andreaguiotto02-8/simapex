# -*- coding: utf-8 -*-
"""Consigli di guida in tempo reale (q11, richiesta di Otto 14/12/2026, 0.83.0).

Mentre guida con un esercizio di «Allenamento» scelto, dopo ogni giro l'ingegnere ha UNA frase brevissima legata all'obiettivo e ai dati veri
di quel giro (la curva dell'esercizio, il pattinamento, il blocco, i pedali, il ritmo). Qui si fanno solo i conti sul giro appena chiuso:
niente letture in più dal gioco, quindi non rallenta mai il gioco.

Quando e come si dice (lo decide la radio nell'app, che già tace in frenata e in curva): al massimo una frase per giro, sempre dopo una pausa
di almeno 30 secondi dall'ultima parola della radio, mai nello stesso punto due volte di fila, mai in mezzo a una frenata.
Spegnere e accendere: tasto del volante «Consigli», a voce («consigli spenti» / «consigli accesi») o il bottone in Allenamento.
A fine sessione `meglio()` dice cosa è andato meglio."""
from . import analisi

MAX_PAROLE = 9          # frasi brevissime


def _m5(metri):
    return max(5, int(5 * round(abs(metri) / 5.0)))


def _mediana(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def _curva(giro, rif, n):
    """La staccata numero n del giro migliore, ritrovata in questo giro (stessa numerazione dell'esercizio)."""
    lung = giro.get("lung")
    base = (rif or {}).get("frenate") or []
    if not lung or not isinstance(n, int) or n < 1 or n > len(base):
        return None, None
    return base[n - 1], analisi.stessa(base[n - 1], giro, lung)


def _t(k, testo, buono=False):
    return {"k": k, "testo": testo, "buono": buono}


def frase(e, giro, rif, prima=()):
    """Una frase per questo giro o None. e = esercizio scelto (allenamento.esercizio), giro = giro appena chiuso, rif = suo giro migliore,
    prima = giri già fatti in questa sessione (senza questo). Vince il problema che tocca l'obiettivo; se l'obiettivo è centrato lo dice."""
    if not e or e.get("tema") == "setup":
        return None
    tema, n = e.get("tema"), e.get("curva")
    if giro.get("valido") is False and tema in ("passo", "veloce"):
        return _t("fuori", "Giro non valido: resta dentro i limiti.")
    if tema in ("frenata", "corda", "trazione") and n:
        r, f = _curva(giro, rif, n)
        if f is None:
            return None
        lung = giro.get("lung")
        if tema == "trazione":
            if f.get("pattina"):
                return _t("pat%d" % n, "Uscita curva %d: gas più dolce." % n)
            return _t("pat%d-ok" % n, "Uscita curva %d pulita. Così." % n, True)
        if tema == "frenata":
            if f.get("blocco") is not None:
                return _t("blo%d" % n, "Curva %d: bloccato. Freno meno forte sul finale." % n)
            if not e.get("target"):
                return _t("blo%d-ok" % n, "Curva %d senza bloccare. Bene." % n, True)
            ora = (r["pos"] - f["pos"]) * lung              # positivo: frena prima del suo migliore
            fatto = (e.get("base") or 0) - ora              # metri guadagnati rispetto a quando è partito
            manca = e["target"] - fatto
            if manca <= 0:
                return _t("fre%d-ok" % n, "Curva %d: frenata giusta. Ripeti." % n, True)
            return _t("fre%d" % n, "Curva %d: frena %d metri più tardi." % (n, _m5(manca)))
        # corda: velocità minima rispetto al suo migliore
        meno = r["vmin"] - f["vmin"]
        fatto = (e.get("base") or 0) - meno
        if fatto >= (e.get("target") or 1):
            return _t("cor%d-ok" % n, "Curva %d: velocità giusta in corda." % n, True)
        return _t("cor%d" % n, "Curva %d: rilascia piano, più velocità in corda." % n)
    if tema == "pedali":
        s = giro.get("sovr")
        if s is None:
            return None
        if s >= 0.04:
            return _t("ped", "Freno e gas insieme: rilascia prima di aprire.")
        return _t("ped-ok", "Pedali puliti. Così.", True)
    if tema == "passo":
        t = [g["tempo_ms"] for g in prima if g.get("valido", True) and g.get("tempo_ms")]
        if len(t) < 2:
            return None
        med = _mediana(t)
        dev = (giro["tempo_ms"] - med) * 100.0 / med
        soglia = e.get("target") or 1.0
        if dev > soglia:
            return _t("pas", "Giro più lento di %s: stesso ritmo, senza forzare." % _secondi(giro["tempo_ms"] - med))
        if dev < -soglia:
            return _t("pas-f", "Troppo veloce: tieni il ritmo, gomme vive.")
        return _t("pas-ok", "Ritmo costante. Così.", True)
    if tema == "veloce" and e.get("target"):
        d = giro["tempo_ms"] - e["target"]
        if d <= 0:
            return _t("vel-ok", "Obiettivo preso. Ripeti.", True)
        return _t("vel", "A %s dall'obiettivo: frena pulito, gas dolce." % _secondi(d))
    return None


def _secondi(ms):
    d = int(round(abs(ms) / 100.0))
    return "%d decim%s" % (d, "o" if d == 1 else "i") if d < 10 else ("%.1f secondi" % (abs(ms) / 1000.0)).replace(".", ",")


def corta(testo):
    return len(testo.split()) <= MAX_PAROLE + 3


def meglio(tips):
    """Cosa è andato meglio nella sessione: confronta la prima e la seconda metà dei giri con un consiglio. tips = [{"k","buono"}...]."""
    if len(tips) < 2:
        return None
    ok = [bool(t["buono"]) for t in tips]
    meta = len(ok) // 2
    a, b = sum(ok[:meta]), sum(ok[meta:])
    tot = sum(ok)
    if tot == 0:
        return None
    s = "Obiettivo centrato in %d giri su %d" % (tot, len(ok))
    if meta and b / float(len(ok) - meta) > a / float(meta):
        s += ", meglio nella seconda parte"
    return s + "."
