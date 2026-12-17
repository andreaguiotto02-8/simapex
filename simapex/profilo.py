# -*- coding: utf-8 -*-
"""PROFILO PILOTA (0.77, idea di Otto del 10/12/2026): la parte uguale per tutti i giochi.

Ore di guida, giri, chilometri, sessioni, giorni di fila, stile di guida in parole semplici, progressi e dati curiosi.
Solo calcoli sui giri già salvati, mai mentre si guida (il server lo chiama a PC fermo, come il pacchetto per il telefono).

I file dei giri tengono solo gli ultimi 300-400 giri: per non perdere il conto, i totali si sommano in
profilo_pilota.json un giro alla volta (ogni giro una volta sola). I giri più vecchi del primo conteggio non ci sono più:
la schermata dice da quando valgono i numeri, niente numeri inventati."""
import json
import os
import re
import time

from . import analisi, carriera, giochi

FILE = "profilo_pilota.json"
PAUSA_S = 1200                 # più di 20 minuti senza giri: sessione nuova (come la carriera)
GIRO_MAX_MS = 15 * 60000       # tempi oltre 15 minuti non sono giri veri
FASCE = (("notte", 0, 6), ("mattina", 6, 12), ("pomeriggio", 12, 18), ("sera", 18, 23), ("notte", 23, 24))
NOMI_FASCE = {"mattina": "la mattina", "pomeriggio": "il pomeriggio", "sera": "la sera", "notte": "di notte"}
DISTANZE = ((3500, "come un Giro d'Italia intero"), (850, "più che da Milano a Parigi"), (575, "più che da Milano a Roma"),
            (215, "più che da Milano a Bologna"), (140, "più che da Milano a Torino"), (40, "più di una maratona"))
NOME_PREDEFINITO = "Pilota"      # il nome vero lo sceglie chi usa Simapex (impostazioni.json, «nome_pilota»)
ERRORI_CURVA = {"blocco": "blocchi le ruote in frenata", "pattina": "le ruote pattinano in uscita", "presto": "freni troppo presto",
                "tardi": "freni troppo tardi", "lento": "passi troppo piano", "gas": "apri il gas in ritardo"}


# ---------- giri: le due raccolte del PC messe insieme, ogni giro una volta sola ----------

def _gioco_di(x):
    return giochi.normalizza(x.get("gioco")) or giochi.da_chiavi(x.get("auto"), x.get("pista")) or giochi.ACC


def unisci(giri_coach, giri_stile):
    """I giri del coach (con limiti pista e frenate) più quelli che ci sono solo nel registro dello stile."""
    out = [dict(x, gioco=_gioco_di(x)) for x in giri_coach or [] if x.get("ts") and x.get("tempo_ms")]
    chiavi = {}
    for x in out:
        chiavi.setdefault((x.get("auto"), x.get("pista"), x["tempo_ms"]), []).append(x["ts"])
    for x in giri_stile or []:
        if not x.get("ts") or not x.get("tempo_ms"):
            continue
        if any(abs(t - x["ts"]) <= 10 for t in chiavi.get((x.get("auto"), x.get("pista"), x["tempo_ms"]), [])):
            continue
        out.append(dict(x, gioco=_gioco_di(x), solo_stile=True))
    out.sort(key=lambda x: x["ts"])
    return out


def bello(nome):
    """Nomi del gioco leggibili (come sul telefono): «lmu_ferrari_296_lmgt3» -> «Ferrari 296 LMGT3»."""
    t = str(nome or "?")
    if "_" not in t:
        return t
    t = re.sub(r"^(lmu|f1)_", "", t).replace("_", " ")
    t = " ".join(w[:1].upper() + w[1:] for w in t.split())
    return re.sub(r"\b(Gt\d|Lmgt3|Lmp2|Bmw|Amg|Evo)\b", lambda m: m.group(0).upper(), t)


def _n(n, uno, molti):
    return "%d %s" % (n, uno if n == 1 else molti)


def _fascia(ts):
    h = time.localtime(ts).tm_hour
    return next(n for n, a, b in FASCE if a <= h < b)


def _pulito(x):
    """Giro pulito: nei limiti, senza ruote bloccate né pattinamenti. None se il giro non lo dice."""
    if "valido" not in x:
        return None
    return bool(x["valido"]) and not any(f.get("blocco") is not None or f.get("pattina") for f in x.get("frenate") or [])


