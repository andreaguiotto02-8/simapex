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
