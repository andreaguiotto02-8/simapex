# -*- coding: utf-8 -*-
"""Carriera da pilota con il metodo di una squadra vera: briefing, sessione, debrief, passo successivo.

Solo calcoli sui giri già salvati (analisi.py): niente letture in più dal gioco.
Scala, soglie e punti sono IPOTESI da tarare sui giri veri (vedi CARRIERA.md)."""
import json
import os
import threading
import time

from . import analisi

LMU, ACC, F1 = "Le Mans Ultimate", "ACC", "F1 25"
GIOCHI = (LMU, ACC, F1)
INATTIVO_S = 1200          # 20 minuti senza giri: la sessione è finita, il debrief si prepara da solo
SCADUTA_S = 43200          # giri sparsi di mezza giornata fa che non bastano per una tappa: si ricomincia
TAPPE = ["prove", "qualifica", "gara"]
NOMI_TAPPA = {"prove": "Prove libere", "qualifica": "Qualifica", "gara": "Gara"}
PUNTI = {"prove": (5, 2), "qualifica": (10, 4), "gara": (25, 10)}      # obiettivo centrato / non centrato


def _liv(nome, classe, auto, piste, costanza, validi, errori, scopo):
    return {"nome": nome, "classe": classe, "auto": auto, "piste": piste, "costanza": costanza, "validi": validi,
            "errori": errori, "scopo": scopo}


# costanza = di quanto cambiano in media i tempi (%); validi = % di giri nei limiti; errori = blocchi e pattinamenti a giro
SCALE = {
    LMU: [
        _liv("Rookie GT3", "LMGT3", "Ferrari 296 LMGT3 (o la LMGT3 che hai)", ["Monza", "Portimão", "Bahrain"], 1.2, 70, 3.0, "Finire i giri puliti, nei limiti pista."),
        _liv("Pilota GT3", "LMGT3", "La stessa LMGT3 di prima", ["Spa", "Imola", "Fuji"], 1.0, 80, 2.0, "Passo costante in gara."),
        _liv("Prototipo LMP2", "LMP2", "Oreca 07 LMP2", ["Bahrain", "Spa", "Sebring"], 0.9, 85, 1.5, "Imparare il carico aerodinamico."),
        _liv("Debutto Hypercar", "Hyper", "Ferrari 499P (o la hypercar che hai)", ["Monza", "Fuji", "Interlagos"], 0.8, 85, 1.5, "Gestire energia, gomme e frenata."),
        _liv("Hypercar WEC", "Hyper", "La tua hypercar", ["Spa", "Bahrain", "Le Mans"], 0.6, 90, 1.0, "Gare lunghe fino a Le Mans."),
    ],
    ACC: [
        _liv("GT3 base", "GT3", "Ferrari 296 GT3", ["Monza", "Misano", "Imola"], 1.2, 75, 2.5, "Giri puliti con una GT3."),
        _liv("GT3 passo gara", "GT3", "La tua GT3", ["Spa", "Barcelona", "Zandvoort"], 0.9, 85, 1.5, "Passo costante."),
        _liv("GT3 endurance", "GT3", "La tua GT3", ["Spa", "Paul Ricard", "Monza"], 0.7, 90, 1.0, "Gare lunghe stile GTWC."),
    ],
    F1: [
        _liv("F1 con aiuti", "F1", "Una squadra di metà gruppo", ["Austria", "Monza", "Bahrain"], 1.2, 75, 3.0, "Prendere le misure alla Formula 1."),
        _liv("F1 senza aiuti", "F1", "La squadra che preferisci", ["Spagna", "Silverstone", "Suzuka"], 0.8, 85, 2.0, "Togliere un aiuto alla volta."),
    ],
}

# nome della pista -> pezzi di testo che il gioco usa
CHIAVI_PISTA = {
    "Monza": ["monza"], "Portimão": ["portim", "algarve"], "Bahrain": ["bahrain", "sakhir"], "Spa": ["francorchamps", "lmu_spa", "spa"],
    "Imola": ["imola", "enzo"], "Fuji": ["fuji"], "Sebring": ["sebring"], "Interlagos": ["interlagos", "carlos_pace", "brazil"],
    "Le Mans": ["sarthe", "le_mans", "lemans", "24_heures"], "COTA": ["americas", "cota", "texas"], "Qatar": ["lusail", "qatar", "losail"],
    "Misano": ["misano"], "Barcelona": ["barcelona", "catalun"], "Zandvoort": ["zandvoort"], "Paul Ricard": ["ricard"],
    "Austria": ["austria", "red_bull", "spielberg"], "Spagna": ["spain", "spagna", "catalun", "barcelona"],
    "Silverstone": ["silverstone"], "Suzuka": ["suzuka"],
}

