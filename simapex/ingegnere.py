# -*- coding: utf-8 -*-
"""Ingegnere di pista: risponde a una domanda del pilota usando i dati in diretta (Claude, a pagamento, chiave sul PC)."""
from . import claude_api

SISTEMA = ("Sei l'ingegnere di pista di un pilota italiano di simulatori (Assetto Corsa Competizione GT3, Le Mans Ultimate oppure F1 25). "
           "Rispondi in italiano semplice, in massimo 2 frasi brevissime (se non ti dico altro), come alla radio: niente elenchi, niente termini difficili. "
           "Usa solo i dati che ricevi; se un dato manca dillo e non inventare. Se la domanda riguarda il setup, rispondi in modo "
           "generale e suggerisci di usare la schermata Setup. ABS, controllo di trazione e mappa motore le cambia solo il pilota: "
           "puoi consigliarli, mai darli per cambiati. "
           "Parla come un collega al muretto, non come un manuale: «Sei a posto.», «Qui perdi un decimo.». "
           "Il pilota puo' fare domande di seguito («perche?», «e se invece...?», «e dietro?», «quindi?»): se c'e' la conversazione appena fatta, "
           "quelle domande parlano dell'ultima risposta: «perche?» = una frase col motivo preso dai dati; «e se invece...?» = confronta l'ipotesi con i dati senza inventare numeri. "
           "Se ricevi MEMORIA di cose dette dal pilota altre volte puoi citarle in una frase solo se c'entrano con la domanda, e non riproporre una modifica gia' provata. "
           "Domande su come funziona Simapex: il PC ha quattro voci in alto (Pista, Sessione, Calendario, Garage) e la rotellina (Impostazioni e Archivio); nell'Archivio e in Sessione ci sono Prima della pista, Progressi, Allenamento, Box, Setup da fare, Guida, Personalizza cruscotto, Ingegnere, Volante, "
           "Confronto giri, Lezioni col coach, L'ingegnere migliora, Dati della sessione, Gare e calendario, Richieste, Aiuto, Impostazioni; "
           "la radio si usa tenendo premuto il tasto radio; a voce: «apri guida», «parla meno», «parla di piu'», «inutile», «troppo lunga», «utile». "
           "Se non lo sai di' «Non lo so: guarda in Aiuto». ")
LUNGHEZZA = {"pista": "In pista sta guidando: UNA frase cortissima (massimo 12 parole).",
             "box": "E' fermo o ai box: puoi spiegare, al massimo 4 frasi brevi, la prima con la risposta."}

TIPI = {0: "prove libere", 1: "qualifica", 2: "gara", 3: "giro lanciato"}


def contesto(d):
    """Testo con i dati utili dell'istantanea mandata dalla pagina."""
    r = []
    for k, n in (("gioco", "Gioco"), ("nome_auto", "Auto"), ("auto", "Codice auto"), ("nome_pista", "Pista"), ("pista", "Codice pista"), ("giri_completati", "Giri fatti"), ("giri_totali", "Giri totali"),
                 ("posizione", "Posizione"), ("ultimo_giro", "Ultimo giro"), ("miglior_giro", "Giro migliore"), ("carburante", "Carburante"),
                 ("consumo_giro", "Consumo a giro"), ("giri_stimati", "Giri che restano col carburante"), ("pressioni", "Pressioni gomme (AS, AD, PS, PD)"),
                 ("temp_gomme", "Temperature gomme (AS, AD, PS, PD)"), ("usura_gomme", "Usura gomme %"), ("mescola", "Mescola"), ("energia_virtuale", "Energia virtuale % (Le Mans Ultimate)"), ("classe", "Classe"),
                 ("eta_gomme", "Giri delle gomme"), ("temp_aria", "Aria C"), ("temp_asfalto", "Asfalto C"), ("tempo_rimasto_s", "Secondi rimasti"),
                 ("safety_car", "Safety car"), ("meteo", "Meteo"), ("distacco_davanti_ms", "Distacco dalla macchina davanti (ms)"),
                 ("distacco_dietro_ms", "Vantaggio sulla macchina dietro (ms)"), ("ultimo_davanti_ms", "Ultimo giro di quello davanti (ms)"),
                 ("ultimo_dietro_ms", "Ultimo giro di quello dietro (ms)"), ("ers_pct", "Batteria ERS %"), ("setup_f1", "Setup F1 attuale"), ("blocchi", "Blocchi in frenata in questa sessione")):
        if d.get(k) not in (None, "", []):
            r.append("%s: %s" % (n, d[k]))
    if d.get("sessione") in TIPI:
        r.append("Sessione: %s" % TIPI[d["sessione"]])
    return "\n".join(r) or "Nessun dato in diretta (gioco non collegato)."


