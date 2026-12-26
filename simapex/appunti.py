# -*- coding: utf-8 -*-
"""g01 (26/12/2026): appunti a voce. Mentre guida Otto detta una nota («appunto: ...», «nota per me ...», «ricordami ...», «consiglio: ...»,
oppure un consiglio a se stesso come «devo frenare piu' tardi ...») e Simapex la salva con il momento esatto: gioco, auto, pista, sessione,
giro, punto del giro, curva piu' vicina, tempi. A fine sessione Otto ritrova cosa si era detto.

g01b (26/12/2026): niente parola chiave. Ogni frase detta in radio si classifica (`classifica`): domanda, comando, problema dell'auto, appunto sicuro o
appunto «da confermare» (dubbio: campo `confermare` vero; a fine sessione Otto lo tiene o lo scarta). Meglio un appunto in piu' che uno perso.

Solo dati privati: file `appunti.json` sul PC (e copia in simapex-data, pc/appunti.json). Il testo dell'appunto non va mai nei registri,
nei test o nei commit. Niente IA qui: riconoscimento con regole; se la regola non basta decide lo stesso giro di Gemini (codice «appunto»)."""
import json
import os
import re
import threading
import time

from . import curve_ufficiali as cu
from . import risposte_radio

CODICE = "appunto"
MAX_APPUNTI = 3000
MAX_PAROLE = 60
MAX_CARATTERI = 600
DOPPIO_S = 6                 # la stessa nota da due strade (voce del PC e Windows) = una sola
SOGLIA_CURVA = 0.05          # curva piu' vicina solo se a meno del 5% di giro
VITA_PRESSIONE_S = 90        # lo stato al momento della pressione del tasto vale per questa durata
CONFERMA_VOCE = "Segnato."
_lock = threading.Lock()

# prefissi che dichiarano l'appunto. I primi sono sempre un appunto; «nota» e «consiglio» da soli solo se non sono una domanda all'ingegnere
_SICURI = r"(?:appunt[oi]|nota per me|note per me|promemoria|ricordami(?: di| che)?|consiglio per me)"
_DEBOLI = r"(?:nota|consiglio)"
_SEP = r"\s*(?:[:;,.\-–—]\s*)?"
_RX_SICURO = re.compile(r"^\s*" + _SICURI + r"\b" + _SEP + r"(.*)$", re.I | re.S)
_RX_DEBOLE = re.compile(r"^\s*" + _DEBOLI + r"\b" + _SEP + r"(.*)$", re.I | re.S)
_RX_PER_ME = re.compile(r"^(?:per me|a me)\b" + _SEP, re.I)

_DOMANDA = re.compile(r"^(come|cosa|che|quando|dove|perche|quanto|quale|quali|chi|puoi|potresti|dimmi|dammi|dici|mi dici|mi dai|mi puoi|mi sai|"
                      r"hai|sai|vuoi|fammi)\b")
_DOVERE = re.compile(r"\b(devo|dovrei|dovro|non devo|bisogna|bisognerebbe|ricordarmi di|mi devo ricordare|ricordati di|ricorda di|"
                     r"meglio|conviene|cerca di|cercare di|prova a|provare a|non dimenticare|non dimenticarti|tengo|tenere)\b")
_GUIDA = re.compile(r"\b(fren\w*|stacc\w*|acceler\w*|gas|freno|aprire|chiudere|entrare|uscire|ridurre|scalar\w*|anticipar\w*|ritardar\w*|"
                    r"rilasciar\w*|sterz\w*|guidar\w*|spingere|attaccar\w*|risparmiar\w*|curva|curve|traiettoria|corda|cordol\w*|"
                    r"marcia|marce|trazione|rettilineo|chicane|variante|tornante|ingresso|uscita|inserimento|apice)\b")


def _parole(t):
    return len(re.findall(r"\w+", t, re.U))


def _pulisci(t):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    t = re.sub(r"^[\s:;,.\-–—]+", "", t)
    return t[:MAX_CARATTERI].rstrip()


def _maiuscola(t):
    return t[:1].upper() + t[1:] if t else t


