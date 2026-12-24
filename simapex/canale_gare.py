# -*- coding: utf-8 -*-
"""q24: le gare condivise dal telefono arrivano al PC SUBITO, anche fuori casa, senza chiavi nuove.

Come funziona: telefono e PC conoscono gia' la stessa chiave di abbinamento (quella del codice inquadrato una volta).
Da quella chiave, con un calcolo a senso unico (SHA-256), ricavano il nome segreto di una «buca delle lettere» gratuita
su ntfy.sh. Il telefono ci lascia solo il link PUBBLICO della gara; il PC e' in ascolto, la prende e la legge.
- la chiave di abbinamento non esce mai da telefono e PC (esce solo il suo «riassunto», da cui non si risale alla chiave);
- niente chiavi GitHub con permessi in piu', niente segreti in git o nella pagina pubblica;
- il PC accetta SOLO link thesimgrid.com/championships|events/NUMERO (lo controlla gare_condivise.riconosci), tutto il resto e' scartato;
- ntfy tiene i messaggi 12 ore: se il PC e' spento la gara aspetta e parte all'accensione; il telefono la rimanda da solo se serve.
Qui non c'e' rete a meno che non si passino `apri`/`manda`: i test usano finti."""
import hashlib
import json
import os
import re
import time
import urllib.request

SERVER = "https://ntfy.sh"
FILE = "canale_gare.json"
FINESTRA = "12h"             # ntfy conserva i messaggi 12 ore
MAX_BYTE = 1500              # un messaggio vero e' di ~150 byte: il resto si scarta
VISTI_MAX = 60
_LINK = re.compile(r"^https://www\.thesimgrid\.com/(championships|events)/\d+$")
_ID = re.compile(r"^[A-Za-z0-9._-]{4,60}$")


def argomento(chiave, scopo):
    """Nome segreto della buca delle lettere (scopo: 'gare' = dal telefono al PC, 'esiti' = dal PC al telefono).
    Identico a quello calcolato dalla pagina del telefono (gcArgomento in telefono/index.html)."""
    h = hashlib.sha256(("simapex-%s|%s" % (scopo, chiave)).encode("utf-8")).hexdigest()
    return "sx" + h[:40]


def leggi_messaggio(riga):
    """Una riga del flusso ntfy -> {'ntfy_id','id','link'} oppure None. Accetta solo il formato e i link attesi."""
    try:
        e = json.loads(riga)
    except Exception:
        return None
    if not isinstance(e, dict) or e.get("event") != "message":
        return None
    testo = e.get("message")
    if not isinstance(testo, str) or len(testo.encode("utf-8")) > MAX_BYTE:
        return None
    try:
        d = json.loads(testo)
    except Exception:
        return None
    if not isinstance(d, dict) or d.get("v") != 1:
        return None
    link, mid = d.get("link"), d.get("id")
    if not isinstance(link, str) or not _LINK.match(link) or not isinstance(mid, str) or not _ID.match(mid):
        return None
    return {"ntfy_id": str(e.get("id", ""))[:40], "id": mid, "link": link}


def _stato(cartella):
    try:
        with open(os.path.join(cartella, FILE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("visti"), list) else {"visti": []}
    except Exception:
        return {"visti": []}


def _salva(cartella, d):
    d["visti"] = d["visti"][-VISTI_MAX:]
    p = os.path.join(cartella, FILE)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(p + ".tmp", p)


def gia_visto(cartella, mid):
    return mid in _stato(cartella)["visti"]


def segna_visto(cartella, mid):
    d = _stato(cartella)
    if mid not in d["visti"]:
        d["visti"].append(mid)
        _salva(cartella, d)


def pubblica(argomento_, d, apri=urllib.request.urlopen, timeout=10):
    """Lascia un messaggio JSON nella buca (usato dal PC per l'esito). True se ntfy l'ha preso."""
    corpo = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request("%s/%s" % (SERVER, argomento_), data=corpo, method="POST",
                                 headers={"Content-Type": "text/plain; charset=utf-8", "User-Agent": "Simapex"})
    try:
        with apri(req, timeout=timeout) as r:
            return 200 <= getattr(r, "status", 200) < 300
    except Exception:
        return False


def ascolta(argomento_, alla_riga, ferma, apri=urllib.request.urlopen, timeout=95):
    """Resta in ascolto (flusso continuo, quasi nessun consumo) e chiama alla_riga(riga) per ogni riga.
    Esce a connessione chiusa o per errore: chi chiama aspetta e riprova. `ferma()` -> True per uscire."""
    req = urllib.request.Request("%s/%s/json?since=%s" % (SERVER, argomento_, FINESTRA), headers={"User-Agent": "Simapex"})
    with apri(req, timeout=timeout) as r:
        for raw in r:
            if ferma():
                return
            riga = raw.decode("utf-8", "replace").strip()
            if riga:
                alla_riga(riga)


def ascolta_su(server, argomento_, alla_riga, ferma, finestra=FINESTRA, apri=urllib.request.urlopen, timeout=95):
    """Come `ascolta` ma con server e finestra a scelta (collegamento diretto, e03)."""
    req = urllib.request.Request("%s/%s/json?since=%s" % (server, argomento_, finestra), headers={"User-Agent": "Simapex"})
    with apri(req, timeout=timeout) as r:
        for raw in r:
            if ferma():
                return
            riga = raw.decode("utf-8", "replace").strip()
            if riga:
                alla_riga(riga)
