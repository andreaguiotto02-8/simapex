# Campi del formato comune (b01)

Ogni lettore di gioco (`lmu.py`, `telemetria.py` per ACC, `f1.py`) produce un dizionario "comune" che arriva a Guida, Sessioni, mappa, ingegnere e radio.
Questa pagina elenca i campi **di Le Mans Ultimate** (LMU, b01) e, in fondo, quelli **di ACC** (b02). Colonna Gioco: **tutti** = anche ACC/F1 25 gia' li danno; **LMU** = solo LMU (per ACC vedi la sezione «ACC (b02)»; F1 25 = zb03).
Regola: valore impossibile o non letto = `null` (mai un numero inventato). Per LMU la memoria e' sempre la stessa, letta una volta per ciclo (circa 10 al secondo):
dati veloci a ogni ciclo, dati «lenti» (gomme, freni, ibrido, danni...) circa 3 volte al secondo, classifica completa 1 volta al secondo.
I nomi con prefisso `mXxx` sono i campi del file ufficiale del gioco (`SharedMemoryInterface.hpp`).

## Base (gia' c'erano)
| Campo | Unita' | Gioco | Da |
|---|---|---|---|
| collegato, gioco, stato_codice, stato_gioco | - | tutti | - |
| auto, nome_auto, pista, nome_pista | testo (`lmu_` davanti per LMU) | tutti | mVehicleModel, mTrackName |
| sessione (0 prove, 1 qualifica, 2 gara), tipo_sessione | codice / testo | tutti | mSession |
| velocita | km/h | tutti | mLocalVel |
| marcia, giri_motore, giri_motore_max | testo / giri/min | tutti | mGear, mEngineRPM |
| acceleratore, freno, sterzo | 0..1 (sterzo -1..1, filtrati) | tutti | mFiltered* |
| carburante, serbatoio | litri | tutti | mFuel, mFuelCapacity |
| energia_virtuale | % | LMU | mVirtualEnergy |
| pressioni, pressioni_kpa, temp_gomme (carcassa), temp_gomme_sup, temp_freni, usura_gomme (% usata), mescola | psi / kPa / C / % | tutti | mWheels |
| giri_completati, posizione, ultimo_giro_ms, miglior_giro_ms, giro_corrente_ms, ultimo_giro, miglior_giro | ms | tutti | classifica |
| giro_valido | si/no (falso = annullato dal gioco) | tutti | mLapInvalidated |
| in_box, classe, auto_in_pista | - | tutti | mInPits, mVehicleClass |
| temp_aria, temp_asfalto, pioggia | C / 0..1 | tutti | sessione |
| gap_lmu_davanti_ms, gap_lmu_dietro_ms | ms | LMU | mTimeGapCar* |
| pos_norm, lunghezza_m, coordinate | 0..1 / m / m | tutti | mLapDist, mPos |
| regolazioni (tc, abs, mappa, migrazione, barre, ripartizione: `{v, max}`) | passi | LMU | mTC, mABS, mMotorMap, mMigration, mFront/RearAntiSway |
| tc, abs_livello, mappa_motore, ripartizione_freno (% davanti) | - | LMU | idem |
| tempo_rimasto_s, giri_totali, tempo_sessione_s, tempo_alla_partenza_s, fase | s / giri / numero | LMU | mSessionTimeRemaining, mMaxLaps, mCurrentET, mGamePhase |

## Tempi (b01)
| Campo | Unita' | Gioco | Da |
|---|---|---|---|
| settore | 1, 2, 3 (il gioco usa 0 = terzo) | LMU | classifica mSector |
| settori_corrente_ms | [s1, s2, null] ms, del giro in corso (null se non ancora fatto) | LMU | mCurSector1/2 |
| ultimi_settori_ms | [s1, s2, s3] ms dell'ultimo giro | LMU | mLastSector1/2 + mLastLapTime |
| settori_miglior_giro_ms | [s1, s2, s3] ms del giro migliore | LMU | mBestLapSector1/2 + mBestLapTime |
| migliore_s1_ms, migliore_s1s2_ms | ms (s1+s2 cumulato, come il gioco) | LMU | mBestSector1/2 |
| delta_migliore (dentro `d`, non nel comune) | s | LMU | mDeltaBest |
| dietro_leader_s, dietro_davanti_s, stima_giro_s | s | LMU | mTimeBehindLeader/Next, mEstimatedLapTime |
| tempo_et_s | s (ora di gioco) | LMU | mElapsedTime |
| classifica | lista, una riga per auto (sotto) | LMU | vehScoringInfo |

