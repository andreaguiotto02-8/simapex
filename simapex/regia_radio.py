# -*- coding: utf-8 -*-
"""Regia della radio (r01, 21/12/2026): UNICO posto che decide se e quando dire un avviso spontaneo.

Prima ogni avviso lo decideva la finestra (web/app.js, ~37 punti), che dietro al gioco può rallentare: in una sessione fino a 84 avvisi.
Ora la finestra PROPONE (POST /api/radio-evento) e dice solo quello che il programma le rimanda (campo «radio_regia» di /api/stato).
La regia gira leggera: usa solo lo stato che il programma legge già (freno, sterzo, velocità, giri), niente letture in più dal gioco, niente IA.

Evento = {tipo, priorita, testo (max 8 parole), chiave, valore}. COSA dire da soli lo decide radio_auto (k03); qui si decide solo QUANDO.
Priorità: 1 bandiere/penalità/track limits · 2 benzina e box · 3 minuti e ultimo giro · 4 distacchi in gara · 5 giro migliore.

Regole fisse (k03, 27/12/2026):
- al massimo UN avviso per giro (eccezione: priorità 1, le bandiere);
- solo sui rettilinei: velocità alta (da 100 km/h), sterzo quasi dritto, mai mentre frena e mai poco prima di una staccata; da fermo o ai box
  gli avvisi spontanei non si dicono (si dicono solo le risposte a Otto e le sue richieste); l'avviso aspetta il rettilineo o scade (priorità 1 «subito», es. spotter, passa);
- la stessa chiave non si ripete finché il dato (valore) non cambia;
- un avviso più vecchio di 20 secondi si butta;
- testi spontanei al massimo 8 parole.
Livelli: MUTO (solo priorità 1, e la 2 solo se la benzina finisce prima della fine), ESSENZIALE e COACH (uguali: tutto quello che radio_auto propone; nessun consiglio di guida).
Le risposte alle domande del pilota NON passano da qui."""
import re
import threading
import time

LIVELLI = ("muto", "essenziale", "coach")
PREDEFINITO = "essenziale"
MAX_PAROLE = 8             # k03: una frase corta
MAX_PAROLE_RICHIESTA = 12  # le risposte a Otto e le conferme possono essere un po' più lunghe
SCADE_S = 20.0            # un avviso più vecchio si butta
FRENO_MAX = 0.05          # sopra questo freno non si parla
STERZO_MAX = 0.06         # sopra questo sterzo (valore assoluto) non è un rettilineo (k03: era 0,12)
RETTILINEO_KMH = 100.0    # k03: un avviso spontaneo solo a velocità alta
DRITTO_S = 1.0            # rettilineo da almeno un secondo
STACCATA_S = 3.0          # una staccata tra meno di 3 secondi: aspetta
PAUSA_S = 6.0             # tra due avvisi (salvo priorità 1)
OBLIO_S = 600.0           # dopo tanto tempo lo stesso dato può essere detto di nuovo
MAX_CODA = 8
SALITA_L = 0.5            # d01: la benzina sale di piu' di tanto = rifornimento (o dato nuovo): gli avvisi benzina vecchi non valgono piu'
FERMO_KMH = 5.0           # d01: da fermo / ai box mai avvisi benzina
BENZINA = re.compile(r"^(carb\d|save)")

# da vecchio livello del tutor a livello della regia
DA_TUTOR = {"meno": "essenziale", "minima": "essenziale", "normale": "essenziale", "piu": "coach", "più": "coach", "alta": "coach"}
# parole a voce
PAROLE_LIVELLO = {"muto": "Ok, muto. Ti dico solo le cose di sicurezza.", "essenziale": "Ok, essenziale. Solo le cose importanti.",
                  "coach": "Ok, coach. Ti parlo di più, al massimo una frase per giro."}


DALLA_FINESTRA = re.compile(r"^(spot|spotl|promessa)$")


def dalla_finestra_ok(ev):
    """k03: la finestra può proporre solo lo spotter (macchina di fianco) e le promesse fatte a voce («ti avviso quando...»)."""
    return isinstance(ev, dict) and bool(DALLA_FINESTRA.match(str(ev.get("chiave") or "")))


def livello_valido(x):
    x = str(x or "").strip().lower()
    return x if x in LIVELLI else None


def accorcia(testo, massimo=MAX_PAROLE):
    """Al massimo `massimo` parole: taglia alla prima pausa utile (virgola, due punti, punto) se c'è, altrimenti secco."""
    t = re.sub(r"\s+", " ", str(testo or "")).strip()
    parole = t.split(" ")
    if len(parole) <= massimo:
        return t
    for m in range(massimo, 3, -1):
        if re.search(r"[.!?;:,]$", parole[m - 1]):
            return re.sub(r"[;:,]$", ".", " ".join(parole[:m]))
    r = " ".join(parole[:massimo]).rstrip(",;:")
    return r if re.search(r"[.!?]$", r) else r + "."


