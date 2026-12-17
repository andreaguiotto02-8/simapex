# -*- coding: utf-8 -*-
"""q17: livello del proprio giro migliore rispetto ai tempi della community di Le Mans Ultimate.

Fonte: il foglio Google pubblico «Ohne Speed's - LMU laptimes spreadsheet» (dati di terzi, uso personale: la copia sta solo nei dati
privati di Otto, mai nel programma e mai ridistribuita). Le fasce e le parole sono QUELLE DEL FOGLIO (Alien, Competitive, Good,
Midpack, Tail-ender, Offline), scritte come nel foglio, senza tradurle.

Come legge il foglio: per ogni pista e classe c'e' una riga con il tempo di riferimento «Hotlap/Q» e poi i tempi di passo gara
al 100% (Alien), 101%, 102% ... 107%. La percentuale e' giro migliore / tempo «Alien» (100%): cosi coincide con la scala del foglio.
Il foglio dice che le fasce valgono «se costante»: su un giro singolo il confronto e' quindi di circa mezzo punto piu' generoso.

Regola di sicurezza: se pista o auto non si abbinano con certezza a UNA riga del foglio, non si mostra niente.
Niente qui legge dal gioco e niente gira mentre si guida: lo scaricamento parte solo a PC fermo (vedi server)."""
import csv
import io
import json
import os
import re
import time
import urllib.request

BASE = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTN03UvJDm99byA6vQPZHKOCYVvfxLu1zkJAzdaKyROykzEKY2-Xl1rl1q5znZEf36m88dxMKsY2eaO/pub"
LINK_FOGLIO = BASE + "html"
FILE = "community_lmu.json"
ONLINE = "pc/community_lmu.json"
FONTE = "Ohne Speed's - LMU laptimes spreadsheet (foglio pubblico della community)"
GID_TEMPI = "1766901750"
GID_AUTO = {"LMGT3": "1991956603", "LMH": "306210712", "LMP3": "1738814445", "GTE": "2143838563"}
CLASSI_FOGLIO = ("LMH", "LMP2elms", "LMP2wec", "LMP3", "LMGT3", "GTE", "NASCAR")
SETTIMANA = 7 * 86400
RIPROVA = 86400         # se il foglio non si scarica si riprova dopo un giorno (e si usa l'ultima copia)
_TEMPO = re.compile(r"^\s*(\d+):(\d{2})\.(\d{1,3})\s*$")


# ---------- lettura del foglio (funzioni pure, provate con testi di esempio) ----------

def tempo_ms(testo):
    m = _TEMPO.match(testo or "")
    if not m:
        return None
    dec = (m.group(3) + "00")[:3]
    return (int(m.group(1)) * 60 + int(m.group(2))) * 1000 + int(dec)


def _righe(testo):
    return list(csv.reader(io.StringIO(testo or "")))


def _cella(r, i):
    return (r[i] if i < len(r) else "").strip()


def data_foglio(testo):
    """La scritta «Last updated» del foglio (serve per sapere se e' cambiato)."""
    for r in _righe(testo)[:6]:
        for c in r:
            if c.strip().lower().startswith("last updated"):
                return c.split(":", 1)[1].strip() if ":" in c else c.strip()
    return ""


def leggi_tempi(testo):
    """Dalla scheda «Laptimes»: fasce (parole e percentuali del foglio) e, per classe e pista, i tempi di ogni percentuale.
    Ritorna {"fasce": [...], "pct": [100..107], "classi": {classe: {pista: {"hot": ms, "t": [ms x8]}}}} oppure None se la scheda non ha la forma attesa."""
    righe = _righe(testo)
    nomi = pct = None
    for i, r in enumerate(righe):
        if _cella(r, 4) == "Alien" and _cella(r, 5) == "Competitive":
            nomi = [_cella(r, k) for k in range(4, 12)]
            for j in range(i + 1, min(i + 3, len(righe))):
                p = [re.sub(r"[^\d]", "", _cella(righe[j], k)) for k in range(4, 12)]
                if all(p):
                    pct = [int(x) for x in p]
                    break
            break
    if not nomi or not pct or nomi[0] != "Alien":
        return None
    for k in range(1, 8):       # le celle unite del foglio (Good = 102-103, Midpack = 104-105) arrivano vuote: valgono come la precedente
        if not nomi[k]:
            nomi[k] = nomi[k - 1]
    fasce = []
    for n, p in zip(nomi, pct):
        if fasce and fasce[-1]["nome"] == n:
            fasce[-1]["a"] = p
        else:
            fasce.append({"nome": n, "da": p, "a": p})
    classi = {}
    for r in righe:
        cl, pista = _cella(r, 16), _cella(r, 1)
        if cl not in CLASSI_FOGLIO or not pista:
            continue
        t = [tempo_ms(_cella(r, k)) for k in range(4, 12)]
        if None in t or t != sorted(t):
            continue
        classi.setdefault(cl, {})[pista] = {"hot": tempo_ms(_cella(r, 3)), "t": t}
    if not classi:
        return None
    return {"fasce": fasce, "pct": pct, "classi": classi}


