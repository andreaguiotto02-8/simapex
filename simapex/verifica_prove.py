# -*- coding: utf-8 -*-
"""y01: le 10 prove (x01-01 ... x01-10) si controllano da sole mentre Otto gioca.

A fine sessione (gioco scollegato da 2 minuti, o cambio di gioco/auto/pista/sessione) un controllo LEGGERO, SENZA IA e senza letture in
piu' dal gioco, guarda solo i dati gia' raccolti (campioni dello stato ogni 2 secondi, avvisi della regia, scambi radio, tasti del
telefono, file del setup) e dice per ogni prova: superata / non_superata (con il motivo) / non_provata. Calcolo mai sopra 1 secondo.
Scrive `pc/prove/verifica/<sessione>.json` (copia locale + invio col ciclo del telefono, mai in pista). Le poche domande a Otto
(massimo 3, scelte a tocco) vanno nello stesso file; le risposte tornano in `pc/prove/verifica/risposte.json` e non si ripetono.
Una prova superata 2 volte si chiude. Una non superata resta e il motivo e' per Claude (nessun avviso a Otto).

Linea rossa: nessun calcolo mentre si guida (il controllo parte solo a sessione finita) e nessun accesso al gioco."""
import json
import os
import re
import threading
import time

CARTELLA_ONLINE = "pc/prove/verifica"
FILE_RISPOSTE = CARTELLA_ONLINE + "/risposte.json"
MAX_DOMANDE = 3
PASSATE_PER_CHIUDERE = 2
PAUSA_FINE_S = 120.0           # gioco scollegato da tanto = sessione finita
OGNI_CAMPIONE_S = 2.0
MAX_CAMPIONI = 6000
RIPROPONI_DOPO = 3             # una domanda senza risposta si rifa dopo tanti file di sessione

ID_PROVE = ["x01-%02d" % i for i in range(1, 11)]
NON_DATO = "Questo dato il gioco non me lo dà."
VIE_LOCALI = ("windows", "pulsante", "browser", "telefono", "tel")
CODICI_LIVELLO = ("muto", "essenziale", "coach", "livello")

SI_NO = ["Sì", "No"]
# id prova -> [(testo, scelte, risposte che vanno bene)]
DOMANDE = {
    "x01-01": [("La voce si sentiva bene in cuffia?", ["Sì", "No", "A metà"], {"Sì"}),
               ("Le risposte erano giuste?", ["Sì", "No", "A metà"], {"Sì"})],
    "x01-03": [("La mappa della pista era girata giusta?", SI_NO, {"Sì"})],
    "x01-06": [("Il gioco scattava?", ["No", "Ogni tanto", "Spesso"], {"No"})],
    "x01-07": [("Il setup di Simapex era nel garage e si caricava?", SI_NO, {"Sì"})],
    "x01-08": [("I tasti del telefono erano comodi?", SI_NO, {"Sì"})],
    "x01-10": [("Con il campo visivo nuovo l'auto sembrava della misura giusta?", SI_NO, {"Sì"})],
}
DOMANDA_F1 = ("Con il campo visivo nuovo l'auto sembrava della misura giusta? (F1 25)", ["Più", "Meno", "Giusto"], {"Giusto"})


def gioco_breve(g):
    g = str(g or "").lower()
    if "le mans" in g or g == "lmu":
        return "LMU"
    if "acc" in g or "competizione" in g:
        return "ACC"
    if "f1" in g:
        return "F1 25"
    return ""


