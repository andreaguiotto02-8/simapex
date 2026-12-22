# -*- coding: utf-8 -*-
"""«Setup da fare»: auto guidabile in poche uscite, come lavora una squadra.

Uscita (2-3 giri) -> diagnosi dai dati -> massimo 3 modifiche -> si prova -> si tiene o si torna indietro.
Per ACC si scrive un file di setup NUOVO (mai sopra un file che c'è già). Per Le Mans Ultimate e F1 25 si mostra
cosa cambiare a mano. Nessuna chiamata all'IA e nessuna lettura in più dal gioco mentre si guida.
Soglie e regole sono IPOTESI generali di assetto, da tarare sui giri veri."""
import glob
import json
import os
import re
import threading
import time
import unicodedata

from . import assistente, carriera, pressioni, setup_acc, setup_prima_box
from . import benzina_gara, ing_setup
from .stile import ruota_bloccata

LMU, ACC, F1 = "Le Mans Ultimate", "ACC", "F1 25"
GIRI_MIN = 2
MAX_CAMPIONI = 18000          # 30 minuti a 10 letture al secondo
MAX_MODIFICHE = 3
MAX_CORREZIONI = ing_setup.MAX_PROPOSTE      # t02: dopo una sessione l'ingegnere propone 1-2 modifiche, non di più
MAX_USCITE = 4

# ---------------------------------------------------------------- raccolta durante la guida

class Raccolta:
    """Tiene pochi numeri per lettura. L'uscita finisce quando si rientra ai box (o si chiude la sessione)."""

    def __init__(self):
        self._azzera()

    def _azzera(self):
        self.campioni, self.giri, self._gc, self.chiave, self.info = [], 0, None, None, {}

    def _chiudi(self):
        out = None
        if self.giri >= GIRI_MIN and len(self.campioni) >= 300:
            out = {"info": self.info, "campioni": self.campioni, "giri": self.giri}
        self._azzera()
        return out

    def alimenta(self, d):
        if not d.get("collegato"):
            return self._chiudi() if self.chiave else None
        k = (d.get("gioco") or ACC, d.get("auto"), d.get("pista"), d.get("sessione"))
        out = None
        if self.chiave and k != self.chiave:
            out = self._chiudi()
        gc = d.get("giri_completati")
        if self._gc is not None and gc is not None and gc < self._gc:
            out = self._chiudi() or out
        if d.get("in_box"):
            return (self._chiudi() if self.chiave else None) or out
        if d.get("stato_codice") not in (None, 2) or not d.get("auto") or not d.get("pista"):
            return out
        if self.chiave is None:
            self.chiave, self._gc = k, gc
            self.info = {"gioco": k[0], "auto": k[1], "pista": k[2], "nome_auto": d.get("nome_auto"),
                         "nome_pista": d.get("nome_pista"), "classe": d.get("classe"), "sessione": d.get("sessione")}
        if gc is not None and self._gc is not None and gc > self._gc:
            self.giri += 1          # anche il giro di lancio conta: ha comunque dati buoni
        self._gc = gc
        v = d.get("velocita") or 0
        if v > 40 and len(self.campioni) < MAX_CAMPIONI:
            self.campioni.append(campione(d))
        return out

    def adesso(self):
        """Uscita ancora in corso (per il tasto «analizza adesso»)."""
        if self.giri >= GIRI_MIN and len(self.campioni) >= 300:
            return {"info": self.info, "campioni": list(self.campioni), "giri": self.giri}
        return None


def campione(d):
    w = d.get("vel_ruote")
    r = None
    if w and len(w) == 4 and all(isinstance(x, (int, float)) for x in w):
        davanti = abs(w[0]) + abs(w[1])
        if davanti > 20:
            r = (abs(w[2]) + abs(w[3])) / davanti
    alt = d.get("alt_terra") or [None, None]
    return (d.get("velocita") or 0, d.get("sterzo") or 0, d.get("freno") or 0, d.get("acceleratore") or 0,
            d.get("imbardata"), r, ruota_bloccata(d), tuple(d.get("temp_gomme") or ()), tuple(d.get("pressioni") or ()),
            alt[0], alt[1])


# ---------------------------------------------------------------- diagnosi

