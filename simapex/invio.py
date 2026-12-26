# -*- coding: utf-8 -*-
"""Invio dei risultati delle prove a Claude (deposito privato su GitHub) e controllo aggiornamenti."""
import base64
import json
import os
import threading
import time
import urllib.error
import urllib.request

DEPOSITO_PREDEFINITO = "andreaguiotto02-8/simapex-data"
DEPOSITO_PROGRAMMA = "andreaguiotto02-8/simapex"
TEMPO_MAX = 20
# un solo invio alla volta verso GitHub: invii contemporanei (telefono + prove + diagnostica) si pestavano i piedi
# e GitHub rispondeva 409 (visto nel registro del 27/11), perdendo i dati
_LOCK = threading.Lock()
TENTATIVI = 3
_in_corso = [0]
_in_corso_lock = threading.Lock()


def invii_in_corso():
    """i01: quanti invii a GitHub stanno andando adesso (il programma non si chiude finche' non finiscono)."""
    return _in_corso[0]


def aspetta_invii(max_s=60, ferma=None):
    """Aspetta (al massimo max_s secondi) che finiscano gli invii in corso. True = non ce ne sono piu'."""
    fine = time.time() + max_s
    while _in_corso[0] > 0 and time.time() < fine:
        time.sleep(0.2)
    return _in_corso[0] == 0


def _conta(f):
    def avvolta(*a, **k):
        with _in_corso_lock:
            _in_corso[0] += 1
        try:
            return f(*a, **k)
        finally:
            with _in_corso_lock:
                _in_corso[0] -= 1
    avvolta.__name__, avvolta.__doc__ = f.__name__, f.__doc__
    return avvolta


def base_api():
    return os.environ.get("SIMAPEX_GH_API", "https://api.github.com")


def _richiesta(metodo, url, token=None, corpo=None):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "Simapex"}
    if token:
        h["Authorization"] = "Bearer " + token
    dati = None
    if corpo is not None:
        dati = json.dumps(corpo).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=dati, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=TEMPO_MAX) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        if "timed out" in str(e).lower():
            raise RuntimeError("tempo scaduto: GitHub non risponde (oltre 20 secondi). Riprova tra poco.")
        raise RuntimeError("nessuna connessione a internet o GitHub non raggiungibile.")


@_conta
def carica_file(repo, token, percorso, testo, messaggio, ramo=None, veloce=False):
    """Scrive un file nel deposito. Se GitHub risponde 409/422 (il file è cambiato nel frattempo) rilegge e riprova.
    veloce=True (i01, invio durante il gioco): un solo tentativo e non aspetta piu' di TEMPO_MAX secondi un altro invio in corso."""
    if veloce:
        if not _LOCK.acquire(timeout=TEMPO_MAX):
            raise RuntimeError("un altro invio e' ancora in corso")
        try:
            _carica_una_volta(repo, token, percorso, testo, messaggio, ultimo=True, ramo=ramo)
        finally:
            _LOCK.release()
        return
    with _LOCK:
        for tentativo in range(TENTATIVI):
            if _carica_una_volta(repo, token, percorso, testo, messaggio, ultimo=tentativo == TENTATIVI - 1, ramo=ramo):
                return
            time.sleep(1.0 + tentativo)


def _carica_una_volta(repo, token, percorso, testo, messaggio, ultimo=True, ramo=None):
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    codice, info = _richiesta("GET", url + ("?ref=" + ramo if ramo else ""), token)
    sha = None
    if codice == 200 and isinstance(info, dict):
        sha = info.get("sha")
    elif codice == 401:
        raise RuntimeError("la chiave non è valida o è scaduta.")
    elif codice not in (404,):
        if codice == 403:
            raise RuntimeError("la chiave non ha i permessi giusti.")
        raise RuntimeError("GitHub ha risposto con l'errore %s." % codice)
    corpo = {"message": messaggio, "content": base64.b64encode(testo.encode("utf-8")).decode("ascii")}
    if sha:
        corpo["sha"] = sha
    if ramo:
        corpo["branch"] = ramo
    codice, _ = _richiesta("PUT", url, token, corpo)
    if codice in (200, 201):
        return True
    if codice in (409, 422) and not ultimo:
        return False
    if codice == 401:
        raise RuntimeError("la chiave non è valida o è scaduta.")
    if codice in (403, 404):
        raise RuntimeError("la chiave non ha il permesso di scrivere nel deposito dei dati.")
    raise RuntimeError("GitHub ha risposto con l'errore %s." % codice)


