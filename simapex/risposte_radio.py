# -*- coding: utf-8 -*-
"""r02 (21/12/2026): domande fisse alla radio con risposta LOCALE, senza IA.

Un solo posto per: (1) l'elenco delle domande che il programma sa (codice -> frasi), usato come grammatica del riconoscimento
vocale di Windows e per capire un testo; (2) le risposte (max 12 parole) fatte con regole e dati del gioco; (3) le segnalazioni
del pilota sull'auto («sottosterzo in ingresso») con la frase di conferma.
Solo calcoli su numeri già in memoria: niente rete, niente lettura in più dal gioco.
Dato mancante = NON_DATO."""
import math
import re
import unicodedata

from . import box_radio, regia_radio

NON_DATO = "Questo dato il gioco non me lo dà."
NON_MISURATO = "Prima servono due giri puliti."
NON_COLLEGATO = "Non sono collegato al gioco."
RIPETI_NON_SENTITO = "Ripeti, non ti ho sentito."
SENZA_RETE = "Niente rete: chiedimi benzina, gomme o distacchi."
MAX_PAROLE = 12

# ---- domande fisse: codice -> frasi (grammatica del riconoscimento di Windows e riconoscimento del testo) ----
DOMANDE = {
    "benzina": ["benzina", "carburante", "quanta benzina ho", "quanto carburante ho", "quanta benzina mi resta", "livello benzina",
                "quanti litri ho", "come sono messo a benzina"],
    "basta_benzina": ["basta la benzina", "la benzina basta", "ce la faccio con la benzina", "arrivo in fondo con la benzina",
                      "la benzina arriva alla fine", "basta la benzina fino alla fine", "la benzina mi basta", "riesco a finire con la benzina"],
    "benzina_sosta": ["quanta benzina metto", "quanta benzina metto alla sosta", "quanta benzina devo mettere", "quanta benzina carico",
                      "quanto carburante metto", "quanti litri metto", "quanta benzina metto ai box"],
    "gomme": ["gomme", "come sono le gomme", "come vanno le gomme", "temperatura gomme", "temperature gomme", "stato delle gomme",
              "come sono messe le gomme", "come stanno le gomme"],
    "pressioni": ["pressioni", "come sono le pressioni", "pressione gomme", "pressioni gomme", "come vanno le pressioni", "che pressioni ho"],
    "usura": ["usura", "usura gomme", "quanto sono consumate le gomme", "quanta usura ho", "consumo gomme", "gomme consumate"],
    "davanti": ["distacco davanti", "chi ho davanti", "quanto ho davanti", "quanto sono distanti davanti", "distacco da quello davanti",
                "quanto manca a quello davanti", "gap davanti"],
    "dietro": ["distacco dietro", "chi ho dietro", "quanto ho dietro", "vantaggio dietro", "quanto vantaggio ho", "distacco da quello dietro",
               "gap dietro", "quanto manca a quello dietro"],
    "posizione": ["posizione", "che posizione sono", "in che posizione sono", "dove sono", "a che posto sono", "in che posto sono"],
    "ultimo_giro": ["ultimo giro", "che tempo ho fatto", "tempo ultimo giro", "com e andato l ultimo giro", "il mio ultimo tempo",
                    "quanto ho fatto", "tempo sul giro"],
    "giro_migliore": ["giro migliore", "miglior giro", "il mio giro migliore", "qual e il mio migliore", "il mio miglior tempo", "tempo migliore"],
    "delta": ["delta", "come sono di delta", "quanto sono di delta", "come sono messo di delta", "come sto andando di delta", "quanto sono avanti"],
    "rimasti": ["quanti giri mancano", "quanto manca", "quanto manca alla fine", "giri rimasti", "tempo rimasto", "quanto tempo manca",
                "quanti giri restano", "che giro e", "quanti giri alla fine"],
    "rientro": ["quando rientro", "quando devo rientrare", "quando entro ai box", "quando faccio la sosta", "quando mi fermo",
                "devo rientrare", "devo rientrare ai box", "quando devo fermarmi"],
    "meteo": ["meteo", "com e il meteo", "che tempo fa", "piove", "come e la pista", "temperatura pista", "temperatura asfalto", "com e la pista"],
    "ripeti": ["ripeti", "ripetilo", "puoi ripetere", "dillo di nuovo", "ripeti per favore", "non ho sentito", "cosa hai detto", "come hai detto"],
    "muto": ["muto", "livello muto", "passa a muto", "metti muto", "stai zitto", "zitto"],
    "essenziale": ["essenziale", "livello essenziale", "passa a essenziale", "metti essenziale", "solo l essenziale"],
    "coach": ["coach", "livello coach", "passa a coach", "metti coach", "modalita coach"],
    "briefing": ["briefing", "fammi il briefing", "dammi il briefing", "il briefing", "foglio di lavoro", "leggimi il foglio", "cosa facciamo oggi",
                 "programma della sessione", "che programma abbiamo", "cosa devo fare oggi"],
    "voce_vecchia": ["voce vecchia", "voce di prima", "torna alla voce di prima", "voce di windows", "rimetti la voce vecchia", "passa alla voce vecchia"],
    "voce_nuova": ["voce nuova", "voce orus", "torna alla voce nuova", "rimetti la voce nuova", "passa alla voce nuova"],
    "mi_senti": ["mi senti", "mi ricevi", "mi senti bene", "mi ricevi bene", "radio check", "prova radio", "mi senti ingegnere"],
}
# segnalazioni del pilota: codice -> (frasi, id del sintomo come in memoria_ing/squadra, parole della conferma)
SEGNALAZIONI = {
    "sotto_ingresso": (["sottosterzo in ingresso", "sottosterzo all ingresso", "sottosterzo in inserimento", "sottosterza in ingresso",
                        "il muso non gira in ingresso", "allarga in ingresso"], "sotto_ingresso", "sottosterzo in ingresso"),
    "sotto_centro": (["sottosterzo a centro curva", "sottosterzo al centro", "sottosterzo in mezzo alla curva", "sottosterzo al centro curva"],
                     "sotto_centro", "sottosterzo a centro curva"),
    "sotto_uscita": (["sottosterzo in uscita", "sottosterzo all uscita", "sottosterza in uscita", "allarga in uscita"],
                     "sotto_uscita", "sottosterzo in uscita"),
    "sovra_ingresso": (["sovrasterzo in ingresso", "sovrasterzo all ingresso", "sovrasterzo in inserimento", "sovrasterza in ingresso",
                        "il dietro scappa in ingresso"], "sovra_ingresso", "sovrasterzo in ingresso"),
    "sovra_centro": (["sovrasterzo a centro curva", "sovrasterzo al centro", "sovrasterzo in mezzo alla curva", "sovrasterzo al centro curva"],
                     "sovra_centro", "sovrasterzo a centro curva"),
    "sovra_uscita": (["sovrasterzo in uscita", "sovrasterzo all uscita", "sovrasterza in uscita", "il dietro scappa in uscita"],
                     "sovra_uscita", "sovrasterzo in uscita"),
    "blocco_ant": (["bloccaggio davanti", "blocco davanti", "bloccaggio anteriore", "si bloccano le davanti", "blocco le gomme davanti",
                    "bloccaggi davanti"], "blocco_ant", "bloccaggio davanti"),
    "blocco_post": (["bloccaggio dietro", "blocco dietro", "bloccaggio posteriore", "si bloccano le dietro", "blocco le gomme dietro",
                     "bloccaggi dietro"], "blocco_post", "bloccaggio dietro"),
    "trazione": (["pattina in uscita", "pattino in uscita", "pattina", "perdo trazione in uscita", "poca trazione in uscita", "slitta in uscita"],
                 "trazione", "pattina in uscita"),
    "problema_auto": (["problema auto", "problema all auto", "ho un problema con l auto", "c e un problema", "qualcosa non va", "l auto ha un problema",
                       "problema alla macchina"], "problema_auto", "problema all'auto"),
}
DA_SEGNALAZIONE = {k: v for k, v in SEGNALAZIONI.items()}
CODICI = tuple(DOMANDE) + tuple(SEGNALAZIONI)
CODICI_LIVELLO = ("muto", "essenziale", "coach")
CODICI_VOCE = {"voce_vecchia": "windows", "voce_nuova": "orus"}        # k09b: cambio voce a comando, senza IA, anche in pista
RISPOSTA_VOCE = {"voce_vecchia": "Voce vecchia.", "voce_nuova": "Voce nuova."}