def leggi_auto(testo):
    """Da una scheda «car%»: per pista l'elenco (auto, tempo) di quella classe. {pista: [[auto, ms], ...]}"""
    righe = _righe(testo)
    testa = next((i for i, r in enumerate(righe[:6]) if _cella(r, 0) in CLASSI_FOGLIO and _cella(r, 1) == "AVG"), None)
    if testa is None:
        return {}
    piste = []
    for k in range(7, len(righe[testa])):
        c = _cella(righe[testa], k)
        if c == "Car":
            break
        piste.append((k, c))
    out = {}
    for r in righe[testa + 1:]:
        auto = _cella(r, 0)
        if not auto:
            break
        for k, p in piste:
            ms = tempo_ms(_cella(r, k))
            if p and ms:
                out.setdefault(p, []).append([auto, ms])
    for p in out:
        out[p].sort(key=lambda x: x[1])
    return out


# ---------- copia locale e aggiornamento (al massimo una volta a settimana, solo se il foglio e' cambiato) ----------

def _file(cartella):
    return os.path.join(cartella, FILE)


_cache = {"p": None, "m": None, "d": None}


def carica(cartella):
    p = _file(cartella)
    try:
        m = os.path.getmtime(p)
    except OSError:
        return {}
    if _cache["p"] == p and _cache["m"] == m:
        return _cache["d"]
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        d = d if isinstance(d, dict) and d.get("classi") else {}
    except Exception:
        d = {}
    _cache.update(p=p, m=m, d=d)
    return d


def _salva(cartella, d):
    os.makedirs(cartella, exist_ok=True)
    tmp = _file(cartella) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, _file(cartella))
    _cache.update(p=None, m=None, d=None)      # la prossima lettura rilegge il file (mai una copia vecchia in memoria)