class Regia:
    def __init__(self, livello=PREDEFINITO, ora=time.time, salva=None, silenzioso=None):
        self.livello = livello_valido(livello) or PREDEFINITO
        self.ora = ora
        self._salva = salva or (lambda l: None)          # ricorda il livello nelle impostazioni
        self._silenzioso = silenzioso or (lambda: False)  # tasto «Silenzioso»: niente di niente
        self._lock = threading.Lock()
        self.coda = []
        self.msg = None                 # ultimo avviso da dire: {"id", "testo", "grave", "chiave", "priorita"}
        self.ultimi = {}                # chiave -> (valore, ora)
        self.per_giro = {}              # (sessione, giro) -> avvisi già detti
        self.ultimo_t = 0.0
        self.dritto_da = None
        self.n_detti = 0
        self.n_scartati = 0
        self.motivi = {}                # perché si è scartato (per il registro)
        self._sess_prev = None          # d01: sessione e benzina dell'ultimo tick (per riconoscere cambio sessione e rifornimento)
        self._carb_prev = None
        self.osserva = None             # y01: funzione (tipo, dati) per il controllo delle prove; non decide niente

    # ---- livello ----
    def imposta_livello(self, livello):
        liv = livello_valido(livello)
        if not liv:
            return False
        with self._lock:
            prima, self.livello = self.livello, liv
            if prima != liv and self.osserva:
                try:
                    self.osserva("livello", {"da": prima, "a": liv})
                except Exception:
                    pass
            if liv == "muto":
                self.coda = [e for e in self.coda if self._passa_livello(e)]
        try:
            self._salva(liv)
        except Exception:
            pass
        return True

    def imposta_da_tutor(self, livello_tutor):
        """Mappa i vecchi livelli: «parla meno» e normale = essenziale, «parla di più» = coach."""
        return self.imposta_livello(DA_TUTOR.get(livello_tutor))

    def _passa_livello(self, e):
        p = e["priorita"]
        if e.get("richiesto"):
            return True
        if self.livello == "muto":
            return p == 1 or (p == 2 and bool(e.get("ko")))
        return p <= 4 or (p == 5 and bool(e.get("migliore")))      # k03: niente più consigli di guida (priorità 6); il tempo del giro solo se è un migliore vero

    def _scarta(self, motivo):
        self.n_scartati += 1
        self.motivi[motivo] = self.motivi.get(motivo, 0) + 1
        return False

    # ---- proposte ----
    def proponi(self, ev, ora=None):
        """Mette un avviso in coda se il livello lo permette. True se è in coda. Non parla: parla tick() al momento giusto."""
        t = self.ora() if ora is None else ora
        try:
            p = int(ev.get("priorita", 6))
        except (TypeError, ValueError):
            p = 6
        testo = re.sub(r"\s+", " ", str(ev.get("testo") or "")).strip()
        if not testo:
            return False
        e = {"tipo": str(ev.get("tipo") or "avviso")[:30], "priorita": min(6, max(1, p)), "testo": accorcia(testo, MAX_PAROLE_RICHIESTA if ev.get("richiesto") else MAX_PAROLE),
             "chiave": str(ev.get("chiave") or ev.get("tipo") or testo)[:40], "valore": ev.get("valore", None),
             "subito": bool(ev.get("subito")), "richiesto": bool(ev.get("richiesto")), "ko": bool(ev.get("ko")),
             "migliore": bool(ev.get("migliore")), "t": t}
        if e["valore"] is None:
            e["valore"] = e["testo"]
        with self._lock:
            if self._silenzioso():
                return self._scarta("silenzioso")
            if not self._passa_livello(e):
                return self._scarta("livello")
            u = self.ultimi.get(e["chiave"])
            if u and u[0] == e["valore"] and t - u[1] < OBLIO_S:
                return self._scarta("ripetuto")
            for x in self.coda:                      # stessa chiave già in attesa: resta l'ultima
                if x["chiave"] == e["chiave"]:
                    self.coda.remove(x)
                    break
            if e["subito"] and e["priorita"] == 1:      # spotter e simili: niente attesa del rettilineo, parte subito
                self._dici(e, None, t)
                return True
            self.coda.append(e)
            self.coda.sort(key=lambda x: (x["priorita"], x["t"]))
            del self.coda[MAX_CODA:]
        return True

    # ---- il momento giusto ----
    def _libero(self, st, t, richiesto=False):
        """Vero se si può parlare. Spontaneo: solo rettilineo vero (velocità alta, sterzo quasi dritto, niente freno, nessuna staccata tra pochissimo, da almeno un secondo).
        Richiesto da Otto (risposta, conferma): anche da fermo o ai box."""
        fermo = bool(st.get("in_box")) or (st.get("velocita") or 0) < 25
        if fermo:
            self.dritto_da = None
            return bool(richiesto)
        if (st.get("freno") or 0) > FRENO_MAX or abs(st.get("sterzo") or 0) >= STERZO_MAX:
            self.dritto_da = None
            return False
        s = st.get("staccate")
        if s and st.get("pos_norm") is not None and s.get("pos") and s.get("lung"):
            v = (st.get("velocita") or 0) / 3.6
            if any(((p - st["pos_norm"]) % 1) * s["lung"] < v * STACCATA_S for p in s["pos"]):
                self.dritto_da = None
                return False
        if self.dritto_da is None:
            self.dritto_da = t
        if (st.get("velocita") or 0) < RETTILINEO_KMH and not richiesto:
            return False
        return t - self.dritto_da >= DRITTO_S

    def _chiave_giro(self, st):
        return (st.get("sessione"), st.get("giri_completati") or 0)

    @staticmethod
    def _e_benzina(e):
        return bool(BENZINA.match(e["chiave"])) or (e["chiave"].startswith("boxcall") and bool(re.search(r"carburante|benzina", e["testo"], re.I)))

    def _guardia_benzina(self, st, t):
        """d01 (23/12): a ogni cambio di sessione e ogni volta che la benzina SALE (rifornimento) gli avvisi benzina si azzerano;
        da fermo o ai box non se ne dicono (il 22/12 «Benzina per un giro: box adesso» a inizio gara con 87 litri)."""
        sess, carb = st.get("sessione"), st.get("carburante")
        carb = carb if isinstance(carb, (int, float)) and not isinstance(carb, bool) else None
        cambio = self._sess_prev is not None and sess != self._sess_prev
        sale = carb is not None and self._carb_prev is not None and carb > self._carb_prev + SALITA_L
        self._sess_prev = sess
        if carb is not None:
            self._carb_prev = carb
        if cambio or sale:
            for k in [k for k in self.ultimi if BENZINA.match(k)]:
                del self.ultimi[k]
        fermo = bool(st.get("in_box")) or (st.get("velocita") or 0) < FERMO_KMH
        if cambio or sale or fermo:
            for e in [x for x in self.coda if self._e_benzina(x)]:
                self.coda.remove(e)
                self._scarta("benzina_vecchia" if (cambio or sale) else "benzina_ferma")

    def tick(self, st, ora=None):
        """Da chiamare a ogni /api/stato (già letto: nessun costo). Dice al massimo un avviso; ritorna l'evento detto o None."""
        t = self.ora() if ora is None else ora
        with self._lock:
            for e in [x for x in self.coda if t - x["t"] > SCADE_S]:
                self.coda.remove(e)
                self._scarta("scaduto")
            self._guardia_benzina(st, t)
            libero = self._libero(st, t)          # sempre, così «da quanto è dritto» è vero anche quando la coda era vuota
            libero_r = self._libero(st, t, True)
            if not self.coda or self._silenzioso():
                return None
            gk = self._chiave_giro(st)
            for e in list(self.coda):
                if not e["richiesto"] and e["priorita"] > 1 and self.per_giro.get(gk, 0) >= 1:
                    continue                                        # un solo avviso per giro
                if e["priorita"] > 1 and not e["richiesto"] and t - self.ultimo_t < PAUSA_S:
                    continue
                if not ((libero_r if e["richiesto"] else libero) or (e["priorita"] == 1 and e["subito"])):
                    continue                                        # aspetta il rettilineo (o scade)
                self.coda.remove(e)
                ev = self._dici(e, gk, t)
                if self.osserva:
                    try:
                        self.osserva("avviso", {"ev": e, "st": st})
                    except Exception:
                        pass
                return ev
        return None

    def _dici(self, e, gk, t):
        self.ultimi[e["chiave"]] = (e["valore"], t)
        if not e["richiesto"] and gk is not None:
            self.per_giro[gk] = self.per_giro.get(gk, 0) + 1
            if len(self.per_giro) > 400:
                self.per_giro = {k: v for k, v in list(self.per_giro.items())[-100:]}
        self.ultimo_t = t
        self.n_detti += 1
        self.msg = {"id": int(t * 1000), "testo": e["testo"], "grave": e["priorita"] <= 2, "chiave": e["chiave"], "priorita": e["priorita"]}
        return e

    def stato(self):
        return {"livello": self.livello, "in_coda": len(self.coda), "detti": self.n_detti, "scartati": self.n_scartati, "motivi": dict(self.motivi)}