def _e_domanda(testo):
    n = risposte_radio.normalizza(testo)
    return "?" in str(testo or "") or bool(_DOMANDA.search(n + " "))


def riconosci(testo):
    """Il testo dell'appunto (senza il prefisso «appunto:» ecc.) se la frase detta e' un appunto, altrimenti None. Mai inventa: il testo e' quello detto.
    Una domanda fissa all'ingegnere (benzina, gomme, ...) o una segnalazione non e' mai un appunto, a meno che il prefisso non lo dica chiaro."""
    t = re.sub(r"\s+", " ", str(testo or "")).strip()
    if not t:
        return None
    m = _RX_SICURO.match(t)
    if m:
        corpo = _pulisci(_RX_PER_ME.sub("", m.group(1).strip()))
        return _maiuscola(corpo) if 2 <= _parole(corpo) <= MAX_PAROLE else None
    m = _RX_DEBOLE.match(t)
    if m:
        corpo = _pulisci(_RX_PER_ME.sub("", m.group(1).strip()))
        if 2 <= _parole(corpo) <= MAX_PAROLE and not _e_domanda(corpo):
            return _maiuscola(corpo)
        return None
    # consiglio detto a se stesso, senza prefisso: obbligo + gesto di guida, non una domanda, non una domanda fissa
    n = risposte_radio.normalizza(t)
    if not (3 <= _parole(n) <= 30) or _e_domanda(t) or risposte_radio.capisci(t):
        return None
    if _DOVERE.search(n) and _GUIDA.search(n):
        return _maiuscola(_pulisci(t))
    return None


def da_codice(testo):
    """Il testo da salvare quando Gemini ha detto «appunto»: stesse parole di Otto, senza prefisso; minimo due parole e mai una domanda."""
    t = riconosci(testo)
    if t:
        return t
    t = _pulisci(testo)
    if 2 <= _parole(t) <= MAX_PAROLE and "?" not in t:
        return _maiuscola(t)
    return None


# ---- g01b: classificazione di ogni frase detta in radio, senza parola chiave ----
_COMANDO = re.compile(r"\b(stop|basta|zitto|zitti|silenzio|muto|taci|parla (?:meno|di piu|piano|forte)|parli (?:meno|di piu)|meno parole|piu parole|"
                      r"inutile|troppo lunga|utile|ripeti|ripetilo|avvis\w*|dimmi|dammi|fammi|mostrami|leggimi|prepara\w*|annulla\w*|carica\w*|"
                      r"imposta\w*|attiva\w*|disattiva\w*|spegni|accendi|giro guidato|checklist|riassunto|riassumi|inizio passo gara|ora qualifica|"
                      r"niente (?:piu )?consigli|consigli (?:spenti|accesi|off|on)|cosa devo fare|cosa posso cambiare)\b")
_COMANDO_VOLANTE = re.compile(r"\b(alza\w*|abbassa\w*|aumenta\w*|diminuisci\w*|metti|togli|cambia\w*)\b.*\b(tc|abs|mappa|ripartizione|bias|motore)\b")
# il pilota descrive l'auto: lo gestisce l'ingegnere (sensazione per il setup), non e' un appunto
_PROBLEMA = re.compile(r"\b(sotto\w*|sovra\w*|pattin\w*|blocc\w*|scivol\w*|instab\w*|nervos\w*|vibr\w*|rimbalz\w*|saltell\w*|surriscald\w*|"
                       r"danneggi\w*|rott[oa]|foratur\w*|bucat\w*|(?:l auto|la macchina) (?:e|va|sembra)|il muso|il posteriore|l anteriore)\b")
# un consiglio di guida a se stesso ha un gesto di guida e un «piu / meno / troppo / prima / dopo ...»
_CONSIGLIO = re.compile(r"\b(piu|meno|troppo|tardi|presto|prima|dopo|evita\w*|aspett\w*|attenzione|occhio|mai|sempre|ricord\w*|largo|stretto|dolce|"
                        r"piano|deciso|decisa|subito|solo)\b")
