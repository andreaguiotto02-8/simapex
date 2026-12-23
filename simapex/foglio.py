"""s01 - «Foglio di lavoro» della fase PRIMA della sessione (rifacimento 21/12).

Solo calcoli sui giri gia' salvati e sullo stato letto: niente rete, niente IA, mai pesante (si calcola quando Otto lo apre).
Il foglio si legge in 2 minuti: gioco, auto, pista, meteo, tipo di sessione da impostare nel gioco, carburante esatto,
gomme, run plan a blocchi e UN solo obiettivo. Se c'e' una gara a breve, il foglio prepara quella gara.
"""
import math

from . import benzina_gara

TEMPI_SCELTA = (30, 60, 90)
GIRO_PRUDENTE_S = 120.0          # senza giri salvati: stima prudente di un giro
LITRI_PRUDENTI_GIRO = 3.5        # senza giri salvati: consumo prudente (L a giro) - mai dato per esatto

FOCUS = {          # punto debole -> (obiettivo in una frase, focus dei run)
    "blocco": ("Frenata senza bloccare: premi forte subito, poi alleggerisci il pedale mentre giri.", ["frenata curva 1 senza bloccare", "frenata progressiva nelle curve lente"]),
    "pattina": ("Uscita di curva senza pattinare: tutto gas solo con il volante quasi dritto.", ["gas dolce in uscita dalle curve lente", "trazione in uscita"]),
    "presto": ("Frenare un po' piu' in la, di pochi metri alla volta.", ["punto di frenata curva 1, qualche metro dopo", "punto di frenata delle curve piu' lente"]),
    "tardi": ("Anticipare un filo la frenata per entrare in curva piu' veloce.", ["frenata curva 1, un filo prima", "velocita' di ingresso in curva"]),
    "lento": ("Rilasciare il freno piu' dolcemente per tenere velocita' in curva.", ["rilascio del freno in ingresso curva", "trail braking"]),
    "gas": ("Aprire il gas prima in uscita: raddrizza il volante e apri.", ["uscita dalla curva piu' lenta", "gas in uscita"]),
}
FOCUS_COSTANZA = ("Cinque giri puliti di fila, tutti entro mezzo secondo (costanza).", ["frenata curva 1, sempre nello stesso punto", "uscite di curva sempre uguali"])

GOMME = {
    "Le Mans Ultimate": {"asciutto_freddo": "Morbide (Soft)", "asciutto": "Medie (Medium)", "asciutto_caldo": "Dure (Hard)", "bagnato": "Pioggia (Wet)"},
    "ACC": {"asciutto_freddo": "Slick", "asciutto": "Slick", "asciutto_caldo": "Slick", "bagnato": "Pioggia (Wet)"},
    "F1 25": {"asciutto_freddo": "Morbide (C4)", "asciutto": "Medie (C3)", "asciutto_caldo": "Dure (C2)", "bagnato": "Intermedie"},
}


def _s(x):
    return str(x or "").strip()


def tempo(s):
    m, r = divmod(int(round(s)), 60)
    return "%d:%02d" % (m, r)


def minuti_validi(m):
    """30, 60 o 90: ogni altro numero va al piu' vicino (default 60)."""
    try:
        m = int(float(m))
    except Exception:
        return 60
    return min(TEMPI_SCELTA, key=lambda x: abs(x - m)) if m > 0 else 60


