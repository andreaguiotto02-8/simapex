# -*- coding: utf-8 -*-
"""Mappa dei tasti del Logitech G29 approvata (03/12/2026). È l'UNICA fonte: app, schede e documenti partono da qui.
«foto» = numero sulla figura numerata; «windows» = numero letto dal computer (joy.cpl). Simapex non scrive nulla nei giochi."""

# foto: (nome del tasto, numeri Windows)   la croce non ha un numero: Windows la legge a parte
TASTI = {
    1: ("Paletta sinistra", (6,)), 2: ("Paletta destra", (5,)), 3: ("Croce", ()), 4: ("Triangolo", (4,)),
    5: ("Cerchio", (3,)), 6: ("Quadrato", (2,)), 7: ("X", (1,)), 8: ("L2", (8,)), 9: ("R2", (7,)),
    10: ("L3", (12,)), 11: ("R3", (11,)), 12: ("+", (20,)), 13: ("−", (21,)), 14: ("Manopola rossa / Invio", (24,)),
    15: ("Share", (9,)), 16: ("Options", (10,)), 17: ("PS", (25,)),
}
GIOCHI = ("ACC", "Le Mans Ultimate", "F1 25")
# (tasti della foto, ACC, Le Mans Ultimate, F1 25). Nelle coppie il primo aumenta, il secondo diminuisce.
RIGHE = (
    ((1, 2), "Marce giù / su", "Marce giù / su", "Marce giù / su"),
    ((3,), "Navigazione MFD", "Navigazione MFD", "Navigazione MFD"),
    ((4,), "Fari", "Fari", "Sorpasso / DRS"),
    ((5,), "Radio Simapex (parla)", "Radio Simapex (parla)", "Radio Simapex (parla)"),
    ((6,), "MFD avanti", "MFD avanti", "MFD (unico tasto)"),
    ((7,), "MFD indietro", "MFD indietro", "Parlare con l'ingegnere (radio del gioco)"),
    ((8, 10), "Bilanciamento freni + / −", "Ripartizione freni + / −", "Bilanciamento freni + / −"),
    ((9, 11), "TC1 + / −", "TC + / −", "Differenziale + / −"),
    ((12, 13), "Mappa motore + / −", "Mappa motore + / −", "Modalità ERS + / −"),
    ((14,), "Limitatore pit", "Limitatore pit", "Limitatore pit"),
    ((15, 16), "ABS + / −", "Migrazione frenata + / −", "Liberi (per ora)"),
    ((17,), "Pausa", "Pausa", "Pausa"),
)
SENZA_TASTO = "TC2 (ACC), TC cut e ABS (Le Mans Ultimate), barre antirollio, richiesta pit, visuale e replay, controllo all'IA."
VERIFICA = "I nomi dei comandi nei giochi sono da controllare nel gioco al primo uso."
ISTRUZIONI = {
    "ACC": ("Opzioni → Controlli → scegli il G29.",
            "Assegna: marce, fari, Cycle MFD avanti (6) e indietro (7), Brake Bias, TC, Engine Map, Pit Limiter, ABS, Pausa.",
            "Croce: MFD su, giù, sinistra, destra.",
            "Il tasto 5 lascialo vuoto nei comandi di guida: è la radio di Simapex.",
            "Salva il profilo con il nome SIMAPEX."),
    "Le Mans Ultimate": ("Prima fai una copia del profilo dei comandi.",
            "Impostazioni → Controlli → G29.",
            "Assegna: marce, Headlights, MFD successivo (6) e precedente (7), Brake Bias, TC, Motor Map, Speed Limiter, Brake Migration, Pausa.",
            "Croce: spostamenti e valori del menu MFD. Il tasto 5 lascialo vuoto."),
    "F1 25": ("Impostazioni → Controlli → G29 → Modifica mappatura.",
            "Assegna: marce, sorpasso e DRS sul 4, MFD sul 6, radio del gioco sul 7.",
            "Bilanciamento freni su 8 / 10, differenziale su 9 / 11, modalità ERS su 12 / 13, limitatore sul 14, pausa sul 17.",
            "Croce per il menu MFD. Il tasto 5 lascialo vuoto; 15 e 16 restano liberi. Salva come SIMAPEX."),
}

RADIO_FOTO = 5
RADIO = TASTI[RADIO_FOTO][1][0]                                  # numero Windows del tasto radio di Simapex
OCCUPATI = frozenset(n for _, numeri in TASTI.values() for n in numeri)   # numeri Windows già usati dalla mappa


