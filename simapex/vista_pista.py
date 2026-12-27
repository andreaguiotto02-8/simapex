# -*- coding: utf-8 -*-
"""c01 (23/12/2026): «In pista» in tre schermate - Guida, Tempi, Telemetria - uguali su PC e telefono.

Qui ci sono solo calcoli su numeri GIA' letti (stato del gioco, giri salvati, tracce): nessuna lettura in piu' dal gioco, niente rete.
Regola: un dato che il gioco non da' non c'e' (la casella manca, mai numeri finti).
"""
from . import blocchi as bl
from . import curve_ufficiali as cu
from . import box_radio
from . import risposte_radio as rr

SESSIONI = {0: "prove", 1: "qualifica", 2: "gara"}
RUOTE = ("AS", "AD", "PS", "PD")          # anteriore/posteriore, sinistra/destra (stesso ordine di temp_gomme)
SOGLIA_CURVA = 0.05                        # il problema e' «alla curva N» se sta entro il 5% di giro da quella curva
MAX_GIRI = 40                              # righe della tabella dei tempi


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def tempo(ms):
    """1:42.318 (punto decimale, come nei tempi di corsa). Vuoto se non c'e'."""
    if not _num(ms) or ms <= 0 or ms > 3600000 * 3:
        return None
    ms = int(round(ms))
    return "%d:%02d.%03d" % (ms // 60000, ms % 60000 // 1000, ms % 1000)


def settore(ms):
    """41.220 (secondi, tre decimali); sopra il minuto 1:02.100."""
    if not _num(ms) or ms <= 0 or ms > 600000:
        return None
    ms = int(round(ms))
    return "%d:%02d.%03d" % (ms // 60000, ms % 60000 // 1000, ms % 1000) if ms >= 60000 else "%d.%03d" % (ms // 1000, ms % 1000)


def differenza(ms, limite=600000):
    """-0.142 / +0.350 / +0.000 (tre decimali). None se non c'e' o e' assurda."""
    if not _num(ms) or abs(ms) > limite:
        return None
    return "%+.3f" % (ms / 1000.0)


def segno(ms):
    return None if not _num(ms) else ("meglio" if ms < 0 else "peggio" if ms > 0 else "pari")


def orario(s):
    if not _num(s) or s < 0 or s > 86400:
        return None
    s = int(s)
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def pulito(g):
    """Un giro e' «pulito» se il gioco non l'ha annullato e Simapex non ha visto problemi (limiti pista, incidente)."""
    return g.get("valido", True) is not False and not g.get("sporco")


def curva_di(pos, curve):
    """Numero della curva (come sulla mappa) piu' vicina a pos, se entro SOGLIA_CURVA; altrimenti None."""
    if not curve or not _num(pos):
        return None
    j = min(range(len(curve)), key=lambda i: min(abs(curve[i] - pos), 1 - abs(curve[i] - pos)))
    d = abs(curve[j] - pos)
    return j + 1 if min(d, 1 - d) <= SOGLIA_CURVA else None


def motivo(g, curve):
    """Il perche' di un giro sporco, breve: «Track limits, curva 9». None se il giro e' pulito."""
    if pulito(g):
        return None
    dove = g.get("sporco_dove") or {}
    mot = set(g.get("sporco_motivi") or [])
    if "limiti" in dove or ("limiti_pista" in mot and "fuori" not in dove):
        k, testo = "limiti", "Track limits"
    elif "fuori" in dove:
        k, testo = "fuori", "Fuori pista"
    elif "incidente" in mot or "incidente" in dove:
        k, testo = "incidente", "Incidente"
    else:
        k, testo = "annullato", "Annullato dal gioco"
    c = curva_di(dove.get(k), curve)
    return "%s, %s" % (testo, cu.cv(curve, c)) if c else testo


def icona(g, veloce):
    """veloce = cronometro viola; pulito = spunta grigia; sporco = x rossa."""
    if not pulito(g):
        return "sporco"
    return "veloce" if veloce else "pulito"


def giri_di(giri, st):
    """I giri della pista e dell'auto in corso, dal piu' vecchio al piu' recente."""
    return [g for g in giri or [] if g.get("auto") == st.get("auto") and g.get("pista") == st.get("pista") and _num(g.get("tempo_ms"))]


def migliore_pulito(giri, rif_tr=None):
    """Giro piu' veloce tra quelli puliti (mai uno sporco). Se non ce n'e', il tempo del migliore delle tracce (che non e' mai sporco)."""
    ok = [g for g in giri if pulito(g)]
    if ok:
        return min(ok, key=lambda g: g["tempo_ms"])
    if rif_tr and not rif_tr.get("sp") and _num(rif_tr.get("tempo_ms")):
        return {"tempo_ms": rif_tr["tempo_ms"], "da_tracce": True}
    return None


def barra(st):
    nome = st.get("nome_pista") or st.get("pista") or ""
    n = st.get("sessione")
    ses = (st.get("tipo_sessione") or SESSIONI.get(n) or "").strip().lower()
    sx = ", ".join(x for x in (str(nome).strip(), ses) if x)
    pos = st.get("posizione")
    dx = []
    if _num(pos) and pos > 0:
        dx.append("P%d" % pos)
    t = orario(st.get("tempo_rimasto_s")) if st.get("tempo_rimasto_s") else None
    if t:
        dx.append(t)
    else:
        tot, fatti = st.get("giri_totali"), st.get("giri_completati")
        if _num(tot) and 0 < tot < 1000 and _num(fatti):
            dx.append("giro %d/%d" % (min(fatti + 1, tot), tot))
    return {"sx": sx, "dx": " · ".join(dx)}


def gomma_critica(st):
    """Solo la gomma che scotta (sopra la finestra del gioco): «PS 95°». None se nessuna lo e'."""
    t = rr._quattro(st.get("temp_gomme"))
    if not t:
        return None
    alto = box_radio.FINESTRA.get(st.get("gioco") or "ACC", (70, 100))[1]
    i = max(range(4), key=lambda k: t[k])
    if t[i] <= alto:
        return None
    return {"ruota": RUOTE[i], "temp": int(round(t[i])), "txt": "%s %d°" % (RUOTE[i], round(t[i]))}


def guida(st, giri, sessione, rif_tr):
    d = st.get("delta_ms") if st.get("collegato") else None
    tx = differenza(d, 60000)
    out = {"delta": {"txt": tx, "segno": segno(d) if tx else None}}
    ultimo = None
    ult_ms = st.get("ultimo_giro_ms")
    if _num(ult_ms) and ult_ms > 0:
        ultimo = {"txt": tempo(ult_ms), "icona": None}
        reg = next((g for g in reversed(giri) if g["tempo_ms"] == ult_ms), None)
        if reg:
            best = migliore_pulito(sessione)      # il cronometro viola e' del giro piu' veloce (pulito) della sessione
            veloce = pulito(reg) and best is not None and best["tempo_ms"] == reg["tempo_ms"]
            ultimo["icona"] = icona(reg, veloce)
    out["ultimo"] = ultimo
    b = migliore_pulito(giri, rif_tr)
    out["migliore"] = {"txt": tempo(b["tempo_ms"])} if b else None
    gi = rr.giri_di_benzina(st) if st.get("collegato") else None
    out["benzina"] = {"txt": "%.1f" % gi} if _num(gi) and gi < 1000 else None
    if out["benzina"] and _num(st.get("carburante")) and 0 <= st["carburante"] < 1000:       # h01: anche quanti litri (kg in F1) ci sono dentro
        out["benzina"]["litri"] = "%.0f %s" % (st["carburante"], "kg" if st.get("gioco") == "F1 25" else "L")
    out["gomma"] = gomma_critica(st)
    return out


def tempi(st, giri, curve, marche=None, note=None):
    """Tabella dal giro piu' recente. Settori solo se il gioco li da' (tutti e tre).
    g02: i giri sono anche divisi in blocchi (giri veloci / passo gara, giro di separazione in mezzo): solo un calcolo per vedere, i giri sono gli stessi."""
    best = migliore_pulito(giri)
    migliori_s = [None, None, None]
    for k in range(3):
        v = [g["settori"][k] for g in giri if pulito(g) and isinstance(g.get("settori"), list) and len(g["settori"]) == 3 and _num(g["settori"][k])]
        migliori_s[k] = min(v) if v else None
    ha_s = False
    ha_b = False
    n_tot = len(giri)
    righe = {}
    for i in range(n_tot - 1, max(-1, n_tot - 1 - MAX_GIRI), -1):
        g = giri[i]
        s = g.get("settori") if isinstance(g.get("settori"), list) and len(g.get("settori")) == 3 else None
        veloce = best is not None and pulito(g) and g["tempo_ms"] == best["tempo_ms"]
        r = {"n": g.get("giro") if _num(g.get("giro")) else i + 1, "txt": tempo(g["tempo_ms"]), "icona": icona(g, veloce), "motivo": motivo(g, curve)}
        if _num(g.get("carburante")) and g["carburante"] >= 0:        # h01: la benzina rimasta a fine giro, solo se il gioco la da'
            r["b"] = "%.1f" % g["carburante"]
            ha_b = True
        if note and (g["tempo_ms"] in note.get("tempi", ()) or r["n"] in note.get("giri", ())):       # h01: c'e' un appunto di quel giro
            r["nota"] = True
        if s:
            ha_s = True
            r["s"] = [settore(x) for x in s]
            r["s_viola"] = [bool(pulito(g) and migliori_s[k] is not None and s[k] == migliori_s[k]) for k in range(3)]
        righe[i] = r
    out = {"giri": [righe[i] for i in sorted(righe, reverse=True)], "ha_settori": ha_s, "ha_benzina": ha_b}
    # j02: i giri della sessione in corso, dal piu' vecchio, per la lista semplice di Pista (PC e telefono): la regola delle icone sta in pista3.js
    out["grezzi"] = [{"n": g.get("giro") if _num(g.get("giro")) else i + 1, "ts": g.get("ts") or 0, "ms": g["tempo_ms"], "sp": not pulito(g),
                      "sm": motivo(g, curve) if not pulito(g) else None, "se": g.get("sess")} for i, g in enumerate(giri)]
    try:
        gi = [{"ms": g["tempo_ms"], "ts": g.get("ts") or 0, "sp": not pulito(g), "sess": g.get("sess")} for g in giri]
        blocchi = []
        for b in reversed(bl.dividi(gi, marche)):
            if b["k"] == "sep":
                if b["i"] in righe:
                    r = dict(righe[b["i"]], icona="separazione", motivo="Giro di separazione")
                    blocchi.append({"sep": True, "giri": [r]})
                continue
            rr = [righe[i] for i in reversed(b["i"]) if i in righe]
            if rr:
                blocchi.append({"tipo": b["tipo"], "titolo": bl.titolo(gi, b), "giri": rr})
        out["blocchi"] = blocchi
    except Exception:
        pass            # i blocchi sono solo una comodita': senza, la tabella resta quella di prima
    return out


def _tratto(tr):
    return {"v": [int(round(x)) for x in tr["v"]], "tempo": tempo(tr.get("tempo_ms")), "giro": tr.get("giro")}


def _giro_di(tr, giri):
    for g in reversed(giri):
        if g["tempo_ms"] == tr.get("tempo_ms") and abs((g.get("ts") or 0) - (tr.get("ts") or 0)) <= 20:
            return g
    return None


def _pos_settori(tr, s):
    """Dove (0..1 sul giro) finiscono il settore 1 e il 2, dalla traccia del giro e dai suoi settori."""
    t = tr.get("t") or []
    if not s or len(t) < 3 or not t[-1]:
        return None
    out = []
    for cum in (s[0], s[0] + s[1]):
        j = next((k for k, x in enumerate(t) if x >= cum), None)
        if j is None:
            return None
        out.append(round(j / float(len(t) - 1), 4))
    return out


def telemetria(st, giri, traccia):
    """Velocita dell'ultimo giro (con traccia) sul migliore, divisioni dei settori e differenza per settore.
    traccia = {"giri": [tracce del giro, dalla piu' vecchia], "migliore": traccia o None}"""
    tg = [x for x in (traccia or {}).get("giri") or [] if x.get("v")]
    if not tg:
        return {"ok": False}
    ult = tg[-1]
    puliti = [x for x in tg[:-1] if not x.get("sp")]
    mig = (traccia or {}).get("migliore")
    rif, nome = None, "Migliore"
    if mig and mig.get("v") and not mig.get("sp"):
        if (mig.get("tempo_ms"), mig.get("ts")) == (ult.get("tempo_ms"), ult.get("ts")):
            rif = min(puliti, key=lambda x: x["tempo_ms"]) if puliti else None
            nome = "Migliore precedente"
        else:
            rif = mig
    g_ult, g_rif = _giro_di(ult, giri), (_giro_di(rif, giri) if rif else None)
    s_u = g_ult.get("settori") if g_ult and isinstance(g_ult.get("settori"), list) and len(g_ult["settori"]) == 3 else None
    s_r = g_rif.get("settori") if g_rif and isinstance(g_rif.get("settori"), list) and len(g_rif["settori"]) == 3 else None
    out = {"ok": True, "ultimo": dict(_tratto(ult), giro=ult.get("giro")), "rif": None, "nome_rif": nome, "div": _pos_settori(ult, s_u) if s_u else None, "diff": []}
    if rif:
        out["rif"] = _tratto(rif)
        if s_u and s_r:
            for k in range(3):
                dms = s_u[k] - s_r[k]
                out["diff"].append({"k": "Settore %d" % (k + 1), "txt": differenza(dms), "segno": segno(dms)})
        dt = ult["tempo_ms"] - rif["tempo_ms"]
        out["diff"].append({"k": "Totale", "txt": differenza(dt), "segno": segno(dt)})
    return out


def costruisci(st, tutti, sessione, curve=None, traccia=None, sez="guida", marche=None, note=None):
    """La vista per `sez` (guida | tempi | telemetria). tutti = giri salvati, sessione = giri della sessione in corso.
    Mai un errore: i dati mancanti non ci sono."""
    st = st or {}
    out = {"ok": True, "collegato": bool(st.get("collegato")), "gioco": st.get("gioco"), "barra": barra(st), "sez": sez}
    if not out["collegato"]:
        return out
    tutti, sessione = giri_di(tutti, st), giri_di(sessione, st)
    if sez == "tempi":
        out["tempi"] = tempi(st, sessione, curve or [], marche, note)
    elif sez == "telemetria":
        out["tel"] = telemetria(st, tutti, traccia)
    else:
        out["guida"] = guida(st, tutti, sessione, (traccia or {}).get("migliore"))
        try:        # h01: «Ultimi giri» sotto i riquadri della Guida (gli stessi numeri di Tempi, solo gli ultimi 6)
            u = tempi(st, sessione[-6:], curve or [], None, note)
            u.pop("blocchi", None)
            u.pop("grezzi", None)
            out["guida"]["ultimi"] = u
        except Exception:
            pass
    return out
