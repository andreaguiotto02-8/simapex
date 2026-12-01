# -*- coding: utf-8 -*-
"""Simapex come una squadra F1: programma prima della sessione, riepilogo dopo, rivalutazione a intervalli fissi.

Solo calcoli leggeri sui giri già salvati: si chiama quando Otto apre «Prossima sessione», mai durante la guida.
Regola d'oro: prima un'uscita base, poi uscite di confronto cambiando UNA cosa alla volta.
"""
from .telemetria import formatta_tempo

OGNI_N_SESSIONI = 5          # rivalutazione dei progressi ogni 5 sessioni sulla stessa auto e pista
SOGLIA_MS = 150              # sotto questa differenza due uscite sono "uguali" (come in esito.py)
PAUSA_USCITA_S = 45          # sosta ai box tra due giri oltre il tempo del giro = nuova uscita
TIPI = {0: "prove", 1: "qualifica", 2: "gara"}
NOMI_TIPO = {"prove": "Prove libere = test", "qualifica": "Qualifica = giro secco", "gara": "Gara = passo e strategia"}


def tipo_da_numero(n):
    try:
        return TIPI.get(int(n), "prove")
    except (TypeError, ValueError):
        return "prove"


def _puliti(giri, migliore):
    return [g for g in giri if g["tempo_ms"] <= migliore * 1.07 and len(g.get("blocchi") or []) <= 1]


def _media3(giri):
    t = sorted(g["tempo_ms"] for g in giri)[:3]
    return sum(t) / len(t) if t else None


def _s(ms):
    return "%.1f s" % (abs(ms) / 1000.0)


def dividi_uscite(sessione):
    """Divide i giri di una sessione in uscite (tra un'uscita e l'altra c'è una sosta ai box)."""
    uscite, cur = [], []
    for g in sessione:
        if cur and g.get("ts") and cur[-1].get("ts"):
            sosta = g["ts"] - cur[-1]["ts"] - g["tempo_ms"] / 1000.0
            if sosta > PAUSA_USCITA_S:
                uscite.append(cur)
                cur = []
        cur.append(g)
    if cur:
        uscite.append(cur)
    return uscite


def descrivi_modifica(v):
    """Frase corta per una voce del quaderno del Box: cosa è stato cambiato."""
    m = v.get("modifiche") or []
    parti = []
    for x in m if isinstance(m, list) else []:
        if isinstance(x, dict):
            nome = x.get("parametro") or x.get("nome") or x.get("descrizione")
            if not nome:
                continue
            c = x.get("click")
            if isinstance(c, (int, float)) and not isinstance(c, bool):
                parti.append("%s %s%g" % (nome, "+" if c > 0 else "", c))
            else:
                parti.append(str(nome))
        elif x:
            parti.append(str(x))
    if not parti:
        return str(v.get("problema") or "modifica di setup")
    testo = ", ".join(parti[:3]) + (" e altre" if len(parti) > 3 else "")
    return testo if len(parti) == 1 else testo + " (%d cose insieme: meglio una alla volta)" % len(parti)


def _modifica_tra(quaderno, inizio, fine, auto=None, pista=None):
    """La modifica di setup fatta tra due uscite (dal quaderno del Box), se c'è."""
    for v in reversed(quaderno or []):
        if auto and (v.get("auto"), v.get("pista")) != (auto, pista):
            continue
        t = v.get("ts_applicato") or v.get("id") or 0
        if inizio < t <= fine:
            return descrivi_modifica(v)
    return None


def _dati_uscita(u, migliore):
    p = _puliti(u, migliore)
    t = [g["tempo_ms"] for g in p]
    return {"giri": len(u), "puliti": len(p), "migliore_ms": min(g["tempo_ms"] for g in u),
            "media3_ms": _media3(p) if len(p) >= 2 else None,
            "costanza_ms": (max(t) - min(t)) if len(t) >= 3 else None,
            "blocchi_giro": round(sum(len(g.get("blocchi") or []) for g in u) / float(len(u)), 1)}