_INTERROGATIVO = re.compile(r"\b(quanto|quanta|quanti|quante|quale|quali)\b")
_CONVENEVOLI = re.compile(r"^(?:ok|okay|si|no|grazie(?: mille)?|va bene|ricevuto|capito|perfetto|ciao|bene|male|boh|ehm|uhm|ah|eh|prego|pronto|via|dai)$")


def classifica(testo, codice=None, solo=False):
    """(classe, testo) della frase detta in radio. Classi: «appunto» (sicuro), «dubbio» (forse una nota: si salva da confermare), «domanda», «comando»,
    «problema» (l'auto descritta: va all'ingegnere), «niente». `codice` e' quello dato da Gemini («appunto», «dubbio», «libera» o una domanda fissa).
    Il testo e' sempre quello detto da Otto, solo ripulito. `solo` (Silenzioso): bastano due parole per un dubbio."""
    t = re.sub(r"\s+", " ", str(testo or "")).strip()
    if not t:
        return "niente", None
    ap = riconosci(t)
    if ap:
        return "appunto", ap
    if codice == CODICE:
        ap = da_codice(t)
        if ap:
            return "appunto", ap
    pul = _maiuscola(_pulisci(t))
    n = risposte_radio.normalizza(t)
    if codice in risposte_radio.SEGNALAZIONI:
        return "problema", pul
    if codice in risposte_radio.CODICI:
        return "domanda", pul
    if _COMANDO.search(n) or _COMANDO_VOLANTE.search(n):
        return "comando", pul
    cod_fisso = risposte_radio.capisci(t)
    if cod_fisso or _e_domanda(t) or _INTERROGATIVO.search(n):
        return ("problema" if cod_fisso in risposte_radio.SEGNALAZIONI else "domanda"), pul
    if _PROBLEMA.search(n):
        return "problema", pul
    n_parole = _parole(n)
    if _CONVENEVOLI.match(n) or n_parole < 2 or n_parole > MAX_PAROLE:
        return "niente", None
    if _GUIDA.search(n) and _CONSIGLIO.search(n) and n_parole >= 3:
        return "appunto", pul
    if codice == "dubbio" or n_parole >= (2 if solo else 3):
        return "dubbio", pul
    return "niente", None


def da_salvare(testo, codice=None, solo=False):
    """(testo, confermare) da salvare come appunto oppure None. Sicuro: confermare falso. In dubbio: confermare vero (Otto lo tiene o lo scarta a fine sessione).
    Con `solo` (Silenzioso) tutto quello che non e' un comando chiaro diventa appunto, da confermare se non e' sicuro."""
    classe, t = classifica(testo, codice, solo)
    if classe == "appunto":
        return t, False
    if classe == "dubbio":
        return t, True
    if solo and classe in ("domanda", "problema") and t and 2 <= _parole(t) <= MAX_PAROLE:
        return t, True
    return None


def curva_vicina(curve, pos, soglia=SOGLIA_CURVA):
    """Numero della curva (come sulla mappa, da 1) piu' vicina a `pos` (0..1) se entro `soglia` di giro, altrimenti None."""
    try:
        if pos is None or not curve:
            return None
        j = min(range(len(curve)), key=lambda i: min(abs(curve[i] - pos), 1 - abs(curve[i] - pos)))
        d = abs(curve[j] - pos)
        return j + 1 if min(d, 1 - d) <= soglia else None
    except Exception:
        return None


def inizio_sessione(giri, auto, pista, ora, pausa):
    """Identificativo della sessione di gioco in corso (= momento del primo giro, come nell'elenco Sessioni): i giri registrati con la stessa auto
    e pista senza pause lunghe prima di `ora`. None se non ce n'e' ancora uno (la prima nota arriva prima del primo giro: si abbina dopo dall'ora)."""
    if not auto or not pista:
        return None
    ts, prec = None, ora
    for g in sorted([x for x in giri or [] if x.get("ts") and x["ts"] <= ora + 5], key=lambda x: x["ts"], reverse=True):
        if g.get("auto") != auto or g.get("pista") != pista or prec - g["ts"] > pausa:
            break
        ts, prec = g["ts"], g["ts"]
    return int(ts) if ts else None


