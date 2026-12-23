# -*- coding: utf-8 -*-
"""t02 «Ingegnere di setup»: dopo la sessione spiega 1-2 modifiche (cosa, perché) e, se può farlo in sicurezza,
prepara il file del setup nuovo.

- Il PERCHÉ è una frase didattica per ogni modifica («Sposto la ripartizione indietro di 0,5%: aiuta il muso a girare in ingresso»).
- ACC: file .json NUOVO (lo scrive squadra.scrivi_acc, mai sopra uno esistente).
- Le Mans Ultimate: file .svm NUOVO nella cartella setup di quella pista, copiato dal setup in uso con le sole modifiche.
  Il nome è chiaro («Simapex Spa 21-12 v2»). Non si sovrascrive mai (apertura in modo «x»).
  Il file si scrive SOLO se ogni riga da cambiare ha il formato letto da squadra.leggi_svm (`Nome=intero//commento`),
  compare una volta sola nella sua sezione e il nuovo valore è un intero >= 0; se anche una sola riga non è sicura
  non si scrive niente e restano le istruzioni a mano.
- F1 25: istruzioni a mano.
Qui niente rete, niente IA, niente lettura dal gioco."""
import glob
import os
import re
import time

MAX_PROPOSTE = 2          # «1-2 modifiche precise»

COSA = {
    "ala": "l'ala posteriore", "ala_ant": "l'ala anteriore", "barra_ant": "la barra antirollio davanti",
    "barra_post": "la barra antirollio dietro", "diff": "il precarico del differenziale", "tc": "il controllo di trazione",
    "abs": "l'ABS", "alt_ant": "l'altezza davanti", "alt_post": "l'altezza dietro", "bil": "la ripartizione dei freni",
}
for _i, _p in enumerate(("anteriore sinistra", "anteriore destra", "posteriore sinistra", "posteriore destra")):
    COSA["press%d" % _i] = "la pressione " + _p

# (id, verso) -> perché, in una frase che spiega l'effetto sull'auto
PERCHE = {
    ("ala", 1): "più carico dietro, così il posteriore resta incollato all'asfalto nel veloce e l'auto è più stabile",
    ("ala", -1): "meno resistenza all'aria, quindi più velocità in rettilineo (il dietro però è più leggero nel veloce)",
    ("ala_ant", 1): "più carico sul muso, così entra più deciso in curva",
    ("ala_ant", -1): "meno carico sul muso, così l'auto è più calma nel veloce",
    ("barra_ant", 1): "davanti più rigido, così l'auto cambia direzione più pronta",
    ("barra_ant", -1): "davanti più morbido, così le gomme davanti lavorano meglio e il muso tiene a centro curva",
    ("barra_post", 1): "dietro più rigido, così il muso gira di più a centro curva",
    ("barra_post", -1): "dietro più morbido, così le gomme dietro hanno più aderenza e trazione in uscita",
    ("diff", 1): "più precarico, così il dietro resta stabile in frenata e quando sollevi il gas",
    ("diff", -1): "meno precarico, così l'auto gira meglio nel lento e il dietro non spinge fuori in uscita",
    ("bil", 1): "più freno davanti, così il dietro resta stabile in staccata",
    ("bil", -1): "meno freno davanti, così le gomme davanti non si bloccano e il muso gira meglio in ingresso",
    ("tc", 1): "più controllo di trazione, così le ruote dietro pattinano meno quando dai gas in uscita",
    ("tc", -1): "meno controllo di trazione, così in uscita c'è più spinta (il gas va dosato)",
    ("abs", 1): "più ABS, così in frenata si bloccano meno le ruote",
    ("abs", -1): "meno ABS, così il freno è più diretto (ma bloccare è più facile)",
    ("alt_ant", 1): "muso più alto, così il fondo non tocca terra ad alta velocità",
    ("alt_ant", -1): "muso più basso, così c'è più carico e più inserimento (attento ai cordoli)",
    ("alt_post", 1): "dietro più alto, così il fondo non tocca terra ad alta velocità",
    ("alt_post", -1): "dietro più basso, così l'auto è più stabile nel veloce",
}
for _i in range(4):
    PERCHE[("press%d" % _i, 1)] = "più pressione, così la gomma lavora meno schiacciata e scalda di meno nel centro"
    PERCHE[("press%d" % _i, -1)] = "meno pressione, così la gomma ha più impronta a terra e più aderenza"


def _num(x):
    return ("%.2f" % x).rstrip("0").rstrip(".").replace(".", ",")


def quanto(gioco, ident, delta, unita_scatti):
    """«0,5%», «2 scatti», «1» per la frase."""
    n = _num(abs(delta))
    if ident == "bil" and unita_scatti == "%":
        return n + "%"
    if unita_scatti == "scatti":
        return "%s %s" % (n, "scatto" if n == "1" else "scatti")
    return n


def frase(gioco, ident, passi, delta, unita):
    """«Sposto la ripartizione dei freni indietro di 0,5%: meno freno davanti, così ...» (una frase sola)."""
    verso = 1 if passi > 0 else -1
    cosa = COSA.get(ident, ident)
    q = quanto(gioco, ident, delta, unita)
    if ident == "bil":
        az = "Sposto %s %s di %s" % (cosa, "in avanti" if verso > 0 else "indietro", q)
    else:
        az = "%s %s di %s" % ("Aumento" if verso > 0 else "Riduco", cosa, q)
    why = PERCHE.get((ident, verso))
    return "%s: %s." % (az, why) if why else "%s." % az


def risultato(esito, ritorno=False):
    """Cosa è successo dopo la modifica: tenuta, tornata indietro o ancora da vedere."""
    if ritorno:
        return "era il ritorno al setup di prima"
    if esito == "peggio":
        return "tornata indietro (è andata peggio)"
    if esito == "meglio":
        return "tenuta (è andata meglio)"
    if esito in ("uguale", "partenza"):
        return "tenuta (nessuna differenza)"
    return "da vedere nella prossima sessione"


