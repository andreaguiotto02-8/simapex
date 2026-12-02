# -*- coding: utf-8 -*-
"""Chiamate all'API di Claude (a pagamento, chiave personale salvata solo sul PC)."""
import json
import os
import urllib.error
import urllib.request

MODELLO_PROVA = "claude-haiku-5-5"
MODELLO = "claude-sonnet-5-5"
TEMPO_MAX = 40
PRIMA = None   # funzione() che può bloccare la chiamata (limite mensile)
SU_USO = None   # funzione(modello, uso) chiamata dopo ogni risposta, per contare il costo
# Prezzi stimati in dollari per milione di token (entrata, uscita) e per ricerca web
PREZZI = {"claude-haiku-5-5": (1.0, 5.0), "claude-sonnet-5-5": (3.0, 15.0)}
PREZZO_RICERCA = 0.01


def costo_uso(modello, uso):
    pi, po = PREZZI.get(modello, (3.0, 15.0))
    ric = ((uso or {}).get("server_tool_use") or {}).get("web_search_requests", 0) or 0
    return ((uso or {}).get("input_tokens", 0) * pi + (uso or {}).get("output_tokens", 0) * po) / 1e6 + ric * PREZZO_RICERCA


def _url():
    return os.environ.get("SIMAPEX_CLAUDE_API", "https://api.anthropic.com") + "/v1/messages"


# --- Gemini (preparato, SPENTO finché Otto non incolla la chiave Gemini e sceglie "Gemini" nelle Impostazioni) ---
# MOTORE: funzione() che restituisce None (= Claude) oppure {"chiave": ..., "modello": ...} per usare Gemini.
MOTORE = None
GEMINI_MODELLO = "gemini-flash-latest"   # nome "sempre aggiornato" di Google: non scade quando escono versioni nuove


def motore_attivo():
    """'gemini' se l'interruttore è su Gemini e c'è la chiave, altrimenti 'claude'."""
    try:
        return "gemini" if (MOTORE and MOTORE()) else "claude"
    except Exception:
        return "claude"


def _url_gemini(modello):
    base = os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com")
    return "%s/v1beta/models/%s:generateContent" % (base, modello)


def corpo_gemini(domanda, sistema=None, max_token=600, strumenti=None):
    corpo = {"contents": [{"role": "user", "parts": [{"text": domanda}]}],
             # i modelli Gemini "ragionano" usando parte dei token di uscita: margine largo per non tagliare la risposta
             "generationConfig": {"maxOutputTokens": max(4096, max_token * 4)}}
    if sistema:
        corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
    if strumenti and any("web_search" in str(s.get("type", "")) for s in strumenti if isinstance(s, dict)):
        corpo["tools"] = [{"google_search": {}}]
    return corpo


def leggi_risposta_gemini(d):
    """(testo, uso) nello stesso formato di Claude, così il resto del programma non cambia."""
    cand = (d.get("candidates") or [{}])[0]
    testo = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []) if not p.get("thought"))
    um = d.get("usageMetadata") or {}
    fonti = []
    for c in (cand.get("groundingMetadata") or {}).get("groundingChunks", []) or []:
        u = (c.get("web") or {}).get("uri")
        if u and u not in fonti:
            fonti.append(u)
    fine = cand.get("finishReason")
    uso = {"input_tokens": um.get("promptTokenCount", 0), "output_tokens": um.get("candidatesTokenCount", 0),
           "stop_reason": "max_tokens" if fine == "MAX_TOKENS" else "end_turn", "fonti": fonti[:8], "motore": "gemini"}
    return testo, uso


