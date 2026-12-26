# -*- coding: utf-8 -*-
"""q29b: tre aiuti prima e dopo la sessione (il quarto, l'obiettivo di tempo, e' in obiettivo_tempo.py).

1. GIRO GUIDATO: circa 3 minuti, curva per curva (numeri della mappa di Simapex): dove frenare, che marcia, punti di riferimento,
   errore tipico. Le misure vengono dal disegno della pista e dai giri veri di Otto; i punti di riferimento da fonti pubbliche
   (un modello, solo se sicuro) e restano segnati come tali. Mai inventare: senza un dato la frase non c'e'.
2. CHECKLIST PRE-GARA: poche righe brevissime sui fatti che gia' ci sono (benzina, gomme, setup, regole).
3. RIASSUNTO DOPO LA SESSIONE: cosa e' andato bene e su cosa lavorare, 30 secondi a voce.
Solo conti su numeri gia' in memoria: nessuna lettura dal gioco, nessuna rete (tranne la richiesta, una volta per pista, dei riferimenti)."""
import json
import os
import re
import statistics
import threading
import time

from . import circuito
from . import curve_ufficiali as cu
from .telemetria import formatta_tempo

PAROLE_AL_SECONDO = 2.4            # voce italiana normale: circa 145 parole al minuto
OBIETTIVO_S = 170                  # «circa 3 minuti»
_lock = threading.Lock()


def tipo_curva(vmin):
    return "lenta" if vmin < 100 else "media" if vmin < 170 else "veloce"


ERRORE_TIPICO = {
    "lenta": "L'errore tipico è frenare troppo tardi e uscire largo: meglio una staccata pulita e gas presto in uscita.",
    "media": "L'errore tipico è tenere il freno troppo a lungo dentro la curva: rilascialo piano e guarda l'uscita.",
    "veloce": "L'errore tipico è alzare il gas per paura: resta fermo sul gas e guida morbido, senza strappi.",
}


def _ms(n):
    return int(round(n / 10.0)) * 10


def _parole(t):
    return len(str(t or "").split())


