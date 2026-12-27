# -*- coding: utf-8 -*-
"""q29c: «Sessioni di gioco» con gli stint, solo per far VEDERE i giri gia' registrati (non cambia come si salvano ne' come si contano).

Una sessione di gioco = i giri di una stessa auto e pista, senza una pausa lunga in mezzo (90 minuti: quanto basta per
una cena, non per una serata). Dentro, lo stint e' il pezzo tra un'uscita dai box e il rientro: Simapex non salva i giri
con i box in mezzo, quindi un buco di tempo tra due giri registrati (piu' lungo di un giro) = si e' passati dai box.
«Sporco» = il gioco ha annullato il giro (limiti pista...). «Lento» = piu' del 7% sopra il miglior giro valido: e' lo
stesso criterio «pulito» del report di sessione. Nessun calcolo pesante: pochi giri, una passata."""
from . import giochi
from .telemetria import formatta_tempo

PAUSA_GIOCO_S = 90 * 60
SOGLIA_LENTO = 1.07
MAX_SESSIONI = 14          # per il telefono: le piu' recenti
MAX_GIRI = 400


def _ts(g):
    return g.get("ts") or 0


TOLLERANZA_TS = 5      # i due registri scrivono lo stesso giro a pochi istanti di distanza
CAMPI_ANALISI = ("valido", "nome_auto", "nome_pista", "usura", "energia", "serbatoio", "classe",
                 "settori", "sporco", "sporco_motivo", "sporco_motivi", "veloce_sessione", "veloce_sempre", "consumo", "lung")


def arricchisci(giri_stile, giri_analisi, aggiungi_mancanti=False):
    """Il registro dello stile (quello delle liste) non scrive se il gioco ha annullato il giro: lo sa il registro dell'analisi.
    Qui si copia quel dato (valido, nome auto, gomme, energia) sul giro con lo stesso tempo e lo stesso minuto. Non cambia i registri:
    restituisce copie. Con aggiungi_mancanti=True i giri che esistono solo nell'analisi si aggiungono (per la vista Sessioni)."""
    per = {}
    for a in giri_analisi or []:
        if a.get("tempo_ms"):
            per.setdefault((a.get("auto"), a.get("pista"), a["tempo_ms"]), []).append(a)
    usati = set()
    out = []
    for g in giri_stile or []:
        n = dict(g)
        for a in per.get((g.get("auto"), g.get("pista"), g.get("tempo_ms")), []):
            if id(a) not in usati and abs(_ts(a) - _ts(g)) <= TOLLERANZA_TS:
                usati.add(id(a))
                for k in CAMPI_ANALISI:
                    if a.get(k) is not None and n.get(k) is None:
                        n[k] = a[k]
                if n.get("carburante") is None and a.get("carburante") is not None:
                    n["carburante"] = a["carburante"]
                break
        out.append(n)
    if aggiungi_mancanti:
        out += [dict(a) for a in giri_analisi or [] if id(a) not in usati and a.get("tempo_ms") and a.get("auto") and a.get("pista")]
    return out


def divide_sessioni(giri, pausa=PAUSA_GIOCO_S):
    """Giri (qualsiasi ordine) divisi in sessioni di gioco, dalla piu' recente. Cambia auto/pista o pausa lunga = un'altra."""
    ok = sorted([g for g in giri or [] if g.get("tempo_ms") and g.get("auto") and g.get("pista")], key=_ts)
    out, cur = [], []
    for g in ok:
        if cur and (g["auto"] != cur[-1]["auto"] or g["pista"] != cur[-1]["pista"] or (_ts(g) and _ts(cur[-1]) and _ts(g) - _ts(cur[-1]) > pausa)):
            out.append(cur)
            cur = []
        cur.append(g)
    if cur:
        out.append(cur)
    return list(reversed(out))


def _nuovo_stint(prec, g):
    """Tra i due giri c'e' stato un passaggio dai box? Il giro registrato dura quanto la distanza dal precedente, se no manca un giro."""
    if g.get("sess") is not None and prec.get("sess") is not None and g["sess"] != prec["sess"]:
        return True
    if not _ts(g) or not _ts(prec):
        return False
    extra = (_ts(g) - _ts(prec)) - g["tempo_ms"] / 1000.0
    return extra > max(25.0, g["tempo_ms"] / 1000.0 * 0.25)


def divide_stint(sess):
    out, cur = [], []
    for g in sess:
        if cur and _nuovo_stint(cur[-1], g):
            out.append(cur)
            cur = []
        cur.append(g)
    if cur:
        out.append(cur)
    return out


