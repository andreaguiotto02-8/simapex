# -*- coding: utf-8 -*-
"""g03 (26/12/2026): rendere UTILI gli appunti detti a voce.
Una nota vale per QUELLA curva in QUEL giro, col tempo di quel giro e il tipo (giri veloci o passo gara): non e' una regola generale.
Qualifica e passo gara restano separati ovunque: i giri «prima» e «dopo» si prendono solo dallo stesso blocco (blocchi.py) della stessa sessione.

 - `vista_dopo`: a fine sessione «I tuoi appunti» divisi per blocco e curva, ognuno con i numeri di quel punto: il tempo del tratto intorno alla curva
   (da traccia, +-4% di giro) nei giri puliti prima e dopo l'appunto e se e' migliorato. Per una nota sul giro intero si confronta il tempo del giro.
   Solo numeri veri: servono almeno 2 giri puliti prima e 2 dopo nello stesso blocco, altrimenti lo dice e non scrive nessun numero.
 - `vista_prima`: la volta dopo con stessa auto, pista e gioco, i piu' utili per primi (quelli che hanno funzionato o non ancora provati).
 - `frase_box`: la frase breve ai box «Appunto da ultima volta: ...».
Niente IA, nessun accesso ai file: tutto quello che serve arriva dal chiamante (giri, tracce, curve). I testi di Otto non vanno mai nei registri."""
import time

from . import appunti as ap
from . import blocchi, curve_ufficiali as cu, giochi, regia_radio

SEMI = 0.04              # il «tratto» di una curva: da 4% di giro prima a 4% dopo
GIRI_PER_LATO = 3        # al massimo 3 giri puliti prima e 3 dopo
MIN_PER_LATO = 2         # meno di 2 per lato non basta per dire niente
SOGLIA_MS = 50           # sotto mezzo decimo di secondo di differenza media e' «uguale»
MAX_PRIMA = 30           # le note considerate per «Appunti per ...»
MARGINE_INIZIO_S = 120   # una nota detta nel primo giro arriva prima del primo giro registrato
MARGINE_FINE_S = 1800    # e una detta nell'ultimo giro non finito dopo l'ultimo
FRASE_BOX_PAROLE = 22
MENO = "−"

ESITI = ("meglio", "uguale", "peggio", "pochi", "nodati", "separazione", "chiarire")
# ordine di utilita' per «Prima»: ha funzionato, poi mai provato, poi uguale, poi peggio
_UTILITA = {"meglio": 0, "pochi": 1, "nodati": 1, "separazione": 1, "chiarire": 1, "uguale": 2, "peggio": 3}


def _secondi(ms, segno=True):
    """-250 -> «−0,25», 120 -> «+0,12»: sempre due decimali, virgola."""
    s = "%.2f" % (abs(ms) / 1000.0)
    s = s.replace(".", ",")
    if not segno:
        return s
    return (MENO if ms < 0 else "+") + s


def tempo_giro(ms):
    """1:48.2 (un decimale, come nei blocchi)."""
    return blocchi._tempo1(ms) if ms else ""


# ---------------------------------------------------------------- il tempo di un tratto
def _a(t, x):
    """Il tempo (ms dall'inizio del giro) alla posizione x (0..1) di una traccia t di N+1 punti."""
    n = len(t) - 1
    x = min(max(x, 0.0), 1.0) * n
    i = int(x)
    if i >= n:
        return float(t[n])
    return t[i] + (t[i + 1] - t[i]) * (x - i)


def tratto_ms(t, pos, semi=SEMI):
    """Quanto ci mette l'auto a fare il tratto da pos-semi a pos+semi (in giro, anche a cavallo del traguardo). None se la traccia non c'e'."""
    try:
        if not t or len(t) < 20 or pos is None:
            return None
        a, b = pos - semi, pos + semi
        if a >= 0 and b <= 1:
            return _a(t, b) - _a(t, a)
        if a < 0:
            return (t[-1] - _a(t, a + 1.0)) + _a(t, b)
        return (t[-1] - _a(t, a)) + _a(t, b - 1.0)
    except Exception:
        return None


