# -*- coding: utf-8 -*-
"""q26: prima di uscire dai box in Le Mans Ultimate, anche la prima volta su quell'auto/pista.

1) QUALE SETUP CARICARE: si guardano i file veri del gioco (cartella utente di LMU, SOLO LETTURA, una volta per
   auto+pista e solo da fermi). Si sceglie prima quello che Otto aveva già salvato e che ha funzionato, poi l'ultimo
   suo per quella pista/auto; se non ce n'è, si manda al setup di base del gioco (senza inventarne il nome).
2) MODIFICHE: da 3 a 6 al massimo, regole sicure per tipo di circuito, ordine del menu. Una voce LMU si propone con
   valore «prima -> nuovo» SOLO se la sua riga esiste nel file letto; senza file si dà il passo («un scatto in più»).
Priorità: auto guidabile e stabile, non il tempo assoluto. Niente chiamate all'IA, niente rete."""
import glob
import os
import re
import unicodedata

from . import carriera

# tipo di circuito per chiave pista (stesse parole di carriera.CHIAVI_PISTA)
TIPI = {
    "veloce": ("spa", "francorchamps", "monza", "le mans", "sarthe", "lemans", "fuji", "bahrain", "sakhir", "qatar", "lusail", "losail", "silverstone"),
    "tecnico": ("imola", "enzo", "misano", "zandvoort", "interlagos", "portim", "algarve", "brands", "barcelona", "catalun", "cota", "americas", "paul ricard", "ricard"),
    "sconnesso": ("sebring",),
}
NOME_TIPO = {"veloce": "veloce, con rettilinei lunghi", "tecnico": "tecnico, con molte frenate e curve lente",
             "sconnesso": "molto sconnesso, con dossi forti", "misto": "misto"}

# (id come in squadra.MENU, passi, motivo semplice). Prima la stabilità, poi il resto. L'ordine finale lo dà il menu.
REGOLE = {
    "veloce": [("bil", 1, "Frenate forti in fondo ai rettilinei: più freno davanti, l'auto resta dritta."),
               ("ala", -1, "Rettilinei lunghi: un po' meno resistenza, ma ancora stabile in curva veloce."),
               ("tc", 1, "Più controllo trazione finché non conosci le uscite."),
               ("barra_post", -1, "Dietro più morbido: più aderenza in uscita.")],
    "tecnico": [("ala", 1, "Tante curve lente e frenate: più carico, l'auto è più stabile."),
                ("bil", 1, "Più freno davanti: meno rischio di bloccare le gomme dietro in staccata."),
                ("tc", 1, "Uscite lente dalle curve: più controllo trazione, niente pattinamenti."),
                ("barra_post", -1, "Dietro più morbido: più aderenza in uscita dalle curve lente.")],
    "sconnesso": [("alt_ant", 1, "Dossi forti: l'auto un po' più alta davanti non tocca a terra."),
                  ("alt_post", 1, "Dossi forti: un po' più alta anche dietro, non tocca a terra."),
                  ("tc", 1, "Asfalto sconnesso: più controllo trazione in uscita."),
                  ("barra_post", -1, "Dietro più morbido: segue meglio i dossi e tiene aderenza."),
                  ("bil", 1, "Più freno davanti: l'auto frena dritta anche sui dossi.")],
    "misto": [("ala", 1, "Più carico dietro: auto più stabile."), ("tc", 1, "Più controllo trazione finché non conosci la pista."),
              ("barra_post", -1, "Dietro più morbido: più aderenza in uscita."), ("bil", 1, "Più stabile in frenata.")],
}
MASSIMO = 6