def _chiedi_gemini(conf, domanda, sistema, max_token, tempo_max, strumenti):
    modello = conf.get("modello") or GEMINI_MODELLO
    corpo = corpo_gemini(domanda, sistema, max_token, strumenti)
    req = urllib.request.Request(_url_gemini(modello), data=json.dumps(corpo).encode("utf-8"), method="POST", headers={
        "x-goog-api-key": conf["chiave"], "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=tempo_max or TEMPO_MAX) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError("la chiave Gemini non è valida o non ha il permesso: controlla di averla copiata tutta.")
        if e.code == 429:
            raise RuntimeError("Gemini: troppe richieste (limite gratuito): riprova tra un minuto.")
        if e.code == 404:
            raise RuntimeError("Gemini: modello non trovato (%s)." % modello)
        if e.code == 400:
            try:
                corpo_err = e.read().decode("utf-8", "replace")
            except Exception:
                corpo_err = ""
            if "API_KEY_INVALID" in corpo_err or "API key not valid" in corpo_err:
                raise RuntimeError("la chiave Gemini non è valida o non ha il permesso: controlla di averla copiata tutta.")
            raise RuntimeError("Gemini: richiesta rifiutata (400).")   # "rifiutata": le mappe riprovano senza ricerca web
        raise RuntimeError("il servizio di Gemini ha risposto con l'errore %s." % e.code)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        if "timed out" in str(e).lower():
            raise RuntimeError("Gemini non risponde (oltre 40 secondi). Riprova tra poco.")
        raise RuntimeError("nessuna connessione a internet.")
    return leggi_risposta_gemini(d)


def chiave_gemini_plausibile(t):
    """Controllo LARGO: le chiavi Gemini cambiano forma (AIza..., AQ....). Basta un testo lungo senza spazi."""
    import re
    return bool(t) and re.fullmatch(r"[A-Za-z0-9._~\-]{20,}", t) is not None


def prova_gemini(chiave, modello=None):
    """Prova vera con Google. Restituisce (ok, messaggio semplice). Non lancia eccezioni."""
    try:
        testo, _ = _chiedi_gemini({"chiave": chiave, "modello": modello or GEMINI_MODELLO},
                                  "Rispondi in italiano con una sola frase breve: sei pronto ad aiutare un pilota di simulatori?",
                                  None, 60, 20, None)
        return True, (testo or "").strip() or "Gemini ha risposto."
    except RuntimeError as e:
        return False, str(e)
    except Exception:
        return False, "Non sono riuscito a provare Gemini."


def chiedi(chiave, domanda, modello=MODELLO, sistema=None, max_token=600, tempo_max=None, strumenti=None):
    conf = None
    try:
        conf = MOTORE() if MOTORE else None
    except Exception:
        conf = None
    if conf and conf.get("chiave"):
        # piano gratuito: niente costo in dollari, quindi niente limite mensile e niente contatore
        return _chiedi_gemini(conf, domanda, sistema, max_token, tempo_max, strumenti)
    if PRIMA:
        PRIMA()
    corpo = {"model": modello, "max_tokens": max_token,
             "messages": [{"role": "user", "content": domanda}]}
    if sistema:
        corpo["system"] = sistema
    if strumenti:
        corpo["tools"] = strumenti
    req = urllib.request.Request(_url(), data=json.dumps(corpo).encode("utf-8"), method="POST", headers={
        "x-api-key": chiave, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=tempo_max or TEMPO_MAX) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise RuntimeError("la chiave non è valida: controlla di averla copiata tutta.")
        if e.code == 403:
            raise RuntimeError("la chiave non ha il permesso di usare Claude.")
        if e.code == 429:
            raise RuntimeError("troppe richieste in poco tempo: riprova tra un minuto.")
        if e.code in (400, 402):
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            if "credit" in msg.lower() or e.code == 402:
                raise RuntimeError("il credito è finito: ricarica dal sito dell'API.")
            raise RuntimeError("richiesta rifiutata (%s)." % (msg or e.code))
        raise RuntimeError("il servizio di Claude ha risposto con l'errore %s." % e.code)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        if "timed out" in str(e).lower():
            raise RuntimeError("Claude non risponde (oltre 40 secondi). Riprova tra poco.")
        raise RuntimeError("nessuna connessione a internet.")
    testo = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    uso = dict(d.get("usage", {}))
    uso["stop_reason"] = d.get("stop_reason")
    try:
        if SU_USO:
            SU_USO(modello, dict(uso))
    except Exception:
        pass
    fonti = []
    for b in d.get("content", []):
        if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            for r in b["content"]:
                if r.get("url") and r["url"] not in fonti:
                    fonti.append(r["url"])
    uso["fonti"] = fonti[:8]
    return testo, uso
