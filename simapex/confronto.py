# -*- coding: utf-8 -*-
"""Confronto giri sul disegno della pista: due giri, dove si guadagna e dove si perde, i 3 punti peggiori.
Solo conti sui giri gia salvati (tracce.py): niente di questo gira mentre si guida."""
import os

from . import circuito, curve_ufficiali, report, scheda_pista, tracce, vista_pista

N = tracce.N
SEGMENTI = tracce.SEGMENTI
PER = N // SEGMENTI


def _giri_con_traccia(tr, auto, pista):
    return tracce.lista_giri(tr, auto, pista)


def elenco(tr, giri, cartella_piste=None):
    """Per ogni auto/pista con giri registrati: i giri scelti, i riferimenti, le sessioni (miglior giro con traccia di ognuna).
    I giochi vengono dal campo `gioco` dei giri, se c'e."""
    viste, out = set(), []
    for g in reversed(giri):
        k = (g.get("auto"), g.get("pista"))
        if not k[0] or not k[1] or k in viste:
            continue
        viste.add(k)
        lista = _giri_con_traccia(tr, *k)
        if len(lista) < 1:
            continue
        sess = []
        for s in tracce_sessioni(tr, giri, *k)[:8]:
            sess.append(s)
        pista_ok = bool(cartella_piste is not None and circuito.carica_tracciato(k[1], cartella_piste))
        out.append({"auto": k[0], "pista": k[1], "gioco": g.get("gioco") or "", "disegno": pista_ok, "giri": lista[:30],
                    "riferimenti": tracce.lista_riferimenti(tr, *k), "sessioni": sess})
        if len(out) >= 40:
            break
    return out


PAUSA_SESSIONE = 1200      # più di 20 minuti tra due giri = sessione nuova
PISTE_ONLINE = 8           # per gioco: le auto/piste più recenti con i giri da scegliere sul telefono


def file_giri(auto, pista):
    return "%s__%s.json" % (circuito.nome_file(auto), circuito.nome_file(pista))


def settori_veri(registro, auto, pista):
    """b04: i settori letti dal gioco, per giro: lista (tempo_ms, ts, [s1, s2, s3]) dei giri del registro che li hanno."""
    out = []
    for r in registro or []:
        s = r.get("settori")
        if r.get("auto") == auto and r.get("pista") == pista and isinstance(s, (list, tuple)) and len(s) == 3 \
                and all(isinstance(x, (int, float)) and x > 0 for x in s):
            out.append((r.get("tempo_ms"), r.get("ts") or 0, [int(x) for x in s]))
    return out


