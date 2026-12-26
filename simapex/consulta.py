# -*- coding: utf-8 -*-
"""Pacchetto «da consultare» per il telefono: disegni delle piste, confronti pronti, carriera, setup salvati.
Viene costruito a PC fermo (mai mentre si guida) e mandato al deposito dati; il telefono lo tiene anche senza rete."""
import json
import time

from . import circuito, classi, confronto, curve_ufficiali, giochi, tracce

MAX_PISTE = 5            # per gioco
MAX_BYTE = 900000


def _arrotonda(c):
    """Toglie il superfluo da un confronto per il pacchetto (disegno a parte, valori interi)."""
    out = {k: v for k, v in c.items() if k != "disegno"}
    for lato in ("a", "b"):
        g = dict(out[lato])
        g["f"] = [round(x, 2) for x in g["f"]]
        g["g"] = [round(x, 2) for x in g["g"]]
        out[lato] = g
    out["passo"] = [int(x) for x in out["passo"]]
    return out


def _confronti_pronti(tr, giri, auto, pista, cartella_piste):
    lista = tracce.lista_giri(tr, auto, pista)
    sess = confronto.tracce_sessioni(tr, giri, auto, pista)
    scelte = []
    if lista:
        ultimo = lista[0]["k"]
        rec = next((g["k"] for g in lista if g["record"]), None)
        if rec and rec != ultimo:
            scelte.append(("Ultimo giro contro il tuo migliore", ultimo, rec))
        elif len(lista) > 1:
            scelte.append(("Ultimo giro contro il giro prima", ultimo, lista[1]["k"]))
    if len(sess) >= 2 and sess[0]["k"] != sess[1]["k"]:
        scelte.append(("Questa sessione contro la scorsa", sess[0]["k"], sess[1]["k"]))
    rif = tracce.riferimenti(tr, auto, pista)
    if lista and "@ideale" in rif:
        scelte.append(("Ultimo giro contro il giro ideale", lista[0]["k"], "@ideale"))
    out = []
    for titolo, ka, kb in scelte[:3]:
        c = confronto.confronta(tr, auto, pista, ka, kb, cartella_piste)
        if c:
            c = _arrotonda(c)
            c["titolo"] = titolo
            out.append(c)
    return out


def costruisci(tr, giri, cartella_piste, carriera=None, setup=None, rete=None, versione="", adesso=None,
               carriere=None, ultimo_gioco="", nota_giochi="", profilo=None, allenamento=None):
    """Un pacchetto solo, ma ogni pista, setup e carriera porta il suo gioco: il telefono mostra solo quello scelto."""
    adesso = adesso or time.time()
    piste, viste, per_gioco = [], set(), {}
    for g in reversed(giri):
        k = (g.get("auto"), g.get("pista"))
        if not k[0] or not k[1] or k in viste:
            continue
        gioco = giochi.di(g)
        if per_gioco.get(gioco, 0) >= MAX_PISTE:
            continue
        viste.add(k)
        confronti = _confronti_pronti(tr, giri, k[0], k[1], cartella_piste)
        t = circuito.carica_tracciato(k[1], cartella_piste)
        tempi = [x["tempo_ms"] for x in giri if (x.get("auto"), x.get("pista")) == k and x.get("tempo_ms")]
        if not tempi:
            continue
        con_classe = next((x for x in reversed(giri) if (x.get("auto"), x.get("pista")) == k and x.get("classe")), g)
        piste.append({"auto": k[0], "pista": k[1], "gioco": gioco, "classe": classi.di(con_classe), "giri": len(tempi), "migliore_ms": min(tempi),
                      "ultimo_ms": tempi[-1], "ultimo_ts": g.get("ts") or 0,
                      "disegno": {"x": [round(a) for a in t["x"]], "z": [round(a) for a in t["z"]], "lunghezza_m": t.get("lunghezza_m"), "curve": list(t.get("curve") or []), **curve_ufficiali.per_json(t)} if t else None,
                      "confronti": confronti})
        per_gioco[gioco] = per_gioco.get(gioco, 0) + 1
    d = {"aggiornato": int(adesso), "versione": versione, "piste": piste, "carriera": carriera or {}, "setup": setup or [], "rete": rete or {},
         "carriere": carriere or {}, "ultimo_gioco": ultimo_gioco, "nota_giochi": nota_giochi,
         "profilo": profilo or {}, "allenamento": allenamento or {}}
    testo = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    while len(testo) > MAX_BYTE and d["piste"]:      # troppo grande: si tolgono le piste meno recenti
        d["piste"].pop()
        testo = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    return d


