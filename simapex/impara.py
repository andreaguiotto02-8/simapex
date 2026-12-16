# -*- coding: utf-8 -*-
"""q29: l'ingegnere impara da ogni sessione (a gioco chiuso, mai in pista).

Parte dai dati di q28 (`tutor.json`: giudizi «inutile / troppo lunga / utile» e domande non capite) e dal registro della radio.
  - NUMERI (sempre, senza rete): domande capite su totali, frasi inutili / troppo lunghe / utili. Uno per sessione.
  - CORREZIONI SICURE (le decide lo script con i conteggi, mai l'IA):
      * frase «inutile» almeno 2 volte e mai «utile» -> non si dice piu' (mai le frasi di sicurezza);
      * frase «utile» almeno 2 volte e mai «inutile» -> si dice piu' spesso (pausa dimezzata);
      * «troppo lunga» -> gia' piu' corta da subito (q28).
  - NUOVI MODI DI CAPIRE (Gemini, gratis): per ogni domanda non capita propone a quale domanda che il programma gia' capisce
    corrisponde. Lo script accetta solo se la frase e' davvero tra quelle non capite e l'intento e' nell'elenco chiuso INTENTI.
  - PROPOSTE (Gemini): il resto, come domande Si/No nelle «Richieste».
Niente di tutto questo esce dal PC tranne i numeri (e il titolo delle proposte): le frasi di Otto restano nei dati privati."""
import json
import re
import time

from . import conversazioni, dialoghi, tutor

# intento -> domanda gia' capita dal programma (stesse parole di rispostaLocale in app.js: provate in tests/test_impara.py)
INTENTI = {
    "benzina": "quanta benzina ho",
    "gomme": "come sono le gomme",
    "pressioni": "come sono le pressioni",
    "posizione": "in che posizione sono",
    "distacco_davanti": "quanto distacco ho da quello davanti",
    "distacco_dietro": "quanto vantaggio ho su quello dietro",
    "passo": "come va il mio passo",
    "giri_rimasti": "quanti giri mancano",
    "box": "devo rientrare ai box",
    "meteo": "che meteo c'è",
}
# frasi di sicurezza e tempi di sessione: mai zittite per sempre (stesse chiavi di CRITICHE e MINIMO 0 in web/tutor.js)
MAI_ZITTE = re.compile(r"^(carb2|bg|bb|sc|scf|us75|fine|ultimo|promessa|tr60|ses_inizio|ses_t120|ses_gara_p60|boxcall|spot)")
SOGLIA_INUTILE = 2
SOGLIA_UTILE = 2
MAX_MODI = 100
MAX_SESSIONI = 60
MAX_PROPOSTE = 3
MAX_ARRETRATI = 30
RIPROVA_SECONDI = 30 * 60

ISTRUZIONI = """Aiuti un ingegnere di pista automatico a capire meglio il suo pilota italiano di simulatori.
Ricevi le frasi che NON ha capito in una sessione (testo cosi' come lo ha sentito) e i numeri della sessione.
Rispondi SOLO con un JSON:
{"modi": [{"frase": "una delle frasi ricevute, identica", "intento": "uno tra: %s", "perche": "max 60 caratteri"}],
 "proposte": ["al massimo 3 domande Si/No in italiano semplice che iniziano con «Vuoi che l'ingegnere...» e propongono un miglioramento concreto, max 140 caratteri"]}
Metti in «modi» SOLO le frasi che vogliono dire chiaramente una di quelle cose (benzina, gomme, pressioni, posizione, distacco da chi sta davanti o dietro,
passo, giri che mancano, rientro ai box, meteo). Se una frase e' ambigua o parla di altro, NON metterla. Non inventare frasi.
Le proposte devono riguardare quello che si vede nei numeri (domande non capite, frasi inutili): niente cose generiche.""" % ", ".join(INTENTI)


def _ts(r):
    return dialoghi._quando(r)


