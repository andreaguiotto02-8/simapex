# -*- coding: utf-8 -*-
"""La scuola dei livelli: per ogni livello pochi esercizi misurabili, uno alla volta; l'ultimo è l'esame in gara.

Solo conti sui giri già salvati (analisi.py): niente letture in più dal gioco."""
import time

from . import analisi


def _es(tipo, n, soglia=None):
    return {"tipo": tipo, "n": n, "soglia": soglia}


# l'esame (le gare del livello) si aggiunge da solo in fondo
ESERCIZI = {
    "Le Mans Ultimate": [
        [_es("puliti", 5), _es("frenata", 4, 25), _es("blocchi", 4)],
        [_es("puliti", 8), _es("frenata", 5, 18), _es("gas", 5), _es("passo", 6, 1.0)],
        [_es("puliti", 6), _es("frenata", 5, 15), _es("blocchi", 6), _es("passo", 6, 0.9)],
        [_es("blocchi", 6), _es("gas", 6), _es("passo", 8, 0.8)],
        [_es("puliti", 12), _es("frenata", 8, 10), _es("passo", 12, 0.6)],
    ],
    "ACC": [
        [_es("puliti", 5), _es("frenata", 4, 25), _es("blocchi", 4)],
        [_es("puliti", 8), _es("frenata", 5, 18), _es("gas", 5), _es("passo", 6, 0.9)],
        [_es("puliti", 12), _es("frenata", 8, 12), _es("passo", 12, 0.7)],
        [_es("blocchi", 8), _es("gas", 8), _es("passo", 15, 0.6)],
    ],
    "F1 25": [
        [_es("puliti", 5), _es("puliti", 8)],      # all'inizio solo guida e raccolta dati: niente esercizi di tecnica
        [_es("puliti", 8), _es("gas", 6), _es("frenata", 5, 15), _es("passo", 8, 0.8)],
        [_es("puliti", 12), _es("gas", 8), _es("passo", 12, 0.6)],
    ],
}


def _testi(e):
    """(titolo, cosa fare in pista, come lo misuro, cosa tenere in testa)."""
    n, s = e["n"], e["soglia"]
    if e["tipo"] == "puliti":
        return ("%d giri puliti di fila" % n, "Fai %d giri di fila restando dentro la pista. Il tempo non conta." % n,
                "Un giro fuori dai limiti e i giri puliti ripartono da zero.", "Guarda lontano e lascia sempre un po' di margine in uscita.")
    if e["tipo"] == "frenata":
        return ("Frena sempre nello stesso punto", "Scegli un cartello o un segno prima di ogni curva e frena lì per %d giri di fila." % n,
                "Il punto di frenata può cambiare al massimo di %d metri avanti o indietro." % s,
                "Prima la precisione, poi la velocità: frena sullo stesso cartello.")
    if e["tipo"] == "blocchi":
        return ("%d giri senza ruote bloccate" % n, "Fai %d giri di fila senza bloccare nessuna ruota in frenata." % n,
                "Leggo le ruote a ogni frenata.", "Frena forte subito, poi alleggerisci il pedale mentre giri.")
    if e["tipo"] == "gas":
        return ("%d giri senza far pattinare" % n, "Fai %d giri di fila senza far scivolare le ruote dietro in uscita." % n,
                "Leggo le ruote a ogni uscita di curva.", "Apri il gas piano: tutto gas solo con il volante quasi dritto.")
    return ("%d giri con lo stesso passo" % n, "Fai %d giri puliti di fila con tempi quasi uguali." % n,
            "I tempi possono cambiare in media al massimo del %.1f%% (circa %.1f secondi su un giro di 1:40)." % (s, s),
            "Guida al 95%: la costanza vale più del giro secco.")


def _frenata_uguale(giri, metri):
    """Vero se in almeno 7 staccate su 10 il punto di frenata resta entro ± metri."""
    if any(not g.get("lung") or not g.get("frenate") for g in giri):
        return False
    base, lung = giri[0], giri[0]["lung"]
    viste = buone = 0
    for f in base["frenate"]:
        punti = [f["pos"]]
        for g in giri[1:]:
            a = analisi.stessa(f, g, lung)
            if a is not None:
                punti.append(a["pos"])
        if len(punti) < len(giri):
            continue
        viste += 1
        buone += (max(punti) - min(punti)) * lung <= 2 * metri
    return viste >= 3 and buone >= 0.7 * viste