# ---------------------------------------------------------------- file .svm di Le Mans Ultimate

_RIGA = re.compile(r"^(\s*)(\w+)=(-?\d+)(\s*//.*)?$")
_SEZ = re.compile(r"^\s*\[(\w+)\]\s*$")


def trova_svm(cartella_utente, nome):
    """Percorso del file <nome>.svm dentro Settings/<pista>/ (il più recente se ce ne sono più d'uno) o None."""
    if not cartella_utente or not nome:
        return None
    for b in (cartella_utente, os.path.join(cartella_utente, "player")):
        f = glob.glob(os.path.join(glob.escape(b), "Settings", "*", glob.escape(nome) + ".svm"))
        if f:
            return max(f, key=os.path.getmtime)
    return None


def nome_nuovo(cartella, pista_corta, ora=None):
    """«Simapex Spa 21-12 v2»: la prima versione libera dalla v2 in poi. Mai un nome già presente."""
    giorno = time.strftime("%d-%m", time.localtime(ora or time.time()))
    v = 2
    while os.path.exists(os.path.join(cartella, "Simapex %s %s v%d.svm" % (pista_corta, giorno, v))):
        v += 1
    return "Simapex %s %s v%d" % (pista_corta, giorno, v)


def _cambia(righe, sezione, nome, passo_tot):
    """Cambia UNA riga `nome=N//commento` nella sezione. Ritorna {prima, dopo, etichetta, riga} o None se non è sicuro."""
    trovate, sez = [], ""
    for i, r in enumerate(righe):
        m = _SEZ.match(r)
        if m:
            sez = m.group(1).upper()
            continue
        m = _RIGA.match(r)
        if m and sez == sezione and m.group(2) == nome:
            trovate.append((i, m))
    if len(trovate) != 1:
        return None
    i, m = trovate[0]
    prima = int(m.group(3))
    dopo = prima + int(passo_tot)
    if dopo < 0 or int(passo_tot) != passo_tot:
        return None
    com = (m.group(4) or "").strip()[2:].strip()
    mp = re.match(r"^P(\d+)$", com)
    if mp and int(mp.group(1)) != prima + 1:       # il commento dice un'altra cosa del numero: il formato non è quello atteso
        return None
    if mp:
        etichetta, nuovo_com = "P%d" % (dopo + 1), "//P%d" % (dopo + 1)
    else:
        etichetta = "%d (era %d)" % (dopo, prima)
        nuovo_com = "//Simapex: era %d%s" % (prima, (" " + com) if com else "")
    return {"prima": prima, "dopo": dopo, "etichetta": etichetta, "riga": i,
            "testo": "%s%s=%d%s" % (m.group(1), nome, dopo, nuovo_com), "da": com}


def scrivi_svm(cartella_utente, sorgente, nome, richieste):
    """Crea <nome>.svm nella stessa cartella di <sorgente>.svm.
    `richieste`: [{id, chiave:(sezione, nome), passi: intero}] solo per le voci che hanno una riga nel file.
    Ritorna ({id: {prima, dopo, etichetta}}, percorso) oppure (None, motivo) se anche una sola riga non è sicura
    (allora NON si scrive niente)."""
    src = trova_svm(cartella_utente, sorgente)
    if not src:
        return None, "Il setup in uso non si trova tra i file del gioco."
    if not richieste:
        return None, "Niente da scrivere nel file."
    try:
        with open(src, "rb") as h:
            grezzo = h.read(400000)
        testo = grezzo.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None, "Non riesco a leggere il file del setup."
    fine = "\r\n" if "\r\n" in testo else "\n"
    righe = testo.split(fine)
    fatte, vistisi = {}, set()
    for q in richieste:
        sez, nm = q["chiave"]
        if (sez, nm) in vistisi:
            return None, "La voce «%s» compare due volte nelle richieste." % nm
        vistisi.add((sez, nm))
        c = _cambia(righe, sez, nm, q["passi"])
        if not c:
            return None, "La riga %s/%s del file non ha il formato che conosco: non scrivo niente." % (sez, nm)
        fatte[q["id"]] = c
    for c in fatte.values():
        righe[c["riga"]] = c["testo"]
    cartella = os.path.dirname(src)
    dest = os.path.join(cartella, nome + ".svm")
    try:
        with open(dest, "xb") as h:        # «x»: se il file c'è già, errore: non si sovrascrive mai
            h.write(fine.join(righe).encode("utf-8"))
    except OSError:
        return None, "Non sono riuscito a scrivere il file nuovo. Nessun tuo file è stato toccato."
    _osserva_scrittura(src, grezzo, dest)
    return {k: {x: v[x] for x in ("prima", "dopo", "etichetta", "da")} for k, v in fatte.items()}, dest


OSSERVA = [None]      # y01: funzione (creato, leggibile, prima_intatto) per il controllo delle prove


def _osserva_scrittura(src, grezzo, dest):
    """y01: dopo la scrittura si rilegge il file nuovo e quello di prima (solo i due file del setup, mai il gioco)."""
    if not OSSERVA[0]:
        return
    try:
        creato = os.path.exists(dest)
        try:
            with open(dest, "rb") as h:
                nuovo = h.read(400000)
            leggibile = bool(nuovo.strip()) and nuovo.decode("utf-8") is not None
        except (OSError, UnicodeDecodeError):
            leggibile = False
        try:
            with open(src, "rb") as h:
                intatto = h.read(400000) == grezzo
        except OSError:
            intatto = False
        OSSERVA[0](creato, leggibile, intatto)
    except Exception:
        pass
