# -*- coding: utf-8 -*-
"""Carriera da pilota con il metodo di una squadra vera: briefing, sessione, debrief, passo successivo.

Solo calcoli sui giri già salvati (analisi.py): niente letture in più dal gioco.
Scala, soglie e punti sono IPOTESI da tarare sui giri veri (vedi CARRIERA.md)."""
import json
import math
import os
import re
import threading
import time

from . import analisi, benzina_gara, scuola

LMU, ACC, F1 = "Le Mans Ultimate", "ACC", "F1 25"
GIOCHI = (LMU, ACC, F1)
INATTIVO_S = 1200          # 20 minuti senza giri: la sessione è finita, il debrief si prepara da solo
SCADUTA_S = 43200          # giri sparsi di mezza giornata fa che non bastano per una sessione: si ricomincia
TAPPE = ["prove", "qualifica", "gara"]
NOMI_TAPPA = {"prove": "Prove libere", "qualifica": "Qualifica", "gara": "Gara"}
PUNTI = {"prove": (5, 2), "qualifica": (10, 4), "gara": (25, 10)}      # obiettivo centrato / non centrato
RANGO = {"GT4": 0, "LMGT3": 1, "GTE": 1, "LMP3": 1, "GT3": 1, "F1": 1, "LMP2": 2, "Hyper": 3}
CLASSI = {LMU: ["LMGT3", "LMP2", "Hyper"], ACC: ["GT3", "GT4"], F1: ["F1"]}
AUTO_GENERICA = {"LMGT3": "Una LMGT3", "LMP2": "Oreca 07 LMP2", "Hyper": "Una hypercar", "GT3": "Una GT3",
                 "GT4": "Una GT4", "F1": "La squadra che preferisci"}


def _liv(nome, classe, auto, piste, costanza, validi, errori, scopo):
    return {"nome": nome, "classe": classe, "auto": auto, "piste": piste, "costanza": costanza, "validi": validi,
            "errori": errori, "scopo": scopo}


# costanza = di quanto cambiano in media i tempi (%); validi = % di giri nei limiti; errori = blocchi e pattinamenti a giro
SCALE = {
    LMU: [
        _liv("Rookie GT3", "LMGT3", "Ferrari 296 LMGT3", ["Monza", "Portimão", "Bahrain"], 1.2, 70, 3.0, "Finire i giri puliti, nei limiti pista."),
        _liv("Pilota GT3", "LMGT3", "La stessa LMGT3 di prima", ["Spa", "Imola", "Fuji"], 1.0, 80, 2.0, "Passo costante in gara."),
        _liv("Prototipo LMP2", "LMP2", "Oreca 07 LMP2", ["Bahrain", "Spa", "Sebring"], 0.9, 85, 1.5, "Imparare il carico aerodinamico."),
        _liv("Debutto Hypercar", "Hyper", "Ferrari 499P", ["Monza", "Fuji", "Interlagos"], 0.8, 85, 1.5, "Gestire energia, gomme e frenata."),
        _liv("Hypercar WEC", "Hyper", "La tua hypercar", ["Spa", "Bahrain", "Le Mans"], 0.6, 90, 1.0, "Gare lunghe fino a Le Mans."),
    ],
    ACC: [
        _liv("GT3 base", "GT3", "Ferrari 296 GT3", ["Monza", "Misano", "Imola"], 1.2, 75, 2.5, "Giri puliti con una GT3."),
        _liv("GT3 passo gara", "GT3", "La tua GT3", ["Spa", "Barcelona", "Zandvoort"], 0.9, 85, 1.5, "Passo costante."),
        _liv("GT3 endurance", "GT3", "La tua GT3", ["Spa", "Paul Ricard", "Monza"], 0.7, 90, 1.0, "Gare lunghe stile GTWC."),
        _liv("GT3 da campionato", "GT3", "La tua GT3", ["Nürburgring", "Brands Hatch", "Silverstone"], 0.6, 92, 0.8, "Piste difficili, gare pulite a livello GT World Challenge."),
    ],
    F1: [
        dict(_liv("F1 con aiuti", "F1", "Una squadra di metà gruppo", ["Austria", "Monza", "Bahrain"], 1.8, 60, 4.0, "Guidare e lasciare che Simapex raccolga i dati: nessun setup da toccare."), solo_dati=True),
        _liv("F1 senza aiuti", "F1", "La squadra che preferisci", ["Spagna", "Silverstone", "Suzuka"], 0.8, 85, 2.0, "Togliere un aiuto alla volta."),
        _liv("F1 distanza gara", "F1", "La squadra che preferisci", ["Spa", "Interlagos", "Austin"], 0.6, 90, 1.5, "Gare lunghe, gomme e benzina sotto controllo."),
    ],
}

# nome della pista -> pezzi di testo che il gioco usa
CHIAVI_PISTA = {
    "Monza": ["monza"], "Portimão": ["portim", "algarve"], "Bahrain": ["bahrain", "sakhir"], "Spa": ["francorchamps", "lmu_spa", "spa"],
    "Imola": ["imola", "enzo"], "Fuji": ["fuji"], "Sebring": ["sebring"], "Interlagos": ["interlagos", "carlos_pace", "brazil"],
    "Le Mans": ["sarthe", "le_mans", "lemans", "24_heures"], "COTA": ["americas", "cota", "texas"], "Qatar": ["lusail", "qatar", "losail"],
    "Misano": ["misano"], "Barcelona": ["barcelona", "catalun"], "Zandvoort": ["zandvoort"], "Paul Ricard": ["ricard"],
    "Austria": ["austria", "red_bull", "spielberg"], "Spagna": ["spain", "spagna", "catalun", "barcelona"],
    "Silverstone": ["silverstone"], "Suzuka": ["suzuka"], "Nürburgring": ["nurburg", "nuerburg"],
    "Brands Hatch": ["brands"], "Austin": ["austin", "cota", "americas"],
}

# q28b: la prossima gara in calendario (la mette il programma: funzione (gioco, adesso) -> dict o None).
# dict: {"corta": «Imola», "pista": testo del calendario, "quando": «2027-01-05 21:15», "giorni": 20, "nome": campionato,
#        "sessioni": [{"tipo": «Gara», "durata": «60m»}]}
GARA_VICINA = [None]


def _gara_vicina(gioco, adesso):
    f = GARA_VICINA[0]
    if not f or gioco != LMU:
        return None
    try:
        return f(gioco, adesso)
    except Exception:
        return None


def corta_da_testo(testo):
    """«Imola (WEC)» -> «Imola» (stesse parole di CHIAVI_PISTA); None se non si riconosce."""
    t = re.sub(r"\(.*?\)", " ", str(testo or "").lower()).replace("_", " ")
    for nome, chiavi in CHIAVI_PISTA.items():
        for k in chiavi + [nome.lower()]:
            k = k.replace("_", " ")
            if (re.search(r"(^|\W)spa(\W|$)", t) if k == "spa" else k in t):
                return nome
    return None