def _vuoto():
    return {"dal": 0, "fino": 0, "giochi": {}, "giorni": {}, "piste": {}, "auto": {}, "fasce": {}, "record": {}, "rec_info": {}, "puliti": {"si": 0, "no": 0, "dal": 0},
            "serie": {"ora": 0, "max": 0, "quando": 0}, "ultima": None, "sess": None}


def leggi(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and "giochi" in d:
            base = _vuoto()
            base.update(d)
            return base
    except Exception:
        pass
    return _vuoto()


def _scrivi(cartella, d):
    p = os.path.join(cartella, FILE)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def conta(d, giri, lunghezza=None):
    """Aggiunge ai totali i giri dopo l'ultimo contato. Ritorna quanti giri nuovi."""
    nuovi = [x for x in giri if x["ts"] > d["fino"] and 0 < x["tempo_ms"] <= GIRO_MAX_MS]
    for x in nuovi:
        gioco, ts = x["gioco"], x["ts"]
        g = d["giochi"].setdefault(gioco, {"giri": 0, "ms": 0, "m": 0, "giri_m": 0, "sessioni": 0, "migliore": None})
        g["giri"] += 1
        g["ms"] += int(x["tempo_ms"])
        lung = x.get("lung") or (lunghezza(x.get("pista")) if lunghezza else None)
        if lung:
            g["m"] += int(lung)
            g["giri_m"] += 1
        pista = bello(carriera.nome_corto(gioco, x))
        auto = bello(x.get("nome_auto") or x.get("auto"))
        chiave_s = [gioco, x.get("auto"), x.get("pista"), x.get("sess")]
        if d["sess"] is None or d["sess"]["k"] != chiave_s or ts - d["sess"]["ts"] > PAUSA_S:
            g["sessioni"] += 1
            d["ultima"] = {"gioco": gioco, "pista": pista, "auto": auto, "ts": ts, "giri": 0}
        d["sess"] = {"k": chiave_s, "ts": ts}
        d["ultima"]["giri"] += 1
        d["ultima"]["fine"] = ts
        giorno = time.strftime("%Y-%m-%d", time.localtime(ts))
        gg = d["giorni"].setdefault(giorno, {"giri": 0, "ms": 0})
        gg["giri"] += 1
        gg["ms"] += int(x["tempo_ms"])
        for nome, val in (("piste", pista), ("auto", auto)):
            k = "%s|%s" % (gioco, val)
            d[nome][k] = d[nome].get(k, 0) + 1
        valido = x.get("valido", True)
        kr = "%s|%s|%s" % (gioco, x.get("auto"), x.get("pista"))
        rec = d["record"].get(kr)
        if valido and rec and x["tempo_ms"] <= rec * 1.07:      # quanto vicino al record, per ora del giorno
            f = d["fasce"].setdefault(_fascia(ts), [0.0, 0])
            f[0] += x["tempo_ms"] / float(rec)
            f[1] += 1
        if valido and (not rec or x["tempo_ms"] < rec):
            d["record"][kr] = int(x["tempo_ms"])
            d["rec_info"][kr] = {"ts": ts, "pista": pista, "auto": auto, "ms": int(x["tempo_ms"])}
        if valido and (not g["migliore"] or x["tempo_ms"] < g["migliore"]["ms"]):
            g["migliore"] = {"ms": int(x["tempo_ms"]), "pista": pista, "auto": auto, "ts": ts}
        p = _pulito(x)
        if p is not None:                      # giri puliti sul totale: solo dove il giro dice se è valido
            d["puliti"]["si" if p else "no"] += 1
            d["puliti"]["dal"] = d["puliti"]["dal"] or ts
        if p is True:
            d["serie"]["ora"] += 1
            if d["serie"]["ora"] > d["serie"]["max"]:
                d["serie"].update(max=d["serie"]["ora"], quando=ts)
        elif p is False:
            d["serie"]["ora"] = 0
        if not d["dal"]:
            d["dal"] = ts
        d["fino"] = ts
    return len(nuovi)


# ---------- lo stile di guida, in parole semplici ----------

def _taglia(v, a=5, b=100):
    return int(round(max(a, min(b, v))))


def _parola(p):
    return "Bene" if p >= 75 else "Discreta" if p >= 50 else "Da migliorare"


def stile(s_carriera, giri, stile_medie=None):
    """Barre da 0 a 100 (più alto = meglio), dai problemi visti nelle ultime sessioni di tutti i giochi."""
    sess = (s_carriera.get("pilota") or {}).get("sessioni") or []
    giri_tot = sum(max(1, x.get("giri") or 1) for x in sess)
    tipi = {}
    for x in sess:
        for k, n in (x.get("tipi") or {}).items():
            tipi[k] = tipi.get(k, 0) + n
    out = []
    if sess and giri_tot >= 3:
        r = sum(tipi.get(k, 0) for k in ("blocco", "presto", "tardi", "lento")) / float(giri_tot)
        p = _taglia(100 - r * 50)
        out.append({"k": "frenata", "nome": "Frenata", "p": p, "parola": _parola(p),
                    "testo": "Freni nel punto giusto e senza bloccare." if p >= 75 else
                    "A volte blocchi le ruote o sbagli il punto di frenata."})
        r = sum(tipi.get(k, 0) for k in ("pattina", "gas")) / float(giri_tot)
        p = _taglia(100 - r * 60)
        out.append({"k": "uscita", "nome": "Uscita di curva", "p": p, "parola": _parola(p),
                    "testo": "Apri il gas presto e con dolcezza." if p >= 75 else
                    "In uscita le ruote pattinano o apri il gas tardi."})
    cost = [x["costanza"] for x in sess[-6:] if x.get("costanza") is not None]
    if cost:
        c = sum(cost) / len(cost)
        p = _taglia(100 - (c - 0.3) * 55)
        out.append({"k": "costanza", "nome": "Costanza", "p": p, "parola": _parola(p),
                    "testo": "I tuoi tempi cambiano in media del %s%% da un giro all'altro." % ("%.1f" % c).replace(".", ",")})
    temp = [x["temp"] for x in giri[-40:] if x.get("temp") and len(x["temp"]) == 4]
    if len(temp) >= 3:
        uguali = sum(1 for t in temp if max(t) - min(t) <= 15) / float(len(temp))
        p = _taglia(uguali * 100)
        consumo = [x for x in giri[-40:] if x.get("carburante") is not None]
        out.append({"k": "gomme", "nome": "Gomme e carburante", "p": p, "parola": _parola(p),
                    "testo": ("Le 4 gomme lavorano alla stessa temperatura." if p >= 75 else
                              "Alcune gomme si scaldano molto più delle altre: guida più rotonda.")
                    + ("" if consumo else " Carburante: ancora pochi dati.")})
    agg = None
    m = stile_medie or {}
    if m.get("nervosismo_gas") is not None and m.get("nervosismo_sterzo") is not None:
        v = (min(1.0, m["nervosismo_gas"] / 0.06) + min(1.0, m["nervosismo_sterzo"] / 0.035)) / 2 * 100
        v = _taglia(v, 0, 100)
        agg = {"k": "aggressivita", "nome": "Aggressività", "p": v, "indicatore": True,
               "parola": "Morbida" if v < 35 else "Decisa" if v <= 65 else "Aggressiva",
               "testo": "Guidi in modo morbido: puoi osare un po' di più." if v < 35 else
               "Deciso ma controllato: va bene così." if v <= 65 else
               "Molti colpi di volante e di gas: più dolcezza = più tempo guadagnato."}
    return out, agg, tipi


# ---------- tutto il profilo ----------

def _ore(ms):
    m = int(round(ms / 60000.0))
    return "%d h %02d min" % divmod(m, 60) if m >= 60 else "%d min" % m


def _km(m):
    return int(round(m / 1000.0))


def _data(ts):
    return time.strftime("%d/%m/%Y", time.localtime(ts))


def _giorni_di_fila(giorni, adesso):
    """(giorni di fila fino a oggi o ieri, record di giorni di fila)."""
    if not giorni:
        return 0, 0
    date = sorted(time.mktime(time.strptime(k, "%Y-%m-%d")) for k in giorni)
    giorno = lambda t: int(round(t / 86400.0))
    serie, migliore = 1, 1
    for a, b in zip(date, date[1:]):
        serie = serie + 1 if giorno(b) - giorno(a) == 1 else 1
        migliore = max(migliore, serie)
    corrente = serie
    oggi = giorno(time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(adesso)), "%Y-%m-%d")))
    if oggi - giorno(date[-1]) > 1:
        corrente = 0
    return corrente, migliore