def nome_windows(n):
    """«tasto 5 · Cerchio» per un numero letto da Windows; "" se il tasto non è nella mappa."""
    for foto, (nome, numeri) in TASTI.items():
        if n in numeri:
            return "tasto %d · %s" % (foto, nome)
    return ""


def _etichetta(foto):
    return " / ".join("%d %s" % (f, TASTI[f][0]) for f in foto)


def funzione(foto, gioco):
    """Cosa fa un singolo tasto della figura nel gioco numero «gioco» (0 ACC, 1 Le Mans Ultimate, 2 F1 25)."""
    for tasti, *valori in RIGHE:
        if foto in tasti:
            v = valori[gioco]
            if tasti == (1, 2):
                return "Marcia giù" if foto == 1 else "Marcia su"
            if v.endswith(" + / −"):
                return v[:-6] + (" +" if foto == tasti[0] else " −")
            return "Libero (per ora)" if v.startswith("Liberi") else v
    return ""


# Lista «da assegnare». Il numero del tasto viene dalla mappa approvata qui sopra. L'ordine NON è quello dei menu dei giochi (non
# verificato): è per importanza (marce, MFD, radio, pausa, poi il resto). I nomi sono quelli inglesi dei giochi, da controllare.
GRUPPI = {"marce": "Marce", "mfd": "MFD", "radio": "Radio", "regola": "Su / giù", "altro": "Altro"}


def _coppia(chiave, nome_su, nome_giu, su, giu, cosa):
    return ((chiave + "_su", nome_su, su, "regola", cosa + ": aumenta"), (chiave + "_giu", nome_giu, giu, "regola", cosa + ": diminuisce"))


_MARCE = (("marcia_su", "Gear Up", 2, "marce", "Sali di marcia"), ("marcia_giu", "Gear Down", 1, "marce", "Scala marcia"))
_CROCE = tuple(("mfd_" + k, "MFD " + n, 3, "mfd", c) for k, n, c in
               (("alto", "Up", "In alto"), ("basso", "Down", "In basso"), ("sinistra", "Left", "A sinistra"), ("destra", "Right", "A destra")))
_RADIO = ("radio_simapex", "Nessun comando", 5, "radio", "È la radio di Simapex: nel gioco lascialo vuoto")
_PAUSA = ("pausa", "Pause", 17, "altro", "Ferma il gioco")


def _pit(nome):
    return ("pit", nome, 14, "altro", "Limitatore ai box")


DA_ASSEGNARE = (
    _MARCE + (("mfd_avanti", "Cycle MFD", 6, "mfd", "Pagina dopo"), ("mfd_indietro", "Previous MFD", 7, "mfd", "Pagina prima"))
    + _CROCE + (_RADIO, _PAUSA, _pit("Pit Limiter"), ("fari", "Cycle Lights", 4, "altro", "Accendi i fari"))
    + _coppia("freni", "Increase Brake Bias", "Decrease Brake Bias", 8, 10, "Freni più avanti o indietro")
    + _coppia("tc", "Increase TC", "Decrease TC", 9, 11, "Controllo trazione")
    + _coppia("mappa", "Increase Engine Map", "Decrease Engine Map", 12, 13, "Mappa motore")
    + _coppia("abs", "Increase ABS", "Decrease ABS", 15, 16, "ABS"),
    _MARCE + (("mfd_avanti", "Next MFD", 6, "mfd", "Pagina dopo"), ("mfd_indietro", "Previous MFD", 7, "mfd", "Pagina prima"))
    + _CROCE + (_RADIO, _PAUSA, _pit("Speed Limiter"), ("fari", "Headlights", 4, "altro", "Accendi i fari"))
    + _coppia("freni", "Brake Bias Forward", "Brake Bias Rearward", 8, 10, "Ripartizione freni")
    + _coppia("tc", "Increase TC", "Decrease TC", 9, 11, "Controllo trazione")
    + _coppia("mappa", "Increase Motor Map", "Decrease Motor Map", 12, 13, "Mappa motore")
    + _coppia("migrazione", "Increase Brake Migration", "Decrease Brake Migration", 15, 16, "Migrazione frenata"),
    _MARCE + (("mfd", "MFD Menu", 6, "mfd", "Apri e cambia pagina"),) + _CROCE
    + (_RADIO, ("radio_gioco", "Radio", 7, "radio", "Parla con l'ingegnere del gioco"), _PAUSA, _pit("Pit Limiter"),
       ("sorpasso", "Overtake", 4, "altro", "Spinta per sorpassare"), ("drs", "DRS", 4, "altro", "Apri l'ala"))
    + _coppia("freni", "Increase Brake Bias", "Decrease Brake Bias", 8, 10, "Freni più avanti o indietro")
    + _coppia("diff", "Increase Differential", "Decrease Differential", 9, 11, "Differenziale")
    + _coppia("ers", "Next ERS Mode", "Previous ERS Mode", 12, 13, "Energia elettrica (ERS)"),
)