def giri_da_scegliere(tr, auto, pista, gioco="", cartella_piste=None, nome_auto="", registro=None, marche=None):
    """Tutti i giri salvati di un'auto su una pista (ultimi 50 + il migliore di sempre), con le tracce in numeri interi,
    per scegliere e confrontare dal telefono quelli che si vuole (anche di sessioni e giorni diversi)."""
    d = tr.carica(auto, pista)
    rec = d.get("migliore")
    giri = [g for g in (d.get("giri") or []) if len(g.get("t") or []) == N + 1 and len(g.get("v") or []) == N]
    if rec and len(rec.get("t") or []) == N + 1 and len(rec.get("v") or []) == N and not any(tracce.chiave_giro(g) == tracce.chiave_giro(rec) for g in giri):
        giri = [rec] + giri
    giri.sort(key=lambda g: g.get("ts", 0))
    out, sess, prima = [], 0, None
    veri = settori_veri(registro, auto, pista)
    pista_c = circuito.carica_tracciato(pista, cartella_piste) if cartella_piste else None
    for g in giri:
        ts = int(g.get("ts", 0))
        if prima is None or ts - prima > PAUSA_SESSIONE:
            sess = ts
        prima = ts
        m = _punti(g, "m")
        out.append({"k": tracce.chiave_giro(g), "ts": ts, "s": sess, "tempo_ms": int(g["tempo_ms"]),
                    "record": bool(rec and tracce.chiave_giro(rec) == tracce.chiave_giro(g)),
                    "t": [int(round(x)) for x in g["t"]], "v": [int(round(x)) for x in g["v"]],
                    "f": [int(round(x * 100)) for x in g["f"]], "g": [int(round(x * 100)) for x in g["g"]],
                    "m": [int(x) for x in m] if m else None})
        if g.get("mc"):
            out[-1]["mc"] = str(g["mc"])
        # b04: se il gioco ha dato i settori di quel giro si usano quelli, non la pista divisa in tre parti uguali
        for tm, tsr, sv in veri:
            if tm == out[-1]["tempo_ms"] and abs(tsr - ts) <= 20 and abs(sum(sv) - tm) <= 50:
                out[-1]["sx"] = sv
        # e1: giro sporco e perche' (dal registro), cosi' anche il telefono fuori casa sa quali giri non contano
        for r in registro or []:
            if r.get("auto") == auto and r.get("pista") == pista and r.get("tempo_ms") == out[-1]["tempo_ms"] and abs((r.get("ts") or 0) - ts) <= 20:
                ty = report.TIPI.get(r.get("sess"))
                if ty:
                    out[-1]["ty"] = ty
                if not vista_pista.pulito(r):
                    out[-1]["sp"] = 1
                    mo = vista_pista.motivo(r, (pista_c or {}).get("curve"))
                    if mo:
                        out[-1]["sm"] = mo
                break
    pista_d = circuito.carica_tracciato(pista, cartella_piste) if cartella_piste else None
    try:      # q13: i punti deboli dell'auto su questa pista, scritti dallo script sui giri veri (q28b: con i numeri delle curve)
        punti = scheda_pista.deboli(out, (pista_d or {}).get("curve"))
    except Exception:
        punti = []
    return {"auto": auto, "pista": pista, "gioco": gioco, "giri": out, "nome_auto": str(nome_auto or "")[:60],
            "marche": [{"ts": int(m["ts"]), "tipo": m["tipo"]} for m in marche or []],      # g02: «inizio passo gara» detto in radio (solo per i blocchi di Tempi)
            "scheda": {"deboli": punti},
            "lunghezza_m": (pista_d or {}).get("lunghezza_m") or 0,
            "disegno": {"x": [round(a) for a in pista_d["x"]], "z": [round(a) for a in pista_d["z"]], "curve": list(pista_d.get("curve") or []), **curve_ufficiali.per_json(pista_d)} if pista_d else None}


def indice_giri(tr, giri, per_gioco=PISTE_ONLINE):
    """Le auto/piste con giri da scegliere, le più recenti prima (al massimo per_gioco per gioco)."""
    from . import classi, giochi
    viste, conta, out = set(), {}, []
    for g in reversed(giri):
        k = (g.get("auto"), g.get("pista"))
        if not k[0] or not k[1] or k in viste:
            continue
        viste.add(k)
        gioco = giochi.di(g)
        if conta.get(gioco, 0) >= per_gioco:
            continue
        lista = tracce.lista_giri(tr, *k)
        if not lista:
            continue
        conta[gioco] = conta.get(gioco, 0) + 1
        con_classe = next((x for x in reversed(giri) if (x.get("auto"), x.get("pista")) == k and x.get("classe")), g)
        out.append({"auto": k[0], "pista": k[1], "gioco": gioco, "classe": classi.di(con_classe), "file": file_giri(*k),
                    "n": len(lista), "migliore_ms": min(x["tempo_ms"] for x in lista), "ultimo_ts": int(g.get("ts") or 0)})
    return out


def tracce_sessioni(tr, giri, auto, pista):
    """Una voce per sessione di quell'auto e pista (la piu recente prima): miglior giro che ha la traccia."""
    out = []
    for s in report.tutte_le_sessioni([x for x in giri if x.get("auto") == auto and x.get("pista") == pista]):
        t = tracce._migliore_con_traccia(tr, auto, pista, s)
        if t:
            out.append({"id": s[0].get("ts") or 0, "k": tracce.chiave_giro(t), "tempo_ms": t["tempo_ms"], "giri": len(s)})
    return out


