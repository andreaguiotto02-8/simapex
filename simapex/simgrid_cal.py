# -*- coding: utf-8 -*-
"""q19: «Collega SimGrid». Otto incolla UNA volta il link personale del calendario SimGrid (formato iCal) e le sue
iscrizioni compaiono da sole nel Calendario, di tutti i giochi.

SICUREZZA: il link e' una chiave. Resta solo nelle impostazioni del PC (come la chiave di Claude): mai in git, mai nei
dati online, mai nei registri o nei messaggi (qui non si scrive MAI il link, nemmeno negli errori). La password di
SimGrid non si chiede e non si salva. Si legge solo da indirizzi di SimGrid. Qui dentro non c'e' rete: `scarica` si passa da fuori."""
import datetime
import json
import os
import re
import time
import urllib.parse
import urllib.request

from . import calendario, giochi

FILE = "simgrid_personale.json"      # copia delle gare (senza il link) nella cartella dati del PC
OGNI = 3 * 3600                      # si riscarica al massimo ogni 3 ore
RIPROVA = 30 * 60                    # dopo un errore si riprova fra mezz'ora
ALTRO = "Altro gioco"
_HOST_OK = ("thesimgrid.com",)


def normalizza_link(testo):
    """Il link pulito (https) oppure '' se non e' un indirizzo di SimGrid. webcal:// diventa https://."""
    t = str(testo or "").strip().strip('"\'<>')
    if re.match(r"(?i)^webcals?://", t):
        t = "https://" + t.split("://", 1)[1]
    try:
        u = urllib.parse.urlparse(t)
    except Exception:
        return ""
    h = (u.hostname or "").lower()
    if u.scheme.lower() != "https" or not any(h == x or h.endswith("." + x) for x in _HOST_OK) or len(t) > 600 or " " in t:
        return ""
    return t