def segna_assegnato(assegnati, gioco, chiave, fatto):
    """Nuovo stato delle spunte {gioco: [chiavi]}; ValueError se gioco o comando non esistono."""
    if gioco not in GIOCHI or chiave not in {r[0] for r in DA_ASSEGNARE[GIOCHI.index(gioco)]}:
        raise ValueError("comando sconosciuto")
    nuovo = dict(assegnati or {})
    voci = set(nuovo.get(gioco, [])) - {chiave}
    if fatto:
        voci.add(chiave)
    nuovo[gioco] = sorted(voci)
    return nuovo


# Posizioni come sul G29 visto da davanti: foto -> (x, y, segno sul tasto)
POSIZIONI = {
    1: (62, 150, "−"), 2: (638, 150, "+"), 3: (178, 188, ""), 4: (522, 143, "△"), 5: (567, 188, "○"), 6: (477, 188, "□"),
    7: (522, 233, "✕"), 8: (208, 285, "L2"), 9: (492, 285, "R2"), 10: (230, 345, "L3"), 11: (470, 345, "R3"),
    12: (166, 372, "+"), 13: (166, 427, "−"), 14: (520, 405, "Invio"), 15: (350, 330, "SHARE"), 16: (350, 385, "OPTIONS"),
    17: (350, 440, "PS"),
}


def svg():
    """Il G29 visto da davanti, con i numeri della mappa su ogni tasto."""
    s = ['<svg class="g29" viewBox="0 0 700 600" role="group" aria-label="Volante G29 visto da davanti, con i tasti numerati">',
         '<circle cx="350" cy="300" r="268" fill="none" stroke="#2a3140" stroke-width="42"/>',
         '<rect x="343" y="12" width="14" height="42" rx="3" fill="#2f6bd8"/>',
         '<path d="M92 205 Q100 105 195 108 Q255 135 350 135 Q445 135 505 108 Q600 105 608 205 L590 262 Q540 300 560 420 '
         'Q555 470 500 470 L425 455 Q405 500 350 500 Q295 500 275 455 L200 470 Q145 470 140 420 Q160 300 110 262 Z" fill="#1a212d" stroke="#4a5467" stroke-width="2"/>',
         '<circle cx="350" cy="228" r="46" fill="#10151d" stroke="#4a5467"/><text x="350" y="245" fill="#c6cedb" font-size="46" font-weight="800" text-anchor="middle">G</text>']
    for n, (x, y, segno) in POSIZIONI.items():
        s.append('<g class="vt" data-f="%d"><title>%d %s</title>' % (n, n, TASTI[n][0]))
        if n in (1, 2):
            s.append('<rect class="vf" x="%d" y="%d" width="52" height="130" rx="16" fill="#566074"/>' % (x - 26, y - 55))
        elif n == 3:
            s.append('<path class="vf" d="M%d %dh32v28h28v32h-28v28h-32v-28h-28v-32h28z" fill="#39414f"/>' % (x - 16, y - 44))
        elif n == 14:
            s.append('<circle class="vf" cx="%d" cy="%d" r="46" fill="#c0392b" stroke="#7d251b" stroke-width="8" stroke-dasharray="7 4"/>' % (x, y))
        else:
            s.append('<circle class="vf" cx="%d" cy="%d" r="%d" fill="#39414f"/>' % (x, y, 24 if n in (15, 16, 17) else 25))
        dy = {1: 52, 2: 52, 3: 0, 14: 24}.get(n, 15)
        if segno:
            s.append('<text x="%d" y="%d" fill="#fff" font-size="%d" font-weight="700" text-anchor="middle">%s</text>'
                     % (x, y + dy, 8 if n in (15, 16) else (24 if n in (1, 2) else 14), segno))
        ny = {3: y, 14: y - 11}.get(n, y - 7)
        s.append('<circle class="vn" cx="%d" cy="%d" r="12" fill="#ff5a1f"/><text x="%d" y="%d" fill="#fff" font-size="14" font-weight="700" '
                 'text-anchor="middle">%d</text></g>' % (x, ny, x, ny + 5, n))
    s.append("</svg>")
    return "".join(s)


