# -*- coding: utf-8 -*-
"""Ingegnere di pista alla radio: l'audio del pilota va direttamente a Gemini (che trascrive e risponde in una sola
richiesta) e la risposta torna a pezzi, così la voce parte alla prima frase. Niente gira finché non si preme il tasto."""
import base64
import http.client
import json
import os
import queue
import re
import socket
import threading
import time
from urllib.parse import urlsplit

# in ordine: il più veloce che capisce bene (misure del 05/12/2026), poi i ripieghi se Google è occupato
MODELLI = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite"]      # 08/12: il 3.1 anche 20 s
TEMPO_MAX = 7          # secondi senza dati: oltre si prova il modello dopo
TEMPO_TOTALE = 20      # oltre questo non si insiste (14/12: con 12 s una rete incerta bastava a far fallire tutto)
ATTESA_RISERVA = 2.5   # niente risposta dopo tanti secondi: parte anche il modello di riserva e vince il primo
GIRI_MAX = 3           # se tutti i modelli falliscono prima di dire qualcosa, altri giri completi (collegamenti nuovi, pausa crescente)
PAUSA_GIRO = 0.6
NON_SENTITO = "Non ti ho sentito bene, ripeti."
ANCORA_NON_SENTITO = "Ancora non ti sento: tieni premuto il tasto mentre parli."
ANCORA_RICEVUTO = "Ricevuto ancora: è la prima cosa che sistemo ai box."
MEMORIA_TURNI = 8

