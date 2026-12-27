# -*- coding: utf-8 -*-
"""Quello che l'ingegnere SA e quello che PROMETTE.

`scheda` trasforma i dati veri in righe già giudicate (gomme, benzina, tempi, avversari, danni, volante): l'IA le dice,
non le inventa. `Avvisi` mantiene le promesse («ti avviso io») controllando i dati che si leggono già.
Solo calcoli su numeri già in memoria: nessuna lettura in più dal gioco."""
import threading
import time

from . import pressioni

RUOTE = ("ant. sinistra", "ant. destra", "post. sinistra", "post. destra")
# finestra di temperatura al cuore (gradi). ACC: quella in cui il cruscotto le mostra verdi; gli altri: indicativa
# LMU: dal 21/12 la temperatura è quella della carcassa (come nel gioco), non la superficie: soglie un po' più larghe
FINESTRA = {"ACC": (70, 100), "Le Mans Ultimate": (60, 105), "F1 25": (80, 110)}
DANNI = ("davanti", "dietro", "lato sinistro", "lato destro", "centro")


def tempo(ms):
    return "%d:%06.3f" % (ms // 60000, ms % 60000 / 1000.0) if ms else ""


def tempo_voce(ms):
    m, s = divmod(int(round(ms / 100.0)), 600)
    return "%d e %d e %d" % (m, s // 10, s % 10) if m else "%d e %d" % (s // 10, s % 10)


def distacco_voce(ms):
    d = int(round(abs(ms) / 100.0))
    if d < 10:
        return "un decimo" if d == 1 else "%d decimi" % d
    return ("%.1f secondi" % (abs(ms) / 1000.0)).replace(".", ",")


def _quattro(v):
    return v if isinstance(v, (list, tuple)) and len(v) == 4 and all(isinstance(x, (int, float)) and x > 0 for x in v) else None


def stato_gomme(d):
    """(giudizio sulle temperature, riga completa) oppure (None, None)."""
    t = _quattro(d.get("temp_gomme"))
    if not t:
        return None, None
    basso, alto = FINESTRA.get(d.get("gioco") or "ACC", (70, 100))
    fredde = [RUOTE[i] for i in range(4) if t[i] < basso]
    calde = [RUOTE[i] for i in range(4) if t[i] > alto]
    if len(fredde) == 4:
        giudizio = "ancora fredde"
    elif calde:
        giudizio = "troppo calde: " + ", ".join(calde)
    elif fredde:
        giudizio = "quasi pronte, mancano: " + ", ".join(fredde)
    else:
        giudizio = "in temperatura"
    return giudizio, "temperature %s (gradi: davanti %d e %d, dietro %d e %d; finestra %d-%d)" % (
        giudizio, round(t[0]), round(t[1]), round(t[2]), round(t[3]), basso, alto)


def stato_pressioni(d):
    p = _quattro(d.get("pressioni"))
    if not p:
        return None
    testo = "davanti %.1f e %.1f, dietro %.1f e %.1f psi" % tuple(p)
    if (d.get("gioco") or "ACC") != "ACC":
        return testo + " (non ho l'obiettivo di quest'auto: non dire se sono alte o basse)"
    basse = [RUOTE[i] for i in range(4) if pressioni.stato(round(p[i], 1)) == "bassa"]
    alte = [RUOTE[i] for i in range(4) if pressioni.stato(round(p[i], 1)) == "alta"]
    g = []
    if basse:
        g.append("basse " + ("tutte e quattro" if len(basse) == 4 else ", ".join(basse)))
    if alte:
        g.append("alte " + ("tutte e quattro" if len(alte) == 4 else ", ".join(alte)))
    return "%s (obiettivo a caldo %.1f-%.1f): %s" % (testo, pressioni.OBIETTIVO[0], pressioni.OBIETTIVO[1], "; ".join(g) or "giuste")


def _dove(consiglio, tratti=20):
    n = consiglio.get("micro")
    if not n:
        return ""
    parte = "primo terzo" if n <= tratti / 3.0 else "parte centrale" if n <= tratti * 2 / 3.0 else "ultimo terzo"
    return "tratto %d (%s del giro): perdi %s; %s" % (n, parte, distacco_voce(consiglio.get("perdita_ms") or 0), consiglio.get("breve", ""))


def _perdita_ok(consiglio, ultimo_ms, validi):
    """d01: perdita di un tratto piu' grande del distacco totale del giro (+0,5 s) = dato sballato: non va nella scheda ne' a voce."""
    from .tracce import perdita_credibile
    dist = (ultimo_ms - min(validi)) if ultimo_ms and validi else None
    return perdita_credibile(consiglio.get("perdita_ms"), dist)


def lista_danni(danni):
    """k03: i danni sono una lista di 5 numeri (ACC) oppure un insieme con «ammaccature» (LMU). Qualsiasi altra cosa = nessun dato. Mai un errore."""
    if isinstance(danni, dict):
        danni = danni.get("ammaccature")
    if not isinstance(danni, (list, tuple)):
        return None
    return [x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0 for x in list(danni)[:5]]


def _sez_gomme(d, r, ctx):
    _, temp = stato_gomme(d)
    pres = stato_pressioni(d)
    g = [x for x in (temp, "pressioni " + pres if pres else None) if x]
    u = _quattro(d.get("usura_gomme"))
    if u:
        g.append("usura massima %d%%" % round(max(u)))
    if d.get("mescola"):
        g.append("mescola %s" % d["mescola"])
    r.append("GOMME: " + ("; ".join(g) if g else "nessun dato"))


def _sez_benzina(d, r, ctx):
    carb, cons = d.get("carburante"), d.get("consumo_giro") or d.get("consumo_gioco")
    unita = "kg" if d.get("gioco") == "F1 25" else "litri"
    if carb is not None:
        b = "%d %s" % (round(carb), unita)
        del_gioco = d.get("giri_carburante_gioco") if d.get("gioco") == "F1 25" else None
        if cons or del_gioco is not None:
            n = del_gioco if del_gioco is not None else carb / cons       # il conto del gioco vale più del nostro
            b += ", bastano per %d giri" % int(n) if del_gioco is not None else ", consumo %.1f a giro, bastano per %d giri" % (cons, int(n))
            tot, fatti = d.get("giri_totali"), d.get("giri_completati")
            if tot and fatti is not None and d.get("sessione") == 2:
                m = n - (tot - fatti)
                esito = "basta, ne avanzano %.1f" % m if m >= 0.3 else "al limite, risparmia" if m >= 0 else "NON basta, mancano %.1f giri di benzina" % abs(m)
                b += "; in gara mancano %d giri: %s" % (tot - fatti, esito)
        else:
            b += " (consumo a giro non ancora misurato)"
        if d.get("energia_virtuale") is not None:
            b += "; energia virtuale %d%%" % round(d["energia_virtuale"])
        r.append("BENZINA: " + b)
    try:      # r03: litri da aggiungere (mezzo giro di margine) e gomme sì o no dall'usura, già pronti
        from . import risposte_radio as _rr
        r.append("SOSTA (se chiede quanto mettere o se cambiare le gomme, dillo così): " + _rr.testo_sosta(d))
    except Exception:
        pass


def _sez_tempi(d, r, ctx):
    giri, consiglio, tratti = ctx
    buoni = [x for x in giri if x.get("tempo_ms")]
    validi = [x["tempo_ms"] for x in buoni if x.get("valido", True)]
    if buoni:
        ult = buoni[-1]["tempo_ms"]
        t = "ultimo %s" % tempo(ult)
        if validi:
            t += ", migliore %s, ultimo a %s dal migliore" % (tempo(min(validi)), "+%.1f s" % ((ult - min(validi)) / 1000.0))
        t += "; ultimi giri: " + ", ".join(tempo(x["tempo_ms"]) + ("" if x.get("valido", True) else " (non valido)") for x in buoni[-4:])
        r.append("TEMPI: " + t)
    else:
        r.append("TEMPI: nessun giro completo in questa sessione")
    if d.get("delta_ms") is not None:
        r.append("DELTA ADESSO sul tuo migliore: %+.1f s" % (d["delta_ms"] / 1000.0))
    if consiglio and consiglio.get("micro") and _perdita_ok(consiglio, buoni[-1]["tempo_ms"] if buoni else None, validi):
        r.append("DOVE PERDE (ultimo giro contro il migliore): " + _dove(consiglio, tratti))
    else:
        r.append("DOVE PERDE: non ancora misurabile (servono giri completi). Non conosci nomi né forma delle curve.")


def _sez_avversari(d, r, ctx):
    a = []
    if d.get("posizione"):
        a.append("posizione %d" % d["posizione"])
    davanti, dietro = d.get("distacco_davanti_ms"), d.get("distacco_dietro_ms")
    davanti = davanti if davanti is not None else d.get("gap_lmu_davanti_ms")
    dietro = dietro if dietro is not None else d.get("gap_lmu_dietro_ms")
    if davanti:
        a.append("chi è davanti a %.1f s" % (davanti / 1000.0))
    if dietro:
        a.append("chi è dietro a %.1f s" % (dietro / 1000.0))
    if not (davanti or dietro):
        a.append("distacchi dagli avversari non disponibili")
    for k, n in (("bandiera", "bandiera"), ("safety_car", "safety car"), ("tempo_rimasto_s", "secondi rimasti")):
        if d.get(k):
            a.append("%s %s" % (n, d[k]))
    r.append("AVVERSARI E GARA: " + ", ".join(a))
    if d.get("danni_f1") is not None:
        colpiti = ["%s %d%%" % (n, x) for n, x in d["danni_f1"].items() if isinstance(x, (int, float)) and x > 0]
        r.append("DANNI: " + (", ".join(colpiti) if colpiti else "il gioco non segna danni alla carrozzeria"))
    elif lista_danni(d.get("danni")) is not None:
        colpiti = [DANNI[i] for i, x in enumerate(lista_danni(d.get("danni"))) if x > 0.5]
        r.append("DANNI: " + ("il gioco segna danni %s" % ", ".join(colpiti) if colpiti else
                             "il gioco non segna danni alla carrozzeria (sospensioni non le leggi)"))
    else:
        r.append("DANNI: non li leggi in questo gioco")


def _sez_volante(d, r, ctx):
    v = []
    for k, n in (("tc", "TC"), ("abs_livello", "ABS"), ("mappa_motore", "mappa motore"), ("ripartizione_freno", "ripartizione freno davanti %")):
        if d.get(k) is not None:
            v.append("%s %s" % (n, d[k]))
    if v:
        r.append("DAL VOLANTE ADESSO: " + ", ".join(v))
    m = []
    for k, n in (("temp_aria", "aria"), ("temp_asfalto", "asfalto"), ("meteo", "cielo"), ("pioggia", "pioggia")):
        if d.get(k):
            m.append("%s %s" % (n, d[k]))
    if m:
        r.append("METEO: " + ", ".join(m))


SEZIONI = (("GOMME", _sez_gomme), ("BENZINA", _sez_benzina), ("TEMPI", _sez_tempi), ("AVVERSARI E GARA", _sez_avversari), ("VOLANTE", _sez_volante))


def scheda(d, giri=(), consiglio=None, tratti=20):
    """Righe di fatti per l'ingegnere. Se un dato non c'è lo dice, così non viene inventato.
    k03: ogni gruppo di righe sta per conto suo: un dato mancante o strano toglie solo quel gruppo («dato non leggibile»), mai l'intera risposta."""
    d = d or {}
    if not d.get("collegato"):
        return ["DATI DAL GIOCO: nessuno (gioco non collegato)."]
    r = []
    for nome, f in SEZIONI:
        parziale = []
        try:
            f(d, parziale, (list(giri or ()), consiglio, tratti))
            r += parziale
        except Exception:
            r.append("%s: dato non leggibile adesso (non inventare)." % nome)
    return r


class Avvisi:
    """Le promesse dell'ingegnere: «ti avviso quando le gomme sono pronte», «dimmi i tempi a ogni giro»."""

    TIPI = ("gomme", "pressioni", "tempi", "carburante")

    def __init__(self):
        self.attivi = set()
        self.msg = None
        self._giro = None
        self._chiave = None
        self._pronte_da = 0.0
        self._l = threading.Lock()

    def chiedi(self, cosa):
        with self._l:
            if cosa == "stop":
                self.attivi.clear()
            elif cosa in self.TIPI:
                self.attivi.add(cosa)
                self._pronte_da = 0.0

    def _di(self, testo, ora):
        self.msg = {"id": int(ora * 1000), "testo": testo}

    def alimenta(self, d, giri=(), consiglio=None, consumo=None, ora=None):
        if not self.attivi or not d.get("collegato"):
            return
        ora = ora or time.time()
        with self._l:
            chiave = (d.get("gioco"), d.get("auto"), d.get("pista"), d.get("sessione"))
            if chiave != self._chiave:
                self._chiave, self._giro = chiave, d.get("giri_completati")
            gc = d.get("giri_completati")
            nuovo_giro = gc is not None and self._giro is not None and gc == self._giro + 1
            self._giro = gc
            if d.get("in_box"):
                return
            for tipo in ("gomme", "pressioni"):
                if tipo not in self.attivi or (d.get("velocita") or 0) < 60:
                    continue
                giudizio, _ = stato_gomme(d)
                if giudizio != "in temperatura":
                    self._pronte_da = 0.0
                    continue
                self._pronte_da = self._pronte_da or ora
                if ora - self._pronte_da < 5:            # stabili per qualche secondo, non solo in frenata
                    continue
                p = _quattro(d.get("pressioni"))
                extra = " Pressioni davanti %s, dietro %s." % tuple(("%.1f" % ((p[i] + p[i + 1]) / 2)).replace(".", ",") for i in (0, 2)) if p else ""
                self.attivi -= {"gomme", "pressioni"}
                self._di("Gomme in temperatura, puoi spingere." + extra, ora)
                return
            if not nuovo_giro:
                return
            parti = []
            if "tempi" in self.attivi:
                ult = d.get("ultimo_giro_ms")
                if ult and ult > 0:
                    prima = [x["tempo_ms"] for x in giri if x.get("tempo_ms") and x.get("valido", True) and abs(x["tempo_ms"] - ult) > 1]
                    t = tempo_voce(ult)
                    if prima:
                        diff = ult - min(prima)
                        t += ", nuovo migliore di %s" % distacco_voce(diff) if diff < 0 else ", %s dal migliore" % distacco_voce(diff)
                    parti.append(t + ".")
                    if consiglio and consiglio.get("micro") and _perdita_ok(consiglio, ult, prima):
                        parti.append("Perdi nel tratto %d." % consiglio["micro"])
            cons = consumo or d.get("consumo_gioco")
            if "carburante" in self.attivi and cons and d.get("carburante") is not None:
                parti.append("Benzina per %d giri." % int(d["carburante"] / cons))
            if parti:
                self._di(" ".join(parti), ora)