# ---------------------------------------------------------------- una sessione di giri
def _blocchi_sessione(giri_sess, marche):
    """(giri in ordine, blocchi): per ogni giro (indice) -> ("blocco", n_blocco, tipo) o ("sep",). I giri sono quelli dati, ordinati per momento."""
    giri = sorted([g for g in giri_sess if g.get("ts") and g.get("tempo_ms")], key=lambda g: g["ts"])
    gi = [{"ms": g["tempo_ms"], "ts": g["ts"], "sp": g.get("valido", True) is False or bool(g.get("sporco")), "sess": g.get("sess")} for g in giri]
    ruolo, n = {}, 0
    divisi = blocchi.dividi(gi, marche) if gi else []
    for b in divisi:
        if b["k"] == "blocco":
            n += 1
            for i in b["i"]:
                ruolo[i] = ("blocco", n, b["tipo"])
        else:
            ruolo[b["i"]] = ("sep",)
    tipi = [b["tipo"] for b in divisi if b["k"] == "blocco"]
    return giri, gi, ruolo, tipi


def _titolo_blocco(tipo, n, tipi):
    base = "Passo gara" if tipo == blocchi.GARA else "Giri veloci"
    if tipi.count(tipo) > 1:
        k = [j for j, t in enumerate(tipi) if t == tipo]
        # il numero d'ordine tra i blocchi dello stesso tipo
        return "%s (%d)" % (base, k.index(n - 1) + 1) if (n - 1) in k else base
    return base


def _giro_della_nota(giri, nota):
    """Indice del giro in cui Otto ha parlato: quello completato subito dopo la nota (stesso numero di giro e stessa ora, come lega_giro).
    Se non c'e' (giro non finito) None: il pivot e' allora dopo l'ultimo giro."""
    prima = None
    for i, g in enumerate(giri):
        if nota.get("giro") is not None and g.get("giro") != nota["giro"]:
            continue
        dt = g["ts"] - nota["ts"]
        if -3 <= dt <= MARGINE_FINE_S:
            if prima is None or g["ts"] < giri[prima]["ts"]:
                prima = i
    if prima is not None:
        return prima
    if nota.get("giro") is None:
        for i, g in enumerate(giri):
            if g["ts"] >= nota["ts"] - 3:
                return i
    return None


def _misura(giri, gi, ruolo, pivot, nota, curva_pos, traccia_di):
    """I numeri di una nota: tempo medio prima e dopo (giri puliti dello stesso blocco), None se non bastano."""
    r = ruolo.get(pivot)
    if not r or r[0] != "blocco":
        return None
    blocco = r[1]

    def lato(indici):
        v, usati = [], 0
        for i in indici:
            rr = ruolo.get(i)
            if not rr or rr[0] != "blocco" or rr[1] != blocco or gi[i]["sp"]:
                continue
            x = tratto_ms(traccia_di(giri[i]), curva_pos) if curva_pos is not None else giri[i]["tempo_ms"]
            usati += 1
            if x is not None:
                v.append(x)
            if usati >= GIRI_PER_LATO:
                break
        return v, usati
    pre, u_pre = lato(range(pivot - 1, -1, -1))
    dopo, u_dopo = lato(range(pivot + 1, len(giri)))
    return {"tipo": "tratto" if curva_pos is not None else "giro", "n_prima": len(pre), "n_dopo": len(dopo), "giri_prima": u_pre, "giri_dopo": u_dopo,
            "prima_ms": sum(pre) / len(pre) if pre else None, "dopo_ms": sum(dopo) / len(dopo) if dopo else None}


def _curva_label(nota):
    if nota.get("giro_intero") or not nota.get("curva_et"):
        return "Giro intero"
    return "Curva " + str(nota["curva_et"])