def _piano(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _n(t):
    return re.sub(r"[^a-z0-9]", "", _piano(t))


def tipo_circuito(pista, nome_pista=""):
    testo = _piano("%s %s" % (nome_pista or "", pista or "")).replace("_", " ")
    for tipo, chiavi in TIPI.items():
        for k in chiavi:
            if k == "spa":
                if re.search(r"(^|\W)spa(\W|$)", testo):
                    return tipo
            elif k in testo:
                return tipo
    return "misto"


def _parole_auto(auto, nome_auto):
    t = _piano("%s %s" % (nome_auto or "", re.sub(r"^lmu_", "", str(auto or "")))).replace("_", " ")
    return [p for p in re.findall(r"[a-z0-9]+", t) if p not in ("lmgt3", "evo", "lmu", "gt3", "lmp2", "hypercar") and len(p) > 2 or p.isdigit()]


def elenco(cartella_utente, auto, pista, nome_auto="", nome_pista="", massimo=200):
    """File .svm (solo lettura) della pista e dell'auto: [{nome, cartella, modificato, suo, cerca_auto}] dal più recente.
    «suo» = non è uno di quelli che scrive Simapex (SMX-... o «Simapex ...»)."""
    if not cartella_utente or not os.path.isdir(cartella_utente):
        return []
    parole = _parole_auto(auto, nome_auto)
    testo = _piano("%s %s" % (nome_pista or "", pista or "")).replace("_", " ")
    alias = set()
    for nome, chiavi in carriera.CHIAVI_PISTA.items():          # stessa pista con nomi diversi: «Enzo e Dino Ferrari» = Imola
        if any(re.search(r"(^|\W)spa(\W|$)", testo) if k == "spa" else _piano(k).replace("_", " ") in testo for k in chiavi):
            alias |= {_n(k) for k in chiavi if k != "spa"} | {_n(nome)}
    alias |= {k for k in re.findall(r"[a-z0-9]+", testo) if len(k) > 3 and k not in ("autodromo", "circuit", "international", "raceway", "circuito")}
    alias.discard("")
    out, visti = [], 0
    for base in (cartella_utente, os.path.join(cartella_utente, "player")):
        for f in glob.glob(os.path.join(glob.escape(base), "Settings", "*", "*.svm")):
            visti += 1
            if visti > massimo:
                break
            cart = os.path.basename(os.path.dirname(f))
            if not (any(k in _n(cart) for k in alias) or (_n(cart) == "spa" and re.search(r"(^|\W)spa(\W|$)", testo))):
                continue
            try:
                with open(f, "r", encoding="utf-8", errors="replace") as h:
                    testa = h.read(6000)
                mod = os.path.getmtime(f)
            except OSError:
                continue
            nome = os.path.basename(f)[:-4]
            ident = _n(nome + " " + testa)
            if parole and not all(_n(p) in ident for p in parole[:2]):
                continue
            out.append({"nome": nome, "cartella": cart, "modificato": mod, "suo": not re.match(r"^(SMX-|Simapex )", nome, re.I)})
    out.sort(key=lambda x: -x["modificato"])
    return out


def da_caricare(file_trovati, caricato=None, buoni=()):
    """(nome, spiegazione). Prima uno che ha funzionato, poi l'ultimo suo; senza file: il setup base del gioco."""
    nomi = {x["nome"]: x for x in file_trovati}
    for b in buoni:
        if b in nomi:
            return b, "L'hai già provato su questa pista e andava bene."
    if caricato and caricato in nomi:
        return caricato, "È quello che avevi caricato l'ultima volta."
    suoi = [x for x in file_trovati if x["suo"]]
    if suoi:
        return suoi[0]["nome"], "È il tuo ultimo setup salvato per questa auto e questa pista."
    return None, ("Non ho trovato setup tuoi per questa auto e pista. Nel garage apri «Setup», poi «Carica», "
                  "e scegli il setup di base del gioco per questa auto: poi fai le modifiche qui sotto.")


def modifiche(tipo, menu_lmu, valori=None, vietate=(), sapere=None):
    """Da 3 a 6 modifiche per il tipo di circuito. Con i valori veri del file, si tengono solo le voci presenti nel file."""
    sapere = sapere or {}
    out = []
    for k, v, motivo in REGOLE.get(tipo) or REGOLE["misto"]:
        if k not in menu_lmu or "%s:%+d" % (k, v) in vietate:
            continue
        b, m = sapere.get("%s:%+d" % (k, v), [0, 0])
        if m > b:                       # su quest'auto è già andata peggio
            continue
        chiave = menu_lmu[k][2]
        if valori and chiave and chiave not in valori:      # voce che nel file vero non c'è: non la propongo
            continue
        out.append({"id": k, "passi": v, "motivo": motivo})
    return out[:MASSIMO]


def benzina(consumo_litri, giri=None, minuti=None, giro_s=None, serbatoio=None):
    """Riga di benzina per la durata della sessione. None se mancano i dati (mai a caso)."""
    if not consumo_litri or consumo_litri <= 0:
        return None
    if not giri and minuti and giro_s and giro_s > 30:
        giri = int(minuti * 60 / giro_s) + 1
    if not giri:
        return None
    litri = round(consumo_litri * (giri + 1) + 0.4, 0)
    if serbatoio and litri > serbatoio:
        litri = serbatoio
    return "Benzina: circa %d litri per %d giri più uno di scorta." % (litri, giri)


def per_gara(classe, pista, nome_pista=""):
    """Consiglio scritto per una gara in calendario (senza file né auto in mano): tipo di circuito + 3-4 regole."""
    tipo = tipo_circuito(pista, nome_pista)
    return {"tipo": tipo, "circuito": NOME_TIPO[tipo],
            "voci": [{"id": k, "passi": v, "motivo": m} for k, v, m in REGOLE[tipo]][:4]}
