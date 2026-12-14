# -*- coding: utf-8 -*-
"""Allenamento mirato (q11, 14/12/2026): Otto sceglie un tema, Simapex propone un esercizio di 5-10 minuti su una pista e un'auto
precise, con un obiettivo misurabile preso dai suoi giri veri; a fine sessione dice cosa è migliorato, cosa lavorare e UN solo consiglio.

Solo conti sui giri già salvati (analisi.py: staccate con punto, velocità minima, ritorno al gas, pattinamento, bloccaggio) e,
per i pedali, sulle tracce (tracce.py: freno e gas 0-100 su 200 punti). Niente letture in più dal gioco: non rallenta mai il gioco.
Come la scuola: gradini (sale dopo 2 riusciti, NON scende mai da solo: Otto, 14/12), mai «zero errori»."""
import json
import os
import time

from . import analisi, giochi, scuola

FILE = "allenamento.json"
RIUSCITI_PER_SALIRE, GR_MAX = 2, 3
MIN_GIRI = 3
GIRI_BASE = 20          # i giri recenti che fanno da punto di partenza

TEMI = [
    {"id": "passo", "titolo": "Passo gara", "breve": "Giri tutti uguali, gomme e benzina sotto controllo", "scheda": "costanza"},
    {"id": "veloce", "titolo": "Giro veloce", "breve": "Il giro secco della qualifica", "scheda": "qualifica"},
    {"id": "setup", "titolo": "Setup", "breve": "Una modifica alla volta, capire cosa cambia", "scheda": "setup"},
    {"id": "frenata", "titolo": "Frenata", "breve": "Dove freni, quanto premi, come rilasci", "scheda": "frenata"},
    {"id": "corda", "titolo": "Punto di corda", "breve": "La velocità al punto più stretto della curva", "scheda": "corda"},
    {"id": "trazione", "titolo": "Trazione in uscita", "breve": "Gas progressivo senza far pattinare", "scheda": "trazione"},
    {"id": "pedali", "titolo": "Freno e acceleratore", "breve": "Dolcezza e niente freno e gas insieme", "scheda": "pedali"},
]
TEMA_DA_DEBOLEZZA = {"blocco": "frenata", "presto": "frenata", "tardi": "frenata", "pattina": "trazione", "gas": "trazione", "lento": "corda"}
PISTA_DI_RISERVA = {"Le Mans Ultimate": ("lmu_ferrari_296_lmgt3_evo", "lmu_autodromo_nazionale_monza", "Monza"),
                    "ACC": ("ferrari_296_gt3", "Monza", "Monza"), "F1 25": ("f1_mercedes", "catalunya", "Spagna")}

