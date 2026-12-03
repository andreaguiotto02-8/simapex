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


def svg():
    """Figura schematica del volante con i numeri della mappa."""
    def num(n, x, y, colore="#ff5a1f"):
        return ('<circle cx="%d" cy="%d" r="19" fill="%s"/><text x="%d" y="%d" fill="#fff" font-size="19" font-weight="700" '
                'text-anchor="middle">%d</text>' % (x, y, colore, x, y + 7, n))

    def nome(t, x, y):
        return '<text x="%d" y="%d" fill="#c6cedb" font-size="13" text-anchor="middle">%s</text>' % (x, y, t)
    s = ['<svg viewBox="0 0 700 540" style="width:100%;max-width:700px;height:auto;display:block;margin:auto" role="img" '
         'aria-label="Volante G29 con i tasti numerati">',
         '<circle cx="350" cy="270" r="245" fill="none" stroke="#2a3140" stroke-width="40"/>',
         '<path d="M125 180 Q230 115 350 115 Q470 115 575 180 L575 345 Q470 440 350 440 Q230 440 125 345 Z" fill="#1a212d" stroke="#39414f"/>',
         '<rect x="40" y="130" width="46" height="130" rx="12" fill="#39414f"/><rect x="614" y="130" width="46" height="130" rx="12" fill="#39414f"/>']
    for n, x, y, ty in ((1, 63, 180, 284), (2, 637, 180, 284)):
        s += [num(n, x, y), nome("Paletta", x, ty)]
    for n, x, y in ((3, 215, 195), (4, 485, 160), (5, 530, 200), (6, 440, 200), (7, 485, 240), (8, 170, 295), (10, 235, 315),
                    (11, 465, 315), (9, 530, 295), (15, 300, 185), (16, 400, 185), (17, 270, 378), (12, 390, 340), (13, 390, 385),
                    (14, 450, 380)):
        s.append(num(n, x, y, "#c0392b" if n == 14 else "#ff5a1f"))
        s.append(nome({3: "Croce", 4: "△", 5: "○ radio", 6: "□", 7: "✕", 12: "+", 13: "−", 14: "Invio"}.get(n, TASTI[n][0]),
                      x - 36 if n in (12, 13) else x, y + 5 if n in (12, 13) else y + 35))
    s.append("</svg>")
    return "".join(s)


def tabella_html():
    r = "".join("<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td></tr>" % ((_etichetta(f),) + tuple(v)) for f, *v in RIGHE)
    return ('<div style="overflow-x:auto"><table><tr><th>Tasto</th>%s</tr>%s</table></div>'
            % ("".join("<th>%s</th>" % g for g in GIOCHI), r))


def scheda_html():
    """Contenuto della schermata «Volante»."""
    giochi = "".join('<div class="card"><h2>%s</h2><ol>%s</ol></div>' % (g, "".join("<li>%s</li>" % p for p in ISTRUZIONI[g]))
                     for g in GIOCHI)
    return ('<div class="card"><h2>Volante G29</h2><p>La stessa disposizione in tutti e 3 i giochi. Si imposta nel gioco, a gioco fermo: '
            'Simapex non cambia i comandi dei giochi.</p>%s</div>'
            '<div class="card"><h2>Tasto per tasto</h2><p class="mu">Nelle coppie il tasto in alto (il primo) aumenta, quello in basso diminuisce.</p>%s</div>'
            '<div class="card"><h2>Senza tasto</h2><p>Solo dal menu MFD con la croce (3): %s</p></div>%s'
            '<div class="card"><p>%s Nel programma Logitech non dare funzioni ai tasti.</p></div>'
            % (svg(), tabella_html(), SENZA_TASTO, giochi, VERIFICA))


def documento_md():
    r = ["| Tasto | %s |" % " | ".join(GIOCHI), "|---|---|---|---|"]
    r += ["| %s | %s |" % (_etichetta(f), " | ".join(v)) for f, *v in RIGHE]
    return "\n".join(r)