def confronta(base, prova, migliore):
    """Verdetto tra uscita base e uscita di confronto: 'tieni', 'annulla' o 'uguale'."""
    if base["media3_ms"] is None or prova["media3_ms"] is None or base["puliti"] < 2 or prova["puliti"] < 2:
        return "pochi", "Troppi pochi giri puliti per confrontare: servono almeno 3 giri puliti per uscita."
    d = prova["media3_ms"] - base["media3_ms"]
    soglia = max(SOGLIA_MS, 0.0015 * migliore)
    if d <= -soglia:
        return "tieni", "Più veloce di %s (media dei giri migliori)." % _s(d)
    if d >= soglia:
        return "annulla", "Più lento di %s (media dei giri migliori)." % _s(d)
    db = prova["blocchi_giro"] - base["blocchi_giro"]
    if db <= -0.5:
        return "tieni", "Tempi simili ma meno bloccaggi in frenata."
    if db >= 0.5:
        return "annulla", "Tempi simili ma più bloccaggi in frenata."
    return "uguale", "Nessuna differenza chiara (%s): tieni quella in cui ti senti più sicuro." % ("+" + _s(d) if d > 0 else "-" + _s(d))


def riepilogo(sessione, quaderno=None, righe_coach=None):
    """Riepilogo post-sessione: uscita per uscita, cosa tenere o annullare, e la lezione per la prossima volta."""
    if not sessione or len(sessione) < 2:
        return None
    migliore = min(g["tempo_ms"] for g in sessione)
    uscite = dividi_uscite(sessione)
    righe, decisioni = [], []
    base = None
    for i, u in enumerate(uscite):
        d = _dati_uscita(u, migliore)
        testo = "Uscita %d: %d giri (%d puliti), migliore %s" % (i + 1, d["giri"], d["puliti"], formatta_tempo(d["migliore_ms"]))
        if d["costanza_ms"] is not None:
            testo += ", differenza tra i giri puliti %s" % _s(d["costanza_ms"])
        mod = _modifica_tra(quaderno, uscite[i - 1][-1].get("ts", 0), u[0].get("ts", 0), u[0].get("auto"), u[0].get("pista")) if i > 0 else None
        if i == 0:
            testo += " (base)."
        elif mod:
            testo += " (cambiato: %s)." % mod
        else:
            testo += "."
        righe.append(testo)
        if base is not None and mod:
            v, perche = confronta(base, d, migliore)
            parola = {"tieni": "TIENI", "annulla": "ANNULLA", "uguale": "A SCELTA", "pochi": "DA RIPROVARE"}[v]
            decisioni.append({"verdetto": v, "testo": "%s «%s»: %s" % (parola, mod, perche)})
            if v == "tieni":
                base = d
        elif base is None or d["puliti"] >= 2:
            base = base or d
    tipi = {g.get("sess") for g in sessione}
    tipo = TIPI.get(next(iter(tipi)) if len(tipi) == 1 else None)
    lezione = []
    if tipo == "qualifica":
        lezione.append("Qualifica: conta solo il giro migliore. La prossima volta prepara le gomme nel giro di lancio e spingi nei primi 2 giri veloci.")
    elif tipo == "gara":
        p = _puliti(sessione, migliore)
        if len(p) >= 3:
            t = [g["tempo_ms"] for g in p]
            lezione.append("Gara: passo medio %s, differenza tra i giri puliti %s. Obiettivo prossima gara: stare entro %s." % (
                formatta_tempo(sum(t) / len(t)), _s(max(t) - min(t)), _s(max(800, (max(t) - min(t)) * 0.7))))
    if not decisioni and len(uscite) > 1:
        lezione.append("Nessuna modifica di setup registrata tra le uscite: per imparare dal setup cambia UNA cosa dal Box tra un'uscita e l'altra.")
    if righe_coach:
        lezione.extend(righe_coach[1:3])
    return {"tipo": tipo, "uscite": righe, "decisioni": decisioni, "lezione": lezione[:3],
            "migliore": formatta_tempo(migliore), "giri": len(sessione)}