def pista_bella(nome_pista, pista):
    if _s(nome_pista):
        return _s(nome_pista)
    p = _s(pista)
    for pre in ("lmu_", "f1_"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p.replace("_", " ").strip().title() or "pista da scegliere"


def meteo_di(d):
    """d = stato del gioco: {meteo, pioggia, temp_aria, temp_asfalto}. Ritorna {testo, bagnato, temp_pista, temp_aria}."""
    d = d or {}
    pioggia = d.get("pioggia")
    testo = d.get("meteo") if isinstance(d.get("meteo"), str) else ""      # b02: per LMU e ACC «meteo» e' un insieme di campi, non una frase
    bagnato = bool(pioggia is not None and pioggia > 0.05) or "piogg" in _s(testo).lower()
    parti = []
    if testo:
        parti.append(_s(testo).capitalize())
    elif pioggia is not None:
        parti.append("Pioggia" if bagnato else "Asciutto")
    tp, ta = d.get("temp_asfalto"), d.get("temp_aria")
    if tp is not None:
        parti.append("pista %d gradi" % round(tp))
    if ta is not None:
        parti.append("aria %d" % round(ta))
    return {"testo": ", ".join(parti) if parti else "meteo non letto (apri il gioco in pista per vederlo)",
            "bagnato": bagnato, "temp_pista": tp, "temp_aria": ta, "letto": bool(parti)}


def gomme_per(gioco, meteo):
    t = GOMME.get(gioco) or GOMME["ACC"]
    if meteo.get("bagnato"):
        return t["bagnato"]
    tp = meteo.get("temp_pista")
    if tp is None:
        return t["asciutto"] + " (pista non letta: parti da queste)"
    return t["asciutto_freddo"] if tp < 20 else t["asciutto_caldo"] if tp > 38 else t["asciutto"]


def _blocchi(minuti, giro_s):
    """Quanti run e quanti giri per run, adatti al tempo scelto (5 minuti ai box tra un run e l'altro)."""
    n = 2 if minuti <= 30 else 3 if minuti <= 60 else 4
    util = minuti - 5 * (n - 1)
    giri_run = max(3, min(12, int(util * 60.0 / giro_s / n)))
    return n, giri_run


def costruisci(minuti, gioco, auto, nome_auto, pista, nome_pista, giri_salvati, meteo=None, punto_debole=None, gara=None,
               serbatoio=None, obiettivo_debrief=None, focus_coach=None, piano=None):
    """Il foglio. `giri_salvati` = giri di QUELL'auto su QUELLA pista (registro dello stile). `gara` = {nome, quando, giorni, durata_min,
    litri(opz), giri(opz), auto(opz)} se c'e' una gara a breve. Ritorna sempre un dizionario completo, mai un errore."""
    minuti = minuti_validi(minuti)
    meteo = meteo or meteo_di(None)
    unita = "kg" if gioco == "F1 25" else "L"
    st = benzina_gara.dai_giri(giri_salvati, auto, pista) if giri_salvati else None
    consumo = (st or {}).get("consumo")
    giro_s = (st or {}).get("giro_s")
    serbatoio = serbatoio or (st or {}).get("serbatoio")
    avvisi = []
    stima = not (consumo and giro_s)
    if stima:
        giro_s = giro_s or GIRO_PRUDENTE_S
        consumo = consumo or LITRI_PRUDENTI_GIRO
        avvisi.append("Non ho giri salvati per questa auto su questa pista: carburante e giri sono una stima prudente. Dopo due giri puliti il foglio diventa esatto.")
    giri_base = "dai tuoi %d giri su questa pista" % len(giri_salvati or []) if not stima else "stima prudente, nessun giro salvato"

    # ---- obiettivo (UNO solo) e focus dei run
    ob, focus = FOCUS.get(punto_debole) or FOCUS_COSTANZA
    if obiettivo_debrief:      # s03: l'obiettivo lasciato dal debriefing dell'ultima sessione
        ob = "Dall'ultimo debriefing: " + obiettivo_debrief[0].lower() + obiettivo_debrief[1:]
    if focus_coach and focus_coach.get("testo"):      # t01: il focus del coach e' l'obiettivo (UNO solo) e il tema dei run
        if not obiettivo_debrief:      # l'obiettivo del debriefing (s03) resta quello; il focus si vede comunque nel campo «focus»
            ob = "Focus del coach (gradino %d, %s): %s" % (focus_coach["gradino"], focus_coach["nome_gradino"], focus_coach["testo"])
        focus = [focus_coach["testo"][0].lower() + focus_coach["testo"][1:].rstrip(".")] * 2
    if gara:
        ob = "Prepara la gara: " + ob[0].lower() + ob[1:]
    if piano and piano.get("focus"):      # u01: l'allenamento del calendario sa gia' cosa serve (passo gara, qualifica, pratica dopo la lezione...)
        ob = "Dal calendario (%s): %s" % (piano["titolo"].lower(), piano["focus"])
        focus = [piano["focus"][0].lower() + piano["focus"][1:].rstrip(".")] * 2

    # ---- sessione e run plan
    run, litri_tot, giri_tot = [], 0, 0
    if piano and piano.get("k") == "qualifica":
        giri_tot = 8
        litri_tot = int(math.ceil(consumo * (giri_tot + 1) * 0.6))      # qualifica: benzina leggera (poco piu' di meta')
        tipo = "Prove libere (qualifica e partenze)"
        sess = "Nel gioco: Prova libera o Allenamento, %d minuti, come la qualifica della gara%s." % (minuti, (": " + gara["nome"]) if gara and gara.get("nome") else "")
        run = [{"nome": "Run 1", "testo": "uscita, 2 giri di riscaldamento e 3 giri di qualifica secchi: benzina leggera, gomme nuove. Box.", "giri": 6},
               {"nome": "Run 2", "testo": "2 partenze da fermo e i primi 2 giri: niente rischi. Box.", "giri": 3}]
        carb = {"litri": litri_tot, "giri": giri_tot, "unita": unita, "base": giri_base,
                "testo": "%d %s: benzina leggera per la qualifica (%d giri + 1 di margine)." % (litri_tot, unita, giri_tot), "stima": stima}
    elif gara:
        durata = gara.get("durata_min") or minuti
        n_gara = int(math.ceil(durata * 60.0 / giro_s))
        tipo = "Prove libere (prova generale della gara)"
        sess = "Nel gioco: Prova libera o Allenamento, %d minuti, stesse condizioni della gara. La gara vera: %s." % (minuti, gara.get("nome") or "in calendario")
        n, giri_run = _blocchi(minuti, giro_s)
        run = [{"nome": "Run 1", "testo": "uscita + %d giri, %s. Box." % (giri_run, focus[0]), "giri": giri_run + 1},
               {"nome": "Run 2", "testo": "%d giri a passo gara (%s al giro), gomme e benzina come in gara." % (giri_run, tempo(giro_s * 1.01)), "giri": giri_run + 1}]
        if n >= 3:
            run.append({"nome": "Run 3", "testo": "partenza da fermo e primi 2 giri nel traffico finto: niente rischi, %s." % focus[-1], "giri": 3})
        litri_gara = gara.get("litri") or int(math.ceil(consumo * (n_gara + 1)))
        litri_tot = litri_gara
        giri_tot = n_gara
        carb = {"litri": litri_gara, "giri": n_gara, "unita": unita, "base": giri_base if not gara.get("litri") else "dal piano gara del calendario",
                "testo": "Gara %d min: %d %s (%d giri + 1 di margine)." % (durata, litri_gara, unita, n_gara),
                "stima": stima and not gara.get("litri")}
        if serbatoio and litri_gara > serbatoio:
            carb["testo"] += " Il serbatoio non basta: serve almeno una sosta."
    else:
        tipo = "Prove libere"
        sess = "Nel gioco: Prova libera (Practice) o Allenamento, %d minuti, asciutto%s." % (minuti, "" if not meteo.get("bagnato") else " (oggi bagnato: scegli pista bagnata)")
        n, giri_run = _blocchi(minuti, giro_s)
        base = "uscita + %d giri, %s." % (giri_run, focus[0])
        run = [{"nome": "Run 1", "testo": base + " Box.", "giri": giri_run + 1}]
        for i in range(2, n + 1):
            f = focus[(i - 1) % len(focus)] if i < n else "ritmo costante, " + focus[-1]
            run.append({"nome": "Run %d" % i, "testo": "%d giri, %s." % (giri_run, f) + (" Box." if i < n else ""), "giri": giri_run + 1})
        giri_tot = giri_run * n + n          # + il giro di uscita di ogni run
        litri_tot = int(math.ceil(consumo * (giri_tot + 1)))
        carb = {"litri": litri_tot, "giri": giri_tot, "unita": unita, "base": giri_base,
                "testo": "%d %s per tutta la sessione (%d giri + 1 di margine)." % (litri_tot, unita, giri_tot), "stima": stima}
        if serbatoio and litri_tot > serbatoio:
            carb["litri"] = int(serbatoio)
            carb["testo"] = "%d %s alla partenza (pieno), poi rabbocca ai box: servirebbero %d %s in tutto." % (int(serbatoio), unita, litri_tot, unita)
    if stima:
        carb["testo"] += " (stima prudente)"
    return {"ok": True, "minuti": minuti, "gioco": gioco, "auto": nome_auto or auto or "auto da scegliere", "pista": pista_bella(nome_pista, pista),
            "meteo": meteo.get("testo"), "meteo_letto": meteo.get("letto"), "tipo_sessione": tipo, "imposta": sess,
            "carburante": carb, "gomme": gomme_per(gioco, meteo), "run": run, "obiettivo": ob,
            "gara": {"nome": gara.get("nome"), "quando": gara.get("quando"), "giorni": gara.get("giorni")} if gara else None,
            "avvisi": avvisi, "giro_s": round(giro_s, 1),
            "piano": {k: piano.get(k) for k in ("data", "ora", "titolo", "motivo", "k")} if piano and piano.get("focus") else None,
            "focus": {k: focus_coach[k] for k in ("k", "gradino", "nome_gradino", "testo")} if focus_coach and focus_coach.get("testo") else None}


def briefing(f):
    """Il foglio in 3 frasi, da dire a voce (ingegnere)."""
    if not f or not f.get("ok"):
        return ["Non ho ancora un foglio di lavoro.", "Apri Simapex prima di uscire.", "Scegli 30, 60 o 90 minuti."]
    c = f["carburante"]
    a = "%s a %s, %s, sessione da %d minuti." % (f["auto"], f["pista"], f["meteo"] if f.get("meteo_letto") else "meteo da leggere in pista", f["minuti"])
    if f.get("gara"):
        a = "Prepariamo la gara %s: %s" % (f["gara"].get("nome") or "", a)
    b = "Carica %d %s%s, gomme %s, %d run." % (c["litri"], "chili" if c["unita"] == "kg" else "litri", " (stima)" if c.get("stima") else "",
                                                f["gomme"].split(" (")[0].lower(), len(f["run"]))
    o = "Un solo obiettivo: " + f["obiettivo"]
    return [a, b, o]


def briefing_testo(f):
    return " ".join(briefing(f))
