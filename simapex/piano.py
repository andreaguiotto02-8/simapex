# -*- coding: utf-8 -*-
"""u01 - «Calendario dinamico»: gli allenamenti si costruiscono da soli intorno a lezioni col coach e gare online.

Solo calcoli (niente rete, niente IA, niente gioco): il piano non si salva, si ricalcola ogni volta da OGGI.
Per questo una sessione saltata non lascia arretrati: il giorno passato sparisce e quello che serviva davvero
(al massimo UNA sessione di recupero per gara, la piu' importante) va nel primo giorno libero prima della gara.
La gara piu' vicina ha sempre la precedenza sui giorni liberi.
"""
import datetime
import json
import os

FILE_PREFS = "piano_prefs.json"
GIORNI_IT = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
MESI_IT = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre")

PREFS_BASE = {"giorni": [0, 1, 2, 3, 4], "ora_sera": "21:00",        # in settimana si gira la sera
              "weekend": [5, 6], "ora_weekend": "15:00",            # nel weekend solo se serve ("se hai tempo")
              "max_settimana": 4, "minuti": 60}

# prima di una gara: (giorni prima, chiave, importanza, titolo, cosa fare). Piu' importanza = si recupera prima.
BISOGNI_GARA = ((6, "conoscenza", 1, "Conoscere pista e auto", "Giri puliti e sempre uguali: impara dove frenare e dove girare."),
                (4, "passo_gara", 3, "Passo gara e benzina", "Giri di fila a ritmo gara e consumo preciso: sai quanta benzina caricare."),
                (1, "qualifica", 2, "Qualifica e partenze", "Un giro secco di qualifica e due partenze da fermo."))
ORIZZONTE_GIORNI = 21
ARRETRATI_LEZIONE = 3        # una lezione di piu' di 3 giorni fa non chiede piu' la sessione di pratica

TIPI_LEZIONE = ("lezione", "coach")
TIPI_GARA = ("gara", "simgrid", "online")
TIPI_FISSI = ("sessione", "allenamento", "proposta")      # sessioni messe a mano: occupano il giorno


def _ora_ok(t, base):
    try:
        h, m = str(t).split(":")
        h, m = int(h), int(m)
        if 0 <= h < 24 and 0 <= m < 60:
            return "%02d:%02d" % (h, m)
    except Exception:
        pass
    return base


def prefs_valide(d):
    """Giorni e orari preferiti: qualunque cosa arrivi, ne esce sempre un dizionario buono."""
    d = d if isinstance(d, dict) else {}
    out = dict(PREFS_BASE)

    def giorni(x, base):
        try:
            v = sorted({int(i) for i in x if 0 <= int(i) <= 6})
            return v
        except Exception:
            return list(base)
    if "giorni" in d:
        out["giorni"] = giorni(d["giorni"], PREFS_BASE["giorni"])
    if "weekend" in d:
        out["weekend"] = giorni(d["weekend"], PREFS_BASE["weekend"])
    out["weekend"] = [g for g in out["weekend"] if g not in out["giorni"]]
    out["ora_sera"] = _ora_ok(d.get("ora_sera"), PREFS_BASE["ora_sera"])
    out["ora_weekend"] = _ora_ok(d.get("ora_weekend"), PREFS_BASE["ora_weekend"])
    try:
        out["max_settimana"] = max(1, min(7, int(d.get("max_settimana", PREFS_BASE["max_settimana"]))))
    except Exception:
        pass
    try:
        out["minuti"] = min((30, 60, 90), key=lambda x: abs(x - int(d.get("minuti", 60))))
    except Exception:
        pass
    return out


def carica_prefs(cartella):
    try:
        with open(os.path.join(cartella, FILE_PREFS), "r", encoding="utf-8") as f:
            return prefs_valide(json.load(f))
    except Exception:
        return prefs_valide(None)


def salva_prefs(cartella, d):
    p = prefs_valide(d)
    try:
        os.makedirs(cartella, exist_ok=True)
        with open(os.path.join(cartella, FILE_PREFS + ".tmp"), "w", encoding="utf-8") as f:
            json.dump(p, f, ensure_ascii=False)
        os.replace(os.path.join(cartella, FILE_PREFS + ".tmp"), os.path.join(cartella, FILE_PREFS))
    except OSError:
        pass
    return p


def _data(s):
    try:
        return datetime.datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except Exception:
        try:
            return datetime.datetime.strptime(str(s)[:10], "%Y-%m-%d")
        except Exception:
            return None


def giorno_bello(d):
    return "%s %d %s" % (GIORNI_IT[d.weekday()], d.day, MESI_IT[d.month - 1])


def tipo_evento(v):
    """'lezione', 'gara', 'fisso' (sessione messa a mano) o None (da ignorare)."""
    t = str(v.get("tipo") or "").lower()
    if t in TIPI_LEZIONE:
        return "lezione"
    if t in TIPI_FISSI:
        return "fisso"
    if t in TIPI_GARA or v.get("online") or v.get("sola_lettura"):
        return "gara"
    return None