def rivalutazione(sessioni):
    """sessioni: liste di giri della stessa auto/pista, dalla più vecchia. Ogni OGNI_N_SESSIONI sessioni si fa il punto."""
    s = [x for x in sessioni if len(x) >= 3]
    n = len(s)
    prossima = OGNI_N_SESSIONI - (n % OGNI_N_SESSIONI)
    if n < OGNI_N_SESSIONI:
        return {"fatte": n, "tra": prossima, "testo": "Prima rivalutazione dopo %d sessioni su questa pista: ne mancano %d." % (OGNI_N_SESSIONI, prossima), "righe": []}

    def blocco(lista):
        g = [x for ses in lista for x in ses]
        best = min(x["tempo_ms"] for x in g)
        p = _puliti(g, best)
        cost = []
        for ses in lista:
            ps = [x["tempo_ms"] for x in _puliti(ses, min(y["tempo_ms"] for y in ses))]
            if len(ps) >= 3:
                cost.append(max(ps) - min(ps))
        return {"best": best, "media3": _media3(p), "costanza": (sum(cost) / len(cost)) if cost else None,
                "puliti_pct": 100.0 * len(p) / len(g), "blocchi": sum(len(x.get("blocchi") or []) for x in g) / float(len(g))}
    fine = n - (n % OGNI_N_SESSIONI)
    ora = blocco(s[fine - OGNI_N_SESSIONI:fine])
    testo = "Rivalutazione dopo %d sessioni (la prossima tra %d)." % (fine, prossima)
    if fine < 2 * OGNI_N_SESSIONI:
        return {"fatte": n, "tra": prossima, "testo": testo, "righe": [
            "Punto di partenza fissato: migliore %s, %.0f%% di giri puliti." % (formatta_tempo(ora["best"]), ora["puliti_pct"]),
            "Alla prossima rivalutazione vedrai se sei migliorato."]}
    prima = blocco(s[fine - 2 * OGNI_N_SESSIONI:fine - OGNI_N_SESSIONI])
    righe = []
    d = ora["best"] - prima["best"]
    righe.append("Giro migliore: %s (%s di %s)." % (formatta_tempo(ora["best"]), "migliorato" if d < 0 else "peggiorato" if d > 0 else "uguale", _s(d)) if d else "Giro migliore uguale: %s." % formatta_tempo(ora["best"]))
    if ora["costanza"] is not None and prima["costanza"] is not None:
        dc = ora["costanza"] - prima["costanza"]
        righe.append("Costanza: %s (ora %s tra i giri puliti, prima %s)." % ("migliorata" if dc < -100 else "peggiorata" if dc > 100 else "stabile", _s(ora["costanza"]), _s(prima["costanza"])))
    dp = ora["puliti_pct"] - prima["puliti_pct"]
    righe.append("Giri puliti: %.0f%% (prima %.0f%%)." % (ora["puliti_pct"], prima["puliti_pct"]))
    if ora["blocchi"] - prima["blocchi"] >= 0.3:
        righe.append("Più bloccaggi in frenata di prima: lavora sulla prima parte della frenata.")
    if d >= 0 and dp < 5:
        righe.append("Fermo da 5 sessioni: torna a una sola curva alla volta e chiedi un setup base nel Box.")
    return {"fatte": n, "tra": prossima, "testo": testo, "righe": righe[:4]}


def _carb(consumo, giri, unita):
    if not consumo:
        return "dopo 2 giri misuro il consumo e ti dico quanto caricarne"
    return "%.0f %s (%d giri + 1 di margine)" % (consumo * (giri + 1) + 0.5, unita, giri)