def analizza_nota(nota, giri_sess, marche, traccia_di, curve):
    """Una nota con il suo contesto e i suoi numeri (vedi il testo in cima). Mai inventa: dove i giri non bastano dice «pochi»."""
    r = _analizza_nota(nota, giri_sess, marche, traccia_di, curve)
    r["contesto"] = contesto(r)
    r["dettaglio"] = contesto(r, blocco=False)
    r["curva_posizione_et"] = nota.get("curva_posizione_et")
    return r


def _analizza_nota(nota, giri_sess, marche, traccia_di, curve):
    giri, gi, ruolo, tipi = _blocchi_sessione(giri_sess, marche)
    pivot = _giro_della_nota(giri, nota) if giri else None
    r = {"id": nota.get("id"), "testo": nota.get("testo") or "", "giro": nota.get("giro"), "tempo_giro_ms": nota.get("tempo_giro_ms"),
         "curva": nota.get("curva"), "curva_et": nota.get("curva_et"), "curva_num": nota.get("curva_num"), "giro_intero": bool(nota.get("giro_intero")),
         "da_chiarire": bool(nota.get("da_chiarire")), "confermare": bool(nota.get("confermare")), "fatto": bool(nota.get("fatto")),
         "ts": nota.get("ts"), "data": nota.get("data"), "blocco": None, "blocco_n": None, "titolo_blocco": None,
         "misura": None, "esito": "nodati", "frase": "", "tipo_sessione": nota.get("tipo"), "gioco": nota.get("gioco"),
         "pista": nota.get("pista"), "auto": nota.get("auto")}
    if r["tempo_giro_ms"] is None and pivot is not None and pivot < len(giri) and giri[pivot]["ts"] - nota["ts"] <= MARGINE_FINE_S:
        r["tempo_giro_ms"] = giri[pivot]["tempo_ms"]
    rl = ruolo.get(pivot) if pivot is not None else None
    if rl and rl[0] == "blocco":
        r["blocco"], r["blocco_n"] = rl[2], rl[1]
        r["titolo_blocco"] = _titolo_blocco(rl[2], rl[1], tipi)
    elif rl:
        r["titolo_blocco"] = "Giro di separazione"
    elif nota.get("blocco") in (blocchi.VELOCI, blocchi.GARA):
        r["blocco"] = nota["blocco"]
        r["titolo_blocco"] = "Passo gara" if nota["blocco"] == blocchi.GARA else "Giri veloci"
    else:
        r["titolo_blocco"] = "Senza blocco"
    et = _curva_label(nota)
    if nota.get("da_chiarire"):
        r["esito"] = "chiarire"
        r["frase"] = "%s: non so ancora quale curva intendevi, scegli qui sotto." % et
        return r
    if rl and rl[0] == "sep":
        r["esito"] = "separazione"
        r["frase"] = "%s: era un giro di separazione (molto lento), non si confronta con gli altri." % et
        return r
    if not giri:
        r["frase"] = "%s: non ho i giri di quella sessione." % et
        return r
    if pivot is None:
        r["esito"] = "pochi"
        r["frase"] = "%s: il giro dell'appunto non e' finito, non ho ancora numeri." % et
        return r
    pos = None
    if not r["giro_intero"] and nota.get("curva") and curve and 1 <= nota["curva"] <= len(curve):
        pos = curve[nota["curva"] - 1]
    m = _misura(giri, gi, ruolo, pivot, nota, pos, traccia_di)
    if not m:
        r["frase"] = "%s: non ho i giri per confrontare." % et
        return r
    r["misura"] = m
    if m["tipo"] == "tratto" and m["giri_prima"] >= MIN_PER_LATO and m["giri_dopo"] >= MIN_PER_LATO and (m["n_prima"] < MIN_PER_LATO or m["n_dopo"] < MIN_PER_LATO):
        r["esito"] = "nodati"
        r["frase"] = "%s: non ho la traccia di questi giri, non posso misurare il tratto." % et
        return r
    if m["n_prima"] < MIN_PER_LATO or m["n_dopo"] < MIN_PER_LATO:
        r["esito"] = "pochi"
        r["frase"] = ("%s: troppo pochi giri per dirlo (ho %d giri puliti prima e %d dopo nello stesso blocco, ne servono almeno %d per lato)."
                      % (et, m["n_prima"], m["n_dopo"], MIN_PER_LATO))
        return r
    d = m["dopo_ms"] - m["prima_ms"]
    m["delta_ms"] = round(d)
    r["esito"] = "meglio" if d <= -SOGLIA_MS else "peggio" if d >= SOGLIA_MS else "uguale"
    cosa = "il tratto della curva" if m["tipo"] == "tratto" else "il giro"
    r["frase"] = "%s: dopo l'appunto %s %s s in media (%d giri prima, %d dopo)." % (et, cosa, _secondi(round(d)), m["n_prima"], m["n_dopo"])
    return r


