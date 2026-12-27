# -*- coding: utf-8 -*-
"""Misure di ogni giro (staccate, centro curva, uscita) per il corso e per la radio dell'ingegnere.
Durante il giro si tengono solo pochi numeri in memoria; i conti si fanno una volta, a fine giro."""
import json
import os
import time

from . import acc_estesi, consigli_live, lmu_estesi
from .stile import ruota_bloccata

TENUTI = 300
RUOTE = ["anteriore sinistra", "anteriore destra", "posteriore sinistra", "posteriore destra"]


def _mediana(v):
    s = sorted(v)
    return s[len(s) // 2] if s else None


def _dietro_su_davanti(w):
    if not w or len(w) != 4:
        return None
    try:
        a, p = abs(w[0]) + abs(w[1]), abs(w[2]) + abs(w[3])
    except TypeError:
        return None
    return p / a if a > 20 else None


def frenate(campioni):
    """campioni: (posizione 0..1, velocità, freno, gas, rapporto ruote dietro/davanti o None, ruota bloccata o None).
    Una voce per ogni staccata vera: dove inizia, velocità minima, dove si torna a tutto gas, pattinamento, blocco."""
    rapporti = [c[4] for c in campioni if c[4] and c[2] < 0.05 and c[3] < 0.4 and c[1] > 80]
    base = _mediana(rapporti) or _mediana([c[4] for c in campioni if c[4]])
    inizi, premuto = [], False
    for i, c in enumerate(campioni):
        if not premuto and c[2] > 0.25 and c[1] > 80:
            premuto = True
            if not inizi or (c[0] - campioni[inizi[-1]][0]) > 0.012:
                inizi.append(i)
        elif premuto and c[2] < 0.08:
            premuto = False
    out = []
    for n, i in enumerate(inizi):
        fine = inizi[n + 1] if n + 1 < len(inizi) else len(campioni)
        tratto = campioni[i:fine]
        # centro curva: velocità minima prima di tornare a tutto gas
        m, vmin = 0, tratto[0][1]
        for k, c in enumerate(tratto):
            if c[1] < vmin:
                m, vmin = k, c[1]
            if k > m and c[3] > 0.9 and c[2] < 0.05:
                break
        if tratto[0][1] - vmin < 25:      # un tocco di freno non è una staccata
            continue
        pieno, pattina, blocco = None, 0, None
        for k in range(m, len(tratto)):
            c = tratto[k]
            if pieno is None and c[3] >= 0.9:
                pieno = c[0]
            if base and c[4] and c[3] > 0.5 and c[1] > 40 and c[4] > base * 1.08:
                pattina += 1
            if c[0] - tratto[m][0] > 0.04:
                break
        for c in tratto[:m + 1]:
            if c[5] is not None:
                blocco = c[5]
                break
        out.append({"pos": round(tratto[0][0], 4), "vin": round(tratto[0][1]), "vmin": round(vmin),
                    "gas": None if pieno is None else round(pieno, 4), "pattina": pattina >= 3, "blocco": blocco})
    return out


def stessa(a, giro, lung):
    """La staccata del giro nello stesso punto di a (entro 150 m), o None."""
    vicine = [(abs(b["pos"] - a["pos"]) * lung, b) for b in giro.get("frenate") or []]
    vicine = [x for x in vicine if x[0] <= 150]
    return min(vicine, key=lambda x: x[0])[1] if vicine else None


MAX_METRI, MAX_PIANO, MAX_GAS = 100, 45, 150      # oltre questi scarti dal giro migliore la frase non si dice


def _m(metri):
    return int(5 * round(metri / 5.0))


def problemi(giro, rif):
    """Cose concrete da correggere in questo giro rispetto al giro di riferimento. Ordinate dalla più importante.
    Senza lunghezza della pista o senza riferimento si dicono solo blocchi e pattinamenti (misurati nel giro)."""
    lung = giro.get("lung")
    out = []
    mie = giro.get("frenate") or []
    base = (rif or {}).get("frenate") or []
    for i, f in enumerate(mie):
        r, n = None, i + 1
        if rif and lung and rif is not giro:
            r = stessa(f, rif, lung)
            if r is not None:
                n = base.index(r) + 1      # la numerazione è quella del giro di riferimento: resta uguale giro dopo giro
        if f.get("blocco") is not None:
            out.append({"k": "blocco%d" % n, "n": n, "peso": 60,
                        "testo": "Frenata %d: blocchi %s%s. Premi un po' meno sul finale." % (n, "l'" if f["blocco"] < 2 else "la ", RUOTE[f["blocco"]])})
        if f.get("pattina"):
            out.append({"k": "pattina%d" % n, "n": n, "peso": 55,
                        "testo": "Uscita curva %d: le ruote dietro pattinano. Apri il gas più piano o alza il TC di uno dal volante." % n})
        if r is None:
            continue
        prima = (r["pos"] - f["pos"]) * lung            # positivo: freni prima del riferimento
        lento = r["vmin"] - f["vmin"]                   # positivo: più piano a centro curva
        if abs(prima) > MAX_METRI or lento > MAX_PIANO:      # 21/12: «106 all'ora più piano» o «145 metri troppo tardi» sono un giro sbagliato (uscita di pista, curva ritrovata male), non un consiglio
            continue
        if prima >= 12:
            out.append({"k": "presto%d" % n, "n": n, "peso": 20 + prima,
                        "testo": "Frenata %d: %d metri troppo presto. Frena %d metri più tardi." % (n, _m(prima), max(5, _m(prima * 0.6)))})
        elif prima <= -12 and lento >= 4:
            out.append({"k": "tardi%d" % n, "n": n, "peso": 25 - prima,
                        "testo": "Frenata %d: %d metri troppo tardi, perdi %d all'ora in curva. Anticipa di %d metri." % (n, _m(-prima), lento, max(5, _m(-prima)))})
        elif lento >= 7:
            out.append({"k": "lento%d" % n, "n": n, "peso": 20 + lento * 3,
                        "testo": "Curva %d: %d all'ora più piano del tuo migliore. Rilascia il freno più dolcemente." % (n, lento)})
        if f.get("gas") is not None and r.get("gas") is not None:
            dopo = (f["gas"] - r["gas"]) * lung
            if 20 <= dopo <= MAX_GAS:
                out.append({"k": "gas%d" % n, "n": n, "peso": 15 + dopo * 0.8,
                            "testo": "Uscita curva %d: tutto gas %d metri in ritardo. Raddrizza prima e apri." % (n, _m(dopo))})
    out.sort(key=lambda p: -p["peso"])
    return out


def _sovrapposizione(camp):
    """Quota del giro con freno e gas premuti insieme (campioni: pos, velocità, freno, gas...)."""
    n = sum(1 for c in camp if c[2] > 0.08 and c[3] > 0.08)
    return round(n / float(len(camp)), 3) if camp else None


def riassunto(giri):
    """Tre punti dopo la sessione: i problemi che si ripetono di più."""
    if len(giri) < 2:
        return []
    puliti = [g for g in giri if g.get("tempo_ms")]
    if not puliti:
        return []
    rif = min(puliti, key=lambda g: g["tempo_ms"])
    conta = {}
    for g in giri:
        for p in problemi(g, rif):
            v = conta.setdefault(p["k"], [0, 0.0, p["testo"], p["peso"]])
            v[0] += 1
            v[1] += p["peso"]
            if p["peso"] >= v[3]:
                v[2], v[3] = p["testo"], p["peso"]
    ordine = sorted((v for v in conta.values() if v[0] >= 2), key=lambda v: -v[1])
    return ["%s (%d giri su %d)" % (v[2], v[0], len(giri)) for v in ordine[:3]]


class Analisi:
    def __init__(self, cartella):
        self.file = os.path.join(cartella, "giri_coach.json")
        try:
            with open(self.file, "r", encoding="utf-8") as f:
                self.giri = json.load(f)
        except Exception:
            self.giri = []
        self.msg = None          # ultimo consiglio da dire alla radio
        self.dopo_giro = None    # frase legata al programma della sessione (carriera)
        self.esercizio = None    # funzione (gioco) -> esercizio di «Allenamento» scelto, per i consigli in tempo reale (0.83.0)
        self.tips = []           # i consigli dati in questa sessione: {"k", "buono"}
        self.file_fine = os.path.join(cartella, "riepilogo.json")
        try:
            with open(self.file_fine, "r", encoding="utf-8") as f:
                self.fine = json.load(f)      # riepilogo di 3 punti dell'ultima sessione
        except Exception:
            self.fine = None
        self.riassunto_fn = None  # q29b: funzione (giri della sessione, tutti i giri) -> {"bene", "lavora", ...} per il riassunto a voce
        self.file_riass = os.path.join(cartella, "riassunto_sessione.json")
        try:
            with open(self.file_riass, "r", encoding="utf-8") as f:
                self.riass = json.load(f)
        except Exception:
            self.riass = None
        self.sessione = []       # giri della sessione in corso
        self._detti = {}
        self._azzera({})

    def _azzera(self, d):
        self.chiave = (d.get("auto"), d.get("pista"), d.get("sessione"))
        self.giro = d.get("giri_completati")
        self.camp, self.sporco, self.prec, self.temp, self.nt = [], False, 0.0, [0.0] * 4, 0
        # b01: motivi di «sporco» raccolti durante il giro (solo confronti di numeri gia' letti)
        self.fuori4, self.limiti, self.urto, self.annullato = False, False, False, False
        self.dove = {}            # c01: dove (0..1 sul giro) e' successo il primo problema di ogni tipo: «Track limits, curva 9»
        self.lim0, self.urto0 = d.get("limiti_pista_passi"), d.get("impatto_et")
        self.danno0, self.pen0, self.taglio0 = d.get("danno_totale"), d.get("penalita_tempo_s"), d.get("penalita_taglio")      # b02 (ACC)
        self.avv0, self.lev0, self.coll0 = d.get("avvisi_taglio"), d.get("limiti_pista_eventi"), d.get("collisioni_n")      # b03 (F1 25)
        self.carb0, self.en0 = d.get("carburante"), d.get("energia_virtuale")      # k02: benzina ed energia a inizio giro (due numeri gia' letti)

    def _salva(self):
        try:
            with open(self.file + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.giri[-TENUTI:], f)
            os.replace(self.file + ".tmp", self.file)
        except OSError:
            pass

    def riepiloga(self):
        r = riassunto(self.sessione)
        try:
            m = consigli_live.meglio(self.tips)
        except Exception:
            m = None
        if m and r is not None:
            r = list(r) + ["Meglio: " + m] if r else ["Meglio: " + m]
        if r:
            g = self.sessione[-1]
            self.fine = {"id": g["ts"], "punti": r, "auto": g["auto"], "pista": g["pista"]}
            try:
                with open(self.file_fine, "w", encoding="utf-8") as f:
                    json.dump(self.fine, f)
            except OSError:
                pass

    def riassumi(self):
        """q29b: «cosa e' andato bene e su cosa lavorare», una volta per sessione. Non deve mai disturbare il resto."""
        if not self.riassunto_fn or not self.sessione:
            return
        ultimo = self.sessione[-1].get("ts")
        if self.riass and self.riass.get("id") == ultimo:
            return
        try:
            r = self.riassunto_fn(list(self.sessione), list(self.giri))
        except Exception:
            r = None
        if not r:
            return
        r["id"] = ultimo
        self.riass = r
        try:
            with open(self.file_riass, "w", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False)
        except OSError:
            pass

    def chiudi_sessione(self):
        self.riassumi()
        self.riepiloga()
        self.sessione, self._detti, self.msg, self.tips = [], {}, None, []

    def staccate(self, auto, pista):
        """Dove si frena (posizioni) e quanto è lunga la pista: la radio tace quando una staccata è vicina."""
        for g in reversed(self.giri[-60:]):
            if g.get("auto") == auto and g.get("pista") == pista and g.get("lung"):
                return {"pos": [f["pos"] for f in g.get("frenate") or []], "lung": g["lung"]}
        return None

    def alimenta(self, d, lunghezza=None):
        if not d.get("collegato"):
            if self.sessione:
                self.chiudi_sessione()
                self._azzera({})
            return
        gc = d.get("giri_completati")
        if gc is None or not d.get("pista"):
            return
        k = (d.get("auto"), d.get("pista"), d.get("sessione"))
        if k != self.chiave or self.giro is None or gc < self.giro:
            if self.sessione:
                self.chiudi_sessione()
            self._azzera(d)
            self.sporco = True        # il giro in corso quando ci si collega non è intero
            return
        if gc > self.giro:
            if gc == self.giro + 1 and not self.sporco:
                self._chiudi_giro(d, d.get("lunghezza_m") or lunghezza)
            self._azzera(d)
            return
        pos = d.get("pos_norm")
        self._motivi(d)
        if d.get("in_box"):
            self.sporco = True
            if self.sessione and (self.fine or {}).get("id") != self.sessione[-1]["ts"]:
                self.riepiloga()      # il riepilogo è pronto appena rientri
                self.riassumi()
            return
        if pos is None or (d.get("stato_codice") not in (None, 2)) or len(self.camp) > 12000:
            return
        if pos < self.prec - 0.2 and self.prec < 0.9:
            self.sporco = True
        self.prec = pos
        self.camp.append((pos, d.get("velocita") or 0, d.get("freno") or 0, d.get("acceleratore") or 0,
                          _dietro_su_davanti(d.get("vel_ruote")), ruota_bloccata(d)))
        t = d.get("temp_gomme") or []
        if len(t) == 4 and (d.get("velocita") or 0) > 60 and all(x and x > 0 for x in t):
            self.temp = [a + b for a, b in zip(self.temp, t)]
            self.nt += 1

    def _motivi(self, d):
        """b01: 4 ruote fuori (erba/terra/ghiaia) = limiti pista «leggeri»; passi dei limiti pista del gioco che salgono; urto forte nel giro.
        c01: si ricorda anche DOVE e' successo (posizione sul giro), per dire «curva 9» nella lista dei tempi."""
        pos = d.get("pos_norm")

        def ricorda(k):
            if isinstance(pos, (int, float)) and k not in self.dove:
                self.dove[k] = round(float(pos), 4)
        if d.get("giro_valido") is False:
            self.annullato = True       # il gioco azzera il segno col giro nuovo: lo ricordo durante il giro
            ricorda("annullato")
        if d.get("ruote_fuori_n") == 4:
            self.fuori4 = True
            ricorda("fuori")
        p = d.get("limiti_pista_passi")
        if isinstance(p, int) and isinstance(self.lim0, int) and p > self.lim0:
            self.limiti = True
            ricorda("limiti")
        # b02 (ACC): taglio dei limiti = penalita' di tempo che sale o penalita' di taglio in corso; urto = danno totale che sale
        pt = d.get("penalita_tempo_s")
        f1 = d.get("gioco") == "F1 25"
        if f1:
            # b03 (F1 25): avvisi per taglio curva (contatore del gioco) o penalita' per limiti pista (evento PENA) che salgono;
            # urto = collisione che coinvolge te. Le altre penalita' di tempo (es. collisioni) NON sono limiti pista.
            av, le, co = d.get("avvisi_taglio"), d.get("limiti_pista_eventi"), d.get("collisioni_n")
            if (isinstance(av, int) and isinstance(self.avv0, int) and av > self.avv0) or (isinstance(le, int) and isinstance(self.lev0, int) and le > self.lev0):
                self.limiti = True
                ricorda("limiti")
            if isinstance(co, int) and isinstance(self.coll0, int) and co > self.coll0:
                self.urto = True
                ricorda("incidente")
        if not f1 and ((d.get("penalita_taglio") and self.taglio0 is False) or (isinstance(pt, (int, float)) and isinstance(self.pen0, (int, float)) and pt > self.pen0)):
            self.limiti = True
            ricorda("limiti")
        dt = d.get("danno_totale")
        if isinstance(dt, (int, float)) and isinstance(self.danno0, (int, float)) and dt - self.danno0 >= acc_estesi.SOGLIA_DANNO:
            self.urto = True
            ricorda("incidente")
        et, forza = d.get("impatto_et"), d.get("impatto_forza")
        if et and forza and forza >= lmu_estesi.SOGLIA_IMPATTO and (self.urto0 is None or et > self.urto0):
            self.urto = True
            ricorda("incidente")

    def _extra_giro(self, d, g, prima):
        """b01: settori, motivo dello sporco e giro veloce. Campi IN PIU': come si salvano e si contano i giri non cambia."""
        sett = d.get("ultimi_settori_ms")
        if isinstance(sett, (list, tuple)) and len(sett) == 3 and None not in sett:
            g["settori"] = [int(x) for x in sett]
        motivi = []
        if g["valido"] is False or self.annullato or d.get("ultimo_giro_perso"):      # k01: tempo cancellato dal gioco = giro annullato
            motivi.append("annullato")
        if self.urto:
            motivi.append("incidente")
        if self.fuori4 or self.limiti:
            motivi.append("limiti_pista")
        g["sporco"] = bool(motivi)
        g["sporco_motivo"] = motivi[0] if motivi else None
        g["sporco_motivi"] = motivi
        if motivi and self.dove:
            g["sporco_dove"] = dict(self.dove)
        if not motivi:
            stessa = [x for x in self.sessione if x.get("auto") == g["auto"] and x.get("pista") == g["pista"]
                      and x.get("valido", True) and not x.get("sporco")]
            sempre = [x for x in prima if not x.get("sporco")]
            g["veloce_sessione"] = all(g["tempo_ms"] < x["tempo_ms"] for x in stessa)
            g["veloce_sempre"] = all(g["tempo_ms"] < x["tempo_ms"] for x in sempre)
        else:
            g["veloce_sessione"] = g["veloce_sempre"] = False

    def _consumo(self, d, g):
        """k02: quanto ha consumato questo giro (benzina in litri, energia virtuale in %): un solo campo in piu', {"l": .., "e": ..}.
        Solo se a inizio e a fine giro i due numeri ci sono e sono scesi (se salgono c'e' stato un rifornimento: niente)."""
        c = {}
        for k, a, b in (("l", self.carb0, d.get("carburante")), ("e", self.en0, d.get("energia_virtuale"))):
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and 0 < a - b < 60:
                c[k] = round(a - b, 2)
        if c:
            g["consumo"] = c

    def _consiglio_live(self, g, rif):
        """Una frase brevissima legata all'esercizio scelto, mai la stessa due giri di fila. None se non c'è un esercizio; {} se c'è ma oggi tace (niente consigli generici)."""
        if not self.esercizio:
            return None
        try:
            e = self.esercizio(g.get("gioco"))
            if not e or e.get("auto") != g.get("auto") or e.get("pista") != g.get("pista"):
                return None
            t = consigli_live.frase(e, g, rif, self.sessione[:-1])
        except Exception:
            return None
        if not t or not consigli_live.corta(t["testo"]):
            return None
        if self.tips and self.tips[-1]["k"] == t["k"]:
            self.tips.append({"k": t["k"], "buono": t["buono"]})      # conta per il riepilogo, ma non si ripete a voce
            return {}
        self.tips.append({"k": t["k"], "buono": t["buono"]})
        return t

    def _chiudi_giro(self, d, lung):
        tempo = d.get("ultimo_giro_ms") or 0
        if len(self.camp) < 200 or tempo <= 0:
            return
        g = {"ts": int(time.time()), "giro": d.get("giri_completati"), "auto": d.get("auto"), "pista": d.get("pista"), "sess": d.get("sessione"),
             "gioco": d.get("gioco") or "ACC", "classe": d.get("classe"), "tempo_ms": tempo, "lung": lung,
             "nome_auto": d.get("nome_auto"), "nome_pista": d.get("nome_pista"), "valido": d.get("giro_valido") is not False, "carburante": d.get("carburante"),
             "temp": [round(x / self.nt) for x in self.temp] if self.nt >= 20 else None,
             "usura": d.get("usura_gomme"), "energia": d.get("energia_virtuale"), "serbatoio": d.get("serbatoio"),
             "frenate": frenate(self.camp), "sovr": _sovrapposizione(self.camp)}
        prima = [x for x in self.giri if x.get("auto") == g["auto"] and x.get("pista") == g["pista"] and x.get("valido", True)]
        self._extra_giro(d, g, prima)
        self._consumo(d, g)
        rif =min(prima, key=lambda x: x["tempo_ms"]) if prima else None
        self.giri = (self.giri + [g])[-TENUTI:]
        self.sessione.append(g)
        self._salva()
        self.msg = None
        if rif:
            # lo stesso consiglio non si ripete al giro dopo: lasciamo il tempo di provarlo
            for p in problemi(g, rif):
                if g["ts"] - self._detti.get(p["k"], 0) > 240:
                    self._detti[p["k"]] = g["ts"]
                    self.msg = {"id": "%d-%s" % (g["ts"], p["k"]), "testo": p["testo"]}
                    break
        tip = self._consiglio_live(g, rif)
        if tip:
            self.msg = {"id": "%d-tip" % g["ts"], "testo": tip["testo"], "tip": True}
        elif tip is not None:
            self.msg = None
        if self.dopo_giro and tip is None:
            try:
                frase = self.dopo_giro(self.sessione)
            except Exception:
                frase = None
            if frase:
                errore = (self.msg or {}).get("testo", "")      # insieme all'errore del giro, se resta breve
                if errore and len(frase) + len(errore) <= 150:
                    frase += " " + errore
                self.msg = {"id": "%d-programma" % g["ts"], "testo": frase}
