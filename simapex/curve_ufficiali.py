# -*- coding: utf-8 -*-
"""g01c: i numeri UFFICIALI delle curve (quelli del circuito) al posto dei «punti piu' lenti dalla partenza» di Simapex.

Regole (Otto 26/12): MAI inventare. Una pista ha i numeri ufficiali solo se
  1) una fonte pubblica affidabile da' numero e nome di ogni curva (scritta qui sotto, con indirizzo);
  2) il numero delle curve della traccia torna con quello ufficiale (controllato con la forma del disegno: x, z, ordine del giro);
  3) a runtime le curve trovate da Simapex sono tante quante le voci qui sotto (se no, numeri di Simapex e «non ufficiali»).
Simapex trova solo le curve LENTE (una chicane conta una volta, le curve veloci no): ogni punto trovato prende quindi il
numero (o i numeri, per una chicane) e il nome della curva ufficiale in cui cade.
"""

# nome_file della pista -> dati. «voci» = una per ogni punto lento trovato da circuito.trova_curve, nell'ordine del giro.
UFFICIALI = {
    "lmu_autodromo_nazionale_monza": {
        "pista": "Monza",
        "totale": 11,
        "fonte": "Formula1.com, «How every corner at Monza got its name» "
                 "https://www.formula1.com/en/latest/article/explained-how-every-corner-at-monza-got-its-name.53lIthEwI2Ko9BC8YRnuZK "
                 "(11 curve: 1-2 Prima Variante, 3 Biassono, 4-5 Seconda Variante, 6-7 Lesmo, 8-10 Variante Ascari, 11 Curva Alboreto); "
                 "11 curve anche su Wikipedia EN, Monza Circuit.",
        "abbinamento": "il disegno ha 11 curve (segni di sterzata alternati: 2+1+2+2+3+1) e i 6 punti lenti cadono nei gruppi 1-2, 4-5, 6, 7, 8-10, 11; "
                       "Biassono (3) e' veloce e non e' un punto lento.",
        "voci": [("1-2", "Prima Variante"), ("4-5", "Seconda Variante"), ("6", "Lesmo 1"), ("7", "Lesmo 2"),
                 ("8-10", "Variante Ascari"), ("11", "Curva Alboreto")],
    },
}

# Piste senza abbinamento: motivo (per PROSSIMO-AGGIORNAMENTO.md e per chi legge). Restano con i numeri di Simapex.
NON_UFFICIALI = {
    "imola": "fonte non chiara: nessuna fonte ammessa da' numero e nome di tutte le 19 curve (le guide trovate discordano)",
    "lmu_autodromo_enzo_e_dino_ferrari": "fonte non chiara (come Imola ACC)",
    "lmu_algarve_international_circuit": "fonte non chiara: confermati solo 15 curve in totale, curva 1 e curva 15 (Galp)",
    "lmu_circuit_de_spa_francorchamps": "fonte chiara (Formula1.com, 19 curve) ma il disegno non torna: 14-15 curve trovate contro 19",
    "spa": "fonte chiara (Formula1.com, 19 curve) ma il disegno non torna: 14-15 curve trovate contro 19",
    "lmu_fuji_speedway": "fonte non chiara: la tabella 1-16 e' solo su Wikipedia JA, senza nome per 7 curve, letta di seconda mano",
    "misano": "fonte non chiara: nessuna fonte ammessa con la lista delle 16 curve",
    "laguna_seca": "fonte non chiara: sul sito ufficiale solo curva 2 (Andretti), 8-8A (Cavatappi), 9 (Rainey); manca il resto",
    "catalunya": "fonte non chiara: i nomi vengono solo da un riassunto di Wikipedia, senza numeri per tutte le curve",
    "baku": "fonte non chiara (20 curve ma nessuna lista) e nessun disegno nei dati",
}


