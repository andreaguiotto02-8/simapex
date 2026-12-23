# Campi del formato comune (b01)

Ogni lettore di gioco (`lmu.py`, `telemetria.py` per ACC, `f1.py`) produce un dizionario "comune" che arriva a Guida, Sessioni, mappa, ingegnere e radio.
Questa pagina elenca i campi **di Le Mans Ultimate** (LMU). Colonna Gioco: **tutti** = anche ACC/F1 25 gia' li danno; **LMU** = solo LMU per ora (ACC = zb02, F1 25 = zb03).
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
