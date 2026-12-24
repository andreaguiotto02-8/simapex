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

### r02 - risposte immediate senza IA (fatto)
- Nuovo `simapex/risposte_radio.py`: elenco delle domande fisse (codice -> frasi), risposte costruite con regole e dati del gioco (max 12 parole, mai IA) e segnalazioni del pilota. Dato mancante = «Questo dato il gioco non me lo dà.»; consumo non ancora misurato = «Prima servono due giri puliti.»; non collegato = «Non sono collegato al gioco.»
- Domande: benzina (litri e giri), basta la benzina fino alla fine, quanta benzina metto alla sosta (consumo x giri che mancano + 1 giro di scorta, come il piano benzina), gomme (giudizio + temperature per asse), pressioni, usura, distacco davanti/dietro, posizione, ultimo giro, giro migliore, delta, giri/tempo rimasti, quando rientro, meteo/pista, ripeti, livello muto/essenziale/coach (cambia davvero il livello della regia), «mi senti?» = «Forte e chiaro.».
- Segnalazioni (sottosterzo/sovrasterzo ingresso-centro-uscita, bloccaggio davanti/dietro, pattina in uscita, problema auto): conferma «Ricevuto, sottosterzo in ingresso.» e nota per il setup: stesso posto di prima (`squadra.sensazione` + `memoria_ing.problema`), ora con **giro, curva (detta dal pilota o dalla posizione in pista, entro il 3% di giro da una curva della mappa) e situazione** (in frenata / in curva / sul dritto / fermo). `problema_auto` è un sintomo nuovo senza rimedio automatico. Stessa frase da due strade entro 3 s = una nota sola.
- Come si capisce la frase (`server.radio_veloce`, prima di ogni richiesta lunga): a) riconoscimento di Windows con elenco di frasi (`riconoscimento_win.py`: PowerShell tenuto acceso con System.Speech italiano; parte all'avvio in sottofondo, **solo se sul PC c'è l'italiano**; se manca o non parte resta spento senza avvisi né blocchi; sicurezza minima 0,70, altrimenti passa a Gemini). b) Gemini solo per trascrivere e dare il codice (`radio_ai.codifica`: istruzioni 528 caratteri, risposta «CODICE|frase», due modelli in gara dopo 1 s, max 2,4 s). c) «libera» = la strada lunga di prima (r03 la rifarà).
- Mai silenzio: Gemini non risponde in 2,4 s -> «Ripeti, non ti ho sentito.»; senza rete (collegamento rifiutato o Google non raggiungibile) -> «Niente rete: chiedimi benzina, gomme o distacchi.». Tasto premuto senza voce (silenzio o solo rumore): **un bip breve**, niente frase e niente scritta (`radio.py`, `{"bip"}` per la finestra).
- Pulsanti rapidi del PC e del telefono (il telefono passa dalla finestra del PC): `rispostaFissa()` in `app.js` chiede a `/api/radio-risposta` e usa le stesse risposte della voce, subito. Il riconoscimento del browser in parallelo (14/12) ora usa le stesse risposte del programma al posto del vecchio conto in JavaScript. «Devo spingere?», «Ritmo», «Quanto perdo ai box?» restano al vecchio calcolo della finestra.
- Registro (`radio_ai.jsonl`): le risposte locali hanno `tipo: locale`, `codice`, `via` (windows/gemini/pulsante/browser/telefono), `ms_totale`.
- Prove: `tests/test_r02_radio_veloce.py` (35): ogni domanda x LMU/ACC/F1 25 (max 12 parole, dato mancante), frasi di grammatica, pulsanti PC e telefono, segnalazioni salvate con giro/curva/situazione, livello e ripeti, Gemini finto (codice, libera, silenzio, lento, senza rete), riconoscimento di Windows finto (sotto 0,5 s, poco sicuro, senza italiano), bip, e il giro HTTP completo. Tutta la suite: 612 verdi.
- Tempi misurati con gioco e Google finti: pulsante 0,00-0,01 s; riconoscimento di Windows finto 0,00 s; Gemini finto da 0,15 s -> risposta in 0,17 s (prima: 1,4-4,5 s con 12.500 caratteri); Gemini che non risponde -> frase a ~2,4 s.
- Provato in Chrome (finestra del PC vera, programma vero, gioco finto): i pulsanti Gomme, Carburante, Distacco davanti, Vantaggio dietro, Quando rientro? rispondono in pochi millisecondi con le frasi del programma.

### Non provato (r02)
- **Riconoscimento italiano di Windows vero**: sul Lenovo di prova non c'è (il programma resta su Gemini, come previsto). Il protocollo è provato con un programma finto; la grammatica e la sicurezza 0,70 vanno viste con il microfono vero (Impostazioni di Windows > Ora e lingua > Voce > aggiungere l'italiano, poi riavviare Simapex). Nel registro dell'app compare «riconoscimento di Windows: italiano pronto» oppure il motivo.
- Gemini vero per il codice (solo finto), il bip e le frasi con la cuffia, le segnalazioni con il gioco vero (curva dalla mappa).

### r03 - domande libere con IA corta (fatto)
- Istruzioni di Gemini (`radio_ai.SISTEMA`) da circa 12.500 a circa 1.700 caratteri: chi è (ingegnere GT3/WEC), come parla (in pista 1-2 frasi, max 15 parole; fermo max 4 frasi), usa solo la scheda, «Non lo so.» se non sa. Tolte le frasi fisse («Annotato per il programma.», «Forte e chiaro.» ecc.); il lettore delle risposte scarta comunque «Annotato per il programma», «Come va?», «Certo», e in pista taglia a 15 parole.
- Scheda: in pista solo le righe essenziali (gomme, benzina, tempi, avversari, danni, sosta, setup in uso); da fermo anche esercizio, memoria, modifiche, curve (`radio_ai.righe_utili`). Memoria dei turni: ultime 3 frasi (erano 8).
- Le «regole imparate» NON entrano più nelle istruzioni: restano solo in `pc/radio/lezioni.json` e `radio_regole.json`, come registro per Claude. RICORRENTE-DIALOGHI aggiornato (stesso scopo).
- Nome del setup: riga `SETUP IN USO` solo se letto dai dati (`caricato`), altrimenti «Non so quale setup hai caricato.» (prima la scheda diceva «il suo»).
- Sosta: riga `SOSTA` nella scheda e risposta fissa `benzina_sosta`: litri da aggiungere = consumo medio x giri rimasti con **mezzo giro** di margine (prima 1 giro), e gomme sì/no dall'usura massima (sì da 50%). Mai «non posso». Questo sostituisce il «+1 giro di scorta» di r02.
- Prove: `tests/test_r03_radio_corta.py` (13, frasi inventate) + test vecchi aggiornati; suite intera 625 verdi.

### Non provato (r03)
- Gemini vero con le nuove istruzioni brevi (solo finto): va sentito in pista se le risposte restano giuste e se la scheda ridotta basta.

### r04 - prova completa della tappa 1 (22/12, fatto; NON pubblicata)
- Controllati r01-r03 nel ramo: niente mancava, nessun errore. Suite intera: **625 prove verdi**.
- Regressione di tutte le prove con Chrome vero (`.lavoro/prova/reg_r04.sh`, esiti in `reg_r04/`): comandi dal telefono / «Comanda il PC», cruscotto, calendario e gare condivise (q23, q25, q19), registra lezione, Box e setup (q26, q29, q29b, q30), giri e classifica (q08, q09, q13), Silenzioso/Muto, tutto uguale a prima.
- Prova nuova a **1280 e 390 px** con gioco finto LMU (`r04_chrome.mjs` + `r02_server_prova.py`): nessuno scorrimento laterale, 9 pulsanti rapidi, risposte immediate in 3-16 ms (benzina, gomme, distacco, rientro), 3 livelli (muto/essenziale/coach) cambiano, la regia accetta l'avviso e lo mette nello stato, la domanda libera non e' una risposta fissa e va all'ingegnere (mai silenzio: provato con Gemini finto in `test_r02`).
- Differenze rispetto alla 0.96.1, tutte attese e non errori dell'app:
  1) `q28_pc` (vecchia prova): 23 controlli cadono perche' i vecchi livelli «parla meno/normale/piu'» ora sono Muto/Essenziale/Coach e il filtro vecchio non decide piu' (voluto, r01). La prova va riscritta per w01 (la nuova copertura e' `test_regia_radio.py`, 35 prove).
  2) Prove con il numero di versione scritto dentro (q13, q17, q21, q26, q25 «Novita'»): cadono solo sul numero, come gia' nella 0.96.0. Si sistemano con la versione 1.0.0 in w01.
  3) `q19` (calendario SimGrid): cadeva perche' le gare finte erano nel 18-20/12, ormai passate; con le date spostate a gennaio: 23 su 23 verdi.
- Non provato: gioco vero (LMU/ACC), voce in cuffia, riconoscimento italiano di Windows (non c'e' sul Lenovo), Gemini vero con le istruzioni corte, soglie carcassa gomme LMU. Da sentire alla prova di Otto prima di w01.

## Tappa 1 - finita (r01-r04). Prossime: s, t, u, v, poi w01.

## Tappa 2 «Sessione in 3 fasi» - parte 1 (s01, 22/12, fatto; NON pubblicata)

### Menu nuovo (PC e telefono)
- **PC**: il menu a tre lineette ha 5 voci grandi: **Sessione, Calendario** (= «Gare e calendario»), **Progressi** (= Livelli), **Garage** (= Box), **Impostazioni**. Sotto, «Archivio»: tutte le 24 schermate di prima (con le stesse sezioni «Mentre guidi», «Dopo e altro», «Impostare»), che funzionano come prima. Barra in basso (telefono/tablet): Sessione, Calendario, Progressi, Garage, Altro (= menu). Si apre su **Sessione > Prima**.
- **Telefono**: barra in basso Sessione, Calendario, Progressi, Garage (= Setup ai box), Impostazioni. «Archivio» = riga in cima a Impostazioni (la vecchia schermata «Altro»: Oggi, Tempi, Progressi, Come funziona, Novità, Richieste, Allenamento, Sessioni, Gare online, ecc.). Nessuna schermata persa.
- Schermate riusate, non copiate: In pista e Dopo sono solo bottoni che aprono Guida/Cruscotto/Ingegnere/Volante e Riassunto/Sessioni/Confronto giri/Dati sessione/Lezioni/Setup da fare (PC), Comanda il PC/Cruscotto e Com'è andata/Prima e dopo/Sessioni/Setup ai box/Confronta i giri (telefono).
- La fase (Prima / In pista / Dopo) NON si ricorda: aprendo Simapex si parte sempre da Prima.