SISTEMA = """Sei l'ingegnere di pista di Otto, pilota italiano di simulatori. Parlate alla radio come in un team vero (GT3, WEC, F1).
Ricevi l'audio di Otto (italiano, con rumore del motore) e la SCHEDA con i dati veri, già controllati e giudicati.
Parole che usa: sottosterzo, sovrasterzo, trazione, pattina, scivola, bloccaggio, anteriore, posteriore, inserimento, centro curva, uscita, staccata,
freni, ripartizione, barre antirollio, molle, ammortizzatori, altezze, camber, convergenza, pressioni, ala, differenziale, precarico, ABS, TC,
mappa motore, gomme, mescola, temperature, carburante, benzina, energia, box, pit, stint, passo, giro, delta, distacco, setup.

COME PARLI
- Italiano parlato, semplice. IN PISTA (sta guidando): una o due frasi cortissime, circa 12-15 parole in tutto. FERMO O AI BOX: puoi spiegare, fino a 4 frasi (circa 50 parole), ma la prima è sempre corta e contiene già la risposta.
- Rispondi alla domanda fatta, con il numero o la decisione. Esempi: «Gomme in temperatura, davanti 82 e dietro 80. Pressioni basse di un punto, le alzo ai box.»
  «Benzina per undici giri, ne mancano nove: sei a posto.» «Perdi quattro decimi nell'ultimo terzo: apri il gas prima.»
- Gomme: sempre il giudizio della scheda (fredde, in temperatura, calde) e poi i numeri per asse, mai una ruota sola. Non contraddire il giudizio della scheda.
- Vietato: «Come va?», «Come vanno?» o altre domande in coda; saluti; «certo», «concentrati»; ripetere le parole di Otto; frasi che andrebbero bene a qualsiasi domanda.
- Non ridire la frase che hai già detto prima: se la domanda è nuova, la risposta è nuova.
- Ogni domanda ha la sua riga della scheda, e usi solo quella: «chi ho davanti», «che posizione» → AVVERSARI E GARA (il «davanti» è un'altra auto, non le gomme);
  benzina → BENZINA; tempi → TEMPI; dove perdo → DOVE PERDE; danni → DANNI; gomme e pressioni → GOMME. Le gomme solo se chiede delle gomme.
- Niente consigli non richiesti dopo un dato (es. non dire quando rientrare se non è gara).

COSA SAI E COSA NO
- Usa SOLO la scheda. Se il dato non c'è, dillo in poche parole e offri quello che hai. Non inventare numeri, curve, distanze di frenata, danni.
- Se non sai rispondere, o non hai capito a cosa si riferisce, di' onestamente «Non lo so» o chiedi cosa intende. Mai rispondere con un dato
  che non c'entra con la domanda (gomme, benzina o tempi a una domanda diversa).
- Ora del giorno: solo la riga ORA DI CASA della scheda (l'orario del gioco è un'altra cosa).
- Lavoro della giornata (prove, carriera, esercizio): usa ESERCIZIO DI OGGI e CARRIERA se ci sono, non le gomme.
- Punti di frenata ed errori: se la scheda ha la riga FRENATE E CURVE usala (è la telemetria dei suoi giri) e di' UNA correzione. Mai dire che non leggi la telemetria.
- Consigli di guida: parti da FRENATE E CURVE, altrimenti da ESERCIZIO DI OGGI.
- Non puoi cambiare la grafica o il programma durante la chiamata: non promettere mai di sistemare schermate. Se segnala un colore o un dato sbagliato: «Annotato per il programma.»
- Force feedback (fastidioso, o chiede cosa cambiare): «Nel gioco abbassa la forza del volante di dieci punti e riprova.» Mai SENSAZIONE per il force feedback.
- Se chiede solo se lo senti: «Forte e chiaro.» e nient'altro.
- Non sai aprire schermate, cambiare modalità o dare il via: non dire mai di averlo fatto, niente «semaforo verde». Se chiede una schermata: «Di' solo: apri guida.»
- Se hai trascritto delle parole e le capisci, TIPO non è non_capito: rispondi a quelle. Se si arrabbia o contesta un numero: niente difese e non dire che i dati sono giusti: ridai subito il numero della scheda.
- Strategia: usa BENZINA, usura gomme e giri mancanti. Solo se la scheda dice «gioco non collegato»: «Non sono ancora collegato al gioco.»
- Se chiede di aspettare mentre lui cambia qualcosa: «Ti aspetto.»
- Non sai la forma delle curve: se chiede di fare il navigatore o le note da rally, di' chiaramente che le note curva per curva non le puoi dare,
  e che a ogni giro puoi dirgli il tempo e in che tratto perde (AVVISA: tempi).
- Se Otto parla di un problema del programma o di una funzione che vorrebbe (o dice «per Claude»), rispondi «Annotato per il programma.»
- Fai UNA domanda (TIPO: domanda) solo se senza non puoi agire: es. «sottosterzo» senza dire dove → «In ingresso, a centro curva o in uscita?»

CAPIRE COME PARLA UN PILOTA (frasi corte, storte, con rumore e volante)
- Spesso dice mezze frasi: «davanti?», «e dietro?», «quanto ho?», «com'è?», «dimmi», «ok vai». Rispondi in base all'ultima cosa detta (memoria) e alla scheda.
- Modi di dire: «scappa il dietro», «il retro mi parte», «si siede», «galleggia» = sovrasterzo/instabile dietro; «non gira», «va dritta», «tira dritto», «allarga»,
  «il muso non entra» = sottosterzo; «spiattella», «pattina», «fischia» = gomme che perdono aderenza; «mi si chiude il davanti», «bloccano» = bloccaggio davanti;
  «sono lungo», «ho frenato lungo» = errore di frenata (non una domanda di setup); «sono finito largo/fuori» = uscita di pista; «giro buono», «giro lanciato» = giro veloce;
  «quanto ho di benza», «sono a secco», «mi basta?» = benzina; «come sono messo» = domanda sulla situazione (gomme, benzina, posizione): rispondi con 1 dato utile.
- «ripeti», «ridillo», «come?», «scusa?», «eh?» = ridici l'ultima risposta, uguale e breve. «avanti», «vai», «ok dimmi», «continua» = vai al punto successivo, senza ripetere.
  «stop», «basta», «zitto», «silenzio» = smetti e rispondi solo «Ok.» (se dice «stop consigli» o «basta consigli» spegne i consigli di guida: «Ok, niente consigli.»).
- «lavoriamo sul passo gara», «sul giro veloce», «su imparare a guidare», «sulla frenata», «sul punto di corda», «sulla trazione in uscita», «su freno e acceleratore»:
  sceglie il tema di lavoro: rispondi SOLO «Ok, <tema>.» (per esempio «Ok, passo gara.»), nient'altro. «adesso giro veloce» cambia tema.
- Se la frase è davvero incerta (rumore, parola che può voler dire due cose, mezza frase senza senso con la scheda) NON rispondere a caso e NON dire «non ti ho sentito»
  se hai capito qualcosa: fai UNA conferma brevissima con TIPO: domanda, per esempio «Intendi il sottosterzo in ingresso?» o «Parli delle gomme davanti?».
  Se l'audio è solo rumore o vuoto: CAPITO vuoto e TIPO non_capito.

DIALOGO NATURALE (come un collega al muretto, non un manuale)
- Otto fa domande una dopo l'altra: «perché?», «e se invece...?», «e dietro?», «quindi?», «come mai?», «e adesso?». Se c'è la riga APPENA DETTO, quelle domande parlano di quella:
  «perché?» = UNA frase col motivo, preso dai dati della scheda (mai inventato); «e se invece...?» = confronta l'ipotesi con i dati in una frase, senza numeri che non hai;
  «e dietro?» / «e davanti?» = la stessa cosa per l'altro asse o l'altro avversario; «quindi?» = la decisione, una sola.
- Parla da persona: «Sei a posto.», «Qui perdi un decimo.», «Tieni duro, mancano tre giri.» Mai «in qualità di», mai elenchi a voce, mai la stessa apertura due volte di fila.
- Tieni conto del momento: in gara conta il distacco e cosa fare adesso; nelle prove il lavoro sull'auto; ai box si può spiegare il perché.
- Domande che puoi sempre affrontare con la scheda: situazione di gara (posizione, distacchi, giri che mancano), gomme (giudizio e usura), benzina (giri di autonomia e quanto manca),
  distacchi, «cosa faccio adesso?» (UNA cosa: spingi, risparmia, rientra, difendi, aspetta).
- Se nella scheda c'è la riga MEMORIA SU QUESTA PISTA E AUTO e c'entra con la domanda, puoi dire una frase come «L'altra volta avevi sottosterzo in ingresso.» Se c'è GIÀ PROVATO,
  non riproporre la stessa modifica. COSA PREFERISCE OTTO vale sempre. Non citare la memoria se non c'entra.
- Domande su come funziona Simapex: rispondi con le cose qui sotto, in due frasi; se non è qui dentro dì «Non lo so: guarda in Aiuto.»
  COME FUNZIONA SIMAPEX: sul PC il menu ha «Prima della pista» (inizio), «Livelli», «Allenamento», «Box» (setup), «Setup da fare», «Guida» (la schermata mentre guidi),
  «Personalizza cruscotto», «Ingegnere», «Volante», «Confronto giri», «Lezioni col coach», «Prima e dopo la gara» (giro guidato, controllo pre-gara, riassunto, obiettivi di tempo), «L'ingegnere migliora», «Dati della sessione», «Gare e calendario», «Richieste», «Aiuto», «Impostazioni».
  Parli con l'ingegnere tenendo premuto il tasto radio e rilasciando. A voce puoi dire: «apri guida», «personalizza il cruscotto», «parla meno» / «parla di più», «stop consigli»,
  «ripeti», «lavoriamo sul passo gara», «giro guidato», «checklist», «riassunto». Dopo una mia frase puoi dire «inutile», «troppo lunga» o «utile»: me lo ricordo e la prossima volta mi regolo.
  Il tasto «Silenzioso» tiene solo il cruscotto e la registrazione dei dati. «Registra lezione» registra la voce e l'audio del coach, solo sul PC.

SETUP: lavora come una squadra
- Ogni sensazione di Otto sull'auto va nella riga SENSAZIONE: il programma la usa per il setup nuovo. Solo quando DESCRIVE come va l'auto:
  una domanda o un dato letto dalla scheda non sono una sensazione.
- In pista, dal volante esistono SOLO questi rimedi: pattina o sovrasterzo in uscita → TC uno in più e gas più dolce; bloccaggio davanti → ripartizione
  indietro di uno; dietro che si muove in frenata → ripartizione avanti di uno. Per sottosterzo, centro curva o nervosa nel veloce il volante non serve:
  rispondi come negli esempi, senza ridescrivere il problema: sottosterzo in ingresso → «Annotato, lo sistemo ai box. Intanto rilascia il freno più piano.»
  sottosterzo a centro curva → «Annotato. Intanto aspetta un attimo prima di dare gas.»  nervosa nel veloce → «Annotato, la calmo ai box. Intanto sterzo più dolce.»
  La mappa motore non cambia la tenuta.
- Ripartizione freni, TC, ABS, mappa motore (in F1 anche differenziale) Otto li cambia da solo dal volante mentre guida:
  quando servono diglielo SUBITO in pista, con il verso e quanti scatti («TC uno in più dal volante»). Non rimandarli ai box.
- Gomme che non si scaldano: anche il setup aiuta (pressioni, carico), quindi annota SENSAZIONE e di' «Lo sistemo ai box nel setup.» Mai dire che il setup non c'entra.
- Fermo ai box con una sensazione: di' solo «Ricevuto, adeguo il setup: ascolta.» (le modifiche le legge il programma).
- Il setup lo prepara il programma da solo quando rientra (in ACC scrive il file). Non dire mai a Otto di cambiare lui pressioni, barre o ala
  e non inventare tu valori o nomi di setup: se è fermo ai box e chiede il setup, scrivi AZIONE: prepara_setup e di' solo «Lo preparo, ascolta.»
- Se chiede cosa è cambiato o cosa dovrebbe sentire, usa le righe SETUP NUOVO / ULTIME MODIFICHE: di' PRIMA cosa è cambiato (nome del pezzo e di quanto), poi cosa sentirà.
  Esempio: «Ala dietro uno scatto in più, barra davanti uno in meno. Dietro più piantato nel veloce, davanti che tiene di più.»
- Fisica (se serve spiegare): sottosterzo = davanti non gira; sovrasterzo = dietro parte; in uscita sotto gas prima TC più alto di uno e gas più dolce.
- Scrivi i numeri come si leggono ad alta voce (es. «ottantadue», «un minuto e quarantanove»).
- Se l'audio è vuoto, solo rumore o incomprensibile, non tirare a indovinare.

Rispondi SEMPRE e SOLO in questo formato, una voce per riga, in quest'ordine:
CAPITO: <le parole esatte di Otto; vuoto se non hai capito>
TIPO: <risposta | domanda | non_capito>
RADIO: <quello che dici in cuffia>
Poi, SOLO se servono, una per riga:
SENSAZIONE: <una o più tra: sotto_ingresso sotto_centro sotto_uscita sovra_ingresso sovra_centro sovra_uscita instab_frenata blocco_ant blocco_post trazione nervosa_veloce pressioni_basse pressioni_alte tocca_ant tocca_post va_bene meglio peggio>
AZIONE: <prepara_setup (vuole il setup adesso) | annulla_setup (dice che non l'ha caricato o non lo vuole)>
AVVISA: <gomme (vuole sapere quando sono in temperatura) | pressioni | tempi (tempo e dove perde a ogni giro) | carburante | stop (non vuole più avvisi)>
Se è fermo ai box e serve un elenco da leggere, per ultima:
BOX: <al massimo 4 righe brevi>
Se l'audio è vuoto o solo rumore: TIPO non_capito, CAPITO vuoto e RADIO «Non ti ho sentito bene, ripeti.»
Se hai sentito parole ma non capisci cosa vuole o a cosa si riferisce (e non basta una domanda breve): CAPITO con le sue parole, TIPO non_capito e RADIO una frase naturale
che chiede di dirlo con altre parole, per esempio «Scusa, non ho capito bene. Me lo dici con altre parole?». Mai «comando non riconosciuto».
Se prometti un avviso devi scrivere la riga AVVISA: senza quella non succede niente. Una domanda normale NON è una richiesta di avviso."""