DOMANDE = [
    {"id": "auto", "testo": "Quali auto hai in Le Mans Ultimate?", "multi": True, "scelte": ["LMGT3", "LMP2", "Hypercar"]},
    {"id": "piste", "testo": "Quali piste hai in Le Mans Ultimate?", "multi": True,
     "scelte": ["Monza", "Portimão", "Bahrain", "Spa", "Imola", "Fuji", "Sebring", "Interlagos", "Le Mans", "COTA", "Qatar"]},
    {"id": "livello", "testo": "Da dove vuoi partire?", "multi": False,
     "scelte": ["Da zero", "Me la cavo con le GT3", "Guido già le hypercar"]},
    {"id": "minuti", "testo": "Quanti minuti giochi di solito per volta?", "multi": False, "scelte": ["30", "45", "60", "90"]},
    {"id": "giorni", "testo": "Quanti giorni a settimana?", "multi": False, "scelte": ["1", "2-3", "4 o più"]},
    {"id": "obiettivo", "testo": "Cosa ti interessa di più?", "multi": False, "scelte": ["Gare vere online", "Fare tempi", "Divertirmi"]},
]
LIVELLO_DA_RISPOSTA = {"Da zero": 0, "Me la cavo con le GT3": 1, "Guido già le hypercar": 3}

_lucchetto = threading.RLock()