def _ora_del_giorno(prefs, d):
    return prefs["ora_weekend"] if d.weekday() >= 5 else prefs["ora_sera"]


def costruisci(voci, giorni_giocati, prefs=None, adesso=None, orizzonte=ORIZZONTE_GIORNI, libero=True):
    """Il piano da oggi. `voci` = voci del calendario (manuali + SimGrid + condivise), `giorni_giocati` = insieme di 'AAAA-MM-GG'
    in cui c'e' stato almeno un giro. Ritorna {sessioni, eventi, note}. Mai un errore."""
    prefs = prefs_valide(prefs)
    adesso = adesso or datetime.datetime.now()
    oggi = adesso.date()
    giocati = {str(x)[:10] for x in (giorni_giocati or [])}
    consumati = set()
    eventi, fissi, occupati = [], set(), set()
    for v in voci or []:
        if v.get("fatto"):
            continue
        k, q = tipo_evento(v), _data(v.get("quando"))
        if not k or not q:
            continue
        g = q.date()
        if k == "fisso":
            if g >= oggi:
                fissi.add(g)
            continue
        if k == "gara" and g >= oggi and (g - oggi).days <= orizzonte:
            eventi.append({"k": "gara", "data": g, "quando": q, "voce": v})
            occupati.add(g)
        elif k == "lezione" and (g - oggi).days <= orizzonte and (oggi - g).days <= ARRETRATI_LEZIONE:
            eventi.append({"k": "lezione", "data": g, "quando": q, "voce": v})
            if g >= oggi:
                occupati.add(g)
    occupati |= fissi
    eventi.sort(key=lambda e: (e["data"], e["k"] != "gara"))      # la gara piu' vicina per prima

    def giorno_fatto(finestra_da, finestra_a):
        """Un giorno giocato nella finestra, non ancora usato da un altro bisogno."""
        d = finestra_da
        while d <= finestra_a and d <= oggi:
            s = d.isoformat()
            if s in giocati and s not in consumati:
                consumati.add(s)
                return d
            d += datetime.timedelta(days=1)
        return None

    # ---- bisogni: (evento, chiave, importanza, titolo, testo, giorno previsto, scadenza ultima)
    bisogni, note = [], []
    for e in eventi:
        R = e["data"]
        lista = []
        if e["k"] == "gara":
            for prima, chiave, imp, titolo, testo in sorted(BISOGNI_GARA, key=lambda b: -b[0]):
                lista.append((chiave, imp, titolo, testo, R - datetime.timedelta(days=prima), R - datetime.timedelta(days=1)))
        else:
            lista.append(("lezione", 3, "Mettere in pratica la lezione", (e["voce"].get("nota") or "Prova subito quello che ti ha detto il coach, con calma.").strip(),
                          R + datetime.timedelta(days=1), R + datetime.timedelta(days=ARRETRATI_LEZIONE)))
        persi, fatti_imp = [], 0
        for chiave, imp, titolo, testo, D, scad in lista:
            if e["k"] == "lezione":
                if R > oggi:
                    gia = None
                else:      # la lezione e' passata (o e' oggi): una sessione dal giorno della lezione in poi vale come pratica
                    gia = giorno_fatto(R, R + datetime.timedelta(days=ARRETRATI_LEZIONE))
                    if gia is not None:
                        continue
                    if D < oggi:
                        persi.append((chiave, imp, titolo, testo, D, scad))
                        continue
            elif D < oggi:
                if giorno_fatto(D - datetime.timedelta(days=1), D + datetime.timedelta(days=1)) is None:
                    persi.append((chiave, imp, titolo, testo, D, scad))
                else:
                    fatti_imp = max(fatti_imp, imp)
                continue
            elif D == oggi and giorno_fatto(D, D) is not None:
                continue
            bisogni.append({"e": e, "k": chiave, "imp": imp, "titolo": titolo, "testo": testo, "D": D, "scad": scad, "spostata": False})
        persi = [x for x in persi if x[1] > fatti_imp]      # se il lavoro piu' importante e' gia' fatto, il resto non si recupera
        if persi:      # niente arretrati: ne resta UNA, la piu' importante, da fare nel primo giorno libero
            p = max(persi, key=lambda x: (x[1], x[4]))
            bisogni.append({"e": e, "k": p[0], "imp": p[1], "titolo": p[2], "testo": p[3], "D": oggi, "scad": p[5], "spostata": True, "saltata_il": p[4]})
            nome = e["voce"].get("titolo") or ("gara" if e["k"] == "gara" else "lezione")
            note.append("Sessione saltata (%s): la sposto al primo giorno libero, senza arretrati. Resta una sola: %s per «%s»." % (giorno_bello(p[4]), p[2].lower(), nome))
            if len(persi) > 1:
                note.append("Le altre %d non le recuperi: contano di più le prossime." % (len(persi) - 1))

    # ---- sessioni gia' fatte oggi o in programma
    sessioni = []
    usati = set()
    settimane = {}

    def sett(d):
        return d.isocalendar()[:2]

    for s in sorted(giocati):
        try:
            d = datetime.date.fromisoformat(s)
        except Exception:
            continue
        if sett(d) == sett(oggi) and d <= oggi:
            settimane[sett(d)] = settimane.get(sett(d), 0) + 1
    if oggi.isoformat() in giocati:
        usati.add(oggi)
        sessioni.append({"data": oggi.isoformat(), "stato": "fatto", "ora": None, "tipo": "fatto", "titolo": "Allenamento di oggi", "motivo": "Hai già girato oggi.",
                         "focus": None, "k": None, "evento": None, "spostata": False})

    def libero_da(d):
        if d < oggi or d in usati or d in occupati:
            return False
        if d == oggi and adesso.hour >= 22 and adesso.minute >= 0:      # la serata e' finita
            return False
        if d.weekday() not in prefs["giorni"] and d.weekday() not in prefs["weekend"]:
            return False
        return settimane.get(sett(d), 0) < prefs["max_settimana"]

    def trova(target, minimo, massimo):
        migliore, voto = None, None
        d = max(minimo, oggi)
        while d <= massimo:
            if libero_da(d):
                v = (target - d).days if d <= target else (d - target).days * 1.5
                if d.weekday() >= 5 and d.weekday() in prefs["weekend"]:
                    v += 0.25      # il weekend e' «se hai tempo»: a parita' si preferisce la sera in settimana
                if voto is None or v < voto:
                    migliore, voto = d, v
            d += datetime.timedelta(days=1)
        return migliore

    for b in sorted(bisogni, key=lambda x: (x["e"]["data"], x["spostata"], -x["imp"], x["D"])):      # prima i giorni previsti, il recupero riempie i giorni che restano
        e = b["e"]
        minimo = e["data"] + datetime.timedelta(days=1) if e["k"] == "lezione" else oggi
        d = trova(b["D"], minimo, b["scad"])
        if d is None:
            if b["spostata"]:
                note.append("Non c'è un giorno libero prima di «%s»: la sessione di recupero salta." % (e["voce"].get("titolo") or "la gara"))
            continue
        usati.add(d)
        settimane[sett(d)] = settimane.get(sett(d), 0) + 1
        nome = (e["voce"].get("titolo") or "").split(" · ")
        pista = nome[-1] if len(nome) > 1 else (nome[0] if nome else "")
        dopo = (e["data"] - d).days
        if e["k"] == "gara":
            motivo = ("%d giorni prima di «%s»" % (dopo, e["voce"].get("titolo") or "la gara")) if dopo > 1 else                      ("il giorno prima di «%s»" % (e["voce"].get("titolo") or "la gara")) if dopo == 1 else "il giorno della gara"
        else:
            motivo = "dopo la lezione di %s col coach" % giorno_bello(e["data"])
        sessioni.append({"data": d.isoformat(), "stato": "da fare", "ora": _ora_del_giorno(prefs, d), "tipo": "gara" if e["k"] == "gara" else "lezione",
                         "titolo": b["titolo"], "motivo": motivo[0].upper() + motivo[1:] if motivo else "", "focus": b["testo"], "k": b["k"],
                         "evento": {"k": e["k"], "id": e["voce"].get("id"), "titolo": e["voce"].get("titolo"), "quando": str(e["voce"].get("quando") or "")[:16],
                                    "gioco": e["voce"].get("gioco"), "pista": pista},
                         "spostata": bool(b["spostata"]), "saltata_il": b["saltata_il"].isoformat() if b.get("saltata_il") else None, "giorno_bello": giorno_bello(d)})

    # ---- giorni liberi senza gara ne' lezione: allenamento libero (solo la sera in settimana, solo 7 giorni, senza arretrati)
    if libero:
        d = oggi
        while (d - oggi).days < 7:
            if d.weekday() in prefs["giorni"] and libero_da(d):
                usati.add(d)
                settimane[sett(d)] = settimane.get(sett(d), 0) + 1
                sessioni.append({"data": d.isoformat(), "stato": "da fare", "ora": _ora_del_giorno(prefs, d), "tipo": "libero", "titolo": "Allenamento libero",
                                 "motivo": "Nessuna gara vicina: lavori sul punto debole di oggi.", "focus": None, "k": "libero", "evento": None, "spostata": False,
                                 "saltata_il": None, "giorno_bello": giorno_bello(d)})
            d += datetime.timedelta(days=1)

    for s in sessioni:
        s["giorno_bello"] = s.get("giorno_bello") or giorno_bello(datetime.date.fromisoformat(s["data"]))
        s["minuti"] = prefs["minuti"]
    sessioni.sort(key=lambda s: (s["data"], s["stato"] != "fatto"))
    return {"ok": True, "oggi": oggi.isoformat(), "prefs": prefs, "sessioni": sessioni, "note": note,
            "eventi": [{"k": e["k"], "quando": e["quando"].strftime("%Y-%m-%d %H:%M"), "titolo": e["voce"].get("titolo"), "id": e["voce"].get("id")} for e in eventi]}


def voce_del_giorno(piano, data):
    for s in (piano or {}).get("sessioni") or []:
        if s["data"] == data and s["stato"] != "fatto":
            return s
    return None