def _va_bene(e, giri):
    t = e["tipo"]
    if any(not g.get("valido", True) for g in giri):
        return False
    if t == "puliti":
        return True
    if t == "frenata":
        return _frenata_uguale(giri, e["soglia"])
    if t in ("blocchi", "gas"):
        if any(not g.get("frenate") for g in giri):
            return False
        return not any((f.get("blocco") is not None) if t == "blocchi" else f.get("pattina") for g in giri for f in g["frenate"])
    v = [g["tempo_ms"] for g in giri]
    med = sorted(v)[len(v) // 2]
    return max(v) <= min(v) * 1.07 and sum(abs(x - med) for x in v) / float(len(v)) / med * 100 <= e["soglia"]


def conta(e, blocco):
    """Quanti giri buoni di fila ci sono alla fine di ogni giro di un blocco: [1, 2, 0, 1...]."""
    finestra, out = [], []
    for g in blocco:
        finestra.append(g)
        while finestra and not _va_bene(e, finestra):
            finestra.pop(0)
        out.append(len(finestra))
    return out


def stato_di(g):
    """Il registro degli esercizi del livello attuale (si azzera cambiando livello)."""
    s = g.get("scuola")
    if not s or s.get("liv") != g["livello"]:
        s = g["scuola"] = {"liv": g["livello"], "da": g.get("dal", 0), "fatti": {}, "migliori": {}}
    return s


def aggiorna(g, gioco, blocchi, adesso):
    """Segna gli esercizi superati con i giri nuovi, uno alla volta e in ordine. blocchi: giri divisi per sessione."""
    s = stato_di(g)
    lista = ESERCIZI[gioco][g["livello"]]
    superati = []
    i = 0
    while i < len(lista):
        if str(i) in s["fatti"]:
            i += 1
            continue
        e, fine = lista[i], None
        for blocco in blocchi:
            nuovi = [x for x in blocco if x.get("ts", 0) > s["da"]]
            if not nuovi:
                continue
            c = conta(e, nuovi)
            s["migliori"][str(i)] = max(s["migliori"].get(str(i), 0), min(max(c), e["n"]))
            fine = next((nuovi[k]["ts"] for k, n in enumerate(c) if n >= e["n"]), None)
            if fine:
                break
        if not fine:
            break
        s["fatti"][str(i)] = time.strftime("%d/%m", time.localtime(adesso))
        s["da"] = fine          # l'esercizio dopo si fa con giri nuovi
        superati.append(_testi(e)[0])
        i += 1
    return superati


def vista(g, gioco, esame):
    """Gli esercizi del livello da mostrare. esame: criteri_livello della carriera (gare buone su quante servono)."""
    s = stato_di(g)
    lista, trovato = [], False
    for i, e in enumerate(ESERCIZI[gioco][g["livello"]]):
        titolo, fare, misura, testa = _testi(e)
        fatto = str(i) in s["fatti"]
        stato = "fatto" if fatto else "dopo" if trovato else "ora"
        trovato = trovato or not fatto
        lista.append({"n": i + 1, "titolo": titolo, "fare": fare, "misura": misura, "testa": testa, "stato": stato,
                      "sessione": "Prove libere", "fatti": e["n"] if fatto else s["migliori"].get(str(i), 0), "servono": e["n"], "quando": s["fatti"].get(str(i), "")})
    lista.append({"n": len(lista) + 1, "titolo": "Esame: 2 gare buone", "fare": "Fai una gara contro il computer, pulita e regolare. Meglio finire che rischiare.",
                  "misura": esame["testo"], "testa": "Primi due giri prudenti, poi il tuo ritmo.", "stato": "dopo" if trovato else "ora",
                  "sessione": "Gara", "fatti": min(esame["buone"], esame["servono"]), "servono": esame["servono"], "quando": ""})
    ora = next(x for x in lista if x["stato"] == "ora")
    return {"lista": lista, "ora": ora, "totale": len(lista), "superati": len(s["fatti"]),
            "supera": "Fai gli esercizi in ordine. Sali di livello quando superi l'esame (l'ultimo)."}


def frase_radio(g, gioco, blocco):
    """Cosa dice l'ingegnere dopo l'ultimo giro sull'esercizio in corso. None se non c'è niente da dire."""
    s = stato_di(g)
    lista = ESERCIZI[gioco][g["livello"]]
    i = next((i for i in range(len(lista)) if str(i) not in s["fatti"]), None)
    if i is None or not blocco:
        return None
    e = lista[i]
    nuovi = [x for x in blocco if x.get("ts", 0) > s["da"]]
    if not nuovi:
        return None
    c = conta(e, nuovi)
    if c[-1] > 0:
        return "Esercizio: %d su %d." % (c[-1], e["n"])
    if not nuovi[-1].get("valido", True):
        return "Fuori dai limiti: i giri puliti ripartono da zero."
    return {"frenata": "Frenata diversa dai giri prima: scegli un cartello e usa quello.", "blocchi": "Ruota bloccata: i giri puliti ripartono da zero.",
            "gas": "Ruote dietro pattinate: i giri puliti ripartono da zero.", "passo": "Tempo lontano dagli altri: i giri puliti ripartono da zero."}.get(e["tipo"])