def _righe(testo):
    """Le righe iCal con le continuazioni (riga che inizia con spazio/tab) riattaccate."""
    out = []
    for r in (testo or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if r[:1] in (" ", "\t") and out:
            out[-1] += r[1:]
        else:
            out.append(r)
    return out


def _unescape(v):
    return re.sub(r"\\([,;nN\\])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), v)


_FUSI_FISSI = {"UTC": 0, "GMT": 0, "Z": 0}


def _orario(valore, params):
    """DTSTART -> datetime UTC naive, oppure None. Gestisce ...Z, TZID Europe/Rome (e simili d'Europa) e 'flottante' (= UTC)."""
    v = valore.strip()
    try:
        if len(v) == 8:
            return datetime.datetime.strptime(v, "%Y%m%d").replace(hour=12)
        base = datetime.datetime.strptime(v[:15], "%Y%m%dT%H%M%S")
    except Exception:
        return None
    if v.endswith("Z"):
        return base
    tz = ""
    m = re.search(r"TZID=([^;:]+)", params, re.I)
    if m:
        tz = m.group(1).strip('"')
    if tz and tz not in ("UTC", "GMT"):
        try:
            import zoneinfo
            z = zoneinfo.ZoneInfo(tz)
            return base.replace(tzinfo=z).astimezone(datetime.timezone.utc).replace(tzinfo=None)
        except Exception:
            if tz.startswith("Europe/"):       # senza database dei fusi (Windows): l'Europa centrale come l'Italia
                ora_it = calendario._ora_italiana(base)
                return base - (ora_it - base)
    return base


def _gioco(testo):
    """(nome completo del gioco, etichetta breve) dal testo dell'evento. Gioco sconosciuto: ALTRO + la parola trovata."""
    t = " " + re.sub(r"[^a-z0-9]+", " ", str(testo or "").lower()) + " "
    if any(k in t for k in (" lmu ", " le mans ultimate ", " le mans ", " hypercar ", " lmp2 ", " lmgt3 ")):
        return giochi.LMU, "LMU"
    if any(k in t for k in (" acc ", " assetto corsa competizione ", " kunos ")):
        return giochi.ACC, "ACC"
    if any(k in t for k in (" f1 25 ", " f1 2025 ", " f1 24 ", " f1 ", " formula 1 ")):
        return giochi.F1, "F1 25"
    for k, nome in ((" iracing ", "iRacing"), (" assetto corsa evo ", "AC EVO"), (" ac evo ", "AC EVO"), (" assetto corsa ", "Assetto Corsa"),
                    (" rfactor ", "rFactor 2"), (" rf2 ", "rFactor 2"), (" gt7 ", "GT7"), (" gran turismo ", "GT7"), (" ams2 ", "AMS2"),
                    (" automobilista ", "AMS2"), (" raceroom ", "RaceRoom"), (" ea wrc ", "EA WRC"), (" dirt rally ", "Dirt Rally")):
        if k in t:
            return ALTRO, nome
    return ALTRO, "Altro"


def parse_ics(testo):
    """Gare dal file iCal: [{uid, inizio_utc, quando (ora italiana), nome, luogo, link, gioco, sigla, descrizione}].
    Ignora quello che non si capisce (nessuna eccezione per un file strano)."""
    out, ev = [], None
    for r in _righe(testo):
        u = r.strip().upper()
        if u == "BEGIN:VEVENT":
            ev = {}
        elif u == "END:VEVENT":
            if ev is not None:
                out.append(ev)
            ev = None
        elif ev is not None and ":" in r:
            nome, _, valore = r.partition(":")
            chiave, _, params = nome.partition(";")
            ev[chiave.upper()] = (valore, params)
    gare = []
    for ev in out:
        try:
            ds = ev.get("DTSTART")
            dt = _orario(ds[0], ds[1]) if ds else None
            if not dt:
                continue
            g = lambda k: _unescape(ev[k][0]).strip() if k in ev else ""
            nome, luogo, desc, url = g("SUMMARY"), g("LOCATION"), g("DESCRIPTION"), g("URL")
            if not nome:
                continue
            gioco, sigla = _gioco(" ".join((nome, desc, luogo, url)))
            gare.append({"uid": g("UID")[:120], "inizio_utc": dt.isoformat(), "quando": calendario._ora_italiana(dt).strftime("%Y-%m-%d %H:%M"),
                         "nome": nome[:140], "luogo": luogo[:120], "link": url[:300] if url.lower().startswith("http") else "",
                         "gioco": gioco, "sigla": sigla, "descrizione": desc[:300]})
        except Exception:
            continue
    gare.sort(key=lambda x: x["inizio_utc"])
    return gare


def _leggi(link, timeout=20):
    req = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0 Simapex", "Accept": "text/calendar,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3000000).decode("utf-8", "replace")


def _carica(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _salva(cartella, d):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, FILE), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def scollega(cartella):
    """Cancella anche la copia delle gare: dopo «Scollega» non resta niente di SimGrid."""
    try:
        os.remove(os.path.join(cartella, FILE))
    except OSError:
        pass


def aggiorna(cartella, link, forza=False, ora=None, scarica=_leggi):
    """Rilegge il calendario personale (al massimo ogni 3 ore; senza rete resta l'ultima copia).
    Ritorna {'ok': bool, 'gare': [...], 'controllato': ts, 'errore': testo-senza-link}. Mai un'eccezione, mai il link negli errori."""
    ora = ora or time.time()
    d = _carica(cartella)
    if not link:
        return {"ok": False, "gare": [], "controllato": 0, "errore": ""}
    if not forza and d.get("t") and ora - d["t"] < (OGNI if not d.get("errore") else RIPROVA):
        return {"ok": not d.get("errore"), "gare": d.get("gare", []), "controllato": d.get("controllato", 0), "errore": d.get("errore", "")}
    try:
        testo = scarica(link)
        if "BEGIN:VCALENDAR" not in testo.upper():
            raise ValueError("non e' un calendario")
        d = {"t": ora, "controllato": int(ora), "gare": parse_ics(testo), "errore": ""}
    except Exception as e:
        # niente str(e): potrebbe contenere l'indirizzo con la chiave
        motivo = "Il link non e' stato accettato da SimGrid." if getattr(e, "code", 0) in (401, 403, 404) else \
                 "Non riesco a leggere il calendario SimGrid (internet?)." if not isinstance(e, ValueError) else "Quel link non e' un calendario."
        d = dict(d, t=ora, errore=motivo)
        d.setdefault("gare", [])
        d.setdefault("controllato", 0)
    try:
        _salva(cartella, d)
    except Exception:
        pass
    return {"ok": not d.get("errore"), "gare": d.get("gare", []), "controllato": d.get("controllato", 0), "errore": d.get("errore", "")}


def copia(cartella):
    """L'ultima copia salvata, senza rete (per il calendario, il telefono e quando si guida)."""
    d = _carica(cartella)
    return {"ok": bool(d) and not d.get("errore"), "gare": d.get("gare", []), "controllato": d.get("controllato", 0), "errore": d.get("errore", "")}


def prossime(gare, adesso=None, giorni=90, indietro_ore=3):
    """Le gare future (o iniziate da poco) entro `giorni`, in ordine di data."""
    adesso = adesso or datetime.datetime.utcnow()
    a, b = adesso - datetime.timedelta(hours=indietro_ore), adesso + datetime.timedelta(days=giorni)
    out = []
    for e in gare:
        try:
            d = datetime.datetime.strptime(e["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        if a <= d <= b:
            out.append(e)
    return out


def _parole(s):
    return {w for w in re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).split() if len(w) > 2}


def _stessa(personale, pubblica):
    """True se la gara personale e quella del calendario pubblico sono la stessa: stesso id di campionato nel link,
    oppure stesso gioco, stesso orario e almeno una parola del nome in comune."""
    ip = re.search(r"/(?:championships|events)/(\d+)", personale.get("link") or "")
    if ip and ip.group(1) == str(pubblica.get("id", "")) and personale["inizio_utc"][:16] == pubblica.get("inizio_utc", "")[:16]:
        return True
    if personale["gioco"] != pubblica.get("gioco") or personale["inizio_utc"][:16] != pubblica.get("inizio_utc", "")[:16]:
        return False
    return bool(_parole(personale["nome"]) & _parole(pubblica.get("nome")))


def unisci(pubbliche, personali):
    """Elenco unico per la pagina «Gare»: le gare pubbliche (le iscritte segnate da sole) + quelle personali che non sono gia' li' (senza doppioni).
    Le gare personali hanno 'simgrid': True e 'iscritto': True."""
    out = [dict(e) for e in pubbliche]
    visti = set()
    for p in personali:
        k = (p.get("uid") or "") or (p["inizio_utc"], p["nome"])
        if k in visti:
            continue
        visti.add(k)
        trovata = False
        for e in out:
            if _stessa(p, e):
                e["iscritto"], e["simgrid"], trovata = True, True, True
                break
        if trovata:
            continue
        out.append({"gioco": p["gioco"], "sigla": p.get("sigla", ""), "inizio_utc": p["inizio_utc"], "quando": p["quando"], "nome": p["nome"],
                    "link": p.get("link", ""), "id": "sg" + re.sub(r"\W", "", (p.get("uid") or p["inizio_utc"])[:24]), "piattaforma": "PC",
                    "organizzatore": "", "italiana": False, "pista": p.get("luogo", ""), "classi": [], "etichetta": calendario.etichetta(
                        {"quando": p["quando"], "nome": p["nome"], "italiana": False}),
                    "iscritto": True, "simgrid": True})
    out.sort(key=lambda x: (not x.get("simgrid"), x["inizio_utc"]))
    return out


def come_voci(personali):
    """Le gare personali come voci di sola lettura del Calendario (stesso formato di calendario.json), id testuale 'sg...'."""
    return [{"id": "sg" + re.sub(r"\W", "", (p.get("uid") or p["inizio_utc"])[:24]), "quando": p["quando"], "titolo": p["nome"] + (" · " + p["luogo"] if p.get("luogo") else ""),
             "tipo": "simgrid", "online": True, "nota": "Da SimGrid", "fatto": False, "gioco": p["gioco"], "sigla": p.get("sigla", ""), "sola_lettura": True}
            for p in personali]