def normalizza(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t).split())


def tutte_le_frasi():
    """[(frase, codice)] in ordine stabile: la grammatica di Windows usa l'indice."""
    out = []
    for cod in CODICI:
        frasi = DOMANDE[cod] if cod in DOMANDE else SEGNALAZIONI[cod][0]
        out += [(f, cod) for f in frasi]
    return out


_FRASE_A_CODICE = {normalizza(f): c for f, c in tutte_le_frasi()}

# parole chiave per frasi non identiche a quelle in elenco (ordine = priorità; la prima che combacia vince)
REGOLE = [
    ("mi_senti", r"\b(mi senti|mi ricevi|radio check|prova radio)\b"),
    ("voce_vecchia", r"^(rimetti |passa a |torna a )?(la )?voce (vecchia|di prima|di windows)$|^(torna|ritorna) alla voce (vecchia|di prima)$"),
    ("voce_nuova", r"^(rimetti |passa a |torna a )?(la )?voce (nuova|orus)$|^(torna|ritorna) alla voce (nuova|orus)$"),
    ("ripeti", r"^(ripet\w*|ridill\w*|ridic\w*|repet\w*)\b|\b(non ho (sentito|capito)|cosa hai detto|come hai detto|di nuovo)\b"),
    ("muto", r"^(livello |passa a |metti )?muto$|\b(stai zitto|zitto)\b"),
    ("essenziale", r"^(livello |passa a |metti )?essenziale$"),
    ("coach", r"^(livello |passa a |modalita )?coach$"),
    ("sotto_ingresso", r"\bsottosterz\w* .*(ingresso|inserimento|entrata)|\b(ingresso|inserimento) .*sottosterz"),
    ("sotto_centro", r"\bsottosterz\w* .*(centro|mezzo)"),
    ("sotto_uscita", r"\bsottosterz\w* .*(uscita|gas|accelera)"),
    ("sovra_ingresso", r"\bsovrasterz\w* .*(ingresso|inserimento|entrata)"),
    ("sovra_centro", r"\bsovrasterz\w* .*(centro|mezzo)"),
    ("sovra_uscita", r"\bsovrasterz\w* .*(uscita|gas|accelera)"),
    ("blocco_ant", r"\bbloc\w* .*(davanti|anterior)|\b(davanti|anterior)\w* .*bloc"),
    ("blocco_post", r"\bbloc\w* .*(dietro|posterior)|\b(dietro|posterior)\w* .*bloc"),
    ("trazione", r"\b(pattin\w*|slitt\w*|perdo trazione|poca trazione)\b"),
    ("problema_auto", r"^(ho )?(un )?problema (con |all |alla |dell )?(auto|macchina)|^qualcosa non va|^c e un problema"),
    ("benzina_sosta", r"\b(benzina|carburante|litri)\b.*\b(metto|mettere|carico|caricare|aggiungo|aggiungere|sosta|ai box)\b|\b(metto|mettere|carico|caricare)\b.*\b(benzina|carburante|litri)\b"),
    ("basta_benzina", r"\b(basta|bastano|basterà|arriva|arrivo|ce la faccio|riesco|reggo)\b.*\b(benzina|carburante|fondo|fine)\b|\b(benzina|carburante)\b.*\b(basta|bastano|arriva|fine|fondo)\b"),
    ("benzina", r"\b(benzina|carburante|litri|serbatoio)\b"),
    ("pressioni", r"\bpression\w*\b"),
    ("usura", r"\b(usura|consumat\w*|consumo gomme)\b"),
    ("gomme", r"\b(gomm\w*|temperatur\w* (delle )?gomm\w*)\b"),
    ("dietro", r"\b(dietro|inseguit\w*|vantaggio)\b"),
    ("davanti", r"\b(davanti|distacco|gap)\b"),
    ("posizione", r"\b(posizione|che posto|dove sono|a che posto)\b"),
    ("giro_migliore", r"\b(giro migliore|miglior giro|miglior tempo|tempo migliore|il mio migliore)\b"),
    ("ultimo_giro", r"\b(ultimo giro|ultimo tempo|che tempo ho fatto|tempo sul giro|quanto ho fatto)\b"),
    ("delta", r"\bdelta\b"),
    ("rientro", r"\b(rientr\w*|ai box|sosta|pit)\b"),
    ("rimasti", r"\b(quanti giri|giri (rimasti|che mancano|mancano)|quanto manca|tempo rimasto|quanto tempo manca|mancano)\b"),
    ("meteo", r"\b(meteo|piove|pioggia|asfalto|temperatura pista|com e la pista)\b"),
]
_REGOLE = [(c, re.compile(r)) for c, r in REGOLE]
MAX_PAROLE_DOMANDA = 9        # una frase più lunga non è una domanda fissa: va all'ingegnere