# ---------------------------------------------------------------- le sessioni e le note
def _sessioni(giri, pausa):
    from . import sessioni_gioco
    return [s for s in sessioni_gioco.divide_sessioni(giri, pausa) if s]


def _nel_periodo(nota, s):
    ini = (s[0].get("ts") or 0) - (s[0].get("tempo_ms") or 0) / 1000.0 - MARGINE_INIZIO_S
    fine = (s[-1].get("ts") or 0) + MARGINE_FINE_S
    return (s[0].get("auto") == nota.get("auto") and s[0].get("pista") == nota.get("pista")
            and ini <= (nota.get("ts") or 0) <= fine)


def _stesso_gioco(nota, gioco):
    a, b = giochi.normalizza(nota.get("gioco")), giochi.normalizza(gioco)
    return not a or not b or a == b


def _ordina_riga(r):
    """Per curva (numero), poi giro; il «giro intero» in fondo."""
    c = r.get("curva")
    try:
        num = int(str(r.get("curva_num") or "").split("-")[0]) if r.get("curva_num") else None
    except ValueError:
        num = None
    return (1 if r["giro_intero"] else 0, num if num is not None else (c if c else 999), r.get("giro") or 0, r.get("ts") or 0)


def analizza_tutte(note, giri, marche_di, traccia_di, curve_di, pausa):
    """Le note analizzate, ognuna con i giri della sua sessione. Una sessione si calcola una volta sola per tutte le sue note."""
    sess = _sessioni(giri, pausa)
    out = []
    for n in note:
        s = next((x for x in sess if _nel_periodo(n, x)), None)
        try:
            out.append(analizza_nota(n, s or [], marche_di(n.get("auto"), n.get("pista")) if s else [], traccia_di, curve_di(n.get("pista"))))
        except Exception:
            out.append(analizza_nota(dict(n, giro=None), [], [], traccia_di, []))
    return out


def vista_dopo(note, giri, marche_di, traccia_di, curve_di, nome_pista_di, pausa, sid=None):
    """«I tuoi appunti» dell'ultima sessione (o di quella con id `sid` = momento del primo giro): divisi per blocco e curva."""
    sess = _sessioni(giri, pausa)
    if not sess:
        return {"ok": True, "quale": "dopo", "n": 0, "blocchi": [], "da_decidere": 0}
    s = next((x for x in sess if (x[0].get("ts") or 0) == sid), None) if sid else None
    s = s or sess[0]
    mie = [n for n in note if _nel_periodo(n, s)]
    if not mie:
        return {"ok": True, "quale": "dopo", "n": 0, "blocchi": [], "da_decidere": 0, "sessione": s[0].get("ts")}
    marche = marche_di(s[0].get("auto"), s[0].get("pista"))
    curve = curve_di(s[0].get("pista"))
    righe = [analizza_nota(n, s, marche, traccia_di, curve) for n in mie]
    gruppi = {}
    for r in righe:
        gruppi.setdefault((r["blocco_n"] if r["blocco_n"] is not None else 999, r["titolo_blocco"]), []).append(r)
    blocchi_out = [{"titolo": t, "n": len(v), "righe": sorted(v, key=_ordina_riga)} for (_, t), v in sorted(gruppi.items(), key=lambda x: x[0][0])]
    return {"ok": True, "quale": "dopo", "n": len(righe), "blocchi": blocchi_out, "sessione": s[0].get("ts"),
            "pista": s[0].get("pista"), "nome_pista": nome_pista_di(s[0].get("pista")),
            "da_decidere": sum(1 for r in righe if r["confermare"] or r["da_chiarire"])}


