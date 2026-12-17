# -*- coding: utf-8 -*-
"""q22: gare SimGrid da un link condiviso (menu «Condividi» del telefono o campo «Incolla link gara»).

SimGrid non offre piu' il link personale del calendario e Simapex NON entra nell'account (niente password, niente login).
Otto condivide il link PUBBLICO della gara o del campionato (thesimgrid.com/championships/...): qui si legge la pagina aperta a tutti
(come gia' fa q18) e si ricavano gioco, auto/classi, e data, ora (italiana) e pista di OGNI turno. Le gare lette sono segnate «Iscritto».
Si rileggono da sole ogni 6 ore (una pagina per campionato, mai in pista: lo decide chi chiama).
In questo file non c'e' rete a meno che non si passi `scarica`: i test usano pagine finte."""
import datetime
import html as _html
import json
import os
import re
import time
import urllib.parse
import urllib.request

from . import calendario, gare_giochi, giochi, simgrid_cal

FILE = "gare_condivise.json"
OGNI = 6 * 3600              # un campionato si rilegge al massimo ogni 6 ore
RIPROVA = 30 * 60            # dopo un errore, fra mezz'ora
TIENI_GIORNI = 14            # un campionato finito si dimentica dopo 2 settimane
MAX_CAMPIONATI = 40
_HOST_OK = ("thesimgrid.com",)
_URL = re.compile(r"https?://[^\s<>\"']+", re.I)
_PAGINA = re.compile(r"^/(?:[a-z]{2}/)?(championships|events)/(\d+)(?:[-/?#].*)?$", re.I)
_TITOLO = re.compile(r'<h1[^>]*class="[^"]*event-title[^"]*"[^>]*>(.*?)</h1>', re.S)
_TITOLO_TAG = re.compile(r"<title>(.*?)</title>", re.S)
_GIOCO = re.compile(r'<a[^>]*href="/games/([a-z0-9-]+)"[^>]*>(.*?)</a>', re.S)
_ORGANIZZATORE = re.compile(r'"organizer":\{[^{}]*?"name":"((?:[^"\\]|\\.)*)"')
_INIZIO = re.compile(r'"startDate":"([^"]+)"')
_BLOCCO = re.compile(r'<div class="schedule-card.*?(?=<div class="schedule-card|</section>|$)', re.S)
_ORA = re.compile(r'<time[^>]*datetime="([^"]+)"')
_PISTA = re.compile(r'<div class="schedule-track">(.*?)</div>', re.S)
_SESSIONE = re.compile(r'<strong[^>]*>\s*([^<]+?)\s*</strong>\s*<span[^>]*>\s*([A-Za-z]{1,3})\s*</span>', re.S)
_AUTO = re.compile(r'<li class="pb-2[^"]*"[^>]*>\s*([^<]+?)\s*(?:<|$)', re.S)
_NOMI_SESSIONE = {"P": "Prove", "Q": "Qualifica", "R": "Gara", "W": "Riscaldamento", "FP": "Prove", "S": "Sprint"}


def _t(h):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


# ---------- il link ----------
def trova_link(*testi):
    """Il primo indirizzo https di SimGrid dentro i testi condivisi (Android mette il link a volte nel titolo, a volte nel testo). '' se non c'e'."""
    for t in testi:
        for u in _URL.findall(str(t or "")):
            u = u.rstrip(".,;)]}>\"'")
            try:
                p = urllib.parse.urlparse(u)
            except Exception:
                continue
            h = (p.hostname or "").lower()
            if any(h == x or h.endswith("." + x) for x in _HOST_OK):
                return u[:400]
    return ""


def riconosci(testi):
    """(stato, id, link_pulito, messaggio): stato 'ok' (pagina di una gara/campionato), 'generico' (pagina di SimGrid ma non di una gara),
    'altro' (non e' un link di SimGrid), 'vuoto'."""
    if isinstance(testi, str):
        testi = [testi]
    if not any(str(t or "").strip() for t in testi):
        return "vuoto", "", "", "Non ho ricevuto nessun link."
    u = trova_link(*testi)
    if not u:
        return "altro", "", "", "Quello non e' un link di SimGrid. Serve il link della gara, che inizia con thesimgrid.com/championships/."
    p = urllib.parse.urlparse(u)
    m = _PAGINA.match(p.path or "")
    if not m:
        return "generico", "", "", "Questa e' una pagina generica di SimGrid. Serve il link della singola gara (thesimgrid.com/championships/...): aprila su SimGrid e condividi quella."
    return "ok", m.group(2), "https://www.thesimgrid.com/%s/%s" % (m.group(1).lower(), m.group(2)), ""