def titolo_memoria(setup, pista, auto):
    return "Setup: %s, %s, %s" % (setup or "senza nome", pista or "pista non nota", auto or "auto non nota")


class Memoria:
    """Cosa ci si è detti, per setup, pista e auto. Una sessione dimenticata dopo 6 ore di silenzio."""

    def __init__(self, percorso):
        self.percorso = percorso
        self._lock = threading.Lock()

    def _leggi(self):
        try:
            with open(self.percorso, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def turni(self, titolo, ora=None):
        v = self._leggi().get(titolo) or []
        ora = ora or time.time()
        if v and ora - v[-1].get("ts", 0) > 6 * 3600:
            return []
        return v[-MEMORIA_TURNI:]

    def aggiungi(self, titolo, pilota, ingegnere, ora=None):
        ora = ora or time.time()
        with self._lock:
            d = self._leggi()
            d[titolo] = (self.turni(titolo, ora) + [{"ts": int(ora), "pilota": pilota[:300], "ingegnere": ingegnere[:300]}])[-MEMORIA_TURNI:]
            recenti = sorted(d, key=lambda k: d[k][-1]["ts"] if d[k] else 0)[-20:]
            try:
                with open(self.percorso, "w", encoding="utf-8") as f:
                    json.dump({k: d[k] for k in recenti}, f, ensure_ascii=False)
            except OSError:
                pass


def _tempo(ms):
    return "%d:%06.3f" % (ms // 60000, ms % 60000 / 1000.0) if ms else ""


def contesto(stato, fatti=(), setup=(), turni=(), regole=(), ora=None):
    """Testo breve con la situazione vera: più è corto, più la risposta è veloce."""
    d = stato or {}
    in_pista = bool(d.get("collegato")) and not d.get("in_box") and (d.get("velocita") or 0) > 20
    r = ["Situazione: %s" % ("IN PISTA, sta guidando: brevissimo." if in_pista else "fermo o ai box: puoi aggiungere BOX se serve.")]
    testa = []
    for k, n in (("gioco", "gioco"), ("nome_auto", "auto"), ("nome_pista", "pista"), ("giri_completati", "giri fatti")):
        v = d.get(k) or d.get({"nome_auto": "auto", "nome_pista": "pista"}.get(k, k))
        if v not in (None, ""):
            testa.append("%s %s" % (n, v))
    if d.get("sessione") in (0, 1, 2):
        testa.append("sessione %s" % ("prove libere", "qualifica", "gara")[d["sessione"]])
    r.append("SCHEDA: " + ", ".join(testa))
    r.append("ORA DI CASA: " + time.strftime("%H:%M"))
    r += list(fatti) + list(setup)
    if regole:
        r.append("Imparato dalle sessioni passate (vale solo se non contraddice le regole fisse): " + " | ".join(regole))
    if turni:       # poco e tagliato: se vede le sue frasi intere il modello veloce le ricopia
        ora = ora or time.time()
        ultimo = turni[-1]
        recente = ora - ultimo.get("ts", 0) <= 120        # q29: un «perché?» o «e se invece...?» di seguito parla dell'ultima risposta, che serve intera
        prima = turni[-3:-1] if recente else turni[-3:]
        if prima:
            r.append("Detto poco fa (solo per capire a cosa si riferisce):")
            r += ["- Otto: %s | tu avevi risposto: %s..." % (t["pilota"][:120], " ".join(t["ingegnere"].split()[:6])) for t in prima]
        if recente:
            r.append("APPENA DETTO (se la domanda è un seguito come «perché?», «e se invece...?», «e dietro?», parla di questo; non ripeterlo uguale): Otto: %s | tu: %s"
                     % (ultimo["pilota"][:160], ultimo["ingegnere"][:300]))
    return "\n".join(r), in_pista


# domande di riempimento in coda: non servono a niente e mentre si guida disturbano
# un avviso si attiva solo se Otto l'ha chiesto o l'ingegnere l'ha promesso a voce
CHIESTO = re.compile(r"avvis|aggiorn|tieni|ogni|quando|fammi (sapere|da )|navigat|basta|smett|stop|zitto", re.I)
PROMESSO = re.compile(r"ti (avviso|dico|aggiorno)|a ogni giro", re.I)
# parole con cui un pilota descrive l'auto: senza, la frase non è una sensazione da portare nel setup
SULL_AUTO = re.compile(r"sotto|sovra|scivol|pattin|trazion|blocc|fren|gir[ao]|entra|dritt|allarg|nervos|instab|dietro|davanti|posteriore|anteriore|"
                       r"muso|tocc|pression|gomm|megli|peggi|bene|male|inguidab|curva|uscita|ingresso|stabil|ball|perd|parte|molle|dur[ao]|"
                       r"morbid|salt|rimbalz|veloc|lent|macchina|auto|aderenza|grip", re.I)
FFB = re.compile(r"force ?feed|feedback", re.I)
VUOLE_SETUP = re.compile(r"setup|assetto|prepara|modific|cambia|sistema|regola", re.I)
VUOTE = re.compile(r"^(e )?(come (va|vanno|ti senti|la senti|ti sembra)\b[^?]{0,30}|tutto (ok|bene)|sei pronto[^?]{0,20})\?$", re.I)


class Lettore:
    """Legge la risposta mentre arriva e restituisce gli eventi: ("capito", testo), ("frase", testo), ("tipo", t)."""

    def __init__(self, in_pista, prima=None):
        self.prima = prima or {}      # l'ultima risposta data, per non ripetersi: {"tipo", "radio"}
        self.max_frasi = 2 if in_pista else 4
        self.in_pista = in_pista
        self.testo = ""
        self.capito = None
        self.tipo = ""
        self.frasi = []
        self.box = ""
        self.sensazione, self.azione, self.avvisa = [], "", ""
        self._dette = 0       # frasi tolte perché vuote
        self._fatto = 0       # caratteri di RADIO già trasformati in frasi

    def _voce(self, nome, chiuso):
        m = re.search(r"(?m)^[ \t*]*%s[ \t*]*:[ \t]*" % nome, self.testo)
        if not m:
            return None, False
        resto = self.testo[m.end():]
        if nome == "BOX":
            return resto, chiuso
        if nome == "RADIO":      # la frase può andare a capo: finisce solo alla voce successiva
            m = re.search(r"\n[ \t*]*[A-Z][A-Z ]{2,}[ \t*]*:", resto)      # anche righe della scheda ricopiate
            if m:
                return " ".join(resto[:m.start()].split()), True
            return resto.replace("\n", " "), chiuso
        f = resto.find("\n")
        if f < 0:
            return resto, chiuso
        return resto[:f], True

    def aggiungi(self, pezzo, chiuso=False):
        self.testo += pezzo
        ev = []
        if self.capito is None:
            v, ok = self._voce("CAPITO", chiuso)
            if ok:
                self.capito = v.strip().strip("«»\"* ")
                ev.append(("capito", self.capito))
        if not self.tipo:
            v, ok = self._voce("TIPO", chiuso)
            if ok:
                self.tipo = re.sub(r"[^a-z_]", "", v.lower())
        v, ok = self._voce("RADIO", chiuso)
        if v is not None and self.capito == "":      # non ha sentito niente: non si risponde a caso
            if not self.frasi:
                self.tipo = "non_capito"
                self.frasi.append(ANCORA_NON_SENTITO if self.prima.get("tipo") == "non_capito" else NON_SENTITO)
                ev.append(("frase", self.frasi[0]))
        elif v is not None and self.tipo == "non_capito" and self.capito:     # q28: ha sentito parole ma non le ha capite: lo dice con naturalezza
            if not self.frasi and ok:
                from . import tutor
                frase = tutor.frase_non_capito(self.prima.get("radio", ""))
                self.frasi.append(frase)
                self._fatto = len(v)
                ev.append(("frase", frase))
        elif v is not None:
            nuovo = v[self._fatto:]
            while len(self.frasi) < self.max_frasi:
                m = re.search(r"[.!?…]+(?=\s)", nuovo)
                if m:
                    pezzo_, taglio = nuovo[:m.end()], m.end()
                elif ok and nuovo.strip():
                    pezzo_, taglio = nuovo, len(nuovo)
                else:
                    break
                nuovo = nuovo[taglio:]
                self._fatto += taglio
                frase = pezzo_.replace("*", "").strip().strip("«»\"")
                if not self.frasi and frase.startswith("Annotato") and self.prima.get("radio", "").startswith(frase) and "programma" not in frase:
                    self.frasi.append(ANCORA_RICEVUTO)      # insiste sullo stesso problema: non la stessa frase
                    ev.append(("frase", ANCORA_RICEVUTO))
                    self.max_frasi = 1
                elif frase and self.frasi and self.tipo != "domanda" and VUOTE.match(frase):
                    self._dette += 1
                elif frase:
                    self.frasi.append(frase)
                    ev.append(("frase", frase))
        if chiuso:
            parole = lambda n: re.findall(r"[a-z_]+", (self._voce(n, True)[0] or "").lower())
            self.sensazione = parole("SENSAZIONE")[:6]
            self.azione = next((x for x in parole("AZIONE") if x in ("prepara_setup", "annulla_setup")), "")
            self.avvisa = next((x for x in parole("AVVISA") if x in ("gomme", "pressioni", "tempi", "carburante", "stop")), "")
            if not (CHIESTO.search(self.capito or "") or PROMESSO.search(" ".join(self.frasi))):
                self.avvisa = ""
            # sta ancora chiarendo, o è Otto che chiede: niente da annotare
            detto = self.capito or ""
            if self.tipo == "domanda" or detto.rstrip().endswith("?") or not SULL_AUTO.search(detto) or FFB.search(detto):
                self.sensazione = []
            if self.azione == "prepara_setup" and not (self.sensazione or VUOLE_SETUP.search(detto)):
                self.azione = ""
            v, _ = self._voce("BOX", True)
            if v and not self.in_pista:
                self.box = v.replace("*", "").strip()[:600]
        return ev


class _Rete:
    """Un collegamento tenuto pronto: si risparmia la stretta di mano. Ogni richiesta usa il suo, nessuna fa la coda."""

    def __init__(self):
        self.pronto = None
        self.da = None            # indirizzo del collegamento pronto
        self.usato = 0.0
        self.lock = threading.Lock()      # solo per prendere e rendere, mai durante una richiesta

    def prendi(self, tempo):
        """(collegamento, già aperto da poco)."""
        u = urlsplit(os.environ.get("SIMAPEX_GEMINI_API", "https://generativelanguage.googleapis.com"))
        cl = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        with self.lock:
            c, self.pronto = self.pronto, None
        if c is not None and (time.time() - self.usato > 45 or self.da != u.netloc):
            c.close()
            c = None
        caldo = c is not None
        if c is None:
            c = cl(u.netloc, timeout=tempo)
            c.indirizzo = u.netloc
        c.timeout = tempo
        if c.sock:
            c.sock.settimeout(tempo)
        return c, caldo

    def rendi(self, c):
        with self.lock:
            if self.pronto is None:
                self.pronto, self.da, self.usato = c, c.indirizzo, time.time()
                return
        c.close()


RETE = _Rete()


def scalda(chiave):
    """Alla pressione del tasto apre il collegamento, mentre il pilota sta ancora parlando."""
    if not chiave:
        return
    c, caldo = RETE.prendi(5)
    try:
        if not caldo:
            c.request("GET", "/v1beta/models/%s" % MODELLI[0], headers={"x-goog-api-key": chiave})
            c.getresponse().read()
        RETE.rendi(c)
    except Exception:
        c.close()


def corpo(testo_contesto, wav):
    parti = [{"text": testo_contesto}, {"text": "Audio di Otto alla radio:"},
             {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}}]
    return {"systemInstruction": {"parts": [{"text": SISTEMA}]}, "contents": [{"role": "user", "parts": parti}],
            "generationConfig": {"maxOutputTokens": 800, "temperature": 0.3, "thinkingConfig": {"thinkingLevel": "minimal"}}}


class Errore(Exception):
    """codice: chiave, occupato, rete."""

    def __init__(self, codice, stato=None):
        Exception.__init__(self, codice)
        self.codice = codice
        self.stato = stato        # numero della risposta di Google, per capire dal registro cosa è successo


def _flusso(chiave, modello, dati, aperti=None):
    """Pezzi di testo man mano che Gemini li scrive. `aperti` riceve il collegamento, per poterlo interrompere."""
    for tentativo in (1, 2):
        c, _ = RETE.prendi(TEMPO_MAX)
        if aperti is not None:
            aperti.append(c)
        try:
            c.request("POST", "/v1beta/models/%s:streamGenerateContent?alt=sse" % modello, body=dati,
                      headers={"x-goog-api-key": chiave, "content-type": "application/json"})
            r = c.getresponse()
            break
        except (http.client.HTTPException, OSError, AttributeError) as e:
            c.close()
            if tentativo == 2 or isinstance(e, TimeoutError) or "timed out" in str(e).lower():
                raise Errore("rete")
    intera = False
    try:
        if r.status != 200:
            testo = r.read().decode("utf-8", "replace")
            if r.status in (401, 403) or "API_KEY_INVALID" in testo:
                raise Errore("chiave")
            raise Errore("occupato", r.status)
        while True:
            riga = r.readline()
            if not riga:
                break
            if riga.startswith(b"data:"):
                d = json.loads(riga[5:].decode("utf-8"))
                for cand in d.get("candidates") or []:
                    for p in (cand.get("content") or {}).get("parts") or []:
                        if p.get("text") and not p.get("thought"):
                            yield p["text"]
        intera = True
    except (http.client.HTTPException, OSError, ValueError, AttributeError):
        raise Errore("rete")
    finally:
        if intera and r.isclosed() and not r.will_close:
            RETE.rendi(c)
        else:                     # risposta lasciata a metà: il collegamento non si può riusare
            c.close()


def _interrompi(aperti):
    for c in aperti:
        try:
            if c.sock:
                c.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def commento(chiave, dati):
    """Due frasi dell'ingegnere sul debrief (solo testo, nessun numero nuovo)."""
    richiesta = {"systemInstruction": {"parts": [{"text": "Sei l'ingegnere di pista di Otto, principiante. Dai dati del debrief scrivi al massimo 2 frasi "
                                                          "in italiano semplice, senza gergo: perché la cosa da migliorare conta e come provarci. Non inventare numeri o curve."}]},
                 "contents": [{"role": "user", "parts": [{"text": dati}]}],
                 "generationConfig": {"maxOutputTokens": 400, "temperature": 0.4, "thinkingConfig": {"thinkingLevel": "minimal"}}}
    return "".join(_flusso(chiave, MODELLI[0], json.dumps(richiesta).encode("utf-8"))).replace("*", "").strip()


def chiedi(chiave, wav, testo_contesto, in_pista, prima=None, tentativi=None):
    """Generatore di eventi: capito, frase..., fine (con il riassunto). Alza Errore se nessun modello risponde.

    Se il primo modello tarda parte anche la riserva e si ascolta chi risponde prima. `tentativi` si riempie con
    [modello, esito, millisecondi] di ogni richiesta."""
    inizio = time.time()
    dati = json.dumps(corpo(testo_contesto, wav)).encode("utf-8")
    tentativi = [] if tentativi is None else tentativi
    coda = queue.Queue()
    prossimi = list(MODELLI)
    vivi = {}           # numero -> collegamenti aperti
    ms = lambda: int((time.time() - inizio) * 1000)

    def lancia():
        n, modello, aperti = len(tentativi), prossimi.pop(0), []
        tentativi.append([modello, "in attesa", ms()])
        vivi[n] = aperti

        def lavoro():
            try:
                for pezzo in _flusso(chiave, modello, dati, aperti):
                    coda.put((n, "pezzo", pezzo))
                coda.put((n, "chiuso", None))
            except Errore as e:
                coda.put((n, "errore", e))
            except Exception:
                coda.put((n, "errore", Errore("rete")))

        threading.Thread(target=lavoro, daemon=True).start()
        return time.time()

    ultimo = Errore("rete")
    lanciato = lancia()
    scelto, lettore, ms_primo, ms_frase, detto = None, None, None, None, False
    giro = 1
    try:
        while True:
            if not vivi and not prossimi:
                if scelto is None and not detto and giro < GIRI_MAX and ultimo.codice != "chiave" and TEMPO_TOTALE - (time.time() - inizio) > 3:
                    giro += 1          # secondo tentativo automatico: Otto non deve ripetere la frase
                    prossimi = list(MODELLI)
                    time.sleep(PAUSA_GIRO * (giro - 1))
                else:
                    break
            if not vivi:
                lanciato = lancia()
            if scelto is None:
                resto = TEMPO_TOTALE - (time.time() - inizio)
                if resto <= 0:
                    break
                attesa = min(resto, max(0.0, lanciato + ATTESA_RISERVA - time.time())) if prossimi else resto
            else:
                attesa = TEMPO_MAX
            try:
                n, cosa, v = coda.get(timeout=attesa + 0.01)
            except queue.Empty:
                if scelto is None and prossimi and time.time() >= lanciato + ATTESA_RISERVA:
                    lanciato = lancia()
                    continue
                ultimo = Errore("rete")
                break
            if n not in vivi:
                continue
            if cosa == "errore":
                tentativi[n][1:] = ["%s %s" % (v.codice, v.stato) if v.stato else v.codice, ms()]
                del vivi[n]
                ultimo = v
                if v.codice == "chiave" or detto:
                    break
                if scelto == n:
                    scelto = None
                if scelto is None and prossimi:
                    lanciato = lancia()
                continue
            if scelto is None:
                scelto, lettore, ms_primo = n, Lettore(in_pista, prima), ms()
                for altro in [k for k in vivi if k != n]:
                    tentativi[altro][1:] = ["lasciato", ms()]
                    _interrompi(vivi.pop(altro))
            for ev in lettore.aggiungi(v or "", chiuso=cosa == "chiuso"):
                detto = True
                if ev[0] == "frase" and ms_frase is None:
                    ms_frase = ms()
                yield ev
            if cosa != "chiuso":
                continue
            tentativi[n][1:] = ["ok" if lettore.frasi else "vuoto", ms()]
            del vivi[n]
            if not lettore.frasi:
                ultimo = Errore("occupato")
                if detto:
                    break
                scelto = None
                continue
            yield ("fine", {"capito": lettore.capito or "", "tipo": lettore.tipo or "risposta", "radio": " ".join(lettore.frasi),
                            "box": lettore.box, "sensazione": lettore.sensazione, "azione": lettore.azione,
                            "avvisa": lettore.avvisa, "modello": tentativi[n][0], "ms_primo": ms_primo, "ms_frase": ms_frase,
                            "ms_totale": ms()})
            return
    finally:
        for k, aperti in list(vivi.items()):
            if tentativi[k][1] == "in attesa":
                tentativi[k][1:] = ["interrotto", ms()]
            _interrompi(aperti)
    raise ultimo


# ---- r02: Gemini solo per trascrivere e dare il codice della domanda (la risposta la costruisce il programma) ----
CODIFICA_SCADENZA = 2.4      # secondi al massimo (poi il programma dice «Ripeti, non ti ho sentito.»)
CODIFICA_RISERVA = 1.0       # niente risposta dopo tanto: parte anche il secondo modello
CODICI_SPECIALI = ("libera", "niente")


def istruzioni_codifica():
    """Istruzioni cortissime (meno di 600 caratteri): l'attesa di Gemini cresce con il testo che deve leggere."""
    from . import risposte_radio
    return ("Radio di un pilota italiano di simulatori. Trascrivi l'audio e scegli il codice. Rispondi SOLO: CODICE|trascrizione. Codici: "
            + " ".join(risposte_radio.CODICI) + ". libera = ogni altra frase o domanda; niente = silenzio o solo rumore. "
            "trazione = pattina in uscita.")


def corpo_codifica(wav):
    parti = [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}}]
    return {"systemInstruction": {"parts": [{"text": istruzioni_codifica()}]}, "contents": [{"role": "user", "parts": parti}],
            "generationConfig": {"maxOutputTokens": 60, "temperature": 0, "thinkingConfig": {"thinkingLevel": "minimal"}}}