def _leggi(cartella):
    try:
        with open(os.path.join(cartella, "carriera.json"), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _scrivi(cartella, dati):
    p = os.path.join(cartella, "carriera.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def carica(cartella, adesso=None):
    s = _leggi(cartella)
    s.setdefault("profilo", {})
    s.setdefault("giochi", {})
    s.setdefault("traguardi", [])
    return s


def _gioco(s, gioco, adesso):
    g = s["giochi"].setdefault(gioco, {})
    for k, v in (("livello", 0), ("stagione", 1), ("gara_n", 0), ("tappa", 0), ("punti", 0), ("storico", []),
                 ("dal", int(adesso)), ("modifica", ""), ("focus", ""), ("ultimo_debrief", None)):
        g.setdefault(k, v)
    return g


def classe_di(giro):
    g = giro.get("gioco")
    testo = (str(giro.get("classe") or "") + " " + str(giro.get("auto") or "")).lower()
    if g == F1:
        return "F1"
    if g == ACC:
        return "GT4" if "gt4" in testo else "GT3"
    c = str(giro.get("classe") or "").lower() or testo
    if "gt3" in c:
        return "LMGT3"
    if "lmp2" in c or "oreca" in c:
        return "LMP2"
    if "lmp3" in c:
        return "LMP3"
    if "gte" in c:
        return "GTE"
    return "Hyper"


def pista_e(nome_pista, giro):
    testo = ("%s %s" % (giro.get("pista") or "", giro.get("nome_pista") or "")).lower().replace(" ", "_")
    for k in CHIAVI_PISTA.get(nome_pista, [nome_pista.lower()]):
        if k == "spa":
            if "_spa_" in "_%s_" % testo.replace("lmu_", "_"):
                return True
        elif k in testo:
            return True
    return False


def calendario(s, gioco, liv):
    """Le gare della stagione: le piste del livello che Otto possiede (se lo ha detto)."""
    piste = SCALE[gioco][liv]["piste"]
    mie = s["profilo"].get("piste") if gioco == LMU else None
    if mie:
        piste = [p for p in piste if p in mie] or list(mie)[:3]
    return piste


def manca_auto(s, gioco, liv):
    mie = s["profilo"].get("auto") if gioco == LMU else None
    c = SCALE[gioco][liv]["classe"]
    return bool(mie) and ("Hypercar" if c == "Hyper" else c) not in mie


def _tempo(ms):
    m, r = divmod(int(ms), 60000)
    return "%d:%06.3f" % (m, r / 1000.0)


def _mediana(v):
    s = sorted(v)
    return s[len(s) // 2] if s else None


def giri_tappa(s, g, gioco, giri):
    """I giri che contano per la tappa: dopo l'ultimo debrief, con la classe d'auto del livello, sulla stessa pista e auto
    (se si è cambiato, vale l'ultima combinazione guidata). Ritorna (giri, quanti_fuori_programma)."""
    classe = SCALE[gioco][g["livello"]]["classe"]
    nuovi = sorted((x for x in giri if x.get("gioco") == gioco and (x.get("ts") or 0) > g["dal"]), key=lambda x: x["ts"])
    buoni = [x for x in nuovi if classe_di(x) == classe]
    if buoni:
        k = (buoni[-1].get("auto"), buoni[-1].get("pista"))
        buoni = [x for x in buoni if (x.get("auto"), x.get("pista")) == k]
    return buoni, len(nuovi) - len(buoni)


def misura(giri):
    """Numeri della sessione come li guarda il box."""
    if not giri:
        return {"giri": 0}
    tutti = [x["tempo_ms"] for x in giri]
    validi = [x for x in giri if x.get("valido", True)]
    best = min(x["tempo_ms"] for x in (validi or giri))
    puliti = [x["tempo_ms"] for x in (validi or giri) if x["tempo_ms"] <= best * 1.07]
    med = _mediana(puliti) or _mediana(tutti)
    cost = (sum(abs(t - med) for t in puliti) / len(puliti) / med * 100) if len(puliti) >= 3 else None
    errori = sum(sum((f.get("blocco") is not None) + bool(f.get("pattina")) for f in x.get("frenate") or []) for x in giri)
    out = {"giri": len(giri), "validi": round(len(validi) * 100.0 / len(giri)), "migliore": best if validi else None,
           "passo": med, "costanza": None if cost is None else round(cost, 2), "errori": round(errori / float(len(giri)), 1)}
    for nome, chiave in (("consumo", "carburante"), ("energia", "energia")):
        v = [x.get(chiave) for x in giri]
        d = [v[i - 1] - v[i] for i in range(1, len(v)) if v[i - 1] is not None and v[i] is not None and v[i - 1] > v[i]]
        if len(d) >= 2:
            out[nome] = round(_mediana(d), 2)
            if nome == "consumo" and giri[-1].get("serbatoio"):
                out["autonomia"] = int(giri[-1]["serbatoio"] / out[nome])
    u = [x.get("usura") for x in giri]
    d = [max(b - a for a, b in zip(u[i - 1], u[i])) for i in range(1, len(u))
         if u[i - 1] and u[i] and None not in u[i - 1] and None not in u[i]]
    d = [x for x in d if x > 0]
    if len(d) >= 2:
        out["usura"] = round(_mediana(d), 2)
    return out


def _giri_da_fare(tappa, minuti, giro_ms):
    s = (giro_ms or 120000) / 1000.0
    if tappa == "qualifica":
        return 5
    quota = 0.5 if tappa == "prove" else 0.6
    return int(max(5 if tappa == "prove" else 6, min(15 if tappa == "prove" else 30, round(minuti * 60 * quota / s))))


def minimo(tappa, n):
    return 2 if tappa == "qualifica" else -(-n * 6 // 10)


def _record(giri, auto, pista, prima_di=None):
    t = [x["tempo_ms"] for x in giri if x.get("auto") == auto and x.get("pista") == pista and x.get("valido", True)
         and (prima_di is None or x.get("ts", 0) <= prima_di)]
    return min(t) if t else None


def titolo_setup(setup, pista, auto):
    return "Setup: %s, %s, %s" % (setup or "Base", pista, auto)


def briefing(s, gioco, giri, setup, adesso):
    g = _gioco(s, gioco, adesso)
    liv = SCALE[gioco][g["livello"]]
    cal = calendario(s, gioco, g["livello"])
    pista = cal[g["gara_n"] % len(cal)]
    tappa = TAPPE[g["tappa"]]
    try:
        minuti = int(s["profilo"].get("minuti") or 45)
    except ValueError:
        minuti = 45
    qui = [x for x in giri if x.get("gioco") == gioco and classe_di(x) == liv["classe"] and pista_e(pista, x)]
    ultimo = qui[-1] if qui else None
    rec = _record(qui, ultimo.get("auto"), ultimo.get("pista"), g["dal"]) if ultimo else None
    n = _giri_da_fare(tappa, minuti, rec)
    auto = (ultimo or {}).get("nome_auto") or liv["auto"]
    if tappa == "prove":
        obiettivo = "Fai %d giri con almeno il %d%% nei limiti pista." % (n, liv["validi"])
        meta = n // 2
        passi = ["Nel gioco: Prove libere, da solo.", "Uscita 1: %d giri tranquilli con il setup di partenza. Impara i punti di frenata." % meta,
                 "Rientra ai box. Se la macchina non ti piace, apri «Box» e cambia UNA cosa.", "Uscita 2: %d giri per vedere se va meglio." % (n - meta)]
        guarda = "Giri nei limiti, dove freni, temperatura delle gomme."
    elif tappa == "qualifica":
        obiettivo = ("Un giro valido entro mezzo secondo dal tuo record (%s)." % _tempo(rec)) if rec else "Segna il tuo primo tempo valido."
        passi = ["Nel gioco: Qualifica (poco carburante).", "Un giro per scaldare gomme e freni, senza forzare.",
                 "3 giri al massimo, ma dentro la pista.", "Un giro di rientro."]
        guarda = "Il giro migliore valido e le gomme al primo giro lanciato."
    else:
        obiettivo = "%d giri di fila: tempi che cambiano al massimo del %.1f%%, %d%% nei limiti." % (n, liv["costanza"], liv["validi"])
        passi = ["Nel gioco: Gara contro il computer, difficoltà che ti lascia lottare.", "Carburante per %d giri più 2." % n,
                 "Primi 2 giri prudenti, poi il tuo ritmo.", "Meglio finire pulito che rischiare un sorpasso."]
        guarda = "Costanza, errori, consumo e usura gomme."
    coach = g["focus"] or {"prove": "Guarda lontano e frena sempre nello stesso punto.",
                           "qualifica": "Frena forte all'inizio e rilascia piano mentre giri.",
                           "gara": "Gas progressivo in uscita: tutto gas solo con il volante quasi dritto."}[tappa]
    if setup:
        base = "Carica «%s», quello che hai salvato." % setup
    elif gioco == F1:
        base = "Setup bilanciato proposto dal gioco."
    else:
        base = "Setup di base del gioco: non toccare niente, chiamalo «Base»."
    return {"gioco": gioco, "livello": liv["nome"], "livello_n": g["livello"] + 1, "livelli": len(SCALE[gioco]),
            "tappa": tappa, "nome_tappa": NOMI_TAPPA[tappa], "gara_n": g["gara_n"] % len(cal) + 1, "gare": len(cal),
            "pista": pista, "auto": auto, "giri": n, "minimo": minimo(tappa, n), "obiettivo": obiettivo, "passi": passi,
            "guarda": guarda, "coach": coach, "setup": titolo_setup(setup, pista, auto), "setup_testo": base,
            "da_provare": g["modifica"], "manca_auto": manca_auto(s, gioco, g["livello"]), "classe": liv["classe"],
            "rec_ms": rec}


def esito_tappa(tappa, liv, m, rec_prima):
    """(centrato, frase con i numeri)."""
    if tappa == "prove":
        return m["validi"] >= liv["validi"], "%d giri, %d%% nei limiti (obiettivo %d%%)." % (m["giri"], m["validi"], liv["validi"])
    if tappa == "qualifica":
        if not m["migliore"]:
            return False, "Nessun giro valido."
        if not rec_prima:
            return True, "Primo tempo di riferimento: %s." % _tempo(m["migliore"])
        d = (m["migliore"] - rec_prima) / 1000.0
        return d <= 0.5, "Miglior giro %s: %.2f secondi %s del tuo record." % (_tempo(m["migliore"]), abs(d), "meglio" if d < 0 else "più lento")
    if m["costanza"] is None:
        return False, "Troppo pochi giri puliti per misurare la costanza."
    ok = m["costanza"] <= liv["costanza"] and m["validi"] >= liv["validi"] and m["errori"] <= liv["errori"]
    return ok, "Costanza %.1f%% (massimo %.1f), nei limiti %d%% (minimo %d), errori a giro %.1f (massimo %.1f)." % (
        m["costanza"], liv["costanza"], m["validi"], liv["validi"], m["errori"], liv["errori"])


def _tecnica(m, giri):
    parti = []
    if m.get("usura") is not None:
        parti.append("gomme consumate %.1f%% a giro" % m["usura"])
    if m.get("consumo") is not None:
        parti.append("%.2f litri a giro%s" % (m["consumo"], " (pieno = %d giri)" % m["autonomia"] if m.get("autonomia") else ""))
    if m.get("energia") is not None:
        parti.append("energia %.1f%% a giro" % m["energia"])
    t = [x["temp"] for x in giri[-3:] if x.get("temp")]
    if t and max(max(a) - min(a) for a in t) > 15:
        parti.append("le gomme non lavorano uguali (oltre 15 gradi di differenza)")
    return ("Dati: " + ", ".join(parti) + ".") if parti else "Dati di gomme e carburante non ancora disponibili."


def _traguardo(s, testo, adesso):
    if not any(t["testo"] == testo for t in s["traguardi"]):
        s["traguardi"].append({"testo": testo, "quando": time.strftime("%d/%m", time.localtime(adesso))})


def criteri_livello(g, liv):
    """Per salire servono 2 delle ultime 3 gare del livello dentro le soglie."""
    gare = [x for x in g["storico"] if x["tappa"] == "gara" and x["livello"] == g["livello"]][-3:]
    return {"fatte": len(gare), "buone": sum(1 for x in gare if x["centrato"]), "servono": 2,
            "testo": "Per salire: 2 delle ultime 3 gare con costanza entro %.1f%%, almeno %d%% dei giri nei limiti, al massimo %.1f errori a giro."
                     % (liv["costanza"], liv["validi"], liv["errori"])}


def _avanza(s, gioco, g, adesso):
    """Passa alla tappa dopo; a fine calendario decide promozione o altra stagione. Ritorna la frase da dire."""
    g["tappa"] += 1
    if g["tappa"] < len(TAPPE):
        return "Prossimo passo: %s sulla stessa pista." % NOMI_TAPPA[TAPPE[g["tappa"]]].lower()
    g["tappa"] = 0
    g["gara_n"] += 1
    cal = calendario(s, gioco, g["livello"])
    if g["gara_n"] < len(cal):
        return "Weekend finito. Prossimo: %s." % cal[g["gara_n"]]
    g["gara_n"] = 0
    liv = SCALE[gioco][g["livello"]]
    c = criteri_livello(g, liv)
    if c["buone"] >= c["servono"]:
        nuovo = g["livello"] + 1
        while nuovo < len(SCALE[gioco]) and manca_auto(s, gioco, nuovo):
            nuovo += 1
        if nuovo < len(SCALE[gioco]):
            g["livello"], g["stagione"], g["focus"] = nuovo, 1, ""
            _traguardo(s, "%s: promosso a %s" % (gioco, SCALE[gioco][nuovo]["nome"]), adesso)
            return "PROMOSSO! Ora sei al livello %s." % SCALE[gioco][nuovo]["nome"]
        _traguardo(s, "%s: stagione vinta al livello più alto" % gioco, adesso)
    g["stagione"] += 1
    return "Stagione finita: gare buone %d (ne servono %d). Si rifà una stagione allo stesso livello." % (c["buone"], c["servono"])


def chiudi_sessione(s, gioco, giri, setup, adesso):
    """Debrief in 3 punti e passo successivo. Con troppo pochi giri la tappa resta."""
    g = _gioco(s, gioco, adesso)
    miei, fuori = giri_tappa(s, g, gioco, giri)
    if not miei:
        return None
    b = briefing(s, gioco, giri, setup, adesso)
    tappa, liv, liv_n = TAPPE[g["tappa"]], SCALE[gioco][g["livello"]], g["livello"]
    m = misura(miei)
    auto, pista = miei[-1].get("auto"), miei[-1].get("pista")
    nome_auto, nome_pista = miei[-1].get("nome_auto") or auto, miei[-1].get("nome_pista") or pista
    rec_prima = _record(giri, auto, pista, g["dal"])
    completa = len(miei) >= b["minimo"]
    centrato, frase = esito_tappa(tappa, liv, m, rec_prima)
    centrato = centrato and completa
    errori = analisi.riassunto(miei)
    punto1 = ("Obiettivo centrato. " if centrato else "Obiettivo non ancora raggiunto. ") + frase if completa else \
        "Solo %d giri: ne servono almeno %d, la tappa resta aperta." % (len(miei), b["minimo"])
    punto2 = ("Da migliorare: " + errori[0] + ".") if errori else "Nessun errore ripetuto nelle staccate: bene."
    if not pista_e(b["pista"], miei[-1]):
        punto1 += " Hai girato a %s invece che a %s: vale lo stesso." % (nome_pista, b["pista"])

    # la modifica di setup provata: si confronta il passo con la sessione prima, stessa auto e pista
    verdetto = ""
    prec = [x for x in g["storico"] if x.get("auto_id") == auto and x.get("pista_id") == pista and x.get("numeri", {}).get("passo")]
    if g["modifica"] and prec and m.get("passo"):
        d = (m["passo"] - prec[-1]["numeri"]["passo"]) / float(prec[-1]["numeri"]["passo"])
        verdetto = "Tienila: sei più veloce." if d < -0.0015 else "Torna indietro: sei più lento." if d > 0.0015 else "Non cambia quasi niente: scegli tu."

    punti = PUNTI[tappa][0 if centrato else 1] if completa else 0
    voce = {"ts": int(adesso), "quando": time.strftime("%d/%m %H:%M", time.localtime(adesso)), "tappa": tappa, "livello": liv_n,
            "pista": nome_pista, "auto": nome_auto, "pista_id": pista, "auto_id": auto, "numeri": m, "centrato": centrato,
            "punti": punti, "setup": titolo_setup(setup, nome_pista, nome_auto), "modifica": g["modifica"], "verdetto": verdetto,
            "completa": completa}
    g["punti"] += punti
    g["storico"] = (g["storico"] + [voce])[-100:]
    g["focus"] = errori[0].split(" (")[0] if errori else ""
    punto3 = _tecnica(m, miei) + ((" Modifica «%s»: %s" % (g["modifica"], verdetto)) if verdetto else "")
    g["modifica"] = ""
    _traguardo(s, "%s: primo debrief" % gioco, adesso)
    if completa and tappa == "gara":
        _traguardo(s, "%s: prima gara completata" % gioco, adesso)
        if m["errori"] == 0 and m["validi"] == 100:
            _traguardo(s, "%s: gara perfetta, nessun errore" % gioco, adesso)
    if m.get("migliore") and rec_prima and m["migliore"] < rec_prima:
        _traguardo(s, "Nuovo record %s con %s: %s" % (nome_pista, nome_auto, _tempo(m["migliore"])), adesso)
    prossimo = _avanza(s, gioco, g, adesso) if completa else "Ripeti questa tappa: bastano %d giri." % b["minimo"]
    g["dal"] = int(miei[-1]["ts"])       # i giri fatti dopo contano per la tappa successiva
    g["ultimo_debrief"] = {"id": voce["ts"], "titolo": "%s a %s" % (NOMI_TAPPA[tappa], nome_pista), "punti": [punto1, punto2, punto3],
                           "prossimo": prossimo, "guadagnati": punti, "numeri": m}
    return g["ultimo_debrief"]


def stato(cartella, gioco, giri, setup="", adesso=None):
    """Tutto quello che serve alle schermate «Adesso» e «La mia carriera»."""
    adesso = adesso or time.time()
    gioco = gioco if gioco in GIOCHI else LMU
    with _lucchetto:
        s = carica(cartella)
        prima = json.dumps(s, sort_keys=True)
        g = _gioco(s, gioco, adesso)
        miei, fuori = giri_tappa(s, g, gioco, giri)
        b = briefing(s, gioco, giri, setup, adesso)
        # passato nel gioco alla sessione dopo (prove -> qualifica -> gara) senza premere niente: si chiude quella prima
        i = next((k for k, x in enumerate(miei) if x.get("sess") != miei[0].get("sess")), 0)
        if i and i >= b["minimo"]:
            chiudi_sessione(s, gioco, [x for x in giri if x.get("ts", 0) <= miei[i - 1]["ts"]], setup, adesso)
            miei, fuori = giri_tappa(s, g, gioco, giri)
            b = briefing(s, gioco, giri, setup, adesso)
        if miei and adesso - miei[-1]["ts"] > INATTIVO_S:
            if len(miei) >= b["minimo"]:
                chiudi_sessione(s, gioco, giri, setup, adesso)
                miei, fuori = [], 0
                b = briefing(s, gioco, giri, setup, adesso)
            elif adesso - miei[-1]["ts"] > SCADUTA_S:
                g["dal"], miei = int(adesso), []
        if json.dumps(s, sort_keys=True) != prima:
            _scrivi(cartella, s)
    liv = SCALE[gioco][g["livello"]]
    cal = calendario(s, gioco, g["livello"])
    scala = [{"n": i + 1, "nome": x["nome"], "scopo": x["scopo"], "auto": x["auto"], "piste": calendario(s, gioco, i),
              "ora": i == g["livello"], "fatto": i < g["livello"]} for i, x in enumerate(SCALE[gioco])]
    stagione = []
    for i, p in enumerate(cal):
        stagione.append({"pista": p, "tappe": [{"nome": NOMI_TAPPA[t], "stato": "fatta" if (i, k) < (g["gara_n"], g["tappa"]) else
                                                "ora" if (i, k) == (g["gara_n"], g["tappa"]) else ""} for k, t in enumerate(TAPPE)]})
    viste = sorted({classe_di(x) for x in giri if x.get("gioco") == LMU})
    note = {"auto": [("Hypercar" if c == "Hyper" else c) for c in viste],
            "piste": [p for p in DOMANDE[1]["scelte"] if any(x.get("gioco") == LMU and pista_e(p, x) for x in giri)]}
    domanda = next((dict(d, gia=note.get(d["id"], [])) for d in DOMANDE if d["id"] not in s["profilo"]), None)
    return {"gioco": gioco, "briefing": b, "fatti": len(miei), "fuori": fuori, "numeri": misura(miei) if miei else None,
            "debrief": g["ultimo_debrief"], "punti": g["punti"], "stagione_n": g["stagione"], "scala": scala, "stagione": stagione,
            "criteri": criteri_livello(g, liv), "storico": list(reversed(g["storico"][-12:])), "traguardi": list(reversed(s["traguardi"][-12:])),
            "profilo": s["profilo"], "domanda": domanda}


def azione(cartella, gioco, giri, che, valore=None, setup="", adesso=None):
    """Tasti di Otto: fine sessione, salta tappa, cambia livello, risposta a una domanda, modifica di setup da provare."""
    adesso = adesso or time.time()
    gioco = gioco if gioco in GIOCHI else LMU
    with _lucchetto:
        s = carica(cartella)
        g = _gioco(s, gioco, adesso)
        if che == "chiudi":
            chiudi_sessione(s, gioco, giri, setup, adesso)
        elif che == "salta":
            # il valore è la tappa che si vedeva sullo schermo: un doppio tocco non ne salta due
            if valore in (None, TAPPE[g["tappa"]]):
                g["ultimo_debrief"] = None
                _avanza(s, gioco, g, adesso)
                g["dal"] = int(adesso)
        elif che == "livello":
            n = int(valore) - 1
            if 0 <= n < len(SCALE[gioco]) and n != g["livello"]:
                g.update(livello=n, gara_n=0, tappa=0, stagione=1, focus="", modifica="", ultimo_debrief=None, dal=int(adesso))
        elif che == "risposta":
            d = next((x for x in DOMANDE if x["id"] == (valore or {}).get("id")), None)
            if d:
                scelte = [x for x in (valore.get("scelte") or []) if x in d["scelte"]]
                if scelte:
                    s["profilo"][d["id"]] = scelte if d["multi"] else scelte[0]
                    lg = _gioco(s, LMU, adesso)
                    if d["id"] == "livello" and not lg["storico"]:
                        lg.update(livello=LIVELLO_DA_RISPOSTA[scelte[0]], gara_n=0, tappa=0)
        elif che == "rifai_domande":
            s["profilo"] = {}
        elif che == "modifica":
            g["modifica"] = str(valore or "").strip()[:200]
        _scrivi(cartella, s)
    return stato(cartella, gioco, giri, setup, adesso)


def radio(cartella, giri_sessione):
    """Frase dell'ingegnere dopo un giro, legata al programma: metà e fine. None = niente da dire."""
    if not giri_sessione:
        return None
    gioco = giri_sessione[-1].get("gioco")
    if gioco not in GIOCHI:
        return None
    with _lucchetto:
        s = carica(cartella)
        if gioco not in s["giochi"]:
            return None
        g = _gioco(s, gioco, time.time())
        miei, _ = giri_tappa(s, g, gioco, giri_sessione)
        if not miei or miei[-1] is not giri_sessione[-1]:
            return None
        b = briefing(s, gioco, giri_sessione, "", time.time())
    n, tot = len(miei), b["giri"]
    if n == tot:
        return "Programma finito: %d giri. Rientra ai box per il debrief." % n
    if n == tot // 2 and tot >= 6:
        return "Metà programma: %d giri su %d." % (n, tot)
    return None