def _curva_peggiore(giri):
    """La frenata dove sbagli più spesso, sulla pista guidata di più negli ultimi giri."""
    con = [x for x in giri[-120:] if x.get("frenate") and not x.get("solo_stile")]
    if not con:
        return None
    n = {}
    for x in con:
        n[(x.get("auto"), x.get("pista"))] = n.get((x.get("auto"), x.get("pista")), 0) + 1
    k = max(n, key=n.get)
    qui = [x for x in con if (x.get("auto"), x.get("pista")) == k][-30:]
    puliti = [x for x in qui if x.get("valido", True)] or qui
    if len(qui) < 3:
        return None
    rif = min(puliti, key=lambda x: x["tempo_ms"])
    conta_k = {}
    for x in qui:
        for p in analisi.problemi(x, rif):
            conta_k[p["k"]] = conta_k.get(p["k"], 0) + 1
    if not conta_k:
        return None
    peggio = max(conta_k, key=conta_k.get)
    if conta_k[peggio] < 2:
        return None
    tipo, num = re.sub(r"\d+", "", peggio), re.sub(r"\D+", "", peggio)
    return {"pista": bello(carriera.nome_corto(qui[-1]["gioco"], qui[-1])), "n": int(num or 0),
            "tipo": ERRORI_CURVA.get(tipo, tipo), "volte": conta_k[peggio], "giri": len(qui)}