def programma(tipo, gioco, obiettivo=None, consumo=None, passo_ms=None, ultimo=None, setup_pendente=None):
    """Programma prima di uscire: obiettivo, uscite (giri, gomme, carburante) e cosa cambiare tra un'uscita e l'altra.
    ultimo = riepilogo dell'ultima sessione (per ripartire dalle decisioni prese)."""
    f1 = gioco == "F1 25"
    unita = "kg" if f1 else "L"
    cambia_setup = "nel garage del gioco" if gioco in ("Le Mans Ultimate", "F1 25") else "dal Box di Simapex"
    ob = (obiettivo or {}).get("testo") or "Giri puliti e costanti: prima la costanza, poi la velocità."
    uscite = []
    if tipo == "qualifica":
        uscite.append({"nome": "Uscita 1: giro secco", "giri": "1 di lancio + 2 veloci + 1 di rientro",
                       "gomme": "nuove; nel giro di lancio scaldale con frenate decise, non zig-zag",
                       "carburante": _carb(consumo, 4, unita),
                       "nota": "Il primo giro veloce al 95%, il secondo al 100%. Se sbagli una curva, abortisci e rifai: in qualifica conta un giro solo."})
        uscite.append({"nome": "Uscita 2 (se c'è tempo)", "giri": "1 di lancio + 2 veloci",
                       "gomme": "nuove", "carburante": _carb(consumo, 3, unita),
                       "nota": "Stesso setup: si cambia il pilota, non la macchina. Migliora solo il tratto dove hai perso di più."})
        ob = "Un giro secco pulito. " + ob
    elif tipo == "gara":
        uscite.append({"nome": "Gara", "giri": "tutta la gara (vedi il piano qui sotto)",
                       "gomme": "quelle provate nelle libere, pressioni già corrette",
                       "carburante": "dal piano per la sessione qui sotto (+1 giro di formazione)",
                       "nota": ("Passo da tenere: %s. " % formatta_tempo(passo_ms * 1.005) if passo_ms else "") +
                       "Primo giro senza rischi, poi giri tutti uguali. Spingi solo se chi hai davanti è vicino."})
        ob = "Arrivare in fondo puliti con un passo costante. " + ob
    else:
        prima = "setup attuale"
        if ultimo and ultimo.get("decisioni"):
            dd = ultimo["decisioni"][-1]
            prima = "setup attuale" + (" con la modifica che ha funzionato l'ultima volta" if dd["verdetto"] == "tieni" else " senza l'ultima modifica (era peggio)" if dd["verdetto"] == "annulla" else "")
        uscite.append({"nome": "Uscita 1: base", "giri": "1 di lancio + 5 giri", "gomme": "nuove, pressioni come da Box",
                       "carburante": _carb(consumo, 6, unita),
                       "nota": "Riferimento: %s. Nessun altro cambio. Guida al 90%%, stesso ritmo ogni giro." % prima})
        mod = setup_pendente or "UNA sola modifica (chiedila %s)" % ("in «Box»" if cambia_setup.startswith("dal") else cambia_setup)
        uscite.append({"nome": "Uscita 2: confronto", "giri": "1 di lancio + 5 giri",
                       "gomme": "stesse gomme e stessa benzina dell'uscita 1 (rifornisci uguale)",
                       "carburante": _carb(consumo, 6, unita),
                       "nota": "Ai box cambia solo: %s. Tutto il resto identico, così sai cosa ha fatto la differenza." % mod})
        uscite.append({"nome": "Uscita 3: decidi", "giri": "1 di lancio + 5 giri",
                       "gomme": "come prima", "carburante": _carb(consumo, 6, unita),
                       "nota": "Se l'uscita 2 è andata meglio tienila e prova un'altra modifica; se è andata peggio torna alla base. Il riepilogo dopo la sessione te lo dice."})
    return {"tipo": tipo, "nome_tipo": NOMI_TIPO.get(tipo, ""), "obiettivo": ob, "uscite": uscite,
            "coaching": "Dopo ogni uscita, ai box: guarda «Confronto giri» sul tratto in rosso. Una curva alla volta."}