class Curve(list):
    """Le posizioni delle curve (0..1) come prima, piu' i numeri ufficiali se la pista li ha. Si usa come una lista qualsiasi."""
    ufficiali = None      # [(numero, nome)] una per curva, oppure None
    totale = None         # g01d: quante curve ha il circuito (anche quelle veloci che Simapex non conta), solo se ufficiali

    def __init__(self, posizioni=(), ufficiali=None, totale=None):
        list.__init__(self, posizioni)
        self.ufficiali = list(ufficiali) if ufficiali else None
        self.totale = totale if ufficiali else None


def abbina(nome_file_pista, posizioni):
    """Curve(posizioni) con i numeri ufficiali se la pista e' abbinata e il conto torna, altrimenti Curve senza."""
    d = UFFICIALI.get(nome_file_pista)
    if d and len(posizioni) == len(d["voci"]):
        return Curve(posizioni, d["voci"], d.get("totale"))
    return Curve(posizioni)


def e_ufficiale(curve):
    return bool(getattr(curve, "ufficiali", None))


def num(curve, n):
    """«6 Lesmo 1», «1-2 Prima Variante» oppure solo «3» (n = indice da 1 della curva trovata da Simapex)."""
    u = getattr(curve, "ufficiali", None)
    try:
        if u and 1 <= n <= len(u):
            numero, nome = u[n - 1]
            return "%s %s" % (numero, nome) if nome else numero
    except TypeError:
        pass
    return str(n)


def numero(curve, n):
    """Solo il numero (sulla mappa): «6», «1-2»."""
    u = getattr(curve, "ufficiali", None)
    try:
        if u and 1 <= n <= len(u):
            return u[n - 1][0]
    except TypeError:
        pass
    return str(n)


def _plurale(curve, n):
    return "-" in numero(curve, n)


def cv(curve, n):
    """«curva 6 Lesmo 1», «curve 1-2 Prima Variante», «curva 3»."""
    return ("curve " if _plurale(curve, n) else "curva ") + num(curve, n)


def Cv(curve, n):
    s = cv(curve, n)
    return s[0].upper() + s[1:]


def alla(curve, n):
    """«alla curva 6 Lesmo 1», «alle curve 1-2 Prima Variante»."""
    return ("alle " if _plurale(curve, n) else "alla ") + cv(curve, n)


def della(curve, n):
    return ("delle " if _plurale(curve, n) else "della ") + cv(curve, n)


def etichette(curve):
    """Per la mappa e le schermate: [{"n": indice da 1, "num": «6», "nome": «Lesmo 1»}] (num = indice se non ufficiale)."""
    out = []
    u = getattr(curve, "ufficiali", None)
    for j in range(len(curve or [])):
        if u and j < len(u):
            out.append({"n": j + 1, "num": u[j][0], "nome": u[j][1] or ""})
        else:
            out.append({"n": j + 1, "num": str(j + 1), "nome": ""})
    return out


def avviso(curve):
    """La frase sui numeri, per la guida e la mappa."""
    if e_ufficiale(curve):
        return "Le curve hanno i numeri ufficiali del circuito."
    return "Numeri non ufficiali: sono i punti più lenti del giro, contati dalla partenza."


def mappa_piccola(t, punti=100):
    """La pista in piccolo per la mappa con i numeri (Prima, Guida): {x, z, curve, et, ufficiale, avviso} o None. t = carica_tracciato()."""
    try:
        x, z = t["x"], t["z"]
        n = len(x)
        if n < 10 or n != len(z):
            return None
        passo = max(1, n // punti)
        idx = list(range(0, n, passo))
        curve = t.get("curve") or []
        return {"x": [round(x[i]) for i in idx], "z": [round(z[i]) for i in idx], "curve": [round(c, 4) for c in curve],
                "et": etichette(curve), "ufficiale": e_ufficiale(curve), "avviso": avviso(curve)}
    except Exception:
        return None


def per_json(t):
    """I campi da aggiungere a un disegno mandato alle schermate: i numeri da scrivere sulla mappa."""
    curve = (t or {}).get("curve") or []
    return {"curve_et": etichette(curve), "curve_ufficiali": e_ufficiale(curve)}


def Alla(curve, n):
    s = alla(curve, n)
    return s[0].upper() + s[1:]