def vista_prima(note, giri, marche_di, traccia_di, curve_di, nome_pista, auto, pista, gioco, pausa):
    """Gli appunti per questa auto e pista (stesso gioco), dai piu' utili: «Appunti per Imola (3)». Quelli gia' fatti non ci sono piu'."""
    if not auto or not pista:
        return {"ok": True, "quale": "prima", "n": 0, "lista": [], "titolo": ""}
    mie = [n for n in note if n.get("auto") == auto and n.get("pista") == pista and _stesso_gioco(n, gioco) and not n.get("fatto")]
    mie = sorted(mie, key=lambda n: -(n.get("ts") or 0))[:MAX_PRIMA]
    righe = analizza_tutte(mie, giri, marche_di, traccia_di, curve_di, pausa)
    righe.sort(key=lambda r: (_UTILITA.get(r["esito"], 1), -(r.get("ts") or 0)))
    return {"ok": True, "quale": "prima", "n": len(righe), "lista": righe, "nome_pista": nome_pista,
            "titolo": ("Appunti per %s (%d)" % (nome_pista or "questa pista", len(righe))) if righe else "",
            "da_decidere": sum(1 for r in righe if r["confermare"] or r["da_chiarire"])}


def contesto(r, blocco=True):
    """«Passo gara, giro 9, 1:48.2, curva 7 Tosa»: da dove viene la nota. Solo quello che si sa. Senza `blocco` (gia' nel titolo del gruppo) parte dal giro."""
    p = []
    if not blocco:
        pass
    elif r.get("blocco"):
        p.append("Passo gara" if r["blocco"] == blocchi.GARA else "Giri veloci")
    elif r.get("titolo_blocco") and r["titolo_blocco"] not in ("Senza blocco",):
        p.append(r["titolo_blocco"])
    if r.get("giro"):
        p.append("giro %d" % r["giro"])
    if r.get("tempo_giro_ms"):
        p.append(tempo_giro(r["tempo_giro_ms"]))
    if not r.get("giro_intero") and r.get("curva_et"):
        p.append("curva " + str(r["curva_et"]))
    return ", ".join(p)


def frase_box(lista, gia_detti=()):
    """(id, frase) della nota da dire ai box, oppure None. La piu' utile non ancora detta; una da confermare o da chiarire non si dice mai a voce."""
    for r in lista or []:
        if r.get("id") in gia_detti or r.get("confermare") or r.get("da_chiarire") or r.get("fatto") or not r.get("testo"):
            continue
        t = regia_radio.accorcia(r["testo"].rstrip(" .!"), FRASE_BOX_PAROLE).rstrip(" .")
        if not r.get("giro_intero") and r.get("curva_num") and str(r["curva_num"]) not in t:
            t += " (curva %s)" % r["curva_num"]
        return r["id"], "Appunto da ultima volta: %s." % t
    return None


def riepilogo_telefono(note, giri, marche_di, traccia_di, curve_di, nome_pista_di, pausa, auto=None, pista=None, gioco=None):
    """Per il telefono fuori casa (dentro pc/prepost.json, dati privati): «Dopo» dell'ultima sessione e «Prima» dell'ultima auto e pista."""
    if not note:
        return None
    ult = max((g for g in giri if g.get("ts") and g.get("auto") and g.get("pista")), key=lambda g: g["ts"], default=None)
    auto, pista = auto or (ult or {}).get("auto"), pista or (ult or {}).get("pista")
    gioco = gioco or (ult or {}).get("gioco")
    return {"dopo": vista_dopo(note, giri, marche_di, traccia_di, curve_di, nome_pista_di, pausa),
            "prima": vista_prima(note, giri, marche_di, traccia_di, curve_di, nome_pista_di(pista), auto, pista, gioco, pausa),
            "aggiornato": int(time.time())}