DOMANDE = [
    {"id": "auto", "testo": "Quali auto hai in Le Mans Ultimate?", "multi": True, "scelte": ["LMGT3", "LMP2", "Hypercar"]},
    {"id": "piste", "testo": "Quali piste hai in Le Mans Ultimate?", "multi": True,
     "scelte": ["Monza", "Portimão", "Bahrain", "Spa", "Imola", "Fuji", "Sebring", "Interlagos", "Le Mans", "COTA", "Qatar"]},
    {"id": "livello", "testo": "Da dove vuoi partire?", "multi": False,
     "scelte": ["Da zero", "Me la cavo con le GT3", "Guido già le hypercar"]},
    {"id": "minuti", "testo": "Quanti minuti giochi di solito per volta?", "multi": False, "scelte": ["30", "45", "60", "90"]},
    {"id": "obiettivo", "testo": "Cosa ti interessa di più?", "multi": False, "scelte": ["Gare vere online", "Fare tempi", "Divertirmi"]},
]
SOLO_LMU = ("auto", "piste", "livello")      # le altre risposte (minuti, obiettivo) valgono per il pilota in ogni gioco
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


# IL PROFILO DA PILOTA è uno solo (come guidi, punto debole, costanza, storico) e vale in tutti i giochi.
# Il tipo di problema non dipende dalla pista: così un punto debole visto in un gioco aiuta l'ingegnere negli altri.
DEBOLEZZE = {
    "blocco": "tendi a bloccare le ruote in frenata: premi forte subito, poi alleggerisci il pedale mentre giri.",
    "pattina": "in uscita di curva le ruote dietro pattinano: apri il gas più piano, tutto gas solo con il volante quasi dritto.",
    "presto": "freni troppo presto: sposta la frenata un po' più in là, di pochi metri alla volta.",
    "tardi": "freni troppo tardi e perdi velocità in curva: anticipa un filo la frenata.",
    "lento": "in curva sei più piano del tuo meglio: rilascia il freno più dolcemente.",
    "gas": "apri il gas in ritardo in uscita: raddrizza il volante prima e apri.",
}
NOMI_DEBOLEZZE = {"blocco": "frenata (ruote bloccate)", "pattina": "uscita di curva (ruote che pattinano)", "presto": "frenata troppo presto",
                   "tardi": "frenata troppo tardi", "lento": "velocità in curva", "gas": "gas in uscita"}


def _tipi_problemi(miei):
    """Quante volte, nei giri della sessione, compare ogni tipo di problema (senza il numero della curva)."""
    puliti = [x for x in miei if x.get("tempo_ms")]
    if len(miei) < 2 or not puliti:
        return {}
    rif = min(puliti, key=lambda x: x["tempo_ms"])
    out = {}
    for x in miei:
        for k in {re.sub(r"\d+", "", p["k"]) for p in analisi.problemi(x, rif)}:
            out[k] = out.get(k, 0) + 1
    return out


def _pilota_aggiorna(s, gioco, miei, m, adesso):
    p = s.setdefault("pilota", {})
    v = p.setdefault("sessioni", [])
    v.append({"gioco": gioco, "ts": int(adesso), "giri": len(miei), "tipi": _tipi_problemi(miei), "costanza": m.get("costanza")})
    p["sessioni"] = v[-15:]


def pilota(s):
    """Il profilo condiviso: punto debole (il tipo di errore più frequente nelle ultime sessioni, in qualunque gioco) e costanza."""
    v = (s.get("pilota") or {}).get("sessioni") or []
    peso = {}
    for x in v:
        for k, n in (x.get("tipi") or {}).items():
            if k in DEBOLEZZE:
                peso[k] = peso.get(k, 0) + n / float(max(1, x.get("giri") or 1))
    debole = max(peso, key=peso.get) if peso and max(peso.values()) >= 0.5 else None
    cost = [x["costanza"] for x in v[-6:] if x.get("costanza") is not None]
    return {"sessioni": len(v), "giochi": sorted({x["gioco"] for x in v}), "debole": NOMI_DEBOLEZZE.get(debole), "debole_k": debole,
            "consiglio": ("Il tuo punto debole, in ogni gioco: " + DEBOLEZZE[debole]) if debole else "",
            "costanza": round(sum(cost) / len(cost), 2) if cost else None}


def _gioco(s, gioco, adesso):
    g = s["giochi"].setdefault(gioco, {})
    for k, v in (("livello", 0), ("punti", 0), ("storico", []),
                 ("dal", int(adesso)), ("modifica", ""), ("focus", ""), ("ultimo_debrief", None),
                 ("scelta", None), ("tipo", ""), ("idea", 0)):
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


def piste_livello(s, gioco, liv):
    """Le piste consigliate al livello: solo quelle che Otto possiede (se lo ha detto)."""
    piste = SCALE[gioco][liv]["piste"]
    mie = s["profilo"].get("piste") if gioco == LMU else None
    if mie:
        piste = [p for p in piste if p in mie] or list(mie)[:3]
    return piste


def piste_gioco(gioco):
    if gioco == LMU:
        return next(d["scelte"] for d in DOMANDE if d["id"] == "piste")
    return list(dict.fromkeys(p for liv in SCALE[gioco] for p in liv["piste"]))


def nome_corto(gioco, x):
    """Il nome breve della pista guidata; se non la conosco, quello del gioco."""
    return next((p for p in piste_gioco(gioco) if pista_e(p, x)), None) or x.get("nome_pista") or x.get("pista") or "?"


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


def tipo_da(sessione):
    """Il tipo di sessione detto dal gioco (None se non si capisce)."""
    if isinstance(sessione, int):        # nei giri veri il gioco la scrive come numero
        return TAPPE[sessione] if 0 <= sessione < 3 else None
    t = str(sessione or "").lower()
    if "qualif" in t:
        return "qualifica"
    if "gara" in t or "race" in t or "sprint" in t:
        return "gara"
    return "prove" if "prov" in t or "practice" in t else None


def _chiave(x):
    return (x.get("auto"), x.get("pista"), x.get("sess"))


def blocchi(g, gioco, giri):
    """I giri non ancora guardati, divisi a ogni cambio di auto, pista o sessione."""
    out = []
    for x in sorted((x for x in giri if x.get("gioco") == gioco and (x.get("ts") or 0) > g["dal"]), key=lambda x: x["ts"]):
        if out and _chiave(out[-1][-1]) == _chiave(x):
            out[-1].append(x)
        else:
            out.append([x])
    return out


def in_corso(g, gioco, giri, live=None):
    """I giri della sessione di adesso. Vuoto se nel gioco si è già su un'altra auto, pista o sessione."""
    b = blocchi(g, gioco, giri)
    if not b:
        return []
    if live:
        x = b[-1][-1]
        if (live.get("auto"), live.get("pista")) != (x.get("auto"), x.get("pista")):
            return []
        if live.get("sessione") not in (None, "") and live["sessione"] != x.get("sess"):
            return []
    return b[-1]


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