def _http(gid, timeout=25):
    req = urllib.request.Request("%s?gid=%s&single=true&output=csv" % (BASE, gid), headers={"User-Agent": "Simapex"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def aggiorna(cartella, ora=None, forza=False, scarica=_http):
    """Controlla il foglio al massimo una volta a settimana e riscarica tutto solo se la data «Last updated» e' cambiata.
    Ritorna una parola: 'recente' (niente da fare), 'invariato', 'aggiornato', 'errore'. Mai un'eccezione; se qualcosa non va resta l'ultima copia."""
    ora = ora or time.time()
    vecchia = carica(cartella)
    if not forza and vecchia:
        if ora - vecchia.get("controllo", 0) < SETTIMANA or ora - vecchia.get("tentato", 0) < RIPROVA:
            return "recente"
    elif not forza and cartella in _tentato and ora - _tentato[cartella] < RIPROVA:
        return "recente"
    _tentato[cartella] = ora
    try:
        testo = scarica(GID_TEMPI)
        data = data_foglio(testo)
        if vecchia and data and data == vecchia.get("foglio") and not forza:
            vecchia = dict(vecchia, controllo=int(ora))
            _salva(cartella, vecchia)
            return "invariato"
        t = leggi_tempi(testo)
        if not t:
            raise ValueError("la scheda dei tempi non ha la forma attesa")
        auto = {}
        for cl, gid in GID_AUTO.items():
            try:
                auto[cl] = leggi_auto(scarica(gid))
            except Exception:
                auto[cl] = (vecchia.get("auto") or {}).get(cl, {})      # una scheda che non arriva non butta via quella vecchia
        for cl, piste in t["classi"].items():
            for p, v in piste.items():
                v["auto"] = (auto.get(cl) or {}).get(p, [])
        _salva(cartella, {"v": 1, "foglio": data, "scaricato": int(ora), "controllo": int(ora), "fonte": FONTE, "link": LINK_FOGLIO,
                          "fasce": t["fasce"], "pct": t["pct"], "classi": t["classi"]})
        return "aggiornato"
    except Exception as e:
        _ultimo_errore[0] = str(e)
        if vecchia:
            try:
                _salva(cartella, dict(vecchia, tentato=int(ora)))
            except Exception:
                pass
        return "errore"


_tentato = {}
_ultimo_errore = [""]


# ---------- abbinamento sicuro (pista, classe) e livello ----------

_PAROLE_TRACCIATO = {"classic", "short", "national", "international", "curva", "grande", "outer", "paddock", "endurance", "wec", "elms",
                     "mulsanne", "straight", "school", "chicane", "1a", "3a", "v2", "gp", "oval", "sprint", "historic", "club", "west", "east",
                     "reverse", "inner", "mini", "nord", "sud"}
# (pista del foglio, parole che devono esserci tutte, almeno una di queste (se non vuoto), parole del tracciato che questa regola spiega)
_PISTE = [
    ("Bahrain (endurance)", {"bahrain", "endurance"}, set(), {"endurance", "international"}),
    ("Bahrain (outer)", {"bahrain", "outer"}, set(), {"outer", "international"}),
    ("Bahrain (paddock)", {"bahrain", "paddock"}, set(), {"paddock", "international"}),
    ("Bahrain (wec)", {"bahrain"}, set(), {"international", "wec"}),
    ("Barcelona", set(), {"barcelona", "catalunya"}, set()),
    ("Circuit de la Sarthe (straight)", {"mulsanne"}, {"sarthe", "mans"}, {"mulsanne"}),
    ("Circuit de la Sarthe", set(), {"sarthe", "mans"}, set()),
    ("COTA (national)", {"national"}, {"cota", "americas"}, {"national"}),
    ("COTA", set(), {"cota", "americas"}, set()),
    ("Daytona", {"daytona"}, set(), set()),
    ("Fuji (classic)", {"fuji", "classic"}, set(), {"classic"}),
    ("Fuji (chicane)", {"fuji"}, set(), set()),
    ("Imola", set(), {"imola"}, set()),
    ("Imola", {"enzo", "dino"}, set(), set()),
    ("Indianapolis", {"indianapolis"}, set(), set()),
    ("Interlagos", {"interlagos"}, set(), set()),
    ("Laguna Seca", {"laguna", "seca"}, set(), set()),
    ("Long Beach", {"long", "beach"}, set(), set()),
    ("Monza (curvagrande)", {"monza", "curva", "grande"}, set(), {"curva", "grande"}),
    ("Monza", {"monza"}, set(), set()),
    ("Paul Ricard (1A v2 short)", {"ricard", "1a", "v2", "short"}, set(), {"1a", "v2", "short"}),
    ("Paul Ricard (1A v2)", {"ricard", "1a", "v2"}, set(), {"1a", "v2"}),
    ("Paul Ricard (1A)", {"ricard", "1a"}, set(), {"1a"}),
    ("Paul Ricard (3A)", {"ricard", "3a"}, set(), {"3a"}),
    ("Paul Ricard", {"ricard"}, set(), {"elms"}),
    ("Portimao", set(), {"portimao", "algarve"}, set()),
    ("Qatar (short)", {"short"}, {"qatar", "lusail"}, {"short"}),
    ("Qatar", set(), {"qatar", "lusail"}, set()),
    ("Road Atlanta", {"road", "atlanta"}, set(), set()),
    ("Silverstone (National)", {"silverstone", "national"}, set(), {"national"}),
    ("Silverstone (International)", {"silverstone", "international"}, set(), {"international"}),
    ("Silverstone (GP)", {"silverstone"}, set(), {"gp", "wec", "elms"}),
    ("Sebring (school)", {"sebring", "school"}, set(), {"school"}),
    ("Sebring", {"sebring"}, set(), set()),
    ("Spa", {"spa"}, set(), set()),
    ("Watkins Glen (Short)", {"watkins", "short"}, set(), {"short"}),
    ("Watkins Glen", {"watkins"}, set(), {"international"}),
]
_CLASSI_SIMAPEX = {"hypercar": "LMH", "lmh": "LMH", "lmgt3": "LMGT3", "lmp3": "LMP3", "gte": "GTE"}


def _parole(chiave):
    p = [x for x in re.split(r"[^a-z0-9]+", str(chiave or "").lower()) if x]
    return [x for x in p if x != "lmu"]


def pista_foglio(chiave_pista):
    """Il nome della pista nel foglio per la pista di Simapex, o None se non e' sicuro (tracciato non chiaro, pista sconosciuta)."""
    p = set(_parole(chiave_pista))
    for nome, tutte, almeno, spiega in _PISTE:
        if tutte <= p and (not almeno or p & almeno):
            if (p & _PAROLE_TRACCIATO) - spiega:
                return None      # c'e' una parola di tracciato che la regola non spiega: meglio non dire niente
            return nome
    return None


def classe_foglio(classe, chiave_auto):
    c = str(classe or "").strip().lower()
    if c in _CLASSI_SIMAPEX:
        return _CLASSI_SIMAPEX[c]
    if c == "lmp2":
        p = set(_parole(chiave_auto))
        if "elms" in p and "wec" not in p:
            return "LMP2elms"
        if "wec" in p and "elms" not in p:
            return "LMP2wec"
    return None


def riga(dati, chiave_pista, classe, chiave_auto=""):
    """(classe del foglio, pista del foglio, riga con i tempi) o None."""
    cl, pi = classe_foglio(classe, chiave_auto), pista_foglio(chiave_pista)
    if not cl or not pi:
        return None
    r = ((dati or {}).get("classi") or {}).get(cl, {}).get(pi)
    return (cl, pi, r) if r and r.get("t") else None


def calcola(dati, chiave_pista, classe, chiave_auto, ms):
    """Il livello di un giro: {"pct": 104.3, "sigla": "Midpack"} oppure None se non c'e' corrispondenza sicura."""
    if not ms or ms <= 0 or not dati:
        return None
    x = riga(dati, chiave_pista, classe, chiave_auto)
    if not x:
        return None
    t = x[2]["t"]
    nomi = []
    for f in dati.get("fasce") or []:
        nomi.extend([f["nome"]] * (f["a"] - f["da"] + 1))
    if len(nomi) != len(t):
        return None
    ix = 0
    for i, ti in enumerate(t):
        if ms >= ti:
            ix = i
    return {"pct": round(ms * 100.0 / t[0], 1), "sigla": nomi[ix]}


def livello(cartella, chiave_pista, classe, chiave_auto, ms):
    try:
        return calcola(carica(cartella), chiave_pista, classe, chiave_auto, ms)
    except Exception:
        return None


def testo_livello(lv):
    return "%s%% · %s" % (("%.1f" % lv["pct"]).replace(".", ","), lv["sigla"]) if lv else ""


def per_schermo(cartella):
    """Il riassunto per le schermate «Tempi community» (PC e telefono): fasce, classi, piste, tempi e auto. Senza rete va bene la copia."""
    d = carica(cartella)
    if not d:
        return {"vuoto": True, "link": LINK_FOGLIO, "fonte": FONTE}
    return {"foglio": d.get("foglio", ""), "scaricato": d.get("scaricato", 0), "controllo": d.get("controllo", 0), "link": LINK_FOGLIO,
            "fonte": FONTE, "fasce": d["fasce"], "pct": d["pct"], "classi": d["classi"]}


def fascia_successiva(dati, chiave_pista, classe, chiave_auto, ms):
    """q29b: la fascia sopra a quella del giro `ms`: {"ora": sigla, "prossima": sigla, "tempo_ms": tempo che serve}.
    None se non c'e' corrispondenza sicura o se si e' gia' nella fascia migliore."""
    if not ms or ms <= 0 or not dati:
        return None
    x = riga(dati, chiave_pista, classe, chiave_auto)
    if not x:
        return None
    t = x[2]["t"]
    nomi = []
    for f in dati.get("fasce") or []:
        nomi.extend([f["nome"]] * (f["a"] - f["da"] + 1))
    if len(nomi) != len(t):
        return None
    ix = 0
    for i, ti in enumerate(t):
        if ms >= ti:
            ix = i
    lo = ix
    while lo > 0 and nomi[lo - 1] == nomi[ix]:
        lo -= 1
    if lo == 0:
        return None
    return {"ora": nomi[ix], "prossima": nomi[lo - 1], "tempo_ms": int(t[lo]) - 20}