def _num(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _lista_valida(x):
    """Lista di numeri veri (almeno uno diverso da zero) oppure None: «il gioco non lo da'»."""
    if not isinstance(x, (list, tuple)):
        return None
    v = [_num(i) for i in x]
    v = [i for i in v if i is not None]
    return v if v and any(abs(i) > 0.001 for i in v) else None


# =========================================================== raccolta
class Raccolta:
    """Tiene in memoria, per la sessione in corso, i pochi numeri che servono ai controlli. Tutto gia' calcolato altrove."""

    def __init__(self, ora=time.time):
        self._ora = ora
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        self.chiave = None
        self.gioco = ""
        self.inizio = None
        self.ultimo_t = 0.0
        self.campioni = []
        self.avvisi = []
        self.livelli = []
        self.radio_righe = {}
        self.tasti = []
        self.setup = []
        self.telefono = []
        self.garage = False
        self.freno_max = 0.0
        self.ptt_n0 = None
        self.ptt_n = 0
        self.livello = None
        self.auto = self.pista = self.nome_pista = ""
        # fissi (non si azzerano a ogni sessione: valgono per il PC)
        if not hasattr(self, "win_it"):
            self.win_it = None
            self.f1_pacchetti = None

    # ---- campioni dallo stato gia' letto ----
    def campiona(self, st, ora=None, run=None, cpu=None):
        """Da chiamare a ogni stato gia' costruito (costo: una copia di pochi numeri, al massimo ogni 2 s).
        Ritorna il record della sessione appena chiusa (cambio di gioco/auto/pista/sessione), altrimenti None."""
        t = self._ora() if ora is None else ora
        chiuso = None
        with self._lock:
            if not st or not st.get("collegato"):
                return None
            chiave = (gioco_breve(st.get("gioco")), st.get("auto"), st.get("pista"), st.get("sessione"))
            if self.chiave is not None and chiave != self.chiave:
                chiuso = self._chiudi()
            if self.chiave is None:
                self.reset()
                self.chiave = chiave
                self.inizio = t
                self.auto = str(st.get("nome_auto") or st.get("auto") or "")
                self.pista = str(st.get("pista") or "")
                self.nome_pista = str(st.get("nome_pista") or st.get("pista") or "")
            fr = _num(st.get("freno"))
            if fr is not None and fr > self.freno_max:
                self.freno_max = fr
            if st.get("ptt_n") is not None:
                n = int(st.get("ptt_n") or 0)
                if self.ptt_n0 is None:
                    self.ptt_n0 = n
                self.ptt_n = n
            if t - self.ultimo_t < OGNI_CAMPIONE_S:
                return chiuso
            self.ultimo_t = t
            s = {"t": round(t, 2), "g": st.get("giri_completati") or 0, "v": _num(st.get("velocita")) or 0.0, "fr": fr or 0.0,
                 "st": _num(st.get("sterzo")) or 0.0, "b": bool(st.get("in_box")), "c": _num(st.get("carburante")),
                 "tg": _lista_valida(st.get("temp_gomme")), "pr": _lista_valida(st.get("pressioni")),
                 "us": _lista_valida(st.get("usura_gomme")),
                 "gd": _num(st.get("distacco_davanti_ms") if st.get("distacco_davanti_ms") is not None else st.get("gap_lmu_davanti_ms")),
                 "gt": _num(st.get("distacco_dietro_ms") if st.get("distacco_dietro_ms") is not None else st.get("gap_lmu_dietro_ms")),
                 "n": st.get("auto_in_pista"), "tc": st.get("tc"), "ab": st.get("abs_livello"), "mp": st.get("mappa_motore"),
                 "d": _num(st.get("delta_ms")), "u": _num(st.get("ultimo_giro_ms")) or 0.0, "run": run,
                 "cpu": None if cpu is None else round(cpu, 3)}
            if st.get("radio_livello"):
                self.livello = st.get("radio_livello")
            self.campioni.append(s)
            if len(self.campioni) > MAX_CAMPIONI:
                self.campioni = self.campioni[::2]
        return chiuso

    # ---- eventi ----
    def avviso(self, ev, st, ora=None):
        """Un avviso detto davvero dalla regia (con freno e sterzo del momento)."""
        t = self._ora() if ora is None else ora
        with self._lock:
            self.avvisi.append({"t": round(t, 2), "giro": (st or {}).get("giri_completati") or 0, "tipo": ev.get("tipo"), "prio": ev.get("priorita", 6),
                                "ko": bool(ev.get("ko")), "richiesto": bool(ev.get("richiesto")), "testo": str(ev.get("testo") or ""),
                                "freno": _num((st or {}).get("freno")) or 0.0, "sterzo": _num((st or {}).get("sterzo")) or 0.0,
                                "livello": self.livello})
            del self.avvisi[:-3000]

    def livello_cambiato(self, da, a, ora=None):
        t = self._ora() if ora is None else ora
        with self._lock:
            self.livelli.append({"t": round(t, 2), "da": da, "a": a})
            self.livello = a

    def radio(self, voce):
        """Una riga del registro radio (le righe con lo stesso id si uniscono)."""
        try:
            k = int(voce.get("id") or 0)
        except (TypeError, ValueError):
            return
        with self._lock:
            self.radio_righe.setdefault(k, {}).update({a: b for a, b in voce.items() if a != "contesto"})
            if len(self.radio_righe) > 1500:
                for x in sorted(self.radio_righe)[:300]:
                    del self.radio_righe[x]

    def tasto(self, codice, conferma=True, salvata=True, ora=None):
        t = self._ora() if ora is None else ora
        with self._lock:
            self.tasti.append({"t": round(t, 2), "codice": codice, "conferma": bool(conferma), "salvata": bool(salvata)})

    def setup_file(self, creato, leggibile, prima_intatto, motivo=""):
        with self._lock:
            self.setup.append({"creato": bool(creato), "leggibile": bool(leggibile), "prima_intatto": bool(prima_intatto), "motivo": motivo})

    def evento_telefono(self, tipo):
        with self._lock:
            self.telefono.append(tipo)

    def garage_usato(self):
        with self._lock:
            self.garage = True

    def imposta_fissi(self, win_it=None, f1_pacchetti=None):
        with self._lock:
            if win_it is not None:
                self.win_it = bool(win_it)
            if f1_pacchetti is not None:
                self.f1_pacchetti = f1_pacchetti

    # ---- chiusura ----
    def _chiudi(self):
        if self.chiave is None or not self.campioni:
            self.reset()
            return None
        rec = {"inizio": self.inizio, "fine": self.campioni[-1]["t"], "gioco": self.chiave[0], "auto": self.auto, "pista": self.pista,
               "nome_pista": self.nome_pista, "campioni": self.campioni, "avvisi": self.avvisi, "livelli": self.livelli,
               "radio": [self.radio_righe[k] for k in sorted(self.radio_righe)], "tasti": self.tasti, "setup": self.setup,
               "telefono": self.telefono, "garage": self.garage, "win_it": self.win_it, "f1_pacchetti": self.f1_pacchetti,
               "freno_max": self.freno_max, "ptt": max(0, self.ptt_n - (self.ptt_n0 or 0)), "giri": []}
        self.reset()
        return rec

    def chiudi_se_fermo(self, ora=None):
        """Dal ciclo lento: il gioco non da' piu' dati da 2 minuti = sessione finita."""
        t = self._ora() if ora is None else ora
        with self._lock:
            if self.chiave is None:
                return None
            if t - (self.campioni[-1]["t"] if self.campioni else self.inizio or t) < PAUSA_FINE_S:
                return None
            return self._chiudi()

    def chiudi_ora(self):
        with self._lock:
            return self._chiudi()


RACCOLTA = Raccolta()


# =========================================================== controlli
def _in_pista(s):
    return not s["b"] and s["v"] > 20


def _mediana(v):
    v = sorted(v)
    if not v:
        return None
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2.0


def _parole(t):
    return len(str(t or "").split())


def _id_t(riga):
    try:
        return int(riga.get("id") or 0) / 1000.0
    except (TypeError, ValueError):
        return 0.0


def _giri_in_pista(rec):
    return len({s["g"] for s in rec["campioni"] if _in_pista(s)})


def _nd(msg):
    return ("nd", msg)


def _riassumi(parti, ok_msg):
    """parti = [(ko|nd|ok, motivo)]: un solo ko basta per «non superata»; senza ko, un nd lascia «non ancora provata»."""
    ko = [m for e, m in parti if e == "ko"]
    if ko:
        return "non_superata", " ".join(ko[:2])
    nd = [m for e, m in parti if e == "nd"]
    if nd:
        return "non_provata", nd[0]
    return "superata", ok_msg


def controlla_radio(rec):
    if rec["gioco"] != "LMU":
        return "non_provata", "Non era Le Mans Ultimate."
    if _giri_in_pista(rec) < 3:
        return "non_provata", "Servono almeno 3 giri in pista per vedere la radio."
    p = []
    per_giro = {}
    for a in rec["avvisi"]:
        if a["prio"] > 1 and not a["richiesto"]:
            per_giro[a["giro"]] = per_giro.get(a["giro"], 0) + 1
    troppi = [g for g, n in per_giro.items() if n > 1]
    p.append(("ko", "Più di un avviso nello stesso giro (giro %s)." % troppi[0]) if troppi else ("ok", ""))
    male = [a for a in rec["avvisi"] if a["prio"] > 1 and (a["freno"] > 0.05 or abs(a["sterzo"]) >= 0.12)]
    p.append(("ko", "Un avviso è partito in frenata o in curva («%s»)." % male[0]["testo"][:40]) if male else ("ok", ""))
    lunghe = [a for a in rec["avvisi"] if _parole(a["testo"]) > 12]
    p.append(("ko", "Un avviso era più lungo di 12 parole.") if lunghe else ("ok", ""))
    if not rec["livelli"]:
        p.append(_nd("Non ho visto cambiare il livello della radio (muto/essenziale/coach)."))
    else:
        rotti = [a for a in rec["avvisi"] if a.get("livello") == "muto" and not a["richiesto"] and (a["prio"] > 2 or (a["prio"] == 2 and not a["ko"]))]
        p.append(("ko", "In livello muto la radio ha parlato («%s»)." % rotti[0]["testo"][:40]) if rotti else ("ok", ""))
    scambi = [r for r in rec["radio"] if r.get("tipo") not in ("detto", "comando") and (r.get("radio") is not None or r.get("errore"))]
    lente = []
    for r in scambi:
        ms = _num(r.get("ms_totale"))
        if ms is None:
            continue
        lim = 1000 if (r.get("codice") and r.get("via") in VIE_LOCALI) else 3500 if r.get("codice") else 8000
        if ms > lim:
            lente.append(ms)
    p.append(("ko", "Una risposta ha fatto aspettare %.1f secondi." % (lente[0] / 1000.0)) if lente else ("ok", ""))
    lunghe_r = [r for r in scambi if r.get("radio") and _parole(r["radio"]) > (12 if r.get("codice") else 40)]
    p.append(("ko", "Una risposta era troppo lunga.") if lunghe_r else ("ok", ""))
    risposte = len([r for r in rec["radio"] if r.get("tipo") != "detto"])
    if rec["ptt"] and risposte < rec["ptt"] - 1:
        p.append(("ko", "Il tasto è stato premuto %d volte ma ci sono solo %d risposte (silenzio dopo il tasto)." % (rec["ptt"], risposte)))
    if not scambi:
        p.append(_nd("Non ho visto domande alla radio."))
    return _riassumi(p, "Avvisi, livelli, attese e frasi in regola.")


def controlla_voce_it(rec):
    if rec["win_it"] is None:
        return "non_provata", "Non so ancora se sul PC c'è la voce italiana di Windows."
    if not rec["win_it"]:
        return "non_superata", "Manca la voce italiana di Windows: il riconoscimento veloce resta spento."
    fisse = [r for r in rec["radio"] if r.get("codice") and r.get("via") == "windows" and _num(r.get("ms_totale")) is not None]
    if not fisse:
        return "non_provata", "La voce italiana c'è, ma non ho sentito frasi fisse riconosciute da Windows."
    m = _mediana([_num(r["ms_totale"]) for r in fisse])
    if m > 500:
        return "non_superata", "Le frasi fisse hanno impiegato in media %.2f secondi (il limite è mezzo secondo)." % (m / 1000.0)
    return "superata", "Riconoscimento italiano presente, frasi fisse in %.2f secondi." % (m / 1000.0)


def _benzina(rec):
    camp = [s for s in rec["campioni"] if s["c"] is not None and _in_pista(s)]
    if len(camp) < 5:
        return _nd("Pochi dati di benzina in pista.")
    for a, b in zip(camp, camp[1:]):
        if b["c"] - a["c"] > 0.5 and b["t"] - a["t"] < 20:
            return "ko", "La benzina sale mentre si guida."
    if camp[-1]["c"] - camp[0]["c"] > 0.5:
        return "ko", "La benzina sale mentre si guida."
    if camp[0]["c"] - camp[-1]["c"] <= 0.05:
        return "ko", "La benzina non cala mai, anche dopo %d giri." % _giri_in_pista(rec)
    if camp[-1]["c"] < 0:
        return "ko", "La benzina va sotto zero."
    return "ok", ""


def _gomme(rec, lo, hi):
    camp = [s for s in rec["campioni"] if s["tg"] and _in_pista(s) and s["v"] > 60]
    if len(camp) < 5:
        return _nd("Pochi dati di temperatura gomme in pista.")
    camp = camp[len(camp) // 5:]       # il primo giro le gomme sono fredde
    fuori = [s for s in camp if not all(lo <= x <= hi for x in s["tg"])]
    if len(fuori) > 0.2 * len(camp):
        return "ko", "Le gomme sono spesso fuori da %d-%d °C (per esempio %s)." % (lo, hi, ", ".join("%.0f" % x for x in fuori[0]["tg"]))
    return "ok", ""


def _distacchi(rec):
    con_altre = [s for s in rec["campioni"] if (s["n"] or 0) > 1 and _in_pista(s)]
    if len(con_altre) < 5:
        return _nd("Non c'erano altre auto in pista per provare i distacchi.")
    visti = [s for s in con_altre if (s["gd"] or 0) > 0 or (s["gt"] or 0) > 0]
    if len(visti) < 0.2 * len(con_altre):
        return "ko", "Con altre auto in pista i distacchi quasi non arrivano."
    return "ok", ""


def _tempi_giro(rec, giri):
    """Il tempo giro del gioco (ultimo giro letto) e' lo stesso salvato da Simapex (entro 40 ms)."""
    visti = {s["u"] for s in rec["campioni"] if s["u"] and s["u"] > 0}
    salvati = [g.get("tempo_ms") for g in giri if g.get("tempo_ms")]
    if not salvati:
        return _nd("Nessun giro salvato da confrontare.")
    if not visti:
        return "ko", "Il gioco non ha mai dato l'ultimo tempo sul giro."
    senza = [t for t in salvati if not any(abs(t - u) <= 40 for u in visti)]
    if len(senza) > len(salvati) / 3.0 + 0.001:      # un campione ogni 2 s puo' perdere un giro: ne servono 2 su 3
        return "ko", "Il tempo salvato (%s ms) non coincide con quello del gioco." % int(senza[0])
    return "ok", ""


def _settori(giri):
    """b04: i settori letti dal gioco e salvati coi giri sommano il tempo del giro (entro 50 ms). Senza settori salvati non c'e' niente da controllare."""
    male = [g for g in giri if isinstance(g.get("settori"), (list, tuple)) and len(g["settori"]) == 3 and g.get("tempo_ms")
            and abs(sum(g["settori"]) - g["tempo_ms"]) > 50]
    if male:
        return "ko", "I settori salvati (%s ms) non sommano il tempo del giro (%s ms)." % (sum(male[0]["settori"]), int(male[0]["tempo_ms"]))
    return "ok", ""


def controlla_dati_lmu(rec, giri):
    if rec["gioco"] != "LMU":
        return "non_provata", "Non era Le Mans Ultimate."
    if _giri_in_pista(rec) < 4:
        return "non_provata", "Servono almeno 4 giri in pista."
    return _riassumi([_benzina(rec), _gomme(rec, 55, 110), _distacchi(rec), _tempi_giro(rec, giri), _settori(giri)],
                     "Benzina, gomme, distacchi e tempi tornano con il gioco.")


def controlla_dati_acc(rec, giri):
    if rec["gioco"] != "ACC":
        return "non_provata", "Non era ACC."
    if _giri_in_pista(rec) < 4:
        return "non_provata", "Servono almeno 4 giri in pista."
    p = [_benzina(rec), _gomme(rec, 40, 130), _distacchi(rec), _tempi_giro(rec, giri), _settori(giri)]
    cambi = False
    for k, nome in (("tc", "TC"), ("ab", "ABS"), ("mp", "mappa motore")):
        v = [s[k] for s in rec["campioni"] if s[k] is not None]
        cambi = cambi or len(set(v)) > 1
        if any(_num(x) is None or not (0 <= _num(x) <= 30) for x in v):
            p.append(("ko", "Il valore di %s non è plausibile." % nome))
    if not cambi:
        p.append(_nd("Non ho visto cambiare TC, ABS o mappa motore."))
    return _riassumi(p, "Dati di ACC in regola, cambi di TC/ABS/mappa visti.")


def controlla_dati_f1(rec):
    if rec["gioco"] != "F1 25":
        return "non_provata", "Non era F1 25."
    if _giri_in_pista(rec) < 2:
        return "non_provata", "Servono almeno 2 giri in pista."
    p = []
    if rec["f1_pacchetti"] is None:
        p.append(_nd("Non so quanti pacchetti sono arrivati."))
    else:
        p.append(("ok", "") if rec["f1_pacchetti"] > 50 else ("ko", "Dal gioco sono arrivati pochissimi pacchetti (%s)." % rec["f1_pacchetti"]))
    strani = [s for s in rec["campioni"] if s["v"] > 400 or s["v"] < 0 or (s["c"] is not None and not (-0.01 <= s["c"] <= 200))
              or (s["tg"] and any(not (0 <= x <= 250) for x in s["tg"])) or (s["us"] and any(not (0 <= x <= 100) for x in s["us"]))]
    p.append(("ko", "Un valore non è plausibile (velocità %.0f)." % strani[0]["v"]) if strani else ("ok", ""))
    campi = {"gomme": "tg", "pressioni": "pr", "usura": "us", "davanti": "gd", "dietro": "gt", "benzina": "c"}
    inventato = None
    for r in rec["radio"]:
        k = campi.get(r.get("codice"))
        if not k or not r.get("radio") or r.get("tipo") == "errore":
            continue
        prima = [s for s in rec["campioni"] if s["t"] <= _id_t(r) + 1]
        if not prima:
            continue
        mancante = not prima[-1][k] if k in ("tg", "pr", "us") else prima[-1][k] is None
        if mancante and r["radio"] != NON_DATO and re.search(r"\d", r["radio"]):
            inventato = r
            break
    p.append(("ko", "La radio ha detto numeri («%s») per un dato che il gioco non dà." % inventato["radio"][:40]) if inventato else ("ok", ""))
    return _riassumi(p, "Pacchetti ricevuti, valori plausibili, niente numeri inventati.")


def controlla_in_pista(rec):
    if _giri_in_pista(rec) < 3:
        return "non_provata", "Servono almeno 3 giri in pista."
    p = []
    camp = rec["campioni"]
    blocchi, cur = 0, 0
    for s in camp:                     # un rientro vero = almeno 5 campioni (10 s) di fila ai box
        if s["b"]:
            cur += 1
        else:
            blocchi += 1 if cur >= 5 else 0
            cur = 0
    runs = [s["run"] for s in camp if s["run"] is not None]
    if blocchi == 0:
        p.append(_nd("Non sono mai rientrato ai box: il cambio di run non si è visto."))
    elif not runs:
        p.append(("ko", "Il numero del run non è stato registrato."))
    elif len(set(runs)) - 1 < blocchi:
        p.append(("ko", "Sono rientrato ai box %d volte ma il run è cambiato solo %d volte." % (blocchi, len(set(runs)) - 1)))
    dopo = [s for s in camp if s["g"] >= 2 and _in_pista(s)]
    if dopo and not any(s["d"] is not None for s in dopo):
        p.append(("ko", "Il delta non è mai stato calcolato."))
    pista = [s for s in camp if _in_pista(s)]
    buchi = [b["t"] - a["t"] for a, b in zip(pista, pista[1:]) if b["t"] - a["t"] < 60]
    lenti = [x for x in buchi if x > 3.5]
    if buchi and len(lenti) > 0.05 * len(buchi):
        p.append(("ko", "Il ciclo del programma è stato lento %d volte su %d (oltre 3,5 secondi)." % (len(lenti), len(buchi))))
    cpu = [s for s in camp if s["cpu"] is not None]
    if len(cpu) > 5 and cpu[-1]["t"] > cpu[0]["t"]:
        uso = (cpu[-1]["cpu"] - cpu[0]["cpu"]) / (cpu[-1]["t"] - cpu[0]["t"])
        if uso > 0.35:
            p.append(("ko", "Simapex ha usato il %d%% di un processore (il limite è 35%%)." % int(uso * 100)))
    else:
        p.append(_nd("Non ho misurato l'uso del processore."))
    return _riassumi(p, "Run, delta e ritardi del programma in regola.")


def controlla_setup(rec):
    if not rec["setup"]:
        return "non_provata", "Questa sessione non ha creato nessun file di setup."
    for x in rec["setup"]:
        if not x["creato"]:
            return "non_superata", "Il file di setup non è stato creato (%s)." % (x["motivo"] or "motivo sconosciuto")
        if not x["leggibile"]:
            return "non_superata", "Il file di setup creato non si legge."
        if not x["prima_intatto"]:
            return "non_superata", "Il setup di prima è stato toccato."
    return "superata", "File creato, leggibile e setup di prima intatto."


def controlla_telecomando(rec):
    if not rec["tasti"]:
        return "non_provata", "Non è stato premuto nessun tasto del telefono."
    p = []
    senza = [x for x in rec["tasti"] if not x["conferma"]]
    p.append(("ko", "Il tasto «%s» non ha avuto conferma." % senza[0]["codice"]) if senza else ("ok", ""))
    t_liv = [x["t"] for x in rec["tasti"] if x["codice"] in CODICI_LIVELLO]
    if t_liv:
        p.append(("ok", "") if any(abs(l["t"] - t) < 10 for l in rec["livelli"] for t in t_liv) else ("ko", "Il tasto del livello non ha cambiato il livello."))
    seg = [x for x in rec["tasti"] if x["codice"] not in ("fine_run", "rientro", "ripeti") + CODICI_LIVELLO]
    perse = [x for x in seg if not x["salvata"]]
    p.append(("ko", "La segnalazione «%s» non è stata salvata per il Dopo." % perse[0]["codice"]) if perse else ("ok", ""))
    return _riassumi(p, "Tasti ricevuti, confermati e segnalazioni salvate.")


def controlla_telefono(rec):
    ev = rec["telefono"]
    if "lezione_arrivata" in ev and "dopo_letto" in ev:
        return "superata", "Il telefono ha letto il Dopo e la lezione aggiunta dal telefono è arrivata sul PC."
    if "lezione_arrivata" in ev or "dopo_letto" in ev:
        return "non_provata", "Ho visto solo una parte: manca %s." % (
            "la lezione aggiunta dal telefono" if "lezione_arrivata" not in ev else "la lettura del Dopo dal telefono")
    return "non_provata", "Non è arrivato niente dal telefono fuori casa."


def controlla_garage(rec):
    if rec["freno_max"] >= 0.99:
        return "superata", "Freno a fondo letto al 100%."
    if rec["freno_max"] <= 0.0:
        return "non_provata", "Il freno non è mai stato letto: non ho visto frenate."
    return "non_provata", "Non ho visto una frenata a fondo (massimo %d%%)." % int(round(rec["freno_max"] * 100))


def controlla_tutto(rec, giri=None):
    giri = giri if giri is not None else rec.get("giri") or []
    fn = {"x01-01": lambda: controlla_radio(rec), "x01-02": lambda: controlla_voce_it(rec), "x01-03": lambda: controlla_dati_lmu(rec, giri),
          "x01-04": lambda: controlla_dati_acc(rec, giri), "x01-05": lambda: controlla_dati_f1(rec), "x01-06": lambda: controlla_in_pista(rec),
          "x01-07": lambda: controlla_setup(rec), "x01-08": lambda: controlla_telecomando(rec), "x01-09": lambda: controlla_telefono(rec),
          "x01-10": lambda: controlla_garage(rec)}
    out = {}
    for pid in ID_PROVE:
        try:
            e, m = fn[pid]()
        except Exception as ex:      # un controllo rotto non ferma gli altri
            e, m = "non_provata", "Il controllo non è riuscito (%s)." % type(ex).__name__
        out[pid] = {"id": pid, "esito": e, "motivo": m}
    return out


# =========================================================== stato, domande, file
def _vuoto():
    return {"prove": {}, "risposte_viste": [], "chieste": {}, "piste_viste": []}


def carica_stato(cartella):
    try:
        with open(os.path.join(cartella, "prove_verifica.json"), "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            for k, v in _vuoto().items():
                d.setdefault(k, v)
            return d
    except (OSError, ValueError):
        pass
    return _vuoto()


def salva_stato(cartella, d):
    try:
        os.makedirs(cartella, exist_ok=True)
        tmp = os.path.join(cartella, "prove_verifica.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, os.path.join(cartella, "prove_verifica.json"))
    except OSError:
        pass


def _domande_della_prova(pid):
    return DOMANDE.get(pid, []) + ([DOMANDA_F1] if pid == "x01-10" else [])


def _risposta_ok(pid, domanda, risposta):
    for t, _s, ok in _domande_della_prova(pid):
        if domanda[:40] == t[:40]:
            return risposta in ok
    return True


def applica_risposte(stato, risposte):
    """Le risposte di Otto (da pc/prove/verifica/risposte.json). Una risposta negativa riapre la prova: conta da zero, motivo = la risposta."""
    for r in (risposte or {}).get("risposte") or []:
        if not isinstance(r, dict):
            continue
        chiave = "%s|%s|%s" % (r.get("id"), r.get("domanda"), r.get("il"))
        if chiave in stato["risposte_viste"]:
            continue
        stato["risposte_viste"].append(chiave)
        pid = str(r.get("id") or "")
        if pid not in ID_PROVE:
            continue
        st = stato["prove"].setdefault(pid, {"passate": 0, "chiusa": False})
        if not _risposta_ok(pid, str(r.get("domanda") or ""), str(r.get("risposta") or "")):
            st.update(passate=0, chiusa=False, ultimo={"esito": "non_superata", "motivo": "Otto ha risposto «%s» a «%s»." % (r.get("risposta"), r.get("domanda"))})
    del stato["risposte_viste"][:-400]


def _gia_risposta(risposte, pid, testo):
    for r in (risposte or {}).get("risposte") or []:
        if isinstance(r, dict) and r.get("id") == pid and str(r.get("domanda") or "")[:40] == testo[:40]:
            return True
    return False


def scegli_domande(rec, esiti, stato, risposte):
    """Al massimo 3 domande, solo dove servono e mai una gia' risposta."""
    out = []
    pista_nome = rec.get("nome_pista") or rec.get("pista") or ""

    def aggiungi(pid, t, scelte):
        if len(out) >= MAX_DOMANDE or _gia_risposta(risposte, pid, t):
            return
        k = "%s|%s" % (pid, t)
        if stato["chieste"].get(k, RIPROPONI_DOPO) < RIPROPONI_DOPO:
            return                        # chiesta da poco: si aspetta
        stato["chieste"][k] = 0
        out.append({"id": pid, "testo": t, "scelte": scelte})

    e = {k: v["esito"] for k, v in esiti.items()}
    if rec["gioco"] == "LMU" and _giri_in_pista(rec) >= 3 and (rec["avvisi"] or rec["radio"]):      # Otto ha sentito la radio
        for t, s, _ in DOMANDE["x01-01"]:
            aggiungi("x01-01", t, s)
    if rec["gioco"] == "LMU" and e["x01-03"] != "non_provata" and pista_nome and rec["pista"] not in stato["piste_viste"]:
        t, s, _ = DOMANDE["x01-03"][0]
        aggiungi("x01-03", "%s (%s)" % (t, pista_nome), s)
    if e["x01-06"] in ("superata", "non_superata"):
        t, s, _ = DOMANDE["x01-06"][0]
        aggiungi("x01-06", t, s)
    if any(x["creato"] for x in rec["setup"]):
        t, s, _ = DOMANDE["x01-07"][0]
        aggiungi("x01-07", t, s)
    if rec["tasti"]:
        t, s, _ = DOMANDE["x01-08"][0]
        aggiungi("x01-08", t, s)
    if rec["garage"]:
        t, s, _ = DOMANDA_F1 if rec["gioco"] == "F1 25" else DOMANDE["x01-10"][0]
        aggiungi("x01-10", t, s)
    return out


def verifica_sessione(rec, giri, versione, stato, risposte):
    """Il controllo completo di una sessione chiusa. Aggiorna `stato` e ritorna il file da scrivere (dict) o None se non c'e' niente."""
    t0 = time.time()
    if not rec or not rec.get("campioni"):
        return None
    rec = dict(rec, giri=list(giri or []))
    applica_risposte(stato, risposte)
    for k in list(stato["chieste"]):
        stato["chieste"][k] += 1
    esiti = controlla_tutto(rec, rec["giri"])
    domande = scegli_domande(rec, esiti, stato, risposte)
    if rec["gioco"] == "LMU" and rec["pista"] and rec["pista"] not in stato["piste_viste"] and any(d["id"] == "x01-03" for d in domande):
        stato["piste_viste"].append(rec["pista"])
    righe, chiuse, da_fare = [], [], []
    for pid in ID_PROVE:
        x = esiti[pid]
        st = stato["prove"].setdefault(pid, {"passate": 0, "chiusa": False})
        if st.get("chiusa"):
            chiuse.append(pid)
            continue
        if x["esito"] == "superata":
            st["passate"] = st.get("passate", 0) + 1
            if st["passate"] >= PASSATE_PER_CHIUDERE:
                st["chiusa"] = True
                chiuse.append(pid)
                x = dict(x, motivo=x["motivo"] + " Chiusa: superata %d volte." % st["passate"])
        elif x["esito"] == "non_superata":
            st["passate"] = 0
        if x["esito"] != "non_provata":
            st["ultimo"] = {"esito": x["esito"], "motivo": x["motivo"]}
        righe.append(x)
    if esiti["x01-02"]["esito"] == "non_superata" and rec["win_it"] is False:
        da_fare.append({"id": "x01-02-voce-italiana", "testo": "Aggiungi la voce italiana in Windows (Impostazioni › Ora e lingua › Voce)."})
    sid = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(rec["inizio"]))
    f = {"sessione": sid, "versione": versione, "gioco": rec["gioco"], "prove": righe, "domande": domande, "chiuse": chiuse}
    if da_fare:
        f["da_fare"] = da_fare
    f["calcolo_ms"] = int((time.time() - t0) * 1000)
    return f


def scrivi_locale(cartella, f):
    """Copia sul PC in attesa dell'invio (`verifica_prove/<sessione>.json`)."""
    d = os.path.join(cartella, "verifica_prove")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f["sessione"] + ".json"), "w", encoding="utf-8") as h:
        json.dump(f, h, ensure_ascii=False, indent=1)


def da_inviare(cartella):
    """[(nome file, testo)] dei file locali non ancora inviati."""
    d = os.path.join(cartella, "verifica_prove")
    out = []
    try:
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                with open(os.path.join(d, n), "r", encoding="utf-8") as h:
                    out.append((n, h.read()))
    except OSError:
        pass
    return out


def segna_inviato(cartella, nome):
    try:
        os.replace(os.path.join(cartella, "verifica_prove", nome), os.path.join(cartella, "verifica_prove", nome + ".inviato"))
    except OSError:
        pass
