# Ramo `radio-veloce` (rifacimento 21/12) - NON pubblicato

Si pubblica una volta sola, a fine rifacimento (w01, come 1.0.0). Creato da `main` (0.96.1). Vendita/inglese restano nel ramo `prossimo-aggiornamento` (congelati).

## Tappa 1 «Radio veloce»

### r01 - avvisi in un solo posto (fatto)
- Nuovo `simapex/regia_radio.py`: unico posto che decide se e quando dire un avviso spontaneo. La finestra (`web/app.js`) **propone** (`parla()` -> `POST /api/radio-evento`) e pronuncia solo quello che la regia manda (`radio_regia` in `/api/stato`, letto da `regiaDice()`).
- Priorità: 1 bandiere/danni/penalità/spotter - 2 benzina critica e «box adesso» - 3 tempi sessione, partenza, fine gara - 4 distacchi - 5 tempo del giro - 6 consigli (gomme, ERS, pressioni, consigli di guida).
- Regole fisse: max 1 avviso per giro (priorità 1 esclusa); mai con freno > 5%, sterzo >= 0,12 o staccata entro 3 s (aspetta il rettilineo, oppure scade dopo 20 s); stessa chiave non ripetuta finché il dato (valore) non cambia (oblio 10 min); testi max 12 parole; almeno 6 s tra due avvisi. Lo spotter («macchina a destra») parte subito, senza attendere il rettilineo.
- Livelli, ricordati in impostazioni (`radio_livello`): **Muto** (priorità 1, e la 2 solo se la benzina finisce prima della fine), **Essenziale** (predefinito: 1-4 + tempo del giro solo se è il migliore), **Coach** (tutto, sempre max 1 per giro). «parla meno» e «normale» = Essenziale, «parla di più» = Coach, «stare zitto» = Muto. A voce: «muto», «essenziale», «coach» (anche «livello coach», «passa a muto»). Al primo avvio parte dal livello già scelto con «parla meno/di più». Il menu «Radio» in Impostazioni ha le tre voci.
- Il tempo del giro ora è un avviso vero (priorità 5): in Coach sempre, in Essenziale solo se è il giro migliore.
- Le risposte alle domande del pilota (`parla(null, ...)`, `rispondiVoce`) NON passano dalla regia né dal limite per giro.
- Il tasto «Silenzioso» resta come prima (niente voce di nessun tipo) e la regia tace.
- Leggera: usa solo lo stato già letto (freno, sterzo, velocità, giri, staccate); niente letture in più dal gioco, niente IA.
- Il filtro `ammesso()` di `tutor.js` non decide più (la finestra non filtra per livello); restano i giudizi «inutile/troppo lunga/utile» di Otto.
- «coach» da solo a voce ora cambia livello (prima apriva il rapporto del coach: resta «com'è andata»).

### r01 - gomme LMU
- `lmu.py`: `temp_gomme` ora è la temperatura della **carcassa** (`mTireCarcassTemperature`, Kelvin -> °C), come nel gioco (Otto vede 70-75, la superficie dava 50-65 e faceva scattare «gomme fredde» a torto). La superficie sta a parte: `temp_gomme_sup` (e `gomme[i].temp_sup`).
- Soglie LMU del giudizio gomme: fredde < 60 (prima 65), calde > 105 (prima 100): in `box_radio.FINESTRA` e nell'avviso in `app.js`. **Da verificare in pista**: la carcassa a freddo e a caldo, per ritoccare le soglie con numeri veri.

### Prove
- `tests/test_regia_radio.py` (35 prove): frenata, curva, staccata vicina, scadenza 20 s, un avviso per giro, ripetizioni, 12 parole, tre livelli, mappa dei vecchi livelli, sessione finta da 15 giri (Essenziale <= 20, Muto <= 3), voce, gomme LMU. Tutta la suite: 573+ verdi.

### Non provato
- Con il gioco vero e la voce in cuffia (nessun LMU/ACC in questa prova). La carcassa di LMU letta dal gioco vero non è mai stata vista.

## Tappa 1 - restano r02, r03, r04.