# ---------- la pagina pubblica ----------
def parse_pagina(testo):
    """Pagina pubblica di un campionato/evento -> {nome, gioco, sigla, organizzatore, classi, auto, turni:[{inizio_utc, pista, sessioni}]} o None se non si capisce."""
    t = testo or ""
    m = _TITOLO.search(t)
    nome = _t(m.group(1)) if m else ""
    if not nome:
        m = _TITOLO_TAG.search(t)
        nome = re.sub(r"\s*\|\s*SimGrid\s*$", "", _t(m.group(1))) if m else ""
    if not nome:
        return None
    gioco_testo = ""
    for slug, nome_g in _GIOCO.findall(t):
        gioco_testo = _t(nome_g) or slug.replace("-", " ")
        break
    gioco, sigla = simgrid_cal._gioco(gioco_testo + " " + nome)
    org = _ORGANIZZATORE.search(t)
    try:
        organizzatore = json.loads('"%s"' % org.group(1)) if org else ""
    except Exception:
        organizzatore = org.group(1) if org else ""
    turni = []
    for b in _BLOCCO.findall(t):
        o, p = _ORA.search(b), _PISTA.search(b)
        if not o:
            continue
        try:
            dt = datetime.datetime.strptime(o.group(1)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        sess = [{"tipo": _NOMI_SESSIONE.get(s.upper(), s.upper()), "durata": _t(d)} for d, s in _SESSIONE.findall(b)][:6]
        turni.append({"inizio_utc": dt.isoformat(), "pista": _t(p.group(1)) if p else "", "sessioni": sess})
    if not turni:                         # pagina di un evento singolo: una sola data
        i = _INIZIO.search(t)
        if i:
            try:
                dt = datetime.datetime.strptime(i.group(1)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")
                turni.append({"inizio_utc": dt.isoformat(), "pista": "", "sessioni": []})
            except Exception:
                pass
    if not turni:
        return None
    turni.sort(key=lambda x: x["inizio_utc"])
    classi = gare_giochi.parse_campionato(t)["classi"]
    auto = []
    a0 = t.find("offcanvasCarList")
    if a0 >= 0:
        for a in _AUTO.findall(t[a0:a0 + 60000]):
            a = _t(a)
            if a and a not in auto and "DLC" != a:
                auto.append(a)
    return {"nome": nome[:140], "gioco": gioco, "sigla": sigla, "organizzatore": organizzatore[:80], "classi": classi, "auto": auto[:12], "turni": turni[:60]}


def _leggi(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Simapex"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3000000).decode("utf-8", "replace")


# ---------- l'archivio sul PC ----------
def _carica(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("campionati"), dict) else {"campionati": {}}
    except Exception:
        return {"campionati": {}}


def _salva(cartella, d):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, FILE), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def _errore_rete(e):
    code = getattr(e, "code", 0)
    if code in (401, 403, 404, 410):
        return "SimGrid non mi fa leggere quella pagina (e' pubblica? il link e' giusto?)."
    return "Non riesco a leggere la pagina di SimGrid (internet?). Riprova fra poco."


def aggiungi(cartella, testi, ora=None, scarica=_leggi):
    """Aggiunge (o rilegge) la gara del link condiviso e la segna «Iscritto».
    Ritorna {'ok', 'id', 'nome', 'gare' (turni futuri), 'errore'}. Mai un'eccezione: se non legge il link lo dice."""
    ora = ora or time.time()
    stato, cid, link, msg = riconosci(testi)
    if stato != "ok":
        return {"ok": False, "id": "", "nome": "", "gare": 0, "errore": msg}
    try:
        pag = parse_pagina(scarica(link))
    except Exception as e:
        return {"ok": False, "id": cid, "nome": "", "gare": 0, "errore": _errore_rete(e)}
    if not pag:
        return {"ok": False, "id": cid, "nome": "", "gare": 0, "errore": "Ho aperto la pagina ma non ci trovo date di gara. Serve il link di un campionato o di una gara con le date."}
    d = _carica(cartella)
    if cid not in d["campionati"] and len(d["campionati"]) >= MAX_CAMPIONATI:
        return {"ok": False, "id": cid, "nome": pag["nome"], "gare": 0, "errore": "Ho gia' troppe gare salvate: tolgo prima quelle finite."}
    d["campionati"][cid] = dict(pag, id=cid, link=link, t=ora, errore="", aggiunto=d["campionati"].get(cid, {}).get("aggiunto", int(ora)))
    _salva(cartella, d)
    try:
        gare_giochi.segna_iscritto(cartella, cid, True)      # compare «Iscritto» anche se la gara e' nell'elenco pubblico
    except Exception:
        pass
    return {"ok": True, "id": cid, "nome": pag["nome"], "gare": len(_turni_futuri(d["campionati"][cid])), "errore": ""}


def togli(cartella, cid):
    d = _carica(cartella)
    d["campionati"].pop(str(cid), None)
    _salva(cartella, d)
    try:
        gare_giochi.segna_iscritto(cartella, cid, False)
    except Exception:
        pass


def _fine(c):
    try:
        return datetime.datetime.strptime(c["turni"][-1]["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return datetime.datetime.utcnow()


def aggiorna(cartella, ora=None, scarica=_leggi, forza=False):
    """Controllo leggero: rilegge i campionati non ancora finiti (al massimo ogni 6 ore ciascuno) e dimentica i vecchi.
    Ritorna l'elenco dei nomi con orari cambiati. Mai un'eccezione. Chi chiama non lo fa mai mentre si guida."""
    ora = ora or time.time()
    d = _carica(cartella)
    adesso = datetime.datetime.utcfromtimestamp(ora)
    cambiati, scritto = [], False
    for cid, c in list(d["campionati"].items()):
        fine = _fine(c)
        if adesso - fine > datetime.timedelta(days=TIENI_GIORNI):
            del d["campionati"][cid]
            scritto = True
            continue
        if adesso - fine > datetime.timedelta(hours=6):
            continue          # finito: niente piu' richieste
        if not forza and ora - c.get("t", 0) < (RIPROVA if c.get("errore") else OGNI):
            continue
        try:
            pag = parse_pagina(scarica(c["link"]))
            if not pag:
                raise ValueError("pagina cambiata")
            if [(x["inizio_utc"], x["pista"]) for x in pag["turni"]] != [(x["inizio_utc"], x["pista"]) for x in c["turni"]]:
                cambiati.append(pag["nome"])
            d["campionati"][cid] = dict(c, **pag, t=ora, errore="")
        except Exception as e:
            c["t"] = ora
            c["errore"] = "Non riesco a ricontrollare la pagina: tengo gli orari dell'ultima volta."
        scritto = True
    if scritto:
        try:
            _salva(cartella, d)
        except Exception:
            pass
    return cambiati


def _turni_futuri(c, adesso=None, indietro_ore=3):
    adesso = adesso or datetime.datetime.utcnow()
    out = []
    for x in c.get("turni", []):
        try:
            dt = datetime.datetime.strptime(x["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        if dt >= adesso - datetime.timedelta(hours=indietro_ore):
            out.append(x)
    return out


def durata_totale_min(turno):
    """Minuti totali delle sessioni del turno (prove + qualifica + gara) con 10 minuti di margine; 90 se non si sa."""
    tot = 0
    for s in turno.get("sessioni", []):
        m = re.match(r"\s*(\d+)\s*(h|m|min)?", str(s.get("durata", "")).lower())
        if m:
            tot += int(m.group(1)) * (60 if m.group(2) == "h" else 1)
    return tot + 10 if tot else 90


def gare(cartella, adesso=None):
    """Un elemento per ogni turno futuro, nel formato delle gare online («Iscritto», da SimGrid)."""
    adesso = adesso or datetime.datetime.utcnow()
    out = []
    for cid, c in _carica(cartella)["campionati"].items():
        tutti = c.get("turni", [])
        for x in _turni_futuri(c, adesso):
            n = tutti.index(x) + 1
            dt = datetime.datetime.strptime(x["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
            quando = calendario._ora_italiana(dt).strftime("%Y-%m-%d %H:%M")
            nome = c["nome"] + (" · gara %d di %d" % (n, len(tutti)) if len(tutti) > 1 else "")
            out.append({"id": "sgc%s-%d" % (cid, n), "campionato": cid, "turno": n, "gioco": c["gioco"], "sigla": c.get("sigla", ""),
                        "inizio_utc": x["inizio_utc"], "quando": quando, "nome": nome, "link": c["link"], "piattaforma": "PC",
                        "organizzatore": c.get("organizzatore", ""), "italiana": False, "pista": x.get("pista", ""), "classi": c.get("classi", []),
                        "auto": c.get("auto", []), "sessioni": x.get("sessioni", []), "durata_min": durata_totale_min(x),
                        "etichetta": calendario.etichetta({"quando": quando, "nome": nome, "italiana": False}), "iscritto": True, "simgrid": True})
    out.sort(key=lambda e: e["inizio_utc"])
    return out


def unisci(pubbliche, mie):
    """Elenco unico: le gare dei campionati condivisi sostituiscono quelle dello stesso campionato nell'elenco pubblico (niente doppioni, orari freschi)."""
    ids = {e["campionato"] for e in mie}
    out = [dict(e) for e in pubbliche if str(e.get("id", "")) not in ids]
    out += mie
    out.sort(key=lambda x: (not x.get("simgrid"), x["inizio_utc"]))
    return out


def come_voci(mie):
    """Le gare come voci di sola lettura del Calendario (stesso formato di calendario.json)."""
    return [{"id": e["id"], "quando": e["quando"], "titolo": e["nome"] + (" · " + e["pista"] if e.get("pista") else ""), "tipo": "simgrid", "online": True,
             "nota": "Da SimGrid", "fatto": False, "gioco": e["gioco"], "sigla": e.get("sigla", ""), "sola_lettura": True, "inizio_utc": e["inizio_utc"],
             "durata_min": e["durata_min"], "link": e["link"],
             "sessioni": e.get("sessioni") or [], "auto": e.get("auto") or []} for e in mie]