def _ora_txt(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


def chiave_giudizio(g):
    return g.get("chiave") or tutor.normalizza(g.get("frase"))


def conteggi(giudizi):
    """{chiave: {inutile, troppo_lunga, utile}} su tutti i giudizi."""
    per = {}
    for g in giudizi:
        k = chiave_giudizio(g)
        if k and g.get("giudizio") in tutor.GIUDIZI:
            per.setdefault(k, {"inutile": 0, "troppo_lunga": 0, "utile": 0})[g["giudizio"]] += 1
    return per


def decidi(giudizi):
    """Correzioni sicure dai conteggi. -> (silenziate, preferite)."""
    silenziate, preferite = [], []
    for k, c in sorted(conteggi(giudizi).items()):
        if c["inutile"] >= SOGLIA_INUTILE and c["utile"] == 0 and not MAI_ZITTE.match(k):
            silenziate.append(k)
        elif c["utile"] >= SOGLIA_UTILE and c["inutile"] == 0 and not MAI_ZITTE.match(k):
            preferite.append(k)
    return silenziate[:80], preferite[:40]


def numeri(righe, giudizi, voce_non_capite):
    """Numeri di una sessione. `righe`: registro della radio; `voce_non_capite`: domande a voce non capite dal browser."""
    scambi = [r for r in dialoghi.unisci(righe) if r.get("tipo") != "detto"]
    nc_radio = sum(1 for r in scambi if r.get("tipo") == "non_capito")
    capite = sum(1 for r in scambi if r.get("tipo") in ("risposta", "domanda", "comando"))
    non_capite = nc_radio + voce_non_capite
    tot = capite + non_capite
    g = {"inutile": 0, "troppo_lunga": 0, "utile": 0}
    for x in giudizi:
        if x.get("giudizio") in g:
            g[x["giudizio"]] += 1
    return {"domande": tot, "capite": capite, "non_capite": non_capite, "pct": round(100.0 * capite / tot) if tot else None,
            "inutili": g["inutile"], "lunghe": g["troppo_lunga"], "utili": g["utile"]}


def pronta(righe_ora, collegato, in_movimento, ora):
    """La sessione e' finita (stesse regole della radio: gioco chiuso da 2 minuti, o fermo da un quarto d'ora)."""
    return conversazioni.finita(righe_ora, collegato, in_movimento, ora)


def da_imparare(T, righe, fino_a):
    """Quello che e' successo dopo l'ultima sessione imparata: (righe radio, giudizi, non capite)."""
    nuove = [r for r in righe if r.get("ora") and _ts(r) > fino_a]
    giud, nonc = T.eventi_dopo(fino_a)
    return nuove, giud, nonc


def _eventi_ora(righe, giud, nonc):
    """Righe finte con la sola ora, per sapere da quanto e' tutto fermo."""
    return [{"ora": _ora_txt(t)} for t in [_ts(r) for r in righe] + [g.get("ts", 0) for g in giud] + [n.get("ts", 0) for n in nonc] if t]


def chiedi_modi(chiave, frasi, num):
    """Gemini: a quale domanda nota corrisponde ognuna. -> {"modi": [...], "proposte": [...]} (grezzo, da validare)."""
    testo = "NUMERI: %s\n\nFRASI NON CAPITE:\n%s" % (json.dumps(num, ensure_ascii=False), "\n".join("- " + f for f in frasi))
    risposta = conversazioni.chiedi_gemini(chiave, testo, {}, ISTRUZIONI)
    return json.loads(risposta[risposta.index("{"):risposta.rindex("}") + 1])


def valida_modi(grezzo, viste, gia):
    """Tiene solo le frasi davvero non capite, con un intento dell'elenco chiuso, non gia' imparate. -> [{"n", "i", "q"}]."""
    ok, visti = [], {m.get("n") for m in gia}
    note = {tutor.normalizza(f) for f in viste}
    for m in (grezzo or {}).get("modi") or []:
        if not isinstance(m, dict):
            continue
        n = tutor.normalizza(m.get("frase"))
        i = str(m.get("intento") or "")
        if n in note and i in INTENTI and 2 <= len(n.split()) <= 12 and n not in visti:
            ok.append({"n": n, "i": i, "q": INTENTI[i]})
            visti.add(n)
    return ok


def valida_proposte(grezzo):
    out = []
    for p in (grezzo or {}).get("proposte") or []:
        p = " ".join(str(p or "").split())[:160]
        if len(p) >= 20 and p not in out:
            out.append(p)
    return out[:MAX_PROPOSTE]


def id_proposta(testo, ora):
    base = re.sub(r"[^a-z0-9]+", "-", tutor.normalizza(testo).replace("#", "")).strip("-")[:30]
    return "ing-%s-%s" % (time.strftime("%m%d", time.localtime(ora)), base or "idea")


def impara(T, righe, giud, nonc, chiave, ora=None, gemini=None):
    """Una sessione finita: numeri + correzioni sicure + (se c'e' la chiave) nuovi modi e proposte.
    Salva in tutor.json e ritorna la voce della sessione. Se Gemini non risponde le frasi restano da riprovare alla prossima."""
    ora = ora or time.time()
    imp = T.imparato()
    voce_nc = [n for n in nonc if n.get("perche") == "voce"]
    num = numeri(righe, giud, len(voce_nc))
    tutti = T.tutti_i_giudizi()
    sil, pref = decidi(tutti)
    nuove_sil = [k for k in sil if k not in (imp.get("silenziate") or [])]
    nuove_pref = [k for k in pref if k not in (imp.get("preferite") or [])]
    viste = [str(n.get("testo") or "").strip() for n in nonc if str(n.get("testo") or "").strip()]
    viste = list(dict.fromkeys(viste + list(imp.get("arretrati") or [])))[-MAX_ARRETRATI:]
    modi = list(imp.get("modi") or [])
    proposte = list(imp.get("proposte") or [])
    nuovi, arretrati, gemini_ok = [], [], None
    if viste and chiave:
        try:
            graz = (gemini or chiedi_modi)(chiave, viste, num)
            nuovi = valida_modi(graz, viste, modi)
            modi = (modi + nuovi)[-MAX_MODI:]
            for t in valida_proposte(graz):
                if not any(p.get("titolo") == t for p in proposte):
                    proposte.append({"id": id_proposta(t, ora), "titolo": t, "ts": int(ora)})
            gemini_ok = True
        except Exception:
            arretrati, gemini_ok = viste, False       # riprovo alla prossima sessione con le stesse frasi
    elif viste:
        arretrati = viste
    tutti_ts = [g.get("ts", 0) for g in giud] + [n.get("ts", 0) for n in nonc] + [_ts(r) for r in righe]
    voce = dict(num, ts=int(ora), inizio=min([t for t in tutti_ts if t] or [ora]), fino_a=max(tutti_ts + [imp.get("fino_a", 0)]),
                modi_nuovi=len(nuovi), silenziate_nuove=len(nuove_sil), preferite_nuove=len(nuove_pref), gemini=gemini_ok)
    if num["domande"] or num["inutili"] or num["lunghe"] or num["utili"]:
        imp["sessioni"] = ((imp.get("sessioni") or []) + [voce])[-MAX_SESSIONI:]
    imp.update(fino_a=voce["fino_a"], silenziate=sil, preferite=pref, modi=modi, arretrati=arretrati, proposte=proposte[-10:])
    T.salva_imparato(imp)
    return voce


def migliora(imp):
    """Per la pagina «L'ingegnere migliora»: sessioni (numeri), da prima a ultima e cosa ha imparato. Nessuna frase di Otto."""
    ses = [s for s in (imp or {}).get("sessioni") or [] if s.get("domande") or s.get("inutili") or s.get("lunghe") or s.get("utili")]
    con = [s for s in ses if s.get("pct") is not None]
    return {"sessioni": [{k: s.get(k) for k in ("ts", "domande", "capite", "non_capite", "pct", "inutili", "lunghe", "utili", "modi_nuovi")} for s in ses[-20:]],
            "prima": con[0]["pct"] if con else None, "ultima": con[-1]["pct"] if con else None, "n_sessioni": len(ses),
            "modi": len((imp or {}).get("modi") or []), "silenziate": len((imp or {}).get("silenziate") or []),
            "preferite": len((imp or {}).get("preferite") or []), "proposte": len([p for p in (imp or {}).get("proposte") or []])}