def _punti(g, chiave):
    v = g.get(chiave)
    return v if v and len(v) >= N else None


def _consiglio(a, b, s):
    """Una frase semplice su cosa e' successo in un tratto (a = tuo giro, b = riferimento)."""
    i0, i1 = s * PER, (s + 1) * PER
    va, vb = a["v"][i0:i1], b["v"][i0:i1]
    fa, fb = a["f"][i0:i1], b["f"][i0:i1]
    ga, gb = a["g"][i0:i1], b["g"][i0:i1]
    dmin = min(va) - min(vb)
    dfre = (sum(fa) - sum(fb)) / PER
    dgas = (sum(ga) - sum(gb)) / PER
    if dfre > 0.12:
        return "Freni più a lungo del riferimento: prova a staccare un po' più tardi e a lasciare il freno prima."
    if dmin <= -4:
        return "Al punto più lento hai %d km/h meno: porta più velocità al centro curva." % abs(round(dmin))
    if dgas < -0.12:
        return "Dai gas più tardi o meno deciso: prova a riaprire prima in uscita."
    if dmin >= 4 and dfre < -0.05:
        return "Qui sei più veloce e freni meno: vedi se puoi tenerlo anche negli altri punti."
    return "Differenza piccola e distribuita: guarda i grafici qui sotto."


def confronta(tr, auto, pista, ka, kb, cartella_piste=None, lunghezza_m=None):
    """Tutto quello che serve per disegnare: pista, differenza lungo il giro, grafici dei due giri, 3 punti dove si perde."""
    a = tracce.riferimenti(tr, auto, pista).get(ka) if str(ka).startswith("@") else tracce._trova(tr, auto, pista, ka)
    b = tracce.riferimenti(tr, auto, pista).get(kb) if str(kb).startswith("@") else tracce._trova(tr, auto, pista, kb)
    if not a or not b or len(a.get("t", [])) != N + 1 or len(b.get("t", [])) != N + 1:
        return None
    delta = [a["t"][i] - b["t"][i] for i in range(N + 1)]          # + = A (il tuo) e' indietro
    passo = [delta[i + 1] - delta[i] for i in range(N)]            # quanto si guadagna o perde in ogni punto
    seg = tracce.confronta(a, b)
    ordine = sorted(range(SEGMENTI), key=lambda i: -seg[i])
    peggiori = []
    for s in ordine[:3]:
        if seg[s] < 10:
            break
        peggiori.append({"seg": s, "da": s / float(SEGMENTI), "a": (s + 1) / float(SEGMENTI), "ms": seg[s], "testo": _consiglio(a, b, s)})
    migliori = [{"seg": s, "da": s / float(SEGMENTI), "a": (s + 1) / float(SEGMENTI), "ms": seg[s]}
                for s in sorted(range(SEGMENTI), key=lambda i: seg[i])[:3] if seg[s] <= -10]
    pista_d = circuito.carica_tracciato(pista, cartella_piste) if cartella_piste else None
    out = {"auto": auto, "pista": pista, "lunghezza_m": (pista_d or {}).get("lunghezza_m") or lunghezza_m or 0,
           "a": {"nome": a.get("nome") or "", "tempo_ms": a["tempo_ms"], "ts": a.get("ts", 0), "v": a["v"], "f": a["f"], "g": a["g"],
                 "m": _punti(a, "m")},
           "b": {"nome": b.get("nome") or "", "tempo_ms": b["tempo_ms"], "ts": b.get("ts", 0), "v": b["v"], "f": b["f"], "g": b["g"],
                 "m": _punti(b, "m")},
           "passo": passo, "segmenti": seg, "peggiori": peggiori, "migliori": migliori,
           "totale_ms": a["tempo_ms"] - b["tempo_ms"], "disegno": None}
    if pista_d:
        out["disegno"] = {"x": pista_d["x"], "z": pista_d["z"], "lunghezza_m": pista_d.get("lunghezza_m"), "curve": list(pista_d.get("curve") or []), **curve_ufficiali.per_json(pista_d)}
    return out
