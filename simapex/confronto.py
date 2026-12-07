# -*- coding: utf-8 -*-
"""Confronto giri sul disegno della pista: due giri, dove si guadagna e dove si perde, i 3 punti peggiori.
Solo conti sui giri gia salvati (tracce.py): niente di questo gira mentre si guida."""
import os

from . import circuito, report, tracce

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
        out["disegno"] = {"x": pista_d["x"], "z": pista_d["z"], "lunghezza_m": pista_d.get("lunghezza_m")}
    return out
