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


# ===== Obiettivi a gradini (correzione 0.82.0, 14/12/2026) =====
# Mai «zero errori»: si parte da ciò che Otto fa davvero (3 giri su 5 con qualche pattinamento) e si sale di un gradino
# solo dopo 2 riusciti; dopo 3 tentativi falliti (3 sessioni) si scende di un gradino. L'esercizio è «fatto» al gradino GR_FATTO.
GR_INIZIO, GR_FATTO, GR_MAX = 2, 3, 5
RIUSCITI_PER_SALIRE, FALLITI_PER_SCENDERE = 2, 3
MINUTI_SESSIONE = 10
# (giri buoni, su quanti giri, errori ammessi per giro): il pattinamento breve non conta già nella misura (servono 3 campioni)
GR_PER_GIRO = [(2, 5, 3), (3, 5, 3), (3, 5, 2), (3, 5, 1), (4, 5, 1), (5, 6, 1)]
GR_PULITI = [(3, 5), (4, 5), (4, 5), (4, 5), (5, 5), (5, 5)]      # giri nei limiti su N: dal gradino 4 tutti
FATTORE_FRENATA = [2.4, 2.0, 1.6, 1.3, 1.0, 0.85]
FATTORE_PASSO = [2.0, 1.7, 1.4, 1.15, 1.0, 0.9]
PER_GIRO = ("gas", "blocchi", "puliti")


