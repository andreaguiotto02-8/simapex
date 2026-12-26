# -*- coding: utf-8 -*-
"""Scheda di un'auto su una pista (q13): i punti deboli, in italiano semplice, ricavati dai giri veri.
Solo conti sui giri già salvati (mai mentre si guida). Niente rete: il testo lo scrive questo script sui dati.
Ogni giro ha: tempo_ms, t (200+1 tempi lungo il giro), v (velocità), f (freno 0-100), g (gas 0-100)."""
import statistics

from . import curve_ufficiali as cu
from . import tracce

N = tracce.N
SEGMENTI = tracce.SEGMENTI
PER = N // SEGMENTI
PULITO = 1.05          # un giro è pulito se entro il 105% del migliore
MINIMO_PULITI = 4      # sotto questo numero non si dice niente di sicuro
SOGLIA_PERDITA_MS = 120
SOGLIA_COSTANZA_MS = 800


def _giri_buoni(giri):
    return [g for g in giri if g.get("tempo_ms") and len(g.get("t") or []) == N + 1 and len(g.get("v") or []) == N
            and len(g.get("f") or []) == N and len(g.get("g") or []) == N]


def _tratto(g, i):
    return g["t"][(i + 1) * PER] - g["t"][i * PER]


def _parte(i):
    p = (i + 0.5) / SEGMENTI
    return ("all'inizio del giro" if p < 0.2 else "nella prima metà del giro" if p < 0.45 else "a metà giro"
            if p < 0.6 else "nella seconda metà del giro" if p < 0.85 else "verso la fine del giro")


def _media(x, i):
    return sum(x[i * PER:(i + 1) * PER]) / float(PER)


def _causa(puliti, mig, i):
    """Perché nel tratto i si perde tempo: guarda freno, gas e velocità del giro tipico contro il migliore."""
    # il giro tipico è la mediana dei puliti, tratto per tratto
    def med(campo):
        return statistics.median(_media(g[campo], i) for g in puliti)
    freno_t, freno_m = med("f"), _media(mig["f"], i)
    gas_t, gas_m = med("g"), _media(mig["g"], i)
    vmin_t = statistics.median(min(g["v"][i * PER:(i + 1) * PER]) for g in puliti)
    vmin_m = min(mig["v"][i * PER:(i + 1) * PER])
    lenta = vmin_m < 120
    if gas_t < gas_m - 12 and vmin_t <= vmin_m + 6:
        return "gas"
    if freno_t > freno_m + 12:
        return "freno"
    if vmin_t < vmin_m - 4:
        return "curva"
    return "lenta" if lenta else "generica"


def _dove_curva(i, curve):
    """Numero (1, 2, 3... dalla partenza, come sulla mappa) della curva dentro il tratto i o appena dopo; None se non c'e'."""
    if not curve:
        return None
    a, b = i / float(SEGMENTI), (i + 1) / float(SEGMENTI)
    for n, c in enumerate(curve, 1):
        if a - 0.02 <= c <= b + 0.02:
            return n
    return None


def _frase_perdita(i, perdita_ms, causa, lenta, primo=True, curve=None):
    n = _dove_curva(i, curve)
    dove = cu.alla(curve, n) if n else _parte(i)
    s = ("Perdi più tempo %s: circa %.1f s a giro rispetto al tuo giro migliore." if primo else
         "Anche %s si perde: circa %.1f s a giro.") % (dove, perdita_ms / 1000.0)
    if causa == "gas":
        s += " Riapri il gas più tardi di quando lo fai nel giro buono%s." % (" (curva lenta: l'auto fa fatica a trovare trazione)" if lenta else "")
    elif causa == "freno":
        s += " Freni più forte o più a lungo che nel giro buono."
    elif causa == "curva":
        s += " Nella curva porti meno velocità che nel giro buono."
    else:
        s += " Riguarda il punto dove freni e quando riapri il gas."
    return s