@_conta
def crea_file(repo, token, percorso, testo, messaggio):
    """Crea un file SOLO se non c'e ancora (vince chi arriva prima: serve alle risposte date da PC e telefono).
    True = creato ora; False = c'era gia (qualcun altro ha risposto prima)."""
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    corpo = {"message": messaggio, "content": base64.b64encode(testo.encode("utf-8")).decode("ascii")}
    with _LOCK:
        for tentativo in range(TENTATIVI):
            codice, _ = _richiesta("PUT", url, token, corpo)
            if codice in (200, 201):
                return True
            if codice == 422:
                return False
            if codice == 401:
                raise RuntimeError("la chiave non è valida o è scaduta.")
            if codice in (403, 404):
                raise RuntimeError("la chiave non ha il permesso di scrivere nel deposito dei dati.")
            if codice != 409:
                raise RuntimeError("GitHub ha risposto con l'errore %s." % codice)
            time.sleep(1.0 + tentativo)
    raise RuntimeError("GitHub occupato: riprovo più tardi.")


def elenco_cartella(repo, token, percorso):
    """Nomi dei file di una cartella del deposito ([] se la cartella non c'e)."""
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    codice, info = _richiesta("GET", url, token)
    if codice == 200 and isinstance(info, list):
        return [x.get("name") for x in info if isinstance(x, dict) and x.get("type") == "file"]
    if codice == 404:
        return []
    raise RuntimeError("GitHub ha risposto con l'errore %s." % codice)


def sha_git(testo):
    """Impronta che GitHub da a un file con questo contenuto (per non riscrivere un file uguale)."""
    import hashlib
    b = testo.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def carica_se_diverso(repo, token, percorso, testo, messaggio, veloce=False):
    """Come carica_file, ma non scrive niente se nel deposito c'e gia lo stesso contenuto. True = scritto."""
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    codice, info = _richiesta("GET", url, token)
    if codice == 200 and isinstance(info, dict) and info.get("sha") == sha_git(testo):
        return False
    carica_file(repo, token, percorso, testo, messaggio, veloce=veloce)
    return True


def leggi_file(repo, token, percorso):
    """Testo di un file del deposito dati (None se non esiste)."""
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    codice, info = _richiesta("GET", url, token)
    if codice == 200 and isinstance(info, dict) and info.get("content"):
        return base64.b64decode(info["content"]).decode("utf-8")
    return None


@_conta
def elimina_file(repo, token, percorso):
    """Cancella un file del deposito dati (usato solo per le richieste gia' lette, es. gare condivise dal telefono). True se cancellato o gia' assente."""
    url = "%s/repos/%s/contents/%s" % (base_api(), repo, percorso)
    codice, info = _richiesta("GET", url, token)
    if codice == 404:
        return True
    if codice != 200 or not isinstance(info, dict) or not info.get("sha"):
        return False
    codice, _ = _richiesta("DELETE", url, token, {"message": "letta: " + percorso.rsplit("/", 1)[-1], "sha": info["sha"]})
    return codice in (200, 404)


def invia_risultati(repo, token, pacchetto, diagnostica, automatico=False):
    ora = time.strftime("%Y-%m-%d_%H%M%S")
    nome = "ultimo" if automatico else ora
    carica_file(repo, token, "pc/prove/%s.json" % nome, json.dumps(pacchetto, ensure_ascii=False, indent=1), "prove dal PC " + ora)
    carica_file(repo, token, "pc/diag.json", json.dumps(diagnostica, ensure_ascii=False, indent=1), "diagnostica PC " + ora)
    return ora


def _versione_tupla(v):
    out = []
    for p in str(v).lstrip("v").split("."):
        try:
            out.append(int(p))
        except ValueError:
            out.append(0)
    return tuple(out)


def controlla_aggiornamenti(versione_attuale):
    codice, info = _richiesta("GET", "%s/repos/%s/releases/latest" % (base_api(), DEPOSITO_PROGRAMMA))
    if codice != 200 or not isinstance(info, dict):
        return {"disponibile": False}
    nuova = str(info.get("tag_name", "")).lstrip("v")
    return {
        "disponibile": _versione_tupla(nuova) > _versione_tupla(versione_attuale),
        "ultima": nuova,
        "scarica": "https://github.com/%s/releases/latest/download/Simapex.exe" % DEPOSITO_PROGRAMMA,
    }


def priorita_bassa():
    """i01: il thread corrente passa a priorita' leggermente bassa (Windows); altrove non fa nulla."""
    import sys
    if sys.platform == "win32":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.SetThreadPriority(k.GetCurrentThread(), -1)   # THREAD_PRIORITY_BELOW_NORMAL
        except Exception:
            pass