def _andamento_tempi(giri):
    """Il miglior giro di ogni giorno sulla combinazione auto+pista guidata di più (ultimi giri salvati)."""
    n = {}
    for x in giri:
        if x.get("valido", True):
            k = (x["gioco"], x.get("auto"), x.get("pista"))
            n[k] = n.get(k, 0) + 1
    if not n:
        return None
    k = max(n, key=n.get)
    giorni = {}
    for x in giri:
        if (x["gioco"], x.get("auto"), x.get("pista")) == k and x.get("valido", True):
            g = time.strftime("%Y-%m-%d", time.localtime(x["ts"]))
            giorni[g] = min(giorni.get(g, x["tempo_ms"]), x["tempo_ms"])
    if len(giorni) < 2:
        return None
    serie = [giorni[g] for g in sorted(giorni)]
    ultimo = next(x for x in reversed(giri) if (x["gioco"], x.get("auto"), x.get("pista")) == k)
    return {"gioco": k[0], "pista": bello(carriera.nome_corto(k[0], ultimo)), "auto": bello(ultimo.get("nome_auto") or k[1]),
            "ms": serie, "giorni": [time.strftime("%d/%m", time.strptime(g, "%Y-%m-%d")) for g in sorted(giorni)],
            "diff_s": round((serie[-1] - serie[0]) / 1000.0, 1)}


def _testo_s(v):
    return ("%.1f" % abs(v)).replace(".", ",")