# la «prova» a blocchi (g02) potra' dire in che blocco della sessione si e': qui un solo punto da agganciare
BLOCCO = [lambda st: None]


def costruisci(testo, st, curve=None, ora=None, giri=None, pausa=3600, via="", tipo_sessione=None, confermare=False):
    """La voce da salvare, con quello che il gioco dice in questo momento. Un dato che manca resta None: non si inventa niente."""
    ora = time.time() if ora is None else ora
    st = st if isinstance(st, dict) else {}
    col = bool(st.get("collegato"))
    v = {"id": int(ora * 1000), "testo": _pulisci(testo), "ts": int(ora), "data": time.strftime("%Y-%m-%d", time.localtime(ora)),
         "ora": time.strftime("%H:%M:%S", time.localtime(ora)), "via": str(via or "")[:20],
         "gioco": st.get("gioco") if col else None, "auto": st.get("auto") if col else None, "nome_auto": st.get("nome_auto") if col else None,
         "pista": st.get("pista") if col else None, "nome_pista": st.get("nome_pista") if col else None,
         "sessione": st.get("sessione") if col else None, "tipo": tipo_sessione if col else None,
         "confermare": bool(confermare), "sessione_id": None, "giro": None, "pos_norm": None, "curva": None, "curva_et": None, "blocco": None,
         "giro_corrente_ms": None, "ultimo_giro_ms": None}
    if not col:
        return v
    gc = st.get("giri_completati")
    if isinstance(gc, int) and not isinstance(gc, bool):
        v["giro"] = gc + 1
    pos = st.get("pos_norm")
    if isinstance(pos, (int, float)) and not isinstance(pos, bool) and 0 <= pos <= 1:
        v["pos_norm"] = round(float(pos), 4)
        v["curva"] = curva_vicina(curve, pos)
        if v["curva"]:
            v["curva_et"] = cu.num(curve, v["curva"])
    for k in ("giro_corrente_ms", "ultimo_giro_ms"):
        x = st.get(k)
        if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0:
            v[k] = int(x)
    try:
        v["sessione_id"] = inizio_sessione(giri, st.get("auto"), st.get("pista"), ora, pausa)
    except Exception:
        pass
    try:
        v["blocco"] = BLOCCO[0](st)
    except Exception:
        v["blocco"] = None
    return v


class Appunti:
    def __init__(self, percorso):
        self.percorso = percorso

    def _leggi(self):
        try:
            with open(self.percorso, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("appunti"), list):
                return d
        except Exception:
            pass
        return {"appunti": []}

    def _scrivi(self, d):
        try:
            tmp = self.percorso + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.percorso)
            return True
        except OSError:
            return False

    def aggiungi(self, voce):
        """Salva la voce. Ritorna la voce salvata, la precedente se e' la stessa nota arrivata da due strade, oppure None se non si e' potuto scrivere."""
        if not voce or not voce.get("testo"):
            return None
        with _lock:
            d = self._leggi()
            lista = d["appunti"]
            for x in reversed(lista[-5:]):
                if x.get("testo") == voce["testo"] and abs(voce["ts"] - x.get("ts", 0)) <= DOPPIO_S:
                    return x
            lista.append(voce)
            del lista[:-MAX_APPUNTI]
            d["aggiornato"] = time.strftime("%Y-%m-%d %H:%M:%S")
            return voce if self._scrivi(d) else None

    def decidi(self, ident, tieni):
        """g03: a fine sessione Otto tiene («confermare» tolto) o scarta (la voce sparisce) un appunto da confermare. Ritorna vero se l'ha trovato."""
        with _lock:
            d = self._leggi()
            lista = d["appunti"]
            for i, x in enumerate(lista):
                if x.get("id") == ident:
                    if tieni:
                        x["confermare"] = False
                    else:
                        del lista[i]
                    return self._scrivi(d)
            return False

    def elenco(self):
        with _lock:
            return list(self._leggi()["appunti"])

    def per_copia(self):
        """Quello che va nei dati privati online (pc/appunti.json)."""
        return {"appunti": self.elenco()}
