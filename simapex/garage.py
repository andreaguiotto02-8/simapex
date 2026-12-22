"""v01 «Garage»: campo visivo (FOV) per ogni gioco e guida a passi per il volante Logitech G29.

Il calcolo del FOV c'è anche in JavaScript (simapex/web/garage.js e telefono/index.html): stessa formula, controllata da tests/test_v01_garage.py.
"""
import math

FORMATI = {"16:9": (16, 9), "16:10": (16, 10), "21:9": (21, 9), "32:9": (32, 9), "4:3": (4, 3)}

# F1 25: la scala del gioco NON è in gradi, è un cursore da -20 a +20 (Impostazioni > Telecamera > Cockpit > Campo visivo).
# EA non ha pubblicato la conversione: la comunità ha misurato 0 = 77° orizzontali e 2° per ogni passo (-20 = 37°, +20 = 117°).
# Fonte (non verificata di persona, la pagina non si è lasciata leggere dal PC): https://west-games.com/?p=29252
# Un altro sito (https://simracingcockpit.gg/fov-calculator/) dice che F1 24/25 usano il FOV verticale raddoppiato: i due non concordano,
# quindi il numero è un PUNTO DI PARTENZA da provare nel gioco, e l'app lo scrive.
F1_ZERO_GRADI = 77.0
F1_GRADI_PER_PASSO = 2.0
F1_MIN, F1_MAX = -20, 20
LMU_MIN, LMU_MAX = 10, 100          # cursore «Vertical FOV» di LMU, in gradi (guida Coach Dave, racecontrol.gg)
ACC_MIN, ACC_MAX = 10, 120          # ACC: FOV verticale in gradi


def schermo(diagonale_pollici, formato="16:9"):
    """Larghezza e altezza dello schermo in cm dalla diagonale in pollici e dal formato."""
    a, b = FORMATI.get(formato, FORMATI["16:9"])
    diag = float(diagonale_pollici) * 2.54
    k = diag / math.hypot(a, b)
    return a * k, b * k


def _angolo(lato, distanza):
    return math.degrees(2 * math.atan(lato / (2.0 * distanza)))


def calcola(diagonale_pollici, formato, distanza_cm, schermi=1):
    """Campo visivo per ogni gioco.

    Geometria: l'occhio è davanti al centro dello schermo a distanza d. Un lato L si vede sotto l'angolo 2·atan(L / 2d).
    Verticale = con l'altezza, orizzontale = con la larghezza. Con 3 schermi (laterali girati verso l'occhio, a guanto)
    l'orizzontale totale è 3 volte quella del singolo schermo; il verticale resta quello del centrale.
    Ritorna None se i numeri non hanno senso."""
    try:
        diag, dist, n = float(diagonale_pollici), float(distanza_cm), int(schermi)
    except (TypeError, ValueError):
        return None
    if not (10 <= diag <= 100) or not (20 <= dist <= 300) or n not in (1, 2, 3) or formato not in FORMATI:
        return None
    w, h = schermo(diag, formato)
    vert = _angolo(h, dist)
    oriz1 = _angolo(w, dist)
    oriz = oriz1 * n
    f1_passi = (oriz - F1_ZERO_GRADI) / F1_GRADI_PER_PASSO
    f1 = int(round(max(F1_MIN, min(F1_MAX, f1_passi))))
    note_f1 = ["La scala di F1 25 non è in gradi: il numero è una stima della comunità, non di EA. Provalo e correggilo a occhio."]
    if f1_passi < F1_MIN or f1_passi > F1_MAX:
        note_f1.append("Il tuo valore sarebbe fuori scala: ho messo il limite del cursore.")
    note_v = []
    if n > 1:
        note_v.append("Con %d schermi il gioco usa il verticale di UNO schermo; gli angoli dei laterali si impostano nel gioco." % n)
    return {
        "schermo_cm": [round(w, 1), round(h, 1)], "verticale": round(vert, 1), "orizzontale_uno": round(oriz1, 1), "orizzontale": round(oriz, 1),
        "giochi": {
            "LMU": {"valore": int(round(max(LMU_MIN, min(LMU_MAX, vert)))), "unita": "gradi verticali", "dove": "Impostazioni > Grafica > Vertical FOV",
                    "note": note_v},
            "ACC": {"valore": int(round(max(ACC_MIN, min(ACC_MAX, vert)))), "unita": "gradi verticali", "dove": "Opzioni > Video > Campo visivo",
                    "note": note_v},
            "F1": {"valore": f1, "unita": "scala del gioco (da -20 a +20)", "dove": "Impostazioni > Telecamera > Cockpit > Campo visivo",
                   "note": note_f1},
        },
        "formula": "angolo = 2 · arctan(lato / (2 · distanza)): con l'altezza dello schermo è il verticale, con la larghezza l'orizzontale (×3 con tre schermi).",
    }