def costruisci(d, s_carriera, giri, stile_medie=None, adesso=None, nome=None):
    """Il profilo da mostrare (piccolo: va nel pacchetto per il telefono)."""
    adesso = adesso or time.time()
    G = d["giochi"]
    tot_ms = sum(g["ms"] for g in G.values())
    tot_giri = sum(g["giri"] for g in G.values())
    tot_m = sum(g["m"] for g in G.values())
    giri_m = sum(g["giri_m"] for g in G.values())
    di_fila, record_fila = _giorni_di_fila(d["giorni"], adesso)
    barre, agg, tipi = stile(s_carriera, giri, stile_medie)
    pil = carriera.pilota(s_carriera)

    # livello complessivo: la somma dei livelli delle tre carriere
    car = s_carriera.get("giochi") or {}
    liv = sum((car.get(n) or {}).get("livello", 0) + 1 for n in carriera.GIOCHI)
    liv_max = sum(len(carriera.SCALE[n]) for n in carriera.GIOCHI)

    forte = max(barre, key=lambda b: b["p"]) if barre else None
    forte = forte if forte and forte["p"] >= 60 else None
    debole_barra = min(barre, key=lambda b: b["p"]) if barre else None
    if pil.get("debole"):
        debole = {"nome": pil["debole"][0].upper() + pil["debole"][1:], "testo": pil["consiglio"].replace("Il tuo punto debole, in ogni gioco: ", "").capitalize()}
    elif debole_barra and debole_barra["p"] < 75 and debole_barra is not forte:
        debole = {"nome": debole_barra["nome"], "testo": debole_barra["testo"]}
    else:
        debole = None
    errori = [carriera.NOMI_DEBOLEZZE[k] for k, n in sorted(tipi.items(), key=lambda kv: -kv[1]) if k in carriera.NOMI_DEBOLEZZE and n >= 2][:3]

    per_gioco = [{"gioco": n, "breve": giochi.BREVI[n], "ore": _ore(G[n]["ms"]), "ms": G[n]["ms"], "giri": G[n]["giri"],
                  "km": _km(G[n]["m"]), "sessioni": G[n]["sessioni"]} for n in carriera.GIOCHI if n in G and G[n]["giri"]]

    # cosa l'ingegnere sa di te (3-4 righe)
    sa = []
    if per_gioco and tot_ms:
        top = max(per_gioco, key=lambda x: x["ms"])
        sa.append("Guidi soprattutto a %s (%d%% del tempo in pista)." % (top["breve"], round(top["ms"] * 100.0 / tot_ms)))
    sa.append(pil["consiglio"] if pil.get("debole") else
              "Non ha ancora visto un errore che ripeti sempre: gli servono altre sessioni.")
    if pil.get("costanza") is not None:
        sa.append("I tuoi tempi cambiano in media del %s%% da un giro all'altro: lo usa per gli obiettivi." % ("%.1f" % pil["costanza"]).replace(".", ","))
    pr = s_carriera.get("profilo") or {}
    if pr.get("minuti") or pr.get("obiettivo"):
        sa.append("Giochi di solito %s minuti per volta%s." % (pr.get("minuti") or "45",
                                                              (" e ti interessa: " + str(pr["obiettivo"]).lower()) if pr.get("obiettivo") else ""))
    elif forte:
        sa.append("Il tuo punto di forza è %s." % forte["nome"].lower())

    # progressi
    cost = [{"ts": x["ts"], "v": x["costanza"]} for x in ((s_carriera.get("pilota") or {}).get("sessioni") or []) if x.get("costanza") is not None]
    trag = list(reversed(s_carriera.get("traguardi") or []))

    # dati curiosi (cambiano con il tempo; solo quelli che si possono dire con i numeri veri)
    cur = []
    if d["piste"]:
        k = max(d["piste"], key=d["piste"].get)
        g, p = k.split("|", 1)
        cur.append({"t": "Pista più guidata", "v": "%s · %s (%s)" % (p, _n(d["piste"][k], "giro", "giri"), giochi.BREVI.get(g, g))})
    if d["auto"]:
        k = max(d["auto"], key=d["auto"].get)
        g, a = k.split("|", 1)
        cur.append({"t": "Auto preferita", "v": "%s · %s" % (a, _n(d["auto"][k], "giro", "giri"))})
    for n in carriera.GIOCHI:
        b = (G.get(n) or {}).get("migliore")
        if b:
            cur.append({"t": "Giro più veloce in %s" % giochi.BREVI[n], "v": "%s a %s" % (carriera._tempo(b["ms"]), b["pista"]), "ms": b["ms"]})
    cp = _curva_peggiore(giri)
    if cp:
        cur.append({"t": "Dove perdi più tempo", "v": "%s, curva %d: %s (%d giri su %d)" % (cp["pista"], cp["n"], cp["tipo"], cp["volte"], cp["giri"])})
    f = {k: v[0] / v[1] for k, v in d["fasce"].items() if v[1] >= 5}
    if len(f) >= 2:
        k = min(f, key=f.get)
        cur.append({"t": "Quando guidi meglio", "v": "%s: i tuoi giri sono più vicini al record" % NOMI_FASCE[k].capitalize()})
    if d["serie"]["max"] >= 2:
        cur.append({"t": "Serie di giri puliti", "v": "%d di fila, senza errori e nei limiti (%s)" % (d["serie"]["max"], time.strftime("%d/%m", time.localtime(d["serie"]["quando"])))})
    if d["giorni"]:
        k = max(d["giorni"], key=lambda g: d["giorni"][g]["giri"])
        cur.append({"t": "Giorno con più giri", "v": "%s: %s" % (time.strftime("%d/%m", time.strptime(k, "%Y-%m-%d")), _n(d["giorni"][k]["giri"], "giro", "giri"))})
    km = _km(tot_m)
    paragone = next((t for soglia, t in DISTANZE if km >= soglia), None)
    if paragone:
        cur.append({"t": "Strada fatta", "v": "%d km: %s" % (km, paragone)})

    tre = [{"t": "Ore di guida", "v": _ore(tot_ms) if tot_giri else "Ancora nessuna"},
           {"t": "Punto di forza", "v": forte["nome"] if forte else "Da scoprire: servono più sessioni"},
           {"t": "Da migliorare", "v": debole["nome"] if debole else "Niente di ripetuto, per ora"}]
    return {
        "nome": (nome or "").strip()[:30] or NOME_PREDEFINITO, "livello": liv, "livello_max": liv_max, "tre": tre,
        "dal": _data(d["dal"]) if d["dal"] else "",
        "totali": {"ore": _ore(tot_ms), "ms": tot_ms, "giri": tot_giri, "km": km, "km_parziali": giri_m < tot_giri,
                   "sessioni": sum(g["sessioni"] for g in G.values()), "di_fila": di_fila, "record_fila": record_fila,
                   "giorni": len(d["giorni"])},
        "per_gioco": per_gioco,
        "ultima": dict(d["ultima"], quando=time.strftime("%d/%m %H:%M", time.localtime(d["ultima"]["ts"])),
                       breve=giochi.BREVI.get(d["ultima"]["gioco"], d["ultima"]["gioco"])) if d["ultima"] else None,
        "stile": barre, "aggressivita": agg, "errori": errori,
        "forte": forte["nome"] if forte else "", "debole": debole,
        "ingegnere": sa[:4],
        "costanza": cost[-15:], "tempi": _andamento_tempi(giri),
        "traguardi": trag[:8], "n_traguardi": len(trag),
        "curiosi": cur[:8],
        "puliti": _puliti(d), "piste": _classifica(d["piste"], 8), "auto": _classifica(d["auto"], 8),
        "record": _record_per_pista(d, 10),
    }