# Schede brevi: cosa vuol dire, in 3 righe e con un disegno semplice (SVG 160x90, linee sottili, nessun testo dentro)
_CURVA = "M10 80 L10 30 Q10 12 40 12 L100 12 Q150 12 150 40 L150 80"
SCHEDE = {
    "frenata": {"titolo": "Punto di frenata", "righe": ["È il punto della pista dove alzi il gas e premi il freno.", "Se freni sempre nello stesso punto, ogni giro è uguale.",
                                                           "Scegli un cartello e prova a spostarti di pochi metri alla volta."],
                "svg": '<path d="M5 70 H80" /><path d="M80 70 Q120 70 125 40 T150 15" /><circle cx="80" cy="70" r="4"/><path d="M80 80 V60" />'},
    "corda": {"titolo": "Punto di corda", "righe": ["È il punto della curva più vicino all'interno, dove la traiettoria la «sfiora».", "Lì la velocità è la più bassa: da lì in poi riapri il gas.",
                                                    "Arrivarci un po' più veloce, senza uscire largo, fa guadagnare tempo."],
              "svg": '<path d="M10 80 V45 Q10 15 45 15 H150" /><path d="M35 80 V50 Q35 38 52 38 H150" /><circle cx="42" cy="40" r="4"/>'},
    "trazione": {"titolo": "Trazione in uscita", "righe": ["È la presa delle gomme dietro quando riapri il gas.", "Se le ruote dietro pattinano, perdi velocità e consumi le gomme.",
                                                          "Apri il gas piano mentre il volante si raddrizza: tutto gas solo a volante quasi dritto."],
                 "svg": '<path d="M10 75 Q50 75 80 55 T150 15" /><path d="M10 85 H150" /><path d="M60 62 L75 50" />'},
    "pedali": {"titolo": "Freno e acceleratore", "righe": ["Freno e gas si usano uno dopo l'altro: mentre rilasci uno, apri l'altro piano.", "Premere tutti e due insieme scalda i freni e rende l'auto nervosa.",
                                                       "Dolcezza: pedali che si muovono come una curva, non a scatti."],
               "svg": '<path d="M10 80 L40 20 L80 20 L110 80" /><path d="M70 80 L100 45 L150 20" />'},
    "costanza": {"titolo": "Costanza e passo gara", "righe": ["In gara conta fare tanti giri quasi uguali, non uno solo velocissimo.", "Guida al 95%: le gomme e la benzina durano di più.",
                                                           "Il numero da guardare è di quanto cambiano i tempi da un giro all'altro."],
                 "svg": '<path d="M10 40 H150" /><path d="M10 38 L30 42 L50 37 L70 43 L90 39 L110 41 L130 38 L150 40" />'},
    "qualifica": {"titolo": "Il giro veloce", "righe": ["Un giro di lancio per scaldare gomme e freni, poi 2-3 giri tirati.", "Il giro buono si fa quando le gomme sono calde e la pista libera.",
                                                       "Prima la pulizia, poi i decimi: un errore costa più di un cartello di staccata."],
                  "svg": '<path d="M10 70 Q40 20 80 45 T150 20" /><circle cx="150" cy="20" r="4"/>'},
    "setup": {"titolo": "Setup: un passo alla volta", "righe": ["Cambia UNA cosa sola e fai 5 giri uguali.", "Confronta il passo di prima con quello di dopo.",
                                                                "Se è più veloce e più facile, tienila; altrimenti torna indietro."],
              "svg": '<path d="M20 70 V20" /><path d="M20 45 H60" /><circle cx="60" cy="45" r="5"/><path d="M100 70 V20" /><path d="M100 30 H140" /><circle cx="140" cy="30" r="5"/>'},
    "sottosterzo": {"titolo": "Sottosterzo e sovrasterzo", "righe": ["Sottosterzo: giri il volante ma l'auto va dritta, esce larga davanti.", "Sovrasterzo: il dietro scivola e l'auto ruota più del volante.",
                                                                   "Con il sottosterzo rilascia il freno più piano; con il sovrasterzo apri il gas più piano."],
                    "svg": '<path d="M10 80 V50 Q10 15 60 15 H100" /><path d="M30 80 V55 Q30 45 55 45 H100" stroke-dasharray="4 3" /><path d="M20 80 Q30 40 70 25 T100 22" />'},
}