def _mediana(v):
    s = sorted(v)
    return s[len(s) // 2] if s else None


def _fase(c):
    return "ingresso" if c[2] > 0.1 else "uscita" if c[3] >= 0.4 else "centro"


def _bilancio(camp):
    """Sotto/sovrasterzo dal rapporto fra rotazione dell'auto e sterzo, confrontato con le curve tranquille dell'auto
    stessa alla stessa velocità (così non servono dati dell'auto e il segno del gioco non conta)."""
    usabili = [c for c in camp if c[4] is not None and c[0] > 60 and abs(c[1]) > 0.012]
    if len(usabili) < 150:
        return None
    segno = 1 if sum(c[1] * c[4] for c in usabili) >= 0 else -1
    fasce = {}
    for c in usabili:
        fasce.setdefault(int(c[0] // 40), []).append(c)
    sotto = {"ingresso": 0, "centro": 0, "uscita": 0}
    sovra = dict(sotto)
    tot = dict(sotto)
    for gruppo in fasce.values():
        if len(gruppo) < 30:
            continue
        st = sorted(abs(c[1]) for c in gruppo)
        meta, forte = st[len(st) // 2], st[int(len(st) * 0.75)]
        rif = _mediana([segno * c[4] / c[1] for c in gruppo if abs(c[1]) <= meta])
        if not rif or rif <= 0:
            continue
        for c in gruppo:
            y = segno * c[4]
            contro = y * c[1] < 0 and abs(y) > 0.12 and abs(c[1]) > 0.015
            curva = contro or abs(c[1]) >= forte or abs(y) > 0.15
            if not curva:
                continue
            f = _fase(c)
            tot[f] += 1
            if contro:
                sovra[f] += 1
            elif abs(c[1]) >= forte and abs(c[1]) > meta and y / c[1] < 0.7 * rif:
                sotto[f] += 1
    return sotto, sovra, tot


def _eventi(camp, cond):
    """Quante volte comincia una condizione (non quanti campioni)."""
    n, dentro = 0, False
    for c in camp:
        v = cond(c)
        if v and not dentro:
            n += 1
        dentro = v
    return n


TESTI = {
    "instab_frenata": "In frenata il posteriore si muove.",
    "sovra_ingresso": "Sovrasterzo in ingresso curva: il dietro scappa quando entri.",
    "sovra_centro": "Sovrasterzo a centro curva: il dietro scappa.",
    "sovra_uscita": "Sovrasterzo in uscita: il dietro parte quando dai gas.",
    "sotto_ingresso": "Sottosterzo in ingresso: l'auto non vuole entrare.",
    "sotto_centro": "Sottosterzo a centro curva: l'auto va larga.",
    "sotto_uscita": "Sottosterzo in uscita: va larga quando dai gas.",
    "blocco_ant": "Blocchi le ruote davanti in frenata.",
    "blocco_post": "Blocchi le ruote dietro in frenata.",
    "trazione": "Le ruote dietro pattinano in uscita.",
    "gomme_calde_ant": "Le gomme davanti si scaldano troppo.",
    "gomme_calde_post": "Le gomme dietro si scaldano troppo.",
    "pressioni": "Pressioni a caldo fuori dalla finestra giusta.",
    "tocca_ant": "Il muso tocca terra ad alta velocità.",
    "tocca_post": "Il posteriore tocca terra ad alta velocità.",
}
# quello che Otto può dire alla radio e che la telemetria non misura da sola
TESTI.update({"nervosa_veloce": "Auto nervosa alle alte velocità.", "pressioni_basse": "Pressioni basse.",
              "pressioni_alte": "Pressioni alte."})
# le sensazioni che l'ingegnere riconosce (le altre parole del verdetto: va_bene, meglio, peggio)
SENSAZIONI = ("sotto_ingresso", "sotto_centro", "sotto_uscita", "sovra_ingresso", "sovra_centro", "sovra_uscita",
              "instab_frenata", "blocco_ant", "blocco_post", "trazione", "nervosa_veloce", "pressioni_basse",
              "pressioni_alte", "tocca_ant", "tocca_post", "va_bene", "meglio", "peggio")
OPPOSTI = {"sotto_ingresso": ("sovra_ingresso", "instab_frenata"), "sotto_centro": ("sovra_centro",), "sotto_uscita": ("sovra_uscita",),
           "sovra_ingresso": ("sotto_ingresso",), "sovra_centro": ("sotto_centro",), "sovra_uscita": ("sotto_uscita",),
           "instab_frenata": ("sotto_ingresso",), "nervosa_veloce": (), "pressioni_basse": ("pressioni",), "pressioni_alte": ("pressioni",)}
# cosa dovrebbe sentire Otto rispetto a prima: (parametro, verso)
SENTI = {
    ("ala", 1): "Dietro più piantato nel veloce, un filo meno di velocità in rettilineo.",
    ("ala", -1): "Più veloce in rettilineo, ma il dietro è più leggero nel veloce.",
    ("ala_ant", 1): "Il muso entra più deciso; nei curvoni il dietro può muoversi di più.",
    ("ala_ant", -1): "Auto più calma nel veloce, un po' meno inserimento.",
    ("barra_ant", 1): "Più pronta nei cambi di direzione, un filo più larga a centro curva.",
    ("barra_ant", -1): "Il davanti tiene di più a centro curva, lo sterzo è un po' più morbido.",
    ("barra_post", 1): "Gira di più a centro curva, ma in uscita devi dosare il gas.",
    ("barra_post", -1): "Più trazione e un dietro più tranquillo in uscita.",
    ("diff", 1): "Più stabile in frenata e rilascio, gira un po' meno a centro curva.",
    ("diff", -1): "Gira meglio a centro curva, in staccata il dietro è più libero.",
    ("bil", 1): "Dietro più stabile in staccata; non esagerare col pedale o blocchi davanti.",
    ("bil", -1): "Entra meglio in staccata; se il dietro si muove, dimmelo.",
    ("tc", 1): "Meno pattinamento in uscita, spinta un filo più morbida.",
    ("tc", -1): "Più spinta in uscita, ma il gas va dosato.",
    ("abs", 1): "Meno bloccaggi, staccata più sicura.",
    ("abs", -1): "Freno più diretto, ma blocchi più facilmente.",
    ("press", 1): "A caldo la macchina risponde più pronta; i primi due giri con calma.",
    ("press", -1): "A caldo più aderenza, sterzo un po' meno secco; i primi due giri con calma.",
    ("alt_ant", 1): "Il muso non tocca più, un filo meno di inserimento.",
    ("alt_ant", -1): "Più inserimento, attento ai cordoli.",
    ("alt_post", 1): "Il dietro non tocca più e gira un po' di più.",
    ("alt_post", -1): "Più stabile nel veloce, gira un po' meno nel lento.",
}
SENTI_F1 = {("diff", -1): "In uscita il dietro è più dolce quando dai gas.", ("diff", 1): "Più spinta in uscita, ma il gas va dosato."}


def senti(gioco, ident, passi):
    k = ("press" if ident.startswith("press") else ident, 1 if passi > 0 else -1)
    return (SENTI_F1.get(k) if gioco == F1 else None) or SENTI.get(k, "")


# prima quello che rende l'auto imprevedibile, poi il resto
PRIORITA = ["pressioni", "instab_frenata", "sovra_ingresso", "sovra_uscita", "sovra_centro", "tocca_ant", "tocca_post",
            "blocco_post", "blocco_ant", "trazione", "gomme_calde_post", "gomme_calde_ant", "sotto_ingresso",
            "sotto_centro", "sotto_uscita"]
PESO = {"pressioni": 0.8, "instab_frenata": 1.0, "sovra_ingresso": 0.9, "sovra_uscita": 0.9, "sovra_centro": 0.9,
        "tocca_ant": 0.8, "tocca_post": 0.8, "blocco_post": 0.8, "blocco_ant": 0.6, "trazione": 0.7,
        "gomme_calde_post": 0.6, "gomme_calde_ant": 0.6, "sotto_ingresso": 0.5, "sotto_centro": 0.5, "sotto_uscita": 0.4}
CALDE = {ACC: 100, LMU: 105, F1: 110}


def diagnosi(uscita):
    camp, giri, gioco = uscita["campioni"], max(1, uscita["giri"]), uscita["info"].get("gioco")
    trovati, extra = {}, {}

    def segna(k, misura, soglia):
        if misura >= soglia:
            trovati[k] = min(2.0, misura / soglia)

    b = _bilancio(camp)
    if b:
        sotto, sovra, tot = b
        for f in ("ingresso", "centro", "uscita"):
            if tot[f] < 40:
                continue
            if sovra[f] >= 6:
                segna("sovra_" + f, sovra[f] / tot[f], 0.05)
            segna("sotto_" + f, sotto[f] / tot[f], 0.18)
        if "sovra_ingresso" in trovati:
            frenando = sum(1 for c in camp if c[2] > 0.5 and c[4] is not None and abs(c[4]) > 0.12 and abs(c[1]) > 0.015)
            if frenando >= 20:
                trovati["instab_frenata"] = trovati.pop("sovra_ingresso")
    for nome, ruote in (("blocco_ant", (0, 1)), ("blocco_post", (2, 3))):
        segna(nome, _eventi(camp, lambda c: c[6] in ruote) / giri, 1.0)
    base = _mediana([c[5] for c in camp if c[5] and c[2] < 0.05 and c[3] < 0.4])
    if base:
        segna("trazione", _eventi(camp, lambda c: bool(c[5] and c[3] > 0.5 and c[5] > base * 1.08)) / giri, 1.5)
    caldi = camp[len(camp) // 2:]            # seconda metà: gomme in temperatura
    veloci = [c for c in caldi if c[0] > 80]
    temp = [c[7] for c in veloci if len(c[7]) == 4 and all(x and x > 0 for x in c[7])]
    if len(temp) >= 50:
        m = [sum(t[i] for t in temp) / len(temp) for i in range(4)]
        soglia = CALDE.get(gioco, 105)
        for nome, i in (("gomme_calde_ant", (0, 1)), ("gomme_calde_post", (2, 3))):
            t = max(m[i[0]], m[i[1]])
            if t > soglia:
                trovati[nome] = min(2.0, 1 + (t - soglia) / 15.0)
        # pressioni: obiettivo noto solo per ACC, e solo con gomme già calde (da fredde il dato inganna)
        press = [c[8] for c in veloci if len(c[8]) == 4 and all(x and x > 15 for x in c[8])]
        if gioco == ACC and len(press) >= 50 and min(m) >= 60:
            p = [sum(x[i] for x in press) / len(press) for i in range(4)]
            fuori = {i: pressioni.CENTRO - p[i] for i in range(4) if pressioni.stato(round(p[i], 1)) != "ok"}
            if fuori:
                extra["pressioni"] = {"psi": [round(x, 1) for x in p], "click": {i: max(-3, min(3, int(round(v / 0.1)))) for i, v in fuori.items()}}
                trovati["pressioni"] = min(2.0, 1 + max(abs(v) for v in fuori.values()))
    for nome, i in (("tocca_ant", 9), ("tocca_post", 10)):
        h = [c[i] for c in camp if c[i] is not None and c[0] > 150]
        if len(h) >= 100 and max(h) > 0.01:       # tutti zeri = dato non fornito
            segna(nome, sum(1 for x in h if x <= 0.005) / len(h), 0.01)
    problemi = [{"id": k, "testo": TESTI[k], "intensita": round(trovati[k], 2)} for k in PRIORITA if k in trovati]
    return {"problemi": problemi, "giri": giri, "punteggio": round(sum(PESO[p["id"]] * p["intensita"] for p in problemi), 2),
            "bilancio_letto": bool(b), "extra": extra}


def confronta(prima, dopo):
    if dopo["punteggio"] <= prima["punteggio"] * 0.8 - 0.05:
        return "meglio"
    if dopo["punteggio"] >= prima["punteggio"] * 1.2 + 0.2:
        return "peggio"
    return "uguale"


# ---------------------------------------------------------------- regole: problema -> modifiche

RIMEDI = {
    "instab_frenata": [("bil", 1), ("diff", 1), ("ala", 1)],
    "sovra_ingresso": [("bil", 1), ("ala", 1), ("diff", 1)],
    "sovra_centro": [("barra_post", -1), ("ala", 1), ("barra_ant", 1)],
    "sovra_uscita": [("tc", 1), ("diff", -1), ("barra_post", -1)],
    "sotto_ingresso": [("bil", -1), ("barra_ant", -1), ("diff", -1)],
    "sotto_centro": [("barra_ant", -1), ("ala_ant", 1), ("barra_post", 1)],
    "sotto_uscita": [("barra_ant", -1), ("barra_post", 1), ("diff", -1)],
    "blocco_ant": [("bil", -1), ("abs", 1)],
    "blocco_post": [("bil", 1), ("abs", 1)],
    "trazione": [("tc", 1), ("diff", -1), ("barra_post", -1)],
    "gomme_calde_ant": [("barra_ant", -1)],
    "gomme_calde_post": [("barra_post", -1), ("tc", 1)],
    "tocca_ant": [("alt_ant", 1)],
    "tocca_post": [("alt_post", 1)],
    "nervosa_veloce": [("ala", 1), ("barra_post", -1)],
}
# setup di partenza: regole generali «prima stabile, poi veloce» per classe
PARTENZA = {
    ACC: [("ala", 1, "Più carico dietro: auto più stabile."), ("tc", 1, "Più controllo trazione finché non conosci la pista."),
          ("barra_post", -1, "Dietro più morbido: più aderenza in uscita."), ("diff", 1, "Più stabile in rilascio e frenata.")],
    LMU: [("ala", 1, "Più carico dietro: auto più stabile."), ("tc", 1, "Più controllo trazione finché non conosci la pista."),
          ("barra_post", -1, "Dietro più morbido: più aderenza in uscita."), ("diff", 1, "Più stabile in rilascio e frenata.")],
    F1: [("ala", 2, "Più carico dietro: auto più stabile."), ("ala_ant", 1, "Un po' più di muso per non perdere l'inserimento."),
         ("barra_post", -1, "Dietro più morbido: più aderenza in uscita."), ("diff", -1, "Gas più dolce sulle ruote dietro in uscita.")],
}

POSIZIONI = ("anteriore sinistra", "anteriore destra", "posteriore sinistra", "posteriore destra")
# gioco -> parametro -> (ordine nel menu del gioco, voce di menu, chiave nel gioco, passo)
MENU = {
    ACC: {
        "press0": (10, "Gomme > Pressione anteriore sinistra", "basicSetup.tyres.tyrePressure[0]", 1),
        "press1": (11, "Gomme > Pressione anteriore destra", "basicSetup.tyres.tyrePressure[1]", 1),
        "press2": (12, "Gomme > Pressione posteriore sinistra", "basicSetup.tyres.tyrePressure[2]", 1),
        "press3": (13, "Gomme > Pressione posteriore destra", "basicSetup.tyres.tyrePressure[3]", 1),
        "tc": (20, "Elettronica > TC (controllo trazione)", None, 1),
        "abs": (21, "Elettronica > ABS", None, 1),
        "barra_ant": (30, "Meccanica > Barra antirollio anteriore", "advancedSetup.mechanicalBalance.aRBFront", 1),
        "bil": (31, "Meccanica > Ripartizione freni", "advancedSetup.mechanicalBalance.brakeBias", 2),
        "diff": (32, "Meccanica > Precarico differenziale", "advancedSetup.drivetrain.preload", 1),
        "barra_post": (33, "Meccanica > Barra antirollio posteriore", "advancedSetup.mechanicalBalance.aRBRear", 1),
        "alt_ant": (50, "Aerodinamica > Altezza anteriore", None, 1),
        "alt_post": (51, "Aerodinamica > Altezza posteriore", None, 1),
        "ala": (52, "Aerodinamica > Ala posteriore", "advancedSetup.aeroBalance.rearWing", 1),
    },
    LMU: {      # chiave = (sezione, nome) nel file .svm; l'ordine delle voci è indicativo
        "ala": (10, "Aerodinamica > Ala posteriore", ("REARWING", "RWSetting"), 1),
        "alt_ant": (20, "Sospensioni > Altezza anteriore", ("FRONTLEFT", "RideHeightSetting"), 1),
        "alt_post": (21, "Sospensioni > Altezza posteriore", ("REARLEFT", "RideHeightSetting"), 1),
        "barra_ant": (22, "Sospensioni > Barra antirollio anteriore", ("SUSPENSION", "FrontAntiSwaySetting"), 1),
        "barra_post": (23, "Sospensioni > Barra antirollio posteriore", ("SUSPENSION", "RearAntiSwaySetting"), 1),
        "diff": (30, "Trasmissione > Precarico differenziale", ("DRIVELINE", "DiffPreloadSetting"), 1),
        "bil": (40, "Freni > Ripartizione (percentuale davanti)", None, 0.5),
        "tc": (50, "Elettronica > TC (controllo trazione)", None, 1),
        "abs": (51, "Elettronica > ABS", None, 1),
    },
    F1: {       # chiave = nome dato dalla telemetria di F1 25
        "ala_ant": (10, "Aerodinamica > Ala anteriore", "ala anteriore", 1),
        "ala": (11, "Aerodinamica > Ala posteriore", "ala posteriore", 1),
        "diff": (20, "Trasmissione > Differenziale in accelerazione", "differenziale in accelerazione %", 5),
        "barra_ant": (30, "Sospensioni > Barra antirollio anteriore", "barra anteriore", 1),
        "barra_post": (31, "Sospensioni > Barra antirollio posteriore", "barra posteriore", 1),
        "alt_ant": (32, "Sospensioni > Altezza anteriore", "altezza anteriore", 1),
        "alt_post": (33, "Sospensioni > Altezza posteriore", "altezza posteriore", 1),
        "bil": (40, "Freni > Ripartizione freni anteriore", "ripartizione freni % anteriore", 1),
    },
}
for _i, _p in enumerate(POSIZIONI):
    MENU[LMU]["press%d" % _i] = (5 + _i, "Gomme > Pressione " + _p, None, 1)
    MENU[F1]["press%d" % _i] = (50 + _i, "Gomme > Pressione " + _p, None, 0.1)
PICCOLE = ("bil", "tc", "abs", "press0", "press1", "press2", "press3")
VOLANTE = ("tc", "abs", "bil")          # le cambia Otto mentre guida, anche a parco chiuso


def _senza_abs(classe):
    return str(classe or "").lower().startswith(("hyper", "lmp"))


def scegli(diag, gioco, classe=None, vietate=(), sapere=None, massimo=MAX_MODIFICHE):
    """Massimo 3 modifiche (`massimo`), la più importante per prima. `vietate`: già provate e andate peggio."""
    sapere = sapere or {}
    scelte, usati = [], set()
    for p in diag["problemi"]:
        if len({s["gruppo"] for s in scelte}) >= massimo:
            break
        if p["id"] in ("pressioni", "pressioni_basse", "pressioni_alte"):
            misurate = (diag["extra"].get("pressioni") or {}).get("click", {})
            if p["id"] != "pressioni":          # detto da Otto: due scatti su tutte e quattro
                misurate = {i: 2 if p["id"] == "pressioni_basse" else -2 for i in range(4)}
            for i, click in sorted(misurate.items()):
                if click and "press%d" % int(i) not in usati and "press%d" % int(i) in MENU[gioco]:
                    scelte.append({"id": "press%d" % int(i), "passi": click, "motivo": p["testo"], "gruppo": "pressioni"})
                    usati.add("press%d" % int(i))
            continue
        candidati = [(k, v) for k, v in RIMEDI[p["id"]]
                     if k in MENU[gioco] and "%s:%+d" % (k, v) not in vietate and k not in usati
                     and not (k == "abs" and _senza_abs(classe))]
        # a parità di regola, prima quello che su questa auto ha già funzionato
        candidati.sort(key=lambda c: -(sapere.get("%s:%+d" % c, [0, 0])[0] - sapere.get("%s:%+d" % c, [0, 0])[1]))
        if candidati:
            k, v = candidati[0]
            scelte.append({"id": k, "passi": v, "motivo": p["testo"], "gruppo": k})
            usati.add(k)
    return scelte


# ---------------------------------------------------------------- nomi, file di ACC e di LMU

def _piano(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c))


def pista_corta(pista, nome_pista=""):
    testo = _piano(" ".join([str(nome_pista or ""), str(pista or "")])).lower().replace(" ", "_")
    for nome, chiavi in carriera.CHIAVI_PISTA.items():
        if nome in ("Spagna", "Austria"):
            continue
        if any(_piano(k) in testo for k in chiavi):
            return re.sub(r"[^A-Za-z0-9]", "", _piano(nome))
    parole = re.sub(r"^(lmu|f1)_", "", str(pista or "pista")).split("_")
    return re.sub(r"[^A-Za-z0-9]", "", _piano(parole[0]).capitalize())[:12] or "Pista"


def _norm(t):
    return re.sub(r"[^a-z0-9]", "", _piano(t).lower())


def sorgente_acc(auto, pista, caricato=None):
    """Il file da cui partire: quello caricato (se è un nostro SMX) oppure l'ultimo salvato da Otto. Ritorna (cartella, nome)."""
    el = setup_acc.elenco_setup()
    f = [x for x in el["file"] if x["valido"] and _norm(x["auto"]) == _norm(auto) and _norm(x["pista"]) == _norm(pista)]
    if not f:
        return None, None
    per_nome = {x["nome"]: x for x in f}
    suoi = [x for x in f if not re.search(r"simapex|^SMX-", x["nome"], re.I)]
    s = per_nome.get("%s.json" % caricato) or max(suoi or f, key=lambda x: x["modificato"])
    return os.path.join(el["cartella"], s["auto"], s["pista"]), s["nome"]


def scrivi_acc(cartella, sorgente, nome, modifiche):
    """Crea <nome>.json. Il modo «x» impedisce di sovrascrivere qualunque file. Ritorna le modifiche scritte."""
    with open(os.path.join(cartella, sorgente), "r", encoding="utf-8-sig") as f:
        setup = json.load(f)
    richieste = [{"percorso": MENU[ACC][m["id"]][2], "click": m["passi"] * (1 if m["id"].startswith("press") else MENU[ACC][m["id"]][3]),
                  "motivo": m["motivo"]} for m in modifiche if MENU[ACC][m["id"]][2]]
    valide, _ = assistente.valida_modifiche(setup, richieste, True)
    testo = json.dumps(assistente.applica(setup, valide), indent=4)
    with open(os.path.join(cartella, nome + ".json"), "x", encoding="utf-8") as f:
        f.write(testo)
    return {v["percorso"]: v for v in valide}


def leggi_svm(testo):
    """File setup di LMU: {(sezione, nome): valore scritto nel commento (quello che si vede nel gioco) o numero}."""
    out, sez = {}, ""
    for riga in testo.splitlines():
        riga = riga.strip()
        m = re.match(r"^\[(\w+)\]$", riga)
        if m:
            sez = m.group(1).upper()
            continue
        m = re.match(r"^(\w+)=([^/]*)(?://(.*))?$", riga)
        if m:
            out[(sez, m.group(1))] = (m.group(3) or m.group(2)).strip()
    return out


def valori_lmu(cartella_utente, nome):
    """Valori del setup <nome>.svm salvato nel gioco (sola lettura). {} se non si trova."""
    if not cartella_utente or not nome:
        return {}
    basi = [cartella_utente, os.path.join(cartella_utente, "player")]
    for b in basi:
        f = glob.glob(os.path.join(glob.escape(b), "Settings", "*", glob.escape(nome) + ".svm"))
        if f:
            try:
                with open(max(f, key=os.path.getmtime), "r", encoding="utf-8", errors="replace") as h:
                    return leggi_svm(h.read(200000))
            except OSError:
                return {}
    return {}


CIFRE = ("zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove")


def nome_voce(nome):
    """«SMX-Monza-02» detto in modo che si capisca: «S M X, Monza, zero due»."""
    m = re.match(r"^SMX-(.+)-(\d+)$", str(nome or ""))
    if not m:
        return str(nome or "quello che hai")
    return "S M X, %s, %s" % (m.group(1), " ".join(CIFRE[int(x)] for x in m.group(2)))


def valore_voce(gioco, m):
    """«da 4 a 5» se si conosce il valore del gioco, altrimenti «2 scatti in più»."""
    if m["attuale"] != "quello che vedi" and not (gioco == ACC and str(m["attuale"]).startswith("scatto")) \
            and not str(m["nuovo"]).startswith(("+", "−")):
        return ("da %s a %s" % (m["attuale"], m["nuovo"])).replace(".", ",")
    d = m.get("delta") or m.get("passi") or 0
    n = _num(abs(d)).replace(".", ",")
    unita = "" if gioco == F1 or m["id"] == "bil" and gioco == LMU else (" scatto" if abs(d) == 1 else " scatti")
    return "%s%s in %s" % ("uno" if n == "1" else n, unita, "più" if d > 0 else "meno")


def _num(x):
    return ("%.2f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def riga_modifica(gioco, m, contesto, scritte=None, svm=None):
    """Una modifica come la vede Otto: voce del menu, valore attuale, valore nuovo."""
    ordine, voce, chiave, passo = MENU[gioco][m["id"]]
    delta = m["passi"] * passo
    unita = "" if gioco == F1 or m["id"] == "bil" and gioco == LMU else (" scatto" if abs(delta) == 1 else " scatti")
    attuale, nuovo = None, "%s%s%s" % ("+" if delta > 0 else "−", _num(abs(delta)), unita)
    if gioco == ACC and scritte is not None and chiave in scritte:
        v = scritte[chiave]
        attuale, nuovo = "scatto %d" % v["prima"], "scatto %d" % v["dopo"]
    elif gioco == F1 and isinstance((contesto.get("setup_f1") or {}).get(chiave), (int, float)):
        x = contesto["setup_f1"][chiave]
        attuale, nuovo = _num(x), _num(x + delta)
    elif gioco == LMU and svm and m["id"] in svm:         # t02: file .svm nuovo scritto da Simapex
        v = svm[m["id"]]
        attuale, nuovo = v.get("da") or str(v["prima"]), v["etichetta"]
    elif gioco == LMU and m["id"] == "bil" and contesto.get("ripartizione_freno"):
        x = float(contesto["ripartizione_freno"])
        attuale, nuovo = _num(round(x, 1)), _num(round(x + delta, 1))
    elif gioco == LMU and m["id"] in ("tc", "abs") and contesto.get(m["id"]) is not None:
        x = int(contesto[m["id"]])
        attuale, nuovo = str(x), str(max(0, x + delta))
    elif gioco == LMU and chiave and contesto.get("svm", {}).get(chiave):
        attuale = contesto["svm"][chiave]
    elif gioco == ACC and m["id"] in ("tc", "abs") and contesto.get(m["id"]) is not None:
        x = int(contesto[m["id"]])
        attuale, nuovo = str(x), str(max(0, x + delta))
    # in ACC elettronica e altezze si regolano nel gioco: il file non le tocca
    a_mano = gioco != ACC or chiave is None or (scritte is not None and chiave not in scritte)
    if gioco == LMU and svm and m["id"] in svm:
        a_mano = False
    unita_f = "%" if m["id"] == "bil" and gioco in (LMU, F1) else ("scatti" if unita else "")
    return {"id": m["id"], "passi": m["passi"], "ordine": ordine, "voce": voce, "attuale": attuale or "quello che vedi",
            "nuovo": nuovo, "motivo": m["motivo"], "a_mano": a_mano, "delta": round(delta, 2),
            "senti": senti(gioco, m["id"], m["passi"]),
            "perche": ing_setup.frase(gioco, m["id"], m["passi"], delta, unita_f)}


# ---------------------------------------------------------------- stato su disco e ciclo

class Squadra:
    def __init__(self, cartella):
        self.file = os.path.join(cartella, "setup_squadra.json")
        self.raccolta = Raccolta()
        self.live = {}            # ultimi dati utili del gioco (valori attuali)
        self.annuncio = None      # quello che l'ingegnere legge con calma ai box
        self.al_confermato = None # (gioco, nome) quando il setup nuovo è in uso
        self.consumo = None       # funzione (auto, pista) -> litri a giro
        self.storico = None       # q28b: funzione (auto, pista) -> {consumo, energia, giro_s, serbatoio} dai giri salvati
        self.ricordo = None       # q29: funzione (info, passi) -> frase «l'altra volta avevi...» o None
        self._ricordo_ts = {}
        self.benzina_msg = None   # q28b: ultimo consiglio di benzina per la sessione che parte (testo, litri, giri)
        self._benz = None         # (chiave sessione, tempo sessione) gia' annunciata
        self._benz_ora = 0.0
        self._fuori = False       # è uscito in pista e non è ancora rientrato
        self._provati = set()     # auto+pista di cui si è già preparato il setup di partenza (q26)
        self._l = threading.RLock()
        try:
            with open(self.file, "r", encoding="utf-8") as f:
                self.d = json.load(f)
        except Exception:
            self.d = {}
        self.d.setdefault("combo", {})
        self.d.setdefault("sapere", {})
        self.d.setdefault("ultima", None)

    def _salva(self):
        try:
            with open(self.file + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
            os.replace(self.file + ".tmp", self.file)
        except OSError:
            pass

    def _combo(self, info):
        k = "%s|%s|%s" % (info["gioco"], info["auto"], info["pista"])
        c = self.d["combo"].setdefault(k, {"numero": 0, "caricato": None, "passi": [], "da_fare": None, "diagnosi": None, "uscite": 0})
        c["info"] = {x: info.get(x) for x in ("gioco", "auto", "pista", "nome_auto", "nome_pista", "classe")}
        self.d["ultima"] = k
        return c

    def alimenta(self, d):
        """Chiamata dal campionatore. Il conto vero si fa solo quando l'uscita è finita (auto ai box)."""
        with self._l:
            collegato = bool(d.get("collegato"))
            if collegato:
                self.live = d
                self.prima_uscita(d)
                try:
                    self.benzina_sessione(d)
                except Exception:
                    pass
            if (collegato and not self._fuori and not d.get("in_box") and (d.get("velocita") or 0) > 40
                    and d.get("stato_codice") in (None, 2)):
                self._fuori = True
                self._uscito(d)
            letti = len(self.raccolta.campioni)
            u = self.raccolta.alimenta(d)
            if collegato and d.get("in_box") and self._fuori:
                self._fuori = False
                self.rientro(d, u, letti)
            elif u:
                self.uscita(u)
            if not collegato:
                self._fuori = False

    def _uscito(self, d):
        """Torna in pista: se il setup nuovo gli è stato letto ai box, lo consideriamo caricato."""
        c = self.d["combo"].get("%s|%s|%s" % (d.get("gioco") or ACC, d.get("auto"), d.get("pista")))
        if c and c.get("da_fare") and c.get("sentito") and not c["da_fare"].get("errore"):
            self.d["ultima"] = "%s|%s|%s" % (d.get("gioco") or ACC, d.get("auto"), d.get("pista"))
            r = self.conferma(True)
            if r and self.al_confermato:
                self.al_confermato(r["gioco"], r["nome"])
        self.annuncio = None

    @staticmethod
    def _info(d):
        info = {x: d.get(x) for x in ("auto", "pista", "nome_auto", "nome_pista", "classe", "sessione")}
        info["gioco"] = d.get("gioco") or ACC
        return info

    def parco_chiuso(self, info):
        return info.get("sessione") == 2 or info.get("gioco") == F1 and info.get("sessione") == 1

    def rientro(self, d, u, letti=0):
        """Ai box: si prepara il setup nuovo (o si dice che va bene così) e si compone quello che l'ingegnere dice."""
        info = self._info(d)
        if info["gioco"] not in MENU or not info.get("auto") or not info.get("pista"):
            return
        c = self._combo(info)
        detti = c.get("sensazioni") or []
        if not u and not detti and letti < 300:      # solo un passaggio: niente da dire
            return
        if self.parco_chiuso(info):
            c.pop("sensazioni", None)
            diag = diagnosi(u) if u else None
            ids = [x for x in detti if x in RIMEDI] + [p["id"] for p in (diag or {}).get("problemi", [])]
            self._parco(c, ids)
        else:
            if u or detti:
                self.uscita(u or {"info": info, "campioni": [], "giri": 0})
            self._annuncia(c, pochi=not u and not detti)
        self._salva()

    def sensazione(self, d, ids):
        """Quello che Otto dice alla radio: resta in nota fino al prossimo setup."""
        info = self._info(d)
        ids = [x for x in ids if x in SENSAZIONI]
        if not ids or info["gioco"] not in MENU or not info.get("auto") or not info.get("pista"):
            return False
        with self._l:
            c = self._combo(info)
            tutte = [x for x in c.get("sensazioni") or [] if x not in ids
                     and not any(x in OPPOSTI.get(i, ()) or i in OPPOSTI.get(x, ()) for i in ids)]
            c["sensazioni"] = (tutte + ids)[-6:]
            self._salva()
        return True

    def prepara_ora(self, d):
        """Otto è fermo ai box e chiede il setup: si prepara subito con quello che ha detto."""
        info = self._info(d)
        if info["gioco"] not in MENU or not info.get("auto") or not info.get("pista"):
            return False
        with self._l:
            c = self._combo(info)
            if self.parco_chiuso(info):
                self._parco(c, [x for x in c.pop("sensazioni", []) if x in RIMEDI])
            elif c.get("sensazioni"):
                self.uscita({"info": info, "campioni": [], "giri": 0})
                self._annuncia(c)
            else:
                if not c.get("da_fare") and not c["passi"] and not c.get("diagnosi"):
                    self.partenza(info)
                self._annuncia(c)
            self._salva()
        return True

    def annulla(self):
        """«Non l'ho caricato»: il setup proposto non conta come provato."""
        with self._l:
            c = self.d["combo"].get(self.d.get("ultima") or "")
            if not c:
                return False
            if c.get("da_fare"):
                c["da_fare"] = None
            elif c["passi"] and c["passi"][-1]["esito"] is None:
                c["caricato"] = c["passi"].pop()["da"]
            else:
                return False
            self.annuncio = None
            self._salva()
            return True

    def sentito(self, ident):
        with self._l:
            c = self.d["combo"].get(self.d.get("ultima") or "")
            if c and self.annuncio and str(self.annuncio["id"]) == str(ident):
                c["sentito"] = True
                self._salva()

    def _di(self, righe):
        self.annuncio = {"id": int(time.time() * 1000), "righe": [{"t": t, "p": p} for t, p in righe]}

    def _benzina(self, info):
        live = self.live if self.live.get("auto") == info.get("auto") else {}
        cons = (self.consumo(info.get("auto"), info.get("pista")) if self.consumo else None) or live.get("consumo_gioco")
        carb = live.get("carburante")
        if not cons or carb is None or carb / cons >= 6:
            return []
        return [("Benzina: ne hai per %d giri. Se vuoi un'uscita lunga, aggiungine." % int(carb / cons), None)]

    def _parco(self, c, ids):
        """Parco chiuso: il setup non si tocca, restano solo le regolazioni dal volante."""
        c["da_fare"], c["sentito"] = None, False
        gioco = c["info"]["gioco"]
        righe = [("Siamo a parco chiuso: il setup va bene così, puoi uscire tranquillo.", None)]
        for ident in ids:
            m = next(((k, v) for k, v in RIMEDI.get(ident, []) if k in VOLANTE and k in MENU[gioco]), None)
            if m:
                voce = MENU[gioco][m[0]][1].split("> ")[-1]
                righe.append(("Dal volante: %s, %s. %s" % (voce, "uno in più" if m[1] > 0 else "uno in meno", senti(gioco, *m)), None))
                break
        self._di(righe + self._benzina(c["info"]))

    def setup_testo(self, info):
        """q29b: una riga per la checklist pre-gara: quale setup e' caricato (o da caricare). None se non si sa."""
        with self._l:
            c = self.d["combo"].get("%s|%s|%s" % (info.get("gioco") or ACC, info.get("auto"), info.get("pista")))
            if not c:
                return None
            f = c.get("da_fare")
            if f and not f.get("errore") and f.get("carica"):
                if c["info"]["gioco"] == LMU and f.get("tipo") == "partenza" and not f.get("file_trovato"):
                    return "Setup: carica quello di base del gioco per quest'auto."
                return "Setup: carica «%s», preparato ai box." % nome_voce(f["carica"])
            if c.get("caricato"):
                return "Setup caricato: «%s»." % nome_voce(c["caricato"])
            return None

    def passi_di(self, info):
        """q29: i setup provati su questa auto e pista (copia), per la memoria dell'ingegnere."""
        with self._l:
            c = self.d["combo"].get("%s|%s|%s" % (info.get("gioco") or ACC, info.get("auto"), info.get("pista")))
            return [dict(p) for p in (c or {}).get("passi") or []]

    def _frase_ricordo(self, c):
        """«L'altra volta a Imola avevi sottosterzo...»: una volta ogni tanto per auto e pista, uguale se l'annuncio si rifa' subito."""
        if not self.ricordo:
            return []
        k = "%s|%s|%s" % (c["info"]["gioco"], c["info"].get("auto"), c["info"].get("pista"))
        ora = time.time()
        prima = self._ricordo_ts.get(k)
        if prima and 600 < ora - prima < 12 * 3600:
            return []
        try:
            t = self.ricordo(c["info"], c.get("passi") or [])
        except Exception:
            t = None
        if not t:
            return []
        if not prima or ora - prima >= 12 * 3600:
            self._ricordo_ts[k] = ora
        return [(t, None)]

    def _annuncia(self, c, pochi=False):
        gioco, f = c["info"]["gioco"], c.get("da_fare")
        c["sentito"] = False
        if f and f.get("errore"):
            self._di([(f["errore"], None)])
            return
        if not f:
            testo = ("Pochi giri per cambiare qualcosa: " if pochi else "") + "il setup va bene così, puoi uscire tranquillo."
            self._di(self._frase_ricordo(c) + [(testo[0].upper() + testo[1:], None)] + self._benzina(c["info"]))
            return
        righe = []
        if f.get("solo_volante"):
            righe.append(("Il setup resta lo stesso. Cambia solo questo.", 0))
        elif gioco == ACC:
            righe.append(("Ho preparato il setup nuovo. Carica: %s." % nome_voce(f["carica"]), 0))
        elif f.get("tipo") == "partenza" and gioco == LMU:
            n = len(f["modifiche"])
            if f.get("file_trovato"):
                righe.append(("Prima di uscire carica il setup «%s»." % f["carica"], 0))
            else:
                righe.append(("Prima di uscire carica il setup di base del gioco per quest'auto.", 0))
            if n:
                righe.append(("Poi %s, sono anche sullo schermo." % ("una modifica" if n == 1 else "%d modifiche" % n), 0))
        elif f["modifiche"]:
            n = len(f["modifiche"])
            righe.append(("Ho %s. Te %s leggo con calma, sono anche sullo schermo."
                          % ("una modifica" if n == 1 else "%d modifiche" % n, "la" if n == 1 else "le"), 0))
        else:
            righe.append(("L'ultima prova è andata peggio: ricarica il setup %s." % nome_voce(f["carica"]), 0))
        righe = self._frase_ricordo(c) + righe
        detto = set()
        for i, m in enumerate(f["modifiche"], 1):
            voce = m["voce"].split("> ")[-1].split(" (")[0]
            quanto = valore_voce(gioco, m)
            capo = "Dal volante, " if m["id"] in VOLANTE else "Questa mettila tu, " if gioco == ACC and m["a_mano"] else ""
            frase = "%s%s: %s." % (capo, voce if not capo or voce[1:2].isupper() else voce[0].lower() + voce[1:], quanto)
            if m["senti"] and m["senti"] not in detto:
                frase += " " + m["senti"]
                detto.add(m["senti"])
            righe.append((frase[0].upper() + frase[1:], i))
        righe += self._benzina(c["info"])
        if f.get("benzina"):
            righe.append((f["benzina"], None))
        if f.get("solo_volante"):
            righe.append(("Poi puoi uscire tranquillo.", None))
        elif gioco == ACC:
            righe.append(("Il tuo setup di partenza non l'ho toccato. Caricalo, poi esci.", None))
        elif f["modifiche"]:
            righe.append(("Poi salva %s: %s." % ("sopra lo stesso nome" if f["sovrascrive"] else "con un nome nuovo", nome_voce(f["salva"])),
                          len(f["modifiche"]) + 1))
        self._di(righe)

    def per_radio(self, d):
        """Righe per l'ingegnere: cosa ha detto Otto, cosa si è misurato, che setup è pronto."""
        info = self._info(d)
        with self._l:
            c = self.d["combo"].get("%s|%s|%s" % (info["gioco"], info.get("auto"), info.get("pista")))
            if not c:
                return ["SETUP IN USO: non letto. Se lo chiede dì: «Non so quale setup hai caricato.»",
                        "SETUP NUOVO: nessuno ancora. Lo prepari tu in automatico quando rientra ai box."]
            r = ["SETUP IN USO: %s" % ("«%s» (letto dai dati)." % nome_voce(c["caricato"]) if c.get("caricato") else
                                       "non letto. Se lo chiede dì: «Non so quale setup hai caricato.»")]
            if c.get("sensazioni"):
                r.append("GIÀ ANNOTATO DA OTTO per il prossimo setup: " + " ".join(TESTI.get(x, x) for x in c["sensazioni"]))
            if c.get("diagnosi") and c["diagnosi"]["problemi"]:
                r.append("MISURATO nell'ultima uscita: " + " ".join(p["testo"] for p in c["diagnosi"]["problemi"][:3]))
            f = c.get("da_fare")
            passo = c["passi"][-1] if c["passi"] else None
            if f and not f.get("errore"):
                r.append("SETUP NUOVO PRONTO: %s. Modifiche: %s" % (
                    "stesso file, solo dal volante" if f.get("solo_volante") else f.get("carica") if info["gioco"] == ACC else f.get("salva"),
                    " | ".join("%s %s (sentirà: %s)" % (m["voce"].split("> ")[-1], valore_voce(info["gioco"], m), m.get("senti", ""))
                               for m in f["modifiche"]) or "nessuna, torna al setup di prima"))
            elif f:
                r.append("SETUP NUOVO: non riuscito. " + f["errore"])
            else:
                r.append("SETUP NUOVO: nessuno in attesa.")
                if passo and passo["modifiche"]:
                    r.append("ULTIME MODIFICHE FATTE (%s): %s" % (passo["nome"], " | ".join(
                        "%s %s (%s)" % (m["voce"].split("> ")[-1], m["nuovo"], senti(info["gioco"], m["id"], m["passi"])) for m in passo["modifiche"])))
            if self.parco_chiuso(info):
                r.append("PARCO CHIUSO: il setup non si può cambiare, solo le regolazioni dal volante.")
            return r

    def analizza_adesso(self):
        with self._l:
            u = self.raccolta.adesso()
            if not u:
                return False
            self.raccolta._azzera()
            self.uscita(u)
            return True

    def _sapere(self, info):
        return self.d["sapere"].setdefault("%s|%s" % (info["gioco"], info["auto"]), {})

    def uscita(self, u):
        info = u["info"]
        if info.get("gioco") not in MENU:
            return
        misurata = bool(u["campioni"])
        c = self._combo(info)
        detti = c.pop("sensazioni", [])
        if misurata:
            diag = diagnosi(u)
            c["uscite"] += 1
        else:                                       # solo parole: si parte da quello che si era già misurato
            vecchia = c.get("diagnosi") if c.get("da_fare") else None
            diag = {"giri": 0, "punteggio": 0, "bilancio_letto": False, "problemi": [], "extra": {}}
            if vecchia:
                diag.update({k: vecchia[k] for k in diag if k in vecchia})
        ultimo = c["passi"][-1] if c["passi"] else None
        verdetto = next((x for x in reversed(detti) if x in ("meglio", "peggio")), None)
        # esito della modifica provata: conta quello che dice Otto, altrimenti i dati
        if ultimo and ultimo["esito"] is None and (misurata or verdetto):
            prima = ultimo.get("prima")
            ultimo["esito"] = verdetto or (confronta(prima, diag) if prima else "partenza")
            if prima:
                if misurata:
                    a, ora = {p["id"] for p in prima["problemi"]}, {p["id"] for p in diag["problemi"]}
                    ultimo["migliorato"] = [TESTI[x] for x in PRIORITA if x in a - ora]
                    ultimo["peggiorato"] = [TESTI[x] for x in PRIORITA if x in ora - a]
                if ultimo["esito"] != "uguale" and not ultimo.get("ritorno"):
                    for m in ultimo["modifiche"]:
                        s = self._sapere(info).setdefault("%s:%+d" % (m["id"], m["passi"]), [0, 0])
                        s[0 if ultimo["esito"] == "meglio" else 1] += 1
        miei = [x for x in detti if x in TESTI]
        if miei:
            via = {y for x in miei for y in OPPOSTI.get(x, ())} | set(miei)
            diag["problemi"] = ([{"id": x, "testo": TESTI[x], "intensita": 1.0, "detto": True} for x in miei]
                                + [p for p in diag["problemi"] if p["id"] not in via])
        elif "va_bene" in detti:
            diag["problemi"] = [p for p in diag["problemi"] if p["id"] == "pressioni"]
        c["diagnosi"] = {"quando": time.strftime("%d/%m %H:%M"), "giri": diag["giri"], "punteggio": diag["punteggio"],
                         "problemi": diag["problemi"], "bilancio_letto": diag["bilancio_letto"], "extra": diag["extra"]}
        c["da_fare"] = None
        if ultimo and ultimo["esito"] == "peggio" and not ultimo.get("ritorno") and not miei:
            self._ritorno(c, ultimo)
        elif diag["problemi"]:
            self._proponi(c, diag)
        self._salva()

    def _contesto(self, c):
        info, live = c["info"], self.live if self.live.get("auto") == c["info"]["auto"] else {}
        out = {"setup_f1": live.get("setup_f1"), "ripartizione_freno": live.get("ripartizione_freno"),
               "tc": live.get("tc") if live.get("tc") is not None else live.get("controllo_trazione"),
               "abs": live.get("abs_livello")}
        if info["gioco"] == LMU:
            out["svm"] = valori_lmu(live.get("cartella_utente") or self.d.get("cartella_lmu"), c["caricato"])
            if live.get("cartella_utente"):
                self.d["cartella_lmu"] = live["cartella_utente"]
        return out

    def _crea(self, c, scelte, tipo, nota="", scrivi_lmu=False):
        """Prepara la scheda «Setup da fare»; per ACC scrive subito il file nuovo (t02: anche per LMU, se `scrivi_lmu`)."""
        info, gioco = c["info"], c["info"]["gioco"]
        corto = pista_corta(info["pista"], info.get("nome_pista"))
        numero = max([x["numero"] for x in self.d["combo"].values() if x.get("info", {}).get("gioco") == gioco
                      and pista_corta(x["info"]["pista"], x["info"].get("nome_pista")) == corto] + [0]) + 1
        carica, salva, sovrascrive, scritte, errore = c["caricato"], None, False, None, None
        svm, file_svm, motivo_svm = None, None, None
        solo_volante = gioco == ACC and bool(scelte) and not any(MENU[ACC][m["id"]][2] for m in scelte)
        if solo_volante:                # niente da scrivere nel file: il setup resta quello
            carica = salva = c["caricato"] or sorgente_acc(info["auto"], info["pista"])[1]
            carica = salva = str(carica or "quello che hai").replace(".json", "")
            numero = c["numero"]
        elif gioco == ACC:
            cartella, sorgente = sorgente_acc(info["auto"], info["pista"], c["caricato"])
            if not cartella:
                errore = ("In ACC non c'è ancora un setup salvato per questa auto e pista. Una volta sola: nel garage "
                          "salva il setup che hai (con qualsiasi nome), poi tocca di nuovo il tasto.")
            else:
                while os.path.exists(os.path.join(cartella, "SMX-%s-%02d.json" % (corto, numero))):
                    numero += 1
                salva = "SMX-%s-%02d" % (corto, numero)
                try:
                    scritte = scrivi_acc(cartella, sorgente, salva, scelte)
                except (OSError, ValueError, KeyError):
                    errore, salva = "Non sono riuscito a scrivere il file del setup. Nessun tuo file è stato toccato.", None
                carica = salva
                nota = (nota + " Parte da «%s», che resta com'è." % sorgente[:-5]).strip()
        else:
            # 10/12: Otto non vuole un nome nuovo ogni volta: se ha già un setup di Simapex lo salva sopra, e gli diciamo quale
            sovrascrive = bool(scelte and str(c["caricato"] or "").startswith("SMX-"))
            if sovrascrive:
                salva, numero = c["caricato"], c["numero"]
            else:
                salva = "SMX-%s-%02d" % (corto, numero)
            carica = carica or ("quello predefinito del gioco" if gioco == LMU else "quello che hai adesso")
            if scrivi_lmu and gioco == LMU and scelte:
                svm, file_svm, motivo_svm, sorg = self._svm_nuovo(c, scelte, corto)
                if svm:
                    salva, sovrascrive, carica = file_svm["nome"], False, sorg
                    nota = ("%s Ho preparato il file «%s»: è una copia di «%s» con le sole modifiche qui sotto; «%s» resta com'è."
                            % (nota, salva, sorg, sorg)).strip()
        if errore:
            c["da_fare"] = {"tipo": tipo, "errore": errore, "modifiche": []}
            return
        ctx = self._contesto(c)
        righe = sorted((riga_modifica(gioco, m, ctx, scritte, svm) for m in scelte), key=lambda r: r["ordine"])
        c["da_fare"] = {"tipo": tipo, "carica": carica, "salva": salva, "sovrascrive": sovrascrive, "numero": numero,
                        "modifiche": righe, "nota": nota, "solo_volante": solo_volante}
        if gioco == LMU and scrivi_lmu:
            c["da_fare"]["file_scritto"] = bool(svm)
            if svm:
                c["da_fare"]["file_svm"] = file_svm["percorso"]
            else:
                c["da_fare"]["file_motivo"] = motivo_svm or ""

    def _svm_nuovo(self, c, scelte, corto):
        """t02: scrive il file .svm NUOVO (copia del setup in uso con le sole modifiche). Ritorna (scritte, {nome, percorso}, motivo, sorgente).
        Se qualcosa non è sicuro: (None, None, motivo, None) e non si scrive niente."""
        info = c["info"]
        live = self.live if self.live.get("auto") == info.get("auto") else {}
        cart = live.get("cartella_utente") or self.d.get("cartella_lmu")
        if not cart:
            return None, None, "Non so dove sono i setup di Le Mans Ultimate su questo PC.", None
        sorg = c.get("caricato")
        if not sorg or not ing_setup.trova_svm(cart, sorg):
            try:
                el = setup_prima_box.elenco(cart, info.get("auto"), info.get("pista"), info.get("nome_auto"), info.get("nome_pista"))
            except Exception:
                el = []
            el = [x for x in el if x["suo"]] or el
            sorg = el[0]["nome"] if el else None
        if not sorg:
            return None, None, "Non trovo il setup che hai in uso per questa auto e pista.", None
        richieste = []
        for m in scelte:
            chiave, passo = MENU[LMU][m["id"]][2], MENU[LMU][m["id"]][3]
            if isinstance(chiave, tuple):
                richieste.append({"id": m["id"], "chiave": chiave, "passi": m["passi"] * passo})
        if not richieste:
            return None, None, "Queste voci si cambiano solo dal garage o dal volante.", None
        origine = ing_setup.trova_svm(cart, sorg)
        nome = ing_setup.nome_nuovo(os.path.dirname(origine), corto)
        scritte, dove = ing_setup.scrivi_svm(cart, sorg, nome, richieste)
        if not scritte:
            return None, None, dove, None
        return scritte, {"nome": nome, "percorso": dove}, None, sorg

    def _proponi(self, c, diag):
        if len([p for p in c["passi"] if p.get("prima")]) >= MAX_USCITE and not any(p.get("detto") for p in diag["problemi"]):
            return
        provate = {}
        for p in c["passi"]:
            for m in p["modifiche"]:
                if p["esito"] == "peggio":
                    provate["%s:%+d" % (m["id"], m["passi"])] = True
        sapere = self._sapere(c["info"])
        vietate = set(provate) | {k for k, (b, m) in sapere.items() if m > b + 1}
        scelte = scegli(diag, c["info"]["gioco"], c["info"].get("classe"), vietate, sapere, MAX_CORREZIONI)
        if scelte:
            self._crea(c, scelte, "correzione")

    def _ritorno(self, c, ultimo):
        """L'ultima prova è andata peggio: si torna al setup di prima."""
        info = c["info"]
        if info["gioco"] != ACC and ultimo.get("sovrascritto") or not ultimo.get("da"):
            inverse = [{"id": m["id"], "passi": -m["passi"], "motivo": "Annulla l'ultima modifica: è andata peggio."}
                       for m in ultimo["modifiche"]]
            self._crea(c, inverse, "ritorno", "L'ultima prova è andata peggio: rimetti i valori di prima.")
            return
        c["da_fare"] = {"tipo": "ritorno", "carica": ultimo["da"], "salva": ultimo["da"], "sovrascrive": False,
                        "numero": c["numero"], "modifiche": [],
                        "nota": "L'ultima prova è andata peggio: ricarica il setup di prima, senza cambiare niente."}

    def partenza(self, info):
        """Setup di partenza: regole generali di classe, corrette con quello che su quest'auto ha già funzionato."""
        with self._l:
            c = self._combo(info)
            sapere = self._sapere(c["info"])
            gioco = info["gioco"]
            if gioco == LMU:
                return self._partenza_lmu(c, info, sapere)
            scelte = [{"id": k, "passi": v, "motivo": m} for k, v, m in PARTENZA[gioco]
                      if sapere.get("%s:%+d" % (k, v), [0, 0])[1] <= sapere.get("%s:%+d" % (k, v), [0, 0])[0]]
            visti = {s["id"] for s in scelte}
            for k, (b, m) in sorted(sapere.items()):
                nome, v = k.split(":")
                if b > m and nome not in visti and len(scelte) < 5 and not nome.startswith("press"):
                    scelte.append({"id": nome, "passi": int(v), "motivo": "Su quest'auto ha già funzionato."})
                    visti.add(nome)
            self._crea(c, scelte, "partenza", "Base di partenza: regole generali per rendere l'auto stabile, non ancora misurate su di te.")
            self._salva()

    def _partenza_lmu(self, c, info, sapere):
        """q26: prima di uscire in LMU: quale setup caricare (dai file veri, sola lettura) e 3-6 modifiche per il circuito."""
        live = self.live if self.live.get("auto") == info.get("auto") else {}
        cart = live.get("cartella_utente") or self.d.get("cartella_lmu")
        if live.get("cartella_utente"):
            self.d["cartella_lmu"] = live["cartella_utente"]
        try:
            trovati = setup_prima_box.elenco(cart, info.get("auto"), info.get("pista"), info.get("nome_auto"), info.get("nome_pista"))
        except Exception:
            trovati = []
        buoni = [p["nome"] for p in reversed(c.get("passi") or []) if p.get("esito") == "meglio" and p.get("nome")]
        nome, spiega = setup_prima_box.da_caricare(trovati, c.get("caricato"), buoni)
        if nome:
            c["caricato"] = nome
        tipo = setup_prima_box.tipo_circuito(info.get("pista"), info.get("nome_pista"))
        valori = valori_lmu(cart, nome) if nome else None
        vietate = {"%s:%+d" % (m["id"], m["passi"]) for p in c.get("passi") or [] if p.get("esito") == "peggio" for m in p["modifiche"]}
        scelte = setup_prima_box.modifiche(tipo, MENU[LMU], valori, vietate, sapere)
        for x in scelte:
            x["gruppo"] = x["id"]
        nota = "Circuito %s. %s Sono regole sicure di partenza: prima un'auto stabile, non il tempo." % (
            setup_prima_box.NOME_TIPO[tipo], spiega)
        self._crea(c, scelte, "partenza", nota)
        f = c.get("da_fare")
        if f and not f.get("errore"):
            f["carica"] = nome or "il setup di base del gioco per quest'auto"
            f["circuito"] = tipo
            f["file_trovato"] = bool(nome)
            r = self._benz_calcola(info, live)
            ben = r["testo"] if r else None
            if r:
                self.benzina_msg = {"testo": r["testo"], "litri": r["litri"], "giri": r["giri"], "soste": r["soste"], "ts": int(time.time())}
            if ben:
                f["benzina"] = ben
        c["prima_fatta"] = True
        self._salva()

    def _benz_calcola(self, info, d):
        """q28b: consiglio di benzina per la sessione che sta per partire, dai giri salvati (None se mancano i dati)."""
        st = None
        try:
            st = self.storico(info.get("auto"), info.get("pista")) if self.storico else None
        except Exception:
            st = None
        st = st or {}
        cons = st.get("consumo") or (self.consumo(info.get("auto"), info.get("pista")) if self.consumo else None) or d.get("consumo_gioco")
        giro_s = st.get("giro_s") or ((d.get("miglior_giro_ms") or 0) / 1000.0) or None
        minuti = (d.get("tempo_rimasto_s") or 0) / 60.0
        nome = str(d.get("tipo_sessione") or "").lower()
        tipo = ("Gara" if "gara" in nome or d.get("sessione") == 2 else "Qualifica" if "qualif" in nome or d.get("sessione") == 1 else "Prove")
        return benzina_gara.calcola(cons, giro_s, minuti=minuti or None, giri=d.get("giri_totali"),
                                    serbatoio=d.get("serbatoio") or st.get("serbatoio"), energia_giro=st.get("energia"),
                                    litri_ora=d.get("carburante"), tipo=tipo)

    def _benz_segna(self, info, d, r):
        self._benz = (("%s|%s|%s|%s" % (info.get("auto"), info.get("pista"), d.get("sessione"), d.get("tipo_sessione"))), d.get("tempo_sessione_s"))
        self.benzina_msg = {"testo": r["testo"], "litri": r["litri"], "giri": r["giri"], "soste": r["soste"], "ts": int(time.time())}

    def benzina_sessione(self, d):
        """q28b: a ogni sessione di Le Mans Ultimate, fermo ai box o prima del primo giro, l'ingegnere prepara la riga della benzina
        (una volta per sessione; si rifa' se la sessione riparte). Mai in pista, al massimo un conto ogni 10 secondi."""
        info = self._info(d)
        if (info["gioco"] != LMU or not info.get("auto") or not info.get("pista") or (d.get("velocita") or 0) > 5
                or not (d.get("in_box") or (d.get("giri_completati") or 0) == 0)):
            return
        ora = time.time()
        if ora - self._benz_ora < 10:
            return
        self._benz_ora = ora
        chiave = "%s|%s|%s|%s" % (info.get("auto"), info.get("pista"), d.get("sessione"), d.get("tipo_sessione"))
        ts = d.get("tempo_sessione_s")
        if self._benz and self._benz[0] == chiave and not (ts is not None and self._benz[1] is not None and ts < self._benz[1] - 30):
            return
        r = self._benz_calcola(info, d)
        if not r:
            return
        self._benz_segna(info, d, r)
        a = self.annuncio
        if a and time.time() * 1000 - a["id"] < 600000 and not any("Benzina per" in x["t"] for x in a["righe"]):
            a["righe"].append({"t": r["testo"], "p": None})        # c'e' gia' qualcosa da leggere ai box (setup): la benzina si aggiunge in fondo
        else:
            self._di([(r["testo"], None)])

    def prima_uscita(self, d):
        """Appena si vede auto+pista in LMU (anche fermi ai box, prima del primo giro): il setup di partenza è già pronto.
        Una volta sola per auto+pista, mai mentre si guida."""
        info = self._info(d)
        if (info["gioco"] != LMU or not info.get("auto") or not info.get("pista") or (d.get("velocita") or 0) > 5
                or not (d.get("in_box") or (d.get("giri_completati") or 0) == 0)):
            return
        k = "%s|%s|%s" % (info["gioco"], info["auto"], info["pista"])
        if k in self._provati:
            return
        self._provati.add(k)
        c = self.d["combo"].get(k)
        if not (c and (c.get("prima_fatta") or c.get("passi") or c.get("da_fare") or c.get("diagnosi"))):
            try:
                self.partenza(info)
            except Exception:
                pass
        try:      # q29: prima di uscire, «l'altra volta a Imola avevi...» (una frase, solo se c'e' qualcosa da ricordare)
            c = self.d["combo"].get(k) or self._combo(info)
            r = self._frase_ricordo(c)
            if r:
                a = self.annuncio
                if a and time.time() * 1000 - a["id"] < 600000:
                    a["righe"] = [{"t": t, "p": p} for t, p in r] + a["righe"]
                else:
                    self._di(r)
        except Exception:
            pass

    def conferma(self, fatto):
        """«Fatto»: il setup è nel gioco. Altrimenti la proposta si scarta."""
        with self._l:
            c = self.d["combo"].get(self.d.get("ultima") or "")
            if not c or not c.get("da_fare") or c["da_fare"].get("errore"):
                if c:
                    c["da_fare"] = None
                    self._salva()
                return None
            f, c["da_fare"] = c["da_fare"], None
            if not fatto:
                self._salva()
                return None
            prima = c["diagnosi"] if f["tipo"] != "partenza" else None
            c["passi"] = (c["passi"] + [{
                "quando": time.strftime("%d/%m %H:%M"), "tipo": f["tipo"], "nome": f["salva"],
                "da": None if f["tipo"] == "partenza" and c["info"]["gioco"] != ACC else c["caricato"],
                "sovrascritto": f["sovrascrive"], "ritorno": f["tipo"] == "ritorno",
                "modifiche": [{"id": m["id"], "passi": m["passi"], "voce": m["voce"], "nuovo": m["nuovo"],
                               "attuale": m.get("attuale"), "motivo": m.get("motivo"), "a_mano": m.get("a_mano", True),
                               "perche": m.get("perche")}
                              for m in f["modifiche"]],
                "carica": f.get("carica"), "prima": prima, "esito": None}])[-30:]
            c["caricato"], c["numero"] = f["salva"], max(c["numero"], f["numero"])
            self._salva()
            return {"gioco": c["info"]["gioco"], "nome": f["salva"]}

    def _scheda(self, c):
        """«Setup ai box» (0.79): le modifiche una sotto l'altra, nell'ordine del menu del gioco.
        Resta anche dopo che si è usciti dai box (si prende l'ultimo setup provato). None se non c'è niente da mostrare."""
        if not c or not c.get("info"):
            return None
        info, f = c["info"], c.get("da_fare")
        gioco = info.get("gioco")
        if f and not f.get("errore") and (f.get("modifiche") or f.get("carica")):
            mod, stato, nome = f.get("modifiche") or [], "da_fare", f.get("salva") or f.get("carica")
            quando, carica, salva = c.get("diagnosi", {}).get("quando", "") if c.get("diagnosi") else "", f.get("carica"), f.get("salva")
            sovrascrive = f.get("sovrascrive")
            extra = {"nota": str(f.get("nota") or "")[:300], "benzina": f.get("benzina") or "", "partenza": f.get("tipo") == "partenza",
                     "file_trovato": bool(f.get("file_trovato"))}
        else:
            extra = {}
            p = next((x for x in reversed(c.get("passi") or []) if x.get("modifiche")), None)
            if not p:
                return None
            mod, stato, nome, quando, carica, salva, sovrascrive = p["modifiche"], "fatto", p.get("nome"), p.get("quando", ""), p.get("carica"), None, False
        ordine = {k: v[0] for k, v in MENU.get(gioco, {}).items()}
        righe = []
        for m in sorted(mod, key=lambda x: ordine.get(x.get("id"), 99)):
            voce = str(m.get("voce") or "")
            prima = m.get("attuale")
            nuovo = str(m.get("nuovo") or "")
            prima = prima if prima not in (None, "quello che vedi") else ""
            if prima and nuovo[:1] in ("+", "−") and gioco == LMU:      # «P5 → +1 scatto» non si capisce: meglio «un scatto in più (ora P5)»
                nuovo, prima = "%s (ora %s)" % (valore_voce(gioco, dict(m, attuale="quello che vedi")), prima), ""
            righe.append({"parametro": voce.replace(">", "›"), "prima": prima,
                          "nuovo": nuovo, "motivo": str(m.get("motivo") or "")[:120],
                          "volante": m.get("id") in VOLANTE, "gia_nel_file": gioco in (ACC, LMU) and m.get("a_mano") is False,
                          "perche": str(m.get("perche") or "")[:240]})
        auto = info.get("nome_auto") or str(info.get("auto") or "").replace("lmu_", "").replace("f1_", "").replace("_", " ")
        firma = ",".join("%s:%+d" % (m.get("id"), m.get("passi") or 0) for m in mod)     # uguale prima e dopo l'uscita dai box
        return {"id": "%s|%s|%s|%s|%s" % (gioco, info.get("auto"), info.get("pista"), nome, firma), "stato": stato,
                "gioco": gioco, "auto": auto, "pista": info.get("nome_pista") or pista_corta(info.get("pista") or ""),
                "nome": nome or "", "quando": quando, "carica": carica or "", "salva": salva or "",
                "sovrascrive": bool(sovrascrive), "righe": righe, **extra}

    def scheda_box(self, gioco):
        """La scheda «Setup ai box» dell'ultimo lavoro di quel gioco (per il pacchetto del telefono)."""
        with self._l:
            return self._scheda(self._ultima_di(gioco))

    # ------------------------------------------------------------ t02: ingegnere di setup dopo la sessione

    def storico_modifiche(self, info, massimo=6):
        """Le modifiche fatte a quell'auto su quella pista: cosa, perché e come è andata dopo (dalla più recente)."""
        with self._l:
            c = self.d["combo"].get("%s|%s|%s" % (info.get("gioco") or ACC, info.get("auto"), info.get("pista")))
            out = []
            for p in reversed((c or {}).get("passi") or []):
                if not p.get("modifiche"):
                    continue
                out.append({"quando": p.get("quando", ""), "nome": p.get("nome", ""), "tipo": p.get("tipo", ""),
                            "modifiche": [{"cosa": "%s: %s" % (m.get("voce", ""), m.get("nuovo", "")),
                                           "perche": m.get("perche") or m.get("motivo") or ""} for m in p["modifiche"]],
                            "risultato": ing_setup.risultato(p.get("esito"), p.get("ritorno"))})
                if len(out) >= massimo:
                    break
            return out

    def storico_garage(self, massimo=15):
        """v01: lo storico delle modifiche di tutte le auto e piste, dalla più recente (per la schermata Garage)."""
        with self._l:
            tutti = []
            for chiave, c in (self.d.get("combo") or {}).items():
                parti = chiave.split("|")
                if len(parti) != 3:
                    continue
                for p in (c or {}).get("passi") or []:
                    if not p.get("modifiche"):
                        continue
                    tutti.append({"gioco": parti[0], "auto": parti[1], "pista": parti[2], "quando": p.get("quando", ""), "nome": p.get("nome", ""),
                                  "modifiche": [{"cosa": "%s: %s" % (m.get("voce", ""), m.get("nuovo", "")),
                                                 "perche": m.get("perche") or m.get("motivo") or ""} for m in p["modifiche"]],
                                  "risultato": ing_setup.risultato(p.get("esito"), p.get("ritorno"))})
            def quando(x):      # «20/12 10:00» -> (mese, giorno, ora); la data non ha l'anno, quindi vale l'ordine dentro l'anno
                try:
                    g, resto = x["quando"].split("/", 1)
                    m, ora = resto.split(" ", 1)
                    return (int(m), int(g), ora)
                except ValueError:
                    return (0, 0, "")
            tutti.sort(key=quando, reverse=True)
            return tutti[:massimo]

    @staticmethod
    def _problemi_uniti(diag, segnalazioni):
        """Telemetria + segnalazioni del pilota in un'unica lista di problemi, con chi li ha visti: «dati», «tu», «tu e i dati»."""
        mie = []
        for s in segnalazioni or []:
            k = s.get("k")
            if k in RIMEDI and k not in mie:
                mie.append(k)
        via = {y for k in mie for y in OPPOSTI.get(k, ())}
        dati = {p["id"]: p for p in (diag or {}).get("problemi") or [] if p["id"] not in via or p["id"] in mie}
        out = []
        for k in mie:
            if k in dati:
                p = dict(dati[k], intensita=min(2.0, round(dati[k]["intensita"] + 0.5, 2)), fonte="tu e i dati")
            else:
                p = {"id": k, "testo": TESTI[k], "intensita": 1.0, "detto": True, "fonte": "tu"}
            out.append(p)
        out += [dict(p, fonte="i dati") for k, p in dati.items() if k not in mie]
        rango = {k: i for i, k in enumerate(PRIORITA)}
        out.sort(key=lambda p: (p["fonte"] == "i dati", rango.get(p["id"], 99)))
        return out

    def dopo_sessione(self, info, segnalazioni=None):
        """t02: a fine sessione incrocia le segnalazioni del pilota con la telemetria già calcolata (bilancio, bloccaggi,
        temperature, pressioni) e propone 1-2 modifiche, ognuna col perché. ACC e LMU: file NUOVO se è sicuro scriverlo; F1: a mano.
        Ritorna il blocco per il debriefing, o None se non c'è niente da dire."""
        info = dict(info or {})
        if info.get("gioco") not in MENU or not info.get("auto") or not info.get("pista"):
            return None
        with self._l:
            c = self._combo(info)
            if self.parco_chiuso(info):
                return {"modifiche": [], "file": None, "file_scritto": False, "ritorno": False,
                        "testo": "Parco chiuso: il setup non si tocca, restano solo le regolazioni dal volante.",
                        "storico": self.storico_modifiche(info)}
            f = c.get("da_fare")
            lmu_senza_file = (f and not f.get("errore") and f.get("tipo") in ("correzione", "partenza") and info["gioco"] == LMU
                              and f.get("modifiche") and "file_scritto" not in f)
            if lmu_senza_file:                  # proposta nata ai box, senza file: la rifaccio con il file (non c'è niente da buttare)
                scelte = [{"id": m["id"], "passi": m["passi"], "motivo": m.get("motivo") or "", "gruppo": m["id"]} for m in f["modifiche"]]
                self._crea(c, scelte[:MAX_CORREZIONI], f["tipo"], f.get("nota") or "", scrivi_lmu=True)
            elif not f or f.get("errore"):
                diag = dict((c.get("diagnosi") or {}), problemi=self._problemi_uniti(c.get("diagnosi"), segnalazioni))
                if diag["problemi"]:
                    provate = {"%s:%+d" % (m["id"], m["passi"]) for p in c["passi"] if p.get("esito") == "peggio" for m in p["modifiche"]}
                    sapere = self._sapere(info)
                    vietate = provate | {k for k, (b, m) in sapere.items() if m > b + 1}
                    diag.setdefault("extra", {})
                    scelte = scegli(diag, info["gioco"], info.get("classe"), vietate, sapere, MAX_CORREZIONI)
                    if scelte:
                        fonti = {p["id"]: p["fonte"] for p in diag["problemi"]}
                        for s in scelte:
                            s["fonte"] = next((fonti[k] for k in fonti if TESTI.get(k) == s["motivo"]), "i dati")
                        self._crea(c, scelte, "correzione", scrivi_lmu=True)
                        f = c.get("da_fare")
                        if f and not f.get("errore"):
                            for r, m in zip(sorted(scelte, key=lambda s: MENU[info["gioco"]][s["id"]][0]), f["modifiche"]):
                                m["fonte"] = r.get("fonte", "i dati")
            self._salva()
            return self._blocco_debrief(c, info)

    def _blocco_debrief(self, c, info):
        f = c.get("da_fare")
        gioco = info["gioco"]
        base = {"modifiche": [], "file": None, "file_scritto": False, "ritorno": False, "gioco": gioco,
                "storico": self.storico_modifiche(info)}
        if not f or f.get("errore"):
            base["testo"] = (f or {}).get("errore") or "Nessuna modifica al setup: i dati e le tue segnalazioni non indicano un problema chiaro. Guida e tieni questo setup."
            return base
        righe = f.get("modifiche") or []
        base["ritorno"] = f.get("tipo") == "ritorno"
        base["modifiche"] = [{"id": r["id"], "voce": r["voce"].replace(">", "›"), "prima": r["attuale"] if r["attuale"] != "quello che vedi" else "",
                              "nuovo": r["nuovo"], "frase": r.get("perche") or "", "fonte": r.get("fonte") or "i dati", "a_mano": bool(r.get("a_mano")),
                              "volante": r["id"] in VOLANTE} for r in righe]
        scritto = bool(f.get("file_scritto")) or (gioco == ACC and not f.get("solo_volante") and f.get("salva") and any(not r.get("a_mano") for r in righe))
        base["file_scritto"] = scritto
        base["file"] = f.get("salva") if scritto else None
        a_mano = [m for m in base["modifiche"] if m["a_mano"]]
        if not righe:
            base["testo"] = f.get("nota") or "Ricarica il setup di prima."
        elif scritto:
            t = "File pronto: «%s». Nel garage di %s caricalo; «%s» non è stato toccato." % (f["salva"], gioco, f.get("carica") or "il tuo setup")
            if a_mano:
                t += " Queste voci si cambiano a mano: %s." % "; ".join("%s %s" % (m["voce"], m["nuovo"]) for m in a_mano)
            base["testo"] = t
        else:
            perche = ""
            if gioco == LMU and f.get("file_motivo"):
                perche = " (niente file: %s)" % f["file_motivo"].rstrip(".")
            base["testo"] = "Cambia a mano nel garage%s: %s." % (perche, "; ".join("%s %s" % (m["voce"], m["nuovo"]) for m in base["modifiche"]))
        return base

    def spuntato(self):
        """Dal telefono: tutte le caselle spuntate = il setup nuovo è nel gioco (come averlo sentito tutto)."""
        with self._l:
            c = self.d["combo"].get(self.d.get("ultima") or "")
            if c and c.get("da_fare") and not c["da_fare"].get("errore"):
                c["sentito"] = True
                self._salva()
                return True
            return False

    def riepilogo_setup(self, massimo=6):
        """Setup salvati e provati, per la consultazione dal telefono (solo lettura, i piu recenti prima)."""
        with self._l:
            out = []
            for chiave, c in (self.d.get("combo") or {}).items():
                info = c.get("info") or {}
                passi = c.get("passi") or []
                if not passi and not c.get("caricato"):
                    continue
                out.append({"gioco": info.get("gioco", ""), "auto": info.get("nome_auto") or str(info.get("auto", "")).replace("lmu_", "").replace("f1_", "").replace("_", " "),
                            "pista": info.get("nome_pista") or str(info.get("pista", "")), "caricato": c.get("caricato") or "",
                            "ultimo": (passi[-1].get("ts") or 0) if passi else 0,
                            "storia": [{"quando": p.get("quando", ""), "nome": p.get("nome", ""), "esito": p.get("esito") or "",
                                        "modifiche": ["%s: %s" % (m.get("voce", ""), m.get("nuovo", "")) for m in p.get("modifiche", [])][:4]}
                                       for p in reversed(passi[-5:])]})
            out.sort(key=lambda x: -x["ultimo"])
            per, tenuti = {}, []
            for x in out:       # al massimo «massimo» per gioco: così ogni gioco ha i suoi
                per[x["gioco"]] = per.get(x["gioco"], 0) + 1
                if per[x["gioco"]] <= massimo:
                    tenuti.append(x)
            return tenuti

    def _ultima_di(self, gioco):
        """L'ultima auto/pista su cui si è lavorato in quel gioco (le combinazioni sono salvate in ordine di arrivo)."""
        u = self.d["combo"].get(self.d.get("ultima") or "")
        if u and (u.get("info") or {}).get("gioco") == gioco:
            return u
        for c in reversed(list(self.d["combo"].values())):
            if (c.get("info") or {}).get("gioco") == gioco:
                return c
        return None

    def scegli_ultima(self, gioco):
        """I comandi della schermata agiscono sul lavoro del gioco scelto."""
        with self._l:
            c = self._ultima_di(gioco)
            if c and c.get("info"):
                i = c["info"]
                self.d["ultima"] = "%s|%s|%s" % (i["gioco"], i["auto"], i["pista"])

    def vista(self, info_live=None, gioco=None):
        """Tutto quello che serve alla schermata. Con «gioco» si vede solo il lavoro di quel gioco (mai quello di un altro)."""
        with self._l:
            if info_live and info_live.get("gioco") in MENU and info_live.get("auto") and info_live.get("pista")                     and (not gioco or info_live.get("gioco") == gioco):
                c = self._combo(info_live)
            elif gioco:
                c = self._ultima_di(gioco)
            else:
                c = self.d["combo"].get(self.d.get("ultima") or "")
            if not c:
                return {"vuoto": True}
            info = c["info"]
            auto = info.get("nome_auto") or info["auto"].replace("lmu_", "").replace("f1_", "").replace("_", " ")
            pista = info.get("nome_pista") or pista_corta(info["pista"])
            diag, ultimo = c.get("diagnosi"), (c["passi"][-1] if c["passi"] else None)
            guidabile = bool(diag and not diag["problemi"])
            funziona, prova = "Ancora niente di provato.", "Fai 2 o 3 giri e rientra ai box."
            buoni = [p for p in c["passi"] if p["esito"] == "meglio" and p["modifiche"]]
            if buoni:
                funziona = "; ".join("%s (%s)" % (m["voce"].split("> ")[-1], "più" if m["passi"] > 0 else "meno") for m in buoni[-1]["modifiche"])
            if guidabile:
                funziona, prova = "Auto guidabile: tieni «%s»." % (c["caricato"] or "questo setup"), "Non cambiare niente: ora lavora sui tempi."
            elif c.get("da_fare"):
                prova = "Fai la scheda qui sopra, poi 2 o 3 giri."
            elif diag and len([p for p in c["passi"] if p.get("prima")]) >= MAX_USCITE:
                prova = "Già %d prove: tieni il migliore e guida. Il resto è più guida che setup." % MAX_USCITE
            detto = self.annuncio["righe"][0]["t"] if self.annuncio and not c.get("da_fare") else None
            return {"vuoto": False, "detto": detto, "scheda": self._scheda(c), "titolo": "Setup: %s, %s, %s" % (c["caricato"] or "senza nome", auto, pista),
                    "gioco": info["gioco"], "caricato": c["caricato"], "da_fare": c.get("da_fare"), "diagnosi": diag,
                    "giri_ora": self.raccolta.giri, "guidabile": guidabile, "funziona": funziona, "prova": prova,
                    "storia": [{"quando": p["quando"], "nome": p["nome"], "esito": p["esito"], "tipo": p["tipo"],
                                "modifiche": ["%s: %s" % (m["voce"], m["nuovo"]) for m in p["modifiche"]],
                                "risultato": ing_setup.risultato(p["esito"], p.get("ritorno")),
                                "migliorato": p.get("migliorato", []), "peggiorato": p.get("peggiorato", [])}
                               for p in reversed(c["passi"][-10:])],
                    "info": info}


def consiglio_gara(pista, nome_pista="", classe=""):
    """q26: il setup consigliato per una gara in calendario (Le Mans Ultimate), senza auto in mano: voci nell'ordine del menu,
    con il passo da fare partendo dal setup di base. Solo regole sicure per il tipo di circuito."""
    tipo = setup_prima_box.tipo_circuito(pista, nome_pista)
    scelte = setup_prima_box.modifiche(tipo, MENU[LMU])
    righe = sorted((riga_modifica(LMU, m, {}) for m in scelte), key=lambda r: r["ordine"])
    return {"circuito": setup_prima_box.NOME_TIPO[tipo],
            "carica": "il setup di base del gioco per la tua auto (o il tuo setup salvato per questa pista, se ce l'hai)",
            "righe": [{"voce": r["voce"].replace(">", "›"), "cosa": valore_voce(LMU, dict(r, attuale="quello che vedi")), "motivo": r["motivo"]}
                      for r in righe],
            "nota": "Regole sicure di partenza: prima un'auto stabile, non il tempo. Il giorno della gara, in garage, Simapex le adatta al tuo setup vero."}


def annota_gare(voci, giri=None):
    """Aggiunge «setup» alle voci del calendario di Le Mans Ultimate (pista = ultima parte del titolo «campionato · pista»).
    q28b: con i giri salvati aggiunge anche «benzina» (quanta ne serve per la gara, dai tuoi giri su quella pista)."""
    for v in voci:
        try:
            if (v.get("gioco") or LMU) == LMU and " · " in str(v.get("titolo") or ""):
                pista = str(v.get("titolo") or "").split(" · ")[-1]
                if pista:
                    v["setup"] = consiglio_gara(pista)
                    if giri and v.get("sessioni"):
                        b = benzina_gara.per_gara_calendario(giri, pista, v.get("auto"), v.get("sessioni"))
                        if b:
                            v["benzina"] = b
        except Exception:
            pass
    return voci