Riga di `classifica`: posizione, id, pilota, auto, classe, giri, ultimo_ms, migliore_ms, ultimi_settori_ms, settore, dietro_leader_s, giri_dietro_leader, dietro_davanti_s, giri_dietro_davanti, ai_box, in_garage, soste, penalita, stato (in corsa/arrivato/ritirato/squalificato), gialla, bandiera_blu, controllo (giocatore/IA/remoto), giocatore, tempo_nel_giro_s, stima_giro_s, sosta_stato. La classifica NON va online (ha i nomi degli altri piloti) e `/api/stato` ne da' solo il numero (`classifica_n`).

## Limiti pista, penalita', bandiere (b01)
| Campo | Unita' | Gioco | Da |
|---|---|---|---|
| ruote_fuori | [4 si/no] (erba, terra, ghiaia; il cordolo e' legale) | LMU | mSurfaceType delle 4 ruote |
| ruote_fuori_n | 0..4 (4 = limiti pista «leggeri») | LMU | idem |
| superfici_ruote | 4 nomi (asfalto, bagnato, erba, terra, ghiaia, cordolo, speciale) | LMU | mSurfaceType |
| limiti_pista_passi | numero (contatore del gioco) | LMU | mTrackLimitsSteps |
| penalita | numero | LMU | mNumPenalties |
| stato_gara | in corsa / arrivato / ritirato / squalificato | LMU | mFinishStatus |
| bandiere.gialla_sessione | testo (nessuna, in arrivo, box chiusi, ..., ultimo giro) | LMU | mYellowFlagState |
| bandiere.gialle_settore | [3 si/no] | LMU | mSectorFlag |
| bandiere.blu, bandiere.sotto_gialla | si/no | LMU | mFlag, mUnderYellow |
| bandiere.semaforo, bandiere.semafori_rossi | numeri | LMU | mStartLight, mNumRedLights |
| in_garage, sosta_stato | si/no / testo | LMU | mInGarageStall, mPitState |

## Auto (b01)
| Campo | Unita' | Gioco | Da |
|---|---|---|---|
| ruote[4] (ant sx, ant dx, post sx, post dx): pressione_kpa, usura_pct (usata), temp_sup_c [3 zone], temp_carcassa_c, temp_interno_c [3 zone], temp_ottima_c, carico_n, grip (0..1,5), freno_temp_c, freno_pressione (0..1), sosp_escursione_m, altezza_m, campanatura_rad, convergenza_rad, terreno, superficie, superficie_nome, fuori_pista, piatta, staccata, mescola_n, mescola_tipo | vedi nome | LMU | mWheels |
| pedali: gas_grezzo, gas, freno_grezzo, freno, frizione_grezza, frizione, sterzo_grezzo, sterzo | 0..1 (sterzo -1..1) | LMU | mUnfiltered*, mFiltered* |
| coppia_volante_nm | Nm | LMU | mSteeringShaftTorque |
| ffb_gioco, ffb_saturo | -1..1 / si se >= 0,95 | LMU | FFBTorque (generale) |
| angolo_volante_gradi | gradi | LMU | mPhysicalSteeringWheelRange |
| motore: acqua_c, olio_c, coppia_nm, surriscaldato, turbo_pressione, limitatore | C / Nm | LMU | mEngine*, mTurboBoostPressure |
| aero: ala_ant_altezza_m, deportanza_ant_n, deportanza_post_n, resistenza_n, ala_ant_attiva, ala_post_attiva, ala_post_legale | m / N | LMU | mFrontWingHeight, mFront/RearDownforce, mDrag |
| sospensioni: terza_ant_m, terza_post_m, altezza_ant_m, altezza_post_m | m | LMU | mFront/Rear3rdDeflection, mFront/RearRideHeight |
| ibrido: batteria_pct, stato (non disponibile/inattivo/trazione/recupero), coppia_nm, giri, temp_motore_c, temp_acqua_c, recupero, carica_raw | % / Nm / C | LMU | mBatteryChargeFraction, mElectricBoost*, mRegen, mStateOfCharge |
| danni: ammaccature[8] (0-2), massimo, staccato; impatto_et, impatto_forza (ultimo urto) | numeri | LMU | mDentSeverity, mDetached, mLastImpact* |
| luci, tergicristalli, soste_programmate, abs_attivo, tc_attivo | - | LMU | mHeadlights, mWiperState, mScheduledStops, mABSActive, mTCActive |
| g_laterale, g_longitudinale | g | LMU | mLocalAccel |

## Sessione e meteo (b01)
| Campo | Unita' | Gioco | Da |
|---|---|---|---|
| meteo: nuvole, pioggia (0..1), temp_aria_c, temp_pista_c, vento_ms, umidita_pista {min, max, media} (0..1), copertura_nuvole, ora_del_giorno, aderenza_pista | vedi nome | LMU | InfoSessione |
| sessione_info: fase_nome, giri_massimi, fine_sessione_s, setup_fisso, limiti_passi_per_penalita, limiti_passi_per_punto, pilota | - | LMU | InfoSessione |

## Giro salvato (registro `giri_coach.json`, b01)
Campi **in piu'**, il resto non cambia: `settori` ([s1,s2,s3] ms, solo se il gioco li da' tutti e tre), `sporco` (si/no), `sporco_motivo` (`annullato` = il gioco ha annullato il giro; `incidente` = urto forte nel giro; `limiti_pista` = 4 ruote fuori o passi dei limiti pista in aumento; null = pulito), `sporco_motivi` (tutti i motivi), `veloce_sessione` e `veloce_sempre` (giro pulito piu' veloce di tutti i giri puliti di quella sessione / di sempre, stessa auto e pista).
`valido` resta come prima (letto dal gioco al momento del giro nuovo).

c01: nei giri salvati anche `giro` (numero del giro appena finito) e `sporco_dove` (dove sul giro, 0..1, e' successo il primo problema: `limiti`, `fuori`, `incidente`, `annullato`). Nelle tracce un giro sporco ha `sp: 1` e non diventa mai il `migliore`.


---

# ACC (b02)

ACC dà i suoi dati in **tre pagine di memoria condivisa**, lette per intero (prima physics si leggeva per 512 byte, graphics per 1420, static per 256): **physics 800 byte, graphics 1588 byte, static 820 byte** (documento ufficiale Kunos «ACC Shared Memory v1.8.12», controllato campo per campo con la libreria di riferimento PyAccSharedMemory; il codice è `simapex/acc_estesi.py`, ogni pagina si decodifica con una sola `struct.unpack`).
Come per LMU: valore impossibile, NaN o campo «non usato da ACC» (tutti zeri) = `null`, mai un numero inventato. La pagina `static` non cambia in sessione: si rilegge ogni 5 secondi. I nomi del pilota (`playerName`, ecc.) **non** si leggono. Dove ACC non dà un dato (classifica con i nomi, usura gomme in %, ibrido, aero) il campo manca, non si finge.
Gli offset del file ufficiale sono nel test `tests/test_b02_acc_dati.py` (`test_offset_noti`): `isValidLap` è un **intero** a 1408 (come già usato), non un byte.

## Tempi e giro
| Campo | Unità | Da (ACC) |
|---|---|---|
| settore (1,2,3), tipo_sessione (Prove libere, Qualifica, Gara, Hotlap...) | - | currentSectorIndex + 1, session |
| giro_valido | si/no | isValidLap |
| ultimo_settore_ms, split_ms | ms | lastSectorTime, iSplit (grezzi, come li dà il gioco) |
| settori_corrente_ms | [s1, s2, null] ms | raccolti dal programma al cambio di settore |
| ultimi_settori_ms | [s1, s2, s3] ms, solo se i tre tornano col tempo del giro | s1 e s2 raccolti, s3 = giro - s1 - s2 |
| settori_miglior_giro_ms | [s1, s2, s3] ms del giro migliore (da quando il programma è aperto su quell'auto e pista) | idem |
| delta_migliore_s | s (negativo = più veloce del migliore) | iDeltaLapTime, isDeltaPositive |
| stima_giro_s | s | iEstimatedLapTime |
| tempo_rimasto_s (già c'era), tempo_guida_rimasto_s, tempo_guida_totale_rimasto_s | s | sessionTimeLeft, driverStintTimeLeft, driverStintTotalTimeLeft |
| gap_davanti_ms, gap_dietro_ms, dietro_davanti_s | ms / s | gapAhead, gapBehind |
| auto_in_pista, posizione | numeri | activeCars, position |

Classifica: ACC **non** dà la classifica con tempi e nomi (solo la tua posizione, quante auto e i due distacchi): non c'è il campo `classifica`.

## Limiti pista, penalità, bandiere
| Campo | Unità | Da (ACC) |
|---|---|---|
| ruote_fuori_n | 0..4 (4 = limiti pista «leggeri») | numberOfTyresOut |
| penalita | 0/1 (c'è una penalità o un tempo da scontare) | penalty, penaltyTime |
| penalita_tempo_s, penalita_tipo (testo), penalita_taglio (si/no) | s / testo / si-no | penaltyTime, penalty (22 codici del documento; un codice nuovo diventa «sconosciuta N») |
| bandiere.gialla_sessione ("gialla"/"nessuna"), gialle_settore [3], blu, sotto_gialla, bianca, verde, scacchi, rossa, nera, arancione, bandiera_giocatore | si/no / testo | GlobalYellow..GlobalRed, flag |
| in_box (già c'era), in_corsia_box, limitatore_box | si/no | isInPit, isInPitLane, pitLimiterOn |
| soste_obbligatorie_mancanti, sosta_obbligatoria_fatta, finestra_soste [apre, chiude] | numero / si-no / numeri grezzi | missingMandatoryPits, mandatoryPitDone, PitWindowStart/End |

## Auto
| Campo | Unità | Da (ACC) |
|---|---|---|
| ruote[4] (ant sx, ant dx, post sx, post dx): pressione_kpa, temp_carcassa_c, temp_sup_c [interna, centro, esterna] (solo se ACC le dà, di solito zero = null), usura_pct / carico_n / campanatura_rad / sporco_gomma (campi «non usati» = null), slip, slip_rapporto, slip_angolo, freno_temp_c, freno_pressione (grezza 0..1), freno_pastiglia, freno_disco (vita residua grezza, unità non nota), sosp_escursione_m, danno_sospensione, vel_angolare_rad_s | vedi nome | wheelPressure (psi x 6,895), tyreCoreTemp, tyreTempI/M/O, wheelSlip, slipRatio, slipAngle, brakeTemp, brakePressure, padLife, discLife, suspensionTravel, suspensionDamage, wheelAngularSpeed |
| pressioni_kpa, temp_gomme_sup, temp_gomme_interne, temp_gomme_esterne, freni_pressione, freni_pastiglie, freni_dischi, slip_gomme, danno_sospensioni | liste di 4 | le stesse cose in forma «una lista per grandezza» |
| mescola (testo), mescola_secco, mescola_bagnato, gomme_pioggia, set_gomme_attuale, set_gomme_strategia, mfd.set_gomme, mfd.benzina_da_aggiungere, mfd.pressioni_psi | - | tyreCompound, dryTyresName, wetTyresName, rainTyres, currentTyreSet, strategyTyreSet, mfd* |
| carburante (già c'era), serbatoio (l), consumo_giro_l, consumo_gioco (come prima), giri_di_benzina, benzina_usata | l / giri | fuel, maxFuel, fuelXLap, fuelEstimatedLaps, usedFuel |
| tc, abs_livello, mappa_motore (già c'erano), tc_taglio, ripartizione_freno (% davanti) | passi / % | TC, ABS, EngineMap, TCCut, brakeBias |
| regolazioni_acc {tc, tc_taglio, abs, mappa, ripartizione}, cambi_regolazioni (ultimi 20: cosa, da, a, giro, pos) | - | il programma confronta una lettura con la precedente (il campo `regolazioni` resta solo di LMU) |
| tc_attivo, abs_attivo, tc_intervento, abs_intervento | si/no / numero | tcinAction, absInAction, tc, abs |
| danni_carrozzeria {davanti, dietro, sinistra, destra, centro}, danno_totale, danno_sospensioni | numeri (scala non nota) | carDamage, suspensionDamage |
| sospensioni {altezza_ant_m, altezza_post_m, baricentro_m}, assetto_auto {imbardata_rad, beccheggio_rad, rollio_rad} | m / rad | rideHeight, cgHeight, heading, pitch, roll |
| motore {acqua_c, turbo_pressione, giri_max, acceso, accensione, avviamento}, acqua_c, scarico_c | C / numeri | waterTemp, turboBoost, currentMaxRpm, isEngineRunning, ignitionOn, starterEngineOn, exhaustTemperature |
| ffb_gioco, ffb_saturo (>= 0,95), vibrazioni {cordoli, scivolamento, g, abs}, frizione (pedali.frizione), g_laterale, g_longitudinale | -1..1 / g | finalFF, *Vibration, clutch, accG |
| luci {pioggia, lampeggio, livello, freccia_sx, freccia_dx}, tergicristalli, menu_setup_aperto, linea_ideale, controllo_ia | - | rainLights, flashingLights, lightsStage, directionLights*, wiperLV, isSetupMenuVisible, idealLineOn, isAIControlled |

## Sessione e meteo
| Campo | Unità | Da (ACC) |
|---|---|---|
| meteo {pioggia 0..1, pioggia_nome, pioggia_tra_10min, pioggia_tra_30min, temp_aria_c, temp_pista_c, vento_ms, vento_direzione_rad, aderenza_pista, aderenza_codice, ora_del_giorno_s, stato_pista} | vedi nome | rainIntensity (0..5, diviso 5), rainIntensityIn10/30min, airTemp, roadTemp, windSpeed, windDirection, trackGripStatus, Clock, trackStatus |
| pioggia, pioggia_livello (0..5), pioggia_10min, pioggia_30min, aderenza_pista (verde, veloce, ottimale, unta, umida, bagnata, allagata), stato_pista | - | idem, anche piatti |
| online, penalita_attive, sessioni_n, auto_n, settori_pista, giri_motore_max, aiuti {consumo, gomme, danni, stabilita, frizione_auto, coperte_gomme}, versione_memoria, versione_gioco | - | pagina static |
| distanza_stint_m, indice_sessione | m / numero | distanceTraveled, sessionIndex |

## Non letti (ACC li dà, ma non servono o non sono usati dal gioco)
`tyreContactPoint/Normal/Heading`, `mz`, `fx`, `fy`, `velocity`, `localVelocity`, `ballast`, `airDensity`, KERS/ERS/DRS/P2P (non usati da ACC), `replayTimeMultiplier`, `surfaceGrip` (sempre 0), nomi del pilota. Le due pagine restano comunque lette per intero.

## Giri salvati di ACC (b02)
Stessi campi di b01 (`settori`, `sporco`, `sporco_motivo`, `sporco_motivi`, `veloce_sessione`, `veloce_sempre`, `sporco_dove`). Motivi per ACC: `annullato` = `giro_valido` falso; `limiti_pista` = 4 ruote fuori, oppure una penalità di taglio nuova nel giro, oppure `penalita_tempo_s` che sale; `incidente` = `danno_totale` salito di almeno 10 (`acc_estesi.SOGLIA_DANNO`, da tarare). Come si salvano e si contano i giri NON cambia.
