# -*- coding: utf-8 -*-
"""k03 (27/12/2026): la radio dell'ingegnere RIFATTA. Qui si decide COSA dire da soli; QUANDO lo decide la regia (regia_radio).

Parla da sola SOLO per:
  - benzina: a 5 e a 2 giri dalla fine del carburante, o se non arrivi al traguardo;
  - bandiere (gialla, blu, safety car), penalità e track limits vicini alla penalità;
  - distacchi davanti/dietro, SOLO in gara: quando cambiano di oltre mezzo secondo o ogni 3 giri;
  - nuovo giro migliore VERO (mai giro di uscita o di rientro, mai il primo giro, mai se è oltre il 102% del migliore);
  - finestra box, ultimi 5 e 2 minuti, ultimo giro.
Per sessione: prove libere quasi muta (solo benzina e bandiere); qualifica = giro migliore vero + minuti rimasti; gara = tutto.
Il resto: zitta. Risponde solo quando Otto parla (risposte_radio). Niente riassunti di run, complimenti, consigli di guida, appunti letti.

Solo confronti di numeri già letti dal ciclo normale: niente lettura in più dal gioco, niente rete, niente IA.
Ogni dato che manca o è strano = nessun avviso, mai un errore."""
from . import box_radio

SOGLIA_DISTACCO_MS = 500          # il distacco cambia di oltre mezzo secondo: si dice
OGNI_GIRI = 3                     # oppure ogni 3 giri
SAVE_OGNI_GIRI = 5                # «la benzina non basta» si ripete dopo 5 giri, o subito se manca un giro in più
GIRI_BENZINA = (5, 2)             # a 5 e a 2 giri dalla fine del carburante
MINUTI = (300, 120)               # ultimi 5 e 2 minuti
LIMITE_MIGLIORE = 1.02            # un «nuovo migliore» oltre il 102% del migliore noto è un dato sballato
GIRO_MAX_MS = 36000000

PROVE, QUALIFICA, GARA = "prove", "qualifica", "gara"
TIPI_PROVE = ("carb", "save", "bg", "bb", "sc", "pen", "tl")
TIPI_QUALIFICA = ("giro_migliore", "tr")


def tipo_sessione(st):
    s = st.get("sessione")
    return GARA if s == 2 else QUALIFICA if s in (1, 3) else PROVE


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _ms(x):
    x = _num(x)
    return x if x and 0 < x < GIRO_MAX_MS else None


def _min_voce(s):
    m = int(round(s / 60.0))
    return "%d minut%s" % (m, "o" if m == 1 else "i")


def _sec(ms):
    return ("%.1f" % (ms / 1000.0)).replace(".", ",")


