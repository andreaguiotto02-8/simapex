# -*- coding: utf-8 -*-
"""s02 (22/12/2026): «In pista» (secondo schermo) e telecomando del telefono.

Qui ci sono solo calcoli sullo stato gia' letto dal gioco (niente rete, niente IA, niente letture in piu'):
- `Percorso`: tiene il conto del run (uscita e ingresso box letti dal gioco) e dei giri del run, e dice cosa fa il prossimo run;
- `vista()`: i pochi numeri della vista unica scura (run e giro, delta, obiettivo, gomme, pressioni, benzina);
- `TASTI`: i tasti del telecomando (codice della radio, scritta grande).
"""
import threading
import time

from . import risposte_radio as rr

# Telecomando del telefono: (codice, scritta, gruppo). I codici sono quelli della radio (r02): la segnalazione si salva come a voce.
TASTI = (
    ("sotto_ingresso", "Sottosterzo ingresso", "sterzo"),
    ("sotto_uscita", "Sottosterzo uscita", "sterzo"),
    ("sovra_ingresso", "Sovrasterzo ingresso", "sterzo"),
    ("sovra_uscita", "Sovrasterzo uscita", "sterzo"),
    ("problema_auto", "Segna problema auto", "altro"),
    ("rientro", "Rientro ai box", "altro"),
    ("muto", "Radio muto", "livello"),
    ("essenziale", "Radio essenziale", "livello"),
    ("coach", "Radio coach", "livello"),
    ("fine_run", "Fine run", "fine"),
)
CODICI_TASTI = tuple(t[0] for t in TASTI)
SEGNALAZIONI_TASTI = ("sotto_ingresso", "sotto_uscita", "sovra_ingresso", "sovra_uscita", "problema_auto")

SOGLIA_INGRESSO_S = 3.0        # in box da almeno tre secondi: non e' un falso contatto della lettura
SILENZIO_RESET_S = 180.0       # gioco spento da 3 minuti: la sessione e' finita, si riparte da Run 1


def _s(x):
    return str(x or "").strip()


def dati_validi(st):
    """d01: i dati del gioco sono buoni per far avanzare i run solo con la sessione in tempo reale e benzina letta (> 1 litro).
    Nei menu LMU legge benzina 1 litro e l'auto non e' in pista: li' i run non avanzano e non si annunciano."""
    if not st or not st.get("collegato"):
        return False
    if st.get("stato_codice") not in (None, 2):
        return False
    carb = st.get("carburante")
    if carb is not None and not (isinstance(carb, (int, float)) and carb > 1.0):
        return False
    return True


def frase_run(run):
    """Cosa fa un run, in una frase sola (dal run plan del foglio)."""
    if not run:
        return ""
    t = _s(run.get("testo"))
    for fine in (" Box.", " Box"):
        if t.endswith(fine):
            t = t[:-len(fine)].rstrip(" ,")
            break
    t = t.rstrip(".")
    return "%s: %s." % (_s(run.get("nome")), t) if t else "%s." % _s(run.get("nome"))


