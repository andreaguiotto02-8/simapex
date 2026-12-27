# -*- coding: utf-8 -*-
"""q28b: quanta benzina caricare per la sessione che sta per partire (Le Mans Ultimate), dai giri veri.
Nasce dal 16/12: Otto e' partito per una gara di 15 minuti con 85 litri (la gara durava 8 giri: ne servivano circa 28).
Solo conti sui giri gia' salvati e sui dati del gioco; nessuna rete, nessun peso sul gioco. Mai numeri a caso:
senza consumo misurato su quell'auto e pista (o sulla stessa auto) non si dice niente."""
import math
import re
import statistics


def minuti_da_testo(t):
    """«60m» -> 60, «1h» -> 60, «1h30» -> 90, «90 min» -> 90. None se non si capisce."""
    s = str(t or "").lower().replace(",", ".").strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(h|ore|ora)\s*(\d+)?\s*(m|min)?", s)
    if m:
        return float(m.group(1)) * 60 + (float(m.group(3)) if m.group(3) else 0)
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(m|min|minuti)?\b", s)
    return float(m.group(1)) if m else None


def calo_per_giro(giri, campo):
    """Calo mediano di `campo` (carburante in litri, energia in %) da un giro al successivo, solo giri attaccati uno all'altro
    (tra due uscite si carica benzina diversa). `giri` in ordine di tempo. None se non ci sono almeno 2 giri attaccati."""
    g = [x for x in (giri or []) if x.get(campo) is not None][-6:]
    d = [g[i - 1][campo] - g[i][campo] for i in range(1, len(g))
         if (g[i].get("ts") or 0) - (g[i - 1].get("ts") or 0) <= (g[i].get("tempo_ms") or 200000) / 1000.0 * 1.3 + 15]
    d = sorted(x for x in d if x > 0)
    return round(d[(len(d) - 1) // 2], 2) if d else None


def passo_s(giri):
    """Passo di gara in secondi: mediana dei giri entro il 103% del migliore (non il giro lanciato della qualifica)."""
    t = [x["tempo_ms"] for x in (giri or []) if x.get("tempo_ms") and x["tempo_ms"] > 30000]
    if not t:
        return None
    mig = min(t)
    buoni = sorted(x for x in t if x <= mig * 1.03)
    return statistics.median(buoni) / 1000.0


def dai_giri(giri, auto=None, pista=None):
    """Consumo, energia a giro e passo dai giri salvati (auto+pista; senza pista, tutta quell'auto)."""
    lst = sorted([x for x in (giri or []) if (not auto or x.get("auto") == auto) and (not pista or x.get("pista") == pista)],
                 key=lambda x: x.get("ts") or 0)
    if not lst:
        return None
    return {"consumo": calo_per_giro(lst, "carburante"), "energia": calo_per_giro(lst, "energia"), "giro_s": passo_s(lst),
            "serbatoio": next((x.get("serbatoio") for x in reversed(lst) if x.get("serbatoio")), None)}


def _v(x):
    return str(x).replace(".", ",")


def _tempo(s):
    m, r = divmod(int(round(s)), 60)
    return "%d:%02d" % (m, r)


def calcola(consumo, giro_s, minuti=None, giri=None, serbatoio=None, energia_giro=None, litri_ora=None, tipo="Gara"):
    """Dizionario con il consiglio, o None se mancano i dati (mai a caso).
    giri = quelli che farai (a tempo: i giri che si fanno in `minuti` piu' quello in corso alla bandiera);
    litri = consumo * (giri + 1 di scorta), arrotondato per eccesso."""
    if not consumo or consumo <= 0:
        return None
    if not giri:
        if not minuti or minuti < 3 or not giro_s or giro_s < 30:
            return None
        giri = int(math.ceil(minuti * 60.0 / giro_s))
    giri = int(giri)
    if giri < 1:
        return None
    litri = int(math.ceil(consumo * (giri + 1)))
    autonomia = []
    if serbatoio:
        autonomia.append(int(serbatoio / consumo))
    if energia_giro and energia_giro > 0:
        autonomia.append(int(100.0 / energia_giro))
    auto_giri = min(autonomia) if autonomia else None
    soste = 0
    if auto_giri and auto_giri >= 1 and giri + 1 > auto_giri:
        soste = int(math.ceil((giri + 1.0) / auto_giri)) - 1
    if serbatoio and litri > serbatoio:
        litri = int(serbatoio)
    r = {"giri": giri, "litri": litri, "soste": soste, "autonomia_giri": auto_giri, "minuti": minuti, "tipo": tipo,
         "consumo": consumo, "giro_s": giro_s}
    r["testo"] = frase(r, litri_ora)
    return r


def frase(r, litri_ora=None):
    tipo = (r.get("tipo") or "Gara").lower()
    nome = {"gara": "questa gara", "qualifica": "la qualifica"}.get(tipo, "questa sessione")
    t = "Benzina per %s: " % nome
    if r.get("minuti"):
        t += "dura %d minuti, circa %d giri%s. " % (round(r["minuti"]), r["giri"], (" a " + _tempo(r["giro_s"])) if r.get("giro_s") else "")
    else:
        t += "sono %d giri. " % r["giri"]
    if r["soste"]:
        t += ("Con %s litri a giro il pieno ti dura circa %d giri: serve %s. Controlla nel regolamento della gara come si fa."
              % (_v(r["consumo"]), r["autonomia_giri"], "1 sosta" if r["soste"] == 1 else "%d soste" % r["soste"]))
    else:
        t += "Con %s litri a giro ne servono circa %d, un giro di scorta compreso." % (_v(r["consumo"]), r["litri"])
        if tipo == "qualifica":
            t += " Se fai solo 3 giri veloci ne bastano circa %d." % int(math.ceil(r["consumo"] * 5))
        if litri_ora is not None:
            extra = litri_ora - r["litri"]
            if extra >= 4:
                t += " Adesso ne hai %d: togline circa %d." % (round(litri_ora), int(extra))
            elif extra < -1:
                t += " Adesso ne hai %d: aggiungine almeno %d." % (round(litri_ora), int(math.ceil(-extra)))
            else:
                t += " Adesso ne hai %d: va bene." % round(litri_ora)
    return t


def autonomia_minuti(litri, consumo, giro_s):
    """Quanti minuti reggi con la benzina che hai (senza scorta). None senza consumo o passo."""
    if litri is None or not consumo or consumo <= 0 or not giro_s or giro_s < 30:
        return None
    return litri / consumo * giro_s / 60.0


def _piano(t):
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def stessa_pista(testo, pista_id):
    """«Imola (WEC)» e «lmu_autodromo_enzo_e_dino_ferrari» sono la stessa pista? (stesse parole di carriera.CHIAVI_PISTA)"""
    from . import carriera
    t = re.sub(r"\(.*?\)", " ", _piano(testo)).replace("_", " ")
    i = _piano(pista_id).replace("_", " ")
    for nome, chiavi in carriera.CHIAVI_PISTA.items():
        ch = [k.replace("_", " ") for k in chiavi]
        qui = any((re.search(r"(^|\W)spa(\W|$)", t) if k == "spa" else k in t) for k in ch) or _piano(nome) in t
        if qui:
            return any((re.search(r"(^|\W)spa(\W|$)", i) if k == "spa" else k in i) for k in ch)
    return False


def _auto_ammessa(auto_id, nomi):
    a = _piano(auto_id).replace("_", " ")
    for n in nomi or []:
        parole = [p for p in re.findall(r"[a-z0-9]+", _piano(n)) if p not in ("gt3", "lmgt3", "evo", "r", "amg")][:2]
        if parole and all(p in a for p in parole):
            return True
    return False


def per_gara_calendario(giri, pista_testo, auto_nomi, sessioni, serbatoio=None):
    """q28b: benzina per una gara in calendario, dai giri gia' fatti su quella pista con un'auto ammessa.
    Restituisce {testo, auto, giri, litri, soste} o None (mai a caso: senza giri veri non si dice niente)."""
    minuti = None
    for s in sessioni or []:
        if "gara" in _piano(s.get("tipo")):
            minuti = minuti_da_testo(s.get("durata"))
    if not minuti:
        return None
    mie = [x for x in (giri or []) if x.get("pista") and stessa_pista(pista_testo, x["pista"]) and _auto_ammessa(x.get("auto"), auto_nomi)]
    if not mie:
        return None
    per_auto = {}
    for x in mie:
        per_auto.setdefault(x["auto"], []).append(x)
    auto = max(per_auto, key=lambda a: (len(per_auto[a]), max(g.get("ts") or 0 for g in per_auto[a])))
    st = dai_giri(per_auto[auto], auto, per_auto[auto][0]["pista"])
    if not st or not st.get("consumo"):
        return None
    r = calcola(st["consumo"], st["giro_s"], minuti=minuti, serbatoio=serbatoio or st.get("serbatoio"), energia_giro=st.get("energia"))
    if not r:
        return None
    nome = next((g.get("nome_auto") for g in reversed(per_auto[auto]) if g.get("nome_auto")), "")
    return {"testo": r["testo"], "auto": auto, "nome_auto": nome, "giri": r["giri"], "litri": r["litri"], "soste": r["soste"],
            "base": "dai tuoi %d giri su questa pista" % len(per_auto[auto])}


# ---------------------------------------------------------------- k02: calcolatore di carburante
# Questo file prepara solo i NUMERI (consumo a giro, energia a giro, tempo medio) dai giri gia' salvati, una volta ogni tanto, fuori dalla guida.
# Il calcolo vero (quanti giri, quanti litri, le soste) e' in telefono/carburante.js: stesso file su PC e telefono, anche a PC spento.
SOGLIA_PULITO = 1.07      # oltre il 107% del migliore pulito non e' un giro da gara (uscita/rientro box, errore)
ULTIMI_GIRI = 40          # conta lo stato di forma recente, non tutta la storia


def _ok_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _attaccati(a, b):
    """b e' il giro subito dopo a, senza passare dai box in mezzo (altrimenti la benzina e' cambiata per il rifornimento)."""
    if not (a.get("ts") and b.get("ts")) or (a.get("sess") is not None and b.get("sess") is not None and a["sess"] != b["sess"]):
        return False
    return 0 < b["ts"] - a["ts"] <= b["tempo_ms"] / 1000.0 * 1.3 + 15


def _sporco(g):
    return g.get("valido", True) is False or bool(g.get("sporco"))


def misura(giri, auto, pista):
    """Dai giri salvati di quest'auto su questa pista: {giro_s, consumo, energia, n, n_giri, serbatoio, lung_m} (None dove manca il dato).
    Solo giri PULITI: non annullati, non sporchi, entro il 107% del migliore pulito. Consumo: il campo `consumo` del giro (da k02) oppure,
    per i giri vecchi, la differenza con il giro subito prima se attaccato. n = quanti giri hanno dato il consumo. None se non ci sono giri."""
    lst = sorted([x for x in (giri or []) if x.get("auto") == auto and x.get("pista") == pista and _ok_num(x.get("tempo_ms")) and x["tempo_ms"] > 30000],
                 key=lambda x: x.get("ts") or 0)[-ULTIMI_GIRI:]
    if not lst:
        return None
    buoni = [x for x in lst if not _sporco(x)] or lst
    mig = min(x["tempo_ms"] for x in buoni)
    puliti = [x for x in buoni if x["tempo_ms"] <= mig * SOGLIA_PULITO]
    ids = {id(x) for x in puliti}
    campioni = {"l": [], "e": []}
    for i, g in enumerate(lst):
        if id(g) not in ids:
            continue
        c = g.get("consumo") if isinstance(g.get("consumo"), dict) else None
        if c:
            for k in ("l", "e"):
                if _ok_num(c.get(k)) and c[k] > 0:
                    campioni[k].append(c[k])
            continue
        prec = lst[i - 1] if i else None
        if prec is None or id(prec) not in ids or not _attaccati(prec, g):
            continue
        for k, campo, tetto in (("l", "carburante", 60), ("e", "energia", 60)):
            a, b = prec.get(campo), g.get(campo)
            if _ok_num(a) and _ok_num(b) and 0 < a - b < tetto:
                campioni[k].append(a - b)
    n_l, n_e = len(campioni["l"]), len(campioni["e"])
    media = lambda v: round(sum(v) / len(v), 2) if v else None
    serb = next((x["serbatoio"] for x in reversed(lst) if _ok_num(x.get("serbatoio")) and x["serbatoio"] > 0), None)
    lung = next((x["lung"] for x in reversed(lst) if _ok_num(x.get("lung")) and x["lung"] > 500), None)
    return {"giro_s": round(sum(x["tempo_ms"] for x in puliti) / len(puliti) / 1000.0, 2), "n_giri": len(puliti),
            "consumo": media(campioni["l"]), "energia": media(campioni["e"]), "n": max(n_l, n_e),
            "serbatoio": round(serb, 1) if serb else None, "lung_m": round(lung) if lung else None}


def stima_da_altre_piste(giri, auto, lung_m):
    """Senza consumo misurato su questa pista: quello a chilometro della STESSA auto sulle altre piste, per la lunghezza di questa.
    {consumo, energia} oppure None (serve la lunghezza della pista e almeno un'altra pista con il consumo misurato)."""
    if not lung_m:
        return None
    km = {"consumo": [], "energia": []}
    for p in {x.get("pista") for x in giri or [] if x.get("auto") == auto and x.get("pista")}:
        m = misura(giri, auto, p)
        if m and m["lung_m"]:
            for k in km:
                if m[k]:
                    km[k].append(m[k] / (m["lung_m"] / 1000.0))
    if not km["consumo"] and not km["energia"]:
        return None
    f = lambda v: round(sum(v) / len(v) * lung_m / 1000.0, 2) if v else None
    return {"consumo": f(km["consumo"]), "energia": f(km["energia"])}


def per_telefono(giri, auto, pista):
    """Il riquadro `carb` di una pista nel riassunto del telefono. stima=True quando il consumo non e' misurato qui."""
    m = misura(giri, auto, pista)
    if not m:
        return None
    r = {"giro_s": m["giro_s"], "n_giri": m["n_giri"], "consumo": m["consumo"], "energia": m["energia"], "n": m["n"],
         "serbatoio": m["serbatoio"], "stima": False}
    if not m["consumo"] and not m["energia"]:
        s = stima_da_altre_piste(giri, auto, m["lung_m"])
        if s:
            r.update(consumo=s["consumo"], energia=s["energia"], stima=True, n=0)
    return r