# ---------- misure sui giri ----------
def _mediana(v):
    v = sorted(x for x in v if x is not None)
    return v[len(v) // 2] if v else None


def _giri_di(giri, gioco, auto=None, pista=None):
    return sorted((g for g in giri if giochi.di(g) == gioco and g.get("tempo_ms") and (auto is None or g.get("auto") == auto)
                   and (pista is None or g.get("pista") == pista)), key=lambda g: g.get("ts") or 0)


def scegli_pista(giri, gioco, tema=None):
    """(auto, pista, nome corto): la combinazione che Otto ha guidato di più negli ultimi giri, altrimenti una di riserva."""
    ultimi = _giri_di(giri, gioco)[-60:]
    conta = {}
    for g in ultimi:
        if g.get("auto") and g.get("pista"):
            k = (g["auto"], g["pista"])
            conta[k] = conta.get(k, 0) + 1
            conta[k] += 1 if g is ultimi[-1] else 0
    if conta:
        a, p = max(conta, key=conta.get)
        nome = next((g.get("nome_pista") for g in reversed(ultimi) if g.get("pista") == p and g.get("nome_pista")), p)
        return a, p, nome
    return PISTA_DI_RISERVA.get(gioco, PISTA_DI_RISERVA["Le Mans Ultimate"])


def curve(giri_base, rif):
    """Per ogni staccata del giro migliore (numerata come lì): come la fa Otto di solito. Solo con la lunghezza della pista."""
    lung = rif.get("lung")
    if not lung:
        return []
    out = []
    for n, r in enumerate(rif.get("frenate") or [], 1):
        prima, vmin, gas, pat, blo, viste = [], [], [], 0, 0, 0
        for g in giri_base:
            f = analisi.stessa(r, g, lung)
            if f is None:
                continue
            viste += 1
            prima.append((r["pos"] - f["pos"]) * lung)          # positivo: frena prima del suo migliore
            vmin.append(r["vmin"] - f["vmin"])                  # positivo: più piano a centro curva
            if f.get("gas") is not None and r.get("gas") is not None:
                gas.append((f["gas"] - r["gas"]) * lung)
            pat += bool(f.get("pattina"))
            blo += f.get("blocco") is not None
        if viste >= 3:
            out.append({"n": n, "prima_m": _mediana(prima), "vmin_meno": _mediana(vmin), "gas_ritardo_m": _mediana(gas) if gas else 0,
                        "pattina": pat / float(viste), "blocco": blo / float(viste), "viste": viste})
    return out


def sovrapposizione(tr):
    """Quota del giro con freno e gas premuti insieme (tracce 0-100)."""
    f, g = tr.get("f") or [], tr.get("g") or []
    n = min(len(f), len(g))
    return sum(1 for i in range(n) if f[i] > 8 and g[i] > 8) / float(n) if n else None


def scatti(tr):
    """Quanto sono a scatti i pedali: media dei salti tra due punti vicini (0-100). Più basso = più dolce."""
    f, g = tr.get("f") or [], tr.get("g") or []
    if len(f) < 20 or len(g) < 20:
        return None
    salti = [abs(f[i] - f[i - 1]) for i in range(1, len(f))] + [abs(g[i] - g[i - 1]) for i in range(1, len(g))]
    return sum(salti) / float(len(salti))


def costanza(giri):
    t = [g["tempo_ms"] for g in giri if g.get("valido", True)]
    if len(t) < 3:
        return None
    med = _mediana(t)
    return round(sum(abs(x - med) for x in t) / len(t) / med * 100, 2)


# ---------- gradini ----------
def _leggi(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _scrivi(cartella, d):
    p = os.path.join(cartella, FILE)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def gradino(stato, gioco, tema):
    return max(0, min(GR_MAX, int(((stato.get(gioco) or {}).get("gr") or {}).get(tema, 1))))


# ---------- l'esercizio ----------
def esercizio(tema, gioco, giri, gr=1, punto_debole=None):
    """Un esercizio di 5-10 minuti con obiettivo misurabile, dai giri veri. None se non ci sono giri sufficienti per un obiettivo preciso:
    in quel caso l'esercizio è di raccolta dati («fai 5 giri puliti»), mai bloccato."""
    auto, pista, nome = scegli_pista(giri, gioco, tema)
    mie = _giri_di(giri, gioco, auto, pista)
    base = [g for g in mie if g.get("valido", True)][-GIRI_BASE:]
    ms = _mediana([g["tempo_ms"] for g in base]) if base else None
    n = scuola.giri_per_sessione(ms)
    minuti = max(5, min(10, int(round(n * (ms or 110000) / 60000.0)))) if ms else 8
    t = next(x for x in TEMI if x["id"] == tema)
    e = {"tema": tema, "titolo": t["titolo"], "breve": t["breve"], "scheda": t["scheda"], "gioco": gioco, "auto": auto, "pista": pista,
         "nome_pista": nome, "giri": n, "minuti": minuti, "gr": gr, "tipo": "misura", "curva": None, "target": None,
         "perche": "", "fare": "", "misura": "", "obiettivo": ""}
    if tema == "setup":
        e.update(tipo="setup", fare="Fai %d giri con il setup di adesso, cambia UNA cosa dalla lista «Setup ai box», poi altri %d giri." % (n, n),
                 obiettivo="Capire se la modifica rende più veloce o più facile: passo prima e dopo.", misura="Confronto del passo medio prima e dopo (±0,15%).",
                 perche="Un passo alla volta: così sai cosa ha funzionato.")
        e["giri"] = n * 2 if ms and n * 2 * ms <= 12 * 60000 else n
        e["minuti"] = max(5, min(12, int(round(e["giri"] * (ms or 110000) / 60000.0))))
        return e
    if len(base) < 5:
        e.update(tipo="dati", fare="Fai %d giri puliti, senza fretta: mi servono per proporti un obiettivo preciso." % n,
                 obiettivo="Fare %d giri dentro la pista." % n, misura="Giri dentro i limiti.", perche="Non ho ancora abbastanza giri su questa pista.")
        return e
    rif = min(base, key=lambda g: g["tempo_ms"])
    cs = curve(base, rif)
    if tema == "passo":
        c = costanza(base) or 1.2
        tg = round(max(0.5, c * (0.9, 0.8, 0.7, 0.6)[gr]), 2)
        e.update(target=tg, base=c, fare="Fai %d giri allo stesso ritmo, al 95%%, senza cercare il record." % n,
                 obiettivo="Tempi che cambiano al massimo del %.1f%% (ora %.1f%%)." % (tg, c), misura="Di quanto cambiano in media i tempi dei giri puliti.",
                 perche="In gara vince chi fa giri uguali.")
    elif tema == "veloce":
        rec = rif["tempo_ms"]
        tipico = _mediana([g["tempo_ms"] for g in base[-8:]])
        gap = max(0, tipico - rec)
        tg = int(rec + max(150, gap * (0.7, 0.55, 0.4, 0.25)[gr]))
        e.update(target=tg, base=tipico, fare="Un giro di lancio, poi %d giri tirati." % max(2, n - 1),
                 obiettivo="Un giro entro %.1f secondi dal tuo record (%s)." % ((tg - rec) / 1000.0, _t(rec)),
                 misura="Il tuo giro migliore della sessione.", perche="Il tuo passo di solito è %.1f secondi sopra il record." % (gap / 1000.0))
    elif tema == "pedali":
        e.update(tipo="pedali", fare="Fai %d giri: rilascia il freno piano mentre apri il gas, mai i due pedali insieme." % n,
                 obiettivo="Meno tempo con freno e gas insieme e pedali più dolci (-%d%%)." % (15 + gr * 10), target=(15 + gr * 10),
                 misura="Dalle tracce di freno e gas dei tuoi giri.", perche="Pedali dolci tengono l'auto stabile e le gomme vive.")
    else:
        if not cs:
            e.update(tipo="dati", fare="Fai %d giri puliti, senza fretta." % n, obiettivo="Fare %d giri dentro la pista." % n,
                     misura="Giri dentro i limiti.", perche="Non conosco ancora le staccate di questa pista.")
            return e
        if tema == "frenata":
            c = max(cs, key=lambda x: (x["prima_m"] or 0) + 40 * x["blocco"])
            passo = (4, 5, 6, 8)[gr]
            if (c["prima_m"] or 0) >= 6:
                e.update(curva=c["n"], target=passo, base=c["prima_m"], fare="Frena %d metri più tardi alla curva %d, un cartello alla volta." % (passo, c["n"]),
                         obiettivo="Frenare %d m più tardi alla curva %d senza bloccare." % (passo, c["n"]), perche="Ora freni circa %d m prima del tuo giro migliore." % _m(c["prima_m"]),
                         misura="Il punto di frenata alla curva %d (media dei giri) e le ruote bloccate." % c["n"])
            else:
                e.update(curva=c["n"], target=0, fare="Alla curva %d frena forte subito e alleggerisci il pedale mentre giri." % c["n"],
                         obiettivo="Frenare alla curva %d senza bloccare in 3 giri su 5." % c["n"], perche="Lì blocchi spesso le ruote.",
                         misura="Ruote bloccate alla curva %d." % c["n"])
        elif tema == "corda":
            c = max(cs, key=lambda x: x["vmin_meno"] or 0)
            tg = max(1, min(int(round(c["vmin_meno"] or 0)), (2, 3, 4, 5)[gr]))
            e.update(curva=c["n"], target=tg, base=c["vmin_meno"], fare="Alla curva %d rilascia il freno piano e arriva al punto di corda %d km/h più veloce." % (c["n"], tg),
                     obiettivo="%d km/h in più al punto di corda della curva %d, senza uscire largo." % (tg, c["n"]),
                     perche="Lì sei %d km/h più piano del tuo giro migliore." % round(c["vmin_meno"] or 0), misura="La velocità minima alla curva %d." % c["n"])
        else:   # trazione
            c = max(cs, key=lambda x: x["pattina"])
            tg = int(round(max(0.2, min(c["pattina"] * (0.8, 0.65, 0.5, 0.4)[gr], 0.7)) * 100))
            e.update(curva=c["n"], target=tg, base=round(c["pattina"] * 100), fare="Alla curva %d apri il gas piano: tutto gas solo a volante quasi dritto." % c["n"],
                     obiettivo="Pattinare alla curva %d in non più di %d giri su 100 (ora %d)." % (c["n"], tg, round(c["pattina"] * 100)),
                     perche="Lì le ruote dietro pattinano in %d giri su 100." % round(c["pattina"] * 100), misura="Ruote dietro che pattinano all'uscita della curva %d." % c["n"])
    if punto_debole and TEMA_DA_DEBOLEZZA.get(punto_debole) == tema:
        e["perche"] += " È anche il tuo punto debole in tutti i giochi."
    return e


def _m(m):
    return int(5 * round(m / 5.0))


def _t(ms):
    return "%d:%06.3f" % (ms // 60000, (ms % 60000) / 1000.0)


def proposte(gioco, giri, stato=None, punto_debole=None):
    """Un esercizio per ogni tema, tutti pronti (il telefono sceglie senza chiedere al PC). Il consigliato per primo."""
    stato = stato or {}
    out = [esercizio(t["id"], gioco, giri, gradino(stato, gioco, t["id"]), punto_debole) for t in TEMI]
    consigliato = TEMA_DA_DEBOLEZZA.get(punto_debole)
    out.sort(key=lambda e: 0 if e["tema"] == consigliato else 1)
    return out


# ---------- dopo la sessione ----------
def valuta(e, giri_sessione, giri_prima, tracce_sessione=None, tracce_prima=None):
    """Risultato di un esercizio: raggiunto sì/no, la misura, cosa è migliorato, cosa lavorare e UN consiglio. None se i giri non bastano."""
    ok = [g for g in giri_sessione if g.get("valido", True)]
    if len(ok) < MIN_GIRI:
        return None
    tema, lung = e["tema"], None
    r = {"tema": tema, "raggiunto": False, "misura": "", "migliorato": [], "lavorare": [], "consiglio": "", "giri": len(ok)}
    prima_ok = [g for g in giri_prima if g.get("valido", True)]
    rif = min(prima_ok + ok, key=lambda g: g["tempo_ms"])
    cs_ora = {c["n"]: c for c in curve(ok, rif)} if rif.get("lung") else {}
    cs_pri = {c["n"]: c for c in curve(prima_ok[-GIRI_BASE:], rif)} if rif.get("lung") and len(prima_ok) >= 3 else {}
    n = e.get("curva")
    if tema == "passo":
        c = costanza(ok)
        r["raggiunto"] = c is not None and c <= e["target"]
        r["misura"] = "I tuoi tempi cambiano del %.1f%% (obiettivo %.1f%%)." % (c, e["target"]) if c is not None else ""
        if e.get("base") and c is not None and c < e["base"]:
            r["migliorato"].append("Più regolare di prima (%.1f%% contro %.1f%%)." % (c, e["base"]))
        usura = scuola_usura(ok)
        if usura is not None:
            (r["migliorato"] if usura < 1.0 else r["lavorare"]).append("Gomme: %.1f%% di usura a giro." % usura)
        r["consiglio"] = "Scegli un punto di riferimento per curva e non cercare il record: stesso ritmo per 5 giri."
    elif tema == "veloce":
        best = min(g["tempo_ms"] for g in ok)
        r["raggiunto"] = best <= e["target"]
        r["misura"] = "Il tuo giro migliore: %s (obiettivo %s)." % (_t(best), _t(e["target"]))
        if prima_ok and best < min(g["tempo_ms"] for g in prima_ok):
            r["migliorato"].append("Nuovo record: %s." % _t(best))
        r["consiglio"] = "Un giro di lancio vero: gomme calde prima del primo giro tirato."
    elif tema == "setup":
        pa, pd = _mediana([g["tempo_ms"] for g in prima_ok[-GIRI_BASE:]]), _mediana([g["tempo_ms"] for g in ok])
        if pa:
            d = (pd - pa) / float(pa)
            r["raggiunto"] = True
            r["misura"] = "Passo %s: %+.2f%%." % ("più veloce" if d < -0.0015 else "più lento" if d > 0.0015 else "uguale", d * 100)
            r["consiglio"] = "Tienila: sei più veloce." if d < -0.0015 else "Torna indietro: sei più lento." if d > 0.0015 else "Non cambia quasi niente: scegli quella che ti sembra più facile."
    elif tema == "pedali":
        ora = [x for x in (tracce_sessione or []) if x]
        pri = [x for x in (tracce_prima or []) if x]
        so_o, so_p = _mediana([sovrapposizione(x) for x in ora]), _mediana([sovrapposizione(x) for x in pri])
        sc_o, sc_p = _mediana([scatti(x) for x in ora]), _mediana([scatti(x) for x in pri])
        if so_o is not None and so_p:
            calo = (so_p - so_o) / so_p * 100
            r["raggiunto"] = calo >= e["target"]
            r["misura"] = "Freno e gas insieme: %.0f%% in meno (obiettivo %d%%)." % (calo, e["target"])
            (r["migliorato"] if calo > 0 else r["lavorare"]).append("Freno e gas premuti insieme: %.1f%% del giro (prima %.1f%%)." % (so_o * 100, so_p * 100))
        if sc_o is not None and sc_p:
            (r["migliorato"] if sc_o < sc_p else r["lavorare"]).append("Pedali %s di prima." % ("più dolci" if sc_o < sc_p else "più a scatti"))
        r["consiglio"] = "Rilascia il freno poco alla volta mentre giri e apri il gas solo dopo."
    elif n and n in cs_ora:
        c, p = cs_ora[n], cs_pri.get(n)
        if tema == "frenata":
            sp = (c["prima_m"] or 0) if p is None else (p["prima_m"] or 0) - (c["prima_m"] or 0)
            r["raggiunto"] = (sp >= e["target"] * 0.8 if e["target"] else c["blocco"] <= 0.4) and c["blocco"] <= 0.4
            r["misura"] = "Curva %d: freni %d m più tardi di prima, ruote bloccate in %d giri su 100." % (n, _m(sp), round(c["blocco"] * 100)) if e["target"] else \
                "Curva %d: ruote bloccate in %d giri su 100." % (n, round(c["blocco"] * 100))
            (r["migliorato"] if sp > 2 else r["lavorare"]).append("Frenata alla curva %d: %s." % (n, "più tardi" if sp > 2 else "ancora presto"))
            r["consiglio"] = ("Frena forte subito e alleggerisci il pedale mentre giri." if c["blocco"] > 0.4 else
                              "Sposta la frenata di pochi metri alla volta, sempre sullo stesso cartello.")
        elif tema == "corda":
            gu = ((p["vmin_meno"] or 0) - (c["vmin_meno"] or 0)) if p else 0
            r["raggiunto"] = gu >= e["target"] - 0.5 and c["pattina"] < 0.6
            r["misura"] = "Curva %d: %+.0f km/h al punto di corda (obiettivo +%d)." % (n, gu, e["target"])
            (r["migliorato"] if gu > 0.5 else r["lavorare"]).append("Velocità a centro curva %s." % ("più alta" if gu > 0.5 else "uguale a prima"))
            r["consiglio"] = "Rilascia il freno più piano: l'auto resta appoggiata e porti più velocità."
        else:
            r["raggiunto"] = c["pattina"] * 100 <= e["target"]
            r["misura"] = "Curva %d: pattinamento in %d giri su 100 (obiettivo %d)." % (n, round(c["pattina"] * 100), e["target"])
            if p and c["pattina"] < p["pattina"]:
                r["migliorato"].append("Meno pattinamento alla curva %d (%d contro %d giri su 100)." % (n, round(c["pattina"] * 100), round(p["pattina"] * 100)))
            r["consiglio"] = "Apri il gas piano: tutto gas solo con il volante quasi dritto."
    else:
        r["misura"] = "Servono più giri puliti per misurare la curva."
        r["consiglio"] = "Fai ancora qualche giro pulito."
    # cosa lavorare: la curva con più errori che resta, sempre dopo ciò che è migliorato
    if not r["lavorare"] and not r["raggiunto"]:
        r["lavorare"].append("Obiettivo non ancora raggiunto: riprova, è normale.")
    r["migliorato"], r["lavorare"] = r["migliorato"][:3], r["lavorare"][:2]
    return r


def scuola_usura(giri):
    u = [g.get("usura") for g in giri]
    d = [max(b - a for a, b in zip(u[i - 1], u[i])) for i in range(1, len(u)) if u[i - 1] and u[i] and None not in u[i - 1] and None not in u[i]]
    d = [x for x in d if x > 0]
    return round(_mediana(d), 2) if len(d) >= 2 else None


# ---------- stato su disco ----------
def scegli(cartella, gioco, tema, giri, adesso=None, punto_debole=None):
    """Otto sceglie un tema: l'esercizio viene ricordato con i giri di partenza. I giri fatti dopo contano."""
    area = None
    if tema == "guida":         # «imparare a guidare»: sceglie da solo il sottotema (il suo punto debole, altrimenti la frenata)
        tema, area = TEMA_DA_DEBOLEZZA.get(punto_debole, "frenata"), "Imparare a guidare"
    if tema not in {t["id"] for t in TEMI}:
        return None
    adesso = adesso or time.time()
    d = _leggi(cartella)
    g = d.setdefault(gioco, {})
    e = esercizio(tema, gioco, giri, gradino(d, gioco, tema), punto_debole)
    g["scelta"] = dict(e, da=int(adesso))
    if area:
        g["scelta"]["area"] = area
    _scrivi(cartella, d)
    return g["scelta"]


def controlla(cartella, gioco, giri, tracce=None, adesso=None):
    """A fine sessione: se c'è un esercizio scelto e giri sufficienti dopo la scelta, lo valuta, aggiorna i gradini e lascia il risultato.
    tracce: funzione (auto, pista) -> elenco di tracce (dict con f, g) dei giri recenti, oppure None."""
    d = _leggi(cartella)
    g = d.get(gioco) or {}
    e = g.get("scelta")
    if not e:
        return None
    mie = _giri_di(giri, gioco, e["auto"], e["pista"])
    dopo = [x for x in mie if (x.get("ts") or 0) > e["da"]]
    prima = [x for x in mie if (x.get("ts") or 0) <= e["da"]]
    if len(dopo) < MIN_GIRI:
        return None
    tr_d = tr_p = None
    if e["tema"] == "pedali" and tracce:
        try:
            lista = tracce(e["auto"], e["pista"])
            tr_d, tr_p = lista[-len(dopo):], lista[-len(dopo) - GIRI_BASE:-len(dopo)]
        except Exception:
            tr_d = tr_p = None
    r = valuta(e, dopo, prima, tr_d, tr_p)
    if r is None:
        return None
    gr = g.setdefault("gr", {}).setdefault(e["tema"], 1)
    ok, ko = g.setdefault("ok", {}), g.setdefault("ko", {})
    if r["raggiunto"]:
        ko[e["tema"]] = 0
        ok[e["tema"]] = ok.get(e["tema"], 0) + 1
        if ok[e["tema"]] >= RIUSCITI_PER_SALIRE and gr < GR_MAX:
            g["gr"][e["tema"]], ok[e["tema"]] = gr + 1, 0
            r["gradino"] = "Obiettivo più difficile la prossima volta."
        else:
            r["gradino"] = "Riuscito! Ancora una volta uguale, poi si sale." if gr < GR_MAX else "Riuscito!"
    else:
        ok[e["tema"]] = 0
        ko[e["tema"]] = ko.get(e["tema"], 0) + 1
        r["gradino"] = "Non ancora: riprova, l'obiettivo resta questo."
    r.update(quando=time.strftime("%d/%m %H:%M", time.localtime(adesso or time.time())), titolo=e["titolo"], pista=e["nome_pista"])
    g["ultimo"] = r
    g["scelta"] = dict(esercizio(e["tema"], gioco, giri, g["gr"][e["tema"]]), da=int(dopo[-1]["ts"]))
    if e.get("area"):
        g["scelta"]["area"] = e["area"]
    _scrivi(cartella, d)
    return r


def per_telefono(cartella, gioco, giri, punto_debole=None, con_schede=True):
    """Tutto quello che serve alla schermata «Allenamento» (PC e telefono): temi con l'esercizio pronto, la scelta, l'ultimo risultato, le schede."""
    d = _leggi(cartella)
    g = d.get(gioco) or {}
    return {"gioco": gioco, "temi": proposte(gioco, giri, d, punto_debole), "scelta": (g.get("scelta") or {}).get("tema"), "area": (g.get("scelta") or {}).get("area"), "ultimo": g.get("ultimo"),
            "schede": SCHEDE if con_schede else {}}


def scelta_attuale(cartella, gioco):
    """L'esercizio scelto adesso (per i consigli di guida in tempo reale), o None."""
    try:
        return (_leggi(cartella).get(gioco) or {}).get("scelta")
    except Exception:
        return None


def per_radio(cartella, gioco):
    """Una riga per l'ingegnere, solo se Otto ha scelto un esercizio (parla a richiesta, mai da solo)."""
    e = (_leggi(cartella).get(gioco) or {}).get("scelta")
    if not e:
        return None
    return "ALLENAMENTO SCELTO: %s a %s. Obiettivo: %s Un consiglio alla volta, frasi brevi." % (e["titolo"], e["nome_pista"], e["obiettivo"])
