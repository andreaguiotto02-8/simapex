# -*- coding: utf-8 -*-
import json
import os
import re
import sys
import threading
import time
import traceback
import subprocess
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import squadra, aggiorna, analisi, assistente, assistente_f1, claude_api, corso, invio
from . import sessioni_gioco, benzina_gara, circuito, curve_ufficiali, classi, coach, esito, f1, ingegnere, mappe, obiettivi, pressioni, ptt, tracce
from .report import crea_report, dettaglio_sessione, elenco_sessioni, tutte_le_sessioni, ultima_sessione
from .stile import RegistroStile, ruota_bloccata
from . import lezione, box_radio, cruscotto, livelli, rotazioni, conversazioni, dialoghi, carriera, calendario, comandi, community, mappa_volante, garage, programma, radio, radio_ai, registro_tasti, scorciatoie, telefono
from .setup_acc import contenuti_setup, elenco_setup, trova_cartella_setup
from .telemetria import Lettore
from . import debriefing, ing_setup
from . import punteggi, gradini
from . import allenamento, confronto, consulta, rete, giochi, profilo, gare_giochi, simgrid_cal, gare_condivise, consigli_gare, canale_gare, calendario_google, piano
from . import vista_pista, inpista, foglio, tutor, regolazioni_lmu, impara, memoria_ing, prepost, obiettivo_tempo, guida_menu, regia_radio, radio_auto, risposte_radio, riconoscimento_win, verifica_prove, appunti, blocchi, appunti_uso, voce_orus
from .versione import VERSIONE

PORTA = 8765
_ultima_richiesta = [time.time()]
from . import lmu as _lmu_mod
_lmu = _lmu_mod.LettoreLMU(log=lambda m: scrivi_log(m))
_lmu_reg = {"stato": "fermo", "n": 0, "msg": ""}
_lettore = f1.LettoreMulti(Lettore(), f1.LettoreF1(log=lambda m: scrivi_log(m)), lmu=lambda: lmu_comune())
_fermati = threading.Event()
_vista = rete.Vista()                  # cosa mostra il PC e a che passo si e' (condiviso con il telefono)
_limite_rete = rete.Limitatore()
_rete = {"srv": None, "visti": {}, "sse": 0}
_cache_breve = {"t": 0.0, "d": {}}
FERMO_DOPO = 10.0        # k10: se i numeri della guida non cambiano per 10 secondi il gioco non sta girando (menu, monitor, pausa): non e' «in pista"
_fermo = {"firma": None, "da": 0.0}
_cache_consulta = {"t": 0.0, "d": None}
_cache_telefono = {"t": 0.0, "d": None}


def cartella_dati():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    p = os.path.join(base, "Simapex")
    os.makedirs(p, exist_ok=True)
    return p


def _file_impostazioni():
    return os.path.join(cartella_dati(), "impostazioni.json")


def lmu_verifica():
    """Prova di 1 minuto: legge i dati LMU gia' tradotti una volta ogni 2 s (pochi byte, nessun peso per il gioco)
    e invia un piccolo riassunto al deposito dati, per confermare che velocita', marcia, benzina ecc. sono giuste."""
    if _lmu_reg["stato"] == "in corso":
        return
    def lavoro():
        try:
            _lmu_reg.update(stato="in corso", n=0, msg="Guida normalmente per 1 minuto.")
            if not lmu_aperto():
                _lmu_reg.update(stato="errore", msg="Apri Le Mans Ultimate ed entra in macchina, poi riprova.")
                return
            campioni = []
            for i in range(30):
                d = lmu_dati()
                campioni.append({k: d.get(k) for k in ("in_pista", "velocita", "marcia", "giri_motore", "benzina", "giro",
                                                       "posizione", "ultimo_giro", "ai_box", "gas", "freno", "dubbi")})
                _lmu_reg["n"] = i + 1
                if i == 0 and not d.get("mappa_trovata"):
                    _lmu_reg.update(stato="errore", msg=_lmu.problema() or "Il gioco non manda dati.")
                    break
                time.sleep(2)
            ultimo = lmu_dati()
            imp = carica_impostazioni()
            if not imp.get("gh_token"):
                _lmu_reg.update(stato="errore", msg="Manca il collegamento per inviare i dati.")
                return
            invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"],
                              "pc/lmu/verifica_%s.json" % time.strftime("%Y%m%d_%H%M%S"),
                              json.dumps({"versione": VERSIONE, "diag": _lmu.diag(), "ultimo": {k: v for k, v in ultimo.items() if k != "classifica"}, "campioni": campioni},
                                         ensure_ascii=False),
                              "verifica Le Mans Ultimate")
            if _lmu_reg["stato"] == "in corso":
                ok = any(c.get("in_pista") for c in campioni) and not any(c.get("dubbi") for c in campioni)
                _lmu_reg.update(stato="fatto", msg="Fatto, dati inviati. " + ("I dati sembrano giusti." if ok else
                                "Qualcosa non torna: lo controllo io."))
        except Exception:
            scrivi_log(traceback.format_exc())
            _lmu_reg.update(stato="errore", msg="Non sono riuscito a fare la prova. Riprova.")
    threading.Thread(target=lavoro, daemon=True).start()