# ---------------------------------------------------------------- giro guidato
def _frena_stima(v, i, lung):
    """Senza giri di Otto: dove la velocita' inizia a scendere prima della curva i (metri prima della curva), o None se non si frena.
    Si risale dalla curva finche' la velocita' sale; ci si ferma al rettilineo (piatto) o dopo 450 metri."""
    n = len(v)
    vmax, j = v[i], i
    massimo = max(6, int(450.0 / lung * n))
    for k in range(1, min(massimo, n // 3) + 1):
        idx = (i - k) % n
        if v[idx] > vmax + 2:
            vmax, j = v[idx], idx
        elif v[idx] < vmax - 10 and vmax - v[i] >= 25:
            break
    if vmax - v[i] < 25:
        return None
    d = ((i - j) % n) * lung / float(n)
    return _ms(d) if d >= 20 else None


def _dati_otto(giri, curva_pos, lung):
    """Dai giri di Otto: dove inizia a frenare di solito (metri), quanti giri hanno bloccato, quanti hanno pattinato."""
    dist, blocchi, pattina, n = [], 0, 0, 0
    for g in giri:
        ev = [f for f in (g.get("frenate") or []) if curva_pos - 0.10 <= f.get("pos", -1) <= curva_pos + 0.003]
        if not ev:
            continue
        f = ev[-1]
        n += 1
        dist.append((curva_pos - f["pos"]) * (g.get("lung") or lung))
        if f.get("blocco") is not None:
            blocchi += 1
        if f.get("pattina"):
            pattina += 1
    if n < 2:
        return None
    return {"n": n, "frena_m": _ms(statistics.median(dist)), "blocchi": blocchi, "pattina": pattina}


def _marcia(giro, curva_pos):
    """Marcia al punto piu' lento della curva, dal giro migliore salvato (se il gioco la manda)."""
    try:
        m, v = giro.get("m"), giro.get("v")
        if not m or not v:
            return None
        n = len(v)
        c = int(curva_pos * n)
        lo = [(v[k % n], k % n) for k in range(c - 4, c + 5)]
        k = min(lo)[1]
        return int(m[k]) if m[k] and m[k] > 0 else None
    except Exception:
        return None


def passi_pista(tracciato, giri=(), migliore=None):
    """Una voce per curva: {n, pos, tipo, vmin, prima_m, frena_m, tuo_frena_m, marcia, blocchi, pattina, giri_tuoi}. [] se la pista non ha curve."""
    if not tracciato:
        return []
    curve, v = tracciato.get("curve") or [], tracciato.get("v") or []
    lung = tracciato.get("lunghezza_m") or 0
    if not curve or len(v) < 40 or not lung:
        return []
    n = len(v)
    passi = []
    for k, c in enumerate(curve, 1):
        i = int(c * n) % n
        vmin = min(v[(i + d) % n] for d in range(-3, 4))
        p = {"n": k, "pos": c, "num": cu.numero(curve, k), "nome": (cu.etichette(curve)[k - 1]["nome"]), "cv": cu.Cv(curve, k), "ufficiale": cu.e_ufficiale(curve), "tipo": tipo_curva(vmin), "vmin": int(round(vmin / 5.0) * 5), "prima_m": None,
             "frena_m": _frena_stima(v, i, lung), "tuo_frena_m": None, "marcia": _marcia(migliore or {}, c), "blocchi": 0, "pattina": 0, "giri_tuoi": 0}
        prec = curve[k - 2] if k > 1 else curve[-1]
        gap = ((c - prec) % 1.0) * lung
        p["prima_m"] = _ms(gap) if gap >= 250 else None
        o = _dati_otto(list(giri), c, lung)
        if o:
            p["tuo_frena_m"], p["blocchi"], p["pattina"], p["giri_tuoi"] = o["frena_m"], o["blocchi"], o["pattina"], o["n"]
        passi.append(p)
    return passi


def _testo_passo(p, extra=None, corto=False, generico=True):
    extra = extra or {}
    t = ["%s, %s, circa %d chilometri all'ora." % (p.get("cv") or "Curva %d" % p["n"], p["tipo"], p["vmin"])]
    if p.get("prima_m") and not corto:
        t.append("Ci arrivi da circa %d metri senza altre curve." % p["prima_m"])
    if p.get("frena_m"):
        s = "Inizia a frenare a circa %d metri." % p["frena_m"]
        if p.get("tuo_frena_m") and abs(p["tuo_frena_m"] - p["frena_m"]) >= 10:
            s += " Tu di solito frenavi a %d." % p["tuo_frena_m"]
        elif p.get("tuo_frena_m"):
            s += " Come fai di solito."
        t.append(s)
    elif p["tipo"] != "lenta":
        t.append("Qui non si frena forte: solo un filo di gas in meno.")
    if p.get("marcia"):
        t.append("Marcia: la %d." % p["marcia"])
    if extra.get("rif"):
        t.append("Riferimento: %s." % extra["rif"].rstrip("."))
    if p.get("blocchi"):
        t.append("Qui hai bloccato le ruote in %d giri su %d." % (p["blocchi"], p["giri_tuoi"]))
    elif p.get("pattina"):
        t.append("Qui hai pattinato in uscita in %d giri su %d." % (p["pattina"], p["giri_tuoi"]))
    if not corto:
        if extra.get("errore"):
            t.append(extra["errore"])
        elif generico:
            t.append(ERRORE_TIPICO[p["tipo"]])
    return " ".join(t)


def costruisci_giro(passi, extra=None, nome_pista=""):
    """Il giro guidato pronto da leggere/mostrare. extra = {"intro": str, "curve": {"3": {"rif":..., "errore":...}}} (da fonti pubbliche) o None.
    Se il testo supera i 3 minuti si accorcia: prima senza gli errori tipici generici, poi senza distanze di arrivo ed errori."""
    extra = extra or {}
    ec = extra.get("curve") or {}
    intro = extra.get("intro") or ""
    righe = []
    for livello in (0, 1, 2):
        righe = [_testo_passo(p, ec.get(str(p["n"])), corto=livello == 2, generico=livello == 0) for p in passi]
        if (sum(_parole(x) for x in righe) + _parole(intro)) / PAROLE_AL_SECONDO <= OBIETTIVO_S * 1.15:
            break
    corti = [_testo_passo(p, ec.get(str(p["n"])), corto=True) for p in passi]
    secondi = int(round((sum(_parole(x) for x in righe) + _parole(intro)) / PAROLE_AL_SECONDO))
    voci = [{"n": p["n"], "num": p.get("num") or str(p["n"]), "nome": p.get("nome") or "", "cv": p.get("cv") or "Curva %d" % p["n"], "testo": t, "corto": c, "tipo": p["tipo"], "vmin": p["vmin"], "tuo": bool(p.get("giri_tuoi")),
             "rif": (ec.get(str(p["n"])) or {}).get("rif") or ""} for p, t, c in zip(passi, righe, corti)]
    tuoi = any(p.get("giri_tuoi") for p in passi)
    ufficiale = bool(passi) and all(p.get("ufficiale") for p in passi)
    return {"nome_pista": nome_pista, "intro": intro, "passi": voci, "secondi": secondi, "minuti": max(1, int(round(secondi / 60.0))),
            "dati_tuoi": tuoi, "ufficiale": ufficiale, "fonti_pubbliche": bool(ec or intro),
            "avviso": ("Le distanze di frenata sono stime dal disegno della pista" + (" e dai tuoi giri" if tuoi else "") +
                       (". I punti di riferimento vengono da fonti pubbliche e non sono verificati sul posto: controllali al primo giro lento." if (ec or intro) else
                        ". I punti di riferimento arrivano quando c'è la chiave dell'ingegnere e la rete.") +
                       " " + ("Le curve hanno i numeri ufficiali del circuito." if ufficiale else "Numeri non ufficiali: sono i punti più lenti del giro, contati dalla partenza."))}


# ---- riferimenti da fonti pubbliche (una volta per pista, dopo la sessione o ai box con la rete; mai in pista)
ISTRUZIONI_RIF = (
    "Sei un ingegnere di pista. Ti do le curve di UNA pista con un numero di lavoro (quello che trovi prima dei due punti: e' il numero da usare nella risposta); "
    "se c'e' scritto il nome ufficiale della curva, e' quello del circuito, altrimenti sono i punti piu' lenti del giro dalla partenza. Per ogni curva dai al massimo UN punto di riferimento visibile (cartello della distanza, ponte, edificio, cordolo, muro) e UN errore tipico dei "
    "piloti, SOLO se li conosci con certezza da fonti pubbliche (guide dei piloti, scheda ufficiale del circuito). Se non sei sicuro, scrivi null: mai inventare, "
    "mai numeri di metri. Se la curva non e' riconoscibile in modo sicuro dalla posizione e dalla velocita', null. Frasi brevi (massimo 14 parole), italiano. "
    "Rispondi SOLO con JSON: {\"intro\": \"una frase sulla pista o null\", \"curve\": {\"3\": {\"rif\": \"...\"|null, \"errore\": \"...\"|null}}}.")


def chiedi_riferimenti(chiave, nome_pista, passi, gioco=""):
    """Un modello (Gemini) con i numeri delle curve -> {"intro", "curve"} gia' validato, o None. Una sola richiesta."""
    from . import conversazioni
    righe = ["PISTA: %s%s" % (nome_pista, " (%s)" % gioco if gioco else "")]
    for p in passi:
        righe.append("curva %d%s: %s, circa %d km/h, a %d%% del giro%s" % (p["n"], (" (ufficiale: %s %s)" % (p["num"], p["nome"])) if p.get("ufficiale") else "", p["tipo"], p["vmin"], round(p["pos"] * 100),
                                                                          ", dopo un rettilineo di circa %d m" % p["prima_m"] if p.get("prima_m") else ""))
    r = conversazioni.chiedi_gemini(chiave, "\n".join(righe), {}, ISTRUZIONI_RIF)
    return valida_riferimenti(json.loads(r[r.index("{"):r.rindex("}") + 1]), {p["n"] for p in passi})


def _frase(x, massimo=110):
    x = " ".join(str(x or "").split())
    if not x or x.lower() in ("null", "none") or len(x) < 6 or len(x) > massimo or re.search(r"\d+\s*(m|metri)\b", x.lower()):
        return ""
    return x


def valida_riferimenti(grezzo, numeri):
    """Tiene solo curve che esistono, frasi corte e senza distanze in metri (non le possiamo verificare)."""
    if not isinstance(grezzo, dict):
        return None
    curve = {}
    for k, v in (grezzo.get("curve") or {}).items():
        if not str(k).isdigit() or int(k) not in numeri or not isinstance(v, dict):
            continue
        rif, err = _frase(v.get("rif")), _frase(v.get("errore"), 130)
        if rif or err:
            curve[str(int(k))] = {x: y for x, y in (("rif", rif), ("errore", err)) if y}
    intro = _frase(grezzo.get("intro"), 160)
    return {"intro": intro, "curve": curve} if (intro or curve) else None


def _file_rif(cartella):
    return os.path.join(cartella, "giro_guidato.json")


def riferimenti_salvati(cartella, pista):
    try:
        with open(_file_rif(cartella), "r", encoding="utf-8") as f:
            return (json.load(f).get(pista) or {}).get("extra")
    except Exception:
        return None


def salva_riferimenti(cartella, pista, extra, ora=None):
    with _lock:
        try:
            with open(_file_rif(cartella), "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
        d[pista] = {"ts": int(ora or time.time()), "extra": extra}
        tmp = _file_rif(cartella) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, _file_rif(cartella))


def riferimenti_tentati(cartella, pista, ora=None, giorni=7):
    """True se per questa pista si e' gia' chiesto da poco (anche senza risposta): non si richiede di continuo."""
    try:
        with open(_file_rif(cartella), "r", encoding="utf-8") as f:
            v = json.load(f).get(pista)
        return bool(v) and (ora or time.time()) - v.get("ts", 0) < giorni * 86400
    except Exception:
        return False


def pista_nuova(giri, auto, pista, soglia=6):
    """Pista «nuova» per Otto: meno di 6 giri salvati su quella pista con quell'auto."""
    return sum(1 for g in giri if g.get("pista") == pista and g.get("auto") == auto) < soglia


def puo_parlare_guidato(st):
    """Il giro guidato si legge solo ai box o fermo, oppure in un giro lento in prove (mai in gara o qualifica, mai veloce)."""
    if not st.get("collegato"):
        return True
    v = st.get("velocita") or 0
    if st.get("in_box") or v < 5:
        return True
    return st.get("sessione") in (0, None) and v <= 130


# ---------------------------------------------------------------- checklist pre-gara
def _una(t, massimo=150):
    """Una riga breve: se e' troppo lunga si tengono le frasi intere che ci stanno (mai una frase tagliata a meta')."""
    t = " ".join(str(t or "").split())
    if len(t) <= massimo:
        return t
    out = ""
    for f in re.split(r"(?<=[.!?])\s+", t):
        if out and len(out) + len(f) + 1 > massimo:
            break
        out = (out + " " + f).strip()
    return out if len(out) <= massimo else t[:massimo - 1].rsplit(" ", 1)[0] + "."


def benzina_breve(nome_auto, b):
    """«Benzina (con la McLaren 720S): circa 33 litri, 14 giri, nessuna sosta.» da {litri, giri, soste}."""
    if not b or not b.get("litri"):
        return None
    soste = b.get("soste") or 0
    return "Benzina%s: circa %d litri per %d giri, %s." % (" (con la %s)" % nome_auto if nome_auto else "", b["litri"], b.get("giri") or 0,
                                                          "nessuna sosta" if not soste else "1 sosta" if soste == 1 else "%d soste" % soste)


def checklist(titolo, durata_min=None, benzina=None, gomme=None, setup=None, regole=(), livello="normale"):
    """Righe brevissime {k, t}. Quello che non si sa si dice in una riga corta («da controllare»), senza inventare."""
    r = []
    if durata_min:
        r.append({"k": "durata", "t": "Gara di %d minuti." % round(durata_min) if durata_min < 180 else "Gara di %d ore e %d minuti." % divmod(int(durata_min), 60)})
    r.append({"k": "benzina", "t": _una(benzina) if benzina else "Benzina: non ho il consumo di quest'auto, fai due o tre giri e controlla."})
    r.append({"k": "gomme", "t": _una(gomme) if gomme else "Gomme: controlla mescola e pressioni prima di partire."})
    r.append({"k": "setup", "t": _una(setup) if setup else "Setup: controlla di aver caricato quello giusto."})
    for x in regole:
        if x:
            r.append({"k": "regole", "t": _una(x)})
    if livello == "meno":
        r = [x for x in r if x["k"] in ("benzina", "setup", "regole")][:4]
    return {"titolo": titolo, "righe": r[:7]}


def gomme_testo(d):
    """Una riga sulle gomme dai dati del gioco (solo se ci sono): mescola e pressioni, e se sono in temperatura."""
    from . import box_radio
    if not d or not d.get("collegato"):
        return None
    p = box_radio._quattro(d.get("pressioni"))
    t = []
    if d.get("mescola"):
        t.append("mescola %s" % d["mescola"])
    if p:
        t.append("pressioni davanti %s e %s, dietro %s e %s" % tuple(("%.1f" % x).replace(".", ",") for x in p))
    if not t:
        return None
    g, _ = box_radio.stato_gomme(d)
    return "Gomme: %s%s." % (", ".join(t), " (%s)" % g if g else "")


def checklist_voce(c):
    return " ".join(["Controllo prima del via, %s." % c["titolo"]] + [x["t"] for x in c["righe"]])


def minuti_al_via(quando, ora=None):
    """«2026-12-17 21:00» (ora del PC) -> minuti da adesso (negativo se e' gia' passato). None se non si capisce."""
    try:
        t = time.mktime(time.strptime(str(quando)[:16], "%Y-%m-%d %H:%M"))
    except Exception:
        return None
    return (t - (ora or time.time())) / 60.0


def gara_vicina(voci, ora=None, prima=7, dopo=2):
    """La prima gara del Calendario che parte tra 0 e `prima` minuti (o e' partita da meno di `dopo`). Solo gare, non sessioni libere."""
    ora = ora or time.time()
    for v in sorted(voci or [], key=lambda x: x.get("quando") or ""):
        if v.get("fatto") or v.get("tipo") == "sessione":
            continue
        m = minuti_al_via(v.get("quando"), ora)
        if m is not None and -dopo <= m <= prima:
            return v
    return None


def durata_gara_min(voce):
    from . import benzina_gara
    for s in voce.get("sessioni") or []:
        if "gara" in str(s.get("tipo") or "").lower():
            m = benzina_gara.minuti_da_testo(s.get("durata"))
            if m:
                return m
    return None


def regole_gara(voce):
    """Solo cio' che si sa: i turni della gara come scritti nel calendario e pit obbligatori SE sono scritti nel testo."""
    out = []
    ss = [s for s in voce.get("sessioni") or [] if s.get("tipo")]
    if len(ss) > 1:
        out.append("Programma: " + ", ".join("%s %s" % (s["tipo"], re.sub(r"(\d+)\s*m$", r"\1 min", str(s.get("durata") or "").strip())) for s in ss[:4]) + ".")
    testo = " ".join(str(voce.get(k) or "") for k in ("nota", "titolo"))
    if re.search(r"\b(pit|sosta|soste|pitstop)\b.{0,25}\b(obbligator\w+|mandatory)\b|\b(obbligator\w+|mandatory)\b.{0,25}\b(pit|sosta|soste)\b", testo, re.I):
        out.append("Pit obbligatorio, come scritto nel calendario: controlla il regolamento.")
    if re.search(r"\bpartenza\b.{0,12}\b(lanciata|da fermo|standing|rolling)\b", testo, re.I):
        out.append(re.search(r"\bpartenza\b.{0,12}\b(lanciata|da fermo|standing|rolling)\b", testo, re.I).group(0).capitalize() + ".")
    return out


# ---------------------------------------------------------------- riassunto dopo la sessione
def _t(ms):
    return formatta_tempo(ms)


def _dec(ms):
    return ("%.1f" % (abs(ms) / 1000.0)).replace(".", ",")


def riassunto(sessione, storico, curve=None, obiettivo=None, community=None):
    """Cosa e' andato bene e su cosa lavorare, dai giri della sessione e da quelli prima. Restituisce
    {"bene": [...], "lavora": [...]} (frasi corte, ordinate per importanza) o None se i giri sono troppo pochi.
    obiettivo: frase gia' pronta sull'obiettivo di tempo; community: frase sulla fascia."""
    ok = [g for g in sessione if g.get("tempo_ms") and g.get("valido", True)]
    if len(ok) < 2:
        return None
    nomi = (sessione[-1].get("nome_pista") or "la pista")
    mio = min(g["tempo_ms"] for g in ok)
    prima = [g for g in storico if g.get("auto") == sessione[-1].get("auto") and g.get("pista") == sessione[-1].get("pista")
             and g.get("valido", True) and g.get("tempo_ms") and g not in sessione and (g.get("ts") or 0) < (sessione[0].get("ts") or 0)]
    bene, lavora = [], []
    if prima:
        pm = min(g["tempo_ms"] for g in prima)
        if mio < pm - 50:
            bene.append("Nuovo giro migliore a %s: %s, %s secondi meglio di prima." % (nomi, _t(mio), _dec(pm - mio)))
        elif mio <= pm + 300:
            bene.append("Sei vicino al tuo migliore: %s contro %s." % (_t(mio), _t(pm)))
        else:
            lavora.append("Il tuo migliore resta %s: oggi eri a %s secondi." % (_t(pm), _dec(mio - pm)))
    else:
        bene.append("Primo riferimento a %s: %s." % (nomi, _t(mio)))
    puliti = sorted(g["tempo_ms"] for g in ok if g["tempo_ms"] <= mio * 1.04)
    if len(puliti) >= 4:
        spread = puliti[3] - puliti[0]
        if spread <= 600:
            bene.append("Giri costanti: i quattro migliori stanno in %s secondi." % _dec(spread))
        elif spread >= 1500:
            lavora.append("I giri cambiano molto: i quattro migliori sono distanti %s secondi. Cerca di ripetere gli stessi punti di frenata." % _dec(spread))
    invalidi = len(sessione) - len(ok)
    if invalidi >= 2 and invalidi * 4 >= len(sessione):
        lavora.append("%d giri su %d non validi: restare dentro i limiti vale più di un decimo." % (invalidi, len(sessione)))
    elif invalidi == 0 and len(sessione) >= 5:
        bene.append("Nessun giro non valido su %d." % len(sessione))
    blocchi = sum(len(g.get("blocchi") or []) for g in sessione)
    blocchi_prima = sum(len(g.get("blocchi") or []) for g in prima[-len(sessione):]) if prima else None
    if blocchi_prima is not None and blocchi_prima >= 3 and blocchi * 2 <= blocchi_prima:
        bene.append("Meno errori di prima: %d contro %d." % (blocchi, blocchi_prima))
    # dove si perde: la frase di «Dove perdi di piu'», con la curva col numero della mappa
    try:
        from . import scheda_pista
        d = scheda_pista.deboli(ok, curve)
        if d:
            lavora.append(d[0].split(". ")[0].rstrip(".") + ".")
    except Exception:
        pass
    # bloccaggi ripetuti sulla stessa curva
    try:
        conta = {}
        for g in ok:
            for f in g.get("frenate") or []:
                if f.get("blocco") is not None:
                    c = _curva_di(f["pos"], curve)
                    if c:
                        conta[c] = conta.get(c, 0) + 1
        if conta:
            c, n = max(conta.items(), key=lambda x: x[1])
            if n >= 3 and n * 3 >= len(ok):
                lavora.append("%s hai bloccato le ruote in %d giri su %d." % (cu.Alla(curve, c), n, len(ok)))
    except Exception:
        pass
    # le cose importanti (obiettivo preso, fascia salita) stanno subito dopo il giro migliore
    if community:
        (bene.insert(1, community["testo"]) if community.get("meglio") else lavora.append(community["testo"]))
    if obiettivo:
        (bene.insert(1, obiettivo["testo"]) if obiettivo.get("fatto") else lavora.append(obiettivo["testo"]))
    if not lavora:
        lavora.append("Niente di urgente: prova a ripetere il giro migliore tre volte di fila.")
    if not bene:
        bene.append("Hai fatto %d giri validi: ora il passo è più chiaro." % len(ok))
    return {"bene": bene[:4], "lavora": lavora[:4], "pista": nomi, "ts": int(time.time())}


def _curva_di(pos, curve):
    for n, c in enumerate(curve or [], 1):
        if -0.01 <= c - pos <= 0.10:
            return n
    return None


def _quanti(livello):
    return {"meno": 1, "normale": 2, "piu": 3}.get(livello, 2)


def riassunto_voce(r, livello="normale"):
    """Il testo a voce (circa 30 secondi): 2 punti buoni e 2 da lavorare; con «parla meno» uno e uno; con «parla di piu'» tre e tre."""
    if r.get("debrief"):      # s03: il riassunto a voce sono i 3 punti del debriefing
        return r["debrief"]["voce"]
    n = _quanti(livello)
    t = " ".join(["Sessione finita. Bene:"] + r["bene"][:n] + ["Da lavorare la prossima volta:"] + r["lavora"][:n])
    pr = r.get("prossima") or {}
    if pr.get("setup") and not (livello == "meno" and "nessun problema" in pr["setup"]):      # q30: anche cosa cambiare nel setup
        t += " " + pr["setup"]
    return t


def riassunto_pronto(r, livello="normale"):
    if not r:
        return None
    n = _quanti(livello)
    testo = riassunto_voce(r, livello)
    return {"id": r.get("ts"), "pista": r.get("pista"), "bene": r["bene"][:n], "lavora": r["lavora"][:n], "prossima": r.get("prossima"), "voce": testo,
            "secondi": int(round(_parole(testo) / PAROLE_AL_SECONDO)), "debrief": r.get("debrief")}