# ===== L'INSEGNANTE (q06, 10/12/2026): oggi PROVA LIBERA da solo o WEEKEND DI GARA, con pista, auto, durata e obiettivo =====
# Tutto calcolato dallo storico delle sessioni già chiuse (a fine sessione), mai dai giri in diretta.
# Cosa insegna ogni pista (ipotesi): frenata = staccate forti dopo rettilinei; uscita = curve lente in trazione;
# curva = curve veloci da fare con velocità; limiti = cordoli e limiti pista severi; costanza = giro lungo e vario.
TRATTI = {"Monza": "frenata", "Bahrain": "frenata", "Austria": "frenata", "Fuji": "frenata", "Barcelona": "curva",
          "Spagna": "curva", "Portimão": "uscita", "Misano": "uscita", "Interlagos": "uscita", "Imola": "limiti",
          "Zandvoort": "limiti", "Spa": "curva", "Silverstone": "curva", "Suzuka": "curva", "Austin": "curva", "COTA": "curva",
          "Sebring": "costanza", "Le Mans": "costanza", "Paul Ricard": "limiti", "Nürburgring": "costanza",
          "Brands Hatch": "uscita", "Qatar": "curva"}
TIPO_DEBOLEZZA = {"blocco": "frenata", "presto": "frenata", "tardi": "frenata", "pattina": "uscita", "gas": "uscita", "lento": "curva"}
LEZIONE = {"blocco": "Impara a frenare forte senza bloccare le ruote a %s", "presto": "Impara a frenare più tardi a %s",
           "tardi": "Impara a frenare un filo prima e uscire più veloce a %s",
           "pattina": "Impara ad aprire il gas piano in uscita di curva a %s", "gas": "Impara ad aprire il gas prima in uscita di curva a %s",
           "lento": "Impara a portare più velocità in curva a %s", "limiti": "Impara a restare dentro la pista a %s",
           "costanza": "Impara a fare giri tutti uguali a %s", "nuova": "Impara la pista: dove frenare e dove girare a %s"}
# minuti di gara per livello (all'inizio 10-15, poi più lunga); F1 25: le distanze del gioco
GARA_MIN = {LMU: [12, 15, 20, 25, 30], ACC: [12, 18, 25, 30], F1: [8, 20, 30]}
F1_DISTANZA = ["5 giri", "25%", "35%"]
GIRO_TIPICO_S = {"Le Mans": 225, "Spa": 140, "Nürburgring": 115, "Sebring": 120, "Portimão": 105, "Bahrain": 115, "Fuji": 100,
                 "Interlagos": 95, "Monza": 108, "Imola": 102, "COTA": 125, "Qatar": 113, "Misano": 95, "Barcelona": 104,
                 "Zandvoort": 96, "Paul Ricard": 115, "Brands Hatch": 85, "Silverstone": 118}


def _debole_chiave(s):
    """Il punto debole del pilota come chiave (blocco, pattina...) o None."""
    nome = pilota(s)["debole"]
    return next((k for k, v in NOMI_DEBOLEZZE.items() if v == nome), None)