def capisci(testo):
    """Codice della domanda fissa o None (domanda libera). Frase identica a una in elenco = sicura; altrimenti parole chiave,
    ma solo se la frase è breve (una descrizione di guida lunga non è una domanda fissa)."""
    n = normalizza(testo)
    if not n:
        return None
    if n in _FRASE_A_CODICE:
        return _FRASE_A_CODICE[n]
    if len(n.split()) > MAX_PAROLE_DOMANDA:
        return None
    if re.search(r"\b(perche|se |come mai|setup|consigli\w*|cosa devo|dimmi|monto|montare|scelgo|scegliere|quale|quali|prossima|conviene|meglio)\b", n):
        return None
    for cod, rx in _REGOLE:
        if rx.search(n):
            return cod
    return None


def e_segnalazione(codice):
    return codice in SEGNALAZIONI


def sintomo(codice):
    return SEGNALAZIONI[codice][1]


def conferma(codice):
    return "Ricevuto, %s." % SEGNALAZIONI[codice][2]


# ---- risposte ----
def _v(x, dec=1):
    return ("%.*f" % (dec, x)).replace(".", ",") if dec else str(int(round(x)))


def _num(x, dec=1):
    if x is None:
        return None
    if abs(x - round(x)) < 0.05 or dec == 0:
        return str(int(round(x)))
    return _v(x, dec)