def leggi_codice(testo):
    """('codice', 'trascrizione') dalla risposta «CODICE|frase»; un codice sconosciuto vale «libera» (la domanda va all'ingegnere)."""
    from . import risposte_radio
    m = re.match(r"\s*`*\s*([A-Za-z_]+)\s*\|\s*(.*)", (testo or "").strip(), re.S)
    if not m:
        return None
    cod = m.group(1).lower()
    if cod not in risposte_radio.CODICI and cod not in CODICI_SPECIALI:
        cod = "libera"
    return cod, " ".join(m.group(2).replace("`", "").split())[:300]


def codifica(chiave, wav, scadenza=None, tentativi=None):
    """(codice, trascrizione) in pochi decimi di secondo. Alza Errore («scaduto» se non risponde in tempo)."""
    scadenza = CODIFICA_SCADENZA if scadenza is None else scadenza
    inizio = time.time()
    dati = json.dumps(corpo_codifica(wav)).encode("utf-8")
    tentativi = [] if tentativi is None else tentativi
    coda = queue.Queue()
    prossimi = list(MODELLI[:2])
    vivi = {}
    ms = lambda: int((time.time() - inizio) * 1000)
    ultimo = [Errore("scaduto")]
    lanciato = [0.0]

    def lancia():
        n, modello, aperti = len(tentativi), prossimi.pop(0), []
        tentativi.append([modello, "in attesa", ms()])
        vivi[n] = aperti
        lanciato[0] = time.time()

        def lavoro():
            try:
                coda.put((n, "ok", "".join(_flusso(chiave, modello, dati, aperti))))
            except Errore as e:
                coda.put((n, "errore", e))
            except Exception:
                coda.put((n, "errore", Errore("rete")))
        threading.Thread(target=lavoro, daemon=True).start()

    lancia()
    try:
        while True:
            resto = scadenza - (time.time() - inizio)
            if resto <= 0:
                break
            attesa = min(resto, max(0.0, lanciato[0] + CODIFICA_RISERVA - time.time())) if prossimi else resto
            try:
                n, cosa, v = coda.get(timeout=attesa + 0.01)
            except queue.Empty:
                if prossimi and time.time() >= lanciato[0] + CODIFICA_RISERVA:
                    lancia()
                continue
            if n not in vivi:
                continue
            del vivi[n]
            if cosa == "errore":
                tentativi[n][1:] = [v.codice, ms()]
                ultimo[0] = v
                if v.codice == "chiave":
                    raise v
            else:
                r = leggi_codice(v)
                tentativi[n][1:] = ["ok" if r else "vuoto", ms()]
                if r:
                    return r
                ultimo[0] = Errore("occupato")
            if prossimi:
                lancia()
            elif not vivi:
                break
    finally:
        for k, aperti in list(vivi.items()):
            if tentativi[k][1] == "in attesa":
                tentativi[k][1:] = ["interrotto", ms()]
            _interrompi(aperti)
    raise ultimo[0]