def _durata(gioco, liv_n, minuti, pista, giro_ms=None):
    """Quanto dura ogni parte, in minuti e giri (circa): prova libera da sola, prove e qualifica del weekend, gara."""
    gara = GARA_MIN[gioco][min(liv_n, len(GARA_MIN[gioco]) - 1)]
    if gioco != F1:
        gara = max(10, min(gara, int(minuti * 0.6) // 5 * 5 or 10))      # il weekend deve stare nel tempo che hai
    giro_s = (giro_ms / 1000.0) if giro_ms else (88 if gioco == F1 else GIRO_TIPICO_S.get(pista, 110))
    libera = max(20, min(40, minuti if minuti < 40 else 20 + 5 * liv_n))
    prove = 10 if liv_n < 2 else 15
    out = {"libera_min": libera, "libera_giri": max(5, int(round(libera * 60 / giro_s))), "prove_min": prove,
           "prove_giri": max(5, int(round(prove * 60 / giro_s))),
           "qualifica_min": 10, "gara_min": gara, "gara_giri": max(5, int(round(gara * 60 / giro_s)))}
    if gioco == F1:
        out["gara_giri"] = 5 if liv_n == 0 else out["gara_giri"]
        out["f1_distanza"] = F1_DISTANZA[min(liv_n, 2)]
    return out


def _fasi_storico(g):
    """Prove libere da solo dall'ultima gara, giorni dall'ultima gara, ultima sessione completa."""
    complete = [v for v in g["storico"] if v.get("completa")]
    ultima_gara = next((v for v in reversed(complete) if v["tappa"] == "gara"), None)
    dopo = [v for v in complete if not ultima_gara or v["ts"] > ultima_gara["ts"]]
    libere = [v for v in dopo if v["tappa"] == "prove" and not v.get("weekend")]
    return libere, ultima_gara, (complete[-1] if complete else None)


def piano(s, g, gioco, adesso):
    """Il tipo di giornata: «libera» (allenamento mirato) o «weekend» (prove, qualifica, gara), il perché e il passo del weekend."""
    liv = SCALE[gioco][g["livello"]]
    libere, ultima_gara, ultima = _fasi_storico(g)
    debole = _debole_chiave(s)
    n = (ultima or {}).get("numeri") or {}
    buono = n.get("costanza") is not None and n["costanza"] <= liv["costanza"] * 1.25 and n.get("validi", 0) >= liv["validi"] - 5
    rif = (ultima_gara or {}).get("ts") or (g["storico"][0]["ts"] if g["storico"] else adesso)
    giorni = int((adesso - rif) // 86400)
    in_corso_w = bool(ultima and ultima.get("weekend") and ultima["tappa"] != "gara")
    if in_corso_w:
        tipo, perche = "weekend", "Il weekend è già cominciato: si continua da dove ti sei fermato."
    elif len(libere) >= 3:
        tipo, perche = "weekend", "Hai fatto %d prove libere dall'ultima gara: è ora di vedere cosa hai imparato." % len(libere)
    elif len(libere) >= 2 and (buono or not debole):
        tipo, perche = "weekend", ("I tuoi giri sono regolari (differenza media tra un giro e l'altro: %s%%): sei pronto per una gara." % ("%g" % n["costanza"]).replace(".", ",")
                                   if buono else "Hai fatto 2 prove libere: adesso una gara per metterti alla prova.")
    elif libere and giorni >= 5 and buono:
        tipo, perche = "weekend", "Sono passati %d giorni dall'ultima gara e i tuoi giri sono regolari." % giorni
    else:
        tipo = "libera"
        if not g["storico"]:
            perche = "Sei all'inizio: prima si impara la pista con calma, senza avversari."
        elif debole:
            perche = "Nelle ultime sessioni il problema più frequente è: %s. Lo si corregge da soli, senza la pressione della gara." % NOMI_DEBOLEZZE[debole]
        elif n.get("validi") is not None and n["validi"] < liv["validi"]:
            perche = "Nell'ultima sessione troppi giri sono finiti fuori pista: prima si impara a restare dentro."
        else:
            perche = "I tempi cambiano ancora troppo da un giro all'altro: un allenamento tranquillo li rende più regolari."
    mancano = max(1, 2 - len(libere))
    seconda = ("Una gara vera mette alla prova quello che hai imparato: prove libere, qualifica e gara di fila, come un weekend vero."
               if tipo == "weekend" else ("Ancora %s, poi ti propongo un weekend di gara." % ("una prova libera" if mancano == 1 else "%d prove libere" % mancano)))
    # passo del weekend: dopo la qualifica la gara, dopo le prove del weekend la qualifica
    passo = "prove"
    if tipo == "weekend" and in_corso_w:
        passo = "gara" if ultima["tappa"] == "qualifica" else "qualifica"
    return {"tipo": tipo, "perche": [perche, seconda], "debole": debole, "libere": len(libere), "passo": passo,
            "pista_weekend": (ultima or {}).get("corta") if in_corso_w else (libere[-1].get("corta") if libere else None)}


def _data_it(quando):
    try:
        m = re.match(r"\d{4}-(\d\d)-(\d\d)", str(quando))
        return "%d/%d" % (int(m.group(2)), int(m.group(1)))
    except Exception:
        return str(quando or "")[:10]


def _durate_gara(gara):
    """Le sessioni vere del campionato (prove, qualifica, gara) nello stesso formato della scheda."""
    nomi = {"prove": "Prove libere", "qualifica": "Qualifica", "gara": "Gara"}
    out = []
    for x in gara.get("sessioni") or []:
        t = str(x.get("tipo") or "").lower()
        m = re.match(r"\s*(\d+)\s*(h|m)?", str(x.get("durata") or "").lower())
        for k, nome in nomi.items():
            if k in t and m:
                minuti = int(m.group(1)) * (60 if m.group(2) == "h" else 1)
                out.append([nome, "%d minuti" % minuti])
    return out if len(out) == 3 else []


def consiglio(s, g, gioco, k, p, liv_n, minuti, rec_ms, pista_nuova):
    """La scheda «Oggi ti consiglio» in parole semplici."""
    pista, auto = k["pista"], k["auto"]
    d = _durata(gioco, liv_n, minuti, pista, rec_ms)
    if p["tipo"] == "weekend":
        nomi = {"prove": "Prove libere", "qualifica": "Qualifica", "gara": "Gara"}
        gara_t = ("%s (circa %d minuti)" % (d["f1_distanza"], d["gara_min"])) if gioco == F1 else "%d minuti, circa %d giri" % (d["gara_min"], d["gara_giri"])
        durata = [["Prove libere", "%d minuti, circa %d giri" % (d["prove_min"], d["prove_giri"])], ["Qualifica", "%d minuti" % d["qualifica_min"]], ["Gara", gara_t]]
        obiettivo = "Metti alla prova quello che hai imparato: una gara pulita a %s" % pista
        if p["passo"] != "prove":
            obiettivo = "Oggi tocca alla %s del weekend a %s" % (nomi[p["passo"]].lower(), pista)
        come = ("Nel gioco crea un weekend contro il computer (prove, qualifica, gara) con una difficoltà che ti lascia lottare. "
                "Finisci la gara senza rischiare: conta più arrivare pulito che sorpassare.")
    else:
        chiave = "nuova" if pista_nuova else (p["debole"] or ("limiti" if TRATTI.get(pista) == "limiti" else "costanza"))
        obiettivo = LEZIONE[chiave] % pista
        durata = [["Prova libera", "%d minuti, circa %d giri" % (d["libera_min"], d["libera_giri"])]]
        come = "Nel gioco scegli Prova libera (o Allenamento), da solo in pista. Una cosa sola in testa, a ogni giro."
    perche = list(p["perche"])
    gara = _gara_vicina(gioco, time.time())
    if gara and gara.get("corta") == pista:
        perche = ["Il %s hai la gara «%s» a %s (tra %d giorni): questa sessione ti prepara." % (
            _data_it(gara.get("quando")), gara.get("nome") or "in calendario", pista, max(0, int(gara.get("giorni") or 0)))] + perche[1:]
        vere = _durate_gara(gara)
        if vere and p["tipo"] == "weekend":
            durata = vere
    elif pista_nuova and p["tipo"] == "libera" and g["storico"]:
        perche[0] = "Questa pista non l'hai ancora guidata con quest'auto: prima si impara dove frenare e dove girare."
    return {"tipo": p["tipo"], "titolo": "WEEKEND DI GARA" if p["tipo"] == "weekend" else "PROVA LIBERA",
            "pista": pista, "auto": auto, "durata": durata, "obiettivo": obiettivo + ".", "perche": perche, "come": come,
            "passo": p["passo"], "gara_giri": d["gara_giri"], "libera_giri": d["libera_giri"], "prove_giri": d["prove_giri"]}


def combinazione(s, g, gioco, giri, live=None, p=None):
    """Su cosa si lavora: prima quello che si vede nel gioco, poi la scelta di Otto, altrimenti un consiglio."""
    liv = SCALE[gioco][g["livello"]]
    miei = in_corso(g, gioco, giri, live)
    x = live or (miei[-1] if miei else None)
    if x:
        x = dict(x, gioco=gioco)
        return {"fonte": "gioco", "pista": nome_corto(gioco, x), "classe": classe_di(x),
                "auto": x.get("nome_auto") or x.get("auto") or liv["auto"], "auto_id": x.get("auto")}
    if g["scelta"]:
        pista, classe, fonte = g["scelta"]["pista"], g["scelta"]["classe"], "tua"
    else:
        # il consiglio: per un weekend la pista dove ti sei allenato; per una prova libera quella che insegna
        # ciò che ti serve (punto debole), poi la pista del livello guidata da più tempo (o mai)
        p = p or piano(s, g, gioco, time.time())
        piste = list(piste_livello(s, gioco, g["livello"]))
        gara = _gara_vicina(gioco, time.time())
        if gara and gara.get("corta") and gara["corta"] not in piste:       # la gara in calendario conta piu' del livello
            piste.insert(0, gara["corta"])
        ultima = {pp: max([v["ts"] for v in g["storico"] if v.get("corta") == pp] or [0]) for pp in piste}
        serve = TIPO_DEBOLEZZA.get(p["debole"]) if p["tipo"] == "libera" else None
        ordine = sorted(piste, key=lambda pp: (0 if gara and pp == gara.get("corta") else 1,
                                               0 if p["tipo"] == "weekend" and pp == p["pista_weekend"] else 1,
                                               0 if serve and TRATTI.get(pp) == serve else 1, ultima[pp]))
        pista, classe, fonte = ordine[g["idea"] % len(ordine)], liv["classe"], "consiglio"
    usata = next((y for y in reversed(giri) if y.get("gioco") == gioco and classe_di(y) == classe and pista_e(pista, y)), None)
    auto = (usata or {}).get("nome_auto") or (liv["auto"] if classe == liv["classe"] else AUTO_GENERICA[classe])
    return {"fonte": fonte, "pista": pista, "classe": classe, "auto": auto, "auto_id": (usata or {}).get("auto")}


def soglie(liv, classe):
    """Con un'auto più impegnativa del livello l'obiettivo della giornata è un po' più morbido."""
    if RANGO.get(classe, 1) <= RANGO[liv["classe"]]:
        return liv
    return dict(liv, costanza=round(liv["costanza"] * 1.3, 1), validi=liv["validi"] - 10, errori=liv["errori"] + 0.5)


def tipo_sessione(g, k, giri_ora, live=None, p=None):
    """Comanda il gioco; se non lo dice, la scelta di Otto; altrimenti il consiglio dell'insegnante
    (prova libera = prove; weekend = prove, qualifica, gara di fila)."""
    dal_gioco = tipo_da(live.get("sessione")) if live else None
    dal_gioco = dal_gioco or (tipo_da(giri_ora[-1].get("sess")) if giri_ora else None)
    if dal_gioco or g["tipo"]:
        return dal_gioco or g["tipo"]
    if p:
        return p["passo"] if p["tipo"] == "weekend" else "prove"
    qui = [v for v in g["storico"] if v.get("corta") == k["pista"] and v.get("completa")]
    return TAPPE[(TAPPE.index(qui[-1]["tappa"]) + 1) % len(TAPPE)] if qui else TAPPE[0]


def briefing(s, gioco, giri, setup, adesso, live=None):
    g = _gioco(s, gioco, adesso)
    liv = SCALE[gioco][g["livello"]]
    p = piano(s, g, gioco, adesso)
    k = combinazione(s, g, gioco, giri, live, p)
    tappa = tipo_sessione(g, k, in_corso(g, gioco, giri, live), live, p)
    pista, auto = k["pista"], k["auto"]
    obj = soglie(liv, k["classe"])
    try:
        minuti = int(s["profilo"].get("minuti") or 45)
    except ValueError:
        minuti = 45
    qui = [x for x in giri if x.get("gioco") == gioco and (x.get("ts") or 0) <= g["dal"] and classe_di(x) == k["classe"]
           and nome_corto(gioco, x) == pista and (not k["auto_id"] or x.get("auto") == k["auto_id"])]
    rec = _record(qui, qui[-1].get("auto"), qui[-1].get("pista")) if qui else None
    n = _giri_da_fare(tappa, minuti, rec)
    cons = consiglio(s, g, gioco, k, p, g["livello"], minuti, rec, not qui)
    if tappa == "gara" and p["tipo"] == "weekend":
        n = cons["gara_giri"]                     # la durata della gara cresce con il livello
    elif tappa == "prove":                    # stessi giri scritti nella scheda «Oggi ti consiglio»
        n = cons["libera_giri"] if p["tipo"] == "libera" else cons["prove_giri"]
    if tappa == "prove":
        obiettivo = "Fai %d giri con almeno il %d%% nei limiti pista." % (n, obj["validi"])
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
        obiettivo = "%d giri di fila: tempi che cambiano al massimo del %.1f%%, %d%% nei limiti." % (n, obj["costanza"], obj["validi"])
        carb = "Carburante per %d giri più 2." % n
        try:      # q28b: con il consumo misurato su quest'auto e pista si dicono anche i litri (il 16/12 si partiva con 85 litri per 8 giri)
            st = benzina_gara.dai_giri(qui, k["auto_id"], qui[-1].get("pista")) if qui else None
            if st and st.get("consumo"):
                carb += " Circa %d litri (%s a giro): non partire con il pieno." % (math.ceil(st["consumo"] * (n + 2)), ("%g" % st["consumo"]).replace(".", ","))
        except Exception:
            pass
        passi = ["Nel gioco: Gara contro il computer, difficoltà che ti lascia lottare.", carb,
                 "Primi 2 giri prudenti, poi il tuo ritmo.", "Meglio finire pulito che rischiare un sorpasso."]
        guarda = "Costanza, errori, consumo e usura gomme."
    coach = g["focus"] or pilota(s)["consiglio"] or {"prove": "Guarda lontano e frena sempre nello stesso punto.",
                           "qualifica": "Frena forte all'inizio e rilascia piano mentre giri.",
                           "gara": "Gas progressivo in uscita: tutto gas solo con il volante quasi dritto."}[tappa]
    if liv.get("solo_dati"):
        base = "Lascia il setup del gioco com'è: per ora si guida e si raccolgono i dati."
        passi = [("Rientra ai box: il setup non si tocca, per ora si raccolgono solo i dati." if "Box" in x else x) for x in passi]
        obiettivo = "Fai %d giri e guida come ti viene: Simapex raccoglie i dati, non c'è niente da toccare." % n if tappa != "qualifica" else obiettivo
    elif setup:
        base = "Carica «%s», quello che hai salvato." % setup
    elif gioco == F1:
        base = "Setup bilanciato proposto dal gioco."
    else:
        base = "Setup di base del gioco: non toccare niente, chiamalo «Base»."
    differenza = RANGO.get(k["classe"], 1) - RANGO[liv["classe"]]
    nota = ""
    if differenza > 0:
        nota = "Auto più impegnativa del tuo livello: goditela, l'obiettivo è un po' più facile."
    elif differenza < 0:
        nota = "Auto più facile del tuo livello: fai punti e record, ma non conta per salire."
    return {"gioco": gioco, "livello": liv["nome"], "livello_n": g["livello"] + 1, "livelli": len(SCALE[gioco]),
            "tappa": tappa, "nome_tappa": NOMI_TAPPA[tappa], "fonte": k["fonte"], "nota": nota,
            "pista": pista, "auto": auto, "giri": n, "minimo": minimo(tappa, n), "obiettivo": obiettivo, "passi": passi,
            "guarda": guarda, "coach": coach, "setup": titolo_setup(setup, pista, auto), "setup_testo": base,
            "da_provare": "" if liv.get("solo_dati") else g["modifica"], "solo_dati": bool(liv.get("solo_dati")), "manca_auto": k["fonte"] == "consiglio" and manca_auto(s, gioco, g["livello"]),
            "classe": k["classe"], "rec_ms": rec, "consiglio": cons, "piano": p["tipo"]}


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
    """Per salire servono 2 delle ultime 3 gare fatte a questo livello (auto del livello o superiore) dentro le soglie."""
    gare = [x for x in g["storico"] if x["tappa"] == "gara" and x["livello"] == g["livello"] and x.get("conta")][-3:]
    return {"fatte": len(gare), "buone": sum(1 for x in gare if x.get("da_livello")), "servono": 2,
            "testo": "Per salire: 2 delle ultime 3 gare, con un'auto %s o superiore, con costanza entro %.1f%%, almeno %d%% dei giri nei limiti, al massimo %.1f errori a giro."
                     % ("Hypercar" if liv["classe"] == "Hyper" else liv["classe"], liv["costanza"], liv["validi"], liv["errori"])}


def _promozione(s, gioco, g, adesso):
    """Dopo ogni gara: si sale appena ci sono i numeri, senza scadenze. Ritorna la frase da dire o None."""
    c = criteri_livello(g, SCALE[gioco][g["livello"]])
    if c["buone"] < c["servono"]:
        return None
    nuovo = g["livello"] + 1
    while nuovo < len(SCALE[gioco]) and manca_auto(s, gioco, nuovo):
        nuovo += 1
    if nuovo >= len(SCALE[gioco]):
        _traguardo(s, "%s: gare pulite al livello più alto" % gioco, adesso)
        return None
    g.update(livello=nuovo, focus="", idea=0)
    _traguardo(s, "%s: promosso a %s" % (gioco, SCALE[gioco][nuovo]["nome"]), adesso)
    return "PROMOSSO! Ora sei al livello %s." % SCALE[gioco][nuovo]["nome"]


def esercizi(g, gioco, giri, adesso, chiusa=False):
    """Aggiorna gli esercizi del livello con i giri fatti con un'auto adatta. Ritorna i titoli appena superati."""
    rango = RANGO[SCALE[gioco][g["livello"]]["classe"]]
    adatti = [[x for x in b if RANGO.get(classe_di(x), 1) >= rango]
              for b in blocchi(dict(g, dal=scuola.stato_di(g)["da"]), gioco, giri)]
    return scuola.aggiorna(g, gioco, [b for b in adatti if b], adesso, chiusa)


def bene_e_male(miei, m, liv, errori, rec_prima, superati):
    """Il debrief in parole semplici: cosa è andato bene e cosa migliorare (al massimo 3 e 2)."""
    bene, male = ["Esercizio superato: %s." % x for x in superati], []
    if m.get("migliore") and rec_prima and m["migliore"] < rec_prima:
        bene.append("Nuovo record: %s." % _tempo(m["migliore"]))
    fuori = sum(1 for x in miei if not x.get("valido", True))
    if m["validi"] >= liv["validi"]:
        bene.append("Dentro la pista: %d giri su %d." % (len(miei) - fuori, len(miei)))
    else:
        male.append("Limiti pista: %d giri su %d fuori. Rallenta un filo in uscita di curva." % (fuori, len(miei)))
    if m.get("costanza") is not None:
        if m["costanza"] <= liv["costanza"]:
            bene.append("Tempi regolari (cambiano del %.1f%%)." % m["costanza"])
        else:
            male.append("Tempi irregolari (cambiano del %.1f%%): guida al 95%% e ripeti le stesse frenate." % m["costanza"])
    con_frenate = [x for x in miei if x.get("frenate")]
    if con_frenate and not any(f.get("blocco") is not None for x in con_frenate for f in x["frenate"]):
        bene.append("Nessuna ruota bloccata.")
    male = [e.split(" (")[0].rstrip(".") + "." for e in errori[:2]] + male
    if not bene:
        bene.append("Hai messo %d giri nelle gambe: la pista adesso la conosci di più." % len(miei))
    return bene[:3], male[:2]


def chiudi_sessione(s, gioco, giri, setup, adesso):
    """Debrief in 3 punti dell'ultima sessione guidata. Con troppo pochi giri non dà punti."""
    g = _gioco(s, gioco, adesso)
    tutti = blocchi(g, gioco, giri)
    if not tutti:
        return None
    miei = tutti[-1]
    b = briefing(s, gioco, giri, setup, adesso)
    tappa, liv, liv_n = b["tappa"], SCALE[gioco][g["livello"]], g["livello"]
    m = misura(miei)
    _pilota_aggiorna(s, gioco, miei, m, adesso)
    auto, pista = miei[-1].get("auto"), miei[-1].get("pista")
    nome_auto, nome_pista = miei[-1].get("nome_auto") or auto, miei[-1].get("nome_pista") or pista
    rec_prima = _record(giri, auto, pista, g["dal"])
    completa = len(miei) >= b["minimo"]
    centrato, frase = esito_tappa(tappa, soglie(liv, b["classe"]), m, rec_prima)
    centrato = centrato and completa
    conta = completa and RANGO.get(b["classe"], 1) >= RANGO[liv["classe"]]
    da_livello = bool(conta and tappa == "gara" and esito_tappa(tappa, liv, m, rec_prima)[0])
    errori = analisi.riassunto(miei)
    punto1 = ("Obiettivo centrato. " if centrato else "Obiettivo non ancora raggiunto. ") + frase if completa else \
        "Solo %d giri: per i punti ne servono almeno %d." % (len(miei), b["minimo"])
    punto2 = ("Da migliorare: " + errori[0] + ".") if errori else "Nessun errore ripetuto nelle staccate: bene."

    # la modifica di setup provata: si confronta il passo con la sessione prima, stessa auto e pista
    verdetto = ""
    prec = [x for x in g["storico"] if x.get("auto_id") == auto and x.get("pista_id") == pista and x.get("numeri", {}).get("passo")]
    if g["modifica"] and prec and m.get("passo"):
        d = (m["passo"] - prec[-1]["numeri"]["passo"]) / float(prec[-1]["numeri"]["passo"])
        verdetto = "Tienila: sei più veloce." if d < -0.0015 else "Torna indietro: sei più lento." if d > 0.0015 else "Non cambia quasi niente: scegli tu."

    punti = PUNTI[tappa][0 if centrato else 1] if completa else 0
    superati = esercizi(g, gioco, giri, adesso, True)
    bene, male = bene_e_male(miei, m, soglie(liv, b["classe"]), errori, rec_prima, superati)
    voce = {"ts": int(adesso), "quando": time.strftime("%d/%m %H:%M", time.localtime(adesso)), "tappa": tappa, "livello": liv_n,
            "pista": nome_pista, "corta": b["pista"], "auto": nome_auto, "pista_id": pista, "auto_id": auto, "numeri": m,
            "centrato": centrato, "punti": punti, "setup": titolo_setup(setup, nome_pista, nome_auto), "modifica": g["modifica"],
            "verdetto": verdetto, "completa": completa, "conta": conta, "da_livello": da_livello,
            "weekend": b.get("piano") == "weekend"}
    g["punti"] += punti
    g["storico"] = (g["storico"] + [voce])[-100:]
    g["focus"] = errori[0].split(" (")[0] if errori else ""
    punto3 = _tecnica(m, miei) + ((" Modifica «%s»: %s" % (g["modifica"], verdetto)) if verdetto else "")
    _traguardo(s, "%s: primo debrief" % gioco, adesso)
    if completa:
        g.update(modifica="", scelta=None, tipo="", idea=0)
        piste = {v.get("corta") for v in g["storico"] if v.get("completa")}
        for n in (3, 6, 10):
            if len(piste) >= n:
                _traguardo(s, "%s: %d piste diverse" % (gioco, n), adesso)
        if tappa == "gara":
            _traguardo(s, "%s: prima gara completata" % gioco, adesso)
            if m["errori"] == 0 and m["validi"] == 100:
                _traguardo(s, "%s: gara perfetta, nessun errore" % gioco, adesso)
    if m.get("migliore") and rec_prima and m["migliore"] < rec_prima:
        _traguardo(s, "Nuovo record %s con %s: %s" % (nome_pista, nome_auto, _tempo(m["migliore"])), adesso)
    promosso = _promozione(s, gioco, g, adesso) if tappa == "gara" else None
    dopo = NOMI_TAPPA[TAPPE[(TAPPE.index(tappa) + 1) % len(TAPPE)]].lower()
    prossimo = promosso or ("Quando vuoi: %s a %s, oppure scegli altro." % (dopo, b["pista"]) if completa
                            else "Nessun problema: riprova quando vuoi.")
    g["dal"] = int(miei[-1]["ts"])       # i giri fatti dopo contano per la sessione successiva
    if completa and not promosso:        # il consiglio dell'insegnante per la prossima volta
        dopo_b = briefing(s, gioco, giri, setup, adesso)["consiglio"]
        prossimo = "Prossima volta: %s a %s. %s" % (dopo_b["titolo"].lower(), dopo_b["pista"], dopo_b["obiettivo"])
    ora = scuola.vista(g, gioco, criteri_livello(g, SCALE[gioco][g["livello"]]))["ora"]
    g["ultimo_debrief"] = {"id": voce["ts"], "titolo": "%s a %s" % (NOMI_TAPPA[tappa], nome_pista), "punti": [punto1, punto2, punto3],
                           "prossimo": prossimo, "guadagnati": punti, "numeri": m, "bene": bene, "migliora": male,
                           "esercizio": "%s. %s" % (ora["titolo"], ora["fare"]), "promosso": promosso or "", "visto": False}
    # «Com'è andata» sul telefono (0.79): una scheda per sessione, in parole semplici, tenuta nella lista «Sessioni passate»
    prima_setup = next((x.get("setup") for x in reversed(g["storico"][:-1]) if x.get("auto_id") == auto and x.get("pista_id") == pista), None)
    g["sessioni_passate"] = (g.get("sessioni_passate", []) + [com_e_andata(
        voce, miei, m, rec_prima, superati, prima_setup, completa, centrato, frase, bene, male, prossimo, ora, pilota(s)["consiglio"])])[-MAX_PASSATE:]
    return g["ultimo_debrief"]


MAX_PASSATE = 30


def com_e_andata(voce, miei, m, rec_prima, superati, prima_setup, completa, centrato, frase, bene, male, prossimo, ora, consiglio_pilota=""):
    """La scheda «Com'è andata»: progressi, cosa abbiamo concluso, due righe dell'ingegnere, cosa fare la prossima volta. Niente termini tecnici."""
    progressi = []
    n_puliti = int(round(m.get("giri", 0) * (m.get("validi") or 0) / 100.0))
    progressi.append("%d giri, %d puliti." % (m.get("giri", 0), n_puliti))
    if m.get("migliore"):
        if rec_prima and m["migliore"] < rec_prima:
            progressi.append("Nuovo record personale: %s (prima %s, %s più veloce)." % (
                _tempo(m["migliore"]), _tempo(rec_prima), _secondi(rec_prima - m["migliore"])))
        elif rec_prima:
            progressi.append("Giro migliore %s: il tuo record resta %s (ti mancano %s)." % (
                _tempo(m["migliore"]), _tempo(rec_prima), _secondi(m["migliore"] - rec_prima)))
        else:
            progressi.append("Primo tempo su questa pista con questa auto: %s." % _tempo(m["migliore"]))
    tempi = [x["tempo_ms"] for x in miei if x.get("valido", True)]
    if len(tempi) >= 4:
        a, b = min(tempi[:len(tempi) // 2]), min(tempi[len(tempi) // 2:])
        if b < a - 100:
            progressi.append("Nella seconda metà sei andato più forte di %s." % _secondi(a - b))
    for x in superati or []:
        progressi.append("Esercizio superato: %s." % str(x.get("titolo") if isinstance(x, dict) else x).rstrip("."))
    if voce.get("setup") and prima_setup and voce["setup"] != prima_setup:
        progressi.append("Setup cambiato: %s." % voce["setup"])
    if voce.get("modifica") and voce.get("verdetto"):
        progressi.append("Modifica provata «%s»: %s" % (voce["modifica"], voce["verdetto"]))
    if not completa:
        concluso = "Sessione breve: troppi pochi giri per dire se l'obiettivo è raggiunto."
    else:
        concluso = ("Obiettivo raggiunto. " if centrato else "Obiettivo non ancora raggiunto. ") + (frase or "")
    if voce.get("weekend"):
        concluso = "Weekend di gara: " + concluso[0].lower() + concluso[1:]
    ingegnere = [str(x) for x in (list(bene or [])[:2] + list(male or [])[:1])]
    prossima = [prossimo] if prossimo else []
    if ora and ora.get("titolo"):
        prossima.append("Allenamento: %s. %s" % (ora["titolo"].rstrip("."), ora.get("fare", "")))
    if consiglio_pilota:
        prossima.append(consiglio_pilota)
    return {"id": voce["ts"], "quando": voce["quando"], "titolo": "%s a %s" % (NOMI_TAPPA[voce["tappa"]], voce["pista"]),
            "pista": voce["pista"], "auto": voce["auto"], "progressi": progressi[:6], "concluso": concluso.strip(),
            "ingegnere": ingegnere, "parole": "", "prossima": prossima[:3], "record": bool(m.get("migliore") and rec_prima and m["migliore"] < rec_prima)}


def _secondi(ms):
    return ("%.1f secondi" % (ms / 1000.0)).replace(".", ",") if ms >= 1000 else ("%d decimi" % max(1, round(ms / 100.0)))


def _chiudi_finite(s, gioco, giri, setup, adesso, live=None):
    """Chiude da sole le sessioni lasciate indietro (cambio di auto, pista o sessione) o ferme da un po'."""
    g = _gioco(s, gioco, adesso)
    for blocco in blocchi(g, gioco, giri):
        fine = blocco[-1]["ts"]
        attuale = in_corso(g, gioco, giri, live)
        e_attuale = bool(attuale) and attuale[-1] is blocco[-1]
        if e_attuale and adesso - fine <= INATTIVO_S:
            continue
        fino = [x for x in giri if x.get("ts", 0) <= fine]
        if len(blocco) >= briefing(s, gioco, fino, setup, adesso)["minimo"]:
            chiudi_sessione(s, gioco, fino, setup, adesso)
        elif not e_attuale or adesso - fine > SCADUTA_S:
            g["dal"] = int(fine)


def _live(gioco, st):
    """Lo stato del gioco serve solo se è collegato, è quel gioco e si vede auto e pista."""
    if st and st.get("collegato") and st.get("gioco") == gioco and st.get("pista") and st.get("auto"):
        return st
    return None


def stato(cartella, gioco, giri, setup="", adesso=None, live=None):
    """Tutto quello che serve alle schermate «Adesso» e «La mia carriera»."""
    adesso = adesso or time.time()
    gioco = gioco if gioco in GIOCHI else LMU
    live = _live(gioco, live)
    with _lucchetto:
        s = carica(cartella)
        prima = json.dumps(s, sort_keys=True)
        g = _gioco(s, gioco, adesso)
        esercizi(g, gioco, giri, adesso)
        _chiudi_finite(s, gioco, giri, setup, adesso, live)
        miei = in_corso(g, gioco, giri, live)
        b = briefing(s, gioco, giri, setup, adesso, live)
        scheda_liv = scuola.vista(g, gioco, criteri_livello(g, SCALE[gioco][g["livello"]]))
        if json.dumps(s, sort_keys=True) != prima:
            _scrivi(cartella, s)
    liv = SCALE[gioco][g["livello"]]
    scala = [{"n": i + 1, "nome": x["nome"], "scopo": x["scopo"], "auto": x["auto"], "piste": piste_livello(s, gioco, i),
              "ora": i == g["livello"], "fatto": i < g["livello"]} for i, x in enumerate(SCALE[gioco])]
    viste = sorted({classe_di(x) for x in giri if x.get("gioco") == LMU})
    note = {"auto": [("Hypercar" if c == "Hyper" else c) for c in viste],
            "piste": [p for p in DOMANDE[1]["scelte"] if any(x.get("gioco") == LMU and pista_e(p, x) for x in giri)]}
    domanda = next((dict(d, gia=note.get(d["id"], [])) for d in DOMANDE
                    if d["id"] not in s["profilo"] and (gioco == LMU or d["id"] not in SOLO_LMU)), None)
    carriere = [{"gioco": n, "livello_n": (s["giochi"].get(n) or {}).get("livello", 0) + 1, "livelli": len(SCALE[n]),
                 "punti": (s["giochi"].get(n) or {}).get("punti", 0)} for n in GIOCHI]
    return {"gioco": gioco, "carriere": carriere, "pilota": pilota(s), "briefing": b, "fatti": len(miei), "numeri": misura(miei) if miei else None,
            "debrief": g["ultimo_debrief"], "sessioni_passate": list(reversed(g.get("sessioni_passate", []))), "punti": g["punti"], "scala": scala, "scelte": {"piste": piste_gioco(gioco), "classi": CLASSI[gioco]},
            "criteri": criteri_livello(g, liv), "storico": list(reversed(g["storico"][-12:])), "traguardi": list(reversed(s["traguardi"][-12:])),
            "profilo": s["profilo"], "domanda": domanda, "scuola": scheda_liv}


def azione(cartella, gioco, giri, che, valore=None, setup="", adesso=None, live=None):
    """Tasti di Otto: fine sessione, altra proposta, scelta sua, cambia livello, risposta a una domanda, modifica di setup da provare."""
    adesso = adesso or time.time()
    gioco = gioco if gioco in GIOCHI else LMU
    with _lucchetto:
        s = carica(cartella)
        g = _gioco(s, gioco, adesso)
        if che == "visto":
            if g["ultimo_debrief"]:
                g["ultimo_debrief"]["visto"] = True
        elif che == "chiudi":
            chiudi_sessione(s, gioco, giri, setup, adesso)
        elif che == "altra":
            g.update(idea=0 if g["scelta"] else g["idea"] + 1, scelta=None, tipo="", ultimo_debrief=None)
        elif che == "scegli":
            v = valore if isinstance(valore, dict) else {}
            if v.get("pista") in piste_gioco(gioco) and v.get("classe") in CLASSI[gioco]:
                g.update(scelta={"pista": v["pista"], "classe": v["classe"]}, ultimo_debrief=None,
                         tipo=v.get("tipo") if v.get("tipo") in TAPPE else "")
        elif che == "livello":
            n = int(valore) - 1
            if 0 <= n < len(SCALE[gioco]) and n != g["livello"]:
                g.update(livello=n, idea=0, scelta=None, tipo="", focus="", modifica="", ultimo_debrief=None, dal=int(adesso))
        elif che == "risposta":
            d = next((x for x in DOMANDE if x["id"] == (valore or {}).get("id")), None)
            if d:
                scelte = [x for x in (valore.get("scelte") or []) if x in d["scelte"]]
                if scelte:
                    s["profilo"][d["id"]] = scelte if d["multi"] else scelte[0]
                    lg = _gioco(s, LMU, adesso)
                    if d["id"] == "livello" and not lg["storico"]:
                        lg.update(livello=LIVELLO_DA_RISPOSTA[scelte[0]])
        elif che == "rifai_domande":
            s["profilo"] = {}
        elif che == "modifica":
            g["modifica"] = str(valore or "").strip()[:200]
        _scrivi(cartella, s)
    return stato(cartella, gioco, giri, setup, adesso, live)


def radio(cartella, giri_sessione):
    """Frase dell'ingegnere dopo un giro: esercizio in corso, poi metà e fine del programma. None = niente da dire."""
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
        miei = in_corso(g, gioco, giri_sessione)
        if not miei or miei[-1] is not giri_sessione[-1]:
            return None
        b = briefing(s, gioco, giri_sessione, "", time.time())
        prima = json.dumps(g.get("scuola"), sort_keys=True)
        superati = esercizi(g, gioco, giri_sessione, time.time())
        esercizio = None
        if superati:
            esercizio = "Esercizio superato: %s. Bravo." % superati[-1]
        elif b["tappa"] == "prove" and RANGO.get(b["classe"], 1) >= RANGO[SCALE[gioco][g["livello"]]["classe"]]:
            esercizio = scuola.frase_radio(g, gioco, miei)
        if json.dumps(g.get("scuola"), sort_keys=True) != prima:
            _scrivi(cartella, s)
    n, tot = len(miei), b["giri"]
    if n == tot:
        return "Programma finito: %d giri. Rientra ai box per il debrief." % n
    if esercizio:
        return esercizio
    if n == tot // 2 and tot >= 6:
        return "Metà programma: %d giri su %d." % (n, tot)
    return None


def salva_parole(cartella, gioco, ident, testo):
    """Il commento dell'ingegnere scritto dall'IA, aggiunto al debrief quando è pronto."""
    with _lucchetto:
        s = carica(cartella)
        d = (s["giochi"].get(gioco) or {}).get("ultimo_debrief")
        if d and d.get("id") == ident:
            d["parole"] = testo[:500]
            for x in (s["giochi"].get(gioco) or {}).get("sessioni_passate") or []:
                if x.get("id") == ident:
                    x["parole"] = testo[:500]
            _scrivi(cartella, s)