class Percorso:
    """Il run plan che avanza da solo. `aggiorna(st, piano_fn)` si chiama a ogni lettura dello stato (poche volte al secondo, costa niente)."""

    def __init__(self, ora=time.time):
        self._ora = ora
        self._lock = threading.Lock()
        self.minuti = 60
        self.reset()

    def reset(self):
        self.chiave = None
        self.piano = []          # [{nome, testo, giri}]
        self.obiettivo = ""
        self.run = 1             # numero del run in corso (1..n)
        self.finito = False      # ultimo run finito
        self.fuori = False       # in pista (non ai box) adesso
        self.visto_box = False   # visto ai box dopo l'ultimo ingresso: serve per riconoscere una vera uscita
        self.giri_inizio = 0
        self.box_da = None
        self.ultimo_giri = 0
        self.visto = self._ora() if hasattr(self, "_ora") else time.time()
        self.run_chiusi = 0
        self.rientro_chiesto = False
        self.pronto = False      # d01: primo dato valido della sessione gia' visto (prima i run non avanzano)
        self.ultima = None       # ultimo tasto del telecomando: {codice, ora, salvata}

    # ---- piano ----
    def _carica_piano(self, piano_fn):
        try:
            f = piano_fn(self.minuti) or {}
        except Exception:
            f = {}
        self.piano = list(f.get("run") or [])
        self.obiettivo = _s(f.get("obiettivo"))

    def imposta_minuti(self, minuti, piano_fn):
        """Se Otto cambia 30/60/90 prima di uscire, il piano si rifa; a run iniziato non si cambia piu' a meta'."""
        try:
            m = int(minuti)
        except (TypeError, ValueError):
            return
        if m not in (30, 60, 90) or m == self.minuti:
            return
        with self._lock:
            self.minuti = m
            if self.run == 1 and not self.run_chiusi:
                self._carica_piano(piano_fn)

    def n_run(self):
        return max(1, len(self.piano))

    def run_dati(self, n=None):
        n = n or self.run
        return self.piano[n - 1] if 0 < n <= len(self.piano) else None

    def giri_del_run(self):
        r = self.run_dati()
        return int((r or {}).get("giri") or 0) or None

    def prossimo_frase(self):
        """«Run 2: 5 giri, ...» oppure None se il run plan e' finito."""
        if self.finito:
            return None
        return frase_run(self.run_dati())

    # ---- avanzamento ----
    def _chiudi_run(self):
        """Il run in corso e' finito (ingresso ai box o tasto «Fine run»). Ritorna l'evento da dire."""
        n = self.run
        self.run_chiusi += 1
        self.rientro_chiesto = False
        self.fuori = False
        self.visto_box = False
        if n >= self.n_run():
            self.finito = True
            return {"tipo": "fine_sessione", "run": n, "testo": "Ultimo run finito. Ottimo lavoro."}
        self.run = n + 1
        return {"tipo": "ingresso", "run": n, "testo": frase_run(self.run_dati())}

    def fine_run(self):
        """Tasto «Fine run»: stesso effetto dell'ingresso ai box. Ritorna l'evento (o None se non c'e' niente da chiudere)."""
        with self._lock:
            if self.finito:
                return None
            return self._chiudi_run()

    def aggiorna(self, st, piano_fn):
        """Legge lo stato e fa avanzare il run. Ritorna una lista di eventi {tipo, run, testo} (da dire con la radio)."""
        eventi = []
        t = self._ora()
        with self._lock:
            if not st or not st.get("collegato"):
                if t - self.visto > SILENZIO_RESET_S and self.chiave is not None:
                    self.reset()
                return eventi
            self.visto = t
            chiave = (st.get("gioco"), st.get("auto"), st.get("pista"), st.get("sessione"))
            giri = st.get("giri_completati") or 0
            if chiave != self.chiave or giri < self.ultimo_giri:
                self.reset()          # d01: sessione nuova = si riparte da Run 1
                self.chiave = chiave
                self._carica_piano(piano_fn)
            self.ultimo_giri = giri
            if not dati_validi(st):
                self.box_da = None    # menu o dati non validi: niente avanzamento, niente annunci
                return eventi
            in_box = bool(st.get("in_box"))
            if not self.pronto:
                self.pronto = True
                self.visto_box = in_box
                self.fuori = not in_box
                self.giri_inizio = giri
            if in_box:
                self.visto_box = True
                if self.box_da is None:
                    self.box_da = t
                if self.fuori and not self.finito and t - self.box_da >= SOGLIA_INGRESSO_S:
                    ev = self._chiudi_run()
                    self.visto_box = True
                    eventi.append(ev)
            else:
                self.box_da = None
                if not self.fuori and self.visto_box and not self.finito:
                    self.fuori = True
                    self.visto_box = False
                    self.giri_inizio = giri
        return eventi

    def giro_del_run(self, st):
        if not self.fuori:
            return 0
        return max(1, (st.get("giri_completati") or 0) - self.giri_inizio + 1)


def _num(x, dec=1):
    return ("%.*f" % (dec, x)).replace(".", ",")


def delta_testo(ms):
    if not isinstance(ms, (int, float)) or abs(ms) > 60000:
        return None
    return ("%+.2f" % (ms / 1000.0)).replace(".", ",")


def vista(st, p):
    """I numeri della vista scura. `st` = stato del gioco con consumo_giro e delta_ms (come per la radio). Mai un errore."""
    st = st or {}
    coll = bool(st.get("collegato"))
    n = p.n_run()
    giro = p.giro_del_run(st) if coll else 0
    tot = p.giri_del_run()
    if p.finito:
        et = "Piano finito"
    elif not p.piano:
        et = "Run %d" % p.run
    elif not coll or not p.fuori:
        et = "Run %d · ai box" % p.run if coll else "Run %d" % p.run
    else:
        et = "Run %d · giro %d%s" % (p.run, giro, "/%d" % tot if tot else "")
    out = {"ok": True, "collegato": coll, "run": p.run, "run_tot": n, "giro": giro, "giri_run": tot, "in_pista": bool(coll and p.fuori),
           "finito": p.finito, "etichetta": et, "obiettivo": p.obiettivo or "Obiettivo non ancora scelto: apri Sessione › Prima.",
           "prossimo": p.prossimo_frase(), "rientro_chiesto": p.rientro_chiesto, "ultima": p.ultima, "gioco": st.get("gioco"),
           "livello": st.get("radio_livello")}
    d = st.get("delta_ms") if coll else None
    out["delta"] = delta_testo(d)
    out["delta_segno"] = None if delta_testo(d) is None else ("meglio" if d < 0 else "peggio" if d > 0 else "pari")
    t = rr._quattro(st.get("temp_gomme"))
    pr = rr._quattro(st.get("pressioni"))
    g = {"giudizio": rr._giudizio_gomme(st) if t else None, "temp_ant": None, "temp_post": None, "temp": [round(x) for x in t] if t else None,
         "p_ant": None, "p_post": None, "press": [round(x, 1) for x in pr] if pr else None, "mescola": st.get("mescola") or None}
    if t:
        a, b = rr._asse(t)
        g["temp_ant"], g["temp_post"] = round(a), round(b)
    if pr:
        a, b = rr._asse(pr)
        g["p_ant"], g["p_post"] = _num(a), _num(b)
    out["gomme"] = g
    car = st.get("carburante") if coll else None
    gi = rr.giri_di_benzina(st) if coll else None
    out["benzina"] = {"litri": None if car is None else (round(car) if st.get("gioco") == "F1 25" else round(car, 1)),
                      "giri": None if gi is None else round(gi, 1), "unita": "kg" if st.get("gioco") == "F1 25" else "L"}
    return out