### Foglio di lavoro (Prima) - `simapex/foglio.py`, `web/sessione.js`
- Scegli 30, 60 o 90 minuti (ricordato). Il foglio mostra: gioco, auto, pista, meteo (tempo, temperatura pista e aria, solo se il gioco e' acceso), cosa impostare nel gioco, **carburante esatto** (consumo medio dei giri salvati di quell'auto su quella pista x giri della sessione + 1 giro di margine; se serve piu' del serbatoio dice «pieno + rabbocco ai box»), **gomme** (per gioco e temperatura pista; bagnato = pioggia), **run plan** (2 run a 30 min, 3 a 60, 4 a 90, con 5 min ai box tra uno e l'altro, e giri per run dal passo salvato) e **UN solo obiettivo**.
- Obiettivo: dal punto debole gia' calcolato (frenata, uscita, ecc.), altrimenti «costanza». Il coach a gradini arrivera' in t01.
- Senza giri salvati per quell'auto/pista: stima prudente (2:00 al giro, 3,5 L a giro) **e il foglio lo dice** («stima prudente», con avviso).
- **Gara a breve**: se nel calendario di quel gioco c'e' una gara non fatta entro 3 giorni, il foglio prepara quella (pista, auto del piano gara, durata e litri del piano gara se ci sono, altrimenti dai giri salvati).
- Dati: `GET /api/foglio?minuti=60&g=...` (PC), `GET /api/m/foglio` (telefono a casa) e copia 30/60/90 dentro `pc/prepost.json` (il PC la manda da solo quando cambia, mai in pista) per il telefono fuori casa. Solo calcoli sui giri gia' salvati: niente rete, niente IA, niente letture in piu' dal gioco; si calcola solo quando apri la schermata (e ogni 15 s se resta aperta).
- **Briefing a voce**: pulsante «Briefing a voce (3 frasi)» e domanda alla radio «briefing», «fammi il briefing», «leggimi il foglio», «cosa facciamo oggi»: risposta fissa in 3 frasi (auto, pista, meteo, minuti / litri, gomme, numero di run / obiettivo), anche a gioco spento (e' la fase Prima). Registrata nel registro radio come le altre risposte locali.

### Prove
- `tests/test_s01_foglio.py` (14): campi, carburante con 1 giro di margine, stima prudente, run per 30/60/90, un solo obiettivo, gomme/meteo, serbatoio piccolo, gara a breve, F1 in chili, briefing a 3 frasi e frasi della radio, giro del server. `test_hub` e `test_q30` adattati al menu nuovo. Suite intera: **639 verdi** (625 + 14).
- Chrome vero (`.lavoro/prova/s01_srv.py` + `s01_chrome.mjs`, server vero con giri finti di Monza e gioco finto LMU): a **1280 e 390 px** si apre su Sessione, foglio con auto/pista/carburante/gomme/run/obiettivo, 30 min = 2 run e 90 min = 4 run, briefing in 3 frasi, In pista e Dopo, menu con le 5 voci, **tutte le 24 schermate dell'Archivio si aprono**, nessuno scorrimento laterale. Telefono (`/m`, 390 px): 5 voci in basso, foglio, 30 min = 2 run, fasi, Archivio da Impostazioni, 20 schermate di prima si aprono. Con una gara finta tra 2 giorni il foglio la prepara (103 L per 60 min).

### Non provato (s01)
- Gioco vero (meteo/temperatura pista letti da LMU/ACC/F1 con l'auto e la pista vere), voce in cuffia del briefing, telefono vero (la prova usa Chrome a 390 px, non il telefono), copia fuori casa via `pc/prepost.json` (solo il codice, non c'e' un GitHub finto in questa prova), scelta gomme da confermare con Otto (regole semplici per temperatura: <20 morbide, >38 dure, in mezzo medie).
- Le prove vecchie con scritte del vecchio menu (q-xx in `.lavoro/prova`) non sono state rifatte tutte: la regressione completa e' in w01.

## Tappa 2 - parte 2 (s02, 22/12, fatto; NON pubblicata): In pista e telecomando

### In pista = secondo schermo (PC, `simapex/inpista.py`, `web/sessione.js`)
- Sessione > In pista e' una vista unica scura e grande, solo: **Run e giro** («Run 2 · giro 3/9»; ai box «Run 2 · ai box»; a fine piano «Piano finito»), **delta** (verde/rosso col segno), **obiettivo della sessione**, **gomme** (giudizio + temperatura davanti/dietro), **pressioni** (davanti/dietro), **benzina** (litri e giri). Dato mancante = «non letto» / «--», mai inventato. Il cruscotto personalizzabile e le altre schermate restano nell'Archivio.
- Si aggiorna una volta al secondo, solo se la schermata e' aperta; usa `GET /api/m/inpista` (stato gia' letto: nessuna lettura in piu' dal gioco, niente rete, niente IA).
- **Il run plan avanza da solo** (`Percorso`): uscita dai box (`in_box` che passa a falso) = parte il conto dei giri del run; ingresso (in box da almeno 3 secondi, per non farsi ingannare da un falso contatto) = run chiuso, si passa al successivo e la radio dice **una frase** («Run 2: 8 giri, uscite di curva sempre uguali.»), con le regole della regia (livello essenziale/coach, mai in curva, muto = silenzio). Ultimo run: «Ultimo run finito. Ottimo lavoro.». Cambio di auto/pista/sessione, giri che tornano indietro o gioco spento da 3 minuti = si riparte da Run 1. Il piano e' quello del foglio (30/60/90, scelta ricordata); ogni run ha ora il numero di giri (`giri` in `foglio.costruisci`).

### Telefono = telecomando (fase «In pista» di Sessione)
- 10 tasti grandi (2 colonne = 46% della larghezza, 3 colonne = 30%, «Fine run» a tutta larghezza; alti 88-104 px, vibrazione alla pressione): Sottosterzo ingresso/uscita, Sovrasterzo ingresso/uscita, Segna problema auto, Rientro ai box, Muto/Essenziale/Coach, Fine run. In alto «Run e giro», delta, benzina (ogni 2 s).
- Ogni tasto manda `POST /api/m/tasto` (solo a casa, con la chiave): le segnalazioni passano da `radio_risposta` come a voce (r02): **nota per il setup con giro, curva se nota e situazione**; conferma breve a schermo («✓ Ricevuto, sovrasterzo in uscita.») + vibrazione. Doppio tocco = una nota sola ma il pilota vede «salvata». Gioco non collegato = «Non salvato: il gioco non è collegato al PC» (vibrazione doppia). **Rientro ai box** risponde con la regola di r02 (benzina/gomme) e la dice anche in cuffia; **Muto/Essenziale/Coach** cambiano il livello della radio; **Fine run** chiude il run a mano (stesso effetto dell'ingresso ai box, senza contarlo due volte).
- **Fuori casa** (pagina online, non servita dal PC): i tasti sono spenti e un avviso dice chiaro che il telecomando funziona solo a casa, con il Wi-Fi di casa e Simapex aperto sul PC. Se il PC non risponde: stesso messaggio sul tasto premuto.

### Prove
- `tests/test_s02_inpista.py` (22): run che avanza (uscita, ingresso, falso contatto, ultimo run, Fine run senza doppio conteggio, cambio pista, gioco spento, giri che scendono, piano vuoto, cambio minuti), numeri della vista (gomme per asse, pressioni, benzina, F1 in chili, dati mancanti), tasti richiesti e codici della radio, nota salvata con giro/curva/situazione, doppio tocco. Suite intera: **661 verdi** (639 + 22; un errore di rete di `test_hub` visto una volta e non ripetuto).
- Chrome vero (`.lavoro/prova/s02_srv.py` + `s02_chrome.mjs`, server vero con gioco finto che si cambia da file): PC a **1280 e 390 px** (Run 1 ai box → giro 1 → giro 3 col delta in rosso → ingresso = Run 2 e la radio dice la frase → nessuno scorrimento) e telefono a 390 px (10 tasti tutti >= 25% di larghezza e >= 80 px alti, ogni tasto conferma e vibra, livello evidenziato, Fine run). **Tutti i controlli verdi.** Immagini: `anteprima-s02-pc.png`, `anteprima-s02-telefono.png`.

### Non provato (s02)
- Gioco vero: `in_box` e `giri_completati` di LMU/ACC/F1 25 letti davvero all'uscita e all'ingresso dai box (la logica e' provata solo con il gioco finto), voce in cuffia della frase al box, telefono vero (vibrazione, guanti, al buio) e rete di casa vera (qui il telefono e' Chrome a 390 px collegato al PC locale). Fuori casa: provato solo l'avviso, non una vera uscita di rete.
- Il PC fa avanzare il run solo mentre Simapex e' aperto (anche con la schermata «In pista» chiusa).

## Tappa 2 - parte 3 (s03, 22/12, fatto; NON pubblicata): Dopo = Debriefing in 3 punti

### Cosa fa (`simapex/debriefing.py`, calcolato una volta a fine sessione, salvato dentro `riassunto_sessione.json`)
- **Sessione > Dopo** (PC e telefono) apre con la scheda **Debriefing**, solo 3 punti dai giri veri (mai frasi generiche):
  1) **Fatto bene, con un numero**: nuovo record («1,7 s meglio di prima»), oppure «Curva 1: frenata 60 m più tardi del primo giro, senza bloccare» (dal confronto delle frenate del primo giro col migliore, curva per curva; non conta se la frenata blocca), oppure guadagno dal primo giro al migliore, costanza, giri validi.
  2) **Errore che costa di più**: il tratto/curva dove il giro tipico perde più tempo del giro migliore, con i decimi («Curva 3: perdi 0,3 s a giro rispetto al tuo giro migliore») e la causa (gas/freno/velocità in curva) dalle tracce; se non ci sono tracce abbastanza (servono 3 giri con traccia) passa a giri non validi, bloccaggi per curva, giri incostanti, e se non c'è niente lo dice («servono almeno 3 giri puliti»).
  3) **Obiettivo per la prossima sessione**, scelto dall'errore («Recupera metà del tempo perso alla curva 3: da 0,3 s a 0,2 s a giro»; «5 giri validi di fila»; ecc.). **Diventa l'obiettivo del prossimo foglio di lavoro** (`obiettivo_prossimo.json`, uno per gioco, vale 3 settimane: il foglio scrive «Dall'ultimo debriefing: ...»; un obiettivo da gara a breve resta «Prepara la gara: ...»).
- **Sotto**: le segnalazioni del pilota della sessione (tasti e radio) raggruppate: «3 volte sottosterzo in ingresso (curve 4, 7)». Per questo `memoria_ing.problema` ora conta le volte (`n`) e le curve (`curve_l`); `della_sessione()` le rilegge per sessione (pronte per t02).
- **La sessione si segna come fatta** (`sessioni_fatte.json`: giorno, gioco, pista, auto, giri, migliore; una riga per sessione, mai doppia): per il calendario di u01 c'è `debriefing.fatte_il(cartella, 'AAAA-MM-GG')`.
- **Riassunto a voce esistente = questi 3 punti** (+ una riga sulle segnalazioni): «Sessione finita. Bene: ... Errore che costa di più: ... Obiettivo per la prossima volta: ... Mi hai segnalato: ...». Stessa scheda in «Riassunto e giro guidato» (PC) e «Prima e dopo» (telefono). Vecchie sessioni senza debriefing restano col riassunto di prima. Il consiglio di setup del vecchio riassunto non è più letto a voce (arriva con t02).
- Costo in gioco: nessuno (conti sui giri già salvati, a sessione chiusa; la schermata legge un file piccolo: `GET /api/debriefing`, telefono a casa `/api/m/debriefing`, fuori casa la copia in `pc/prepost.json` → `riassunto.debrief`).

### Prove
- `tests/test_s03_debriefing.py` (19): meno di 2 giri validi = niente, frenata più tardi col numero (e non se blocca), record, guadagno, costanza, errore con curva e decimi, giri non validi, senza tracce, obiettivo dall'errore, 3 punti + voce, segnalazioni raggruppate, filtro delle tracce, conteggio volte/curve nella memoria, sessione fatta una sola volta, obiettivo al foglio (e scade), riassunto a voce = 3 punti, vecchio riassunto invariato. Suite intera: **680 verdi** (661 + 19).
- Chrome vero (`.lavoro/prova/s03_srv.py` + `s03_chrome.mjs`: server vero con una sessione finta già finita, tracce e segnalazioni vere nella memoria): PC a **1280 e 390 px** e telefono a **390 px**: i 3 punti con i numeri, segnalazioni raggruppate, «segnata come fatta», riassunto a voce = i 3 punti, foglio con l'obiettivo del debriefing, messaggio chiaro senza sessione, nessuno scorrimento laterale. **Tutti i controlli verdi.** Immagini: `anteprima-s03-pc.png`, `anteprima-s03-telefono.png`.

### Non provato (s03)
- Una sessione vera in gioco (le tracce e le frenate qui sono inventate; la scelta «curva» usa la mappa delle curve della pista), voce in cuffia del debriefing, telefono vero fuori casa (provata solo la lettura da `pc/prepost.json` nel codice, non una vera rete). Il debriefing esce quando Simapex chiude la sessione (gioco spento o pausa lunga), come il riassunto di prima.

## Tappa 3 - parte 1 (t01, 22/12, fatto; NON pubblicata): Scuola a 5 gradini e punteggi

### Cosa fa (`simapex/punteggi.py`, `simapex/gradini.py`, `web/scuola.js`; stessa pagina «Progressi» su PC e telefono)
- **Scuola a 5 gradini** (si parte da zero): 1 Hardware e visuale · 2 Riferimenti e costanza · 3 Pedali (freno al 100%, trail braking, gas progressivo) · 4 Bilanciamento e trasferimento di carico · 5 Gara (gomme, traffico, multiclasse in LMU). Il gradino lo sceglie il coach dai punteggi: si sale solo quando la «porta» è aperta (1: 5 giri in una sessione; 2: Costanza ≥ 65 in almeno 2 sessioni; 3: Frenata ≥ 70 e Trail braking ≥ 50; 4: 6 sessioni e Gomme ≥ 60 se misurate). **Non si scende mai da solo** (il gradino raggiunto resta in `punteggi.json`, per gioco).
- **UN solo focus per sessione**: nel gradino, il punteggio più basso (non misurato = da misurare prima). Dopo il gradino 3 il focus passa al gas progressivo.
- **5 punteggi 0-100**, uno per sessione dai giri salvati, con la formula in UNA riga mostrata sotto ogni punteggio: Frenata (70% giri senza bloccaggi + 30% giri col freno a fondo ≥95%), Trail braking (quota di frenata col volante girato, 35% = 100), Costanza (100 meno 25 per ogni 1% di distanza media dei giri puliti dal migliore), Gestione gomme (calo del passo nei run da 5+ giri puliti; 1,5% = 0), Racecraft (metà posizioni guadagnate, metà giri senza bloccaggi; solo se in pista c'erano altre auto). Se i giri non bastano il punteggio è «non ancora» con scritto cosa serve: mai zero inventato. Punteggio di adesso = media delle ultime 3 sessioni che lo misurano; andamento (ultime 20 sessioni) con piccola linea in «Progressi».
- **Storico**: `punteggi.json` nella cartella dati; una riga per sessione (id = primo giro, mai doppia, mai persa anche se il registro dimentica i giri vecchi). Si ricalcola quando apri Progressi, a fine sessione e (copia in memoria, al massimo ogni 5 minuti) per la radio. Solo conti sui giri già salvati: niente letture dal gioco, niente rete, niente IA.
- **Vecchie voci**: Livelli, Corso, Allenamento, Carriera restano com'erano (dati e storico intatti, stesse schermate) e stanno in Menu › Archivio; «Progressi» ora apre con la scuola e sotto ha ancora la schermata Livelli di prima.
- **Focus nel foglio di lavoro (s01)**: campo `focus` e riga «Focus del coach · gradino N»; se non c'è l'obiettivo del debriefing diventa anche l'obiettivo (UNO solo: l'obiettivo del debriefing di s03 resta quello, se c'è) e il tema dei run.
- **Focus nel debriefing (s03)**: riga «Focus del coach · gradino N» con il punteggio preso in quella sessione («Frenata 82 su 100 in questa sessione»), e nel riassunto a voce.
- **In pista** (`regia_radio.imposta_focus`): a livello Coach i consigli di guida (priorità 6) passano solo se parlano del focus; Essenziale e Muto invariati (nessun consiglio di guida); sicurezza, benzina, bandiere ecc. passano come prima. Al gradino 1 («base») nessun consiglio di guida.

### Prove
- `tests/test_t01_scuola.py` (16): punteggi (perfetto/scarso, dati mancanti = nessun numero, racecraft, storico senza perdite né doppioni), gradini (porte, mai in discesa, un solo focus), foglio con/senza focus, debriefing, regia a Coach/Essenziale/Muto. Suite intera 696 verdi (680 + 16; `test_hub` a volte cade da solo per la rete e al secondo giro passa).
- Chrome vero (`.lavoro/prova/t01_srv.py` + `t01_chrome.mjs`: server vero, 6 sessioni inventate): PC a 1280 e 390 px e telefono a 390: 5 gradini, focus, 5 punteggi con formula, foglio col focus, nessuno scorrimento laterale. Immagini: `anteprima-t01-pc.png`, `anteprima-t01-telefono.png`.
- Giri veri di Otto: nel PC di lavoro non c'è il registro dello stile (solo le tracce dei giri in `simapex-data/pc/giri`, usate SOLO in locale, nessun dato nei test): ricavati tempo e freno massimo da 14 file di tracce. Risultato locale: Costanza tra 0 e 50 (giri molto diversi tra loro: i punteggi bassi sono veri), Gomme 67-100, Frenata 100 (qui i bloccaggi non si vedono dalle tracce: sul PC di Otto col registro vero sarà più severa), Trail e Racecraft «non ancora»; gradino 2 (Riferimenti e costanza) quasi ovunque. La soglia della Costanza è stata ammorbidita (da 40 a 25 punti per ogni 1%) dopo questa prova.

### Non provato (t01)
- Il registro dello stile vero di Otto (bloccaggi, trail braking, posizione in gara) e una sessione vera in gioco; la voce del focus in cuffia; telefono vero fuori casa (la copia in `pc/prepost.json` → `scuola` è scritta ma letta solo nel codice). Le soglie (porte dei gradini, 35% di trail, 1,5% di calo gomme) sono stime da tarare sui giri veri dopo qualche sessione.
- I tipi di consiglio del focus (`gradini.TIPI`) seguono le chiavi usate dalla finestra (`blocco`, `presto`, `tardi`, `lento`, `gas`, `pattina`...): da controllare in una sessione Coach vera che i consigli arrivino con quelle chiavi.

## Tappa 3 - parte 2 (t02, 22/12, fatto; NON pubblicata): ingegnere di setup dopo la sessione

### Cosa fa (`simapex/ing_setup.py`, `Squadra.dopo_sessione` / `storico_modifiche`, blocco «Setup» nel debriefing)
- A fine sessione (dentro il debriefing, `debrief.setup`) incrocia le **segnalazioni del pilota** (s02/s03) con la **telemetria già calcolata** in `squadra.diagnosi` (bilancio, bloccaggi, temperature, pressioni) e propone **1-2 modifiche** (prima erano fino a 3: `MAX_CORREZIONI = 2` vale anche per le correzioni ai box). Ogni riga dice «visto da»: «tu», «i dati» o «tu e i dati» (se coincidono la priorità sale).
- Ogni modifica ha il **PERCHÉ in una frase** (`ing_setup.PERCHE`, una per ogni regola di `squadra.RIMEDI`, controllato da un test): «Sposto la ripartizione dei freni indietro di 0,5%: meno freno davanti, così le gomme davanti non si bloccano e il muso gira meglio in ingresso.» Stessa frase nella scheda «Setup ai box» e nel riassunto a voce del debriefing (dopo il focus).
- **File pronto**: ACC come prima (SMX-<Pista>-NN.json NUOVO). **LMU (richiesta di Otto 18/12)**: file `.svm` NUOVO nella stessa cartella setup della pista, copia del setup in uso con le sole modifiche, nome «Simapex <Pista> gg-mm vN» (da v2, prima versione libera). Apertura in modo «x»: non sovrascrive mai (neanche i vecchi «SMX-»). **F1 25**: istruzioni a mano.
- **Il file .svm si scrive solo se è sicuro**: ogni riga da cambiare deve essere `Nome=intero//commento`, comparire UNA volta nella sua sezione, il nuovo valore deve essere un intero ≥ 0 e, se il commento è «P<n>», n deve essere valore+1 (e diventa «P<n+1>»). Se anche una sola riga non torna: NIENTE file e istruzioni a mano con il motivo. Le voci senza riga nel file (ripartizione freni, TC, ABS, pressioni) restano a mano e sono elencate sotto il file. Fine riga e codifica del file originale restano uguali; il commento dei valori a parole diventa «Simapex: era 2 Soft».
- **Storico per auto e pista** (`Squadra.storico_modifiche`, anche in `vista()["storia"]`): cosa, perché e risultato della sessione dopo: «tenuta (è andata meglio / nessuna differenza)», «tornata indietro (è andata peggio)» o «da vedere nella prossima sessione». Appare nel debriefing («Cosa hai già cambiato su questa pista», PC e telefono) e conta solo i setup che Otto ha davvero caricato.
- Parco chiuso: nessuna modifica. Nessun problema chiaro: «Nessuna modifica al setup... tieni questo setup». Il debriefing ricalcolato non crea un secondo file.
- Costo in gioco: nessuno (conti a sessione finita su dati già raccolti; il file si scrive una volta, a gioco chiuso o in box).

### Prove
- `tests/test_t02_ingegnere_setup.py` (16) con file .svm INVENTATI (CRLF, sezioni, commenti «P5», «Medium», «50 Nm»): frase del perché, un perché per ogni regola, file nuovo = copia con le sole righe cambiate e originale intatto, mai sovrascrivere, 6 casi non sicuri = niente file (decimali, commento incoerente, riga doppia, sotto zero, sezione/voce assente) e una riga non sicura blocca tutto, incrocio pilota+dati con «visto da», voci a mano, parco chiuso, F1, storico tenuta/indietro, voce del debriefing. Suite intera 712 verdi (696 + 16). JavaScript controllato con node (`prepost.js`, telefono) e il blocco disegnato con dati finti.

### DA VERIFICARE NEL GIOCO VERO (sul MSI)
1. **Formato .svm reale**: i file veri non sono mai stati visti su questo PC. Aprire un .svm vero e controllare: righe `Nome=intero//commento`, i nomi delle sezioni/voci in `squadra.MENU[LMU]` (REARWING/RWSetting, SUSPENSION/FrontAntiSwaySetting, ecc.) e se «P5» = valore 4 (come ipotizzato). Se non torna, il file non viene scritto (istruzioni a mano) e basta correggere `MENU`.
2. **Il gioco carica il file nuovo?** Comparsa di «Simapex <Pista> gg-mm v2» nel garage di LMU per quell'auto e pista, e se apre senza errori. Limite massimo dei valori (es. ala oltre l'ultimo livello) non conosciuto: guardare se il gioco lo accetta o lo riporta al massimo.
3. Il commento riscritto (`//Simapex: era 2 Soft`) non deve dare fastidio al gioco.
4. Il perché a voce non allunga troppo il debriefing a voce (ora dopo il focus, max 2 frasi).
5. Lo storico «tenuta/tornata indietro» dopo due sessioni vere con una modifica in mezzo.

## Tappa 4 «Calendario dinamico» (u01, 22/12, fatto; NON pubblicata)

### Cosa fa (`simapex/piano.py`, voce «Calendario» del PC = schermata «Gare e calendario», «Calendario» in basso sul telefono)
- **A mano**: lezioni col coach (in chiamata) e gare online, dal PC (card «I tuoi allenamenti», menu a tendina + data + nome) e dal telefono («Aggiungi lezione o gara»). Si sommano alle gare SimGrid condivise dal telefono e al collegamento Google Calendar che c'erano già (stesse voci di `voci_calendario`). Fuori casa il telefono scrive un file in `pc/calendario-telefono/` e il PC lo legge appena è acceso (come le gare condivise); a casa passa da `/api/m/calendario`.
- **Il piano non si salva, si ricalcola da oggi** (`piano.costruisci`, solo conti: niente rete, niente IA, niente gioco). Preferenze modificabili (PC e telefono a casa): giorni e ora della sera in settimana (default lun-ven 21:00), weekend «se hai tempo» (default sab/dom 15:00, usato solo per preparare una gara o una lezione), massimo 4 sessioni a settimana, durata 30/60/90. File `piano_prefs.json`.
- **Prima di una gara**: 6 giorni prima «conoscere pista e auto», 4 giorni prima «passo gara e benzina», il giorno prima «qualifica e partenze». **Dopo una lezione**: sessione di pratica il giorno dopo, col testo della nota della lezione. Senza gare né lezioni: «allenamento libero» la sera in settimana (7 giorni, punto debole di oggi). Mai il giorno di una gara o di una lezione, una sola sessione al giorno.
- **Sessione saltata** (nessun giro nel giorno previsto, ±1 giorno): il giorno passato sparisce; per ogni gara resta UNA sola sessione di recupero, la più importante (passo gara > qualifica > conoscenza; e solo se il lavoro più importante non è già fatto), nel primo giorno libero prima della gara. I giorni previsti tengono il loro posto, il recupero riempie quelli che avanzano; se non c'è posto salta e lo dice in una nota. La gara più vicina ha la precedenza. Lezione di oltre 3 giorni fa: niente più pratica da chiedere. Un giorno con giri vale per un solo bisogno.
- **Ogni allenamento apre il suo foglio (s01)**: `/api/foglio?d=AAAA-MM-GG` (PC) e `/api/m/foglio?d=` (telefono a casa). Passo gara = foglio di gara con benzina della gara (anche a 6 giorni di distanza); qualifica = foglio nuovo con 2 run (riscaldamento + giri secchi con benzina leggera, partenze da fermo); conoscenza = pista e auto della gara, giri puliti; pratica dopo la lezione = obiettivo dalla nota del coach. Riga «Dal calendario: ...» e bottone «Foglio di oggi» per tornare al normale. Fuori casa il telefono legge i fogli dei prossimi 5 allenamenti in `pc/prepost.json` (`piano.fogli`).
- Costo in gioco: nessuno (il piano si calcola quando apri la schermata; nel telefono fuori casa è già in `prepost.json`, mai scritto in pista).

### Prove (con date finte)
- `tests/test_u01_piano.py` (15, lunedì 2 marzo 2026 finto): prima della gara, dopo la lezione, sessione saltata senza arretrati, giro nel giorno previsto = non saltata, gara più vicina per prima, giorni/orari preferiti, preferenze sbagliate, salvataggio, una sessione al giorno, massimo a settimana, oggi già fatto, lezione vecchia, serata finita, voci strane.
- `tests/test_u01_server.py` (7, cartella temporanea e giri finti): piano con lezione + gara, foglio di ogni allenamento (passo gara, qualifica 2 run, pratica dopo lezione con la nota), foglio senza data invariato, voce dal telefono solo di tipi sicuri, saltata nel server, fogli per il telefono, preferenze.
- Chrome vero (`.lavoro/prova/u01_srv.py` + `u01_chrome.mjs`) a **1280 e 390 px**: piano con le sessioni, preferenze, nessuno scorrimento laterale, aggiunta di una lezione dal PC, il foglio aperto è quello del calendario, «Foglio di oggi» torna al normale. Regressione `s01_chrome.mjs`: invariata (l'unico controllo «tel fase pista» era già fuori data dopo s02).

### Non provato (u01)
- Telefono vero: la parte del telefono (piano, aggiungi lezione/gara, foglio per data) è solo controllata come codice (`node --check`) e dai test del server; non è stata aperta in un browser a 390 px con il PC vero.
- Fuori casa: scrittura/lettura di `pc/calendario-telefono/` e di `piano` in `pc/prepost.json` con GitHub vero. Con Google Calendar il piano non scrive niente (solo le gare, come prima).
- Il PC non scrive le sessioni di allenamento in Google Calendar: non richiesto.

## Tappa 5 «Garage» (v01, 22/12, fatto; NON pubblicata): campo visivo, volante G29, storico setup

### Cosa fa (PC: `simapex/web/garage.js` nella schermata Garage; telefono: «Garage» = `setupbox`, funzioni `garage*` in `telefono/index.html`; dati: `simapex/garage.py`, `/api/garage`, `consulta.garage`)
- **Campo visivo (FOV)**: diagonale, formato (16:9, 16:10, 21:9, 32:9, 4:3), distanza occhi-schermo in cm, numero di schermi (1-3). Formula: angolo = 2·arctan(lato / 2·distanza); altezza = verticale, larghezza = orizzontale (×3 con tre schermi, il verticale resta quello di UNO schermo). Risultato: **LMU** gradi verticali (10-100), **ACC** gradi verticali (10-120), **F1 25** scala del gioco -20…+20.
- **F1 25 non è in gradi**: EA non pubblica la conversione. Uso la misura della comunità (0 = 77° orizzontali, 2° per passo) con fonte nel codice (`garage.py`); un altro sito dice che F1 24/25 usano il verticale raddoppiato, quindi il numero è dichiarato «stima da provare». Non ho potuto leggere le pagine dal PC: la fonte è quella del risultato di ricerca.
- **Guida G29 a passi** (una schermata per passo, «Fatto» avanza, i passi fatti restano segnati): gradi di sterzo (900° in G HUB, rotazione per auto nel gioco), freno (linearità, zona morta, forza 100%), forza del volante. Freno **con la telemetria sul PC**: legge `ST.freno` dal vivo, ricorda massimo e minimo e dice se il 100% viene letto (`garage.freno_verdetto`, stessi numeri in JS). Forza del volante: **a sensazione** (nessun dato di saturazione nelle telemetrie lette). La tabella comandi del volante non è stata toccata.
- **Storico setup nel Garage**: `Squadra.storico_garage` (tutte le auto/piste, dalla più recente, tenuta / tornata indietro / da vedere), anche sul telefono.
- Prove: `tests/test_v01_garage.py` (18; formula Python = JS del PC = JS del telefono, controllata con node). Suite intera 752 verdi. Chrome vero `.lavoro/prova/v01_srv.py` + `v01_chrome.mjs` a 1280 e 390 px (26 controlli, nessuno scorrimento laterale).

### Non provato (v01)
- Il FOV di F1 25 nel gioco vero (numero da confrontare a occhio); i valori dei cursori LMU/ACC dal gioco vero (menu e intervalli presi da guide online).
- Il freno con il G29 vero: provato con valori finti (0%, 87%, 100%).
- Sul telefono il controllo del freno dal vivo non c'è (si fa dal PC).

## a01 (22/12, ramo `uscita-23-12`, NON pubblicata): la schermata cambia solo se lo chiede Otto
- Riga per le «Novità»: «Mentre guidi Simapex non cambia più schermata da solo: la cambi solo tu.»
- Regola: con un gioco collegato (e anche a gioco chiuso) la schermata e la fase di Sessione cambiano solo per un gesto di Otto (tocco, tasto, volante, voce, telefono). Mai per timer, rientro ai box, annuncio, fine sessione o dato del gioco.
- Tolti: apertura automatica di «Setup da fare» (annuncio ai box) e dei consigli di fine sessione; rientro automatico nel cruscotto ripartendo; apertura del cruscotto alla prima vista del telefono.
- Al loro posto: piccolo avviso in basso a destra con «Apri» (o a voce «apri setup da fare» / «apri consigli»). La voce dell'ingegnere e il telefono restano come prima.
- Prove: `tests/test_a01_schermata.py`; Chrome vero con gioco LMU finto `.lavoro/prova/a01_pc.mjs` (17 controlli); q07_pc aggiornata. Suite intera verde.

## b01 - Simapex legge tutti i dati di Le Mans Ultimate (ramo `uscita-23-12`, NON pubblicata)

Solo LMU (ACC = zb02, F1 25 = zb03). Elenco dei campi: `CAMPI-COMUNI.md`.
- **Dove**: nuovo `simapex/lmu_estesi.py` (decodifica di tutto: tempi e settori, limiti pista, bandiere, gomme per ruota a 3 zone + carcassa + strato interno, freni, sospensioni, aero, ibrido, danni, pedali grezzi/filtrati, coppia e FFB, meteo, classifica completa); `lmu.py` lo chiama e `comune()` lo mette nel formato comune. Valore impossibile = `null`.
- **Giri salvati** (`analisi.py`): in piu' `settori`, `sporco`, `sporco_motivo` (annullato / incidente / limiti_pista), `sporco_motivi`, `veloce_sessione`, `veloce_sempre`. Come si salvano e si contano i giri NON cambia (`valido` e' letto come prima). Le Sessioni usano i settori veri del gioco se ci sono.
- **Linea rossa (il gioco non rallenta)**: stessa memoria, nessuna lettura in piu' a ogni ciclo. Pochi campi veloci a ogni lettura (~10/s), gomme/freni/ibrido/danni ~3/s, classifica completa (tutte le auto, una copia) al massimo 1/s. Niente IA. Misura con memoria finta (3 auto): ciclo di decodifica prima 0,09 ms, dopo 0,18 ms (circa 0,18% di un core a 10 letture/s); con 30 auto la lettura della classifica pesa qualche KB in piu' una volta al secondo. Il CPU totale di Simapex con il gioco vero NON e' stato misurato: **da misurare** (deve restare sotto oggi + 20%).
- `/api/stato` non manda la classifica (solo `classifica_n`); le risposte e la prova online non portano la classifica (nomi degli altri piloti).

### Da verificare con il gioco vero (nessun LMU in questa prova)
1. **Settori**: il file ufficiale dice che `mCurSector2`/`mLastSector2`/`mBestSector2` sono CUMULATI (s1+s2). Il programma calcola s2 = cumulato - s1 e s3 = giro - cumulato. Controllare che [s1, s2, s3] dell'ultimo giro sommi al tempo del giro e coincida con quello che si vede in gioco; se i numeri sono gia' singoli, i settori resteranno vuoti (non sbagliati) e basta togliere la sottrazione.
2. **Settore attuale**: nella classifica 0 = terzo settore, 1 = primo, 2 = secondo (come rFactor 2). Controllare in pista.
3. **Superficie sotto le ruote**: 2 erba, 3 terra, 4 ghiaia = fuori; 5 cordolo = legale. Se oltre la riga bianca l'asfalto resta «asfalto», le 4 ruote fuori non scattano finche' non si e' sull'erba: i limiti pista «leggeri» saranno meno sensibili del gioco. Guardare `limiti_pista_passi` (contatore del gioco) accanto a `ruote_fuori_n` per un giro con limiti pista.
4. **Giro annullato**: il gioco azzera `mLapInvalidated` col giro nuovo; il programma lo ricorda durante il giro (`sporco_motivo: annullato`) ma `valido` resta quello letto al cambio giro (come prima). Controllare che un giro annullato in gioco risulti `sporco_motivo = annullato`.
5. **Incidente**: soglia di forza dell'urto 3000 (`lmu_estesi.SOGLIA_IMPATTO`), inventata di prudenza: un urto con un muro a bassa velocita' e uno forte vanno guardati in `impatto_forza` per tararla.
6. **Bandiere**: `mYellowFlagState` (testi: in arrivo, box chiusi, ...) e `mSectorFlag` (qualsiasi valore diverso da 0 = gialla) sono da guardare con una gialla vera; bandiera blu = `mFlag == 1`.
7. **Ibrido e energia**: `batteria_pct` da `mBatteryChargeFraction` (0..1), `carica_raw` da `mStateOfCharge` (scala non nota, lasciata cruda), stato motore elettrico 0 non disponibile / 1 inattivo / 2 trazione / 3 recupero. Su un'auto senza ibrido i valori restano 0 o vuoti.
8. **Gomme**: `temp_ottima_c` (scala non nota: Kelvin o gradi, il programma accetta entrambe), usura (1 - mWear), pressione in kPa, carico in N.
9. **FFB / G29**: `ffb_gioco` (-1..1) e `coppia_volante_nm`; `ffb_saturo` = valore >= 0,95. Guardare in una curva veloce se arriva a +-1.
10. **Meteo**: `ora_del_giorno` e `aderenza_pista` sono grezzi (scala non nota); vento in m/s (modulo).
11. **Classifica**: `controllo` (0 giocatore, 1 IA, 2 remoto), `stato` e `sosta_stato`; con 30-60 auto veloce per tutti? Misurare il tempo di una lettura piena in gara con molte auto.

## c01 - In pista in tre schermate: Guida, Tempi, Telemetria (23/12, ramo `uscita-23-12`, NON pubblicata)
- Riga per le «Novità»: «In pista: tre schermate Guida, Tempi e Telemetria, anche sul telefono girato.»
- **Un solo disegno per PC e telefono**: `telefono/pista3.js` (servito dal PC come `/pista3.js` e `/m/pista3.js`, incluso nel telefono, nella cache offline `sw.js` v27). Dati: `simapex/vista_pista.py` (solo calcoli su numeri gia' letti), richiesta `GET /api/m/inpista?sez=guida|tempi|telemetria` (stessa di prima + campo `v`; una richiesta alla volta, 1 s sul PC e 2 s sul telefono come il telecomando di prima; il disegno si rifa solo se i numeri cambiano; la telemetria si chiede solo quando e' aperta).
- **Cosa si vede** (bozza 2 approvata da Otto): barra in alto («Imola, prove» / «P6 · 24:18»), una sezione alla volta, 3 tasti in basso (56 px, 3 colonne). Guida = distacco dal migliore (88 px PC, 60 px telefono, verde/rosso) + riga di caselle (Ultimo giro con icona, Migliore con cronometro viola, Carburante in giri, solo la gomma che scotta «PS 95°» arancione). Tempi = giri dal piu' recente con icona, motivo grigio per i giri sporchi («Track limits, curva 9», «Fuori pista, curva 5», «Incidente», «Annullato dal gioco»), tempo in grassetto, S1-S3 (nascosti solo sul telefono in verticale), legenda in fondo. Telemetria = velocita' dell'ultimo giro (accento) sul migliore (grigio) con divisioni dei settori, sotto differenza Settore 1-2-3 e Totale. Icone 16 px, linea sottile, come approvate.
- **La sezione cambia SOLO con un gesto di Otto**: tocco, tasti 1-2-3 (PC), voce («guida», «mostra i tempi», «apri telemetria»; solo se la schermata e' aperta). Mai da sola, nemmeno ai box, nemmeno girando il telefono (nessun ascolto della rotazione: cambia solo la disposizione con le regole CSS). Telefono girato 844x390: stesse schermate (S1-S3 nei Tempi, riga di 4 caselle in Guida).
- **Solo questa vista mentre si guida**: col gioco collegato e la fase «In pista» aperta il menu e le fasi spariscono; un tocco sulla barra in alto (pista e sessione) li mostra, un secondo li nasconde. A gioco chiuso il menu resta sempre.
- **Dove sono finite le cose di prima**: il cruscotto vecchio era gia' in Archivio («Guida», «Personalizza cruscotto»). La vista scura di s02 (run e giro, obiettivo, gomme, pressioni, benzina) sul PC e il **telecomando a 10 tasti** del telefono stanno ora nella quarta fase di Sessione, **«Run»** (Prima | In pista | Dopo | Run). Il run plan avanza come prima: lo fa la stessa richiesta.
- **Dati veri, mai finti**: il giro sporco (limiti pista, fuori pista, incidente, annullato) non e' MAI il migliore: ne' in «Migliore» (solo giri puliti), ne' nel cronometro viola, ne' nel riferimento del delta (`tracce.py`: il giro sporco si salva con `sp: 1` e non diventa `migliore`; per questo in `server._campionatore` l'analisi gira PRIMA delle tracce). Dove e' successo (posizione sul giro) si ricorda in `sporco_dove` e il numero della curva viene dalla mappa della pista (se la curva piu' vicina e' entro il 5% di giro; altrimenti nessun numero). Numero del giro nel campo `giro`. Settori solo se il gioco li da' tutti e tre (LMU); ACC e F1 25: niente colonne S1-S3, niente divisioni, nella telemetria solo «Totale». Carburante in giri e gomma critica solo se calcolabili; tempo rimasto solo se il gioco lo da' (in gara a giri «giro 5/12»).
- **Prove**: 810 test verdi (21 nuovi in `tests/test_c01_in_pista.py`). Chrome vero con gioco finto LMU, ACC e F1 25 (`prova/c01_chrome.mjs`, 85 + 84 + 84 controlli): 1280 px, 390 px verticale, 844x390 orizzontale; icone giuste, giro sporco mai migliore, girare non cambia sezione, nessun cambio da solo (ai box e con un giro nuovo), tasti/voce, menu, fase «Run», nessun errore JavaScript. Regressione delle prove di prima: vedi riepilogo in fondo alla risposta del lavoro.
- **Da verificare con il gioco vero**: le posizioni dei problemi (la curva «piu' vicina» e' una stima: una 4 ruote fuori e' rilevata dopo l'uscita), il colore/scritta delle gomme critiche (soglie `box_radio.FINESTRA`, carcassa LMU), la lettura a 2 s sul telefono (se il delta sembra lento si puo' scendere a 1 s), i settori (vedi b01).


## d01 - Correzioni dalla sessione del 22/12 (LMU, Portimao e Imola) (23/12, ramo `uscita-23-12`, NON pubblicata, esce con y03)
- **Benzina** (`regia_radio.py`, `web/app.js`): a ogni cambio di sessione e ogni volta che la benzina SALE (rifornimento) gli avvisi benzina si azzerano (coda della regia e «gia' detto»; nella finestra anche i valori ricordati e il conto dei giri); mai avvisi benzina da fermo o ai box (in pista solo a >= 25 km/h e dopo almeno un giro nuovo). Prima: «Benzina per un giro: box adesso» a inizio gara con 87 litri (era in coda dalla qualifica con 8 litri e usciva ai box).
- **Run** (`inpista.py`): i run avanzano e si annunciano solo con dati validi (sessione in tempo reale, benzina > 1 litro); nei menu niente. Il conteggio riparte da Run 1 a ogni sessione nuova e il primo dato valido decide se si e' ai box o in pista (prima i menu davano un «Run 2» finto).
- **Dove perde** (`tracce.perdita_credibile`): una perdita di tratto piu' grande del distacco del giro (+0,5 s) e' un dato sballato: non esce dal consiglio di giro, non va nella scheda dell'ingegnere («DOVE PERDE: non ancora misurabile») e non si dice «Perdi nel tratto N».
- **«Ripeti, non ti ho sentito»** (`radio_ai.py`, `server._risposta_tardi`): attesa di Gemini 3,5 s (era 2,4); se la risposta arriva dopo il «ripeti» ma entro 6 s dall'inizio si dice lo stesso (via regia, come richiesta; solo i codici fissi, non le domande libere).
- **Riconoscimento italiano di Windows**: nessuna correzione (manca sul MSI: y01/y04 lo mettono in «Da fare tu»); prova che l'avvio non blocca e che «manca l'italiano» e' immediato.
- **Analisi lezioni** (`conversazioni.py`): ogni frase porta la sua pista/sessione e la sua scheda, con una riga dove la pista cambia e l'istruzione di confrontare solo con la scheda della stessa frase (errore falso «la scheda indica Algarve» a Imola).
- **Non toccato**: temperature gomme LMU, avvisi tempo sessione e giro migliore, segnalazione «problema auto», setup «SMX Imola 04».
- **Prove**: `tests/test_d01_correzioni.py` (23, gioco finto qualifica -> gara con rifornimento e menu tra le sessioni); 2 prove di `test_r02_radio_veloce.py` aggiornate all'attesa di 3,5 s. Suite intera verde.
- **Da verificare con il gioco vero**: dopo un rifornimento ai box nessun avviso benzina; Run 1 a ogni sessione nuova; risposta tardi di Gemini (6 s) sentita davvero dopo il «ripeti».


## y01 - Le 10 prove si controllano da sole (23/12, ramo `uscita-23-12`, NON pubblicata, esce con y03)
- Riga per le «Novità»: «Le prove ora si controllano da sole mentre giochi; le poche domande arrivano nella Centrale.»
- **Nuovo `simapex/verifica_prove.py`**: `Raccolta` copia ogni 2 s pochi numeri dello stato gia' letto (giri, benzina, gomme, distacchi, TC/ABS/mappa, delta, run, freno, processore) e ricorda avvisi della regia (con freno e sterzo), cambi di livello, scambi radio, tasti del telefono, file di setup creati. Niente IA, niente letture in piu' dal gioco. Hook minimi: `regia_radio.Regia.osserva`, `_registra_radio`, `telecomando_tasto`, `ing_setup.OSSERVA`, `/api/stato` (`_campiona_prove`), `/api/garage`, lezione dal telefono.
- **Quando**: la sessione si chiude quando il gioco non da' dati da 2 minuti o cambia gioco/auto/pista/sessione. Il calcolo parte solo a PC fermo (aspetta `in_pista_ora()`), dura pochi ms (misurato < 1 ms per i test), poi scrive `verifica_prove/<sessione>.json` sul PC; il ciclo del telefono lo manda a `pc/prove/verifica/<sessione>.json` e rilegge `pc/prove/verifica/risposte.json` (copia `verifica_risposte.json`).
- **File**: `{sessione, versione, gioco, prove:[{id, esito, motivo}], domande:[{id, testo, scelte}], chiuse:[id]}` (+ `da_fare` solo se manca l'italiano di Windows: una voce «Aggiungi la voce italiana in Windows», da mettere in «Da fare tu»). Esiti: `superata` / `non_superata` (motivo in parole semplici, per Claude, nessun avviso a Otto) / `non_provata`.
- **Controlli**: 1 radio (un avviso per giro, mai in frenata/curva, livelli cambiati e muto zitto, attese 1 s/3,5 s/8 s, frasi 12 parole, mai silenzio dopo il tasto); 2 voce italiana (c'e' si/no, frasi fisse < 0,5 s); 3 LMU (benzina cala, gomme 55-110 °C, distacchi con altre auto, tempo giro del gioco = salvato); 4 ACC (come 3 con gomme 40-130 + cambi di TC/ABS/mappa); 5 F1 25 (pacchetti, valori plausibili, «dato che il gioco non da'» invece di numeri); 6 In pista (run cambia a ogni rientro ai box, delta, ciclo lento > 3,5 s, processore < 35%); 7 setup via file (creato, leggibile, setup di prima intatto: riletto in `ing_setup`); 8 telecomando (conferma, livello cambiato, segnalazioni salvate); 9 telefono fuori casa; 10 garage (freno 100%).
- **Domande** (max 3 per sessione, mai una gia' risposta, una senza risposta si rifa dopo 3 sessioni): voce in cuffia e risposte giuste (radio LMU), mappa girata giusta (solo pista nuova, il nome pista e' nel testo), «il gioco scattava?», setup nel garage (solo se creato un file), tasti comodi (solo se usati), campo visivo (Garage aperto; F1 25: Più / Meno / Giusto). Una risposta negativa riapre la prova e la riporta a zero.
- **Chiusura**: superata 2 volte = chiusa (non e' piu' nel file, solo in `chiuse`); non superata = resta e azzera il conteggio.
- **Richieste**: le 10 prove x01 sono state tolte da `pc/richieste.json` in simapex-data (ora `[]`); la pagina resta per idee e proposte.
- **Prove**: `tests/test_y01_prove.py` (62, sessioni finte LMU/ACC/F1 25 per ogni controllo, caso buono e caso rotto); suite intera 895 verdi. Provato anche con il programma vero + gioco finto (`.lavoro/prova/y01_prova.py`): stato, Silenzioso, cruscotto, calendario, Garage rispondono; il file di controllo si scrive.
- **Prova 9 (y01-ripresa-1, fatta)**: fuori casa, quando il telefono apre «Prima e dopo la gara» o il Dopo della sessione (dati letti dal deposito), scrive `pc/telefono-letture/<data-ora>.json` con solo `{ora, fuori_casa:true, cosa:'dopo_letto'}` (al massimo uno ogni 10 minuti; a casa niente). Il ciclo del telefono del PC (`_letture_dal_telefono`, mai in pista) lo legge, lo cancella e chiama `RACCOLTA.evento_telefono("dopo_letto")`; con la lezione aggiunta dal telefono la prova 9 diventa «superata». Prove: 5 in `test_y01_prove.py` (telefono finto); suite intera 900 verdi.
- **Soglie ancora da confermare**: il 23/12 non c'e' ancora nessun file `pc/prove/verifica/<sessione>.json` (la versione con i controlli non e' uscita), quindi gomme ACC 40-130 °C, ciclo lento 3,5 s, processore 35% e tempo giro entro 40 ms restano stime: guardare i file dopo la prima sessione vera.
- **Limiti noti (y01)**: (a) [fatto, vedi sopra]; (b) la voce in «Da fare tu» e' nel file (`da_fare`) ma la crea Claude/Centrale, non Simapex; (c) il freno 100% e' «non provata» (non «non superata») se Otto non frena mai a fondo; (d) soglie ACC 40-130 °C e ciclo lento 3,5 s sono stime da confermare con la prima sessione vera.

## b02 - Simapex legge tutti i dati di ACC (ramo `dati-completi`, partito da `uscita-23-12`, NON pubblicata)

Elenco dei campi: `CAMPI-COMUNI.md` (sezione «ACC (b02)»). Stessi nomi di b01 dove il dato esiste.
- **Dove**: nuovo `simapex/acc_estesi.py` (pagine intere physics 800 / graphics 1588 / static 820 byte, offset del documento ufficiale ACC 1.8.12 controllati con la libreria di riferimento; una `struct.unpack` per pagina); `telemetria.py` lo chiama dopo i decoder di sempre (che non cambiano: un errore nei campi nuovi non toglie quelli vecchi). Il `Tracciatore` raccoglie i settori del giro (ACC dà solo l'ultimo settore) e i cambi di TC/ABS/mappa/ripartizione.
- **Giri salvati** (`analisi.py`): `settori`, `sporco` con motivo (annullato / incidente / limiti_pista) come in b01; come si salvano e si contano i giri NON cambia.
- **Linea rossa**: nessuna lettura in piu' della memoria (le tre pagine si leggevano gia' ad ogni lettura; ora piu' lunghe, 3,2 KB invece di 2,2 KB, sempre dentro la pagina di memoria da 4 KB). La pagina static si rilegge ogni 5 s invece che ad ogni lettura. Misura con memoria finta: lettura completa (`Lettore.stato()`) prima 0,05 ms, dopo 0,23 ms (0,23% di un core a 10 letture/s, 141 campi, risposta di `/api/stato` da circa 1 KB a 6 KB). Il CPU totale con ACC vero NON e' stato misurato: **da misurare** (deve restare sotto oggi + 20%). Nessuna IA, nessuna chiamata in piu'.
- Prove: `tests/test_b02_acc_dati.py` (42 prove con byte finti: offset, ogni gruppo di campi, valori impossibili/NaN/campi non usati, pagine corte, settori singoli/cumulativi/incoerenti, cambi regolazioni, giri con motivo). Suite intera: 942 prove verdi.

### Da verificare con ACC vero (nessun ACC in questa prova)
1. **Settori**: ACC da' solo `lastSectorTime` al cambio di settore: non e' scritto se singolo o cumulativo. Il programma lo capisce confrontando con il tempo del giro in corso (tolleranza 1,5 s) e, se non torna, lascia i settori vuoti. Controllare che `ultimi_settori_ms` sommi al tempo del giro e coincida con il gioco; guardare quante volte resta vuoto.
2. **Danno**: `carDamage` ha scala non nota: soglia `SOGLIA_DANNO = 10` per «incidente» inventata di prudenza. Fare un urto piccolo e uno forte e guardare `danno_totale`.
3. **Penalita' di taglio**: `penalty`/`penaltyTime` e la comparsa del motivo `limiti_pista` con un taglio vero; con 4 ruote fuori «leggere» (`ruote_fuori_n` = 4) il gioco conta il limite pista a ruote 2-3 fuori: se serve, tarare.
4. **Delta e stima**: `iDeltaLapTime` col segno di `isDeltaPositive`: guardare che «delta_migliore_s» negativo = piu' veloce del migliore.
5. **Ripartizione freni**: `brakeBias` letto come frazione (0,57 -> 57%); se il gioco dà gia' la percentuale va bene lo stesso (> 1 non si moltiplica); fuori da 20-90 = vuoto.
6. **Usura gomme e temperature a 3 zone**: `tyreWear`, `tyreTempI/M/O`, `wheelLoad` sono «non usati» nel documento: se in gioco sono davvero zeri restano `null` (e `temp_zone`/`temp_gomme_sup` vuoti). Pastiglie e dischi (`padLife`, `discLife`) sono grezzi (unita' non nota: probabilmente mm), da guardare nel corso di una gara lunga.
7. **Pioggia e grip**: `rainIntensity` 0..5 diviso 5; `trackGripStatus` come nel documento (verde...allagata).
8. **`fuelXLap`**: il documento dice float (litri per giro); se il gioco lo scrive in altro modo il campo resta vuoto per i controlli di limite (0,05..100).
9. **Static**: il documento dice 820 byte (la libreria di riferimento ne legge 784 con il nome delle gomme in fondo, versione piu' vecchia): se ACC ne da' meno i campi in fondo restano vuoti, nessun errore.
10. **Finestra soste**: `PitWindowStart/End` grezzi (probabilmente millisecondi di sessione).

## b03 - Simapex legge tutti i dati di F1 25 (ramo `dati-completi`, dopo b02, NON pubblicata)

Elenco dei campi: `CAMPI-COMUNI.md` (sezione «F1 25 (b03)»). Stessi nomi di b01/b02 dove il dato esiste.
- **Dove**: nuovo `simapex/f1_estesi.py` (16 pacchetti del formato 2025, dimensioni controllate sul documento EA); `f1.py` tiene la ricezione e i decoder di sempre (che non cambiano) e poi chiama quelli nuovi dentro un `try`: un errore nei campi nuovi non toglie quelli vecchi (annotato in `diag()["errore_estesi"]`). **Il ricevitore ora legge soltanto e mette in coda; un secondo filo decodifica** (nessun pacchetto perso). La gestione della porta occupata (Track Titan: avviso, «libera porta», nuovo tentativo) e' invariata.
- **Giri salvati** (`analisi.py`): `settori`, `sporco` con motivo, `veloce`; per F1 25 il limite pista e' «avviso di taglio che sale» o «evento PENA di taglio»; una penalita' di tempo da sola non lo e'. Come si salvano e si contano i giri NON cambia.
- **Meteo**: per F1 `meteo` resta una frase (il resto del programma la usa); i dettagli sono in `meteo_dettaglio` e `previsioni_meteo`.
- **Linea rossa (carico)**: misura con pacchetti finti: decodifica 5,1 us per pacchetto prima, 18 us dopo; a ~380 pacchetti al secondo = 0,68% di un core (prima 0,19%). `stato()` 0,02 ms. Il CPU totale con F1 25 VERO non e' stato misurato: **da misurare** (deve restare sotto oggi + 20%).
- Prove: `tests/test_b03_f1_dati.py` (28 prove con pacchetti impacchettati campo per campo dalla documentazione: dimensioni, ogni gruppo di campi, ordine ruote, valori impossibili, pacchetti corti, coda senza perdite, giri salvati). Suite intera: 970 prove verdi.

### Da verificare con F1 25 vero (nessun F1 25 in questa prova)
1. **Settori**: al cambio di giro i settori sono s1, s2 raccolti e s3 = giro - s1 - s2; poi la Session History (arriva a rotazione, circa 1 volta al secondo per auto) li sostituisce con quelli esatti solo se il tempo del giro e' lo stesso. Controllare che sommino al tempo del giro.
2. **Taglio curva**: `cornerCuttingWarnings` e gli eventi PENA con le infrazioni 7, 8, 9, 25-30 (elenco dell'appendice): guardare con un taglio vero quale dei due arriva.
3. **Urto**: soglia 10 punti sul danno carrozzeria (ali, fondo, diffusore, fiancata) inventata di prudenza, piu' l'evento COLL; da tarare.
4. **Superfici**: «fuori» = roccia, ghiaia, fango, sabbia, erba; il cordolo (rumble strip) e' legale. Verificare con un'uscita larga vera.
5. **Zone gialle**: la zona dei commissari e' assegnata al settore dalle distanze `sector2/3LapDistanceStart` (in fondo al pacchetto Session). Controllare con una gialla vera.
6. **Pacchetto 2026 («Season Pack»)**: il documento 2026 non e' stato consultato (pagina EA non raggiungibile da qui): se le dimensioni cambiano i pacchetti si saltano e compaiono in `scartati`.
7. **Lap Positions e Time Trial**: non si ricevono nelle gare normali (solo ogni secondo / solo Time Trial): non visti su dati veri.
8. **Documentazione**: i campi sono stati controllati su una copia GitHub del documento EA (repository MacManley/f1-25-udp, licenza MIT) perche' il forum EA rispondeva 403: dove il testo e' ambiguo (qualche riga unita) vale l'ordine dei campi nel file sorgente del repository.


## e01 - Simapex 1.1.1 «una sola app» (ramo `uscita-1-1-1`, da `dati-completi`) - NON pubblicato (esce con e05)

Telefono (`telefono/index.html`, app da internet e pagina `/m` del PC: stesso codice) con la stessa struttura del PC.
Menu in basso a 4 voci: **Pista · Sessione · Calendario · Garage**; **Impostazioni = rotellina** in alto a destra (con il puntino/numero di Richieste e Novità). Si apre su Pista.

### Dov'è finito cosa
| Prima | Ora |
|---|---|
| Voce «Progressi» in basso | Sessione › Progressi (riga) |
| Voce «Impostazioni» in basso | Rotellina in alto a destra |
| Tasti Prima / In pista / Dopo / Run dentro Sessione | spariti: Sessione è una pagina sola (Prima: tempo e foglio con run plan · Telecomando a casa · Dopo: debriefing) |
| In pista (Guida/Tempi/Telemetria) dentro Sessione › In pista | **Pista** (prima voce), schede Guida · Tempi · Telemetria in alto |
| Run plan e «Run 1 · giro 3/10» | riga dentro Pista › Guida (solo a gioco acceso, a casa) |
| Telecomando (tasti segnalazione, radio, fine run) | Sessione › Telecomando (solo a casa, PC acceso) |
| Archivio | Sessione › Archivio e Impostazioni › Archivio (stessa lista di prima) |
| Richieste, Novità, Come funziona, Comanda il PC | Impostazioni (rotellina); Richieste e Novità anche nell'Archivio |
| Com'è andata, Prima e dopo la gara, Sessioni di gioco, Sessioni passate, Confronta i giri, Allenamento, Lezioni, Tempi (piste) | righe in Sessione |
| Gare online, Tempi community, Guida nei menu, Cruscotto, Setup provati, Profilo, ecc. | Archivio (come prima) |
| Calendario, Garage (Setup ai box) | restano voci del menu |

### Pista
- **Gioco spento** (o fuori casa): l'ULTIMA sessione salvata (`pc/giri/<auto>__<pista>.json` in simapex-data; a casa dal PC `/api/confronto/giri`). Titolo «Imola · ieri», etichetta grigia «non in gioco», grande = giro migliore PULITO della sessione + «obiettivo prossima volta» (dal debriefing salvato), caselle Ultimo giro / Giri / Carburante — / Gomme —. Tempi con settori S1-S3, x rossa e motivo per i giri sporchi; Telemetria = ultimo giro contro il tuo migliore.
- **Gioco acceso** (a casa): la STESSA schermata coi numeri di `/api/m/inpista`: etichetta verde «in diretta 24:18», grande = distacco dal migliore, riga del run.
- Mai schermate speciali: niente più schermo intero con il gioco collegato (`p3on` spento); la scheda cambia solo con un tocco. A01 intatta: navigare nel telefono non cambia lo schermo del PC.
- Giri salvati: `confronto.giri_da_scegliere` ora scrive `sp` (1 = sporco o annullato) e `sm` (motivo: «Track limits, curva 4») accanto a `sx` (settori).
- Verticale e orizzontale: stessa schermata. Orizzontale: intestazione su una riga (gioco + rotellina), menu basso compatto, tabella con S1-S3 (in verticale i settori sono nascosti per stare in 390 px).

### Prove
- 977 test verdi (`tests/test_e01_una_sola_app.py` nuovo; `test_hub` e `test_c01_in_pista` aggiornati al nuovo menu).
- Chrome 390x844 e 844x390, server vero con gioco finto LMU (spento e acceso): 59 controlli (`.lavoro/prova/e1_chrome.mjs`).
- NON provato: telefono vero; PC (`simapex/web/index.html`) NON ancora messo con la stessa struttura (resta con il suo menu a 5 voci) - da fare nel lavoro successivo; Pista con file `.svm`/giri veri di LMU.

## e02 - Simapex 1.1.1 «una sola app»: il PC (ramo `uscita-1-1-1`) - NON pubblicato (esce con e05)

Il PC (`simapex/web`) ha la stessa struttura del telefono (e01) e lo stesso `pista3.js`.
- **Menu**: 4 voci **Pista · Sessione · Calendario · Garage**, in alto sotto la testata sul PC (≥ 901 px), in basso su telefono/tablet. **Rotellina** in alto a destra (sempre lì, anche se la testata va a capo): apre Impostazioni + Archivio (tutte le schermate di prima, con le stesse sezioni). Si apre su **Pista**.
- **Dov'è finito cosa (PC)**: Progressi → Sessione › Progressi; Prima/In pista/Dopo/Run (tasti) → spariti; In pista (Guida/Tempi/Telemetria) → Pista; run plan → riga dentro Pista › Guida (gioco acceso) e dentro il foglio di Sessione; la vecchia vista scura «Run» → i suoi numeri (delta, gomme, benzina) sono già in Pista › Guida; cruscotto personalizzabile, Box, Confronto giri, Sessioni, Lezioni, Allenamento, Guida, Ingegnere, Volante, Guida nei menu, L'ingegnere migliora, Setup da fare, Prima della pista → bottoni in Sessione e voci dell'Archivio. Le schermate aperte da Sessione tengono accesa la voce Sessione (Box = Garage, Gare e calendario = Calendario).
- **Pista** (`web/pistapc.js`): gioco spento = ultima sessione salvata (stesso indice di Confronto giri, `/api/confronto/indice` e `/giri`; titolo «Imola · oggi», etichetta grigia «non in gioco», grande = giro migliore PULITO, obiettivo dal debriefing, carburante/gomme «—»); gioco acceso = la stessa schermata coi dati di `/api/m/inpista` («in diretta», distacco, riga del run). Tasti 1-2-3 e voce come in c01.
- **Niente cambia da solo** (a01): tolto del tutto lo schermo pieno che nascondeva testata e menu col gioco collegato (`p3on`); nessun timer cambia scheda o schermata. Il gioco non rallenta: Pista chiede `/api/m/inpista` una volta al secondo solo se è aperta (come prima); i giri salvati si rileggono al massimo ogni 30 s e solo a gioco spento (in pista il PC risponde «occupato»).
- Prove: 983 test verdi (`tests/test_e02_pc_una_sola_app.py`, test c01/q30 aggiornati); Chrome 1280x800 con gioco finto LMU (41 controlli), ACC e F1 25 (10 ciascuno): menu, rotellina, Pista spenta/accesa, tasti 1-2-3, voce, nessun cambio da solo ai box / a fine sessione / con un giro nuovo, tutte le schermate vecchie raggiungibili da Sessione, 390 px con menu in basso, nessun errore JS. Prova a01 rifatta (17 su 17). Script in `.lavoro/prova/e2_chrome.mjs`, `a01_pc_e02.mjs`.
- NON provato: PC vero con LMU/ACC/F1 veri, giri e file `.svm` veri; telefono vero.
- Da fare (non fatto): FAQ del tutor e `guida_menu` ancora parlano di «Altro ›» nei testi del telefono; la prova a01 vecchia (`a01_pc.mjs`) usa `sfFase` che non esiste più (versione nuova: `a01_pc_e02.mjs`).

## e03 - Collegamento diretto telefono-PC sul Wi-Fi di casa: PROVA TECNICA (24/12, ramo `uscita-1-1-1`) - NON pubblicata, NON collegata all'app (esce con e05 solo se Otto vuole)
**Funziona: SI, ma con una correzione importante sul portalettere (vedi sotto).** Modulo `simapex/collegamento_diretto.py` (PC) + `telefono/diretto.js` (telefono), non ancora usati da server.py ne' da index.html/sw.js.
- Strada: WebRTC DataChannel (sempre cifrato DTLS). Python `aiortc` 1.18 si installa con `pip install --only-binary=:all: aiortc` (solo pacchetti gia' pronti, nessun compilatore; ~115 MB con le librerie, provato in `.lavoro/venv-rtc`). NON e' ancora nei requisiti di Simapex: senza aiortc il modulo dice «non disponibile» e non fa nulla.
- Presentazione (offer/answer con i candidati dentro, 2 messaggi per aggancio) via ntfy, compressa e cifrata+firmata con AES-256-GCM (chiave = SHA-256 della chiave di abbinamento, tipo+identificativo legati al contenuto, ora entro 5 min, rispondo solo a proposte piu' giovani di 20 s). Due «buche» segrete derivate dalla chiave (su/giu). Chi ha la chiave sbagliata non legge e non si aggancia; un messaggio sigillato con la chiave sbagliata nella buca giusta viene scartato senza accendere niente.
- **SCOPERTA: ntfy.sh blocca chi pubblica da una pagina web di un altro sito** (403 «blocked», provato dal Lenovo con Chrome e con curl: POST, PUT e GET /publish con Origin/Referer/Sec-Fetch; senza quelle intestazioni passa). Quindi il telefono (pagina su github.io) NON puo' lasciare messaggi su ntfy.sh. Altri server ntfy pubblici li accettano (provati: ntfy.envs.net, ntfy.adminforge.de, con CORS aperto). Siccome tutto e' cifrato il server e' solo un portalettere: il PC ascolta questi due, il telefono prova in ordine, il PC risponde sullo stesso. **Da controllare: la gara condivisa q24 (0.93.0) e il Calendar q25 fanno `fetch('https://ntfy.sh/...',{method:'POST'})` dalla pagina del telefono: se il blocco vale anche dal telefono di Otto, q24 non funziona fuori casa (a casa il link va diretto al PC).** Non l'ho toccato.
- Thread a parte a priorita' bassa; `fornisci()` deve solo restituire l'ultimo stato gia' pronto (niente lavoro nel ciclo di lettura del gioco). Con nessun telefono resta solo l'ascolto leggero (2 flussi ntfy, nessun import di aiortc, nessun ciclo asyncio); il ciclo WebRTC nasce al primo aggancio e si spegne quando se ne va l'ultimo (provato).
- Prova automatica sul Lenovo (`.lavoro/prova/e03_chrome.mjs <ramo> <secondi> <uscita>` + `e03_pc.py`; Chrome headless <-> Simapex finto che usa il modulo vero; ntfy.envs.net/adminforge veri): 14 su 14.
  - aggancio 4-5 s (candidati mDNS di Chrome risolti dal PC: ok); 1 messaggio al secondo per 10 minuti: 599 ricevuti in 600 s, un solo aggancio, nessun buco;
  - ritardo (stesso PC, stesso orologio): medio 2,2 ms, massimo 15,6 ms; andata e ritorno misurata dal PC: media 0,14 ms, massimo 15,7 ms;
  - riaggancio dopo chiusura e riapertura dell'app: 2,6 s; dopo riavvio di Simapex (app lasciata aperta, da sola): 8,7 s (il telefono si accorge dopo 8 s di silenzio e riprova con attese 2-4-8... s);
  - chiave sbagliata: nessun aggancio e il PC non accende nulla; telefono chiuso: il ciclo WebRTC si spegne.
  - 11 prove nuove in `tests/test_e03_collegamento_diretto.py` (sigilli, rifiuti, regole del modulo); totale 994 verdi.
- **Cosa resta da provare sul telefono vero** (la prova sul Lenovo e' tutta su loopback: i ritardi veri sul Wi-Fi saranno di qualche ms in piu', da misurare): (1) pagina https su github.io -> server ntfy alternativi (blocchi/CORS dalla rete di casa e dal telefono); (2) candidati mDNS di Chrome Android/Safari iOS risolti dal PC (se la rete di casa blocca mDNS/UDP, niente aggancio); (3) firewall di Windows: la prima volta chiedera' di consentire python.exe in rete privata (UDP in ingresso) - senza consenso il telefono non arriva; (4) router con «isolamento client» o Wi-Fi ospiti = niente collegamento; (5) telefono in standby: la connessione cade e riparte da sola; (6) Safari iOS: CompressionStream richiede iOS 16.4+.
- **Se sul telefono vero NON funziona (ripiego)**: app aperta dal PC (`/m`, indirizzo del PC sulla rete di casa) quando si e' a casa, con ritorno automatico all'app online fuori casa. Resta valido e non richiede niente di nuovo.
- Prossimo passo se Otto vuole: collegare `CollegamentoDiretto` a server.py (fornisci = ultimo stato gia' calcolato), `diretto.js` a index.html + sw.js, e usare lo stato diretto per la Pista «in diretta» del telefono; la schermata del PC non cambia mai da sola (a01).

## e04 (24/12) - l'app sul telefono si aggancia da sola al PC (ramo uscita-1-1-1, NON pubblicata, esce con e05)
- Il codice si inquadra una volta (come prima). Poi l'app online (https) apre da sola il collegamento diretto (`telefono/diretto.js` + `simapex/collegamento_diretto.py`) ogni volta che il telefono e sul Wi-Fi di casa con Simapex aperto: niente tasti.
- Col canale aperto `SUL_PC` diventa vero e `api()` manda le chiamate sul canale (il PC le rigira alla sua porta del telefono con la stessa chiave e lo stesso elenco di percorsi permessi: `server._richiesta_diretta`). Quindi Pista in diretta, telecomando, Garage, Sessione ecc. sono quelli di sempre. Lo stato breve arriva ogni secondo dal canale (nessuna lettura in piu del gioco).
- Canale chiuso / fuori casa / PC spento: `SUL_PC` torna falso, si vedono i dati salvati («non in gioco»), nessun errore; si riaggancia da solo (2-3 s).
- «Comanda il PC» non e piu una modalita: la schermata si chiama «Ingegnere». La pagina del PC (/m) resta solo come ripiego (tasto in «Collega il PC») se sul PC manca aiortc.
- a01: tolto il «Il PC mostra: solo il cruscotto / quello che apro qui» e il salto di schermo mentre si naviga. Unico modo: «Mostra sul PC» (Impostazioni e Sessione): Setup, Progressi, Sessioni.
- Prova: `.lavoro/prova/e04_srv.py` + `e04_chrome.mjs <ramo> <porta> <uscita>` (27/27, ntfy veri). Test: `tests/test_e04_app_collegata.py`. 1008 test verdi.
- NON provato: telefono vero (mDNS, firewall Windows per python.exe, isolamento client del router, iOS), aiortc sul PC di Otto (MSI: va incluso o installato).
