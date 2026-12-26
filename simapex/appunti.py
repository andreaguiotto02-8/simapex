# -*- coding: utf-8 -*-
"""g01 (26/12/2026): appunti a voce. Mentre guida Otto detta una nota («appunto: ...», «nota per me ...», «ricordami ...», «consiglio: ...»,
oppure un consiglio a se stesso come «devo frenare piu' tardi ...») e Simapex la salva con il momento esatto: gioco, auto, pista, sessione,
giro, punto del giro, curva piu' vicina, tempi. A fine sessione Otto ritrova cosa si era detto.

g01b (26/12/2026): niente parola chiave. Ogni frase detta in radio si classifica (`classifica`): domanda, comando, problema dell'auto, appunto sicuro o
appunto «da confermare» (dubbio: campo `confermare` vero; a fine sessione Otto lo tiene o lo scarta). Meglio un appunto in piu' che uno perso.

g03 (26/12/2026): le note si usano - vedi appunti_uso.py (fine sessione, «Prima», frase ai box); qui solo «fatto» e «togli».

g01d (26/12/2026): ogni nota e' legata a UNA curva (o al «giro intero»), a UN giro, al tempo di QUEL giro e al tipo (sessione, blocco): non e' una regola
generale. La curva e' quella detta da Otto (numero o nome); se non torna con dove si trova l'auto (oltre 3 curve prima) si salvano tutte e due e si chiede
conferma a fine sessione, mai in pista. Se non nomina nessuna curva: «giro intero», con la curva passata da poco come suggerimento.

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


# ---- g01d: la curva di cui parla l'appunto ----
_NUMERI = {"uno": 1, "una": 1, "prima": 1, "due": 2, "seconda": 2, "tre": 3, "terza": 3, "quattro": 4, "quarta": 4, "cinque": 5, "quinta": 5,
           "sei": 6, "sesta": 6, "sette": 7, "settima": 7, "otto": 8, "ottava": 8, "nove": 9, "nona": 9, "dieci": 10, "decima": 10,
           "undici": 11, "dodici": 12, "tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16, "diciassette": 17, "diciotto": 18,
           "diciannove": 19, "venti": 20, "ventuno": 21, "ventidue": 22, "ventitre": 23, "ventiquattro": 24}
_PAROLE_NUM = "|".join(sorted(_NUMERI, key=len, reverse=True))
# «curva 7», «curva sette», «alla curva numero 7», «curve 1 e 2»; «tornante 3» non conta: solo la parola curva
_RX_CURVA = re.compile(r"\bcurv[ae]\s+(?:numero\s+|n\s+)?(\d{1,2}|" + _PAROLE_NUM + r")\b")
INDIETRO_MAX = 3             # una nota puo' arrivare qualche curva dopo: fino a 3 curve prima della posizione torna
AVANTI_MAX = 1               # oppure la curva subito davanti (la nota detta mentre ci si avvicina)
SUGGERIMENTO_GIRO = 0.15     # per il «giro intero»: la curva passata da poco = a meno del 15% di giro dietro l'auto


def _intervallo(numero):
    """«6» -> (6, 6); «8-10» -> (8, 10); altro -> None."""
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", str(numero or "").strip())
    if not m:
        return None
    a = int(m.group(1))
    return a, int(m.group(2) or a)


def _nome_corto(nome):
    return re.sub(r"^curva\s+", "", risposte_radio.normalizza(nome))


def curva_detta(testo, curve):
    """Cosa dice Otto della curva: {"numero": «7» (o None se ha detto un nome), "nomi": [indici delle curve con quel nome]} oppure None se non nomina
    nessuna curva. Il numero e' quello dei circuiti ufficiali se la pista li ha, altrimenti quello di Simapex (punti piu' lenti dalla partenza).
    Se la pista ha i nomi ufficiali basta anche il nome («Lesmo 2», «Variante Ascari», «Alboreto»)."""
    n = risposte_radio.normalizza(testo)
    if not n:
        return None
    u = getattr(curve, "ufficiali", None)
    if u:
        trovati = []
        for i, (num, nome) in enumerate(u):
            nc = _nome_corto(nome)
            if nc and re.search(r"\b" + re.escape(nc) + r"\b", n):
                trovati.append((len(nc), i + 1))
        if trovati:
            lung = max(l for l, _ in trovati)
            return {"numero": None, "nomi": [i for l, i in trovati if l == lung]}
        # «lesmo» da solo: tutte le curve che iniziano per la parola detta (Lesmo 1 e Lesmo 2)
        for i, (num, nome) in enumerate(u):
            prima = _nome_corto(nome).split(" ")[0] if nome else ""
            if len(prima) >= 5 and re.search(r"\b" + re.escape(prima) + r"\b", n):
                trovati.append((0, i + 1))
        if trovati:
            return {"numero": None, "nomi": [i for _, i in trovati]}
    m = _RX_CURVA.search(n)
    if m:
        w = m.group(1)
        return {"numero": str(int(w) if w.isdigit() else _NUMERI[w]), "nomi": []}
    return None


def _indice_da_numero(curve, numero):
    """(indice da 1 della curva trovata da Simapex, esiste): esiste = il numero e' una curva vera della pista. Una curva veloce che Simapex non conta
    (esiste ma senza indice) ha indice None."""
    try:
        n = int(numero)
    except (TypeError, ValueError):
        return None, False
    u = getattr(curve, "ufficiali", None)
    if u:
        for i, (num, _) in enumerate(u):
            r = _intervallo(num)
            if r and r[0] <= n <= r[1]:
                return i + 1, True
        tot = getattr(curve, "totale", None)
        return None, bool(tot and 1 <= n <= tot)
    return (n, True) if curve and 1 <= n <= len(curve) else (None, False)


def curva_passata(curve, pos):
    """(indice da 1, distanza in giro) dell'ultima curva passata dall'auto (la piu' vicina DIETRO la posizione), oppure (None, None)."""
    try:
        if pos is None or not curve:
            return None, None
        j = min(range(len(curve)), key=lambda i: (pos - curve[i]) % 1.0)
        return j + 1, (pos - curve[j]) % 1.0
    except Exception:
        return None, None


def _torna(curve, indice, pos):
    """La curva detta e' ragionevole per dove si trova l'auto: fino a 3 curve prima, o la prossima davanti. Senza posizione non si puo' dire: torna."""
    p, _ = curva_passata(curve, pos)
    if p is None or indice is None:
        return True
    n = len(curve)
    dietro = (p - indice) % n
    return dietro <= INDIETRO_MAX or (n - dietro) <= AVANTI_MAX


def etichetta_curva(curve, indice):
    """(etichetta, numero) come sulla mappa: («6 Lesmo 1», «6») per le piste ufficiali, («4», «4») per le altre."""
    return cu.num(curve, indice), cu.numero(curve, indice)


def frase_conferma(voce):
    """La conferma a voce: «Segnato, curva 7.» col numero che si e' capito; «Segnato.» se la nota e' sul giro intero."""
    num = (voce or {}).get("curva_num")
    if not num:
        return CONFERMA_VOCE
    return "Segnato, %s %s." % ("curve" if "-" in str(num) else "curva", num)


def scritta_conferma(voce):
    """La scritta piccola sullo schermo del PC (livelli Muto e Solo appunti): «📝 curva 7» oppure «📝 giro intero»."""
    num = (voce or {}).get("curva_num")
    if not num:
        return "\U0001F4DD giro intero"
    return "\U0001F4DD %s %s" % ("curve" if "-" in str(num) else "curva", num)


def lega_curva(v, testo, curve, pos):
    """Scrive nella voce `v` a quale curva appartiene la nota (vedi il testo in cima). Mai inventa: senza curva detta e' «giro intero»."""
    v.update(curva=None, curva_et=None, curva_num=None, curva_detta=None, giro_intero=True, da_chiarire=False,
             curva_suggerita=None, curva_suggerita_et=None, curva_posizione=None, curva_posizione_et=None)
    passata, dist = curva_passata(curve, pos)
    det = curva_detta(testo, curve)
    if not det:
        vicina = curva_vicina(curve, pos)             # la curva a meno del 5% di giro (davanti o dietro), se no quella appena passata
        if not vicina and passata and dist is not None and dist <= SUGGERIMENTO_GIRO:
            vicina = passata
        if vicina:
            v["curva_suggerita"] = vicina
            v["curva_suggerita_et"] = cu.num(curve, vicina)
        return v
    v["giro_intero"] = False
    if det["numero"] is not None:
        v["curva_detta"] = det["numero"]
        idx, esiste = _indice_da_numero(curve, det["numero"])
        v["curva_num"] = det["numero"]           # il numero che si e' capito, anche se sulla mappa e' parte di «8-10»
        ok = esiste and _torna(curve, idx, pos)
    else:
        cand = det["nomi"]
        if passata and len(cand) > 1:
            n = len(curve)
            cand = sorted(cand, key=lambda i: (passata - i) % n)
        idx = cand[0]
        v["curva_num"] = cu.numero(curve, idx)
        v["curva_detta"] = cu.num(curve, idx)
        ok = _torna(curve, idx, pos)
    if idx:
        v["curva"] = idx
        v["curva_et"], _ = etichetta_curva(curve, idx)
    else:
        v["curva_et"] = v["curva_num"]
    if not ok:                                   # non torna: si salvano tutte e due, si chiede a fine sessione
        v["da_chiarire"] = True
        if passata:
            v["curva_posizione"] = passata
            v["curva_posizione_et"] = cu.num(curve, passata)
    return v


def lega_giro(v, giri):
    """Il tempo di QUEL giro (quello in cui Otto ha parlato, completato subito dopo) e i suoi settori, presi dal giro registrato. Vero se l'ha trovato.
    Il giro non finito (uscita ai box, sessione chiusa) non ha tempo: resta vuoto, non si inventa."""
    if v.get("tempo_giro_ms") or not v.get("giro") or not v.get("auto") or not v.get("pista"):
        return False
    prima = None
    for g in giri or []:
        try:
            if g.get("auto") != v["auto"] or g.get("pista") != v["pista"] or g.get("giro") != v["giro"]:
                continue
            dt = g.get("ts", 0) - v["ts"]
            if -3 <= dt <= 1800 and g.get("tempo_ms") and (prima is None or g["ts"] < prima["ts"]):
                prima = g
        except Exception:
            continue
    if not prima:
        return False
    v["tempo_giro_ms"] = int(prima["tempo_ms"])
    s = prima.get("settori")
    v["settori_ms"] = [int(x) for x in s] if isinstance(s, (list, tuple)) and len(s) == 3 and all(isinstance(x, (int, float)) and x > 0 for x in s) else None
    return True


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
         "giro_corrente_ms": None, "ultimo_giro_ms": None, "tempo_giro_ms": None, "settori_ms": None,
         "giro_intero": True, "curva_num": None, "curva_detta": None, "da_chiarire": False}
    if not col:
        return v
    gc = st.get("giri_completati")
    if isinstance(gc, int) and not isinstance(gc, bool):
        v["giro"] = gc + 1
    pos = st.get("pos_norm")
    if isinstance(pos, (int, float)) and not isinstance(pos, bool) and 0 <= pos <= 1:
        v["pos_norm"] = round(float(pos), 4)
    for k in ("giro_corrente_ms", "ultimo_giro_ms"):
        x = st.get(k)
        if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0:
            v[k] = int(x)
    lega_curva(v, v["testo"], curve, v["pos_norm"])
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

    def completa(self, giri):
        """g01d: lega a ogni nota il tempo del suo giro quando il giro e' stato completato. Ritorna quante note ha aggiornato."""
        with _lock:
            d = self._leggi()
            n = sum(1 for x in d["appunti"] if lega_giro(x, giri))
            if n:
                self._scrivi(d)
            return n

    def chiarisci(self, ident, quale):
        """g01d: a fine sessione Otto dice quale curva era giusta per una nota «da chiarire»: «detta» (quella che ha nominato) o «posizione» (quella
        dove si trovava l'auto). La scelta che non vale non si perde ma non e' piu' la curva della nota. Ritorna vero se l'ha trovata."""
        with _lock:
            d = self._leggi()
            for x in d["appunti"]:
                if x.get("id") == ident and x.get("da_chiarire"):
                    if quale == "posizione" and x.get("curva_posizione"):
                        x["curva_scartata"] = x.get("curva_et")
                        x.update(curva=x["curva_posizione"], curva_et=x["curva_posizione_et"], curva_num=None, curva_detta=None)
                        x["curva_num"] = re.split(r"\s", str(x["curva_posizione_et"]), 1)[0]
                    x["da_chiarire"] = False
                    return self._scrivi(d)
            return False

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

    def segna_fatto(self, ident, fatto=True):
        """g03: Otto segna una nota «fatto» (o la riapre) con un tocco. La nota resta: non sparisce da sola e si puo' riaprire."""
        with _lock:
            d = self._leggi()
            for x in d["appunti"]:
                if x.get("id") == ident:
                    if fatto:
                        x["fatto"] = True
                        x["fatto_ts"] = int(time.time())
                    else:
                        x.pop("fatto", None)
                        x.pop("fatto_ts", None)
                    return self._scrivi(d)
            return False

    def togli(self, ident):
        """g03: Otto toglie una nota con un tocco. Ritorna vero se l'ha trovata. Le note vecchie non si tolgono mai da sole."""
        return self.decidi(ident, False)

    def elenco(self):
        with _lock:
            return list(self._leggi()["appunti"])

    def per_copia(self):
        """Quello che va nei dati privati online (pc/appunti.json)."""
        return {"appunti": self.elenco()}