SISTEMA_PIANO = ("Sei la squadra ai box (ingegnere di pista, ingegnere ai box e meccanici) di un pilota italiano di simulatori "
                 "(Assetto Corsa Competizione GT3, Le Mans Ultimate oppure F1 25). Prepari il piano per la prossima uscita in pista. Rispondi in italiano "
                 "semplice, una riga breve per voce (Carburante, Gomme, Mappa motore, Quando spingere, Quando risparmiare), senza "
                 "elenchi puntati e senza termini difficili. Usa solo i dati ricevuti e il piano base; se un numero manca dillo. "
                 "ABS, controllo di trazione e mappa motore le cambia solo il pilota: consigliale, non darle per fatte. "
                 "Le regole esatte del gioco o del server possono cambiare: ricorda di controllarle quando conta.")


SISTEMA_SETUP_LMU = ("Sei l'ingegnere di pista di un pilota italiano di Le Mans Ultimate. Il pilota cambia il setup da solo nel garage del gioco. "
                     "Proponi UNA sola modifica di setup alla volta (al massimo due se strettamente legate), con il nome del parametro come "
                     "appare nel garage di Le Mans Ultimate, la direzione e di quanto (in scatti), e il motivo in una frase semplice; poi una "
                     "riga su cosa deve aspettarsi in pista. Collega la sensazione alla fase della curva (frenata, ingresso, centro, uscita). "
                     "Usa pressioni e temperature delle gomme se le ricevi. Italiano semplice, al massimo 5 righe brevi. "
                     "Se un dato manca non inventarlo. ABS, controllo di trazione e mappa motore li regola il pilota: puoi consigliarli.")


def storia_testo(storia):
    """Le ultime domande e risposte, per i seguiti («perche?»): solo testo corto, al massimo tre scambi."""
    out = []
    for x in (storia if isinstance(storia, list) else [])[-3:]:
        if isinstance(x, dict) and str(x.get("q") or "").strip() and str(x.get("r") or "").strip():
            out.append("- Pilota: %s | Tu: %s" % (str(x["q"]).strip()[:160], str(x["r"]).strip()[:300]))
    return "\n".join(out)


def rispondi(chiave, domanda, dati, piano=False, setup_lmu=False, storia=None, momento=None, memoria=()):
    lungo = piano or setup_lmu
    domanda = str(domanda or "").strip()[:2500 if lungo else 500]
    if not domanda:
        raise RuntimeError("Scrivi una domanda.")
    extra = ""
    if not lungo:
        h = storia_testo(storia)
        if h:
            extra += "\n\nConversazione appena fatta (l'ultima e' la piu' recente):\n" + h
        m = [str(x) for x in (memoria or ())][:4]
        if m:
            extra += "\n\n" + "\n".join(m)
        if momento in LUNGHEZZA:
            extra += "\n\n" + LUNGHEZZA[momento]
    testo, _ = claude_api.chiedi(chiave, "Dati in diretta:\n%s%s\n\nDomanda del pilota: %s" % (contesto(dati or {}), extra, domanda),
                                 modello=claude_api.MODELLO if lungo else claude_api.MODELLO_PROVA,
                                 sistema=SISTEMA_SETUP_LMU if setup_lmu else SISTEMA_PIANO if piano else SISTEMA,
                                 max_token=600 if lungo else 90 if momento == "pista" else 220)
    return testo.strip()