def _quattro(v):
    return v if isinstance(v, (list, tuple)) and len(v) == 4 and all(isinstance(x, (int, float)) and x > 0 for x in v) else None


def _ms_valido(x):
    return x if isinstance(x, (int, float)) and 0 < x < 36000000 else None


def unita(d):
    return "chili" if d.get("gioco") == "F1 25" else "litri"


def giri_di_benzina(d):
    """Giri che si fanno con la benzina che c'è (numero decimale) o None."""
    if d.get("gioco") == "F1 25" and d.get("giri_carburante_gioco") is not None:
        return float(d["giri_carburante_gioco"])
    cons, carb = d.get("consumo_giro"), d.get("carburante")
    if cons and carb is not None and cons > 0:
        return carb / cons
    return None


def giri_rimasti(d):
    """Giri che mancano alla fine: dai giri totali o dal tempo rimasto e dal passo. None se non si sa."""
    tot, fatti = d.get("giri_totali"), d.get("giri_completati")
    if tot and tot < 1000 and fatti is not None:
        return max(0, int(tot) - int(fatti))
    tr, gm = d.get("tempo_rimasto_s"), _ms_valido(d.get("miglior_giro_ms")) or _ms_valido(d.get("ultimo_giro_ms"))
    if tr and gm:
        return int(math.ceil(tr / (gm / 1000.0))) + 1
    return None


def margine_benzina(d):
    """Giri di benzina che avanzano (negativo = mancano) o None."""
    g, r = giri_di_benzina(d), giri_rimasti(d)
    return None if g is None or r is None else g - r


def _asse(t):
    return (t[0] + t[1]) / 2.0, (t[2] + t[3]) / 2.0


def _giudizio_gomme(d):
    t = _quattro(d.get("temp_gomme"))
    if not t:
        return None
    basso, alto = box_radio.FINESTRA.get(d.get("gioco") or "ACC", (70, 100))
    if all(x < basso for x in t):
        return "fredde"
    if any(x > alto for x in t):
        return "calde"
    if any(x < basso for x in t):
        return "quasi pronte"
    return "in temperatura"


def r_benzina(d):
    c = d.get("carburante")
    if c is None:
        return NON_DATO
    t = "Benzina %s %s" % (_num(c, 1 if c < 20 else 0), unita(d))
    g = giri_di_benzina(d)
    if g is not None:
        t += ", %d giri" % int(g)
    return t + "."


def _giri(x):
    """«un giro» / «2 giri» / «1,5 giri»: mai «1 giri» né «0 giri»."""
    n = _num(x)
    return "un giro" if n == "1" else ("meno di un giro" if n == "0" else "%s giri" % n)