class Spontanea:
    """Un oggetto per l'app. `valuta(st)` guarda lo stato di ora e ritorna gli eventi (dizionari per Regia.proponi) da mettere in coda."""

    def __init__(self):
        self._chiave = None
        self._reset()

    def _reset(self):
        self.gc = None
        self.giro_box = False     # nel giro in corso si è passati dai box (uscita o rientro): non vale per il «migliore»
        self.nuovo_giro = False
        self.giri = []            # tempi dei giri veri della sessione (esclusi uscita, rientro, annullati)
        self.benz_detti = set()
        self.save_detto = None    # (giro, giri che mancano) dell'ultimo «non basta»
        self.carb_prev = None
        self.band = None
        self.sc = None
        self.pen = None
        self.taglio = None
        self.tr = None
        self.dist = None          # (davanti, dietro, giro) dell'ultima volta che si sono detti
        self.finestra = None

    # ---- pezzi ----
    def _benzina(self, st, gc, fermo):
        out = []
        carb = _num(st.get("carburante"))
        if carb is not None and self.carb_prev is not None and carb > self.carb_prev + 0.5:
            self.benz_detti.clear()                 # rifornimento: i giri di benzina ripartono da capo
            self.save_detto = None
        if carb is not None:
            self.carb_prev = carb
        if fermo:
            return out
        from . import risposte_radio as rr
        giri = rr.giri_di_benzina(st)
        margine = rr.margine_benzina(st)
        if giri is None:
            return out
        for n in GIRI_BENZINA:
            if giri <= n and n not in self.benz_detti:
                self.benz_detti.update(m for m in GIRI_BENZINA if m >= n)      # se parto già sotto i 2 non dico anche i 5
                if margine is not None and margine >= 1:
                    break                           # la gara finisce prima della benzina: niente allarmi
                g = max(1, int(giri))
                quanti = "un giro" if g == 1 else "%d giri" % g
                t = "Benzina per %s: box adesso." % quanti if n <= 2 else "Benzina per %s." % quanti
                out.append({"tipo": "carb", "priorita": 2, "chiave": "carb%d" % n, "testo": t, "valore": "%d|%s" % (n, gc),
                            "ko": bool(margine is not None and margine < 0)})
                break
        if margine is not None and margine < 0 and giri > GIRI_BENZINA[1]:
            u = self.save_detto
            if u is not None and gc is not None and gc - u[0] < SAVE_OGNI_GIRI and abs(margine) < u[1] + 1:
                return out                          # già detto da poco e non è peggiorato di un giro
            self.save_detto = (gc if gc is not None else 0, abs(margine))
            out.append({"tipo": "save", "priorita": 2, "chiave": "save", "ko": True,
                        "testo": "Benzina non basta: mancano %s giri." % _sec(abs(margine) * 1000), "valore": "save|%d" % int(abs(margine))})
        return out

    def _bandiere(self, st):
        out = []
        b = st.get("bandiera") if isinstance(st.get("bandiera"), str) else None
        if b != self.band:
            if b == "gialla":
                out.append({"tipo": "bg", "priorita": 1, "chiave": "bg", "testo": "Bandiera gialla: rallenta.", "valore": "bg|%s" % st.get("giri_completati")})
            elif b == "blu":
                out.append({"tipo": "bb", "priorita": 1, "chiave": "bb", "testo": "Bandiera blu: lascia passare.", "valore": "bb|%s" % st.get("giri_completati")})
            self.band = b
        sc = st.get("safety_car") or None
        if sc != self.sc:
            if sc:
                virt = isinstance(sc, str) and "virtual" in sc
                out.append({"tipo": "sc", "priorita": 1, "chiave": "sc", "testo": "Safety car virtuale." if virt else "Safety car in pista.", "valore": "sc|%s" % sc})
            self.sc = sc
        return out

    def _penalita(self, st):
        out = []
        pen = 1 if st.get("penalita") else 0
        if pen and not self.pen:
            t = "Penalità per track limits." if st.get("penalita_taglio") else "Hai una penalità."
            out.append({"tipo": "pen", "priorita": 1, "chiave": "pen", "testo": t, "valore": "pen|%s" % st.get("giri_completati")})
        self.pen = pen
        n = _num(st.get("avvisi_taglio"))
        if n is not None:
            if self.taglio is not None and n > self.taglio and not pen:
                t = "Track limits: un altro e prendi la penalità." if n == 2 else "Track limits: attenzione, avviso %d." % int(n)
                out.append({"tipo": "tl", "priorita": 1, "chiave": "tl", "testo": t, "valore": "tl|%d" % n})
            self.taglio = n
        return out

    def _tempo(self, st, gc, tipo):
        out = []
        tr = _num(st.get("tempo_rimasto_s"))
        if tr is not None and tr > 0:
            if self.tr is not None:
                for m in MINUTI:
                    if self.tr > m >= tr:
                        out.append({"tipo": "tr", "priorita": 3, "chiave": "tr%d" % m, "testo": "Mancano %s." % _min_voce(m), "valore": "tr%d" % m})
            self.tr = tr
        if tipo == GARA and self.nuovo_giro:
            tot = _num(st.get("giri_totali"))
            if tot and tot < 1000 and gc is not None and int(tot) - gc == 1:
                out.append({"tipo": "ultimo", "priorita": 3, "chiave": "ultimo", "testo": "Ultimo giro.", "valore": "ultimo|%s" % gc})
        return out

    def _finestra(self, st, gc):
        f = st.get("finestra_sosta")
        if not isinstance(f, dict) or gc is None or not self.nuovo_giro:
            return []
        ideale = _num(f.get("giro_ideale"))
        if ideale and gc + 1 == int(ideale) and self.finestra != ideale:
            self.finestra = ideale
            return [{"tipo": "finestra", "priorita": 2, "chiave": "finestra", "testo": "Finestra box aperta: rientra questo giro.", "valore": "finestra|%d" % int(ideale)}]
        return []

    def _distacchi(self, st, gc):
        if not self.nuovo_giro or gc is None or gc < 1:
            return []
        v = []
        for k in ("davanti", "dietro"):
            x = _num(st.get("distacco_%s_ms" % k))
            x = x if x is not None else _num(st.get("gap_lmu_%s_ms" % k))
            v.append(x if x and x > 0 else None)
        dav, die = v
        if dav is None and die is None:
            return []
        u = self.dist
        cambia = u is None or gc - u[2] >= OGNI_GIRI
        if not cambia:
            for ora, prima in ((dav, u[0]), (die, u[1])):
                if (ora is None) != (prima is None) or (ora is not None and abs(ora - prima) > SOGLIA_DISTACCO_MS):
                    cambia = True
        if not cambia:
            return []
        self.dist = (dav, die, gc)
        parti = (["davanti %s" % _sec(dav)] if dav is not None else []) + (["dietro %s" % _sec(die)] if die is not None else [])
        t = ", ".join(parti)
        return [{"tipo": "dist", "priorita": 4, "chiave": "dist", "testo": t[0].upper() + t[1:] + " secondi.", "valore": "dist|%d" % gc}]

    def _giro_chiuso(self, st, in_box):
        """Un giro appena chiuso. Ritorna l'evento «giro migliore» solo se è VERO."""
        ult = _ms(st.get("ultimo_giro_ms"))
        vero = ult is not None and not self.giro_box and not in_box and st.get("giro_valido") is not False
        self.giro_box = in_box                      # se il giro nuovo comincia ai box è di uscita
        if not vero:
            return []
        prima = list(self.giri)
        self.giri.append(ult)
        if not prima:
            return []                               # il primo giro vero della sessione non è un «nuovo» migliore
        migliore = min(prima)
        if ult >= migliore:
            return []
        noto = _ms(st.get("miglior_giro_ms"))       # il migliore del gioco, se c'è: oltre il suo 102% il tempo è sballato
        if ult > migliore * LIMITE_MIGLIORE or (noto and ult > noto * LIMITE_MIGLIORE):
            return []
        return [{"tipo": "giro_migliore", "priorita": 5, "chiave": "giro_migliore", "migliore": True,
                 "testo": "Giro migliore: %s." % box_radio.tempo_voce(ult), "valore": "gm|%d" % ult}]

    # ---- ingresso ----
    def valuta(self, st):
        try:
            return self._valuta(st or {})
        except Exception:
            return []                               # un dato strano non deve mai rompere niente

    def _valuta(self, st):
        if not st.get("collegato") or st.get("stato_codice") not in (None, 2):
            return []
        chiave = (st.get("gioco"), st.get("auto"), st.get("pista"), st.get("sessione"))
        if chiave != self._chiave:
            self._chiave = chiave
            self._reset()
        tipo = tipo_sessione(st)
        gc = st.get("giri_completati") if isinstance(st.get("giri_completati"), int) else None
        in_box = bool(st.get("in_box"))
        fermo = in_box or (_num(st.get("velocita")) or 0) < 25
        self.nuovo_giro = self.gc is not None and gc is not None and gc > self.gc
        eventi = []
        if self.nuovo_giro:
            eventi += self._giro_chiuso(st, in_box)
        elif in_box:
            self.giro_box = True
        if gc is not None:
            self.gc = gc
        eventi += self._benzina(st, gc, fermo)
        if tipo == GARA:
            eventi += self._tempo(st, gc, tipo) + self._bandiere(st) + self._penalita(st) + self._finestra(st, gc) + self._distacchi(st, gc)
        elif tipo == QUALIFICA:
            eventi = [e for e in eventi + self._tempo(st, gc, tipo) if e["tipo"] in TIPI_QUALIFICA]
        else:
            eventi = [e for e in eventi + self._bandiere(st) + self._penalita(st) if e["tipo"] in TIPI_PROVE]
        return eventi