def _soglie(gioco, i):
    """Le soglie per salire dal livello i, in parole (dalla scala del PC)."""
    from . import carriera
    try:
        x = carriera.SCALE[gioco][i]
    except (KeyError, IndexError, TypeError):
        return ""
    num = lambda v: ("%g" % v).replace(".", ",")
    return "Costanza entro %s%%, almeno %d%% dei giri nei limiti, al massimo %s %s a giro." % (num(x["costanza"]), x["validi"], num(x["errori"]),
                                                                                          "errore" if x["errori"] == 1 else "errori")


def riassunto_carriera(adesso_dati):
    """Dalla risposta di /api/adesso solo quello che serve da leggere fuori casa (anche la struttura: auto, piste e soglie di ogni livello)."""
    c = (adesso_dati or {}).get("carriera") or {}
    b = c.get("briefing") or {}
    gioco = b.get("gioco", "")
    return {"gioco": gioco, "livello_n": b.get("livello_n"), "livelli": b.get("livelli"), "livello": b.get("livello", ""),
            "tappa": b.get("nome_tappa", ""), "pista": b.get("pista", ""), "auto": b.get("auto", ""), "giri": b.get("giri"),
            "obiettivo": b.get("obiettivo", ""), "passi": list(b.get("passi") or []), "setup_testo": b.get("setup_testo", ""),
            "coach": b.get("coach", ""), "consiglio": b.get("consiglio") or {}, "punti": c.get("punti", 0), "criteri": c.get("criteri") or {},
            "sessioni": len(c.get("storico") or []), "traguardi": (c.get("traguardi") or [])[-10:],
            "scala": [{"n": x.get("n"), "nome": x.get("nome"), "fatto": x.get("fatto"), "ora": x.get("ora"), "scopo": x.get("scopo"),
                       "auto": x.get("auto", ""), "piste": list(x.get("piste") or []), "soglie": _soglie(gioco, (x.get("n") or 0) - 1)}
                      for x in c.get("scala") or []],
            "storico": [{k: x.get(k) for k in ("quando", "tappa", "setup", "centrato", "punti", "modifica", "verdetto")} for x in (c.get("storico") or [])[:10]],
            "sessioni_passate": list(c.get("sessioni_passate") or [])[:20]}


def carriere_iniziali():
    """Lo stato di partenza delle tre carriere (livello 1, nessuna sessione), calcolato col codice vero su una cartella vuota.
    Il telefono lo porta dentro di sé: la carriera si vede subito, anche prima che il PC mandi qualcosa."""
    import tempfile
    from . import carriera
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for g in carriera.GIOCHI:
            out[g] = riassunto_carriera({"carriera": carriera.stato(t, g, [], adesso=1)})
    return out


SEGNO_BASE = ("/*CAR_BASE*/", "/*/CAR_BASE*/")


def testo_base_telefono():
    return json.dumps(carriere_iniziali(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def aggiorna_base_telefono(pagina):
    """Riscrive dentro la pagina del telefono lo stato di partenza delle carriere (python -m simapex.consulta telefono/index.html)."""
    with open(pagina, encoding="utf-8", newline="") as f:
        html = f.read()
    a, b = html.index(SEGNO_BASE[0]) + len(SEGNO_BASE[0]), html.index(SEGNO_BASE[1])
    nuovo = html[:a] + testo_base_telefono() + html[b:]
    if nuovo != html:
        with open(pagina, "w", encoding="utf-8", newline="") as f:
            f.write(nuovo)
    return nuovo != html


if __name__ == "__main__":
    import sys
    print("aggiornata" if aggiorna_base_telefono(sys.argv[1]) else "già uguale")