def _puliti(d):
    """% di giri puliti (nei limiti e senza blocchi/pattinamenti) sui giri che dicono se sono validi."""
    p = d.get("puliti") or {}
    tot = p.get("si", 0) + p.get("no", 0)
    if tot < 5:
        return None
    return {"pct": int(round(p["si"] * 100.0 / tot)), "si": p["si"], "tot": tot, "dal": _data(p["dal"]) if p.get("dal") else ""}


def _classifica(conto, quante):
    """Piste o auto usate, dalla più guidata: [{gioco, nome, giri}]."""
    out = []
    for k, n in sorted(conto.items(), key=lambda kv: -kv[1])[:quante]:
        g, nome = k.split("|", 1)
        out.append({"gioco": g, "breve": giochi.BREVI.get(g, g), "nome": nome, "giri": n})
    return out


def _record_per_pista(d, quante):
    """Il miglior giro valido per pista e auto (i più recenti prima). I vecchi senza data restano senza data."""
    out = []
    for k, ms in d["record"].items():
        g, auto, pista = (k.split("|", 2) + ["", ""])[:3]
        info = d.get("rec_info", {}).get(k) or {}
        out.append({"gioco": g, "breve": giochi.BREVI.get(g, g), "pista": info.get("pista") or bello(pista),
                    "auto": info.get("auto") or bello(auto), "ms": int(ms), "tempo": carriera._tempo(ms),
                    "data": _data(info["ts"]) if info.get("ts") else "", "ts": info.get("ts", 0)})
    out.sort(key=lambda x: (-x["ts"], x["pista"]))
    return out[:quante]


def medie_stile(giri_stile, ultimi=60):
    """Medie di come muovi volante e gas negli ultimi giri (di qualunque gioco e pista)."""
    v = [x for x in (giri_stile or [])[-ultimi:] if x.get("nervosismo_gas") is not None and x.get("nervosismo_sterzo") is not None]
    if len(v) < 3:
        return None
    return {k: sum(x[k] for x in v) / len(v) for k in ("nervosismo_gas", "nervosismo_sterzo")}


def aggiorna(cartella, giri_coach, giri_stile, s_carriera=None, stile_medie=None, lunghezza=None, adesso=None, nome=None):
    """Somma i giri nuovi (una volta sola) e ritorna il profilo. Da chiamare solo a PC fermo."""
    giri = unisci(giri_coach, giri_stile)
    if stile_medie is None:
        stile_medie = medie_stile(giri_stile)
    d = leggi(cartella)
    if conta(d, giri, lunghezza):
        _scrivi(cartella, d)
    if s_carriera is None:
        s_carriera = carriera.carica(cartella)
    return costruisci(d, s_carriera, giri, stile_medie, adesso, nome)


def breve(p):
    """Tre numeri per la carriera sul PC (ore, giri, km) senza ricalcolare niente."""
    if not p:
        return None
    t = p["totali"]
    return {"ore": t["ore"], "giri": t["giri"], "km": t["km"], "dal": p["dal"], "forte": p["forte"],
            "ingegnere": p["ingegnere"]}