def carica_impostazioni():
    try:
        with open(_file_impostazioni(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def salva_impostazioni(d):
    """Scrittura intera o niente: chi legge nello stesso momento non vede mai il file a meta."""
    p = _file_impostazioni()
    tmp = "%s.%d.tmp" % (p, threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    for _ in range(40):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:      # Windows: qualcuno lo sta leggendo, si riprova subito
            time.sleep(0.025)
    os.replace(tmp, p)


# ---- Richieste: poche cose piccole da provare, scritte da Claude nel deposito dati ----
_rich_lock = threading.Lock()
_assegnati_lock = threading.Lock()   # spunte «assegnato nel gioco» della schermata Volante


def _file_richieste():
    return os.path.join(cartella_dati(), "richieste.json")


def proposte_ingegnere():
    """q29: proposte nate dall'apprendimento dell'ingegnere, come domande Si/No in «Richieste» (non stanno nel file delle richieste)."""
    try:
        return [{"id": p["id"][:60], "titolo": p["titolo"][:160], "tipo": "idea", "riga": False, "passi": []}
                for p in tutor.Tutor(os.path.join(cartella_dati(), "tutor.json")).imparato().get("proposte") or []][-MAX_PROPOSTE_ING:]
    except Exception:
        return []


MAX_PROPOSTE_ING = 3


def carica_richieste():
    try:
        with open(_file_richieste(), "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("lista", [])
            d.setdefault("risposte", {})
            d["lista"] = [r for r in d["lista"] if not str(r.get("id", "")).startswith("ing-")]
            aperte = [p for p in proposte_ingegnere() if p["id"] not in d["risposte"]]
            d["lista"] = d["lista"] + aperte
            return d
    except Exception:
        pass
    return {"lista": proposte_ingegnere(), "risposte": {}, "t": 0}


def salva_richieste(d):
    d = dict(d, lista=[r for r in d.get("lista", []) if not str(r.get("id", "")).startswith("ing-")])
    with open(_file_richieste(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


ESITI_RICHIESTE = ("si", "no", "funziona", "non_funziona", "fatto", "salta")
CARTELLA_RISPOSTE = "pc/risposte"      # una risposta per file, scritta da PC o telefono: vince la prima (q09)


def tipo_richiesta(r):
    """«idea» e «domanda» = Sì/No; «prova» = Funziona/Non funziona. Le vecchie richieste senza tipo: dal nome."""
    t = str(r.get("tipo") or "")
    if t in ("idea", "domanda", "prova"):
        return t
    return "idea" if str(r.get("id", "")).startswith(("proposta", "idea")) else "prova"


def nome_risposta(rid):
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", str(rid))[:60] + ".json"


def _pulisci_richieste(lista):
    out = []
    for r in lista if isinstance(lista, list) else []:
        try:
            rid = str(r["id"])[:60]
            out.append({"id": rid, "titolo": str(r.get("titolo", ""))[:160], "tipo": tipo_richiesta(r), "riga": bool(r.get("riga")),
                        "passi": [str(p)[:300] for p in (r.get("passi") or [])][:8]})
        except Exception:
            continue
    return out[:10]


def _risposta_breve(rid, x):
    return {"id": rid, "esito": x.get("esito"), "testo": str(x.get("testo") or "")[:200], "ora": x.get("ora", ""),
            "da": x.get("da") or "pc", "versione": x.get("versione", VERSIONE)}


def _sincronizza_risposte(d, repo, token):
    """Risposte in comune tra PC e telefono: quelle date dal telefono entrano qui; quelle del PC vanno online.
    Se la stessa richiesta e' gia' stata risposta dall'altra parte vince quella online (mai due risposte diverse)."""
    ids = {r["id"] for r in d["lista"]}
    online = set(invio.elenco_cartella(repo, token, CARTELLA_RISPOSTE))
    for rid in ids:
        nome = nome_risposta(rid)
        mia = d["risposte"].get(rid)
        if nome in online and (not mia or not mia.get("inviata")):
            try:
                x = json.loads(invio.leggi_file(repo, token, CARTELLA_RISPOSTE + "/" + nome) or "null")
            except Exception:
                x = None
            if isinstance(x, dict) and x.get("esito") in ESITI_RICHIESTE:
                nuova = dict(mia or {})
                nuova.update({"esito": x["esito"], "testo": str(x.get("testo") or "")[:200], "ora": x.get("ora", ""), "da": x.get("da") or "telefono",
                              "inviata": True})
                d["risposte"][rid] = nuova
        elif mia and not mia.get("inviata"):
            if invio.crea_file(repo, token, CARTELLA_RISPOSTE + "/" + nome, json.dumps(_risposta_breve(rid, mia), ensure_ascii=False),
                               "risposta dal PC: " + rid):
                mia["inviata"] = True
            else:      # nel frattempo ha risposto il telefono: si rilegge al giro dopo
                online.add(nome)
                mia["inviata"] = False
                x = json.loads(invio.leggi_file(repo, token, CARTELLA_RISPOSTE + "/" + nome) or "null")
                if isinstance(x, dict) and x.get("esito") in ESITI_RICHIESTE:
                    mia.update({"esito": x["esito"], "testo": str(x.get("testo") or "")[:200], "ora": x.get("ora", ""),
                                "da": x.get("da") or "telefono", "inviata": True})


def aggiorna_richieste(forza=False, ogni=300):
    """Scarica la lista scritta da Claude e mette in pari le risposte con il telefono (al massimo ogni 5 minuti)."""
    with _rich_lock:
        d = carica_richieste()
        imp = carica_impostazioni()
        if not imp.get("gh_token") or (not forza and time.time() - d.get("t", 0) < ogni):
            return d
        repo = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO)
        try:
            testo = invio.leggi_file(repo, imp["gh_token"], "pc/richieste.json")
            d["lista"] = _pulisci_richieste(json.loads(testo)) if testo else []
            d["t"] = time.time()
            _sincronizza_risposte(d, repo, imp["gh_token"])
            salva_richieste(d)
        except Exception as e:
            d["t"] = time.time() - 240   # riprova tra un minuto
            try:
                salva_richieste(d)
            except Exception:
                pass
        return d


def aggiorna_richieste_dopo():
    """In sottofondo, per non far aspettare chi apre «Richieste» o risponde."""
    threading.Thread(target=lambda: aggiorna_richieste(True), daemon=True).start()


def richieste_aperte(d=None):
    d = d or carica_richieste()
    return [r for r in d["lista"] if r["id"] not in d["risposte"]]


def richieste_tutte(d=None):
    """Lo stesso elenco per PC e telefono: ogni richiesta con la sua risposta (o None)."""
    d = d or carica_richieste()
    out = []
    for r in d["lista"]:
        x = d["risposte"].get(r["id"])
        out.append(dict(r, tipo=r.get("tipo") or tipo_richiesta(r), risposta=_risposta_breve(r["id"], x) if x else None))
    return out


def coda_log(n=40):
    try:
        with open(os.path.join(cartella_dati(), "log.txt"), "r", encoding="utf-8") as f:
            return f.read().splitlines()[-n:]
    except Exception:
        return []


def _file_quaderno():
    return os.path.join(cartella_dati(), "quaderno.json")


_COSTO_LOCK = threading.Lock()


def _file_costo():
    return os.path.join(cartella_dati(), "costo_api.json")


LIMITE_MESE = 2.0   # dollari al mese: oltre, le funzioni a pagamento si fermano


def _carica_costo():
    try:
        with open(_file_costo(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    m = time.strftime("%Y-%m")
    if m == "2026-11" and not d.get("base_2026-11"):
        d[m] = d.get(m, 0.0) + 1.04      # speso prima del contatore (dato dal pilota il 25/11)
        d["base_2026-11"] = True
    return d, m


def costo_mese():
    d, m = _carica_costo()
    return {"mese": m, "dollari": round(d.get(m, 0.0), 4), "limite": LIMITE_MESE}


def _registra_costo(modello, uso):
    with _COSTO_LOCK:
        d, m = _carica_costo()
        d[m] = d.get(m, 0.0) + claude_api.costo_uso(modello, uso)
        with open(_file_costo(), "w", encoding="utf-8") as f:
            json.dump(d, f)


_AUTORIZZATE = {"n": 0}


def _controllo_limite():
    c = costo_mese()
    if c["dollari"] >= LIMITE_MESE:
        if _AUTORIZZATE["n"] > 0:
            _AUTORIZZATE["n"] -= 1      # un'autorizzazione vale per una sola richiesta
            return
        raise RuntimeError("LIMITE: limite mensile di %.0f dollari raggiunto." % LIMITE_MESE)


claude_api.SU_USO = _registra_costo
claude_api.PRIMA = _controllo_limite


def _motore_gemini():
    """Interruttore Claude/Gemini (Impostazioni). Gemini solo se scelto E con la chiave salvata; altrimenti Claude."""
    imp = carica_impostazioni()
    if imp.get("motore") == "gemini" and imp.get("gemini_key"):
        return {"chiave": imp["gemini_key"], "modello": imp.get("gemini_modello") or claude_api.GEMINI_MODELLO}
    return None


claude_api.MOTORE = _motore_gemini


class ServerUnico(ThreadingHTTPServer):
    """Su Windows "riusa indirizzo" permette a una SECONDA copia di Simapex di aprirsi sulla stessa porta:
    le due copie poi correggevano le pressioni due volte (log del 27/11 con righe doppie nello stesso secondo).
    Senza "riusa indirizzo" Windows rifiuta la seconda porta in ascolto, ma lascia riaprire subito dopo un
    aggiornamento (le connessioni vecchie in chiusura non bloccano): se Simapex è già aperto, la seconda copia
    mostra solo la pagina e si chiude."""
    allow_reuse_address = os.name != "nt"
    request_queue_size = 64      # la pagina chiede molti file insieme: con la coda di serie (5) Windows ne rifiutava


_PRESSIONI_LOCK = threading.Lock()


def chiave_ai(imp=None):
    """Chiave del motore dei consigli attivo (Claude o Gemini); None se manca."""
    imp = imp if imp is not None else carica_impostazioni()
    if imp.get("motore") == "gemini" and imp.get("gemini_key"):
        return imp["gemini_key"]
    return imp.get("claude_key")

_AVVISO_SETUP = {"id": 0, "testo": ""}
_AUTO_FATTO = set()


def _file_pressioni_fatte():
    return os.path.join(cartella_dati(), "pressioni_fatte.json")


def _gia_corretto(chiave):
    """Vero se questa sessione (auto, pista, ultimo giro) è già stata corretta, anche da un'altra copia del programma."""
    try:
        with open(_file_pressioni_fatte(), "r", encoding="utf-8") as f:
            return json.load(f).get("ultima") == list(chiave)
    except Exception:
        return False


def _segna_corretto(chiave):
    try:
        with open(_file_pressioni_fatte(), "w", encoding="utf-8") as f:
            json.dump({"ultima": list(chiave), "ts": time.time()}, f)
    except Exception:
        pass


def giri_dopo_correzione(sess, auto, pista):
    """Solo i giri finiti DOPO l'ultima correzione automatica su questa auto e pista: i giri prima misurano
    ancora le pressioni vecchie e, se ricontati, farebbero correggere di nuovo gli stessi click (27/11: 4 correzioni in 6 minuti)."""
    try:
        with open(_file_pressioni_fatte(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return sess
    u = d.get("ultima") or []
    if len(u) < 2 or u[0] != auto or u[1] != pista or not d.get("ts"):
        return sess
    return [x for x in sess if (x.get("ts") or 0) > d["ts"]]


def auto_pressioni(forza=False):
    """Su richiesta corregge le pressioni in un setup NUOVO e prepara un avviso breve.
    Una sola correzione per sessione: mai due volte gli stessi click sullo stesso file."""
    with _PRESSIONI_LOCK:
        return _auto_pressioni(forza)


def _auto_pressioni(forza=False):
    st = _lettore.stato()
    if not st.get("collegato") or st.get("gioco") != "ACC":     # solo ACC ha i file di setup
        return
    giri = registro_stile().giri
    if not giri:
        return
    ult = giri[-1]
    if not forza and time.time() - (ult.get("ts") or 0) < 60:
        return
    sess = ultima_sessione(giri, ult["auto"], ult["pista"])
    if not forza:
        sess = giri_dopo_correzione(sess, ult["auto"], ult["pista"])
    chiave = (ult["auto"], ult["pista"], ult.get("ts"))
    if not forza and (chiave in _AUTO_FATTO or _gia_corretto(chiave)):
        return None
    if len(sess) < (4 if forza else SCARTA_PRIMI_MIN):
        return "pochi giri" if forza else None
    _AUTO_FATTO.add(chiave)
    prop = pressioni.proposta(sess, None)
    if not prop["modifiche"]:
        return "ok" if forza else None
    el = [f for f in elenco_setup()["file"] if f["valido"] and f["auto"] == ult["auto"] and f["pista"] == ult["pista"]]
    if not el:
        return
    f = max(el, key=lambda x: x["modificato"])
    cartella = trova_cartella_setup()
    percorso = os.path.join(cartella, f["auto"], f["pista"], f["nome"])
    with open(percorso, "r", encoding="utf-8-sig") as fh:
        setup = json.load(fh)
    mod, _ = assistente.valida_modifiche(setup, prop["modifiche"], True)
    if not mod:
        return
    nuovo_file = assistente.nome_nuovo_file(os.path.dirname(percorso), f["nome"])
    with open(os.path.join(os.path.dirname(percorso), nuovo_file), "x", encoding="utf-8") as fh:
        json.dump(assistente.applica(setup, mod), fh, indent=4)      # file NUOVO: quelli che ci sono non si toccano
    _segna_corretto(chiave)
    nome = nuovo_file[:-5]
    _AVVISO_SETUP["id"] = int(time.time())
    _AVVISO_SETUP["testo"] = "Ho corretto le pressioni. Prima di uscire carica il setup " + nome + "."
    scrivi_log("auto pressioni: %s (%d modifiche)" % (f["nome"], len(mod)))
    qq = carica_quaderno()
    qq.append({"id": int(time.time()), "ora": time.strftime("%Y-%m-%d %H:%M"), "auto": f["auto"], "pista": f["pista"],
               "da": f["nome"], "nuovo": nuovo_file, "sensazioni": "", "problema": "Correzione automatica pressioni",
               "modifiche": [{"parametro": assistente.nome_leggibile(m["percorso"]), "click": m["click"], "motivo": m["motivo"]} for m in mod], "esito": None})
    salva_quaderno(qq[-200:])
    return "fatto" if forza else None


SCARTA_PRIMI_MIN = 6


def carica_quaderno():
    try:
        with open(_file_quaderno(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def salva_quaderno(q):
    with open(_file_quaderno(), "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False, indent=1)


_gomme = {"auto": None, "pista": None, "n": 0, "p": [0.0] * 4, "t": [0.0] * 4, "tmax": [0.0] * 4, "z": [[0.0] * 4 for _ in range(3)], "nz": 0}


def campiona_gomme(d):
    """Accumula pressioni e temperature gomme mentre l'auto si muove (media sulla guida)."""
    if not d.get("collegato") or (d.get("velocita") or 0) < 60:
        return
    if (d.get("auto"), d.get("pista")) != (_gomme["auto"], _gomme["pista"]):
        _gomme.update(auto=d.get("auto"), pista=d.get("pista"), n=0, p=[0.0] * 4, t=[0.0] * 4, tmax=[0.0] * 4, z=[[0.0] * 4 for _ in range(3)], nz=0)
    pr, te = d.get("pressioni") or [], d.get("temp_gomme") or []
    if len(pr) != 4 or len(te) != 4:
        return
    _gomme["n"] += 1
    for i in range(4):
        _gomme["p"][i] += pr[i]
        _gomme["t"][i] += te[i]
        _gomme["tmax"][i] = max(_gomme["tmax"][i], te[i])
    z = d.get("temp_zone")
    if z and all(len(z.get(k, [])) == 4 for k in ("interna", "centro", "esterna")):
        _gomme["nz"] += 1
        for j, k in enumerate(("interna", "centro", "esterna")):
            for i in range(4):
                _gomme["z"][j][i] += z[k][i]


def riepilogo_gomme():
    n = _gomme["n"]
    if n < 30:
        return None
    nomi = ["ant_sx", "ant_dx", "post_sx", "post_dx"]
    return {"secondi_di_guida": n,
            "pressione_media_psi": {nomi[i]: round(_gomme["p"][i] / n, 1) for i in range(4)},
            "temperatura_media_C": {nomi[i]: round(_gomme["t"][i] / n) for i in range(4)},
            "temperatura_max_C": {nomi[i]: round(_gomme["tmax"][i]) for i in range(4)},
            "temperatura_zone_C": ({nomi[i]: {k: round(_gomme["z"][j][i] / _gomme["nz"])
                                              for j, k in enumerate(("interna", "centro", "esterna"))}
                                    for i in range(4)} if _gomme["nz"] >= 30 else None)}


_stile = [None]


def aggiorna_esiti():
    try:
        q = carica_quaderno()
        if esito.aggiorna(q, registro_stile().giri):
            salva_quaderno(q)
    except Exception:
        pass


def registro_stile():
    if _stile[0] is None:
        _stile[0] = RegistroStile(os.path.join(cartella_dati(), "stile.json"))
    return _stile[0]


def _carica_pista_online(pista, t):
    """Condivide il disegno appena registrato (se la chiave di invio è configurata)."""
    try:
        tok = carica_impostazioni().get("gh_token")
        if tok:
            invio.carica_file(invio.DEPOSITO_PREDEFINITO, tok, "pc/piste/%s.json" % circuito.nome_file(pista),
                              json.dumps(t), "disegno pista " + str(pista))
    except Exception:
        pass


_tr = [None]


def _perdita_tratto(auto, pista):
    def f(giri_sessione):
        c = tracce.confronto_sessione(tracce_giri(), auto, pista, giri_sessione, [])
        r = ((c or {}).get("rif") or {}).get("record")
        if not r:
            return None
        seg = r["segmenti"]
        i = max(range(len(seg)), key=lambda k: seg[k])
        return (i, seg[i])
    return f


def tracce_giri():
    if _tr[0] is None:
        _tr[0] = tracce.Tracce(os.path.join(cartella_dati(), "tracce"))
        _tr[0].sporco_fn = lambda ms: any(x.get("tempo_ms") == ms and x.get("sporco") for x in misure().sessione[-2:])
    return _tr[0]


_blocco = {"t": 0.0, "ruota": None}

_analisi = [None]
_squadra = [None]


def dati_garage():
    """v01: guida del volante e storico delle modifiche (il calcolo del FOV è nel browser, stessa formula di garage.calcola)."""
    try:
        storico = box_squadra().storico_garage()
    except Exception:
        storico = []
    return {"guida": garage.guida_g29(), "storico": storico}


def box_squadra():
    if _squadra[0] is None:
        _squadra[0] = squadra.Squadra(cartella_dati())
        _squadra[0].al_confermato = lambda gioco, nome: corso.salva_setup(cartella_dati(), gioco, nome)
        _squadra[0].consumo = consumo_per_giro
        _squadra[0].storico = storico_benzina      # q28b: consumo, energia e passo per la benzina della sessione
        _squadra[0].ricordo = lambda info, passi: memoria_dati().ricordo(info, passi)      # q29: «l'altra volta a Imola avevi...»
    return _squadra[0]


_avvisi = box_radio.Avvisi()      # le promesse dell'ingegnere («ti avviso io»)


def vista_squadra(gioco=""):
    st = _lettore.stato()
    return box_squadra().vista(st if st.get("collegato") else None, giochi.normalizza(gioco) or None)


_nota_giochi = {"t": 0.0, "v": ""}


def nota_giochi():
    """La riga sulla divisione dei dati per le Novità (letta da file al massimo ogni 30 secondi)."""
    if time.time() - _nota_giochi["t"] > 30:
        _nota_giochi.update(t=time.time(), v=nota_dati(cartella_dati()))
    return _nota_giochi["v"]


def nota_dati(cartella):
    """Le righe delle Novità sui dati riordinati: divisione per gioco (0.73) e per classe di auto (0.75)."""
    return " ".join(x for x in (giochi.nota_novita(cartella), classi.nota_novita(cartella)) if x)


def gioco_da(path):
    """Il gioco scelto dalla schermata (?g=...): '' se non c'è."""
    from urllib.parse import parse_qs, urlparse
    return giochi.normalizza((parse_qs(urlparse(path).query).get("g") or [""])[0][:40])


def giri_di(gioco):
    """I giri di quel gioco (tutti se non è indicato): un giro ACC non conta mai per LMU."""
    return giochi.filtra(registro_stile().giri, gioco)


def giri_completi(gioco=""):
    """q29c: solo per VEDERE (Sessioni, «sporco»): i giri del registro dello stile con in piu' quello che sa solo il registro dell'analisi
    (giro annullato dal gioco, nome auto, gomme). Copie: i registri non cambiano."""
    return giochi.filtra(sessioni_gioco.arricchisci(registro_stile().giri, misure().giri, True), gioco)


def _gioco_voce(x):
    return giochi.normalizza(x.get("gioco")) or giochi.LMU


_gara_cache = {"t": 0.0, "v": None}


def gara_vicina_lmu(gioco, adesso):
    """q28b: la prossima gara di Le Mans Ultimate in calendario entro 35 giorni (per «Oggi ti consiglio»). Copia per 2 minuti."""
    if time.time() - _gara_cache["t"] < 120:
        return _gara_cache["v"]
    risultato = None
    try:
        import datetime
        ora = datetime.datetime.now()
        for v in voci_calendario(giochi.LMU):
            if v.get("fatto") or " · " not in str(v.get("titolo") or ""):
                continue
            quando = datetime.datetime.strptime(str(v["quando"])[:16], "%Y-%m-%d %H:%M")
            giorni = (quando - ora).total_seconds() / 86400.0
            if giorni < 0 or giorni > 35:
                continue
            parti = str(v["titolo"]).split(" · ")
            corta = carriera.corta_da_testo(parti[-1])
            if not corta:
                continue
            risultato = {"corta": corta, "pista": parti[-1], "quando": v["quando"], "giorni": int(giorni), "nome": parti[0],
                         "sessioni": v.get("sessioni") or []}
            break
    except Exception:
        risultato = None
    _gara_cache.update(t=time.time(), v=risultato)
    return risultato



def voci_calendario(gioco):
    """Calendario personale di un gioco + le gare dell'account SimGrid collegato (sola lettura, dall'ultima copia: niente rete qui)."""
    voci = giochi.filtra(calendario.carica(cartella_dati()), gioco, _gioco_voce)
    c = simgrid_cal.copia(cartella_dati()) if carica_impostazioni().get("simgrid_ical") else None
    if c:
        sg = [v for v in simgrid_cal.come_voci(simgrid_cal.prossime(c["gare"])) if not gioco or v["gioco"] in (gioco, simgrid_cal.ALTRO)]
        voci = sorted(voci + sg, key=lambda x: x["quando"])
    mie = [v for v in gare_condivise.come_voci(gare_condivise.gare(cartella_dati())) if not gioco or v["gioco"] in (gioco, simgrid_cal.ALTRO)]      # q22: gare condivise
    if mie:
        voci = sorted(voci + mie, key=lambda x: x["quando"])
    return squadra.annota_gare(voci, registro_stile().giri)       # q26: setup consigliato per ogni gara di LMU (q28b: e benzina)


_lunghezze = {}


def misure():
    if _analisi[0] is None:
        _analisi[0] = analisi.Analisi(cartella_dati())
        _analisi[0].dopo_giro = lambda sess: carriera.radio(cartella_dati(), sess)
        _analisi[0].esercizio = lambda gioco: allenamento.scelta_attuale(cartella_dati(), gioco)      # consigli in tempo reale (0.83.0)
        _analisi[0].riassunto_fn = _riassunto_sessione      # q29b: riassunto a voce di fine sessione + obiettivo di tempo
    return _analisi[0]


def lunghezza_pista(pista):
    """Metri del giro dal disegno della pista (LMU li dà da solo)."""
    if pista and pista not in _lunghezze:
        t = circuito.carica_tracciato(pista, os.path.join(cartella_dati(), "piste"))
        if not (t or {}).get("lunghezza_m"):
            return None
        _lunghezze[pista] = t["lunghezza_m"]
    return _lunghezze.get(pista)


def adesso(scelto=""):
    """«Cosa fare adesso», corso e titolo della sessione. Solo calcoli sui giri già salvati."""
    cart = cartella_dati()
    st = _lettore.stato()
    a = misure()
    c = corso.stato(cart, list(a.giri))
    scelto = scelto if scelto in carriera.GIOCHI else ""
    live = bool(st.get("collegato")) and (not scelto or st.get("gioco") == scelto)     # si guarda la carriera scelta, anche se un altro gioco è aperto
    miei = [g for g in a.giri if not scelto or g.get("gioco") == scelto]
    ultimo = miei[-1] if miei else {}
    base = st if live else ultimo
    gioco = (st.get("gioco") or "ACC") if live else (scelto or ultimo.get("gioco") or corso.GIOCO)
    n = corso.conta_sessioni([g for g in a.giri if g.get("gioco") == gioco])
    if not (live and a.sessione):
        n += 1
    lez = "finito" if c["finito"] else "%d di %d: %s" % (c["indice"] + 1, c["totale"], c["lezioni"][c["indice"]]["titolo"])
    titolo = {"gioco": gioco, "auto": base.get("nome_auto") or base.get("auto") or "", "pista": base.get("nome_pista") or base.get("pista") or "",
              "setup": corso.nome_setup(cart, gioco), "sessione": str(n), "lezione": lez, "in_corso": live}
    car = carriera.stato(cart, gioco, list(a.giri), corso.nome_setup(cart, gioco), live=st)
    parole_debrief(cart, gioco, car.get("debrief"))
    b = car["briefing"]
    titolo["tappa"] = "%s, %s" % (b["nome_tappa"], b["pista"])
    if not titolo["pista"] or not live:
        titolo.update(auto=b["auto"], pista=b["pista"])      # senza gioco aperto si parla della prossima sessione
    return {"carriera": car, "profilo": profilo.breve(_cache_profilo["d"]), "corso": c, "titolo": titolo, "fine": a.fine, "commenti": list(reversed(giochi.filtra(corso.commenti(cart), gioco, _gioco_voce)[-15:]))}



_parole_chieste = set()


def parole_debrief(cart, gioco, d):
    """Il commento dell'ingegnere al debrief, scritto da Gemini una volta sola e mai mentre si guida."""
    if not d or d.get("parole") or d.get("visto") or d.get("id") in _parole_chieste or in_pista_ora():
        return
    chiave = chiave_radio()
    if not chiave:
        return
    _parole_chieste.add(d["id"])

    def lavoro():
        try:
            testo = radio_ai.commento(chiave, json.dumps({k: d.get(k) for k in ("titolo", "bene", "migliora", "esercizio")}, ensure_ascii=False))
            if testo:
                carriera.salva_parole(cart, gioco, d["id"], testo)
        except Exception:
            scrivi_log("debrief: commento non riuscito")

    threading.Thread(target=lavoro, daemon=True).start()


def consumo_per_giro(auto, pista):
    g = [x for x in registro_stile().giri if x["auto"] == auto and x["pista"] == pista and x.get("carburante") is not None][-4:]
    # solo giri attaccati uno all'altro: tra due uscite il carburante cambia perché lo si carica diverso
    d = [g[i - 1]["carburante"] - g[i]["carburante"] for i in range(1, len(g))
         if g[i].get("ts", 0) - g[i - 1].get("ts", 0) <= (g[i].get("tempo_ms") or 200000) / 1000.0 * 1.3 + 15]
    d = sorted(x for x in d if x > 0)
    return round(d[(len(d) - 1) // 2], 2) if d else None


def storico_benzina(auto, pista):
    """q28b: consumo (litri a giro), energia (% a giro) e passo gara di quest'auto su questa pista, dai giri salvati."""
    return benzina_gara.dai_giri(registro_stile().giri, auto, pista)


def passo_storico(auto, pista):
    """Passo di una gara su questa pista con questa auto, dai giri già fatti (serve prima del primo giro della sessione)."""
    t = [x["tempo_ms"] for x in registro_stile().giri if x.get("auto") == auto and x.get("pista") == pista and x.get("tempo_ms")]
    if not t:
        return None
    best = min(t)
    buoni = sorted(x for x in t if x <= best * 1.05)
    return round(buoni[len(buoni) // 2])


def _gara_da_voce(v, ora, giri, max_giorni=3):
    """s01/u01: una voce del calendario come «gara» per il foglio (pista, durata, benzina se si sa). None se non e' una gara o e' troppo lontana."""
    import datetime
    try:
        if v.get("fatto") or str(v.get("tipo") or "gara").lower() in ("sessione", "prove", "lezione", "allenamento", "proposta"):
            return None
        quando = datetime.datetime.strptime(str(v["quando"])[:16], "%Y-%m-%d %H:%M")
        giorni = (quando - ora).total_seconds() / 86400.0
        if giorni < -0.05 or giorni > max_giorni:
            return None
        titolo = str(v.get("titolo") or "")
        testo_pista = titolo.split(" · ")[-1]
        durata = None
        for x in v.get("sessioni") or []:
            if "gara" in str(x.get("tipo") or "").lower():
                durata = benzina_gara.minuti_da_testo(x.get("durata"))
        pista_id, nome_pista = None, None
        for g in reversed(giri):
            if g.get("pista") and benzina_gara.stessa_pista(testo_pista, g["pista"]):
                pista_id, nome_pista = g["pista"], g.get("nome_pista")
                break
        b = v.get("benzina") or {}
        return {"nome": titolo.split(" · ")[0] if " · " in titolo else titolo, "quando": str(v["quando"])[:16], "giorni": round(giorni, 1),
                "durata_min": durata, "litri": b.get("litri"), "auto": b.get("auto"), "nome_auto": b.get("nome_auto"),
                "pista_testo": testo_pista, "pista": pista_id, "nome_pista": nome_pista}
    except Exception:
        return None


def _gara_a_breve(gioco, giri):
    """s01: la prima gara del calendario nei prossimi 3 giorni (non fatta) di quel gioco, con pista, durata e benzina se si sa."""
    ora = _ora_ora()
    for v in voci_calendario(gioco):
        r = _gara_da_voce(v, ora, giri)
        if r:
            return r
    return None


def voce_dal_telefono(c):
    """u01: una lezione o una gara scritta a mano sul telefono (a casa o dalla cartella pc/calendario-telefono). Solo tipi sicuri, testi corti."""
    tipo = str(c.get("tipo") or "")
    if tipo not in ("lezione", "gara"):
        return False
    q = str(c.get("quando") or "").replace("T", " ")[:16]
    if not piano._data(q) or len(q) < 16:
        return False
    calendario.aggiungi(cartella_dati(), q, str(c.get("titolo") or ("Lezione col coach" if tipo == "lezione" else "Gara online"))[:120], tipo, True,
                        str(c.get("nota") or "")[:200], giochi.normalizza(c.get("gioco")) or giochi.LMU)
    if tipo == "lezione":
        verifica_prove.RACCOLTA.evento_telefono("lezione_arrivata")      # y01: prova 9
    return True


CARTELLA_CALENDARIO_TELEFONO = "pc/calendario-telefono"      # fuori casa il telefono scrive qui un file per ogni lezione/gara aggiunta a mano


def _calendario_dal_telefono(imp):
    """u01: legge le voci scritte dal telefono fuori casa, le aggiunge al calendario e cancella i file letti. Mai a guida in corso (chi chiama lo garantisce)."""
    repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp.get("gh_token")
    if not tok:
        return
    try:
        nomi = [n for n in invio.elenco_cartella(repo, tok, CARTELLA_CALENDARIO_TELEFONO) if n.endswith(".json")]
    except Exception:
        return
    for n in nomi[:10]:
        try:
            c = json.loads(invio.leggi_file(repo, tok, CARTELLA_CALENDARIO_TELEFONO + "/" + n) or "{}")
            voce_dal_telefono(c if isinstance(c, dict) else {})
        except Exception:
            scrivi_log("calendario dal telefono: file non letto")
        invio.elimina_file(repo, tok, CARTELLA_CALENDARIO_TELEFONO + "/" + n)


CARTELLA_LETTURE_TELEFONO = "pc/telefono-letture"      # y01: segni piccoli del telefono fuori casa («ho letto il Dopo»): solo ora e fuori_casa


def _letture_dal_telefono(imp):
    """y01 (prova 9): legge i segni di lettura lasciati dal telefono, li cancella e avvisa il controllo delle prove. Mai a guida in corso (chi chiama lo garantisce)."""
    repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp.get("gh_token")
    if not tok:
        return
    try:
        nomi = [n for n in invio.elenco_cartella(repo, tok, CARTELLA_LETTURE_TELEFONO) if n.endswith(".json")]
    except Exception:
        return
    for n in nomi[:10]:
        try:
            c = json.loads(invio.leggi_file(repo, tok, CARTELLA_LETTURE_TELEFONO + "/" + n) or "{}")
            if isinstance(c, dict) and c.get("fuori_casa") is True and c.get("cosa") == "dopo_letto":
                verifica_prove.RACCOLTA.evento_telefono("dopo_letto")
        except Exception:
            scrivi_log("lettura dal telefono: file non letto")
        invio.elimina_file(repo, tok, CARTELLA_LETTURE_TELEFONO + "/" + n)


def giorni_giocati(gq=""):
    """u01: i giorni (AAAA-MM-GG) con almeno un giro, per il piano: un giorno senza giri e' un giorno saltato."""
    out = set()
    try:
        for g in giri_di(gq):
            if g.get("ts"):
                out.add(time.strftime("%Y-%m-%d", time.localtime(g["ts"])))
        for x in debriefing._leggi(cartella_dati(), debriefing.FILE_FATTE, []):
            if (not gq or x.get("gioco") in (gq, None)) and x.get("giorno"):
                out.add(x["giorno"])
    except Exception:
        pass
    return out


_ORA_PROVA = [None]      # solo per le prove con date finte


def _ora_ora():
    import datetime
    return _ORA_PROVA[0] or datetime.datetime.now()


def piano_dati(gq="", adesso=None):
    """u01: il calendario dinamico di un gioco. Si ricalcola ogni volta da oggi (nessun arretrato); solo calcoli, mai la rete."""
    try:
        gq = giochi.normalizza(gq) or giochi.LMU
        r = piano.costruisci(voci_calendario(gq), giorni_giocati(gq), piano.carica_prefs(cartella_dati()), adesso or _ora_ora())
        r["gioco"] = gq
        return r
    except Exception:
        scrivi_log("piano: " + traceback.format_exc().splitlines()[-1])
        return {"ok": False, "sessioni": [], "note": [], "eventi": [], "prefs": piano.prefs_valide(None)}


def scuola_dati(gq=""):
    """t01: scuola a 5 gradini + 5 punteggi + focus del coach. Conti sui giri gia' salvati (registro dello stile, al massimo 400 giri):
    niente letture dal gioco. Il gradino non scende mai da solo."""
    try:
        gq = giochi.normalizza(gq)
        if not gq:
            tutti = registro_stile().giri
            gq = (tutti[-1].get("gioco") if tutti else "") or giochi.LMU
        cart = cartella_dati()
        storico = punteggi.aggiorna(cart, gq, giri_di(gq))
        r = gradini.costruisci(storico, punteggi.gradino_salvato(cart, gq))
        punteggi.salva_gradino(cart, gq, r["gradino"])
        r["gioco"] = gq
        return r
    except Exception:
        scrivi_log("scuola: " + traceback.format_exc().splitlines()[-1])
        return {"ok": False}


_focus_cache = {"t": 0.0, "g": None, "f": None}


def focus_coach(gq=""):
    """Il focus di oggi (uno solo). Dalla copia in memoria, ricalcolata al massimo ogni 5 minuti: mai pesante in pista."""
    if _focus_cache["f"] is None or time.time() - _focus_cache["t"] > 300 or _focus_cache["g"] != gq:
        r = scuola_dati(gq)
        _focus_cache.update({"t": time.time(), "g": gq, "f": r.get("focus") if r.get("ok") else {}})
    return _focus_cache["f"] or None


def foglio_dati(minuti=60, gq="", data_piano=""):
    """s01: foglio di lavoro della fase PRIMA. Solo giri salvati + stato gia' letto + calendario salvato (niente rete, niente IA)."""
    import datetime
    try:
        st = _lettore.stato()
        gq = giochi.normalizza(gq)
        live = bool(st.get("collegato")) and (not gq or st.get("gioco") == gq)
        tutti = giri_di(gq)
        if live:
            gioco, auto, pista, nome_pista = st.get("gioco"), st.get("auto"), st.get("pista"), st.get("nome_pista")
        else:
            u = tutti[-1] if tutti else {}
            auto, pista, nome_pista = u.get("auto"), u.get("pista"), u.get("nome_pista")
            gioco = gq or giochi.da_chiavi(auto, pista) or giochi.LMU
        gara = _gara_a_breve(gioco, tutti)
        sp = None
        if data_piano:      # u01: l'allenamento del calendario apre il SUO foglio, gia' pronto (pista, auto, focus e benzina di quella gara)
            sp = piano.voce_del_giorno(piano_dati(gioco), str(data_piano)[:10])
            if sp and sp.get("evento"):
                ev = sp["evento"]
                voce = next((v for v in voci_calendario(gioco) if str(v.get("quando"))[:16] == ev.get("quando") and v.get("titolo") == ev.get("titolo")), None)
                gp = _gara_da_voce(voce, datetime.datetime(2000, 1, 1), tutti, 10 ** 6) if voce else None
                if gp:
                    gp["giorni"] = (datetime.datetime.strptime(gp["quando"], "%Y-%m-%d %H:%M") - _ora_ora()).total_seconds() / 86400.0
                    gp["giorni"] = round(gp["giorni"], 1)
                if sp["k"] in ("passo_gara", "qualifica"):
                    gara = gp
                elif sp["k"] == "conoscenza" and gp:
                    gara = None
                    pista, nome_pista = gp["pista"], gp["nome_pista"] or gp["pista_testo"]
                    auto = gp["auto"] or auto
                else:
                    gara = None
            else:
                gara = None
        if gara:
            pista = gara["pista"]
            nome_pista = gara["nome_pista"] or gara["pista_testo"]
            auto = gara["auto"] or auto
        mie = [g for g in tutti if g.get("auto") == auto and g.get("pista") == pista] if auto and pista else []
        nome_auto = (next((g.get("nome_auto") for g in reversed(mie) if g.get("nome_auto")), "")
                     or (gara or {}).get("nome_auto") or (st.get("nome_auto") if live else "") or "")
        meteo = foglio.meteo_di(st if live else None)
        r = foglio.costruisci(minuti, gioco, auto, nome_auto, pista, nome_pista, mie, meteo, _punto_debole(), gara,
                             obiettivo_debrief=debriefing.obiettivo_salvato(cartella_dati(), gioco), focus_coach=(scuola_dati(gioco) or {}).get("focus"),
                             piano=sp if (sp and sp.get("focus")) else None)
        r["live"] = live
        r["briefing"] = foglio.briefing(r)
        r["mappa"] = _mappa_pista(pista)
        r["pista_file"] = pista or ""
        return r
    except Exception:
        scrivi_log(traceback.format_exc())
        return {"ok": False, "briefing": foglio.briefing(None)}


def programma_sessione(path):
    """Programma prima della sessione + riepilogo dell'ultima + rivalutazione. Solo calcoli sui giri salvati."""
    from urllib.parse import parse_qs, urlparse
    try:
        q = parse_qs(urlparse(path).query)
        st = _lettore.stato()
        gq = giochi.normalizza((q.get("g") or [""])[0])
        g = giri_di(gq)
        if gq and st.get("gioco") != gq:
            st = {}          # un altro gioco è aperto: qui si parla solo del gioco scelto
        auto, pista, gioco = st.get("auto"), st.get("pista"), st.get("gioco") or gq
        if (not auto or not pista) and g:
            auto, pista = g[-1]["auto"], g[-1]["pista"]
        if not gioco and pista:
            gioco = giochi.da_chiavi(auto, pista)
        tipo = programma.tipo_da_numero((q.get("t") or [st.get("sessione") if st.get("collegato") else 0])[0])
        ultimo = None
        sessioni = [x for x in reversed(tutte_le_sessioni(g)) if x and x[0].get("auto") == auto and x[0].get("pista") == pista]
        sess = sessioni[-1] if sessioni else []
        if sess:
            cr = None
            try:
                seg = ((tracce.confronto_sessione(tracce_giri(), auto, pista, sess, []) or {}).get("rif") or {}).get("record", {}).get("segmenti")
                cr = (coach.riepilogo(sess, seg) or {}).get("righe")
            except Exception:
                cr = None
            ultimo = programma.riepilogo(sess, giochi.filtra(carica_quaderno(), gioco), cr)
            if ultimo:
                ultimo["quando"] = time.strftime("%d/%m %H:%M", time.localtime(sess[-1].get("ts") or 0))
        pendente = None
        ultimo_ts = sess[-1].get("ts", 0) if sess else 0
        for v in reversed(carica_quaderno()):
            if (v.get("auto"), v.get("pista")) == (auto, pista) and (v.get("id") or 0) > ultimo_ts and not v.get("esito"):
                pendente = programma.descrivi_modifica(v) + ((" (setup " + str(v["nuovo"]) + ")") if v.get("nuovo") and v.get("nuovo") != v.get("da") else "")
                break
        ob = None
        try:
            ob = obiettivi.stato(cartella_dati(), g, auto, pista, _perdita_tratto(auto, pista)) if auto and pista else None
        except Exception:
            ob = None
        prog = programma.programma(tipo, gioco, ob, consumo_per_giro(auto, pista) if auto else None,
                                   passo_storico(auto, pista) if auto else None, ultimo, pendente)
        return {"ok": True, "auto": auto, "pista": pista, "programma": prog, "ultimo": ultimo,
                "rivalutazione": programma.rivalutazione(sessioni) if auto else None}
    except Exception:
        scrivi_log(traceback.format_exc())
        return {"ok": False}


_tastiera = ptt.Tastiera()
ptt.NUMERI_AUTO["f"] = lambda: bool(gioco_aperto())   # numeri 1-9 per le schermate: attivi da soli con un gioco aperto
_tastiera.blocca = lambda: _proc.get("v") == "F1 25"   # solo con F1 25 aperto i tasti non arrivano al gioco


def applica_mappa_volante(imp):
    """Una volta sola: la radio va sul tasto della mappa approvata e si liberano i tasti che la mappa dà ai giochi. True se ha cambiato."""
    if imp.get("mappa_volante") == 1:
        return False
    imp["ptt_tasto"] = mappa_volante.RADIO
    imp["tasti_azioni"] = {a: n for a, n in (imp.get("tasti_azioni") or {}).items() if n not in mappa_volante.OCCUPATI}
    imp["mappa_volante"] = 1
    return True


_ptt = ptt.Ptt(carica_impostazioni().get("ptt_tasto", mappa_volante.RADIO), azioni=carica_impostazioni().get("tasti_azioni", {}),
               riservati=mappa_volante.OCCUPATI, fisso=mappa_volante.RADIO)
_scorciatoie = scorciatoie.Scorciatoie(gioco=lambda: bool(_proc.get("v") or _proc.get("lmu")))   # _proc: aggiornato ogni 3 s
ptt.ATTIVA["f"] = lambda: _scorciatoie.attiva
_ptt.extra = lambda: _scorciatoie.parla
_radio = radio.Radio(log=lambda m: scrivi_log(m), voce=lambda t: sintetizza_voce(t),
                     finestra_viva=lambda: time.time() - _ultima_richiesta[0] < 3)
def silenzioso():
    """0.86.0: modalità silenziosa (lezioni, chiamate): solo cruscotto e registrazione, niente voce, bip, radio e consigli."""
    if _silenzio[0] is None:
        try:
            _silenzio[0] = bool(carica_impostazioni().get("silenzioso"))
        except Exception:
            _silenzio[0] = False
    return bool(_silenzio[0])


_silenzio = [None]


def _salva_livello_radio(livello):
    imp = carica_impostazioni()
    imp["radio_livello"] = livello
    salva_impostazioni(imp)
    scrivi_log("radio: livello %s" % livello)


# r01: la regia decide se e quando dire un avviso spontaneo (la finestra propone e pronuncia soltanto)
_regia_iniz = [False]
_regia = regia_radio.Regia(livello=carica_impostazioni().get("radio_livello"), salva=_salva_livello_radio, silenzioso=lambda: silenzioso())
def _osserva_regia(tipo, d):
    """y01: la regia racconta al controllo delle prove cosa ha detto e quando cambia livello (nessuna decisione, nessun calcolo)."""
    if tipo == "avviso":
        verifica_prove.RACCOLTA.avviso(d["ev"], d["st"])
    elif tipo == "livello":
        verifica_prove.RACCOLTA.livello_cambiato(d["da"], d["a"])


_regia.osserva = _osserva_regia
_spontanea = radio_auto.Spontanea()      # k03: cosa dice da sola la radio (poche cose, tutte da dati veri)
ing_setup.OSSERVA[0] = lambda creato, leggibile, intatto: verifica_prove.RACCOLTA.setup_file(creato, leggibile, intatto)
_riconoscitore = riconoscimento_win.Riconoscitore(os.path.join(cartella_dati(), "riconoscimento"), log=lambda m: scrivi_log(m))     # r02
_lezione = lezione.Registratore(lambda: cartella_dati(), gioco=lambda: _gioco_ora())     # q23: «Registra lezione» (processo a parte, priorità bassa)
_lez_lavoro = {"nome": "", "avanza": "", "errore": "", "prossima": 0, "saltate": {}}
_snap_ptt = {"t": 0.0, "st": None}      # g01: lo stato del gioco alla pressione del tasto radio (li' e' dove Otto dice l'appunto)


def _snap_pressione():
    try:
        _snap_ptt.update(t=time.time(), st=dict(_lettore.stato()))
    except Exception:
        pass


# g01: col Silenzioso il tasto radio ascolta SOLO per gli appunti (niente risposte, niente suoni di inizio/fine, niente avvisi a voce)
_radio.muto = lambda: silenzioso()
_ptt.alla_pressione = lambda: (_snap_pressione(), _radio.premuto(), radio_scalda())
# se F11 è anche il tasto radio scelto vale sempre: niente avviso «tasti spenti»
_scorciatoie.parla_spenta = lambda: not silenzioso() and _ptt.tasto != 1000 + scorciatoie.TASTI["parla"][0] and _radio.subito(lambda: _radio.avvisa("spenti"))


def _gioco_ora():
    return _proc.get("v") or ("Le Mans Ultimate" if _proc.get("lmu") else "")


_tasti = registro_tasti.Registro(lambda: os.path.join(cartella_dati(), "tasti.log"), gioco=_gioco_ora)
_GIOCHI_EXE = {"f1_25.exe", "ac2-win64-shipping.exe"} | {p.lower() for p in _lmu_mod.PROCESSI}


def _visto_ptt(n):
    if n < 1000:
        _tasti.tasto("volante", n, registro_tasti.nome_volante(n))
    elif n - 1000 not in [vk for vk, _, _ in scorciatoie.TASTI.values()] + [scorciatoie.INTERRUTTORE[0]]:   # quelli li annota già la tastiera
        _tasti.tasto("tastiera", n - 1000, "radio (codice %d)" % (n - 1000))


_ptt.visto = _visto_ptt
_scorciatoie.visto = lambda vk, nome, acceso: _tasti.tasto("tastiera", vk, nome, acceso or _ptt.tasto == 1000 + vk)


def applica_manopola(imp):
    """Una volta sola: la manopola rossa girata cambia schermata, se quei numeri e quelle funzioni sono liberi. True se ha cambiato."""
    if imp.get("manopola") == 1:
        return False
    azioni = dict(imp.get("tasti_azioni") or {})
    for a, n in scorciatoie.MANOPOLA.items():
        if a not in azioni and n not in azioni.values():
            azioni[a] = n
    imp["tasti_azioni"], imp["manopola"] = azioni, 1
    return True


FUNZIONI_OK_DI_PARTENZA = ("apre", "setup", "acc", "giri", "mappa", "base", "carica", "guida1", "blocchi", "gomme", "delta", "carburante", "sessioni", "dettaglio", "confronto", "esito")


def funzioni():
    f = dict(carica_impostazioni().get("funzioni") or {})
    for k in FUNZIONI_OK_DI_PARTENZA:
        f.setdefault(k, {"s": "ok", "n": ""})
    return f


_box = [None]
_cache_box = {}


_proc = {"t": 0, "v": "", "lmu": False}
_ultima_copia_comandi = [0]


def libera_conflitti_tasti():
    """Un tasto del volante dato a Simapex (avanti, indietro, ripeti, voce) che ACC usa già per guidare viene tolto da Simapex: guidare ha la precedenza."""
    cart = comandi.cartella_controlli()
    if not cart or not _ptt.azioni:
        return
    usati = {v["numero"] for v in comandi.voci_da_dati(comandi._leggi(os.path.join(cart, "controls.json"))) if v["numero"]}
    tolti = [a for a, n in list(_ptt.azioni.items()) if n in usati]
    if tolti:
        for a in tolti:
            scrivi_log("tasto volante %s tolto a Simapex: già usato da ACC" % _ptt.azioni.pop(a))
        imp = carica_impostazioni()
        imp["tasti_azioni"] = dict(_ptt.azioni)
        salva_impostazioni(imp)


def gioco_aperto():
    """Nome del gioco aperto sul PC (F1 25 o ACC), anche se non manda ancora dati. Solo Windows."""
    if not sys.platform.startswith("win"):
        return ""
    if time.time() - _proc["t"] < 5:
        return _proc["v"]
    _proc["t"] = time.time()
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=4,
                             creationflags=0x08000000).stdout.lower()
        _proc["v"] = "F1 25" if "f1_25.exe" in out else ("ACC" if "ac2-win64-shipping.exe" in out else "")
        # LMU a parte: non cambia il risultato (tasti 1-9, guardiano) finche' il collegamento non e' verificato
        _proc["lmu"] = any(('"%s"' % p) in out for p in _lmu_mod.PROCESSI)
    except Exception:
        _proc["v"] = ""
        _proc["lmu"] = False
    return _proc["v"]


def lmu_aperto():
    gioco_aperto()
    return _proc["lmu"]


def lmu_dati():
    """Dati LMU solo con il gioco aperto; a gioco chiuso si lascia andare la memoria (niente dati vecchi)."""
    if not lmu_aperto():
        _lmu.chiudi()
        return {"gioco": "Le Mans Ultimate", "aperto": False, "collegato": False}
    d = dict(_lmu.stato())
    d["aperto"] = True
    return d


def _senza_classifica(d):
    """b01: la classifica completa (nomi di tutti i piloti) resta nel programma: non va online con le risposte."""
    if isinstance(d, dict) and "classifica" in d:
        d = {k: v for k, v in d.items() if k != "classifica"}
    return d


def lmu_comune():
    """Dati LMU nel formato di ACC/F1 per Guida, Sessioni, mappa e ingegnere (solo con il gioco aperto)."""
    if not lmu_aperto():
        return {"collegato": False}
    return _lmu_mod.comune(lmu_dati())


def box_corsia():
    if _box[0] is None:
        _box[0] = circuito.Box(os.path.join(cartella_dati(), "piste"))
    return _box[0]


_registratore = [None]


def registratore():
    if _registratore[0] is None:
        _registratore[0] = circuito.Registratore(os.path.join(cartella_dati(), "piste"),
                                                 lambda p, t: threading.Thread(target=_carica_pista_online, args=(p, t), daemon=True).start())
    return _registratore[0]


_vita = {"campionatore": 0.0, "campionatore_errori": 0, "sessione": None, "ciclo_passo": "", "ciclo_da": 0.0, "ciclo_fine": 0.0, "avvio": time.time()}


def _passo(nome, f, *a):
    """k10: un pezzo del lavoro. Se sbaglia lo scrive nel registro (la prima volta e poi ogni 50) e GLI ALTRI vanno avanti."""
    try:
        return f(*a)
    except Exception as e:
        _vita["campionatore_errori"] += 1
        n = _passo_errori.get(nome, 0) + 1
        _passo_errori[nome] = n
        if n in (1, 50, 500):
            scrivi_log("errore in %s (%d volte): %s" % (nome, n, traceback.format_exc().strip().splitlines()[-1][:200]))
    return None


_passo_errori = {}


def _campionatore():
    tick = 0
    while not _fermati.is_set():
        try:
            d = _lettore.stato()
            _vita["campionatore"] = time.time()
            _vita["sessione"] = d.get("tipo_sessione") or d.get("sessione")
            _passo("registro giri", registro_stile().alimenta, d)
            _passo("registratore", registratore().alimenta, d)
            _passo("corsia box", box_corsia().alimenta, d)
            # c01: l'analisi prima delle tracce, cosi' un giro sporco non diventa il «migliore» del delta
            _passo("analisi giri", lambda: misure().alimenta(d, lunghezza_pista(d.get("pista")) if tick % 50 == 0 or d.get("pista") in _lunghezze else None))
            _passo("tracce", tracce_giri().alimenta, d)
            _passo("squadra", lambda: box_squadra().alimenta(d))
            if _avvisi.attivi and tick % 5 == 0:
                _passo("avvisi", lambda: _avvisi.alimenta(d, _giri_di(d), tracce_giri().consiglio, consumo_per_giro(d.get("auto"), d.get("pista"))))
            r = ruota_bloccata(d)
            if r is not None:
                _blocco.update(t=time.time(), ruota=r)
            if tick % 10 == 0:
                _passo("gomme", campiona_gomme, d)
            if tick % 300 == 150:
                _passo("esiti", aggiorna_esiti)
        except Exception as e:
            _passo_errori["lettura"] = _passo_errori.get("lettura", 0) + 1
            if _passo_errori["lettura"] in (1, 50, 500):
                scrivi_log("campionatore: lettura non riuscita (%s)" % e)
        tick += 1
        _fermati.wait(0.1)


def _percorso_setup(rel):
    """Dal nome 'auto/pista/file' al percorso vero, solo se è nell'elenco dei setup trovati."""
    el = elenco_setup()
    for f in el["file"]:
        if "%s/%s/%s" % (f["auto"], f["pista"], f["nome"]) == rel:
            return el["cartella"], f
    return None, None


def scrivi_log(testo):
    try:
        with open(os.path.join(cartella_dati(), "log.txt"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + testo + "\n")
    except Exception:
        pass


def percorso_web(nome):
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS, "simapex", "web")
    else:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
    return os.path.join(base, nome)


def percorso_icona(nome):
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS, "simapex", "icone")
    else:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icone")
    return os.path.join(base, nome)


MANIFEST = {
    "name": "Simapex", "short_name": "Simapex", "description": "Il team intorno al pilota",
    "start_url": "/", "scope": "/", "display": "standalone",
    "background_color": "#0e1116", "theme_color": "#0e1116",
    "icons": [
        {"src": "/icona-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/icona-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    ],
}
SW_MINIMO = "self.addEventListener('install',e=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));self.addEventListener('fetch',()=>{});"


def apri_finestra(url):
    """Apre Simapex come finestra di programma (senza schede del browser), con la sua icona.
    Se non trova Edge o Chrome, usa il browser normale."""
    if sys.platform.startswith("win"):
        pf = os.environ.get("ProgramFiles", "C:\\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
        loc = os.environ.get("LOCALAPPDATA", "")
        candidati = [
            os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(loc, "Google", "Chrome", "Application", "chrome.exe"),
        ]
        for c in candidati:
            if c and os.path.isfile(c):
                try:
                    # profilo tutto suo: così le opzioni (microfono incluso) valgono anche se Edge è già aperto
                    prof = os.path.join(loc or os.path.expanduser("~"), "Simapex", "browser")
                    os.makedirs(prof, exist_ok=True)
                    subprocess.Popen([c, "--app=" + url, "--window-size=1100,900", "--use-fake-ui-for-media-stream",
                                      # dietro al gioco la finestra deve restare pronta e poter fare i suoni
                                      "--disable-background-timer-throttling", "--autoplay-policy=no-user-gesture-required",
                                      "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check"])
                    return
                except Exception:
                    scrivi_log(traceback.format_exc())
    webbrowser.open(url)



_VOCE_PS = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$it = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'it*' }
$m = $it | Where-Object { $_.VoiceInfo.Gender -eq 'Male' } | Select-Object -First 1
if (-not $m) { $m = $it | Select-Object -First 1 }
if ($m) { $s.SelectVoice($m.VoiceInfo.Name) }
$s.Rate = 1
$s.SetOutputToWaveFile($env:SIMAPEX_WAV)
$s.Speak($env:SIMAPEX_TXT)
$s.Dispose()
"""


_VOCE_SERVIZIO_PS = _VOCE_PS.split("$s.SetOutputToWaveFile")[0] + r"""
[Console]::Out.WriteLine('pronto')
while ($null -ne ($riga = [Console]::In.ReadLine())) {
  try {
    $p = $riga.Split('|')
    $s.SetOutputToWaveFile([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p[0])))
    $s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p[1])))
    $s.SetOutputToNull()
    [Console]::Out.WriteLine('ok')
  } catch { [Console]::Out.WriteLine('no') }
}
"""
_voce_proc = [None]
_voce_lock = threading.Lock()


def _voce_servizio(percorso=None, testo=None):
    """Voce di Windows tenuta pronta (la prima volta si avvia): da mezzo secondo a pochi centesimi per frase.
    Senza argomenti la avvia soltanto. True se il file audio è stato scritto."""
    import base64
    import queue
    if sys.platform != "win32":
        return False
    b64 = lambda t: base64.b64encode(t.encode("utf-8")).decode("ascii")
    with _voce_lock:
        p, righe = _voce_proc[0] or (None, None)
        try:
            if p is None or p.poll() is not None:
                p = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", _VOCE_SERVIZIO_PS],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=0x08000000 | 0x00004000)
                righe = queue.Queue()

                def leggi(f=p.stdout, q=righe):
                    for riga in iter(f.readline, b""):
                        q.put(riga.strip())
                threading.Thread(target=leggi, daemon=True).start()
                _voce_proc[0] = (p, righe)
                if righe.get(timeout=15) != b"pronto":
                    raise OSError("voce non pronta")
            if percorso is None:
                return True
            p.stdin.write(("%s|%s\n" % (b64(percorso), b64(testo))).encode("ascii"))
            p.stdin.flush()
            return righe.get(timeout=8) == b"ok"
        except Exception:
            if p:
                p.kill()
            _voce_proc[0] = None
            return False


def motore_voce():
    """k09: «orus» (predefinita se c'è la chiave Gemini) oppure «windows»."""
    m = carica_impostazioni().get("voce_motore")
    return m if m in voce_orus.MOTORI else "orus"


def imposta_motore_voce(m):
    """k09b: salva la voce scelta (Impostazioni) e la usa dalla frase successiva. Ritorna True se valida."""
    if m not in voce_orus.MOTORI:
        return False
    imp = carica_impostazioni()
    imp["voce_motore"] = m
    salva_impostazioni(imp)
    scrivi_log("voce dell'ingegnere: " + m)
    return True


_orus = voce_orus.Orus(cartella_dati(), chiave=lambda: carica_impostazioni().get("gemini_key") or "", motore=lambda: motore_voce(),
                       log=lambda m: scrivi_log(m))


def sintetizza_voce(testo):
    """Voce per la radio: Orus (archivio o internet, con tempo massimo) oppure Windows; mai più tardi di Windows. None se non riesce."""
    return _orus.voce(testo, _sintetizza_windows)


def _sintetizza_windows(testo):
    """Voce di Windows (SAPI) salvata in un file audio: il browser può poi amplificarla oltre il 100%. None se non riesce."""
    import hashlib
    import tempfile
    testo = (testo or "").strip()[:400]
    if not testo or sys.platform != "win32":
        return None
    cart = os.path.join(tempfile.gettempdir(), "simapex_voce")
    os.makedirs(cart, exist_ok=True)
    wav = os.path.join(cart, hashlib.sha1(testo.encode("utf-8")).hexdigest()[:20] + ".wav")
    if not os.path.exists(wav):
        env = dict(os.environ, SIMAPEX_WAV=wav + ".tmp", SIMAPEX_TXT=testo)
        try:
            if not _voce_servizio(wav + ".tmp", testo):
                subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _VOCE_PS], env=env, timeout=20,
                               creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os.replace(wav + ".tmp", wav)
        except Exception:
            return None
    try:
        with open(wav, "rb") as f:
            return f.read()
    except OSError:
        return None


# ---- Radio con l'ingegnere AI ----
_radio_ai_attesa = {}     # id -> dati della risposta, finché la finestra non dice di averla fatta sentire
_radio_ai_lock = threading.Lock()


def chiave_radio():
    """La radio usa Gemini (gratis) se la chiave c'è, qualunque sia il motore scelto per i setup."""
    return carica_impostazioni().get("gemini_key")


def _file_radio(nome):
    return os.path.join(cartella_dati(), nome)


def radio_scalda():
    """Alla pressione del tasto: collegamento e voce pronti mentre il pilota parla."""
    def f():
        k = chiave_radio()
        if k:
            radio_ai.scalda(k)
            _voce_servizio()
    threading.Thread(target=f, daemon=True).start()


def tutor_dati():
    """q28: livello di parlato, giudizi sulle frasi e domande non capite (dati privati, file tutor.json)."""
    return tutor.Tutor(_file_radio("tutor.json"))


def memoria_dati():
    """q29: cosa Otto ha detto nelle sessioni passate (problemi dell'auto, preferenze). Solo sul PC."""
    return memoria_ing.MemoriaIng(_file_radio("memoria_ing.json"))


# ---------------------------------------------------------------- q29b: giro guidato, checklist, riassunto, obiettivo di tempo
_curve_cache = {}


def _curve_di(pista):
    if pista not in _curve_cache:
        t = circuito.carica_tracciato(pista, os.path.join(cartella_dati(), "piste")) if pista else None
        _curve_cache[pista] = (t or {}).get("curve") or curve_ufficiali.Curve()
        if len(_curve_cache) > 80:
            _curve_cache.pop(next(iter(_curve_cache)))
    return _curve_cache[pista]


def _community():
    try:
        return livelli.carica(cartella_dati())
    except Exception:
        return None


def _riassunto_sessione(sess, giri):
    """Fine sessione: bene / da lavorare + obiettivo di tempo (aggiornato qui, una volta) + fascia della community."""
    u = sess[-1]
    auto, pista = u.get("auto"), u.get("pista")
    com = _community() if str(pista).startswith("lmu_") else None
    ob = obiettivo_tempo.stato(cartella_dati(), giri, auto, pista, com, u.get("classe") or "", u.get("nome_pista") or "", scrivi=True)
    fr = obiettivo_tempo.frase_sessione(ob)
    comm = None
    if com:
        try:
            validi = [g for g in sess if g.get("tempo_ms") and g.get("valido", True)]
            vecchi = [g["tempo_ms"] for g in giri if g.get("auto") == auto and g.get("pista") == pista and g.get("valido", True) and g.get("tempo_ms")
                      and g not in sess and (g.get("ts") or 0) < (sess[0].get("ts") or 0)]
            if validi and vecchi:
                ora_, prima_ = (livelli.calcola(com, pista, u.get("classe"), auto, min(g["tempo_ms"] for g in validi)),
                                livelli.calcola(com, pista, u.get("classe"), auto, min(vecchi)))
                if ora_ and prima_ and ora_["sigla"] != prima_["sigla"] and ora_["pct"] < prima_["pct"]:
                    comm = {"meglio": True, "testo": "Sei salito di fascia nella community: da %s a %s." % (prima_["sigla"], ora_["sigla"])}
        except Exception:
            comm = None
    r = prepost.riassunto(sess, giri, _curve_di(pista), fr, comm)
    if r:
        try:
            r["prossima"] = prossima_volta_dati(u, r.get("lavora"))      # q30: cosa cambiare la prossima volta (setup e guida)
        except Exception:
            pass
        try:
            r["debrief"] = _debriefing_sessione(sess, giri, pista, u)      # s03: i 3 punti, dai giri veri
        except Exception:
            scrivi_log("debriefing: " + traceback.format_exc().splitlines()[-1])
    return r


def _debriefing_sessione(sess, giri, pista, u):
    """s03: bene / errore / obiettivo + segnalazioni del pilota. La sessione si segna fatta e l'obiettivo va al prossimo foglio. Una volta, a fine sessione."""
    inizio = (sess[0].get("ts") or 0) - int((sess[0].get("tempo_ms") or 0) / 1000.0) - 300
    fine = sess[-1].get("ts") or time.time()
    validi = {g["tempo_ms"] for g in sess if g.get("tempo_ms") and g.get("valido", True)}
    try:
        buoni = debriefing.tracce_sessione(_tracce_di(u.get("auto"), pista), validi, inizio, fine)
    except Exception:
        buoni = []
    try:
        seg = memoria_dati().della_sessione(u, inizio, fine + 600)
    except Exception:
        seg = []
    try:
        foc = _focus_della_sessione(sess, u.get("gioco"))
    except Exception:
        foc = None
    d = debriefing.costruisci(sess, giri, _curve_di(pista), buoni, seg, focus=foc)
    if d:
        try:
            d["setup"] = _setup_dopo_sessione(u, seg)      # t02: 1-2 modifiche col perché + file nuovo + storico
            if d["setup"] and d["setup"].get("modifiche"):
                d["voce"] = debriefing.voce(d)
        except Exception:
            scrivi_log("setup dopo sessione: " + traceback.format_exc().splitlines()[-1])
        debriefing.segna_fatta(cartella_dati(), d, fine)
        debriefing.salva_obiettivo(cartella_dati(), d)
    return d


def _setup_dopo_sessione(u, seg):
    """t02: l'ingegnere di setup dopo la sessione. `u` = ultimo giro della sessione, `seg` = segnalazioni del pilota."""
    sq = box_squadra()
    live = sq.live if sq.live.get("auto") == u.get("auto") else {}
    info = {"gioco": giochi.normalizza(u.get("gioco")) or giochi.normalizza(live.get("gioco")), "auto": u.get("auto"), "pista": u.get("pista"),
            "nome_auto": u.get("nome_auto") or live.get("nome_auto"), "nome_pista": u.get("nome_pista") or live.get("nome_pista"),
            "classe": u.get("classe") or live.get("classe"), "sessione": live.get("sessione")}
    return sq.dopo_sessione(info, seg)


def _focus_della_sessione(sess, gioco):
    """t01: il focus che il coach aveva dato e il punteggio preso in questa sessione (se il focus ha un punteggio). Poi si aggiorna la scuola."""
    f = focus_coach(gioco or "")
    r = None
    if f and f.get("k") in punteggi.NOMI:
        v = punteggi.punteggio_sessione(sess).get(f["k"])
        if v is not None:
            r = "%s %d su 100 in questa sessione." % (punteggi.NOMI[f["k"]], v)
        else:
            r = "%s: i giri non bastavano per misurarlo (%s)." % (punteggi.NOMI[f["k"]], punteggi.SERVE[f["k"]])
    elif f:
        r = "oggi era: " + f["testo"][0].lower() + f["testo"][1:]
    _focus_cache["f"] = None          # a fine sessione i punteggi e il gradino si ricalcolano
    out = dict(f, esito=r) if f else None
    try:
        scuola_dati(gioco or "")
    except Exception:
        pass
    return out


def debriefing_dati():
    """s03: l'ultimo debriefing (3 punti + segnalazioni), calcolato a fine sessione e gia' salvato. Qui solo si legge."""
    try:
        r = misure().riass or {}
        d = r.get("debrief")
        return {"ok": bool(d), "debrief": d, "fatte_oggi": len(debriefing.fatte_il(cartella_dati(), time.strftime("%Y-%m-%d")))}
    except Exception:
        return {"ok": False, "debrief": None}


def giro_guidato_dati(pista, auto=None, nome_pista="", gioco=""):
    """Il giro guidato di una pista: dal disegno della pista, dai giri di Otto e (se ci sono) dai riferimenti pubblici salvati.
    Una volta per pista, ai box e con la rete, chiede i riferimenti in disparte (mai in pista)."""
    cart = cartella_dati()
    t = circuito.carica_tracciato(pista, os.path.join(cart, "piste"))
    giri = [g for g in misure().giri if g.get("pista") == pista and (not auto or g.get("auto") == auto)]
    if not giri and auto:
        giri = [g for g in misure().giri if g.get("pista") == pista]
    migliore = None
    try:
        a = auto or (giri[-1].get("auto") if giri else None)
        migliore = tracce_giri().carica(a, pista).get("migliore") if a else None
    except Exception:
        migliore = None
    passi = prepost.passi_pista(t, giri, migliore)
    if not passi:
        return {"ok": False, "motivo": "Non ho ancora il disegno di questa pista: fai un giro intero e lo registro da solo."}
    extra = prepost.riferimenti_salvati(cart, pista)
    nome = nome_pista or next((g.get("nome_pista") for g in reversed(giri) if g.get("nome_pista")), "") or pista
    d = prepost.costruisci_giro(passi, extra, nome)
    d.update(ok=True, pista=pista, in_arrivo=False)
    key = chiave_radio()
    if key and not extra and not prepost.riferimenti_tentati(cart, pista) and not in_pista_ora() and pista not in _rif_lavoro:
        _rif_lavoro.add(pista)
        d["in_arrivo"] = True

        def lavora():
            try:
                r = prepost.chiedi_riferimenti(key, nome, passi, gioco)
            except Exception as e:
                r = None
                scrivi_log("giro guidato: riferimenti non arrivati (%s)" % str(e)[:80])
            try:
                prepost.salva_riferimenti(cart, pista, r)
            finally:
                _rif_lavoro.discard(pista)
        threading.Thread(target=lavora, daemon=True).start()
    return d


_rif_lavoro = set()


def _gomme_e_setup(st):
    info = box_squadra()._info(st) if st.get("collegato") else {}
    return prepost.gomme_testo(st), (box_squadra().setup_testo(info) if info.get("auto") else None)


_voci_pp = {"t": 0.0, "v": []}


def _benzina_gara_mia(v):
    """Benzina per una gara del Calendario dai giri di Otto su quella pista (l'auto che ha usato di piu'). None senza giri veri."""
    from . import benzina_gara
    pista_testo = str(v.get("titolo") or "").split(" · ")[-1]
    mie = [g for g in misure().giri if g.get("pista") and benzina_gara.stessa_pista(pista_testo, g["pista"])]
    if not mie:
        return None
    per = {}
    for g in mie:
        per.setdefault(g.get("auto"), []).append(g)
    auto = max(per, key=lambda a: (len(per[a]), max(x.get("ts") or 0 for x in per[a])))
    nome = next((x.get("nome_auto") for x in reversed(per[auto]) if x.get("nome_auto")), "")
    r = benzina_gara.per_gara_calendario(per[auto], pista_testo, [nome] if nome else None, v.get("sessioni")) if nome else None
    return prepost.benzina_breve(nome, r) if r else None


def checklist_ora(st, livello="normale", ora=None, forza=False):
    """La checklist da mostrare adesso, o None: gara del Calendario tra 0 e 7 minuti, oppure Le Mans Ultimate al via di una gara."""
    ora = ora or time.time()
    gomme, setup = _gomme_e_setup(st)
    if ora - _voci_pp["t"] > 30:
        try:
            _voci_pp.update(t=ora, v=voci_calendario(None))
        except Exception:
            _voci_pp.update(t=ora, v=[])
    v = prepost.gara_vicina(_voci_pp["v"], ora, prima=7 * 24 * 60 if forza else 7)      # a richiesta: la prossima gara della settimana
    if v:
        s = (v.get("setup") or {})
        c = prepost.checklist(v.get("titolo") or "gara", prepost.durata_gara_min(v), prepost.benzina_breve((v.get("benzina") or {}).get("nome_auto"), v.get("benzina")) or _benzina_gara_mia(v), gomme,
                              setup or (("Setup consigliato: %s." % s["carica"]) if s.get("carica") else None), prepost.regole_gara(v), livello)
        c.update(id="cal-%s-%s" % (v.get("id"), v.get("quando")), quando=v.get("quando"))
        return c
    if (st.get("collegato") and st.get("gioco") == "Le Mans Ultimate" and st.get("sessione") == 2 and (st.get("velocita") or 0) < 5
            and (st.get("in_box") or not st.get("giri_completati"))):
        b = box_squadra().benzina_msg
        minuti = (st.get("tempo_rimasto_s") or 0) / 60.0 or None
        c = prepost.checklist("%s, gara" % (st.get("nome_pista") or "pista"), minuti, (b or {}).get("testo"), gomme, setup, [], livello)
        c.update(id="lmu-%s-%s-%d" % (st.get("pista"), st.get("auto"), int(ora // 7200)), quando="")
        return c
    return None


def giro_offerto(st):
    """Pista nuova per Otto, fermo ai box, con il disegno della pista pronto: si offre il giro guidato (mai da solo)."""
    if not (st.get("collegato") and st.get("pista") and st.get("auto") and (st.get("in_box") or (st.get("velocita") or 0) < 5)):
        return None
    if not prepost.pista_nuova(misure().giri, st.get("auto"), st.get("pista")) or not _curve_di(st.get("pista")):
        return None
    return {"pista": st["pista"], "auto": st["auto"], "nome_pista": st.get("nome_pista") or st["pista"], "gioco": st.get("gioco") or ""}


_pp_cache = {"t": 0.0, "v": None, "k": None}


def prepost_stato(st):
    """Per /api/stato: checklist adesso, riassunto, giro offerto, livello del parlare. Calcolato al massimo ogni 4 secondi."""
    ora = time.time()
    k = (st.get("collegato"), st.get("pista"), st.get("sessione"), bool(st.get("in_box")))
    if _pp_cache["v"] is not None and _pp_cache["k"] == k and ora - _pp_cache["t"] < 4:
        return _pp_cache["v"]
    try:
        liv = tutor_dati().livello()
    except Exception:
        liv = "normale"
    v = {"livello": liv, "checklist": None, "riassunto": None, "giro": None}
    for nome, f in (("checklist", lambda: checklist_ora(st, liv, ora)), ("giro", lambda: giro_offerto(st))):
        try:
            v[nome] = f()
        except Exception:
            scrivi_log("prepost %s: %s" % (nome, traceback.format_exc().splitlines()[-1]))
    try:
        r = misure().riass
        if r and ora - r.get("ts", 0) < 6 * 3600:
            v["riassunto"] = prepost.riassunto_pronto(r, liv)
    except Exception:
        pass
    _pp_cache.update(t=ora, v=v, k=k)
    return v


def obiettivi_tempo_dati():
    return obiettivo_tempo.lista(cartella_dati(), list(misure().giri), _community(), scrivi=False)


def piano_per_telefono():
    """u01: il piano e il foglio pronto dei prossimi 5 allenamenti, per il telefono fuori casa (copia nei dati privati)."""
    try:
        p = piano_dati("")
        fogli = {}
        for x in [s for s in p.get("sessioni", []) if s["stato"] != "fatto"][:5]:
            f = foglio_dati(x["minuti"], p.get("gioco", ""), x["data"])
            fogli[x["data"]] = {k: v for k, v in f.items() if k != "live"}
        p["fogli"] = fogli
        return p
    except Exception:
        return None


def appunti_per_telefono():
    """g03: «I tuoi appunti» e «Appunti per ...» per il telefono fuori casa (dentro pc/prepost.json: dati privati, il testo di Otto resta li').
    Mai in pista: con il gioco in pista si tiene quello che c'era."""
    try:
        if in_pista_ora():
            return _appunti_tel_cache.get("v")
        giri = giri_completi()
        v = appunti_uso.riepilogo_telefono(appunti_dati().elenco(), giri, _marche_di, _appunti_strumenti(), _curve_pista, _nome_pista_di(giri), sessioni_gioco.PAUSA_GIOCO_S)
        v and v.pop("aggiornato", None)
        _appunti_tel_cache["v"] = v
        return v
    except Exception:
        scrivi_log("appunti per il telefono: " + traceback.format_exc().splitlines()[-1])
        return None


_appunti_tel_cache = {"v": None}


def prepost_telefono():
    """Per il telefono (pagina «Prima e dopo»): obiettivi, ultimo riassunto e il giro guidato delle ultime piste (copia nei dati privati)."""
    piste, viste = [], set()
    for g in reversed(misure().giri):
        k = (g.get("pista"), g.get("auto"))
        if g.get("pista") and k not in viste and len({x[0] for x in viste}) < 6 and g["pista"] not in {x[0] for x in viste}:
            viste.add(k)
            piste.append(g)
    giri_g = []
    for g in piste:
        try:
            x = giro_guidato_dati(g["pista"], g.get("auto"), g.get("nome_pista") or "", g.get("gioco") or "")
            if x.get("ok"):
                giri_g.append({"pista": g["pista"], "nome_pista": x["nome_pista"], "minuti": x["minuti"], "intro": x["intro"], "avviso": x["avviso"],
                               "passi": [{"n": p["n"], "testo": p["testo"]} for p in x["passi"]]})
        except Exception:
            pass
    try:
        liv = tutor_dati().livello()
    except Exception:
        liv = "normale"
    r = misure().riass
    return {"aggiornato": int(time.time()), "obiettivi": [{k: o[k] for k in ("nome_auto", "nome_pista", "gioco", "testo", "target_ms", "best_ms", "manca_ms", "progressi", "raggiunti")}
                                                          for o in obiettivi_tempo_dati()],
            "riassunto": prepost.riassunto_pronto(r, liv) if r else None, "giri_guidati": giri_g,
            "foglio": {str(m): {k: v for k, v in foglio_dati(m).items() if k != "live"} for m in foglio.TEMPI_SCELTA},
            "scuola": scuola_dati(), "piano": piano_per_telefono(), "appunti": appunti_per_telefono()}      # s01: foglio di lavoro 30/60/90 min anche fuori casa


# ---------------------------------------------------------------- q30: guida nei menu e nelle gare online
_lettore_schermo = guida_menu.LettoreSchermo()


def _setup_per_gara(v):
    """Il setup da caricare per una gara di LMU (file veri in sola lettura, come q26): (nome o None, spiegazione)."""
    from . import setup_prima_box
    camp, pista = guida_menu.campionato_e_pista(v)
    autos = guida_menu._nomi_auto(v)
    try:
        trovati = setup_prima_box.elenco(box_squadra().d.get("cartella_lmu"), "", "", autos[0] if autos else "", pista)
    except Exception:
        trovati = []
    return setup_prima_box.da_caricare(trovati)


def guida_gioco(gioco=""):
    st = _lettore.stato()
    return gioco or (st.get("gioco") if st.get("collegato") else "") or gioco_aperto() or guida_menu.LMU


def guida_prima_dati(gioco=""):
    """«Prima di collegarti»: dove cliccare per entrare nella gara online, dal Calendario e da q26. Nessuna rete, nessuna IA."""
    g = guida_gioco(gioco)
    if g not in (guida_menu.LMU, "ACC"):
        t = "Per questo gioco non conosco i menu delle gare online. Se ti perdi tocca «Cosa devo fare?» e guardo lo schermo."
        return {"ok": True, "testo": t, "righe": [t], "gara": False, "gioco": g}
    v = guida_menu.prossima_gara(voci_calendario(g), None, g)
    nome, spiega = (None, "")
    if v and g == guida_menu.LMU:
        try:
            nome, spiega = _setup_per_gara(v)
        except Exception:
            scrivi_log("guida prima: %s" % traceback.format_exc().splitlines()[-1])
    r = guida_menu.prima_di_collegarti(v, nome, spiega, g)
    r["gioco"] = g
    return r


def guida_faq_dati(domanda, telefono=False):
    t = guida_menu.risposta_simapex(domanda, telefono)
    return {"ok": bool(t), "testo": t or ""}


def guida_schermo_dati(gioco=""):
    """«Cosa devo fare?»: UNA fotografia dello schermo, solo a richiesta e mai in guida; Gemini dice dove cliccare. Non clicca niente."""
    b = stato_breve()
    g = guida_gioco(gioco)
    v = None
    try:
        v = guida_menu.prossima_gara(voci_calendario(g), None, g) if g in (guida_menu.LMU, "ACC") else None
        if v and (guida_menu._minuti_da(v.get("quando"), time.time()) or 1e9) > 180:
            v = None
    except Exception:
        v = None
    r = _lettore_schermo.leggi(chiave_radio(), guida_menu.contesto_schermo(g, v), bool(b.get("in_pista")))
    m = r.get("misura") or {}
    scrivi_log("guida schermo: ok=%s motivo=%s ms=%s cpu=%s kb=%s gemini_ms=%s" % (r.get("ok"), r.get("motivo", "-"), m.get("ms"), m.get("cpu_ms"), m.get("kb"), m.get("gemini_ms")))
    return r


def prossima_volta_dati(u, lavora):
    """Dopo la gara: cosa cambiare la prossima volta. Guida = la prima cosa da lavorare; setup = SOLO se Otto ha detto un problema dell'auto
    in questa uscita (ultime 3 ore) e solo per Le Mans Ultimate (la voce vera del setup di Simapex)."""
    setup = ""
    try:
        info = {"gioco": u.get("gioco") or "", "auto": u.get("auto"), "pista": u.get("pista")}
        if (u.get("gioco") or guida_menu.LMU) == guida_menu.LMU:
            for k in memoria_dati().recenti(info, 3 * 3600):
                b = regolazioni_lmu.box_per_sintomo(k)
                if b:
                    setup = "Setup: per %s, ai box prova «%s»." % (memoria_ing.SINTOMI[k], b.replace(",", " ›", 1))
                    break
    except Exception:
        setup = ""
    return guida_menu.prossima_volta((lavora or [""])[0], setup)


def tutor_momento(m=None):
    """Momento in cui e' successo qualcosa: box o pista, giro, tipo di sessione, gioco e pista (dal gioco, non dalla finestra)."""
    st = _lettore.stato()
    m = dict(m) if isinstance(m, dict) else {}
    if st.get("collegato"):
        m.setdefault("dove", "box" if st.get("in_box") or (st.get("velocita") or 0) <= 20 else "pista")
        m.setdefault("giro", st.get("giri_completati"))
        m.setdefault("sessione", ("prove libere", "qualifica", "gara", "giro lanciato")[st["sessione"]] if st.get("sessione") in (0, 1, 2, 3) else "")
        m.setdefault("gioco", st.get("gioco") or "")
        m.setdefault("pista", st.get("nome_pista") or st.get("pista") or "")
    return m


def tutor_setup_guida(c):
    """«Cosa posso cambiare?» in pista (Le Mans Ultimate): regolazioni da dentro l'auto. Ritorna {ok, testo} o {ok: False}."""
    st = dict(_lettore.stato())
    fase = c.get("fase") if c.get("fase") in regolazioni_lmu.FASI else None
    risp = regolazioni_lmu.consiglia(c.get("testo"), st, c.get("problema"), fase) if c.get("problema") in (None,) + regolazioni_lmu.PROBLEMI else None
    if not risp:
        return {"ok": False}
    try:      # la sensazione resta in nota per il setup dei box, come quando risponde l'IA
        if risp["sensazioni"]:
            box_squadra().sensazione(st, risp["sensazioni"])
            memoria_dati().problema(st, risp["sensazioni"], c.get("testo") if c.get("testo") not in regolazioni_lmu.PROBLEMI else "")
    except Exception:
        scrivi_log("tutor: sensazione non salvata: " + traceback.format_exc().splitlines()[-1])
    return {"ok": True, "testo": risp["testo"], "problema": risp["problema"], "fase": risp["fase"], "chiede_fase": risp.get("chiede_fase", False)}


def _giri_di(st):
    return [g for g in misure().giri if g.get("auto") == st.get("auto") and g.get("pista") == st.get("pista")][-30:]


def _contesto_radio():
    """Le righe di fatti per l'ingegnere. k03: ogni pezzo sta per conto suo: se un dato manca o è strano salta SOLO quel pezzo (e resta nel log), mai l'intera risposta."""
    st = dict(_lettore.stato())
    cart = cartella_dati()
    gioco = st.get("gioco") or "ACC"
    fatti, setup, nome = [], [], ""

    def pezzo(chi, f):
        try:
            return f()
        except Exception:
            scrivi_log("radio AI: contesto, manca %s: %s" % (chi, traceback.format_exc().splitlines()[-1]))
            return None

    nome = pezzo("setup", lambda: corso.nome_setup(cart, gioco)) or ""
    if st.get("collegato"):
        st["consumo_giro"] = pezzo("consumo", lambda: consumo_per_giro(st.get("auto"), st.get("pista")))
        st["delta_ms"] = pezzo("delta", lambda: tracce_giri().delta_live(st))
        setup = pezzo("setup squadra", lambda: box_squadra().per_radio(st)) or []
    fatti = pezzo("scheda", lambda: box_radio.scheda(st, _giri_di(st), tracce_giri().consiglio if st.get("collegato") else None, tracce.N // tracce.PER)) or []
    errori = pezzo("errori ripetuti", lambda: analisi.riassunto(misure().sessione or _giri_di(st)[-8:]))
    if errori:
        fatti.append("FRENATE E CURVE (errori che si ripetono, misurati): " + " | ".join(errori))

    def curve():
        tr_ = circuito.carica_tracciato(st.get("pista"), os.path.join(cartella_dati(), "piste")) if st.get("pista") else None
        if tr_ and tr_.get("curve") and tr_.get("lunghezza_m"):      # q14: le curve numerate come sulla mappa, così «curva 5» detto dal pilota ha un posto sulla pista
            uf = curve_ufficiali.e_ufficiale(tr_["curve"])
            return [("CURVE (numeri UFFICIALI del circuito; sono solo quelle lente, le altre non hanno punto): " if uf else
                     "CURVE (numeri NON ufficiali: i punti più lenti dalla partenza, come sulla mappa di Simapex): ") + ", ".join(
                "%s a %d m" % (curve_ufficiali.num(tr_["curve"], j + 1), round(f * tr_["lunghezza_m"] / 10.0) * 10) for j, f in enumerate(tr_["curve"]))]
        return []
    fatti += pezzo("curve", curve) or []
    riga = pezzo("allenamento", lambda: allenamento.per_radio(cart, gioco))
    if riga:
        fatti.append(riga)

    def dalla_memoria():      # q29: cosa Otto ha detto altre volte su questa auto e pista, cosa e' gia' stato provato, cosa preferisce, modi di dire imparati
        r = list(memoria_dati().per_radio(st, box_squadra().passi_di(st), tutor_dati().livello()))
        modi = tutor_dati().stato()["modi"][-8:]
        if modi:
            r.append("MODI DI DIRE IMPARATI (frasi che prima non capivi): " + "; ".join("«%s» = %s" % (m["n"], m["i"].replace("_", " ")) for m in modi))
        return r
    fatti += pezzo("memoria", dalla_memoria) or []
    fatti.append("LIVELLO RADIO scelto da Otto: " + {"meno": "PARLA MENO (una frase sola, solo l'essenziale)", "piu": "PARLA DI PIU (puoi spiegare il perche in una frase)"}.get(pezzo("livello", lambda: tutor_dati().livello()), "normale"))
    titolo = radio_ai.titolo_memoria(nome, st.get("nome_pista") or st.get("pista"), st.get("nome_auto") or st.get("auto"))
    turni = pezzo("frasi di prima", lambda: radio_ai.Memoria(_file_radio("radio_memoria.json")).turni(titolo)) or []
    testo, in_pista = radio_ai.contesto(st if st.get("collegato") else {"gioco": gioco}, fatti, setup, turni)      # r03: le «regole imparate» non entrano più nelle istruzioni, restano nel registro per Claude
    return testo, in_pista, titolo, st


def radio_azioni(st, v, in_pista):
    """Quello che l'ingegnere ha capito di dover fare: annotare, preparare il setup, avvisare."""
    try:
        if v.get("avvisa"):
            _avvisi.chiedi(v["avvisa"])
        if not st.get("collegato"):
            return
        sq = box_squadra()
        if v.get("azione") == "annulla_setup":
            sq.annulla()
            return
        annotato = sq.sensazione(st, v.get("sensazione") or [])
        if annotato:
            memoria_dati().problema(st, v.get("sensazione") or [], v.get("capito") or "")
        if not in_pista and (v.get("azione") == "prepara_setup" or annotato and v.get("tipo") != "domanda"):
            sq.prepara_ora(st)
    except Exception:
        scrivi_log("radio AI: azione non riuscita: " + traceback.format_exc())


_ultima_risposta = {}      # per non ripetere la stessa frase due volte di fila
CAMPI_CONTESTO = (("gioco", "gioco"), ("auto", "auto"), ("pista", "pista"), ("sessione", "sessione"), ("giro", "giri_completati"),
                  ("giri_totali", "giri_totali"), ("velocita", "velocita"), ("in_box", "in_box"), ("posizione", "posizione"),
                  ("carburante", "carburante"), ("consumo_giro", "consumo_giro"), ("giri_benzina_gioco", "giri_carburante_gioco"),
                  ("temp_gomme", "temp_gomme"), ("pressioni", "pressioni"), ("usura_gomme", "usura_gomme"), ("mescola", "mescola"),
                  ("danni", "danni"), ("danni_f1", "danni_f1"), ("delta_ms", "delta_ms"), ("ultimo_giro_ms", "ultimo_giro_ms"))


def _foto(st):
    """La situazione nel momento dello scambio: solo numeri già in memoria."""
    if not st.get("collegato"):
        return {"gioco": st.get("gioco"), "collegato": False}
    return {n: st[k] for n, k in CAMPI_CONTESTO if st.get(k) is not None}


def _registra_radio(voce):
    conversazioni.aggiungi(_file_radio("radio_ai.jsonl"), voce)
    try:
        verifica_prove.RACCOLTA.radio(voce)      # y01: stessi dati, per il controllo delle prove
    except Exception:
        pass


def radio_detto(testo):
    """Quello che l'ingegnere dice da solo: serve a vedere se parla nel momento sbagliato o si ripete."""
    testo = str(testo or "").strip()[:400]
    if testo:
        _ultima_detta[0] = testo
        _registra_radio({"id": int(time.time() * 1000), "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "tipo": "detto",
                         "radio": testo, "contesto": _foto(_lettore.stato())})


# ---- y01: le 10 prove si controllano da sole (solo dati gia' raccolti, mai in pista, mai IA) ----
_prove_lock = threading.Lock()


def _campiona_prove(d):
    try:
        chiuso = verifica_prove.RACCOLTA.campiona(d, run=_percorso.run, cpu=time.process_time())
        if chiuso:
            _chiudi_prove(chiuso)
    except Exception:
        pass


def _chiudi_prove(rec):
    threading.Thread(target=_verifica_prove_lavoro, args=(rec,), daemon=True).start()


def _verifica_prove_lavoro(rec):
    """Fine sessione: aspetta che non si guidi, poi un calcolo da pochi millisecondi e un file locale (l'invio lo fa il ciclo del telefono)."""
    try:
        while in_pista_ora():
            time.sleep(5)
        with _prove_lock:
            cart = cartella_dati()
            riconosc = {"pronto": True, "no_it": False}.get(_riconoscitore.stato)
            rec["win_it"] = riconosc if riconosc is not None else rec.get("win_it")
            try:
                rec["f1_pacchetti"] = sum(int(v[0]) for v in (getattr(_lettore.f1, "diag_pacchetti", None) or {}).values()) if rec["gioco"] == "F1 25" else None
            except Exception:
                rec["f1_pacchetti"] = None
            giri = [g for g in registro_stile().giri if rec["inizio"] - 5 <= (g.get("ts") or 0) <= rec["fine"] + 60 and g.get("auto") and g.get("tempo_ms")]
            stato = verifica_prove.carica_stato(cart)
            risposte = _leggi_json(os.path.join(cart, "verifica_risposte.json"))
            f = verifica_prove.verifica_sessione(rec, giri, VERSIONE, stato, risposte)
            if f:
                verifica_prove.scrivi_locale(cart, f)
                verifica_prove.salva_stato(cart, stato)
                scrivi_log("prove: controllo %s fatto in %s ms (%d prove superate)" % (f["sessione"], f.get("calcolo_ms"), sum(1 for x in f["prove"] if x["esito"] == "superata")))
    except Exception:
        scrivi_log("prove: controllo non riuscito: " + traceback.format_exc().splitlines()[-1])


def _leggi_json(p):
    try:
        with open(p, "r", encoding="utf-8") as h:
            return json.load(h)
    except (OSError, ValueError):
        return None


def _invio_verifica(imp):
    """y01: manda al deposito dati i controlli fatti (pc/prove/verifica/<sessione>.json) e legge le risposte di Otto. Mai in pista."""
    try:
        repo, tok, cart = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], cartella_dati()
        for nome, testo in verifica_prove.da_inviare(cart):
            invio.carica_se_diverso(repo, tok, verifica_prove.CARTELLA_ONLINE + "/" + nome, testo, "prove: controllo " + nome[:-5])
            verifica_prove.segna_inviato(cart, nome)
        testo = invio.leggi_file(repo, tok, verifica_prove.FILE_RISPOSTE)
        if testo:
            with open(os.path.join(cart, "verifica_risposte.json"), "w", encoding="utf-8") as h:
                h.write(testo)
    except Exception as e:
        scrivi_log("prove: invio non riuscito (%s)" % e)


def _prove_chiudi_se_fermo():
    chiuso = verifica_prove.RACCOLTA.chiudi_se_fermo()
    if chiuso:
        _chiudi_prove(chiuso)



_ultima_detta = [""]       # r02: l'ultima frase detta dalla radio (per «ripeti»)
_ultima_segnalazione = {"k": None, "t": 0.0}
_percorso = inpista.Percorso()      # s02: il run plan che avanza da solo (uscita/ingresso box letti dal gioco)


def _dati_radio():
    """Lo stato del gioco con i pochi numeri calcolati che servono alle risposte locali (niente letture in più dal gioco)."""
    st = dict(_lettore.stato())
    if st.get("collegato"):
        try:
            cons = consumo_per_giro(st.get("auto"), st.get("pista"))
            st["consumo_giro"] = cons
            st["delta_ms"] = tracce_giri().delta_live(st)
        except Exception:
            pass
    return st


def _curva_vicina(st, soglia=0.03):
    """Numero della curva (come sulla mappa) dove si trova l'auto adesso, se la pista è nota e si è a meno del 3% di giro da una curva."""
    try:
        pos = st.get("pos_norm")
        if pos is None or not st.get("pista"):
            return None
        tr = circuito.carica_tracciato(st.get("pista"), os.path.join(cartella_dati(), "piste"))
        curve = (tr or {}).get("curve") or []
        if not curve:
            return None
        j = min(range(len(curve)), key=lambda i: min(abs(curve[i] - pos), 1 - abs(curve[i] - pos)))
        d = abs(curve[j] - pos)
        return j + 1 if min(d, 1 - d) <= soglia else None
    except Exception:
        return None


def _situazione(st):
    if not st.get("collegato"):
        return None
    if st.get("in_box") or (st.get("velocita") or 0) <= 20:
        return "fermo"
    if (st.get("freno") or 0) > regia_radio.FRENO_MAX:
        return "in frenata"
    if abs(st.get("sterzo") or 0) >= regia_radio.STERZO_MAX:
        return "in curva"
    return "sul dritto"


def radio_segnala(codice, testo=""):
    """Il pilota segnala come va l'auto: resta in nota per il setup (stesso posto dei commenti) con giro, curva e situazione."""
    st = dict(_lettore.stato())
    if time.time() - _ultima_segnalazione["t"] < 3 and _ultima_segnalazione["k"] == codice:
        return False       # lo stesso messaggio da due strade (voce del PC e Windows): una nota sola
    _ultima_segnalazione.update(k=codice, t=time.time())
    sint = risposte_radio.sintomo(codice)
    if not st.get("collegato"):
        return False
    try:
        if sint in squadra.SENSAZIONI:
            box_squadra().sensazione(st, [sint])
        memoria_dati().problema(st, [sint], testo or "", giro=(st.get("giri_completati") or 0) + 1 if st.get("giri_completati") is not None else None,
                                curva=_curva_vicina(st), situazione=_situazione(st))
        return True
    except Exception:
        scrivi_log("radio: segnalazione non salvata: " + traceback.format_exc().splitlines()[-1])
        return False


def appunti_dati():
    """g01: gli appunti detti a voce in pista (dati privati: file appunti.json sul PC, copia in simapex-data pc/appunti.json)."""
    return appunti.Appunti(_file_radio("appunti.json"))


def marche_dati():
    """g02: le volte che Otto ha detto «inizio passo gara» / «ora qualifica» (file privato blocchi.json: solo momento, auto, pista, tipo)."""
    return blocchi.Marche(_file_radio("blocchi.json"))


def _marche_di(auto, pista):
    try:
        return marche_dati().per(auto, pista)
    except Exception:
        return []


def radio_blocco(tipo, st=None, ora=None):
    """g02: Otto ha detto «inizio passo gara» / «ora qualifica». Si segna solo il momento e il tipo (mai la frase), con auto e pista del gioco acceso.
    Senza gioco collegato non c'e' niente da dividere: non si segna."""
    st = st if st is not None else _stato_appunto()
    try:
        if not st.get("collegato"):
            return None
        return marche_dati().aggiungi(tipo, st.get("auto"), st.get("pista"), ora)
    except Exception:
        scrivi_log("radio: blocco non segnato: " + traceback.format_exc().splitlines()[-1])
        return None


def _blocco_ora(st):
    """g02: in che blocco della sessione si e' adesso («giri veloci» / «passo gara»), per l'appunto detto a voce. None se non ci sono ancora giri."""
    giri = [g for g in vista_pista.giri_di(misure().sessione, st) if g.get("ts")]
    if not giri:
        return None
    gi = [{"ms": g["tempo_ms"], "ts": g["ts"], "sp": not vista_pista.pulito(g), "sess": g.get("sess")} for g in giri]
    bl = [b for b in blocchi.dividi(gi, _marche_di(st.get("auto"), st.get("pista"))) if b["k"] == "blocco"]
    return bl[-1]["tipo"] if bl else None


appunti.BLOCCO[0] = _blocco_ora


def _stato_appunto():
    """Lo stato del gioco quando Otto ha premuto il tasto radio (se e' di pochi secondi fa), altrimenti quello di adesso."""
    s, _snap_ptt["st"] = _snap_ptt.get("st"), None
    if s is not None and 0 <= time.time() - _snap_ptt.get("t", 0) < appunti.VITA_PRESSIONE_S:
        return s
    return dict(_lettore.stato())


def radio_appunto(testo, st=None, via="", ora=None, confermare=False):
    """Salva l'appunto detto a voce con il momento esatto (giro, punto del giro, curva piu' vicina entro il 5% di giro, tempi). Ritorna la voce salvata o None.
    Il testo di Otto va solo nei dati privati: nel registro radio e nel log non finisce."""
    st = st if st is not None else _stato_appunto()
    try:
        curve = _curve_pista(st.get("pista")) if st.get("collegato") else []
        sess = st.get("sessione")
        tipo = programma.tipo_da_numero(sess) if isinstance(sess, int) and not isinstance(sess, bool) else None
        voce = appunti.costruisci(testo, st, curve, ora, giri=registro_stile().giri, pausa=sessioni_gioco.PAUSA_GIOCO_S, via=via, tipo_sessione=tipo, confermare=confermare)
        arch = appunti_dati()
        salvata = arch.aggiungi(voce)
        try:
            arch.completa(registro_stile().giri)       # g01d: il tempo del giro delle note precedenti, se il giro e' finito
        except Exception:
            pass
        return salvata
    except Exception:
        scrivi_log("radio: appunto non salvato: " + traceback.format_exc().splitlines()[-1])
        return None


def conferma_appunto():
    """«voce» = «Segnato.» (ingegnere a voce); «bip» = un bip corto (livello Muto o Silenzioso)."""
    return "bip" if (silenzioso() or _regia.livello == "muto") else "voce"


def _appunti_strumenti():
    """g03: le tre cose che servono a leggere gli appunti: la traccia di un giro, le curve della pista, il nome della pista. Si leggono solo quando servono."""
    tr, cache = tracce_giri(), {}

    def traccia_di(g):
        k = (g.get("auto"), g.get("pista"))
        if k not in cache:
            try:
                cache[k] = tr.carica(*k).get("giri") or []
            except Exception:
                cache[k] = []
        for t in reversed(cache[k]):
            if t.get("tempo_ms") == g.get("tempo_ms") and abs((t.get("ts") or 0) - (g.get("ts") or 0)) <= 20:
                return t.get("t")
        return None
    return traccia_di


def _nome_pista_di(giri):
    nomi = {}
    for g in giri:
        if g.get("pista") and g.get("nome_pista"):
            nomi[g["pista"]] = str(g["nome_pista"])[:60]
    return lambda pista: nomi.get(pista) or (pista or "")


def appunti_vista(quale, q=None):
    """g03: i dati per «I tuoi appunti» (dopo) e «Appunti per ...» (prima), per PC e telefono. `q` = {auto, pista, gioco, sid}.
    Prima: l'auto e la pista del gioco acceso, altrimenti quelle dell'ultima sessione. Mai in pista: si calcola solo a gioco spento o ai box."""
    q = q or {}
    try:
        if in_pista_ora():
            return {"ok": True, "occupato": True, "quale": quale}
        arch = appunti_dati()
        giri = giri_completi()
        try:
            arch.completa(giri)
        except Exception:
            pass
        note = arch.elenco()
        nome_di, traccia_di = _nome_pista_di(giri), _appunti_strumenti()
        if quale == "dopo":
            try:
                sid = int(q.get("sid") or 0) or None
            except (TypeError, ValueError):
                sid = None
            return appunti_uso.vista_dopo(note, giri, _marche_di, traccia_di, _curve_pista, nome_di, sessioni_gioco.PAUSA_GIOCO_S, sid)
        auto, pista, gioco = q.get("auto"), q.get("pista"), q.get("gioco")
        if not (auto and pista):
            st = _lettore.stato()
            if st.get("collegato"):
                auto, pista, gioco = st.get("auto"), st.get("pista"), st.get("gioco")
            else:
                ult = max((g for g in giri if g.get("ts") and g.get("auto") and g.get("pista")), key=lambda g: g["ts"], default=None)
                if ult:
                    auto, pista, gioco = ult["auto"], ult["pista"], ult.get("gioco")
        return appunti_uso.vista_prima(note, giri, _marche_di, traccia_di, _curve_pista, nome_di(pista), auto, pista, gioco, sessioni_gioco.PAUSA_GIOCO_S)
    except Exception:
        scrivi_log("appunti: vista non calcolata: " + traceback.format_exc().splitlines()[-1])
        return {"ok": False, "quale": quale}


def appunti_azione(c):
    """g03: un tocco su un appunto (PC e telefono): fatto, riapri, togli, tieni/scarta (da confermare), detta/posizione (da chiarire).
    Ritorna {ok}. Il testo dell'appunto non va mai nel registro."""
    c = c if isinstance(c, dict) else {}
    ident, az = c.get("id"), str(c.get("azione") or "")
    if isinstance(ident, bool) or not isinstance(ident, int):
        return {"ok": False}
    arch = appunti_dati()
    ok = {"fatto": lambda: arch.segna_fatto(ident, True), "riapri": lambda: arch.segna_fatto(ident, False), "togli": lambda: arch.togli(ident),
          "scarta": lambda: arch.decidi(ident, False), "tieni": lambda: arch.decidi(ident, True),
          "detta": lambda: arch.chiarisci(ident, "detta"), "posizione": lambda: arch.chiarisci(ident, "posizione")}.get(az)
    return {"ok": bool(ok and ok())}


def radio_risposta(codice=None, testo=None, da="tasto", ident=None, extra=None, t0=None):
    """Risposta locale (senza IA) a una domanda fissa o a una segnalazione. `codice` oppure `testo` (da capire).
    Ritorna {ok, codice, testo, tipo} oppure {ok: False} se la frase non è una domanda fissa (va all'ingegnere)."""
    t0 = t0 or time.time()
    if codice is None:
        codice = risposte_radio.capisci(testo)
    if codice not in risposte_radio.CODICI:
        return {"ok": False}
    tipo = "domanda"
    if risposte_radio.e_segnalazione(codice):
        tipo = "segnalazione"
        doppia = _ultima_segnalazione["k"] == codice and time.time() - _ultima_segnalazione["t"] < 3
        salvata = radio_segnala(codice, testo or "") or doppia
        t = risposte_radio.conferma(codice)
    elif codice in risposte_radio.CODICI_VOCE:        # k09b: «voce vecchia» / «voce nuova»: vale dalla frase successiva (questa e' gia' con la voce scelta)
        tipo = "voce"
        imposta_motore_voce(risposte_radio.CODICI_VOCE[codice])
        t = risposte_radio.rispondi(codice, None)
    elif codice in risposte_radio.CODICI_LIVELLO:
        tipo = "livello"
        _regia.imposta_livello(codice)
        t = risposte_radio.rispondi(codice, None)
    elif codice == "briefing":      # s01: il foglio di lavoro in 3 frasi (anche a gioco spento: e' la fase PRIMA)
        t = foglio.briefing_testo(foglio_dati(60))
    else:
        t = risposte_radio.rispondi(codice, _dati_radio(), _ultima_detta[0])
    if codice != "ripeti" and t:
        _ultima_detta[0] = t
    ms = int((time.time() - t0) * 1000)
    riga = {"id": ident or int(t0 * 1000), "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "tipo": "locale", "codice": codice, "via": da,
            "radio": t, "capito": (testo or "")[:300], "ms_totale": ms, "ms_frase": ms, "contesto": _foto(_lettore.stato())}
    riga.update(extra or {})
    _registra_radio(riga)
    r = {"ok": True, "codice": codice, "testo": t, "tipo": tipo, "ms": ms}
    if tipo == "segnalazione":
        r["salvata"] = bool(salvata)      # False = il gioco non e' collegato: la nota non c'e'
    return r


def _avanza_percorso(st):
    """s02: il run plan avanza da solo (uscita/ingresso box dal gioco); al box la radio dice in una frase cosa fa il prossimo run."""
    _percorso.aggiorna(st, foglio_dati)      # k03: il run plan avanza, ma la radio non legge più i riassunti di run (restano scritti)


_curve_cache = {}


def _curve_pista(pista):
    """Posizioni (0..1) delle curve numerate della pista, lette una volta sola (c01: «Track limits, curva 9»)."""
    if not pista:
        return []
    if pista not in _curve_cache:
        try:
            tr = circuito.carica_tracciato(pista, os.path.join(cartella_dati(), "piste"))
            _curve_cache[pista] = (tr or {}).get("curve") or curve_ufficiali.Curve()
        except Exception:
            _curve_cache[pista] = []
    return _curve_cache[pista]


_mappe_cache = {}


def _mappa_pista(pista):
    """g01c: la pista in piccolo con i numeri delle curve (ufficiali se la pista li ha), o None se il disegno non c'e'."""
    if not pista:
        return None
    if pista not in _mappe_cache:
        t = circuito.carica_tracciato(pista, os.path.join(cartella_dati(), "piste"))
        _mappe_cache[pista] = curve_ufficiali.mappa_piccola(t) if t else None
        if len(_mappe_cache) > 40:
            _mappe_cache.pop(next(iter(_mappe_cache)))
    return _mappe_cache[pista]


def _note_giri(st):
    """h01: i giri (di questa auto e pista) che hanno un appunto, per il segno 📝 nella tabella."""
    try:
        out = {"tempi": set(), "giri": set()}
        for v in appunti_dati().elenco():
            if v.get("auto") != st.get("auto") or v.get("pista") != st.get("pista") or v.get("tolto"):
                continue
            if isinstance(v.get("tempo_giro_ms"), int) and not isinstance(v.get("tempo_giro_ms"), bool):
                out["tempi"].add(v["tempo_giro_ms"])
            elif isinstance(v.get("giro"), int) and not isinstance(v.get("giro"), bool):
                out["giri"].add(v["giro"])
        return out
    except Exception:
        return None


def vista_tre(st, sez):
    """c01: Guida / Tempi / Telemetria (una alla volta, quella che Otto sta guardando). Solo numeri gia' letti."""
    if sez not in ("guida", "tempi", "telemetria"):
        sez = "guida"
    try:
        traccia = tracce_giri().carica(st.get("auto"), st.get("pista")) if st.get("collegato") and sez != "tempi" else None
        a = misure()
        v = vista_pista.costruisci(st, a.giri, a.sessione, _curve_pista(st.get("pista")), traccia, sez, _marche_di(st.get("auto"), st.get("pista")) if sez == "tempi" else None,
                                   _note_giri(st) if sez in ("tempi", "guida") else None)
        if sez == "guida" and v.get("guida") and st.get("pista"):
            v["guida"]["mappa"] = _mappa_pista(st.get("pista"))       # g01c: la mappa con i numeri, piccola, la apre Otto
        return v
    except Exception:
        scrivi_log(traceback.format_exc())
        return {"ok": False}


def inpista_dati(minuti=None, sez=None):
    """s02: i numeri della vista «In pista» (PC e telefono). Solo lo stato gia' letto: nessuna lettura in piu' dal gioco.
    c01: con `sez` (guida | tempi | telemetria) c'e' in piu' «v» = le tre schermate nuove."""
    try:
        if minuti:
            _percorso.imposta_minuti(minuti, foglio_dati)
        st = _dati_radio()
        _avanza_percorso(st)
        st["radio_livello"] = _regia.livello
        out = inpista.vista(st, _percorso)
        if sez:
            out["v"] = vista_tre(st, sez)
        return out
    except Exception:
        scrivi_log(traceback.format_exc())
        return {"ok": False}


def telecomando_tasto(codice):
    """s02: un tasto del telefono. Le segnalazioni si salvano come a voce (giro, curva, situazione); Fine run chiude il run."""
    if codice not in inpista.CODICI_TASTI:
        return {"ok": False, "testo": "Tasto sconosciuto."}
    if codice == "fine_run":
        ev = _percorso.fine_run()
        if not ev:
            r = {"ok": True, "codice": codice, "tipo": "run", "testo": "Il piano e' gia' finito.", "salvata": True}
        else:
            r = {"ok": True, "codice": codice, "tipo": "run", "testo": "Run %d finito. %s" % (ev["run"], ev["testo"]), "salvata": True}
        _percorso.ultima = {"codice": codice, "ora": time.strftime("%H:%M:%S"), "salvata": True}
        verifica_prove.RACCOLTA.tasto(codice, True, True)
        return r
    r = radio_risposta(codice, None, da="tel")
    if codice == "rientro":
        _percorso.rientro_chiesto = True
        if r.get("testo"):
            _regia.proponi({"tipo": "rientro", "priorita": 2, "chiave": "rientro", "testo": r["testo"], "richiesto": True})
    r["salvata"] = r.get("salvata", True)
    _percorso.ultima = {"codice": codice, "ora": time.strftime("%H:%M:%S"), "salvata": bool(r["salvata"])}
    verifica_prove.RACCOLTA.tasto(codice, bool(r.get("ok", True) and r.get("testo")), bool(r["salvata"]))
    return r


def radio_sentito_niente():
    """Tasto premuto ma niente da mandare (silenzio): è uno scambio fallito anche questo."""
    _registra_radio({"id": int(time.time() * 1000), "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "tipo": "errore",
                     "errore": "silenzio", "contesto": _foto(_lettore.stato())})


def _rete_viva():
    """Vero se Google si raggiunge (prova di collegamento breve): serve a scegliere la frase giusta quando tutto tace."""
    import socket
    from urllib.parse import urlsplit
    u = urlsplit(os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com"))
    try:
        socket.create_connection((u.hostname, u.port or (443 if u.scheme == "https" else 80)), 0.3).close()
        return True
    except OSError:
        return False


def _da_salvare(codice, testo, solo=False):
    """g01b: (testo, da_confermare) se la frase detta e' un appunto, anche senza parola chiave; altrimenti None (mai inventato). Prima le regole locali
    (prefisso, consiglio di guida), poi il codice dato da Gemini («appunto» sicuro, «dubbio» da confermare). Col Silenzioso tutto cio' che non e' un comando."""
    return appunti.da_salvare(testo, codice, solo)


def _appunto_tardi(testo_ap, st, confermare=False):
    """Un appunto che arriva dopo il «Ripeti» (Gemini lento): si salva lo stesso, con lo stato di quando e' stato detto. In dubbio resta zitto."""
    voce = radio_appunto(testo_ap, st, via="gemini-tardi", confermare=confermare)
    if voce is None or confermare:
        return
    if conferma_appunto() == "voce":
        _regia.proponi({"tipo": "appunto", "priorita": 2, "chiave": "appunto", "testo": appunti.frase_conferma(voce), "richiesto": True,
                        "valore": "appunto|%d" % int(time.time() * 1000)})
    else:
        _radio.subito(lambda: _radio.suono("bip"))


def _risposta_tardi(cod, testo, st=None):
    """d01: Gemini ha risposto dopo il «Ripeti, non ti ho sentito» ma entro 6 secondi: la risposta si dice lo stesso (via regia, come richiesta del pilota).
    Solo i codici fissi: una domanda libera dopo il «ripeti» non si rincorre. g01: un appunto invece si salva."""
    ap = _da_salvare(cod, testo, silenzioso())
    if ap:
        _appunto_tardi(ap[0], st if st is not None else dict(_lettore.stato()), ap[1])
        return
    if silenzioso():
        return
    if cod not in risposte_radio.CODICI:
        return
    ris = radio_risposta(cod, testo, da="gemini-tardi")
    if ris.get("ok") and ris.get("testo"):
        _regia.proponi({"tipo": "risposta_tardi", "priorita": 2, "chiave": "risposta_tardi", "testo": ris["testo"], "richiesto": True,
                        "valore": "%s|%d" % (cod, int(time.time() * 1000))})


def radio_veloce(wav, info, ident, esito, solo=False):
    """r02: domande fisse e segnalazioni con risposta locale. Prima il riconoscimento di Windows (frasi fisse), poi Gemini solo per
    trascrivere e dare il codice. Eventi per la finestra; `esito['fatto']` = vero se la richiesta è chiusa (altrimenti: domanda libera).
    g01: un appunto detto a voce si salva con il momento esatto; con `solo` (Silenzioso) la radio ascolta SOLO per gli appunti: niente risposte."""
    t0 = time.time()
    st0 = _stato_appunto()
    voce = {"id": ident, "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "tipo": "locale", "via": "", "contesto": _foto(_lettore.stato()),
            "s_audio": round(max(0, len(wav) - 44) / 32000.0, 1), "microfono": str(info.get("mic") or "")[:60], "volume": info.get("picco")}
    codice, testo, via, cod_g = None, "", "", None
    r = _riconoscitore.riconosci(wav) if _riconoscitore.pronto else None
    if r:
        codice, testo, via = r[0], r[2], "windows"
    elif chiave_radio():
        tent = voce["tentativi"] = []
        try:
            cod, testo = radio_ai.codifica(chiave_radio(), wav, tentativi=tent, tardi=lambda c, t: _risposta_tardi(c, t, st0))
            via = "gemini"
            if cod == "niente":
                voce.update(via=via, radio="", ms_totale=int((time.time() - t0) * 1000))
                voce.update(tipo="errore", errore="silenzio")
                _registra_radio(voce)
                esito["fatto"] = True
                yield {"id": ident}
                if not solo:
                    yield {"bip": True}
                yield {"fine": {"box": None, "tipo": "niente"}}
                return
            cod_g = cod
            codice = cod if cod in risposte_radio.CODICI else None
        except radio_ai.Errore as e:
            if solo:                             # g01: col Silenzioso niente frasi: solo il bip basso «non l'ho segnato»
                esito["fatto"] = True
                yield {"id": ident}
                yield {"appunto_no": True}
                yield {"fine": {"box": None, "tipo": "errore"}}
                return
            if e.codice == "chiave":
                return                           # la strada lunga dice «la chiave non va»
            senza_rete = e.codice == "rete" or (e.codice == "scaduto" and not _rete_viva())
            frase = risposte_radio.SENZA_RETE if senza_rete else risposte_radio.RIPETI_NON_SENTITO
            voce.update(via="gemini", errore=e.codice, radio=frase, ms_totale=int((time.time() - t0) * 1000))
            _registra_radio(voce)
            esito["fatto"] = True
            _ultima_detta[0] = frase
            yield {"id": ident}
            yield {"frase": frase}
            yield {"fine": {"box": None, "tipo": "errore"}}
            return
    tb = blocchi.riconosci(testo) if testo else None
    if tb:                                       # g02: «inizio passo gara», «ora qualifica»: i blocchi di Tempi, vale la parola di Otto
        esito["fatto"] = True
        ok_b = bool(radio_blocco(tb, st0))
        modo = "bip" if solo else conferma_appunto()
        ms = int((time.time() - t0) * 1000)
        _registra_radio({"id": ident, "ora": voce["ora"], "tipo": "locale", "codice": "blocco", "via": via, "capito": "", "ms_totale": ms,
                         "radio": appunti.CONFERMA_VOCE if (ok_b and modo == "voce") else "", "salvata": ok_b, "contesto": voce["contesto"],
                         "s_audio": voce["s_audio"], "microfono": voce["microfono"], "volume": voce["volume"]})
        yield {"id": ident}
        if ok_b and modo == "voce":
            yield {"frase": appunti.CONFERMA_VOCE}
        elif ok_b:
            yield {"appunto": {"conferma": "bip"}}
        elif modo == "voce":
            yield {"frase": "Non sono riuscito a segnarlo."}
        else:
            yield {"appunto_no": True}
        yield {"fine": {"box": None, "tipo": "blocco", "ms": ms}}
        return
    ap = _da_salvare(cod_g, testo, solo) if testo else None
    if ap and ap[1] and not solo:                # g01b: in dubbio non si interrompe e non si chiede: si salva «da confermare» e si risponde come prima
        radio_appunto(ap[0], st0, via=via, confermare=True)
        if conferma_appunto() == "bip":
            _radio.subito(lambda: _radio.suono("bip"))
        ap = None
    if ap:                                       # g01: appunto a voce
        esito["fatto"] = True
        voce_s = radio_appunto(ap[0], st0, via=via, confermare=ap[1])
        modo = "bip" if solo else conferma_appunto()
        ms = int((time.time() - t0) * 1000)
        _registra_radio({"id": ident, "ora": voce["ora"], "tipo": "locale", "codice": appunti.CODICE, "via": via, "capito": "", "ms_totale": ms,
                         "radio": appunti.frase_conferma(voce_s) if (voce_s and modo == "voce") else "", "salvata": bool(voce_s), "contesto": voce["contesto"],
                         "s_audio": voce["s_audio"], "microfono": voce["microfono"], "volume": voce["volume"]})
        yield {"id": ident}
        if voce_s and modo == "voce":
            yield {"frase": appunti.frase_conferma(voce_s)}
        elif voce_s:
            yield {"appunto": {"conferma": "bip", "scritta": appunti.scritta_conferma(voce_s)}}
        elif modo == "voce":
            yield {"frase": "Non sono riuscito a segnarlo."}
        else:
            yield {"appunto_no": True}
        yield {"fine": {"box": None, "tipo": "appunto", "ms": ms}}
        return
    if solo:                                     # Silenzioso: se non e' un appunto non si risponde a niente
        esito["fatto"] = True
        yield {"id": ident}
        yield {"appunto_no": True}
        yield {"fine": {"box": None, "tipo": "niente"}}
        return
    if not codice:
        return                                   # domanda libera: la strada lunga (r03)
    esito["fatto"] = True
    ris = radio_risposta(codice, testo, da=via, ident=ident, t0=t0, extra={k: voce[k] for k in ("s_audio", "microfono", "volume", "tentativi") if k in voce})
    yield {"id": ident}
    if testo:
        yield {"capito": testo}
    yield {"frase": ris["testo"]}
    yield {"fine": {"box": None, "tipo": ris["tipo"], "ms": ris["ms"]}}


def radio_ai_eventi(wav, info):
    """Eventi (dizionari) per la finestra; alla fine una riga nel registro."""
    t0 = time.time()
    ident = int(t0 * 1000)
    esito = {}
    solo = bool(info.get("solo_appunti")) or silenzioso()      # g01: Silenzioso = la radio ascolta solo per gli appunti
    for ev in radio_veloce(wav, info, ident, esito, solo):
        yield ev
    if esito.get("fatto") or solo:
        return
    testo, in_pista, titolo, st = _contesto_radio()
    voce = {"id": ident, "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "gioco": st.get("gioco"), "in_pista": in_pista,
            "s_audio": round(max(0, len(wav) - 44) / 32000.0, 1), "microfono": str(info.get("mic") or "")[:60],
            "contesto": _foto(st), "scheda": testo[:2500], "volume": info.get("picco")}
    yield {"id": ident}
    tentativi = voce["tentativi"] = []

    def audio_da_riascoltare():
        conversazioni.salva_audio(cartella_dati(), ident, wav)
        voce["audio"] = True

    try:
        prima = _ultima_risposta if time.time() - _ultima_risposta.get("t", 0) < 180 else None
        for tipo, v in radio_ai.chiedi(chiave_radio(), wav, testo, in_pista, prima, tentativi):
            if tipo == "capito":
                voce["capito"] = v[:1500]
                yield {"capito": v}
            elif tipo == "frase":
                yield {"frase": v}
            else:
                voce.update(tipo=v["tipo"], radio=v["radio"][:600], capito=v["capito"][:1500], modello=v["modello"],
                            ms_primo=v["ms_primo"], ms_frase=v["ms_frase"], ms_totale=v["ms_totale"])
                for k in ("sensazione", "azione", "avvisa"):
                    if v.get(k):
                        voce[k] = v[k]
                radio_azioni(st, v, in_pista)
                try:
                    memoria_dati().preferenza(v.get("capito"))
                except Exception:
                    pass
                _ultima_risposta.clear()
                _ultima_risposta.update(t=time.time(), tipo=v["tipo"], radio=v["radio"])
                _ultima_detta[0] = v["radio"]
                if v["tipo"] == "non_capito":
                    audio_da_riascoltare()
                    try:
                        tutor_dati().non_capita(v["capito"], tutor_momento(), "radio")
                    except Exception:
                        pass
                with _radio_ai_lock:
                    _radio_ai_attesa[ident] = {"titolo": titolo, "capito": v["capito"], "radio": v["radio"], "tipo": v["tipo"]}
                    for k in sorted(_radio_ai_attesa)[:-10]:
                        del _radio_ai_attesa[k]
                    _registra_radio(voce)
                yield {"fine": {"box": v["box"], "tipo": v["tipo"]}}
    except radio_ai.Errore as e:
        voce.update(tipo="errore", errore=e.codice, ms_totale=int((time.time() - t0) * 1000))
        audio_da_riascoltare()
        _registra_radio(voce)
        scrivi_log("radio AI: errore %s" % e.codice)
        if e.codice == "chiave":
            yield {"errore": e.codice}
        else:      # k03: IA lenta, rete assente o occupata: dopo 4 secondi si dice «Non ho il dato», mai un errore tecnico in cuffia
            _ultima_detta[0] = radio_ai.NON_HO_IL_DATO
            yield {"frase": radio_ai.NON_HO_IL_DATO}
            yield {"fine": {"box": None, "tipo": "errore"}}


def radio_ai_misura(d):
    """La finestra dice quando si è sentita la risposta (o che era un comando): registro e memoria."""
    ident = int(d.get("id") or 0)
    with _radio_ai_lock:
        attesa = _radio_ai_attesa.pop(ident, None)
    riga = {"id": ident}      # si aggiunge in coda: le righe con lo stesso id si uniscono quando si leggono
    if d.get("comando"):
        riga.update(tipo="comando", capito=str(d.get("capito") or "")[:1500], ora=time.strftime("%Y-%m-%d %H:%M:%S"))
    else:
        dal_tasto = time.time() - _ptt.rilasciato_t
        ms = int(dal_tasto * 1000) if d.get("tasto") and 0 < dal_tasto < 30 else int(d.get("ms") or 0)
        riga.update(ms_voce=ms, ricevuto=bool(d.get("ricevuto")))      # rilascio del tasto -> la voce comincia
    _registra_radio(riga)
    if attesa and not d.get("comando") and attesa["tipo"] != "non_capito":
        radio_ai.Memoria(_file_radio("radio_memoria.json")).aggiungi(attesa["titolo"], attesa["capito"], attesa["radio"])


# ---- Telefono come comando: rete di casa, chiave, consultazione ----
def percorso_telefono(nome):
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS, "telefono")
    else:
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "telefono")
    return os.path.join(base, nome)


_chiave_cache = {}
_chiave_lock = threading.Lock()


def chiave_rete():
    """Chiave di accoppiamento: nasce al primo uso, resta solo in questo PC (mai in git, mai online).
    Se il file delle impostazioni c'e' ma non si legge, non si crea nulla (si perderebbero le altre chiavi)."""
    with _chiave_lock:
        p = _file_impostazioni()
        if _chiave_cache.get(p):
            return _chiave_cache[p]
        imp = carica_impostazioni()
        if not imp.get("rete_chiave"):
            if not imp and os.path.exists(p) and os.path.getsize(p) > 2:
                return ""
            imp["rete_chiave"] = rete.nuova_chiave()
            salva_impostazioni(imp)
        _chiave_cache[p] = imp["rete_chiave"]
        return imp["rete_chiave"]


def rete_attiva():
    return carica_impostazioni().get("rete_attiva", True) is not False


def stato_breve():
    """Poche righe di stato per il telefono, al massimo una lettura al secondo (il gioco ha la precedenza)."""
    if time.time() - _cache_breve["t"] >= 1.0:
        try:
            st = _lettore.stato()
            ora = time.time()
            firma = (st.get("velocita"), st.get("pos_norm"), st.get("giri_motore"), st.get("sterzo"), st.get("giro_corrente_ms"), st.get("tempo_sessione_s"))
            if firma != _fermo["firma"]:
                _fermo["firma"], _fermo["da"] = firma, ora
            fermo = ora - _fermo["da"] >= FERMO_DOPO
            _cache_breve["d"] = {"collegato": bool(st.get("collegato")), "gioco": st.get("gioco") or gioco_aperto() or "",
                                 "auto": st.get("nome_auto") or st.get("auto") or "", "pista": st.get("nome_pista") or st.get("pista") or "",
                                 "in_pista": bool(st.get("collegato") and not st.get("in_box") and (st.get("velocita") or 0) > 20 and not fermo),
                                 "sessione": st.get("tipo_sessione") or st.get("sessione"),
                                 "giro": st.get("giri_completati"), "annuncio": (box_squadra().annuncio or {}).get("id")}
        except Exception:
            pass
        _cache_breve["t"] = time.time()
    return _cache_breve["d"]


def in_pista_ora():
    return bool(stato_breve().get("in_pista"))


def _punto_debole():
    try:
        return carriera.pilota(carriera.carica(cartella_dati())).get("debole_k")
    except Exception:
        return None


def _tracce_di(auto, pista):
    return tracce_giri().carica(auto, pista).get("giri") or []


def allenamento_tutti(giri, controlla=True):
    """Allenamento (q11): per ogni gioco gli esercizi pronti. Si valuta l'esercizio scelto solo a PC fermo (qui si arriva solo fuori pista)
    e solo con giri fermi da almeno un minuto, cioè a fine sessione. Mai durante la guida: non rallenta il gioco."""
    cart, out, debole = cartella_dati(), {}, _punto_debole()
    for gg in giochi.GIOCHI:
        try:
            mio = giochi.filtra(giri, gg)
            if controlla and mio and time.time() - (mio[-1].get("ts") or 0) > 60:
                allenamento.controlla(cart, gg, mio, _tracce_di)
            out[gg] = allenamento.per_telefono(cart, gg, mio, debole, con_schede=False)
        except Exception:
            scrivi_log("allenamento: " + traceback.format_exc().splitlines()[-1])
    return out


def consulta_ora():
    """Pacchetto da consultare, costruito al massimo ogni 30 secondi e mai mentre si guida (si serve l'ultimo, se c'e)."""
    if in_pista_ora():
        return _cache_consulta["d"]
    if _cache_consulta["d"] is None or time.time() - _cache_consulta["t"] > 30:
        giri = registro_stile().giri
        carriere = {}
        for gg in giochi.GIOCHI:
            try:
                carriere[gg] = consulta.riassunto_carriera(adesso(gg))
            except Exception:
                carriere[gg] = {}
        try:
            setup = box_squadra().riepilogo_setup()
        except Exception:
            setup = []
        ultimo = giochi.di(giri[-1]) if giri else ""
        allena = allenamento_tutti(giri)
        _cache_consulta["d"] = consulta.costruisci(tracce_giri(), giri, os.path.join(cartella_dati(), "piste"), carriere.get(ultimo) or {}, setup,
                                                   info_rete(False), VERSIONE, carriere=carriere, ultimo_gioco=ultimo,
                                                   nota_giochi=nota_dati(cartella_dati()), profilo=profilo_ora(), allenamento=allena)
        _cache_consulta["d"]["allenamento_schede"] = allenamento.SCHEDE      # le schede brevi con il disegno, una volta sola
        try:      # «Setup ai box» (0.79): l'ultimo setup di ogni gioco, da guardare sul telefono anche a PC spento
            _cache_consulta["d"]["garage"] = dati_garage()
            _cache_consulta["d"]["setup_box"] = {gg: box_squadra().scheda_box(gg) for gg in giochi.GIOCHI}
        except Exception:
            pass
        _cache_consulta["t"] = time.time()
    return _cache_consulta["d"]


_cache_profilo = {"k": None, "d": None}


def profilo_ora():
    """Il profilo pilota (0.77): si ricalcola solo quando ci sono giri nuovi o la carriera è cambiata, e mai mentre si guida."""
    if in_pista_ora():
        return _cache_profilo["d"]
    cart = cartella_dati()
    coach, stile_g = list(misure().giri), list(registro_stile().giri)
    try:
        mt = os.path.getmtime(os.path.join(cart, "carriera.json"))
    except OSError:
        mt = 0
    k = (len(coach), coach[-1]["ts"] if coach else 0, len(stile_g), stile_g[-1].get("ts") if stile_g else 0, mt, time.strftime("%Y-%m-%d"))
    if k != _cache_profilo["k"]:
        try:
            _cache_profilo["d"] = profilo.aggiorna(cart, coach, stile_g, lunghezza=lunghezza_pista)
            _cache_profilo["k"] = k
        except Exception as e:
            scrivi_log("profilo pilota: %s" % e)
    return _cache_profilo["d"]


def telefono_ora():
    """Oggi, piste e calendario per il telefono collegato: al massimo ogni 30 secondi e mai calcolati mentre si guida."""
    if in_pista_ora():
        return _cache_telefono["d"]
    if _cache_telefono["d"] is None or time.time() - _cache_telefono["t"] > 30:
        _cache_telefono["d"] = telefono.costruisci(cartella_dati(), registro_stile().giri, VERSIONE, giri_pieni=giri_completi())
        _cache_telefono["t"] = time.time()
    return _cache_telefono["d"]


def gare_tutte(forza=False, consigli=None):
    """q18: gare online dei tre giochi (ACC, Le Mans Ultimate, F1 25) dal calendario pubblico di SimGrid.
    Ognuna con gioco, nome, pista, classi, ora italiana, etichetta e se Otto e' iscritto. Senza rete: l'ultima copia."""
    acc, altri, ok = calendario.eventi_tutti(cartella_dati(), forza)
    out = []
    for e in calendario.filtra(acc):
        e["gioco"] = giochi.ACC
        e["id"] = (e.get("link") or "").rstrip("/").rsplit("/", 1)[-1]
        e["pista"], e["classi"] = "", []
        out.append(e)
    for g in (giochi.LMU, giochi.F1):
        out += gare_giochi.arricchisci(cartella_dati(), gare_giochi.filtra(altri, g))
    out = gare_giochi.con_iscrizione(cartella_dati(), out)
    if consigli is not None:      # q22: 2-3 gare adatte, dall'elenco pubblico (gia' scaricato: nessuna rete in piu')
        try:
            consigli += consigli_gare.consiglia(out, registro_stile().giri)
        except Exception:
            scrivi_log("consigli gare: non riesco a calcolarli")
    out = gare_condivise.unisci(out, gare_condivise.gare(cartella_dati()))      # q22: le gare condivise da Otto (iscritto), senza doppioni
    sg = simgrid_gare(forza)       # q19: le iscrizioni dell'account SimGrid collegato, senza doppioni
    if sg is not None:
        out = simgrid_cal.unisci(out, simgrid_cal.prossime(sg["gare"]))
    return ok, out


def simgrid_gare(forza=False, rete_ok=True):
    """q19: gare personali dal calendario SimGrid collegato. None se non e' collegato. Mai la rete a guida in corso
    (allora l'ultima copia); il link non esce da qui e non finisce mai nel registro."""
    link = carica_impostazioni().get("simgrid_ical")
    if not link:
        return None
    try:
        if rete_ok and not in_pista_ora():
            return simgrid_cal.aggiorna(cartella_dati(), link, forza)
        return simgrid_cal.copia(cartella_dati())
    except Exception:
        return simgrid_cal.copia(cartella_dati())


_gcal = {"t": 0.0, "lock": threading.Lock()}


def gcal_stato():
    """q25: per le schermate: collegato o no, quante gare, ultimo invio. MAI chiave o indirizzo dello script."""
    imp = carica_impostazioni()
    if not imp.get("gcal_url"):
        return {"collegato": False, "preparato": bool(imp.get("gcal_chiave"))}
    st = calendario_google.carica(cartella_dati())
    return {"collegato": True, "errore": st.get("errore", ""), "n": st.get("n", 0), "ultimo_ok": int(st.get("ultimo_ok", 0)),
            "creati": st.get("creati", 0), "tolti": st.get("tolti", 0)}


def gcal_sincronizza(forza=False):
    """q25: manda le gare a cui Otto e' iscritto al suo Google Calendar. Mai in pista; senza rete riprova fra mezz'ora; un solo invio alla volta."""
    imp = carica_impostazioni()
    url, chiave = imp.get("gcal_url"), imp.get("gcal_chiave")
    if not url or not chiave or in_pista_ora() or not _gcal["lock"].acquire(False):
        return None
    try:
        if not forza and time.time() - _gcal["t"] < 300:
            return None
        _gcal["t"] = time.time()
        ok, gare = gare_tutte()
        return calendario_google.sincronizza(cartella_dati(), url, chiave, gare, forza=forza)
    except Exception:
        scrivi_log("calendario Google: invio non riuscito")
        return None
    finally:
        _gcal["lock"].release()


def simgrid_stato():
    """Per le schermate: collegato o no, quante gare, quando e' stato letto. MAI il link."""
    imp = carica_impostazioni()
    if not imp.get("simgrid_ical"):
        return {"collegato": False}
    c = simgrid_cal.copia(cartella_dati())
    return {"collegato": True, "ok": c["ok"] or (not c["errore"] and not c["controllato"]), "errore": c["errore"], "controllato": c["controllato"],
            "gare": len(simgrid_cal.prossime(c["gare"]))}


def gare_ora():
    """Gare della community per il telefono; a guida in corso non si scarica niente."""
    if in_pista_ora():
        return {"occupato": True}
    cons = []
    ok, ev = gare_tutte(consigli=cons)
    return {"online": ok, "eventi": ev, "consigli": cons}


def info_rete(con_chiave=True):
    ips = rete.indirizzi_locali()
    d = {"attiva": rete_attiva(), "in_ascolto": _rete["srv"] is not None, "porta": rete.PORTA_RETE, "nome_pc": rete.nome_pc(),
         "indirizzi": ips}
    if con_chiave:        # solo per la pagina del PC: nel pacchetto che va online non c'e' nessuna chiave
        ip = ips[0] if ips else None
        d["telefoni"] = sum(1 for t in list(_rete["visti"].values()) if time.time() - t < 25)
        d["url"] = rete.indirizzo_telefono(rete.PORTA_RETE, chiave_rete(), ip) if ip else ""
        try:
            d["qr"] = rete.qr_svg(rete.url_abbinamento(chiave_rete(), ip)) if ip else ""
        except ValueError:
            d["qr"] = ""
    return d


def avvia_rete():
    """Apre la porta del telefono sulla rete di casa (se acceso in Impostazioni). Mai un errore per chi guida."""
    if _rete["srv"] is not None or not rete_attiva():
        return
    try:
        srv = ServerUnico(("0.0.0.0", rete.PORTA_RETE), GestoreRete)
    except OSError as e:
        scrivi_log("telefono: porta %d non disponibile (%s)" % (rete.PORTA_RETE, e))
        return
    _rete["srv"] = srv
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    scrivi_log("telefono: in ascolto sulla rete di casa, porta %d, indirizzo %s" % (rete.PORTA_RETE, ", ".join(rete.indirizzi_locali()) or "nessuno"))
    avvia_diretto()


def _stato_diretto():
    """e04: cosa va al telefono ogni secondo: lo stato breve (gia' pronto, nessuna lettura nuova) e il numero della vista."""
    _ultima_richiesta[0] = time.time()          # telefono collegato: il programma non si chiude da solo
    try:
        rev = _vista.copia().get("rev")
    except Exception:
        rev = None
    return {"stato": stato_breve(), "rev": rev}


def _richiesta_diretta(r):
    """e04: una chiamata del telefono arrivata dal collegamento diretto. Passa dalla stessa porta e dalle stesse regole
    del telefono sulla rete di casa (chiave, elenco dei percorsi permessi): niente scorciatoie. Gira in un thread a parte."""
    import http.client
    if r.get("u", "").startswith("/api/m/eventi") or r.get("u", "").startswith("/api/m/vista?rev"):
        return {"c": 400, "t": "{}"}        # i flussi lunghi non servono: lo stato arriva da solo
    c = http.client.HTTPConnection("127.0.0.1", rete.PORTA_RETE, timeout=40)
    try:
        h = {"X-Simapex": chiave_rete()}
        corpo = None
        if r["m"] == "POST":
            corpo = (r.get("b") or "{}").encode("utf-8")
            h["Content-Type"] = "application/json"
        c.request(r["m"], r["u"], body=corpo, headers=h)
        x = c.getresponse()
        return {"c": x.status, "t": x.read().decode("utf-8", "replace")}
    except Exception:
        return {"c": 502, "t": "{}"}
    finally:
        try:
            c.close()
        except Exception:
            pass


_diretto = {"c": None}


def avvia_diretto():
    """e04: il telefono si aggancia da solo, sul Wi-Fi di casa, senza tasti. Senza aiortc non fa niente (resta la pagina del PC)."""
    if _diretto["c"] is not None:
        return
    try:
        from . import collegamento_diretto
        k = chiave_rete()
        if not k or not collegamento_diretto.disponibile():
            return
        c = collegamento_diretto.CollegamentoDiretto(k, _stato_diretto, gestisci=_richiesta_diretta, log=lambda *a: scrivi_log("diretto: " + " ".join(str(x) for x in a)))
        if c.avvia():
            _diretto["c"] = c
            scrivi_log("telefono: collegamento diretto in ascolto")
    except Exception:
        scrivi_log(traceback.format_exc())


def ferma_diretto():
    c, _diretto["c"] = _diretto["c"], None
    if c is not None:
        threading.Thread(target=c.ferma, daemon=True).start()


def ferma_rete():
    ferma_diretto()
    srv, _rete["srv"] = _rete["srv"], None
    if srv is not None:
        threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


class Gestore(BaseHTTPRequestHandler):
    locale = True      # vero per la porta del PC (solo questo computer); falso per quella del telefono
    def log_message(self, *a):
        pass

    def _invia(self, codice, corpo, tipo):
        b = corpo.encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(b)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass    # la finestra si è chiusa (es. aggiornamento) prima della risposta: niente di grave, niente errore nel registro

    def _invia_web(self, nome):
        with open(percorso_web(nome), "rb") as f:
            b = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ("text/css" if nome.endswith(".css") else "application/javascript") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _invia_file(self, nome, tipo):
        with open(percorso_icona(nome), "rb") as f:
            b = f.read()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(b)

    def _corpo_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2000000:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def _radio_ai(self):
        """Riceve l'audio e risponde una riga JSON alla volta, man mano che l'ingegnere parla."""
        import base64
        try:
            c = self._corpo_json()
            wav = base64.b64decode(str(c.get("audio") or ""))
        except Exception:
            c, wav = {}, b""
        if (not chiave_radio() and not _riconoscitore.pronto) or len(wav) < 1000:
            self._invia(200, json.dumps({"errore": "chiave" if not chiave_radio() else "niente"}) + "\n", "application/x-ndjson")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        eventi = radio_ai_eventi(wav, c)
        try:
            for ev in eventi:
                try:
                    self.wfile.write((json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    break      # era un comando: la finestra non aspetta altro
        except Exception:
            scrivi_log(traceback.format_exc())
        finally:
            eventi.close()


    def _file_telefono(self, nome, tipo):
        try:
            with open(percorso_telefono(nome), "rb") as f:
                b = f.read()
        except OSError:
            self._invia(404, "non trovato", "text/plain")
            return
        if nome == "index.html":
            b = b.replace(b"__VERSIONE__", VERSIONE.encode("utf-8"))
        self.send_response(200)
        self.send_header("Content-Type", tipo + ("; charset=utf-8" if tipo.startswith("text") or "javascript" in tipo or "json" in tipo else ""))
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _eventi(self):
        """Flusso di eventi per PC e telefono: ogni cambio della vista arriva subito, lo stato breve ogni 2 secondi."""
        if _rete["sse"] >= 8:
            self._invia(429, "troppi collegamenti", "text/plain")
            return
        _rete["sse"] += 1
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            rev, ultimo = -1, 0.0
            while not _fermati.is_set():
                v = _vista.aspetta(rev, 2.0)
                pezzi = []
                if v["rev"] != rev:
                    rev = v["rev"]
                    pezzi.append("event: vista\ndata: %s\n\n" % json.dumps(v))
                if time.time() - ultimo >= 2.0:
                    ultimo = time.time()
                    pezzi.append("event: stato\ndata: %s\n\n" % json.dumps(stato_breve()))
                    if not self.locale:
                        _rete["visti"][self.client_address[0]] = time.time()
                        _ultima_richiesta[0] = time.time()      # telefono collegato: il programma non si chiude da solo
                if pezzi:
                    self.wfile.write("".join(pezzi).encode("utf-8"))
                    self.wfile.flush()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError):
            pass
        finally:
            _rete["sse"] -= 1

    def _rete_get(self):
        """Percorsi nuovi: telefono, vista condivisa, confronto, consultazione. True se la richiesta e' stata gestita."""
        from urllib.parse import parse_qs, unquote, urlparse
        u = urlparse(self.path)
        p, q = u.path, parse_qs(u.query)
        if p in ("/m", "/m/"):
            self._file_telefono("index.html", "text/html")
        elif p == "/m/manifest.json":
            self._file_telefono("manifest.json", "application/manifest+json")
        elif p in ("/m/icona-192.png", "/m/icona-512.png"):
            self._file_telefono(p[3:], "image/png")
        elif p in ("/confronto.js", "/m/confronto.js"):
            self._file_telefono("confronto.js", "application/javascript")
        elif p in ("/pista3.js", "/m/pista3.js"):       # c01: lo stesso disegno «In pista» per PC e telefono
            self._file_telefono("pista3.js", "application/javascript")
        elif p in ("/mese.js", "/m/mese.js"):       # j03: lo stesso calendario a mese per PC e telefono
            self._file_telefono("mese.js", "application/javascript")
        elif p in ("/carburante.js", "/m/carburante.js"):       # k02: lo stesso calcolatore di carburante per PC e telefono
            self._file_telefono("carburante.js", "application/javascript")
        elif p in ("/appunti-ui.js", "/m/appunti-ui.js"):       # g03: gli stessi «appunti» per PC e telefono
            self._file_telefono("appunti-ui.js", "application/javascript")
        elif p == "/api/m/ping":
            self._invia(200, json.dumps({"simapex": True, "versione": VERSIONE, "nome": rete.nome_pc()}), "application/json")
        elif p == "/api/m/vista":
            try:
                rev = int((q.get("rev") or ["-1"])[0])
            except ValueError:
                rev = -1
            self._invia(200, json.dumps(_vista.aspetta(rev, 20.0) if rev >= 0 else _vista.copia()), "application/json")
        elif p == "/api/m/eventi":
            self._eventi()
        elif p == "/api/m/info" and self.locale and (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost"):
            self._invia(200, json.dumps(info_rete()), "application/json")
        elif p == "/api/m/consulta":
            d = consulta_ora()
            self._invia(200, json.dumps(d if d is not None else {"occupato": True}, separators=(",", ":")), "application/json")
        elif p == "/api/m/telefono":
            d = telefono_ora()
            self._invia(200, json.dumps(d if d is not None else {"occupato": True}, separators=(",", ":")), "application/json")
        elif p == "/api/m/lezioni":       # q23: solo i riassunti (mai audio né trascrizione)
            self._invia(200, json.dumps(lezione.pubblico_per_telefono(cartella_dati()), ensure_ascii=False), "application/json")
        elif p == "/api/m/gare":
            try:
                self._invia(200, json.dumps(gare_ora()), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"online": False, "eventi": []}), "application/json")
        elif p == "/api/m/guida_prima":       # q30: «prima di collegarti» sul telefono (a casa)
            self._invia(200, json.dumps(guida_prima_dati((q.get("gioco") or [""])[0]), ensure_ascii=False), "application/json")
        elif p == "/api/m/guida_faq":       # q30: come si usa Simapex (risposte fisse, versione telefono)
            self._invia(200, json.dumps(guida_faq_dati((q.get("q") or [""])[0][:300], True), ensure_ascii=False), "application/json")
        elif p == "/api/m/foglio":       # s01: foglio di lavoro sul telefono (a casa)
            self._invia(200, json.dumps(foglio_dati((q.get("minuti") or ["60"])[0], (q.get("gioco") or q.get("g") or [""])[0], (q.get("d") or [""])[0]), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/piano":       # u01: calendario dinamico per il telefono (a casa)
            self._invia(200, json.dumps(piano_dati((q.get("gioco") or q.get("g") or [""])[0]), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/scuola":       # t01: scuola e punteggi per il telefono (a casa)
            self._invia(200, json.dumps(scuola_dati((q.get("g") or [""])[0]), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/debriefing":       # s03: i 3 punti dell'ultima sessione per il telefono (a casa)
            self._invia(200, json.dumps(debriefing_dati(), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/inpista":       # s02: stato in pista per il telefono (a casa)
            self._invia(200, json.dumps(inpista_dati((q.get("minuti") or [""])[0], (q.get("sez") or [""])[0] or None), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/appunti":       # g03: «I tuoi appunti» (dopo) e «Appunti per ...» (prima), PC e telefono a casa
            self._invia(200, json.dumps(appunti_vista("dopo" if (q.get("q") or [""])[0] == "dopo" else "prima",
                                                       {k: (q.get(k) or [""])[0] for k in ("auto", "pista", "gioco", "sid")}), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/prepost":       # q29b: giro guidato, obiettivi di tempo e riassunto per il telefono (a casa)
            self._invia(200, json.dumps(prepost_telefono(), ensure_ascii=False, separators=(",", ":")), "application/json")
        elif p == "/api/m/livelli":       # q17: tempi della community (copia locale; senza rete va bene l'ultima)
            self._invia(200, json.dumps(livelli.per_schermo(cartella_dati()), separators=(",", ":")), "application/json")
        elif p in ("/api/cruscotto", "/api/m/cruscotto"):       # q21: il cruscotto scelto da Otto (una lettura di un piccolo file)
            self._invia(200, json.dumps(cruscotto.carica(cartella_dati())), "application/json")
        elif p == "/api/vivo":       # i01: battito della pagina (anche ridotta a icona): una riga, niente lavoro
            self._invia(200, "ok", "text/plain")
        elif p == "/api/rotazioni":       # q10: rotazione dei disegni dei circuiti, una per pista
            self._invia(200, json.dumps(rotazioni.leggi(cartella_dati()), ensure_ascii=False), "application/json")
        elif p == "/api/confronto/elenco":
            if in_pista_ora():
                self._invia(200, json.dumps({"occupato": True}), "application/json")
            else:
                self._invia(200, json.dumps({"coppie": confronto.elenco(tracce_giri(), giri_di(gioco_da(self.path)), os.path.join(cartella_dati(), "piste"))}), "application/json")
        elif p == "/api/confronto/indice":      # q09: giri da scegliere dal telefono collegato al PC
            if in_pista_ora():
                self._invia(200, json.dumps({"occupato": True}), "application/json")
            else:
                self._invia(200, json.dumps({"piste": confronto.indice_giri(tracce_giri(), giri_di(gioco_da(self.path)))}), "application/json")
        elif p == "/api/confronto/giri":
            if in_pista_ora():
                self._invia(200, json.dumps({"occupato": True}), "application/json")
                return True
            auto, pista = unquote((q.get("auto") or [""])[0]), unquote((q.get("pista") or [""])[0])
            gioco = next((x["gioco"] for x in confronto.indice_giri(tracce_giri(), registro_stile().giri, 99) if x["auto"] == auto and x["pista"] == pista), "")
            self._invia(200, json.dumps(confronto.giri_da_scegliere(tracce_giri(), auto, pista, gioco, os.path.join(cartella_dati(), "piste"), _nome_auto(registro_stile().giri, auto), registro_stile().giri, _marche_di(auto, pista)),
                                        separators=(",", ":")), "application/json")
        elif p == "/api/confronto":
            if in_pista_ora():
                self._invia(200, json.dumps({"occupato": True}), "application/json")
                return True
            c = confronto.confronta(tracce_giri(), unquote((q.get("auto") or [""])[0]), unquote((q.get("pista") or [""])[0]),
                                    (q.get("a") or [""])[0], (q.get("b") or [""])[0], os.path.join(cartella_dati(), "piste"))
            self._invia(200, json.dumps({"confronto": c}, separators=(",", ":")), "application/json")
        else:
            return False
        return True

    def _rete_post(self):
        if self.path == "/api/m/vista":
            try:
                c = self._corpo_json()
                v = _vista.cambia(c if isinstance(c, dict) else {}, da="pc" if self.locale else "tel")
                self._invia(200, json.dumps(v), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/m/appunti":       # g03: un tocco su un appunto: fatto, togli, tieni/scarta, scegli la curva
            try:
                self._invia(200, json.dumps(appunti_azione(self._corpo_json())), "application/json")
            except Exception:
                scrivi_log("appunti: tocco non riuscito: " + traceback.format_exc().splitlines()[-1])
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/m/tasto":       # s02: telecomando
            try:
                c = self._corpo_json()
                self._invia(200, json.dumps(telecomando_tasto(str((c or {}).get("codice") or "")), ensure_ascii=False), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path in ("/api/m/piano", "/api/m/calendario"):      # u01: dal telefono a casa: preferenze e nuove voci (lezione, gara)
            try:
                c = self._corpo_json() if int(self.headers.get("Content-Length") or 0) <= 4000 else {}
                c = c if isinstance(c, dict) else {}
                if self.path == "/api/m/piano":
                    if isinstance(c.get("prefs"), dict):
                        piano.salva_prefs(cartella_dati(), c["prefs"])
                elif c.get("azione") == "aggiungi":
                    voce_dal_telefono(c)
                elif c.get("azione") == "togli":
                    calendario.togli(cartella_dati(), c.get("id"))
                self._invia(200, json.dumps(piano_dati(giochi.normalizza(c.get("gioco"))), ensure_ascii=False, separators=(",", ":")), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/m/uso":
            try:
                c = self._corpo_json() if int(self.headers.get("Content-Length") or 0) <= 20000 else {}
                self._invia(200, json.dumps({"ok": registra_uso(c)}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/m/diag":      # f02: il motivo vero di un errore di schermata va nel registro (una riga, senza dati personali)
            try:
                c = self._corpo_json() if int(self.headers.get("Content-Length") or 0) <= 2000 else {}
                t = " ".join(str(c.get("t") or "").split())[:300]
                if t:
                    scrivi_log("schermata: " + t)
                self._invia(200, json.dumps({"ok": bool(t)}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path in ("/api/m/guida_schermo", "/api/guida/schermo"):      # q30: una lettura dello schermo, solo se richiesta
            try:
                c = self._corpo_json() if int(self.headers.get("Content-Length") or 0) <= 2000 else {}
                self._invia(200, json.dumps(guida_schermo_dati(str((c or {}).get("gioco") or "")), ensure_ascii=False), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "motivo": "errore", "testo": "Non riesco a guardare lo schermo adesso."}), "application/json")
        elif self.path == "/api/m/rete" and self.locale:
            try:
                c = self._corpo_json()
                imp = carica_impostazioni()
                if "attiva" in c:
                    imp["rete_attiva"] = bool(c["attiva"])
                if c.get("nuova_chiave"):
                    imp["rete_chiave"] = rete.nuova_chiave()
                salva_impostazioni(imp)
                _chiave_cache.clear()
                if c.get("attiva") is False:
                    ferma_rete()
                else:
                    avvia_rete()
                self._invia(200, json.dumps(info_rete()), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        else:
            return False
        return True

    def do_GET(self):
        if _aggiornando[0]:
            if self.path.startswith("/api/stato"):
                self._invia(200, json.dumps({"aggiornando": True}), "application/json")
            else:
                self._invia(200, SPLASH.replace("__V__", str(_aggiornando[0])), "text/html")
            return
        _ultima_richiesta[0] = time.time()
        try:
            if ".js?v=" in self.path:      # f02: gli script della pagina hanno ?v=VERSIONE (niente vecchie copie in memoria): il file e' lo stesso
                self.path = self.path.split("?", 1)[0]
            if self._rete_get():
                return
            if self.path in ("/", "/index.html"):
                with open(percorso_web("index.html"), "r", encoding="utf-8") as fh:
                    self._invia(200, fh.read().replace("__VERSIONE__", VERSIONE).replace("__VOLANTE_TABELLA__", mappa_volante.tabella_html()).replace("__VOLANTE__", mappa_volante.scheda_html(scorciatoie.html())), "text/html")
            elif self.path == "/manifest.webmanifest":
                self._invia(200, json.dumps(MANIFEST), "application/manifest+json")
            elif self.path == "/sw.js":
                self._invia(200, SW_MINIMO, "text/javascript")
            elif self.path == "/icona-192.png":
                self._invia_file("icona-192.png", "image/png")
            elif self.path == "/icona-512.png":
                self._invia_file("icona-512.png", "image/png")
            elif self.path == "/favicon.ico":
                self._invia_file("icona.ico", "image/x-icon")
            elif self.path.startswith("/api/lmu-stato"):
                self._invia(200, json.dumps({"prova": _lmu_reg, "dati": lmu_dati()}), "application/json")
            elif self.path.startswith("/api/stato"):
                d = _lettore.stato()
                if "classifica" in d:            # b01: la classifica completa resta nel programma; alla finestra e al telefono ne arriva il numero
                    d = dict(d)
                    d["classifica_n"] = len(d.pop("classifica") or [])
                d["versione"] = VERSIONE
                d["invio_configurato"] = bool(carica_impostazioni().get("gh_token"))
                d["claude_configurato"] = bool(chiave_ai())
                d["motore"] = claude_api.motore_attivo()
                d["gemini_configurato"] = bool(carica_impostazioni().get("gemini_key"))
                d["costo_api"] = costo_mese()
                if d.get("collegato"):
                    d["delta_ms"] = tracce_giri().delta_live(d)
                    d["blocco_ruota"] = (["ant_sx", "ant_dx", "post_sx", "post_dx"][_blocco["ruota"]]
                                         if _blocco["ruota"] is not None and time.time() - _blocco["t"] < 2.5 else None)
                    cons = consumo_per_giro(d.get("auto"), d.get("pista"))
                    d["consumo_giro"] = cons
                    d["passo_storico_ms"] = passo_storico(d.get("auto"), d.get("pista"))
                    d["avviso_setup"] = dict(_AVVISO_SETUP)
                    d["giri_stimati"] = round((d.get("carburante") or 0) / cons, 1) if cons else None
                    d["giro_attuale_ms"] = round(tracce_giri().trascorso_ms())
                    d["consiglio_guida"] = tracce_giri().consiglio
                    try:
                        k = (d.get("auto"), d.get("pista"), int(time.time() // 3))
                        if _cache_box.get("k") != k:
                            mt = tracce_giri().carica(d.get("auto"), d.get("pista")).get("migliore")
                            _cache_box.update(k=k, v=circuito.info_box(os.path.join(cartella_dati(), "piste"), d.get("pista"), d.get("auto"), mt))
                        d["box_info"] = _cache_box.get("v")
                    except Exception:
                        d["box_info"] = None
                d["radio_coach"] = misure().msg
                d["staccate"] = misure().staccate(d.get("auto"), d.get("pista")) if d.get("collegato") else None
                d["radio_fine"] = misure().fine
                d["annuncio"] = box_squadra().annuncio
                d["benzina_sessione"] = box_squadra().benzina_msg      # q28b
                d["prepost"] = prepost_stato(d)      # q29b: checklist, riassunto a voce, giro guidato offerto
                d["radio_avviso"] = _avvisi.msg
                try:
                    if "radio_livello" not in carica_impostazioni() and not _regia_iniz[0]:
                        _regia_iniz[0] = True            # prima volta: parte dal livello che Otto aveva già scelto («parla meno/di più»)
                        _regia.imposta_da_tutor(tutor_dati().livello())
                    for ev in _spontanea.valuta(d):      # k03: gli avvisi spontanei (benzina, bandiere, distacchi in gara, giro migliore vero, minuti)
                        _regia.proponi(ev)
                    _regia.tick(d)                      # r01: al massimo un avviso, nel momento giusto
                    _avanza_percorso(d)      # s02: run plan; al box l'ingegnere dice cosa fa il prossimo run
                except Exception:
                    scrivi_log(traceback.format_exc())
                d["radio_regia"] = _regia.msg
                d["radio_livello"] = _regia.livello
                _campiona_prove(d)      # y01: copia di pochi numeri gia' letti (al massimo ogni 2 secondi)
                d["silenzioso"] = silenzioso()
                d["lezione"] = _lezione.stato()
                d["funzioni"] = funzioni()
                d["radio_ai"] = bool(chiave_radio())
                d["ptt"] = _ptt.premuto
                d["ptt_n"] = _radio.n
                d["ptt_tasto"] = _ptt.tasto
                d["ptt_visti"] = _ptt.ultimi
                d["ptt_diag"] = _ptt.diagnostica()
                d["gioco_aperto"] = gioco_aperto()
                d["nota_giochi"] = nota_giochi()
                if not d["gioco_aperto"] and lmu_aperto():
                    d["gioco_aperto"] = "Le Mans Ultimate"
                    try:
                        d["lmu_problema"] = None if d.get("collegato") else _lmu.problema()
                    except Exception:
                        d["lmu_problema"] = None
                try:
                    d["richieste_aperte"] = len(richieste_aperte())
                    d["f1_problema"] = _lettore.f1.problema()
                except Exception:
                    d["richieste_aperte"] = 0
                    d["f1_problema"] = None
                d["scorciatoie"] = dict(_scorciatoie.conta)
                d["tastiera_attiva"] = _scorciatoie.attiva
                d["ultimi_tasti"] = _tasti.riepilogo()
                d["tele"] = dict(_tastiera.conta)
                d["tele_acceso"] = _tastiera.acceso()
                d["tasti"] = dict(_ptt.azioni)
                d["tasti_conta"] = dict(_ptt.conta)
                d["tasti_assegna"] = _ptt.assegna
                if _ptt.assegnato:
                    imp = carica_impostazioni()
                    imp["tasti_azioni"] = dict(_ptt.azioni)
                    salva_impostazioni(imp)
                    _ptt.assegnato = None
                self._invia(200, json.dumps(d), "application/json")
            elif self.path.startswith("/api/ptt-rilascio"):
                fine = time.time() + 15      # risponde appena il tasto viene lasciato, senza aspettare il giro successivo
                while _ptt.premuto and time.time() < fine:
                    time.sleep(0.01)
                self._invia(200, json.dumps({"premuto": _ptt.premuto}), "application/json")
            elif self.path.startswith("/api/lezione-testo"):
                from urllib.parse import parse_qs, urlparse
                nome = (parse_qs(urlparse(self.path).query).get("nome") or [""])[0][:60]
                self._invia(200, json.dumps({"righe": lezione.righe_con_giri(cartella_dati(), nome, registro_stile().giri) or []}), "application/json")
            elif self.path.startswith("/api/lezione"):
                self._invia(200, json.dumps(vista_lezioni()), "application/json")
            elif self.path.startswith("/api/garage"):
                verifica_prove.RACCOLTA.garage_usato()
                self._invia(200, json.dumps(dati_garage()), "application/json")
            elif self.path.startswith("/api/dafare"):
                self._invia(200, json.dumps(vista_squadra(gioco_da(self.path))), "application/json")
            elif self.path.startswith("/api/allenamento"):
                g = gioco_da(self.path) or carriera.LMU
                self._invia(200, json.dumps(allenamento.per_telefono(cartella_dati(), g, giri_di(g), _punto_debole())), "application/json")
            elif self.path.startswith("/api/adesso"):
                from urllib.parse import parse_qs, urlparse
                self._invia(200, json.dumps(adesso((parse_qs(urlparse(self.path).query).get("g") or [""])[0][:40])), "application/json")
            elif self.path in ("/app.css", "/app.js", "/voce.js", "/corso.js", "/allenamento.js", "/carriera.js", "/dafare.js", "/confronto-pc.js", "/telefono-pc.js", "/silenzioso.js", "/tutor.js", "/lezione.js", "/migliora.js", "/cruscotto.js", "/prepost.js", "/guida.js", "/sessgioco.js", "/sessione.js", "/pistapc.js", "/scuola.js", "/piano.js", "/garage.js", "/barra.js"):
                self._invia_web(self.path[1:])
            elif self.path.startswith("/api/mappe?"):
                from urllib.parse import unquote
                a = unquote(self.path.split("auto=")[1].split("&")[0]) if "auto=" in self.path else ""
                self._invia(200, json.dumps({"mappe": mappe.leggi(cartella_dati(), a) if a else None}), "application/json")
            elif self.path.startswith("/api/pista?"):
                from urllib.parse import unquote
                nome = unquote(self.path.split("nome=")[1].split("&")[0]) if "nome=" in self.path else ""
                t = circuito.carica_tracciato(nome, os.path.join(cartella_dati(), "piste"))
                bx = circuito.carica_box(os.path.join(cartella_dati(), "piste"), nome)
                if t and bx and bx.get("x"):
                    t = dict(t, box={"x": bx["x"], "z": bx["z"]})
                if t:
                    t = dict(t, **curve_ufficiali.per_json(t))
                self._invia(200, json.dumps({"pista": t}), "application/json")
            elif self.path.startswith("/api/sessioni-gioco"):
                # q29c: ogni sessione di gioco e' una riga (quando, pista, auto, giri, miglior giro)
                el = [sessioni_gioco.riga_sessione(s) for s in sessioni_gioco.divide_sessioni(giri_completi(gioco_da(self.path)))[:60]]
                self._invia(200, json.dumps({"sessioni": el}), "application/json")
            elif self.path.startswith("/api/sessione-gioco?"):
                from urllib.parse import parse_qs, urlparse
                try:
                    sid = int(parse_qs(urlparse(self.path).query).get("id", ["-1"])[0])
                except Exception:
                    sid = -1
                s = next((x for x in sessioni_gioco.divide_sessioni(giri_completi()) if x and (x[0].get("ts") or 0) == sid), None)
                self._invia(200, json.dumps({"sessione": sessioni_gioco.dettaglio(s, sessioni_gioco.settori_di_tracce(tracce_giri())) if s else None}), "application/json")
            elif self.path.startswith("/api/sessioni"):
                el = elenco_sessioni(giri_di(gioco_da(self.path)))[:50]
                for x in el:      # q17: livello rispetto alla community (solo Le Mans Ultimate, solo se l'abbinamento e' sicuro)
                    lv = livelli.livello(cartella_dati(), x["pista"], x.get("classe"), x["auto"], x.get("miglior_ms")) if str(x["pista"]).startswith("lmu_") else None
                    if lv:
                        x["livello"] = lv
                self._invia(200, json.dumps({"sessioni": el}), "application/json")
            elif self.path.startswith("/api/sessione?"):
                from urllib.parse import parse_qs, urlparse
                q = parse_qs(urlparse(self.path).query)
                try:
                    sid = int(q.get("id", ["-1"])[0])
                except Exception:
                    sid = -1
                det = dettaglio_sessione(sessioni_gioco.arricchisci(registro_stile().giri, misure().giri), sid, registro_stile().profilo())
                if det:
                    lv = livelli.livello(cartella_dati(), det["pista"], det.get("classe"), det["auto"], det.get("miglior_ms")) if str(det["pista"]).startswith("lmu_") else None
                    if lv:
                        det["livello"] = lv
                    sess = tutte_le_sessioni(registro_stile().giri)
                    cur = next((x for x in sess if (x[0].get("ts") or 0) == sid), [])
                    prec = next((x for x in sess if x and x[0]["auto"] == det["auto"] and x[0]["pista"] == det["pista"]
                                 and (x[0].get("ts") or 0) < sid), [])
                    det["confronto"] = tracce.confronto_sessione(tracce_giri(), det["auto"], det["pista"], cur, prec)
                    det["giri_confronto"] = tracce.lista_giri(tracce_giri(), det["auto"], det["pista"])
                    det["riferimenti"] = tracce.lista_riferimenti(tracce_giri(), det["auto"], det["pista"])
                    for dg, lap in zip(det.get("dettaglio_giri") or [], cur):
                        tr_ = tracce._traccia_di(tracce_giri(), det["auto"], det["pista"], lap)
                        dg["k"] = tracce.chiave_giro(tr_) if tr_ else None
                    if q.get("a") and q.get("b"):
                        sc = tracce.confronto_giri(tracce_giri(), det["auto"], det["pista"], q["a"][0], q["b"][0])
                        if sc:
                            det["confronto"] = sc
                    det["blocchi_pos"] = [{"giro": x.get("giro"), "pos": b.get("pos"), "ruota": b["ruota"]}
                                          for x in cur for b in x.get("blocchi", []) if b.get("pos") is not None]
                    det["quaderno"] = [x for x in carica_quaderno() if x.get("auto") == det["auto"] and x.get("pista") == det["pista"]][-6:]
                self._invia(200, json.dumps({"sessione": det}), "application/json")
            elif self.path == "/api/motore-voce":
                self._invia(200, json.dumps({"motore": motore_voce(), "chiave": bool(carica_impostazioni().get("gemini_key")),
                                             "misure": _orus.misure()}), "application/json")
            elif self.path.startswith("/api/voce"):
                from urllib.parse import parse_qs, urlparse
                b = sintetizza_voce((parse_qs(urlparse(self.path).query).get("t") or [""])[0])
                if b:
                    self.send_response(200)
                    self.send_header("Content-Type", "audio/wav")
                    self.send_header("Content-Length", str(len(b)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(b)
                else:
                    self._invia(404, "{}", "application/json")
            elif self.path.startswith("/api/report"):
                self._invia(200, json.dumps({"report": crea_report(registro_stile().giri, None, registro_stile().profilo())}), "application/json")
            elif self.path.startswith("/api/obiettivo"):
                try:
                    st = _lettore.stato()
                    gq = gioco_da(self.path)
                    if gq and st.get("gioco") != gq:
                        st = {}
                    o = obiettivi.stato(cartella_dati(), giri_di(gq), st.get("auto"), st.get("pista"), _perdita_tratto(st.get("auto"), st.get("pista"))) if st.get("auto") else None
                    if o is None:
                        g = giri_di(gq)
                        if g:
                            o = obiettivi.stato(cartella_dati(), g, g[-1]["auto"], g[-1]["pista"], _perdita_tratto(g[-1]["auto"], g[-1]["pista"]))
                    self._invia(200, json.dumps({"ok": True, "obiettivo": o}), "application/json")
                except Exception:
                    scrivi_log(traceback.format_exc())
                    self._invia(200, json.dumps({"ok": False, "obiettivo": None}), "application/json")
            elif self.path.startswith("/api/community"):
                try:
                    gq = gioco_da(self.path)
                    g = giri_di(gq)
                    st = _lettore.stato()
                    auto, pista = (st.get("auto"), st.get("pista")) if not gq or st.get("gioco") == gq else (None, None)
                    if (not auto or not pista) and g:
                        auto, pista = g[-1]["auto"], g[-1]["pista"]
                    mio = min([x["tempo_ms"] for x in g if x.get("auto") == auto and x.get("pista") == pista and x.get("tempo_ms")] or [0]) or None
                    self._invia(200, json.dumps({"ok": True, "auto": auto, "pista": pista, "mio_ms": mio,
                                                 "community": community.stato(cartella_dati(), auto, pista, mio)}), "application/json")
                except Exception:
                    scrivi_log(traceback.format_exc())
                    self._invia(200, json.dumps({"ok": False}), "application/json")
            elif self.path.startswith("/api/eventi"):
                try:
                    if in_pista_ora():
                        self._invia(200, json.dumps({"ok": True, "occupato": True, "online": True, "eventi": []}), "application/json")
                    else:
                        cons = []
                        ok, ev = gare_tutte(forza="forza=1" in self.path, consigli=cons)
                        gq = gioco_da(self.path)
                        self._invia(200, json.dumps({"ok": True, "online": ok, "gioco": gq, "eventi": [e for e in ev if not gq or e["gioco"] == gq],
                                                     "consigli": [e for e in cons if not gq or e["gioco"] == gq]}), "application/json")
                except Exception:
                    scrivi_log(traceback.format_exc())
                    self._invia(200, json.dumps({"ok": False, "eventi": []}), "application/json")
            elif self.path.startswith("/api/calendario"):
                self._invia(200, json.dumps({"ok": True, "voci": voci_calendario(gioco_da(self.path))}), "application/json")
            elif self.path.startswith("/api/simgrid"):
                self._invia(200, json.dumps(dict(simgrid_stato(), ok=True)), "application/json")
            elif self.path.startswith("/api/gcal"):      # q25: solo sul PC (la porta del telefono non lo conosce)
                self._invia(200, json.dumps(dict(gcal_stato(), ok=True)), "application/json")
            elif self.path == "/api/tutor":
                self._invia(200, json.dumps(dict(tutor_dati().stato(), ok=True)), "application/json")
            elif self.path.startswith("/api/giro_guidato"):      # q29b: giro guidato (pista=...&auto=... oppure quella del gioco acceso)
                from urllib.parse import parse_qs, urlparse
                q = parse_qs(urlparse(self.path).query)
                st = _lettore.stato()
                pista = (q.get("pista") or [""])[0] or st.get("pista") or next((g.get("pista") for g in reversed(misure().giri) if g.get("pista")), "")
                auto = (q.get("auto") or [""])[0] or (st.get("auto") if st.get("pista") == pista else "") or None
                r = giro_guidato_dati(pista, auto, st.get("nome_pista") if st.get("pista") == pista else "", st.get("gioco") or "") if pista else {"ok": False, "motivo": "Apri il gioco su una pista, oppure scegli una pista tra quelle già guidate."}
                r["piste"] = sorted({(g.get("pista"), g.get("nome_pista") or g.get("pista")) for g in misure().giri if g.get("pista")}, key=lambda x: str(x[1]))[:60]
                self._invia(200, json.dumps(r, ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/guida/prima"):      # q30: dove cliccare prima di collegarti alla gara online
                from urllib.parse import parse_qs, urlparse
                q = parse_qs(urlparse(self.path).query)
                self._invia(200, json.dumps(guida_prima_dati((q.get("gioco") or [""])[0]), ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/guida/faq"):      # q30: tutor di Simapex (risposte fisse)
                from urllib.parse import parse_qs, urlparse
                q = parse_qs(urlparse(self.path).query)
                self._invia(200, json.dumps(guida_faq_dati((q.get("q") or [""])[0][:300], (q.get("tel") or ["0"])[0] == "1"), ensure_ascii=False), "application/json")
            elif self.path == "/api/obiettivi_tempo":      # q29b
                self._invia(200, json.dumps({"ok": True, "obiettivi": obiettivi_tempo_dati()}, ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/prepost"):      # q29b: tutto in una volta, per la pagina «Prima e dopo» (?forza=1: la checklist anche se la gara e' lontana)
                st = dict(_lettore.stato())
                r = dict(prepost_stato(st), ok=True, obiettivi=obiettivi_tempo_dati())
                if "forza=1" in self.path:
                    try:
                        r["checklist"] = checklist_ora(st, r.get("livello") or "normale", forza=True)
                    except Exception:
                        r["checklist"] = None
                self._invia(200, json.dumps(r, ensure_ascii=False), "application/json")
            elif self.path == "/api/migliora":      # q29: «L'ingegnere migliora» (solo numeri e conteggi, nessuna frase)
                self._invia(200, json.dumps(dict(impara.migliora(tutor_dati().imparato()), ok=True, ricordi=memoria_dati().riepilogo())), "application/json")
            elif self.path.startswith("/api/coach"):
                try:
                    g = giri_di(gioco_da(self.path))
                    sess = ultima_sessione(g) if g else []
                    seg = None
                    if sess:
                        try:
                            c = tracce.confronto_sessione(tracce_giri(), sess[0]["auto"], sess[0]["pista"], sess, [])
                            seg = ((c or {}).get("rif") or {}).get("record", {}).get("segmenti")
                        except Exception:
                            seg = None
                    cm = community.tempo_da_raggiungere(cartella_dati(), sess[0]["auto"], sess[0]["pista"]) if sess else None
                    self._invia(200, json.dumps({"ok": True, "coach": coach.riepilogo(sess, seg, cm["mediana_ms"] if cm else None)}), "application/json")
                except Exception:
                    scrivi_log(traceback.format_exc())
                    self._invia(200, json.dumps({"ok": False, "coach": None}), "application/json")
            elif self.path.startswith("/api/programma"):
                self._invia(200, json.dumps(programma_sessione(self.path)), "application/json")
            elif self.path.startswith("/api/scuola"):      # t01: scuola a 5 gradini, punteggi e focus (?g=gioco)
                self._invia(200, json.dumps(scuola_dati(gioco_da(self.path)), ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/debriefing"):      # s03: i 3 punti dell'ultima sessione
                self._invia(200, json.dumps(debriefing_dati(), ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/foglio"):      # s01: foglio di lavoro (?minuti=30|60|90&g=gioco&d=AAAA-MM-GG per un allenamento del calendario)
                from urllib.parse import parse_qs, urlparse
                q = parse_qs(urlparse(self.path).query)
                self._invia(200, json.dumps(foglio_dati((q.get("minuti") or ["60"])[0], (q.get("g") or [""])[0], (q.get("d") or [""])[0]), ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/piano"):      # u01: calendario dinamico (?g=gioco)
                self._invia(200, json.dumps(piano_dati(gioco_da(self.path)), ensure_ascii=False), "application/json")
            elif self.path.startswith("/api/assegnati"):
                self._invia(200, json.dumps({"ok": True, "assegnati": carica_impostazioni().get("assegnati", {})}), "application/json")
            elif self.path.startswith("/api/richieste"):
                d = carica_richieste()
                ap = richieste_aperte(d)
                if time.time() - d.get("t", 0) > 60:      # le risposte date dal telefono arrivano qui al giro dopo, senza far aspettare
                    aggiorna_richieste_dopo()
                self._invia(200, json.dumps({"ok": True, "aperte": ap, "tutte": richieste_tutte(d), "fatte": len(d["risposte"])}), "application/json")
            elif self.path.startswith("/api/comandi"):
                try:
                    cart = comandi.cartella_controlli()
                    if not cart:
                        self._invia(200, json.dumps({"ok": False, "errore": "Non trovo i comandi di ACC su questo PC."}), "application/json")
                    else:
                        d = comandi._leggi(os.path.join(cart, "controls.json"))
                        tasti = dict(_ptt.azioni)
                        if _ptt.tasto and _ptt.tasto < 1000:
                            tasti["radio"] = _ptt.tasto
                        r = comandi.analizza(d, tasti)
                        r.update({"ok": True, "copie": comandi.copie(cartella_dati()), "acc_aperto": gioco_aperto() == "ACC"})
                        self._invia(200, json.dumps(r), "application/json")
                except Exception:
                    scrivi_log(traceback.format_exc())
                    self._invia(200, json.dumps({"ok": False, "errore": "Non riesco a leggere i comandi."}), "application/json")
            elif self.path.startswith("/api/aggiornamenti"):
                try:
                    r = invio.controlla_aggiornamenti(VERSIONE)
                except Exception:
                    r = {"disponibile": False}
                self._invia(200, json.dumps(r), "application/json")
            elif self.path.startswith("/api/assistente"):
                try:
                    st = _lettore.f1.stato()
                    if st.get("collegato") and st.get("setup_f1"):
                        qq = carica_quaderno()
                        mod = False
                        for v in qq:
                            if v.get("f1") and not v.get("ts_applicato") and v.get("auto") == st.get("auto") and v.get("pista") == st.get("pista") \
                                    and assistente_f1.applicato(v, st["setup_f1"]):
                                v["ts_applicato"] = int(time.time())
                                mod = True
                        if mod:
                            salva_quaderno(qq)
                except Exception:
                    scrivi_log(traceback.format_exc())
                aggiorna_esiti()
                self._invia(200, json.dumps({"gomme": riepilogo_gomme(), "quaderno": giochi.filtra(carica_quaderno(), gioco_da(self.path))[-8:], "stile": registro_stile().profilo(), "giri_registrati": len(registro_stile().giri)}), "application/json")
            elif self.path.startswith("/api/setup"):
                gq = gioco_da(self.path)
                d = elenco_setup() if gq in ("", giochi.ACC) else {"cartella": None, "file": []}       # i file di setup li ha solo ACC
                self._invia(200, json.dumps(d), "application/json")
            else:
                self._invia(404, "non trovato", "text/plain")
        except Exception:
            scrivi_log(traceback.format_exc())
            self._invia(500, "errore", "text/plain")

    def do_POST(self):
        _ultima_richiesta[0] = time.time()
        if self._rete_post():
            return
        if self.path == "/api/chiudi":
            self._invia(200, "{}", "application/json")
            _fermati.set()
        elif self.path == "/api/giochi-visto":
            giochi.segna_vista(cartella_dati())
            classi.segna_vista(cartella_dati())
            _nota_giochi.update(t=time.time(), v="")
            _cache_consulta["t"] = 0.0
            self._invia(200, json.dumps({"ok": True}), "application/json")
        elif self.path == "/api/chiave":
            try:
                d = self._corpo_json()
                t = str(d.get("token", "")).strip()
                if not t:
                    self._invia(400, json.dumps({"ok": False, "errore": "La chiave è vuota."}), "application/json")
                    return
                imp = carica_impostazioni()
                imp["gh_token"] = t
                imp.setdefault("gh_repo", invio.DEPOSITO_PREDEFINITO)
                salva_impostazioni(imp)
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(500, json.dumps({"ok": False, "errore": "Non sono riuscito a salvare la chiave."}), "application/json")
        elif self.path == "/api/claude-chiave":
            try:
                t = str(self._corpo_json().get("chiave", "")).strip()
                if not t.startswith("sk-ant-"):
                    self._invia(200, json.dumps({"ok": False, "errore": "Quella non sembra la chiave giusta: deve iniziare con sk-ant-"}), "application/json")
                    return
                imp = carica_impostazioni()
                imp["claude_key"] = t
                salva_impostazioni(imp)
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a salvare la chiave."}), "application/json")
        elif self.path == "/api/gemini-chiave":
            try:
                t = str(self._corpo_json().get("chiave", "")).strip()
                if not t:
                    self._invia(200, json.dumps({"ok": False, "errore": "Incolla prima la chiave."}), "application/json")
                    return   # nessun controllo sul formato: lo dice Google con la Prova
                imp = carica_impostazioni()
                imp["gemini_key"] = t        # resta solo su questo PC; il motore NON cambia da solo
                salva_impostazioni(imp)      # salvata comunque: il Salva non si blocca mai
                ok_p, msg_p = claude_api.prova_gemini(t, imp.get("gemini_modello"))
                self._invia(200, json.dumps({"ok": True, "prova_ok": ok_p, "prova": msg_p}), "application/json")
            except Exception:
                scrivi_log("gemini: salvataggio chiave non riuscito")   # mai la chiave nel registro
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a salvare la chiave."}), "application/json")
        elif self.path == "/api/motore":
            try:
                m = str(self._corpo_json().get("motore", "claude"))
                imp = carica_impostazioni()
                if m == "gemini" and not imp.get("gemini_key"):
                    self._invia(200, json.dumps({"ok": False, "errore": "Prima incolla e salva la chiave Gemini."}), "application/json")
                    return
                imp["motore"] = "gemini" if m == "gemini" else "claude"
                salva_impostazioni(imp)
                self._invia(200, json.dumps({"ok": True, "motore": imp["motore"]}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a cambiare."}), "application/json")
        elif self.path == "/api/lezione":
            try:
                on = bool(self._corpo_json().get("on"))
                st = _lezione.avvia() if on else _lezione.ferma()
                scrivi_log("registra lezione " + ("accesa" if on else "spenta") + ((" (" + st.get("errore") + ")") if st.get("errore") else ""))
                self._invia(200, json.dumps(dict(vista_lezioni(), stato=st)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito."}), "application/json")
        elif self.path == "/api/lezione-cancella-audio":
            try:
                ok = lezione.cancella_audio(cartella_dati(), str(self._corpo_json().get("nome") or ""))
                scrivi_log("lezione: audio cancellato su richiesta" if ok else "lezione: nessun audio da cancellare")
                self._invia(200, json.dumps(dict(vista_lezioni(), ok=ok)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/lezione-riprova":
            try:
                _lez_lavoro.update(errore="", prossima=0, saltate={})
                self._invia(200, json.dumps(vista_lezioni()), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/motore-voce":
            try:
                m = self._corpo_json().get("motore")
                imposta_motore_voce(m)
                self._invia(200, json.dumps({"ok": m in voce_orus.MOTORI, "motore": motore_voce()}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/silenzioso":
            try:
                corpo = self._corpo_json()
                on = bool(corpo.get("on"))
                imp = carica_impostazioni()
                imp["silenzioso"] = on
                salva_impostazioni(imp)
                era = bool(_silenzio[0])
                _silenzio[0] = on
                if on != era and not corpo.get("avvio"):      # f02: nel registro solo quando Otto lo cambia davvero
                    scrivi_log("modalità silenziosa " + ("accesa" if on else "spenta"))
                self._invia(200, json.dumps({"ok": True, "on": on}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/ptt":
            try:
                n = int(self._corpo_json().get("tasto", 0))
                n = n if (0 <= n <= 32 or 1008 <= n <= 1255) else 0
                imp = carica_impostazioni()
                imp["ptt_tasto"] = n
                salva_impostazioni(imp)
                _ptt.tasto = n
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False, "errore": "Numero non valido."}), "application/json")
        elif self.path.startswith("/api/tutor/"):
            try:
                c = self._corpo_json()
                a = self.path[len("/api/tutor/"):]
                T = tutor_dati()
                if a == "livello":
                    ok = T.imposta_livello(c.get("livello"))
                    if ok:
                        _regia.imposta_da_tutor(c.get("livello"))      # r01: meno/normale = essenziale, più = coach
                    self._invia(200, json.dumps({"ok": ok, "livello": T.livello()}), "application/json")
                elif a == "giudizio":
                    v = T.giudica(c.get("frase"), c.get("giudizio"), c.get("chiave"), tutor_momento(c.get("momento")))
                    self._invia(200, json.dumps({"ok": bool(v), "corte": T.corte()}), "application/json")
                elif a == "non-capita":
                    T.non_capita(c.get("testo"), tutor_momento(c.get("momento")), c.get("perche"))
                    self._invia(200, json.dumps({"ok": True}), "application/json")
                elif a == "setup-guida":
                    self._invia(200, json.dumps(tutor_setup_guida(c)), "application/json")
                else:
                    self._invia(404, json.dumps({"ok": False}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/radio-ai":
            self._radio_ai()
        elif self.path == "/api/radio-ai-misura":
            try:
                radio_ai_misura(self._corpo_json())
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/micro":
            try:
                esito = self._corpo_json().get("esito")
                _radio.esito(esito)
                if esito == "niente":
                    radio_sentito_niente()
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/radio-evento":
            try:
                c = self._corpo_json()
                ok = regia_radio.dalla_finestra_ok(c) and _regia.proponi(c)      # k03: dalla finestra solo spotter e promesse; il resto lo decide il programma
                self._invia(200, json.dumps({"ok": ok, "livello": _regia.livello}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/radio-livello":
            try:
                ok = _regia.imposta_livello(self._corpo_json().get("livello"))
                self._invia(200, json.dumps({"ok": ok, "livello": _regia.livello}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/radio-risposta":
            try:
                c = self._corpo_json()
                r = radio_risposta(c.get("codice") if c.get("codice") in risposte_radio.CODICI else None,
                                   str(c.get("testo") or "")[:300] or None, da=str(c.get("da") or "tasto")[:12])
                self._invia(200, json.dumps(r, ensure_ascii=False), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/radio-detto":
            try:
                radio_detto(self._corpo_json().get("testo"))
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/tasti-interruttore":
            try:
                on = bool(self._corpo_json().get("on"))
                self._invia(200, json.dumps({"ok": True, "attiva": _scorciatoie.imposta(on)}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/tasti":
            try:
                c = self._corpo_json()
                a = c.get("azione")
                if c.get("togli") and a in ptt.Ptt.AZIONI:
                    _ptt.azioni.pop(a, None)
                    imp = carica_impostazioni()
                    imp["tasti_azioni"] = dict(_ptt.azioni)
                    salva_impostazioni(imp)
                    _ptt.assegna = None
                elif a in ptt.Ptt.AZIONI:
                    _ptt.assegna = a
                else:
                    _ptt.assegna = None
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/community":
            try:
                d = self._corpo_json()
                auto, pista = str(d.get("auto") or ""), str(d.get("pista") or "")
                if d.get("url"):
                    r = community.leggi_da_url(str(d["url"]))
                    if not r:
                        self._invia(200, json.dumps({"ok": False, "errore": "Nella pagina non trovo abbastanza tempi."}), "application/json")
                        return
                    community.salva(cartella_dati(), auto, pista, r["primo_ms"], r["mediana_ms"], r["ultimo_ms"], "pagina")
                else:
                    community.salva(cartella_dati(), auto, pista, d["primo_ms"], d["mediana_ms"], d["ultimo_ms"])
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non riesco a salvare."}), "application/json")
        elif self.path == "/api/simgrid":        # q19: collega / scollega il calendario personale SimGrid. Il link resta solo nelle impostazioni del PC
            try:
                d = self._corpo_json()
                imp = carica_impostazioni()
                if d.get("scollega"):
                    imp.pop("simgrid_ical", None)
                    salva_impostazioni(imp)
                    simgrid_cal.scollega(cartella_dati())
                    self._invia(200, json.dumps(dict(simgrid_stato(), ok=True)), "application/json")
                    return
                link = simgrid_cal.normalizza_link(d.get("link"))
                if not link:
                    self._invia(200, json.dumps({"ok": False, "errore": "Quello non sembra il link del calendario di SimGrid: deve iniziare con https:// (o webcal://) e venire da thesimgrid.com."}), "application/json")
                    return
                r = simgrid_cal.aggiorna(cartella_dati(), link, forza=True)      # prima si prova: si salva solo un link che funziona
                if not r["ok"]:
                    simgrid_cal.scollega(cartella_dati())
                    self._invia(200, json.dumps({"ok": False, "errore": r["errore"] or "Non riesco a leggere quel calendario."}), "application/json")
                    return
                imp["simgrid_ical"] = link
                salva_impostazioni(imp)
                _cache_telefono["t"] = 0         # il telefono rivede subito il Calendario
                self._invia(200, json.dumps(dict(simgrid_stato(), ok=True)), "application/json")
            except Exception:
                scrivi_log("simgrid: salvataggio non riuscito")      # niente traceback: potrebbe contenere il link
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a collegare SimGrid."}), "application/json")
        elif self.path == "/api/gcal":        # q25: collega il Google Calendar di Otto con un suo script. Chiave e indirizzo restano solo nelle impostazioni del PC
            try:
                d = self._corpo_json()
                imp = carica_impostazioni()
                a = d.get("azione")
                if a == "scollega":
                    for k in ("gcal_url", "gcal_chiave"):
                        imp.pop(k, None)
                    salva_impostazioni(imp)
                    self._invia(200, json.dumps(dict(gcal_stato(), ok=True)), "application/json")
                elif a == "prepara":
                    if not imp.get("gcal_chiave"):
                        imp["gcal_chiave"] = calendario_google.nuova_chiave()
                        salva_impostazioni(imp)
                    self._invia(200, json.dumps({"ok": True, "script": calendario_google.script_testo(imp["gcal_chiave"])}), "application/json")
                elif a == "collega":
                    url = calendario_google.url_valido(d.get("url"))
                    if not url or not imp.get("gcal_chiave"):
                        self._invia(200, json.dumps({"ok": False, "errore": "Quello non sembra l'indirizzo dello script: inizia con https://script.google.com/macros/s/ e finisce con /exec."}), "application/json")
                        return
                    if in_pista_ora():
                        self._invia(200, json.dumps({"ok": False, "errore": "Sei in pista: lo collego ai box, per non pesare sul gioco."}), "application/json")
                        return
                    r = calendario_google.prova(cartella_dati(), url, imp["gcal_chiave"])
                    if not r["ok"]:
                        self._invia(200, json.dumps({"ok": False, "errore": r["errore"]}), "application/json")
                        return
                    imp["gcal_url"] = url
                    salva_impostazioni(imp)
                    calendario_google.salva(cartella_dati(), {})
                    threading.Thread(target=lambda: gcal_sincronizza(True), daemon=True).start()
                    self._invia(200, json.dumps(dict(gcal_stato(), ok=True)), "application/json")
                elif a == "ora":
                    threading.Thread(target=lambda: gcal_sincronizza(True), daemon=True).start()
                    self._invia(200, json.dumps(dict(gcal_stato(), ok=True)), "application/json")
                else:
                    self._invia(200, json.dumps({"ok": False}), "application/json")
            except Exception:
                scrivi_log("calendario Google: collegamento non riuscito")      # niente traceback: potrebbe contenere l'indirizzo
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a collegare Google Calendar."}), "application/json")
        elif self.path == "/api/gara-link":      # q22: «Incolla link gara» (PC e telefono a casa): legge la pagina pubblica della gara. Mai in pista.
            try:
                d = self._corpo_json()
                if d.get("togli"):
                    gare_condivise.togli(cartella_dati(), re.sub(r"\D", "", str(d.get("togli")))[:12])
                    _cache_telefono["t"] = 0
                    self._invia(200, json.dumps({"ok": True}), "application/json")
                elif in_pista_ora():
                    self._invia(200, json.dumps({"ok": False, "errore": "Sei in pista: aggiungo la gara ai box, per non pesare sul gioco."}), "application/json")
                else:
                    r = gare_condivise.aggiungi(cartella_dati(), [d.get("link"), d.get("testo"), d.get("titolo")])
                    scrivi_log("gara aggiunta col link: %s" % (("ok, %s (%d gare)" % (r.get("nome"), r.get("gare", 0))) if r["ok"] else "no, " + str(r.get("errore"))))
                    if r["ok"]:
                        _cache_telefono["t"] = 0
                        _gare_online_da_rimandare()
                    self._invia(200, json.dumps(r), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito ad aggiungere la gara."}), "application/json")
        elif self.path == "/api/iscrizione":     # q18: «sono iscritto» a una gara online (SimGrid mostra gli iscritti solo a chi ha fatto il login)
            try:
                d = self._corpo_json()
                gare_giochi.segna_iscritto(cartella_dati(), re.sub(r"\D", "", str(d.get("id", "")))[:12], bool(d.get("si")))
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/piano":      # u01: giorni e orari preferiti
            try:
                d = self._corpo_json()
                if isinstance(d, dict) and isinstance(d.get("prefs"), dict):
                    piano.salva_prefs(cartella_dati(), d["prefs"])
                self._invia(200, json.dumps(piano_dati(giochi.normalizza((d or {}).get("gioco"))), ensure_ascii=False), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/calendario":
            try:
                d = self._corpo_json()
                a = d.get("azione")
                if a == "aggiungi":
                    calendario.aggiungi(cartella_dati(), d["quando"], d["titolo"], d.get("tipo", "sessione"), d.get("online", False), d.get("nota", ""),
                                        giochi.normalizza(d.get("gioco")) or giochi.LMU)
                elif a == "togli":
                    calendario.togli(cartella_dati(), d["id"])
                elif a == "fatto":
                    calendario.segna_fatto(cartella_dati(), d["id"])
                elif a == "proponi":
                    gq = giochi.normalizza(d.get("gioco"))
                    g = giri_di(gq)
                    auto, pista = (g[-1]["auto"], g[-1]["pista"]) if g else (None, None)
                    o = obiettivi.stato(cartella_dati(), g, auto, pista, _perdita_tratto(auto, pista)) if g else None
                    calendario.proponi_prossima(cartella_dati(), auto, pista, (o or {}).get("testo", "") if isinstance(o, dict) else "", gioco=gq or giochi.LMU)
                self._invia(200, json.dumps({"ok": True, "voci": voci_calendario(giochi.normalizza(d.get("gioco")))}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/autorizza-limite":
            _AUTORIZZATE["n"] = 1
            self._invia(200, json.dumps({"ok": True}), "application/json")
        elif self.path == "/api/comandi-copia":
            try:
                n = comandi.salva_copia(cartella_dati())
                self._invia(200, json.dumps({"ok": True, "nuova": bool(n)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/comandi-ripristina":
            try:
                d = self._corpo_json()
                r = comandi.ripristina(cartella_dati(), str(d.get("copia", "")), gioco_aperto() == "ACC")
                if r.get("ok"):
                    scrivi_log("comandi ACC ripristinati da " + str(d.get("copia")))
                self._invia(200, json.dumps(r), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Non riesco a ripristinare."}), "application/json")
        elif self.path == "/api/lmu-verifica":
            lmu_verifica()
            self._invia(200, json.dumps({"ok": True}), "application/json")
        elif self.path == "/api/f1-libera":
            try:
                ok = bool(_lettore.f1.libera_porta())
                self._invia(200, json.dumps({"ok": ok}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/pressioni-ora":
            try:
                r = auto_pressioni(True)
                self._invia(200, json.dumps({"ok": True, "esito": r or "nulla", "testo": _AVVISO_SETUP["testo"]}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/ingegnere":
            try:
                k = chiave_ai()
                c = self._corpo_json()
                if not k:
                    self._invia(200, json.dumps({"ok": False, "errore": "Prima collega Claude (chiave API) nelle Impostazioni."}), "application/json")
                else:
                    dd = c.get("dati") if isinstance(c.get("dati"), dict) else {}
                    try:      # q29: cosa Otto ha detto altre volte su questa auto e pista
                        info = {x: dd.get(x) for x in ("gioco", "auto", "pista", "nome_pista")}
                        memo = memoria_dati().per_radio(info, box_squadra().passi_di(info), tutor_dati().livello()) if dd.get("collegato") else []
                    except Exception:
                        memo = []
                    r = ingegnere.rispondi(k, c.get("domanda"), dd, bool(c.get("piano")), setup_lmu=c.get("modo") == "setup_lmu",
                                           storia=c.get("storia"), momento=c.get("momento") if c.get("momento") in ("pista", "box") else None, memoria=memo)
                    self._invia(200, json.dumps({"ok": True, "risposta": r}), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Errore interno: riprova."}), "application/json")
        elif self.path == "/api/mappe/cerca":
            try:
                k = chiave_ai()
                a = str(self._corpo_json().get("auto", ""))[:80]
                if not k:
                    self._invia(200, json.dumps({"ok": False, "errore": "Prima collega Claude (chiave API) nelle Impostazioni."}), "application/json")
                elif not a:
                    self._invia(200, json.dumps({"ok": False, "errore": "Non so ancora con che auto sei: entra in pista."}), "application/json")
                else:
                    r = mappe.cerca(k, cartella_dati(), a, log=scrivi_log)
                    self._invia(200, json.dumps({"ok": True, "mappe": r}), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Claude ha risposto in un formato che non capisco: riprova."}), "application/json")
        elif self.path == "/api/claude-prova":
            try:
                k = chiave_ai()
                if not k:
                    self._invia(200, json.dumps({"ok": False, "errore": "Manca la chiave."}), "application/json")
                    return
                testo, uso = claude_api.chiedi(k, "Rispondi in italiano con una sola frase breve: sei pronto ad aiutare un pilota di simulatori a sistemare il setup?", claude_api.MODELLO_PROVA, max_token=60)
                self._invia(200, json.dumps({"ok": True, "risposta": testo, "token": uso}), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Errore imprevisto."}), "application/json")
        elif self.path == "/api/assistente/proponi":
            try:
                imp = carica_impostazioni()
                d = self._corpo_json()
                if not chiave_ai(imp) and d.get("modo") != "pressioni":
                    self._invia(200, json.dumps({"ok": False, "errore": "Prima collega Claude (chiave API)."}), "application/json")
                    return
                cartella, f = _percorso_setup(str(d.get("file", "")))
                if not f:
                    self._invia(200, json.dumps({"ok": False, "errore": "Non trovo quel setup."}), "application/json")
                    return
                percorso = os.path.join(cartella, f["auto"], f["pista"], f["nome"])
                with open(percorso, "r", encoding="utf-8-sig") as fh:
                    setup = json.load(fh)
                q = [x for x in carica_quaderno() if x.get("auto") == f["auto"] and x.get("pista") == f["pista"]][-5:]
                base = d.get("modo") == "base"
                if d.get("modo") == "pressioni":
                    sess = ultima_sessione(registro_stile().giri, f["auto"], f["pista"])
                    ris = pressioni.proposta(sess, None)
                    ris["modifiche"], ris["scartate"] = assistente.valida_modifiche(setup, ris["modifiche"], True)
                else:
                    giri_auto = [x for x in registro_stile().giri if x["auto"] == f["auto"]]
                    ris = assistente.proponi(chiave_ai(imp), setup, str(d.get("sensazioni", ""))[:2000],
                                             riepilogo_gomme(), q, f["auto"], f["pista"], base=base,
                                             stile=registro_stile().profilo(f["auto"], f["pista"]), log=scrivi_log,
                                             extra=pressioni.info_per_claude(giri_auto))
                nuovo_nome = None
                if ris["modifiche"]:
                    nuovo = assistente.applica(setup, ris["modifiche"])
                    nuovo_nome = assistente.nome_nuovo_file(os.path.dirname(percorso), f["nome"])
                    tmp = os.path.join(os.path.dirname(percorso), nuovo_nome + ".tmp")
                    with open(tmp, "w", encoding="utf-8") as fh:
                        json.dump(nuovo, fh, indent=4)
                    os.replace(tmp, os.path.join(os.path.dirname(percorso), nuovo_nome))
                    voce = {"id": int(time.time()), "ora": time.strftime("%Y-%m-%d %H:%M"), "auto": f["auto"],
                            "pista": f["pista"], "da": f["nome"], "nuovo": nuovo_nome,
                            "sensazioni": str(d.get("sensazioni", ""))[:500], "problema": ris["problema"],
                            "modifiche": [{"parametro": assistente.nome_leggibile(m["percorso"]), "click": m["click"],
                                           "motivo": m["motivo"]} for m in ris["modifiche"]], "esito": None}
                    qq = carica_quaderno()
                    qq.append(voce)
                    salva_quaderno(qq[-200:])
                    ris["id"] = voce["id"]
                for m in ris["modifiche"]:
                    m["nome"] = assistente.nome_leggibile(m["percorso"])
                ris["nuovo_file"] = nuovo_nome
                ris["ok"] = True
                self._invia(200, json.dumps(ris), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Errore imprevisto nell'assistente."}), "application/json")
        elif self.path == "/api/assistente/f1":
            try:
                imp = carica_impostazioni()
                d = self._corpo_json()
                if not chiave_ai(imp):
                    self._invia(200, json.dumps({"ok": False, "errore": "Prima collega Claude (chiave API)."}), "application/json")
                    return
                st = _lettore.f1.stato()
                if not st.get("collegato") or not st.get("setup_f1"):
                    self._invia(200, json.dumps({"ok": False, "errore": "Non vedo ancora il tuo setup: apri F1 25, entra in pista (o ai box) e riprova."}), "application/json")
                    return
                base = d.get("modo") == "base"
                q = [x for x in carica_quaderno() if x.get("auto") == st["auto"] and x.get("pista") == st["pista"]][-5:]
                giri_auto = [x for x in registro_stile().giri if x["auto"] == st["auto"]]
                ris = assistente_f1.proponi(chiave_ai(imp), st, str(d.get("sensazioni", ""))[:2000], riepilogo_gomme(), q,
                                            registro_stile().profilo(st["auto"], st["pista"]), base=base, log=scrivi_log,
                                            extra=None)
                if ris["modifiche"]:
                    qq = carica_quaderno()
                    n = 1 + sum(1 for x in qq if x.get("f1"))
                    voce = {"id": int(time.time()), "ora": time.strftime("%Y-%m-%d %H:%M"), "auto": st["auto"], "pista": st["pista"],
                            "da": "Setup attuale in F1", "nuovo": "Modifiche F1 n. %d" % n, "f1": True,
                            "sensazioni": str(d.get("sensazioni", ""))[:500], "problema": ris["problema"], "modifiche": ris["modifiche"],
                            "esito": None}
                    qq.append(voce)
                    salva_quaderno(qq[-200:])
                    ris["id"] = voce["id"]
                    ris["nuovo_nome"] = voce["nuovo"]
                ris["ok"] = True
                self._invia(200, json.dumps(ris), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Errore imprevisto nell'assistente."}), "application/json")
        elif self.path == "/api/dafare":
            try:
                x = self._corpo_json()
                azione = x.get("azione")
                sq = box_squadra()
                gx = giochi.normalizza(x.get("g"))
                v = vista_squadra(gx)
                if gx and not v.get("vuoto"):
                    sq.scegli_ultima(gx)      # i comandi agiscono sul lavoro del gioco scelto, non su quello di un altro
                if azione == "partenza" and not v.get("vuoto"):
                    sq.partenza(v["info"])
                elif azione == "sentito":
                    sq.sentito(x.get("id"))
                elif azione == "spuntato":
                    sq.spuntato()
                elif azione == "analizza":
                    sq.analizza_adesso()
                elif azione in ("fatto", "salta"):
                    r = sq.conferma(azione == "fatto")
                    if r:
                        corso.salva_setup(cartella_dati(), r["gioco"], r["nome"])
                self._invia(200, json.dumps(dict(vista_squadra(gx), ok=True)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/allenamento":
            try:
                x = self._corpo_json()
                g = giochi.normalizza(str(x.get("g") or "")[:40]) or carriera.LMU
                allenamento.scegli(cartella_dati(), g, str(x.get("tema") or "")[:20], giri_di(g), punto_debole=_punto_debole())
                self._invia(200, json.dumps(dict(allenamento.per_telefono(cartella_dati(), g, giri_di(g), _punto_debole()), ok=True)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/carriera":
            try:
                x = self._corpo_json()
                g = str(x.get("g") or "")[:40]
                live = _lettore.stato()
                if not g and live.get("collegato") and live.get("gioco"):
                    g = live["gioco"]
                gioco = g if g in carriera.GIOCHI else carriera.LMU
                carriera.azione(cartella_dati(), gioco, list(misure().giri), x.get("azione"), x.get("valore"),
                                corso.nome_setup(cartella_dati(), gioco), live=live)
                self._invia(200, json.dumps(dict(adesso(g), ok=True)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path in ("/api/corso", "/api/setup-nome", "/api/commento"):
            try:
                x = self._corpo_json()
                if self.path == "/api/corso":
                    corso.muovi(cartella_dati(), list(misure().giri), x.get("verso"), x.get("lezione"))
                elif self.path == "/api/setup-nome":
                    corso.salva_setup(cartella_dati(), x.get("gioco"), x.get("nome") or "")
                else:
                    corso.aggiungi_commento(cartella_dati(), x.get("testo"), x.get("contesto"))
                self._invia(200, json.dumps(dict(adesso(str(x.get("g") or "")[:40]), ok=True)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/funzione":
            try:
                d = self._corpo_json()
                imp = carica_impostazioni()
                f = dict(imp.get("funzioni") or {})
                fid = str(d.get("id", ""))[:40]
                if fid:
                    x = dict(f.get(fid) or funzioni().get(fid) or {})
                    if "s" in d and d["s"] in ("ok", "ko", None):
                        x["s"] = d["s"]
                    if "n" in d:
                        x["n"] = str(d["n"])[:3000]
                    f[fid] = x
                    imp["funzioni"] = f
                    salva_impostazioni(imp)
                self._invia(200, json.dumps({"ok": True, "funzioni": funzioni()}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/assistente/esito":
            try:
                d = self._corpo_json()
                qq = carica_quaderno()
                for x in qq:
                    if x.get("id") == d.get("id") and d.get("esito") in ("meglio", "uguale", "peggio"):
                        x["esito"] = d["esito"]
                        x["esito_auto"] = False
                salva_quaderno(qq)
                self._invia(200, json.dumps({"ok": True}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False, "errore": "Non sono riuscito a salvare."}), "application/json")
        elif self.path == "/api/assegnati":
            try:
                x = self._corpo_json()
                with _assegnati_lock:
                    imp = carica_impostazioni()
                    imp["assegnati"] = mappa_volante.segna_assegnato(imp.get("assegnati"), x.get("gioco"), x.get("comando"), bool(x.get("fatto")))
                    salva_impostazioni(imp)
                self._invia(200, json.dumps({"ok": True, "assegnati": imp["assegnati"]}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path in ("/api/cruscotto", "/api/m/cruscotto"):
            try:
                d = cruscotto.applica(cartella_dati(), self._corpo_json() if int(self.headers.get("Content-Length") or 0) <= 20000 else None)
                if d is None:
                    self._invia(400, json.dumps({"ok": False}), "application/json")
                else:
                    if not self.locale:
                        _vista.cambia({"aggiorna": 1}, da="tel")      # il PC rilegge la scelta fatta dal telefono
                    self._invia(200, json.dumps(dict(d, ok=True)), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(400, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/rotazioni":
            try:
                x = self._corpo_json()
                pista = str(x.get("pista") or "").strip()
                if not pista:
                    raise ValueError("pista")
                d = rotazioni.imposta(cartella_dati(), pista, x.get("g"))
                _rot_online["cambiate"] = True      # va online al prossimo giro del ciclo (mai mentre si guida)
                self._invia(200, json.dumps(d, ensure_ascii=False), "application/json")
            except Exception:
                self._invia(400, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/richieste/risposta":
            try:
                x = self._corpo_json()
                if x.get("esito") not in ESITI_RICHIESTE:
                    raise ValueError("esito")
                gia = None
                with _rich_lock:
                    d = carica_richieste()
                    rid = str(x.get("id"))
                    if rid in d["risposte"]:          # già risposta (anche dal telefono): mai due risposte diverse
                        gia = _risposta_breve(rid, d["risposte"][rid])
                    elif any(r["id"] == rid for r in d["lista"]):
                        d["risposte"][rid] = {"esito": x["esito"], "testo": str(x.get("testo") or "").strip()[:200],
                                              "ora": time.strftime("%Y-%m-%d %H:%M:%S"), "da": "telefono" if not self.locale else "pc",
                                              "inviata": False, "versione": VERSIONE, "dati": _senza_classifica(_lettore.stato()),
                                              "lmu": _senza_classifica(lmu_dati()), "lmu_diag": _lmu.diag()}
                        salva_richieste(d)
                if not gia:
                    aggiorna_richieste_dopo()         # va online subito, in sottofondo
                self._invia(200, json.dumps({"ok": not gia, "gia": gia, "aperte": len(richieste_aperte()), "tutte": richieste_tutte()}), "application/json")
            except Exception:
                self._invia(200, json.dumps({"ok": False}), "application/json")
        elif self.path == "/api/invia":
            try:
                imp = carica_impostazioni()
                if not imp.get("gh_token"):
                    self._invia(200, json.dumps({"ok": False, "errore": "Manca la chiave di accesso."}), "application/json")
                    return
                pacchetto = self._corpo_json()
                automatico = bool(pacchetto.pop("automatico", False))
                pacchetto["versione_programma"] = VERSIONE
                try:
                    pacchetto["richieste_risposte"] = carica_richieste()["risposte"]
                except Exception:
                    pass
                diag = {"versione": VERSIONE, "ora": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "stato_attuale": _lettore.stato(), "f1": getattr(getattr(_lettore, "f1", None), "diag", lambda: None)(), "setup": elenco_setup(), "setup_contenuto": contenuti_setup(), "stile": registro_stile().profilo(), "giri_registrati": len(registro_stile().giri), "funzioni": funzioni(), "mappe": mappe.leggi(cartella_dati(), _lettore.stato().get("auto") or ""), "report": crea_report(registro_stile().giri, None, registro_stile().profilo()), "sessioni": elenco_sessioni(registro_stile().giri)[:20], "dettaglio_sessioni": [dettaglio_sessione(registro_stile().giri, x["id"], None) for x in elenco_sessioni(registro_stile().giri)[:3]], "log": coda_log(), "radio_numeri": dialoghi.analizza(conversazioni.leggi(_file_radio("radio_ai.jsonl"))), "radio_analisi": dict(_analisi_radio), "gemini_configurato": bool(chiave_radio()), "radio": {"tasto": _ptt.tasto, "ultimi_premuti": _ptt.ultimi, "volante": _ptt.diagnostica(), "microfono": _radio.info}, "tasti_registro": _tasti.coda(), "simapex_amministratore": registro_tasti.simapex_amministratore(), "carriera": carriera.carica(cartella_dati()), "giri_coach": [dict(x, frenate=len(x.get("frenate") or [])) for x in misure().giri[-60:]]}
                ora = invio.invia_risultati(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], pacchetto, diag, automatico)
                self._invia(200, json.dumps({"ok": True, "ora": ora}), "application/json")
            except RuntimeError as e:
                self._invia(200, json.dumps({"ok": False, "errore": str(e)}), "application/json")
            except Exception:
                scrivi_log(traceback.format_exc())
                self._invia(200, json.dumps({"ok": False, "errore": "Errore imprevisto durante l'invio."}), "application/json")
        else:
            self._invia(404, "non trovato", "text/plain")


class GestoreRete(Gestore):
    """La porta del telefono: stessa logica di quella del PC, ma solo da indirizzi di casa, con la chiave,
    e solo per le richieste che servono al telefono (niente chiusura, chiavi, copie dei comandi)."""
    locale = False
    LIBERI = ("/m", "/m/", "/m/manifest.json", "/m/icona-192.png", "/m/icona-512.png", "/api/m/ping", "/confronto.js", "/m/confronto.js", "/pista3.js", "/m/pista3.js", "/mese.js", "/m/mese.js", "/carburante.js", "/m/carburante.js", "/appunti-ui.js", "/m/appunti-ui.js", "/favicon.ico")
    GET_OK = ("/api/stato", "/api/adesso", "/api/dafare", "/api/sessioni", "/api/sessione", "/api/pista", "/api/setup", "/api/assistente",
              "/api/coach", "/api/garage", "/api/programma", "/api/m/", "/api/confronto", "/api/richieste", "/api/rotazioni", "/api/allenamento", "/api/simgrid")
    POST_OK = ("/api/carriera", "/api/dafare", "/api/setup-nome", "/api/commento", "/api/corso", "/api/ingegnere", "/api/assistente/proponi",
               "/api/assistente/f1", "/api/assistente/esito", "/api/m/vista", "/api/m/uso", "/api/m/diag", "/api/m/tasto", "/api/m/appunti", "/api/m/cruscotto", "/api/m/piano", "/api/m/calendario", "/api/richieste/risposta", "/api/rotazioni", "/api/allenamento", "/api/simgrid", "/api/gara-link")

    def _controlla(self, metodo):
        from urllib.parse import parse_qs, urlparse
        ip = self.client_address[0]
        if not rete.indirizzo_di_casa(ip):
            self._invia(403, "solo rete di casa", "text/plain")
            return False
        if _limite_rete.bloccato(ip):
            self._invia(429, "troppi tentativi", "text/plain")
            return False
        u = urlparse(self.path)
        if metodo == "POST":
            o = self.headers.get("Origin")
            if o and o.split("://", 1)[-1] != (self.headers.get("Host") or ""):
                self._invia(403, "origine non valida", "text/plain")
                return False
        if metodo == "GET" and u.path in self.LIBERI:
            return True
        q = parse_qs(u.query)
        ricevuta = self.headers.get("X-Simapex") or (q.get("t") or [""])[0]
        if not rete.chiave_valida(chiave_rete(), ricevuta):
            if ricevuta:      # conta solo chi prova una chiave sbagliata, non una richiesta senza chiave del browser
                _limite_rete.sbagliato(ip)
            self._invia(401, json.dumps({"errore": "chiave"}), "application/json")
            return False
        if "t" in q:       # la chiave non deve restare nell'indirizzo che il resto del programma legge
            import re
            self.path = re.sub(r"([?&])t=[^&]*&?", r"\1", self.path).rstrip("?&")
        ok = self.GET_OK if metodo == "GET" else self.POST_OK
        if not (u.path in ok if metodo == "POST" else any(u.path == x or u.path.startswith(x) for x in ok)):
            self._invia(403, "non permesso", "text/plain")
            return False
        if metodo == "POST" and u.path.startswith("/api/m/") and u.path not in ("/api/m/vista", "/api/m/uso", "/api/m/diag", "/api/m/tasto", "/api/m/appunti", "/api/m/cruscotto", "/api/m/piano", "/api/m/calendario"):
            self._invia(403, "non permesso", "text/plain")
            return False
        if ip not in _rete["visti"]:
            scrivi_log("telefono: collegato (%s)" % ip)      # 0.84.1: si vede nella diagnostica se il telefono arriva al PC
        _rete["visti"][ip] = time.time()
        return True

    def do_GET(self):
        if self._controlla("GET"):
            Gestore.do_GET(self)

    def do_POST(self):
        if self._controlla("POST"):
            Gestore.do_POST(self)


_USO_APP = ("simapex", "simapex-comando")


def pulisci_uso(c):
    """Contatori d'uso del telefono (d03): solo nomi fissi brevi e numeri, mai testi. None se non validi."""
    import re
    if not isinstance(c, dict):
        return None
    app, giorno, dati = c.get("app"), str(c.get("giorno") or ""), c.get("dati")
    if app not in _USO_APP or not re.match(r"^\d{4}-\d{2}-\d{2}$", giorno) or not isinstance(dati, dict):
        return None
    nome = re.compile(r"^[a-z0-9_-]{1,24}$")
    numero = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e9
    out = {}
    for cat in ("s", "t", "ms", "ok", "ko", "err"):
        v = dati.get(cat)
        out[cat] = {k: int(n) for k, n in list(v.items())[:60] if nome.match(str(k)) and numero(n)} if isinstance(v, dict) else {}
    tc = dati.get("tocchi") if isinstance(dati.get("tocchi"), dict) else {}
    out["tocchi"] = {k: [int(v[0]), int(v[1])] for k, v in list(tc.items())[:60]
                     if nome.match(str(k)) and isinstance(v, list) and len(v) == 2 and all(numero(x) for x in v)}
    return {"app": app, "v": re.sub(r"[^0-9.]", "", str(c.get("v") or ""))[:12], "giorno": giorno, "dati": out}


def registra_uso(c):
    """Manda i contatori di un giorno al deposito dati (uso/<app>-<giorno>.json), in sottofondo. False = il telefono li tiene e riprova."""
    p = pulisci_uso(c)
    imp = carica_impostazioni()
    if not p or not imp.get("gh_token"):
        return False

    def lavoro():
        try:
            invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], "uso/%s-%s.json" % (p["app"], p["giorno"]),
                              json.dumps(p, separators=(",", ":")), "uso telefono %s %s" % (p["app"], p["giorno"]))
        except Exception:
            scrivi_log(traceback.format_exc())
    threading.Thread(target=lavoro, daemon=True).start()
    return True


def _invio_consulta(imp, ultimo):
    """Pacchetto «da consultare» al deposito dati: solo se cambia e mai mentre si guida."""
    try:
        if in_pista_ora():
            return
        d = consulta_ora()
        if not d or not d.get("piste"):
            return
        conf = json.dumps({k: v for k, v in d.items() if k != "aggiornato"}, sort_keys=True, separators=(",", ":"))
        if conf == ultimo[0]:
            return
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], "pc/consulta.json",
                          json.dumps(d, ensure_ascii=False, separators=(",", ":")), "consulta " + time.strftime("%Y-%m-%d_%H%M"))
        ultimo[0] = conf
    except Exception as e:
        scrivi_log("consulta: invio non riuscito (%s)" % e)


def _nome_auto(giri, auto):
    """Il nome bello dell'auto (es. «Ferrari 296 GT3») dai giri registrati, per la classifica del telefono."""
    return next((x.get("nome_auto") for x in reversed(giri or []) if x.get("auto") == auto and x.get("nome_auto")), "")


def _invio_giri(imp, fatti, subito=False, solo=None):
    """q09: i giri da scegliere e confrontare dal telefono, anche fuori casa (pc/giri/). Solo i file cambiati,
    al massimo 3 per giro del ciclo, e mai mentre si guida.
    i01: con subito=True (thread a parte, bassa priorita') non guarda se si guida e non ha il limite di 3;
    solo=(auto, pista) manda solo il file di quella pista (piu' l'indice)."""
    try:
        repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"]
        tr, giri = tracce_giri(), registro_stile().giri
        indice = confronto.indice_giri(tr, giri)
        scritti = 0
        for x in indice:
            if solo and (x["auto"], x["pista"]) != tuple(solo):
                continue
            if not subito and (in_pista_ora() or scritti >= 3):
                return
            try:
                m = os.path.getmtime(tr._file(x["auto"], x["pista"]))
            except OSError:
                continue
            if fatti.get(x["file"]) == m:
                continue
            d = confronto.giri_da_scegliere(tr, x["auto"], x["pista"], x["gioco"], os.path.join(cartella_dati(), "piste"), _nome_auto(giri, x["auto"]), giri, _marche_di(x["auto"], x["pista"]))
            if invio.carica_se_diverso(repo, tok, "pc/giri/" + x["file"], json.dumps(d, separators=(",", ":")),
                                       "giri " + x["file"] + " " + time.strftime("%Y-%m-%d_%H%M"), veloce=subito):
                scritti += 1
            fatti[x["file"]] = m
        if subito or not in_pista_ora():
            testo = json.dumps({"piste": indice}, ensure_ascii=False, separators=(",", ":"))
            if fatti.get("indice") != testo:
                invio.carica_se_diverso(repo, tok, "pc/giri/indice.json", testo, "giri: indice " + time.strftime("%Y-%m-%d_%H%M"), veloce=subito)
                fatti["indice"] = testo
    except Exception as e:
        scrivi_log("giri per il telefono: invio non riuscito (%s)" % e)
        if subito:
            raise


OGNI_GIRO_SUBITO = 60       # i01: al massimo un invio dei giri ogni 60 secondi, anche col gioco aperto e in pista
TEMPO_MAX_INVIO = 20        # i01: un invio che non finisce in 20 secondi viene lasciato indietro, il resto va avanti
_giri_mandati = {}          # file giri gia' mandati (il ciclo normale e quello veloce lo condividono)
_giri_veloci = {"firma": None, "t": 0.0, "errori": 0, "ultimo_ms": None}


def _con_tempo_max(f, secondi=None):
    """i01: esegue f in un thread a bassa priorita' e aspetta al massimo `secondi`. True = finito (anche con errore: lo scrive nel registro),
    False = ancora in corso (resta indietro da solo, nessun altro invio resta bloccato)."""
    esito = {"errore": None}
    secondi = TEMPO_MAX_INVIO if secondi is None else secondi

    def corpo():
        invio.priorita_bassa()
        try:
            f()
        except Exception as e:
            esito["errore"] = e
    th = threading.Thread(target=corpo, daemon=True, name="sx-invio-giri")
    th.start()
    th.join(secondi)
    if th.is_alive():
        return False
    if esito["errore"] is not None:
        raise esito["errore"]
    return True


def _firma_giri():
    """Cambia a ogni giro finito (giri del registro + ultimo giro). Costa quasi niente."""
    g = registro_stile().giri
    return (len(g), (g[-1].get("ts") if g else None), (g[-1].get("tempo_ms") if g else None))


def _giro_in_uso():
    """auto e pista dell'ultimo giro registrato (la pista in uso)."""
    g = registro_stile().giri
    return (g[-1].get("auto"), g[-1].get("pista")) if g and g[-1].get("auto") and g[-1].get("pista") else None


def _invio_giri_subito_passo(imp, ora=None):
    """i01: un passo del thread veloce. Se c'e' un giro nuovo e sono passati 60 s dall'ultimo invio, manda il file giri della pista
    in uso e l'indice. Ritorna True se ha mandato (o provato). Mai un'eccezione fuori."""
    ora = time.time() if ora is None else ora
    if not imp.get("gh_token"):
        return False
    firma = _firma_giri()
    if firma == _giri_veloci["firma"] or ora - _giri_veloci["t"] < OGNI_GIRO_SUBITO:
        return False
    _giri_veloci["t"] = ora
    t0 = time.perf_counter()
    try:
        fine = _con_tempo_max(lambda: _invio_giri(imp, _giri_mandati, subito=True, solo=_giro_in_uso()))
    except Exception as e:
        fine = None
        _giri_veloci["errori"] += 1
        if _giri_veloci["errori"] in (1, 20):
            scrivi_log("giri subito: invio non riuscito (%s)" % e)
    if fine is False:
        scrivi_log("giri subito: invio oltre %d secondi, lasciato indietro" % TEMPO_MAX_INVIO)
    if fine:
        _giri_veloci["firma"] = firma
        _giri_veloci["errori"] = 0
    _giri_veloci["ultimo_ms"] = round((time.perf_counter() - t0) * 1000)
    return True


def _invio_giri_subito():
    """i01: thread separato a bassa priorita': a ogni giro finito (al massimo uno ogni 60 s) manda i giri della pista in uso, anche in gioco."""
    invio.priorita_bassa()
    _fermati.wait(10)
    while not _fermati.wait(5):
        try:
            _invio_giri_subito_passo(carica_impostazioni())
        except Exception as e:
            scrivi_log("giri subito: " + str(e))


def _recupero_avvio():
    """i01: all'avvio manda subito i giri rimasti indietro (anche di giorni fa), poi il riassunto per il telefono appena non si guida."""
    invio.priorita_bassa()
    if _fermati.wait(5):
        return
    fatto_giri = fatto_riass = False
    ultimo = [None]
    for _ in range(120):          # per al massimo ~1 ora, poi ci pensano i cicli normali
        try:
            imp = carica_impostazioni()
            if imp.get("gh_token"):
                if not fatto_giri:
                    fatto_giri = _con_tempo_max(lambda: _invio_giri(imp, _giri_mandati, subito=True), 60)
                if not fatto_riass and not in_pista_ora():
                    fatto_riass = _con_tempo_max(lambda: _invio_riassunto(imp, ultimo))
            else:
                return
        except Exception as e:
            scrivi_log("recupero all'avvio: invio non riuscito (%s)" % e)
        if fatto_giri and fatto_riass:
            scrivi_log("recupero all'avvio: giri e riassunto mandati")
            return
        if _fermati.wait(30):
            return


_rot_online = {"cambiate": True, "letto": 0.0}
OGNI_ROT = 600          # le rotazioni scelte dal telefono arrivano al PC entro 10 minuti (subito se cambiate sul PC)
_stato_gare = {}
CARTELLA_GARE_CONDIVISE = "pc/gare-condivise"        # il telefono ci scrive un file per ogni link condiviso (solo il link pubblico della gara)
ESITI_GARE_CONDIVISE = "pc/gare_condivise_esiti.json"   # cosa e' successo a ogni link, cosi' il telefono lo dice a Otto


def _gare_online_da_rimandare():
    """Le gare condivise sono cambiate: il prossimo giro manda subito l'elenco al telefono (senza aspettare i 30 minuti)."""
    _stato_gare["t"] = 0
    _stato_gare.pop("firma", None)
    _cache_telefono["t"] = 0


def _gare_dal_telefono(imp):
    """q22: legge i link di gare condivisi dal telefono (pc/gare-condivise/*.json), li aggiunge, scrive l'esito e cancella i file letti.
    Poi il controllo leggero degli orari (al massimo ogni 6 ore per campionato). Mai mentre si guida: chi chiama lo garantisce."""
    repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp.get("gh_token")
    try:
        if gare_condivise.aggiorna(cartella_dati()):
            _gare_online_da_rimandare()      # SimGrid ha cambiato date o piste
    except Exception:
        scrivi_log("gare condivise: controllo orari non riuscito")
    if not tok:
        return
    try:
        nomi = [n for n in invio.elenco_cartella(repo, tok, CARTELLA_GARE_CONDIVISE) if n.endswith(".json")]
    except Exception:
        return
    if not nomi:
        return
    esiti = []
    try:
        esiti = json.loads(invio.leggi_file(repo, tok, ESITI_GARE_CONDIVISE) or "[]")
        esiti = esiti if isinstance(esiti, list) else []
    except Exception:
        esiti = []
    for n in nomi[:10]:
        try:
            testo = invio.leggi_file(repo, tok, CARTELLA_GARE_CONDIVISE + "/" + n)
            d = json.loads(testo) if testo else {}
            r = gare_condivise.aggiungi(cartella_dati(), [d.get("link"), d.get("testo"), d.get("titolo")])
        except Exception:
            r = {"ok": False, "nome": "", "gare": 0, "errore": "Non sono riuscito a leggere quel link."}
        esiti.append({"file": n[:80], "ok": bool(r["ok"]), "nome": r.get("nome", ""), "gare": r.get("gare", 0), "errore": r.get("errore", ""), "ora": int(time.time())})
        if r["ok"]:
            _gare_online_da_rimandare()
        if r["errore"] and "internet" in r["errore"]:
            esiti.pop()       # senza rete si riprova al prossimo giro: il file resta
            continue
        invio.elimina_file(repo, tok, CARTELLA_GARE_CONDIVISE + "/" + n)
    invio.carica_file(repo, tok, ESITI_GARE_CONDIVISE, json.dumps(esiti[-12:], ensure_ascii=False), "gare condivise: esiti")


_canale = {"attesa": [], "lock": threading.Lock()}


def _esito_gara_condivisa(imp, esito):
    """q24: l'esito di una gara condivisa torna al telefono: per la buca delle lettere (subito, ovunque) e, se c'e' la chiave
    del PC, anche nel file degli esiti dei dati privati (lo legge il telefono con la sua chiave di lettura)."""
    try:
        canale_gare.pubblica(canale_gare.argomento(chiave_rete(), "esiti"), esito)
    except Exception:
        pass
    tok = (imp or {}).get("gh_token")
    if not tok:
        return
    repo = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO)
    try:
        esiti = json.loads(invio.leggi_file(repo, tok, ESITI_GARE_CONDIVISE) or "[]")
        esiti = esiti if isinstance(esiti, list) else []
    except Exception:
        esiti = []
    esiti.append({"file": esito["id"], "ok": esito["ok"], "nome": esito["nome"], "gare": esito["gare"], "errore": esito["errore"], "ora": esito["ora"]})
    try:
        invio.carica_file(repo, tok, ESITI_GARE_CONDIVISE, json.dumps(esiti[-12:], ensure_ascii=False), "gare condivise: esiti")
    except Exception:
        pass


def _canale_gare_lavora():
    """q24: legge le gare arrivate dalla buca delle lettere (mai in pista: restano in attesa). Ritorna quante ne ha chiuse."""
    fatte = 0
    with _canale["lock"]:
        while _canale["attesa"] and not in_pista_ora():
            m = _canale["attesa"][0]
            if canale_gare.gia_visto(cartella_dati(), m["id"]):
                _canale["attesa"].pop(0)
                continue
            try:
                r = gare_condivise.aggiungi(cartella_dati(), [m["link"]])
            except Exception:
                r = {"ok": False, "nome": "", "gare": 0, "errore": "Non sono riuscito a leggere quel link."}
            if r.get("errore") and "internet" in r["errore"]:
                break                          # senza rete si riprova al prossimo giro
            _canale["attesa"].pop(0)
            canale_gare.segna_visto(cartella_dati(), m["id"])
            if r["ok"]:
                _gare_online_da_rimandare()
            _esito_gara_condivisa(carica_impostazioni(), {"v": 1, "id": m["id"], "ok": bool(r["ok"]), "nome": r.get("nome", ""),
                                                          "gare": r.get("gare", 0), "errore": r.get("errore", ""), "ora": int(time.time())})
            fatte += 1
    return fatte


def _canale_gare_riga(riga):
    m = canale_gare.leggi_messaggio(riga)
    if not m:
        return
    with _canale["lock"]:
        if canale_gare.gia_visto(cartella_dati(), m["id"]) or any(x["id"] == m["id"] for x in _canale["attesa"]):
            return
        if len(_canale["attesa"]) < 20:
            _canale["attesa"].append(m)
    if not in_pista_ora():
        _canale_gare_lavora()


def _canale_gare_ascolto():
    """q24: sta in ascolto della buca delle lettere delle gare condivise (un filo, quasi nessun consumo); se cade, riprova."""
    attesa = 5
    while not _fermati.wait(attesa):
        attesa = 60
        try:
            chiave = chiave_rete()
            if not chiave:
                continue
            canale_gare.ascolta(canale_gare.argomento(chiave, "gare"), _canale_gare_riga, _fermati.is_set)
            attesa = 10
        except Exception:
            attesa = 60


OGNI_GARE = 1800        # le gare online per il telefono: al massimo ogni 30 minuti


def _invio_rotazioni(imp, ora=None):
    """q10: mette in pari la rotazione dei circuiti fra PC e telefono (pc/rotazioni.json). Mai mentre si guida."""
    ora = ora or time.time()
    if not _rot_online["cambiate"] and ora - _rot_online["letto"] < OGNI_ROT:
        return
    try:
        repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"]
        testo = invio.leggi_file(repo, tok, rotazioni.ONLINE)
        _, nuovo = rotazioni.sincronizza(cartella_dati(), testo)
        if nuovo is not None:
            invio.carica_file(repo, tok, rotazioni.ONLINE, nuovo, "rotazione circuiti " + time.strftime("%Y-%m-%d_%H%M"))
        _rot_online.update(cambiate=False, letto=ora)
    except Exception as e:
        _rot_online["letto"] = ora
        scrivi_log("rotazione circuiti: sincronizzazione non riuscita (%s)" % e)


def _invio_gare(imp, stato, ora=None):
    """q10: le gare online vanno nei dati privati (pc/gare.json), cosi il telefono le vede anche fuori casa e a PC spento.
    Si scrive solo se l'elenco cambia (o ogni 6 ore, per dire quando e' stato controllato); mai un elenco vuoto per errore di rete."""
    ora = ora or time.time()
    if ora - stato.get("t", 0) < OGNI_GARE:
        return
    stato["t"] = ora
    try:
        d = gare_ora()
        if d.get("occupato") or (not d.get("online") and not d.get("eventi")):
            return
        firma = json.dumps([d.get("eventi"), d.get("consigli")], sort_keys=True)
        if firma == stato.get("firma") and ora - stato.get("scritto", 0) < 6 * 3600:
            return
        testo = json.dumps({"aggiornato": int(ora), "online": bool(d.get("online")), "eventi": d.get("eventi") or [], "consigli": d.get("consigli") or []},
                           ensure_ascii=False, separators=(",", ":"))
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], "pc/gare.json", testo,
                          "gare online " + time.strftime("%Y-%m-%d_%H%M"))
        stato.update(firma=firma, scritto=ora)
    except Exception as e:
        scrivi_log("gare per il telefono: invio non riuscito (%s)" % e)


_stato_prepost = {}


def _invio_prepost(imp, stato):
    """q29b: giro guidato delle ultime piste, obiettivi di tempo e ultimo riassunto vanno nei dati privati (pc/prepost.json), cosi il telefono
    li legge anche fuori casa. Solo se cambiano; mai in pista. Nessuna frase di Otto: solo i numeri e i testi dell'ingegnere."""
    try:
        d = prepost_telefono()
        firma = json.dumps({k: v for k, v in d.items() if k != "aggiornato"}, sort_keys=True, ensure_ascii=False)
        if firma == stato.get("firma"):
            return
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], "pc/prepost.json",
                          json.dumps(d, ensure_ascii=False, separators=(",", ":")), "prima e dopo " + time.strftime("%Y-%m-%d_%H%M"))
        stato["firma"] = firma
    except Exception as e:
        scrivi_log("prima e dopo per il telefono: invio non riuscito (%s)" % e)


_stato_appunti = {}
FILE_APPUNTI_ONLINE = "pc/appunti.json"


def _invio_appunti(imp, stato):
    """g01: gli appunti detti a voce vanno nei dati privati (pc/appunti.json), come gli altri dati di Otto. Solo se cambiano; mai in pista.
    Il testo degli appunti non finisce mai nel registro: qui solo l'esito (quanti)."""
    try:
        try:
            appunti_dati().completa(registro_stile().giri)
        except Exception:
            pass
        d = appunti_dati().per_copia()
        if not d["appunti"]:
            return
        testo = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        if testo == stato.get("firma"):
            return
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], FILE_APPUNTI_ONLINE, testo,
                          "appunti " + time.strftime("%Y-%m-%d_%H%M"))
        stato["firma"] = testo
    except Exception as e:
        scrivi_log("appunti: copia online non riuscita (%s)" % e)


def _invio_livelli(imp, stato):
    """q17: la copia dei tempi della community va nei dati privati (pc/community_lmu.json), cosi il telefono la consulta anche fuori casa.
    Si scrive solo quando la copia e' nuova (al massimo una volta a settimana); mai mentre si guida."""
    try:
        d = livelli.carica(cartella_dati())
        if not d:
            return
        firma = "%s|%s" % (d.get("foglio"), d.get("scaricato"))
        if firma == stato.get("firma"):
            return
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], livelli.ONLINE,
                          json.dumps(livelli.per_schermo(cartella_dati()), ensure_ascii=False, separators=(",", ":")),
                          "tempi community " + time.strftime("%Y-%m-%d_%H%M"))
        stato["firma"] = firma
    except Exception as e:
        scrivi_log("tempi community per il telefono: invio non riuscito (%s)" % e)


def _aggiorna_livelli():
    """q17: controlla il foglio della community al massimo una volta a settimana (e lo riscarica solo se e' cambiato).
    Solo a PC fermo (mai con il gioco in pista); se la rete non c'e' resta l'ultima copia e Simapex non si accorge di niente."""
    if _fermati.wait(90):
        return
    while True:
        try:
            if not in_pista_ora():
                r = livelli.aggiorna(cartella_dati())
                if r in ("aggiornato", "errore"):
                    scrivi_log("tempi community: %s%s" % (r, " (%s)" % livelli._ultimo_errore[0] if r == "errore" else ""))
        except Exception:
            pass
        if _fermati.wait(3600):
            return


def _invio_rete(imp, stato):
    """0.84.1: l'indirizzo del PC nella rete di casa va subito nei dati privati (pc/rete.json), cosi il telefono
    sa dove trovarlo anche se e' cambiato e si e' entrati in pista prima del primo invio. File minuscolo, solo se cambia."""
    try:
        if not rete_attiva():
            return
        ips = rete.indirizzi_locali()
        if not ips:
            return
        firma = json.dumps([ips, rete.PORTA_RETE])
        if firma == stato.get("firma"):
            return
        d = {"aggiornato": int(time.time()), "indirizzi": ips, "porta": rete.PORTA_RETE, "versione": VERSIONE}
        invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], "pc/rete.json",
                          json.dumps(d, separators=(",", ":")), "rete " + time.strftime("%Y-%m-%d_%H%M"))
        stato["firma"] = firma
    except Exception as e:
        scrivi_log("rete per il telefono: invio non riuscito (%s)" % e)


def _invio_riassunto(imp, ultimo):
    """Il riassunto per il telefono (telefono.json), solo se e' cambiato. Usato dal ciclo normale e dal recupero all'avvio."""
    d = telefono.costruisci(cartella_dati(), registro_stile().giri, VERSIONE, giri_pieni=giri_completi())
    if not d["piste"]:
        return
    conf = json.dumps({k: v for k, v in d.items() if k != "aggiornato"}, sort_keys=True)
    if conf == ultimo[0]:
        return
    invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], telefono.FILE_DATI,
                      json.dumps(d, ensure_ascii=False), "telefono " + time.strftime("%Y-%m-%d_%H%M"))
    ultimo[0] = conf


def _invio_telefono():
    """Ogni ~2,5 minuti manda il riassunto per il telefono al deposito dati (solo se cambia). Non disturba mai il resto."""
    rete_stato = {}
    if not _fermati.wait(5):
        imp = carica_impostazioni()
        if imp.get("gh_token"):
            _invio_rete(imp, rete_stato)      # una volta all'avvio, anche se il gioco e' gia aperto (pochi byte, in disparte)
    ultimo = [None]
    errore = [0]
    ultima_consulta = [None]
    giri_mandati = _giri_mandati
    liv = {}
    while not _fermati.wait(150):
        _un_ciclo_telefono(rete_stato, ultimo, errore, ultima_consulta, giri_mandati, liv)


def _al_passo(nome):
    """k10: dice al «battito» a che punto e' il ciclo (se si pianta si vede dove)."""
    _vita["ciclo_passo"], _vita["ciclo_da"] = nome, time.time()


def _ciclo_passo(nome, f, *a):
    """k10: un passo del ciclo dell'invio. Se sbaglia lo scrive nel registro e i passi dopo di lui partono lo stesso
    (prima un solo errore in un passo fermava il riassunto per il telefono per sempre)."""
    _al_passo(nome)
    try:
        return f(*a)
    except Exception as e:
        n = _passo_errori.get("ciclo " + nome, 0) + 1
        _passo_errori["ciclo " + nome] = n
        if n in (1, 20):
            scrivi_log("telefono: passo «%s» non riuscito (%s)" % (nome, str(e)[:160]))
    return None


def _un_ciclo_telefono(rete_stato, ultimo, errore, ultima_consulta, giri_mandati, liv, pista=None):
    """Un giro del ciclo dell'invio al telefono (ogni ~2,5 minuti). Ogni passo e' isolato: un errore non ferma gli altri."""
    try:
        imp = carica_impostazioni()
        in_pista = pista or in_pista_ora
        if _canale["attesa"] and not in_pista():
            _ciclo_passo("gare condivise", _canale_gare_lavora)      # q24: gare arrivate mentre si guidava (o senza rete)
        if imp.get("gcal_url") and not in_pista():
            _ciclo_passo("google calendar", gcal_sincronizza)      # q25: le gare iscritte nel Google Calendar di Otto (solo se cambiano, mai in pista)
        if imp.get("simgrid_ical") and not in_pista():
            _ciclo_passo("simgrid", simgrid_gare)      # q19: si tiene aggiornato da solo (al massimo ogni 3 ore, mai in pista), anche senza il telefono
        if not imp.get("gh_token"):
            return
        if in_pista():      # linea rossa: mentre si guida non si calcola e non si manda niente
            _al_passo("in pista")
            return
        _ciclo_passo("rete", _invio_rete, imp, rete_stato)
        if not in_pista():
            _ciclo_passo("calendario dal telefono", _calendario_dal_telefono, imp)      # u01: lezioni e gare scritte a mano sul telefono fuori casa
            _ciclo_passo("letture dal telefono", _letture_dal_telefono, imp)      # y01: il telefono ha letto il Dopo fuori casa (prova 9)
            _ciclo_passo("gare dal telefono", _gare_dal_telefono, imp)      # q22: gare condivise dal telefono (menu Condividi) e controllo leggero degli orari
        _ciclo_passo("consulta", _invio_consulta, imp, ultima_consulta)
        _ciclo_passo("giri", _invio_giri, imp, giri_mandati)
        if not in_pista():
            _ciclo_passo("rotazioni", _invio_rotazioni, imp)
        if not in_pista():
            _ciclo_passo("gare", _invio_gare, imp, _stato_gare)
        if not in_pista():
            _ciclo_passo("livelli", _invio_livelli, imp, liv)
        if not in_pista():
            _ciclo_passo("prima e dopo", _invio_prepost, imp, _stato_prepost)
        if not in_pista():
            _ciclo_passo("appunti", _invio_appunti, imp, _stato_appunti)      # g01: gli appunti a voce nei dati privati
        if not in_pista():
            _ciclo_passo("verifica", _invio_verifica, imp)      # y01: controllo delle prove e risposte di Otto
        _ciclo_passo("riassunto", _invio_riassunto, imp, ultimo)
        errore[0] = 0
    except Exception as e:
        errore[0] += 1
        if errore[0] in (1, 20):
            scrivi_log("telefono: invio non riuscito (%s)" % e)
    finally:
        _vita["ciclo_fine"] = time.time()
        _al_passo("attesa")


def _thread_che_riparte(nome, f, pausa=5.0):
    """k10: esegue f in un ciclo: se f finisce con un errore (o ritorna mentre il programma e' acceso) lo scrive nel registro e la fa ripartire.
    Un thread dell'invio non deve mai morire da solo."""
    def corpo():
        n = 0
        while not _fermati.is_set():
            try:
                f()
                return          # fine normale (es. il programma si sta chiudendo)
            except Exception:
                n += 1
                if n in (1, 5, 50):
                    scrivi_log("thread «%s» fermato da un errore (%d volte), riparte: %s" % (nome, n, traceback.format_exc().strip().splitlines()[-1][:200]))
                if _fermati.wait(pausa):
                    return
    th = threading.Thread(target=corpo, daemon=True, name="sx-" + nome)
    th.start()
    return th


OGNI_BATTITO = 120      # k10: un «battito» piccolissimo ogni 2 minuti, anche in pista
FILE_BATTITO = "pc/diag_breve.json"
_battito = {"ultimo_ok": None, "ultimo_errore": None, "n": 0}


def battito_dati(ora=None):
    """k10: poche righe che dicono se Simapex e' vivo e a che punto e': ora, versione, gioco, sessione, giri contati, ultimo invio riuscito, ultimo errore.
    Non chiama il gioco (legge solo cio' che e' gia' in memoria): non puo' bloccarsi."""
    ora = time.time() if ora is None else ora
    st = dict(_cache_breve.get("d") or {})
    errori = {k: v for k, v in _passo_errori.items() if v}
    ultimo_err = invio.stato_invii.get("ultimo_errore")
    try:
        giri = len(registro_stile().giri)
    except Exception:
        giri = None
    return {"ora": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ora)), "versione": VERSIONE,
            "acceso_da_s": int(ora - _vita["avvio"]),
            "gioco": st.get("gioco"), "collegato": st.get("collegato"), "in_pista": st.get("in_pista"), "sessione": _vita.get("sessione"),
            "giro_in_corso": st.get("giro"), "giri_contati": giri,
            "campionatore_s": round(ora - _vita["campionatore"], 1) if _vita["campionatore"] else None,
            "ciclo_passo": _vita["ciclo_passo"], "ciclo_passo_s": round(ora - _vita["ciclo_da"]) if _vita["ciclo_da"] else None,
            "ciclo_ultimo_giro_s": round(ora - _vita["ciclo_fine"]) if _vita["ciclo_fine"] else None,
            "invio_giri": {"ultimo_s": round(ora - _giri_veloci["t"]) if _giri_veloci["t"] else None, "errori": _giri_veloci["errori"], "ultimo_ms": _giri_veloci["ultimo_ms"]},
            "ultimo_invio_ok": invio.stato_invii.get("ultimo_ok"), "ultimo_errore": (invio.stato_invii.get("ultimo_errore_ora") or "") + " " + ultimo_err if ultimo_err else None,
            "richieste_abbandonate": invio.stato_invii.get("abbandonate"), "errori_passi": errori or None}


def _battito_passo(imp=None):
    """Un battito: se c'e' la chiave lo manda (tempo massimo, un solo tentativo). Mai un'eccezione fuori."""
    try:
        imp = imp if imp is not None else carica_impostazioni()
        if not imp.get("gh_token"):
            return False
        d = battito_dati()
        _battito["n"] += 1
        fine = _con_tempo_max(lambda: invio.carica_file(imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"], FILE_BATTITO,
                                                         json.dumps(d, ensure_ascii=False, separators=(",", ":")), "battito " + d["ora"][11:16], veloce=True), 25)
        if fine:
            _battito["ultimo_ok"], _battito["ultimo_errore"] = time.time(), None
        else:
            _battito["ultimo_errore"] = "oltre 25 secondi"
        return bool(fine)
    except Exception as e:
        _battito["ultimo_errore"] = str(e)[:120]
        if _battito["n"] in (1, 30):
            scrivi_log("battito: invio non riuscito (%s)" % e)
        return False


def _invio_battito():
    invio.priorita_bassa()
    if _fermati.wait(20):
        return
    while True:
        _battito_passo()
        if _fermati.wait(OGNI_BATTITO):
            return


def _gioco_attivo():
    """i01: True se un gioco e' aperto (F1 25, ACC, LMU) o collegato: mai chiudere il programma in quel caso."""
    try:
        if gioco_aperto() or lmu_aperto():
            return True
    except Exception:
        pass
    try:
        if _lettore.stato().get("collegato"):
            return True
    except Exception:
        pass
    return False


def _guardiano_passo(ora=None):
    """True = e' ora di chiudere: nessuna richiesta dalla pagina da 45 secondi e nessun gioco aperto o collegato."""
    ora = ora or time.time()
    if ora - _ultima_richiesta[0] <= 45:
        return False
    if _gioco_attivo():    # col gioco aperto la finestra puo' essere ridotta a icona e rallentata: non chiudere
        _ultima_richiesta[0] = ora - 30
        return False
    return True


def _guardiano():
    # se il browser viene chiuso e non arrivano piu richieste, il programma si chiude da solo
    while not _fermati.is_set():
        time.sleep(2)
        if _guardiano_passo():
            if not invio.aspetta_invii(60):
                scrivi_log("chiusura: invii ancora in corso dopo 60 secondi")
            _fermati.set()


_aggiornando = [None]

SPLASH = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Simapex</title>
<body style="margin:0;background:#0e1116;color:#e8ecf2;font:22px system-ui,Arial;display:flex;align-items:center;justify-content:center;height:100vh;text-align:center">
<div><div style="font-size:42px;font-weight:700;letter-spacing:1px">SIMAPEX</div><p>Sto aggiornando alla versione __V__...</p><p style="color:#98a2b3;font-size:16px">Si riapre da solo tra pochi secondi. Non serve fare niente.</p></div>
<script>setInterval(async()=>{try{const r=await fetch("/api/stato");const j=await r.json();if(!j.aggiornando)location.reload()}catch(e){}},1500)</script>"""


_analisi_radio = {"ultima": "", "errore": "", "prossima": 0.0, "pulito": 0.0}


def controlla_conversazioni(ora=None):
    """A sessione finita (mai mentre si guida): analisi, archivio privato e solo dopo cancellazione."""
    ora = ora or time.time()
    try:
        imp = carica_impostazioni()
        token, chiave = imp.get("gh_token"), chiave_radio()
        if not token or ora < _analisi_radio["prossima"]:
            return
        st = _lettore.stato()
        collegato = bool(st.get("collegato"))
        if collegato and not st.get("in_box") and (st.get("velocita") or 0) >= 5:
            return
        repo = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO)
        cart = cartella_dati()
        if ora - _analisi_radio["pulito"] > 3600:
            _analisi_radio["pulito"] = ora
            conversazioni.pulisci_analizzate(cart, repo, token)
        righe = [r for r in conversazioni.leggi(_file_radio("radio_ai.jsonl")) if r.get("ora")]
        if not chiave or not conversazioni.finita(righe, collegato, False, ora):
            return
        v = conversazioni.chiudi_sessione(cart, chiave, repo, token, VERSIONE, ora)
        if v:
            _analisi_radio.update(ultima=v["sessione"], errore="")
            scrivi_log("radio: sessione analizzata (%d scambi) e conversazione archiviata" % v["scambi"])
    except Exception as e:
        _analisi_radio.update(errore=str(e)[:200], prossima=ora + conversazioni.RIPROVA)
        scrivi_log("radio: analisi di fine sessione non riuscita, riprovo: " + str(e)[:200])


_impara_stato = {"prossima": 0.0, "errore": ""}


def controlla_impara(ora=None):
    """q29: a sessione finita (gioco chiuso, mai in pista) l'ingegnere impara: numeri, correzioni sicure, nuovi modi di capire, proposte."""
    ora = ora or time.time()
    try:
        if ora < _impara_stato["prossima"]:
            return None
        st = _lettore.stato()
        collegato = bool(st.get("collegato"))
        if collegato and not st.get("in_box") and (st.get("velocita") or 0) >= 5:
            return None
        T = tutor_dati()
        imp = T.imparato()
        righe, giud, nonc = impara.da_imparare(T, conversazioni.leggi(_file_radio("radio_ai.jsonl")), imp.get("fino_a", 0))
        eventi = impara._eventi_ora(righe, giud, nonc)
        if not eventi or not impara.pronta(eventi, collegato, False, ora):
            return None
        v = impara.impara(T, righe, giud, nonc, chiave_radio(), ora)
        _impara_stato["prossima"] = ora + 60
        if v.get("gemini") is False:
            _impara_stato["prossima"] = ora + impara.RIPROVA_SECONDI
        scrivi_log("ingegnere impara: %s domande, capite %s%%, %d modi nuovi" % (v["domande"], v["pct"], v["modi_nuovi"]))
        return v
    except Exception:
        _impara_stato["errore"] = traceback.format_exc().splitlines()[-1][:200]
        _impara_stato["prossima"] = ora + impara.RIPROVA_SECONDI
        scrivi_log("ingegnere impara: non riuscito, riprovo: " + _impara_stato["errore"])
    return None


def _ciclo_conversazioni():
    time.sleep(40)
    while True:
        controlla_impara()
        controlla_conversazioni()
        time.sleep(60)


def vista_lezioni():
    """Pagina «Lezioni col coach» sul PC: stato della registrazione + lezioni (riassunto sì, trascrizione solo a richiesta)."""
    out = []
    for m in lezione.elenco(cartella_dati()):
        out.append({k: m.get(k) for k in ("nome", "inizio", "inizio_txt", "durata_s", "stato", "gioco", "trascritta", "audio", "byte", "riassunto",
                                          "cpu_percento_di_un_core", "memoria_picco_mb", "livello_mic", "livello_uscita", "interruzioni_mic",
                                          "interruzioni_uscita", "avvisi")})
    return {"ok": True, "stato": _lezione.stato(), "lezioni": out[:30], "gemini": bool(chiave_radio()),
            "lavoro": {"nome": _lez_lavoro["nome"], "avanza": _lez_lavoro["avanza"], "errore": _lez_lavoro["errore"]}}


def _pubblica_lezioni(imp, nuova=None):
    """Su internet (dati privati) vanno solo i riassunti, mai l'audio né la trascrizione. Le idee per Simapex diventano UNA richiesta."""
    repo, tok = imp.get("gh_repo", invio.DEPOSITO_PREDEFINITO), imp["gh_token"]
    invio.carica_file(repo, tok, "pc/lezioni.json", json.dumps(lezione.pubblico_per_telefono(cartella_dati()), ensure_ascii=False, indent=1),
                      "lezioni col coach: riassunti")
    idee = (nuova or {}).get("come_il_coach") or []
    if idee:
        testo = invio.leggi_file(repo, tok, "pc/richieste.json")
        lista = json.loads(testo) if testo else []
        rid = "idea-" + nuova["nome"].replace("lezione_", "lezione-coach-")
        if isinstance(lista, list) and not any(isinstance(r, dict) and r.get("id") == rid for r in lista):
            lista.append({"id": rid, "tipo": "idea", "titolo": "Idee dalla lezione col coach: far fare a Simapex quello che ha fatto il coach",
                          "passi": [str(x.get("idea") or "")[:280] for x in idee[:5]] + ["Rispondi Sì se vuoi che le faccia, No se no."]})
            invio.carica_file(repo, tok, "pc/richieste.json", json.dumps(lista, ensure_ascii=False, indent=1), "richieste: idee dalla lezione col coach")
            aggiorna_richieste_dopo()


def controlla_lezioni(ora=None):
    """DOPO la lezione, a gioco chiuso e macchina ferma: trascrizione (Gemini gratis), riassunto, pagina sul telefono. Mai mentre si guida."""
    ora = ora or time.time()
    try:
        if _lezione.attiva() or ora < _lez_lavoro["prossima"]:
            return
        if gioco_aperto() or lmu_aperto():
            return
        chiave = chiave_radio()
        if not chiave:
            return
        cart = cartella_dati()
        m = lezione.da_elaborare(cart)
        if not m or _lez_lavoro["saltate"].get(m["nome"], 0) >= 3:
            return
        _lez_lavoro.update(nome=m["nome"], avanza="Trascrivo la lezione…", errore="")
        scrivi_log("lezione: trascrivo e riassumo " + m["nome"])
        pub = lezione.elabora(cart, m, chiave, registro_stile().giri,
                              lambda i, n: _lez_lavoro.update(avanza="Trascrivo la lezione: parte %d di %d…" % (i + 1, n)))
        _lez_lavoro.update(nome="", avanza="")
        scrivi_log("lezione: pronta (%d frasi)" % pub["frasi"])
        imp = carica_impostazioni()
        if imp.get("gh_token"):
            try:
                _pubblica_lezioni(imp, pub)
            except Exception as e:
                scrivi_log("lezione: riassunto non ancora online, riprovo: " + str(e)[:120])
    except Exception as e:
        n = (lezione.da_elaborare(cartella_dati()) or {}).get("nome", "")
        _lez_lavoro["saltate"][n] = _lez_lavoro["saltate"].get(n, 0) + 1
        _lez_lavoro.update(nome="", avanza="", errore=str(e)[:160], prossima=ora + 20 * 60)
        scrivi_log("lezione: trascrizione non riuscita, riprovo più tardi: " + str(e)[:160])


def _ciclo_lezioni():
    time.sleep(90)
    while True:
        controlla_lezioni()
        time.sleep(60)


def main(apri_browser=True):
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    srv = None
    for _ in range(12):  # se il programma vecchio sta ancora chiudendo, aspetta un attimo
        try:
            srv = ServerUnico(("127.0.0.1", PORTA), Gestore)
            break
        except OSError:
            time.sleep(0.5)
    if srv is None:
        # già aperto: si mostra solo la pagina
        if apri_browser:
            apri_finestra("http://127.0.0.1:%d/" % PORTA)
        return
    carriera.GARA_VICINA[0] = gara_vicina_lmu      # q28b: solo nel programma vero (nei test la gara in calendario non c'e')
    scrivi_log("avviato versione " + VERSIONE)
    try:
        _riconoscitore.avvia()      # r02: riconoscimento italiano di Windows, in sottofondo; mai bloccante
    except Exception:
        scrivi_log(traceback.format_exc())
    try:
        r = giochi.migra(cartella_dati(), VERSIONE)
        scrivi_log("dati divisi per gioco: %s (da rivedere: %s)" % (r.get("assegnati"), r.get("da_rivedere")))
    except Exception:
        scrivi_log(traceback.format_exc())
    try:
        r = classi.migra(cartella_dati(), VERSIONE)
        scrivi_log("piste divise per classe: %s giri assegnati, %s in «Altre»" % (r.get("assegnati"), r.get("giri_altre")))
    except Exception:
        scrivi_log(traceback.format_exc())
    try:
        if hasattr(_lettore, "f1") and _lettore.f1.avvia():
            scrivi_log("F1 25: in ascolto sulla porta %d" % f1.PORTA)
    except Exception as e:
        scrivi_log("F1 25: avvio non riuscito (%s)" % e)
    try:
        imp = carica_impostazioni()
        cambiato = applica_mappa_volante(imp)
        if applica_manopola(imp) or cambiato:
            try:
                salva_impostazioni(imp)
            except OSError:
                pass
            _ptt.tasto, _ptt.azioni = imp["ptt_tasto"], dict(imp["tasti_azioni"])
        _ptt.avvia()
        _tastiera.avvia()
        _scorciatoie.avvia()

        def _aggiorna_gioco():
            io_alto = registro_tasti.simapex_amministratore()
            while True:
                try:
                    _tasti.controlla_primo_piano(_GIOCHI_EXE, io_alto)
                except Exception:
                    pass
                try:
                    _proc["t"] = 0
                    gioco_aperto()
                except Exception:
                    pass
                time.sleep(3)
        threading.Thread(target=_aggiorna_gioco, daemon=True).start()
    except Exception as e:
        scrivi_log("tasto radio: avvio non riuscito (%s)" % e)
    _ultima_chiusura_tt = [0.0]

    def _ciclo_lento():
        time.sleep(5)
        while True:
            try:
                if gioco_aperto() != "ACC":      # con ACC aperto non serve cercare F1 (niente controlli inutili durante la guida)
                    _lettore.f1.riprova()
                    # F1 25 aperto ma la porta e' tenuta da TrackTitan (resta attivo anche a finestra chiusa): lo chiude da solo, al massimo una volta al minuto
                    if gioco_aperto() == "F1 25" and _lettore.f1._sock is None and time.time() - _ultima_chiusura_tt[0] > 60:
                        _ultima_chiusura_tt[0] = time.time()
                        if _lettore.f1.libera_porta():
                            scrivi_log("F1: TrackTitan era ancora attivo, l'ho chiuso da solo: ora F1 25 e' in ascolto")
                aggiorna_richieste()
                _prove_chiudi_se_fermo()      # y01: gioco scollegato da 2 minuti = sessione finita
                if time.time() - _ultima_copia_comandi[0] > 60 and gioco_aperto() != "ACC":
                    libera_conflitti_tasti()
                if time.time() - _ultima_copia_comandi[0] > 300:      # ogni 5 minuti: copia di sicurezza dei comandi di ACC se sono cambiati
                    _ultima_copia_comandi[0] = time.time()
                    n = comandi.salva_copia(cartella_dati())
                    if n:
                        scrivi_log("copia comandi ACC: " + n)
            except Exception:
                pass
            time.sleep(15)
    threading.Thread(target=_ciclo_lento, daemon=True).start()
    aggiorna.pulisci_vecchi()
    try:
        _orus.avvia_precarica(voce_orus.frasi_fisse())      # k09: frasi fisse in anticipo, in sottofondo e con calma
    except Exception:
        scrivi_log(traceback.format_exc())
    avviato = [False]

    def inizio(ver):
        _aggiornando[0] = ver
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        avviato[0] = True
        apri_finestra("http://127.0.0.1:%d/" % PORTA)

    def prima_di_riavviare():
        srv.shutdown()
        srv.server_close()

    if apri_browser and aggiorna.prova(VERSIONE, scrivi_log, inizio, prima_di_riavviare):
        return
    if _aggiornando[0]:  # aggiornamento non riuscito: si continua con questa versione
        _aggiornando[0] = None
        _ultima_richiesta[0] = time.time()
    if not avviato[0]:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        if apri_browser:
            apri_finestra("http://127.0.0.1:%d/" % PORTA)
    threading.Thread(target=_guardiano, daemon=True).start()
    avvia_rete()
    _thread_che_riparte("invio telefono", _invio_telefono)
    _thread_che_riparte("invio giri", _invio_giri_subito)      # i01: giri al telefono a ogni giro finito, anche in gioco
    _thread_che_riparte("recupero avvio", _recupero_avvio)      # i01: recupero degli invii rimasti indietro
    _thread_che_riparte("battito", _invio_battito)      # k10: «sono vivo» ogni 2 minuti, anche in pista
    threading.Thread(target=_canale_gare_ascolto, daemon=True).start()      # q24: gare condivise dal telefono, subito, anche fuori casa
    threading.Thread(target=_aggiorna_livelli, daemon=True).start()
    _thread_che_riparte("campionatore", _campionatore)
    threading.Thread(target=_ciclo_conversazioni, daemon=True).start()
    threading.Thread(target=_ciclo_lezioni, daemon=True).start()
    _fermati.wait()
    try:
        _lezione.ferma(5)      # se si stava registrando, il file si chiude e si salva
    except Exception:
        pass
    srv.shutdown()
    ferma_rete()
    scrivi_log("chiuso")