# ------------------------------------------------------------------ guida G29 a passi

PASSI_G29 = [
    {"id": "gradi", "titolo": "Gradi di sterzo",
     "testo": "Nel software Logitech (G HUB) metti «Operating range» a 900°. Poi nel gioco la rotazione si sceglie per ogni auto: "
              "il gioco la limita ai gradi veri di quell'auto. Se nel gioco c'è «Automatico» o «come l'auto», lascialo così.",
     "dove": "G HUB > Volante > Sensibilità > Campo di rotazione = 900°. Gioco: Controlli > Volante > Rotazione dell'auto.",
     "prova": "Gira il volante tutto a sinistra: nel gioco anche lo sterzo virtuale deve arrivare a fine corsa insieme al tuo."},
    {"id": "freno", "titolo": "Pedale del freno",
     "testo": "Nel software Logitech lascia la linearità al centro, la zona morta a zero (o al minimo) e la forza al 100%. "
              "Così premendo a fondo il gioco legge il 100% pieno.",
     "dove": "G HUB > Pedali > Freno: linearità, zona morta, forza.",
     "prova": "Premi a fondo il freno con la forza che userai in pista: sotto vedi il valore letto dal gioco. Deve arrivare al 100%.",
     "telemetria": "freno"},
    {"id": "forza", "titolo": "Forza del volante",
     "testo": "La forza non deve saturare: se in curva senti sempre la stessa forza massima, non senti più le differenze. "
              "Parti da forza al 70-80% nel gioco e guida un giro. Se nelle curve veloci il volante sembra bloccarsi al massimo, scendi di 10 punti. "
              "Se non senti le buche del cordolo, sali di 5.",
     "dove": "G HUB: Forza complessiva 100%, Centraggio spenti. Nel gioco regola la forza (Force feedback).",
     "prova": "Il gioco non ci dà il dato di quanto lavora il motore del volante: la prova è a sensazione, un giro e poi si decide."},
]


def guida_g29():
    return [dict(p) for p in PASSI_G29]


def freno_verdetto(massimo, riposo=0.0):
    """Verdetto sul pedale del freno dai valori letti (0-1): `massimo` premendo a fondo, `riposo` con il piede sollevato."""
    try:
        m, r = float(massimo), float(riposo)
    except (TypeError, ValueError):
        return {"ok": False, "testo": "Non ho ancora letto il freno."}
    if m <= 0.02:
        return {"ok": False, "testo": "Il freno non si muove: prova a premerlo, e controlla che il gioco sia aperto con il volante collegato."}
    if r > 0.03:
        return {"ok": False, "testo": "A piede sollevato il freno legge già %d%%: riduci la zona morta in basso o ricalibra." % round(r * 100)}
    if m < 0.98:
        return {"ok": False, "testo": "Premendo a fondo il gioco legge solo il %d%%: nel software Logitech porta la forza del freno a 100%% "
                                      "e metti la zona morta in alto a zero, poi riprova." % round(m * 100)}
    return {"ok": True, "testo": "Il 100% del freno viene letto bene."}