def _migliore_valido(laps):
    v = [g["tempo_ms"] for g in laps if g.get("valido", True)]
    return min(v) if v else min(g["tempo_ms"] for g in laps)


def _usura(g):
    u = g.get("usura")
    if isinstance(u, (list, tuple)):
        n = [x for x in u if isinstance(x, (int, float))]
        return round(sum(n) / len(n), 1) if n else None
    return round(u, 1) if isinstance(u, (int, float)) else None


def _giro(g, rif, settori=None):
    """Un giro in forma corta (serve anche al telefono): ts, ms, sp = sporco (il gioco l'ha annullato), ln = lento, c = benzina, u = usura media gomme, s = settori."""
    settori = g.get("settori") or settori       # b01: settori veri del gioco (LMU) al posto delle 3 parti uguali
    r = {"ts": _ts(g), "ms": g["tempo_ms"], "sp": g.get("valido", True) is False, "ln": g["tempo_ms"] > rif * SOGLIA_LENTO}
    if isinstance(g.get("carburante"), (int, float)):
        r["c"] = round(g["carburante"], 1)
    elif isinstance(g.get("energia"), (int, float)):
        r["e"] = round(g["energia"], 1)
    u = _usura(g)
    if u is not None:
        r["u"] = u
    if settori:
        r["s"] = settori
    return r


def riga_sessione(s):
    """Una riga dell'elenco: quando, pista, auto, quanti giri, miglior giro (valido)."""
    rif = _migliore_valido(s)
    cl = next((g.get("classe") for g in reversed(s) if g.get("classe")), None)
    return {"id": _ts(s[0]), "fine": _ts(s[-1]), "auto": s[0]["auto"], "pista": s[0]["pista"],
            "nome_auto": next((str(g["nome_auto"])[:60] for g in reversed(s) if g.get("nome_auto")), ""),
            "gioco": giochi.di(s[-1]), "classe": cl, "giri": len(s), "stint": len(divide_stint(s)),
            "sporchi": sum(1 for g in s if g.get("valido", True) is False),
            "miglior_ms": rif, "miglior_giro": formatta_tempo(rif)}


def dettaglio(s, settori_di=None):
    """Gli stint di una sessione: ogni giro con «sporco», benzina, gomme, settori se ci sono, e il migliore dello stint."""
    rif = _migliore_valido(s)
    stint = []
    for i, st in enumerate(divide_stint(s)):
        giri = [_giro(g, rif, settori_di(g) if settori_di else None) for g in st[:MAX_GIRI]]
        validi = [g for g in giri if not g["sp"]]
        pool = validi or giri
        mig = min(g["ms"] for g in pool)
        tipo = next((g.get("sess") for g in st if g.get("sess") is not None), None)
        stint.append({"n": i + 1, "inizio": giri[0]["ts"] - round(giri[0]["ms"] / 1000.0) if giri[0]["ts"] else 0,
                      "fine": giri[-1]["ts"], "sess": tipo, "giri": giri, "miglior_ms": mig,
                      "miglior_ts": next(g["ts"] for g in pool if g["ms"] == mig), "tutti_sporchi": not validi})
    r = riga_sessione(s)
    r["dettaglio"] = stint
    return r


def sessioni_per_telefono(giri, settori_di=None, quante=MAX_SESSIONI):
    """Le ultime sessioni con tutti i giri, per la pagina telefono (arriva dentro il riassunto del PC)."""
    out = []
    for s in divide_sessioni(giri)[:quante]:
        try:
            out.append(dettaglio(s, settori_di))
        except Exception:
            continue
    return out


def settori_di_tracce(tr):
    """Funzione giro -> [s1, s2, s3] in millisecondi (la pista divisa in 3 parti uguali, come nel confronto), se per quel giro c'e' la traccia.
    I giri sporchi non hanno traccia: restano senza settori."""
    def f(g):
        try:
            for t in reversed(tr.carica(g["auto"], g["pista"]).get("giri") or []):
                if t["tempo_ms"] == g["tempo_ms"] and abs(t.get("ts", 0) - _ts(g)) <= 20:
                    a = t["t"]
                    n = len(a) - 1
                    i, j = round(n / 3), round(2 * n / 3)
                    return [round(a[i] - a[0]), round(a[j] - a[i]), round(a[n] - a[j])]
        except Exception:
            return None
        return None
    return f