def r_basta_benzina(d):
    if d.get("carburante") is None:
        return NON_DATO
    m, g, r = margine_benzina(d), giri_di_benzina(d), giri_rimasti(d)
    if g is None:
        return NON_MISURATO
    if r is None:
        return "Benzina per %d giri. Non so quanti ne mancano." % int(g)
    if m >= 0.3:
        return "Sì, la benzina basta: avanzano %s." % _giri(m)
    if m >= 0:
        return "Sì, ma al limite: risparmia."
    return "No, mancano %s di benzina." % _giri(abs(m))


def litri_sosta(d):
    """Litri da aggiungere alla sosta: consumo medio per i giri che mancano, con mezzo giro di margine. None se non si sa."""
    if d.get("carburante") is None:
        return None
    cons, r = d.get("consumo_giro"), giri_rimasti(d)
    if d.get("gioco") == "F1 25" and not cons and d.get("giri_carburante_gioco"):
        cons = d["carburante"] / d["giri_carburante_gioco"] if d["giri_carburante_gioco"] > 0 else None
    if not cons or r is None:
        return None
    return max(0, int(math.ceil(cons * (r + 0.5) - d["carburante"])))


USURA_CAMBIO = 50      # per cento: dall'usura massima in su le gomme si cambiano


def gomme_alla_sosta(d):
    """(True/False/None, usura massima): None se l'usura non c'è."""
    u = _quattro(d.get("usura_gomme"))
    if not u:
        return None, None
    return max(u) >= USURA_CAMBIO, round(max(u))


def testo_sosta(d):
    """Cosa dice l'ingegnere alla sosta: litri da aggiungere e gomme sì o no. Mai «non posso»."""
    if d.get("carburante") is None and not _quattro(d.get("usura_gomme")):
        return NON_DATO
    cons, r = d.get("consumo_giro"), giri_rimasti(d)
    litri = litri_sosta(d)
    if litri is None:
        b = "Benzina: prima servono due giri puliti." if d.get("carburante") is not None and not cons else             "Benzina: non so quanti giri mancano." if d.get("carburante") is not None else "Benzina: dato non letto."
    elif litri == 0:
        b = "Benzina: non serve aggiungerne."
    else:
        b = "Metti %d %s." % (litri, unita(d))
    cambia, u = gomme_alla_sosta(d)
    g = "Gomme: non leggo l'usura." if cambia is None else "Gomme sì, usura %d per cento." % u if cambia else "Gomme no, usura %d per cento." % u
    return b + " " + g


def r_benzina_sosta(d):
    return testo_sosta(d)


def r_gomme(d):
    t, g = _quattro(d.get("temp_gomme")), _giudizio_gomme(d)
    if not t:
        return NON_DATO
    a, p = _asse(t)
    return "Gomme %s: davanti %d, dietro %d." % (g, round(a), round(p))


def r_pressioni(d):
    p = _quattro(d.get("pressioni"))
    if not p:
        return NON_DATO
    a, b = _asse(p)
    t = "Pressioni davanti %s, dietro %s." % (_v(a), _v(b))
    if (d.get("gioco") or "ACC") == "ACC":
        from . import pressioni as _p
        st = {_p.stato(round(x, 1)) for x in p}
        if st == {"bassa"}:
            t = t[:-1] + ": basse."
        elif st == {"alta"}:
            t = t[:-1] + ": alte."
        elif st == {"ok"}:
            t = t[:-1] + ": giuste."
    return t


def r_usura(d):
    u = _quattro(d.get("usura_gomme"))
    if not u:
        return NON_DATO
    a, p = _asse(u)
    return "Usura gomme: davanti %d per cento, dietro %d." % (round(a), round(p))


def _distacco(d, lato):
    k = "distacco_%s_ms" % lato
    v = d.get(k)
    if v is None:
        v = d.get("gap_lmu_%s_ms" % lato)
    return v


def r_davanti(d):
    v = _distacco(d, "davanti")
    if v is None or v <= 0:
        return NON_DATO
    return "Davanti hai %s." % box_radio.distacco_voce(v)


def r_dietro(d):
    v = _distacco(d, "dietro")
    if v is None or v <= 0:
        return NON_DATO
    return "Dietro hai %s." % box_radio.distacco_voce(v)


def r_posizione(d):
    p = d.get("posizione")
    if not p or p <= 0:
        return NON_DATO
    return "Posizione %d%s." % (int(p), " su %d" % d["auto_in_gara"] if d.get("auto_in_gara") else "")


def r_ultimo_giro(d):
    v = _ms_valido(d.get("ultimo_giro_ms"))
    return box_radio.tempo_voce(v) + "." if v else NON_DATO