def _consiglio(causa, lenta):
    if causa == "gas":
        return "Se l'auto pattina in uscita, prova più ala dietro o un differenziale meno chiuso."
    if causa == "freno":
        return "Se le ruote si bloccano, prova a spostare la frenata un po' più verso dietro."
    if causa == "curva":
        return "Prima guida più fluido; se l'auto scivola ancora, prova più ala davanti."
    return ""


def deboli(giri, curve=None):
    """Da 2 a 4 frasi corte, solo se i dati bastano. Lista vuota se i giri puliti sono pochi."""
    buoni = _giri_buoni(giri)
    if len(buoni) < MINIMO_PULITI + 1:
        return []
    mig = min(buoni, key=lambda g: g["tempo_ms"])
    puliti = [g for g in buoni if g["tempo_ms"] <= mig["tempo_ms"] * PULITO and g is not mig]
    if len(puliti) < MINIMO_PULITI:
        return []
    out = []
    perdite = []
    for i in range(SEGMENTI):
        tipico = statistics.median(_tratto(g, i) for g in puliti)
        perdite.append(tipico - _tratto(mig, i))
    ordine = sorted(range(SEGMENTI), key=lambda i: -perdite[i])
    scelti = []
    for i in ordine:
        if perdite[i] < SOGLIA_PERDITA_MS:
            break
        if all(abs(i - j) > 1 for j in scelti):
            scelti.append(i)
        if len(scelti) >= 2:
            break
    prima_causa = None
    for k, i in enumerate(scelti):
        causa = _causa(puliti, mig, i)
        lenta = min(mig["v"][i * PER:(i + 1) * PER]) < 120
        frase = _frase_perdita(i, perdite[i], causa, lenta, k == 0, curve)
        if k and causa == prima_causa:      # stessa causa del primo tratto: non si ripete
            frase = frase.split(". ")[0] + "."
        prima_causa = causa if k == 0 else prima_causa
        out.append(frase)
        if k == 0:
            c = _consiglio(causa, lenta)
            if c:
                out.append(c)
    irr = _curva_irregolare(puliti + [mig], curve)
    if irr:
        out.append(irr)
    tempi = sorted(g["tempo_ms"] for g in puliti + [mig])
    if tempi[-1] - tempi[0] > SOGLIA_COSTANZA_MS:
        out.append("I tuoi giri puliti vanno da %s a %s: %.1f s di differenza. Prova a ripetere gli stessi punti di frenata."
                   % (_fmt(tempi[0]), _fmt(tempi[-1]), (tempi[-1] - tempi[0]) / 1000.0))
    return out[:4]


SOGLIA_IRREGOLARE = 0.10      # differenza (senza il giro piu' lento e il piu' veloce) in rapporto alla velocita' minima


def _curva_irregolare(giri, curve):
    """La curva dove la velocita' minima cambia di piu' da un giro pulito all'altro (frenata e ingresso non sempre uguali).
    Si toglie il giro piu' lento e il piu' veloce (un errore isolato non conta); serve una differenza di almeno il 10% della velocita' minima. Serve la mappa delle curve: senza, niente."""
    if not curve:
        return None
    migliore = None
    for n, c in enumerate(curve, 1):
        i0 = int(c * N)
        vm = sorted(min(g["v"][(i0 + k) % N] for k in range(-3, 4)) for g in giri)
        if len(vm) < 5:
            return None
        vm = vm[1:-1]
        spread = (vm[-1] - vm[0]) / float(max(1.0, sum(vm) / len(vm)))
        if spread >= SOGLIA_IRREGOLARE and (migliore is None or spread > migliore[1]):
            migliore = (n, spread, vm[0], vm[-1])
    if not migliore:
        return None
    return ("%s la velocità più bassa cambia molto da un giro all'altro (da %d a %d km/h): "
            "il punto di frenata e l'ingresso non sono sempre gli stessi. Scegli un punto di riferimento e frena lì ogni giro."
            % (cu.Alla(curve, migliore[0]), round(migliore[2]), round(migliore[3])))


def _fmt(ms):
    m, resto = divmod(int(ms), 60000)
    return "%d:%06.3f" % (m, resto / 1000.0)