def giri_per_sessione(giro_ms):
    """Quanti giri stanno in una sessione di %d minuti (da 3 a 6)."""
    return max(3, min(6, int(MINUTI_SESSIONE * 60000 // (giro_ms or 110000))))


def _gr(gr):
    return max(0, min(GR_MAX, GR_INIZIO if gr is None else int(gr)))


def _km(e, gr, giro_ms=None):
    """(giri buoni che servono, finestra di giri) per questo esercizio a questo gradino."""
    gr, cap = _gr(gr), giri_per_sessione(giro_ms)
    if e["tipo"] in ("gas", "blocchi"):
        k, m, _ = GR_PER_GIRO[gr]
    elif e["tipo"] == "puliti":
        k, m = GR_PULITI[gr]
        if e["n"] < m:
            m = e["n"]
            k = min(k, m)
    else:
        m = k = e["n"]
    m = max(3, min(m, cap))
    return min(k, m) if e["tipo"] in PER_GIRO else m, m


def _soglia(e, gr):
    if e["tipo"] == "frenata":
        return e["soglia"] * FATTORE_FRENATA[_gr(gr)]
    if e["tipo"] == "passo":
        return e["soglia"] * FATTORE_PASSO[_gr(gr)]
    return e.get("soglia")


def _testi(e, gr=None, giro_ms=None):
    """(titolo, cosa fare in pista, come lo misuro, cosa tenere in testa)."""
    k, m = _km(e, gr, giro_ms)
    s = _soglia(e, gr)
    if e["tipo"] == "puliti":
        return ("%d giri su %d dentro i limiti" % (k, m), "Fai %d giri restando dentro la pista: ne servono %d buoni. Il tempo non conta." % (m, k),
                "Un giro fuori dai limiti non conta, ma gli altri sì.", "Guarda lontano e lascia sempre un po' di margine in uscita.")
    if e["tipo"] == "frenata":
        return ("Frena sempre nello stesso punto", "Scegli un cartello o un segno prima di ogni curva e frena lì per %d giri di fila." % m,
                "Il punto di frenata può cambiare al massimo di %d metri avanti o indietro." % round(s),
                "Prima la precisione, poi la velocità: frena sullo stesso cartello.")
    if e["tipo"] == "blocchi":
        tol = GR_PER_GIRO[_gr(gr)][2]
        return ("%d giri su %d senza troppi bloccaggi" % (k, m), "Fai %d giri: ne servono %d con al massimo %d %s in frenata. Un bloccaggio breve non conta." % (m, k, tol, "ruota bloccata" if tol == 1 else "ruote bloccate"),
                "Leggo le ruote a ogni frenata.", "Frena forte subito, poi alleggerisci il pedale mentre giri.")
    if e["tipo"] == "gas":
        tol = GR_PER_GIRO[_gr(gr)][2]
        return ("%d giri su %d con poco pattinamento" % (k, m), "Fai %d giri: ne servono %d con al massimo %d %s in uscita. Un pattinamento breve non conta." % (m, k, tol, "uscita che pattina" if tol == 1 else "uscite che pattinano"),
                "Leggo le ruote a ogni uscita di curva.", "Apri il gas piano: tutto gas solo con il volante quasi dritto.")
    return ("%d giri con lo stesso passo" % m, "Fai %d giri puliti di fila con tempi quasi uguali." % m,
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


def _buono(e, g, gr):
    """Un giro conta per gli esercizi «per giro»: nei limiti e con pochi pattinamenti o bloccaggi (mai zero richiesto)."""
    if not g.get("valido", True):
        return False
    if e["tipo"] == "puliti":
        return True
    if not g.get("frenate"):
        return False
    tol = GR_PER_GIRO[_gr(gr)][2]
    if e["tipo"] == "blocchi":
        return sum(1 for f in g["frenate"] if f.get("blocco") is not None) <= tol
    return sum(1 for f in g["frenate"] if f.get("pattina")) <= tol


def _va_bene(e, giri, gr=None):
    """Esercizi sulla finestra intera (frenata e passo)."""
    if any(not g.get("valido", True) for g in giri):
        return False
    if e["tipo"] == "frenata":
        return _frenata_uguale(giri, _soglia(e, gr))
    v = [g["tempo_ms"] for g in giri]
    med = sorted(v)[len(v) // 2]
    return max(v) <= min(v) * 1.07 and sum(abs(x - med) for x in v) / float(len(v)) / med * 100 <= _soglia(e, gr)


def conta(e, blocco, gr=None, giro_ms=None):
    """Per ogni giro di un blocco: quanti giri buoni ci sono nella finestra (esercizi per giro, ne servono k)
    o quanti giri di fila vanno bene (frenata e passo, ne servono tutti)."""
    k, m = _km(e, gr, giro_ms)
    if e["tipo"] in PER_GIRO:
        buoni = [1 if _buono(e, g, gr) else 0 for g in blocco]
        return [sum(buoni[max(0, i - m + 1):i + 1]) for i in range(len(buoni))]
    finestra, out = [], []
    for g in blocco:
        finestra.append(g)
        while finestra and not _va_bene(e, finestra, gr):
            finestra.pop(0)
        out.append(len(finestra))
    return out


def _tempo_tipico(blocchi):
    v = sorted(x["tempo_ms"] for b in blocchi for x in b if x.get("tempo_ms"))
    return v[len(v) // 2] if v else None


def stato_di(g):
    """Il registro degli esercizi del livello attuale (si azzera cambiando livello)."""
    s = g.get("scuola")
    if not s or s.get("liv") != g["livello"]:
        s = g["scuola"] = {"liv": g["livello"], "da": g.get("dal", 0), "fatti": {}, "migliori": {}}
    for k in ("gr", "ok", "ko"):
        s.setdefault(k, {})
    return s


def aggiorna(g, gioco, blocchi, adesso, chiusa=False):
    """Segna gli esercizi superati con i giri nuovi, uno alla volta e in ordine. blocchi: giri divisi per sessione.
    chiusa=True solo a fine sessione: allora un tentativo senza riuscita conta come fallito (3 falliti: gradino più facile)."""
    s = stato_di(g)
    lista = ESERCIZI[gioco][g["livello"]]
    tip = _tempo_tipico(blocchi)
    if tip:
        s["giro_ms"] = tip
    ms = s.get("giro_ms")
    superati = []
    i = 0
    while i < len(lista):
        ki = str(i)
        if ki in s["fatti"]:
            i += 1
            continue
        e, fine = lista[i], None
        gr = _gr(s["gr"].get(ki))
        k, m = _km(e, gr, ms)
        ultimo = None
        for blocco in blocchi:
            nuovi = [x for x in blocco if x.get("ts", 0) > s["da"]]
            if not nuovi:
                continue
            c = conta(e, nuovi, gr, ms)
            s["migliori"][ki] = max(s["migliori"].get(ki, 0), min(max(c), k))
            fine = next((nuovi[n]["ts"] for n, v in enumerate(c) if v >= k), None)
            ultimo = nuovi[-1]["ts"]
            if fine:
                break
            if chiusa and len(nuovi) >= m:          # una sessione intera senza riuscire: tentativo fallito
                s["ko"][ki] = s["ko"].get(ki, 0) + 1
                s["da"] = ultimo
                if s["ko"][ki] >= FALLITI_PER_SCENDERE and gr > 0:
                    gr -= 1
                    s["gr"][ki] = gr
                    s["ko"][ki] = s["ok"][ki] = 0
                    s["migliori"][ki] = 0
                    s["nota"] = "Più facile: %s." % _testi(e, gr, ms)[0]
                    break
                elif s["ko"][ki] >= FALLITI_PER_SCENDERE:
                    s["ko"][ki] = 0
        if not fine:
            break
        s["da"] = fine          # l'esercizio dopo (o il tentativo dopo) si fa con giri nuovi
        s["ko"][ki] = 0
        s["ok"][ki] = s["ok"].get(ki, 0) + 1
        s["migliori"][ki] = 0
        if gr >= GR_FATTO or e["tipo"] == "puliti":      # i giri puliti sono già tolleranti: basta una volta
            s["fatti"][ki] = time.strftime("%d/%m", time.localtime(adesso))
            s["nota"] = ""
            superati.append(_testi(e, gr, ms)[0])
            i += 1
        elif s["ok"][ki] >= RIUSCITI_PER_SALIRE:
            s["gr"][ki] = gr + 1
            s["ok"][ki] = 0
            s["nota"] = "Più difficile: %s." % _testi(e, gr + 1, ms)[0]
            break
        else:
            s["nota"] = "Riuscito! Ancora una volta uguale, poi si sale."
            break
    return superati


def vista(g, gioco, esame):
    """Gli esercizi del livello da mostrare. esame: criteri_livello della carriera (gare buone su quante servono)."""
    s = stato_di(g)
    ms = s.get("giro_ms")
    lista, trovato = [], False
    for i, e in enumerate(ESERCIZI[gioco][g["livello"]]):
        gr = _gr(s["gr"].get(str(i)))
        titolo, fare, misura, testa = _testi(e, gr, ms)
        k, m = _km(e, gr, ms)
        fatto = str(i) in s["fatti"]
        stato = "fatto" if fatto else "dopo" if trovato else "ora"
        trovato = trovato or not fatto
        passo = "Più facile" if gr < GR_INIZIO else "Gradino %d di %d" % (gr - GR_INIZIO + 1, GR_FATTO - GR_INIZIO + 1)
        lista.append({"n": i + 1, "titolo": titolo, "fare": fare, "misura": misura, "testa": testa, "stato": stato, "gradino": passo,
                      "sessione": "Prove libere", "fatti": k if fatto else s["migliori"].get(str(i), 0), "servono": k, "quando": s["fatti"].get(str(i), "")})
    lista.append({"n": len(lista) + 1, "titolo": "Esame: 2 gare buone", "fare": "Fai una gara contro il computer, pulita e regolare. Meglio finire che rischiare.",
                  "misura": esame["testo"], "testa": "Primi due giri prudenti, poi il tuo ritmo.", "stato": "dopo" if trovato else "ora",
                  "sessione": "Gara", "fatti": min(esame["buone"], esame["servono"]), "servono": esame["servono"], "quando": ""})
    ora = next(x for x in lista if x["stato"] == "ora")
    return {"lista": lista, "ora": ora, "totale": len(lista), "superati": len(s["fatti"]), "nota": s.get("nota", ""),
            "supera": "Fai gli esercizi in ordine. Se non riesci, diventano più facili da soli; se riesci due volte, più difficili. Sali di livello quando superi l'esame (l'ultimo)."}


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
    gr = _gr(s["gr"].get(str(i)))
    k, m = _km(e, gr, s.get("giro_ms"))
    c = conta(e, nuovi, gr, s.get("giro_ms"))
    if e["tipo"] in PER_GIRO:
        if not nuovi[-1].get("valido", True):
            return "Fuori dai limiti: quel giro non conta, vai avanti. %d su %d." % (c[-1], k)
        return "Esercizio: %d su %d." % (c[-1], k) if c[-1] else None
    if c[-1] > 0:
        return "Esercizio: %d su %d." % (c[-1], m)
    if not nuovi[-1].get("valido", True):
        return "Fuori dai limiti: riparti a contare da qui."
    return {"frenata": "Frenata diversa dai giri prima: scegli un cartello e usa quello.",
            "passo": "Tempo lontano dagli altri: riparti a contare da qui."}.get(e["tipo"])