def r_giro_migliore(d):
    v = _ms_valido(d.get("miglior_giro_ms"))
    return "Migliore: %s." % box_radio.tempo_voce(v) if v else NON_DATO


def r_delta(d):
    v = d.get("delta_ms")
    if v is None:
        return NON_DATO
    if abs(v) < 50:
        return "Delta a zero."
    return "Delta %s %s." % ("più" if v > 0 else "meno", box_radio.distacco_voce(v))


def r_rimasti(d):
    parti = []
    tr = d.get("tempo_rimasto_s")
    if tr and tr > 0:
        parti.append("%d minuti" % max(1, int(round(tr / 60.0))) if tr >= 90 else "%d secondi" % int(tr))
    tot, fatti = d.get("giri_totali"), d.get("giri_completati")
    if tot and tot < 1000 and fatti is not None:
        parti.append("%d giri" % max(0, int(tot) - int(fatti)))
    elif parti:
        n = giri_rimasti(d)                       # gara a tempo: i giri si stimano dal passo
        if n:
            parti.append("circa %d giri" % n if n > 1 else "circa un giro")
    if not parti:
        return NON_DATO
    return "Mancano %s." % " e ".join(parti)


def r_rientro(d):
    m, r = margine_benzina(d), giri_rimasti(d)
    g = giri_di_benzina(d)
    if m is not None and m < 0 and g is not None:
        return "Rientra entro %d giri: la benzina non basta." % max(0, int(g) - 1)
    u = _quattro(d.get("usura_gomme"))
    if u and max(u) >= 60:
        return "Gomme al %d per cento: rientra presto." % round(max(u))
    if m is None and u is None:
        return NON_DATO
    f = d.get("finestra_sosta")
    ideale = f.get("giro_ideale") if isinstance(f, dict) else None
    if isinstance(ideale, (int, float)) and not isinstance(ideale, bool) and ideale > 0:
        return "Per ora no. Finestra box al giro %d." % int(ideale)
    return "Per ora non serve rientrare."


def r_meteo(d):
    parti = []
    if d.get("meteo") and isinstance(d["meteo"], str):     # b02: per LMU e ACC «meteo» e' un insieme di campi, non una frase
        parti.append(str(d["meteo"]).capitalize())
    elif d.get("pioggia") is not None:
        parti.append("Pioggia" if d["pioggia"] > 0.05 else "Asciutto")
    if d.get("temp_asfalto") is not None:
        parti.append("asfalto %d" % round(d["temp_asfalto"]))
    if d.get("temp_aria") is not None:
        parti.append("aria %d" % round(d["temp_aria"]))
    if not parti:
        return NON_DATO
    parti[0] = parti[0][0].upper() + parti[0][1:]
    return ", ".join(parti) + "."


RISPOSTE = {"benzina": r_benzina, "basta_benzina": r_basta_benzina, "benzina_sosta": r_benzina_sosta, "gomme": r_gomme, "pressioni": r_pressioni,
            "usura": r_usura, "davanti": r_davanti, "dietro": r_dietro, "posizione": r_posizione, "ultimo_giro": r_ultimo_giro,
            "giro_migliore": r_giro_migliore, "delta": r_delta, "rimasti": r_rimasti, "rientro": r_rientro, "meteo": r_meteo}
SENZA_GIOCO = ("ripeti", "mi_senti", "briefing", "voce_vecchia", "voce_nuova", "muto", "essenziale", "coach")


def rispondi(codice, dati, ultima=None):
    """Risposta (max 12 parole) a una domanda fissa. `dati` = stato del gioco. Ripeti/livello/«mi senti» si trattano fuori di qui."""
    if codice == "mi_senti":
        return "Forte e chiaro."
    if codice == "ripeti":
        return regia_radio.accorcia(ultima, 40) if ultima else "Non ho ancora detto niente."
    if codice in RISPOSTA_VOCE:
        return RISPOSTA_VOCE[codice]
    if codice in CODICI_LIVELLO:
        return regia_radio.PAROLE_LIVELLO[codice]
    f = RISPOSTE.get(codice)
    if not f:
        return None
    d = dati or {}
    if not d.get("collegato"):
        return NON_COLLEGATO
    try:
        t = f(d)
    except Exception:
        t = NON_DATO
    return regia_radio.accorcia(t, MAX_PAROLE)