def figura_html():
    """Scelta del gioco, figura e lista «da assegnare» con le caselle (usabile con un tocco, con Pag Su / Pag Giù o col telecomando)."""
    scelta = "".join('<button type="button" class="vg" data-g="%d" data-nome="%s">%s</button>' % (i, g, g) for i, g in enumerate(GIOCHI))
    legenda = "".join('<span class="daLeg gr-%s">%s</span>' % g for g in GRUPPI.items())
    liste = "".join(
        '<div class="daGioco" data-g="%d" hidden>%s</div>' % (i, "".join(
            '<div class="daRiga gr-%s" data-k="%s" data-n="%d"><button type="button" class="daVedi"><b class="daNum">%d</b>'
            '<span><b>%s</b><small>%s · %s</small></span></button>'
            '<button type="button" class="daSpunta" aria-pressed="false" aria-label="Assegnato nel gioco: %s"></button></div>'
            % (gr, k, n, n, nome, TASTI[n][0], cosa, nome) for k, nome, n, gr, cosa in righe))
        for i, righe in enumerate(DA_ASSEGNARE))
    testi = "".join('<i data-f="%d" data-t="%d %s" data-g0="%s" data-g1="%s" data-g2="%s"></i>'
                    % (n, n, TASTI[n][0], funzione(n, 0), funzione(n, 1), funzione(n, 2)) for n in TASTI)
    return ('<div id="volanteFig"><div class="row">%s</div><p id="daConta" class="daConta" aria-live="polite"></p>'
            '<div class="volanteDue"><div class="volanteSx">%s<p id="volanteScelto" class="st">Tocca una riga per vedere il tasto.</p>'
            '<p class="legenda">%s</p></div><div class="volanteDx"><div id="daLista">%s</div>'
            '<div class="row"><button type="button" id="daFatto" class="pri">Fatto, avanti (Pag Su)</button>'
            '<button type="button" id="daSalta">Salta (Pag Giù)</button></div></div></div><div id="volanteTesti" hidden>%s</div></div>'
            % (scelta, svg(), legenda, liste, testi))


def tabella_html():
    r = "".join("<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td></tr>" % ((_etichetta(f),) + tuple(v)) for f, *v in RIGHE)
    return ('<div style="overflow-x:auto"><table><tr><th>Tasto</th>%s</tr>%s</table></div>'
            % ("".join("<th>%s</th>" % g for g in GIOCHI), r))


def scheda_html(tastiera=""):
    """Contenuto della schermata «Volante»."""
    giochi = "".join('<div class="card"><h2>%s</h2><ol>%s</ol></div>' % (g, "".join("<li>%s</li>" % p for p in ISTRUZIONI[g]))
                     for g in GIOCHI)
    return ('<div class="card"><h2>Da assegnare nel gioco</h2>%s<p class="mu">Quando il gioco ha preso il tasto, tocca il quadrato a destra '
            '(o Pag Su, a tasti accesi). L\'ordine è per importanza, non quello del menu del gioco. I nomi sono in inglese e vanno '
            'controllati nel gioco. Simapex non cambia i comandi dei giochi.</p></div>'
            '%s<div class="card"><h2>Tasto per tasto</h2><p class="mu">Nelle coppie il tasto in alto (il primo) aumenta, quello in basso diminuisce.</p>%s</div>'
            '<div class="card"><h2>Senza tasto</h2><p>Solo dal menu MFD con la croce (3): %s</p></div>%s'
            '<div class="card"><p>%s Nel programma Logitech non dare funzioni ai tasti.</p></div>'
            % (figura_html(), tastiera, tabella_html(), SENZA_TASTO, giochi, VERIFICA))


def documento_md():
    r = ["| Tasto | %s |" % " | ".join(GIOCHI), "|---|---|---|---|"]
    r += ["| %s | %s |" % (_etichetta(f), " | ".join(v)) for f, *v in RIGHE]
    return "\n".join(r)
