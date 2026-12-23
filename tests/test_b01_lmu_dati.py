"""b01: tutti i dati di Le Mans Ultimate dalla memoria condivisa (byte finti, nessun gioco)."""
import os
import tempfile
import unittest

from simapex import lmu, lmu_estesi as E
from simapex.analisi import Analisi


def finta(ruote_fuori=0, **extra):
    """Memoria con quasi tutti i campi riempiti con valori credibili."""
    m = lmu.Memoria()
    m.generic.gameVersion = 1300
    m.generic.FFBTorque = 0.97
    s = m.scoring.scoringInfo
    s.mTrackName, s.mSession, s.mNumVehicles = b"Monza", 10, 3
    s.mGamePhase, s.mYellowFlagState = 5, 5
    s.mSectorFlag[1] = 1
    s.mStartLight, s.mNumRedLights = 3, 5
    s.mMaxLaps, s.mEndET, s.mCurrentET = 20, 4000.0, 1200.0
    s.mDarkCloud, s.mRaining, s.mAmbientTemp, s.mTrackTemp = 0.4, 0.1, 22.0, 31.0
    s.mWind.x, s.mWind.z = 3.0, 4.0
    s.mMinPathWetness, s.mMaxPathWetness, s.mAvgPathWetness = 0.0, 0.3, 0.1
    s.mCloudCoverage, s.mTrackGripLevel, s.mTimeOfDay = 4, 2, 50000.0
    s.mTrackLimitsStepsPerPenalty, s.mTrackLimitsStepsPerPoint = 3, 1
    s.mPlayerName = b"Otto"
    t = m.telemetry
    t.activeVehicles, t.playerVehicleIdx, t.playerHasVehicle = 3, 1, True
    p = t.telemInfo[1]
    p.mID = 7
    p.mVehicleName, p.mVehicleModel, p.mTrackName = b"Ferrari 499P #50", b"Ferrari 499P", b"Monza"
    p.mLocalVel.z = -50.0
    p.mGear, p.mEngineRPM, p.mEngineMaxRPM, p.mFuel, p.mFuelCapacity = 5, 8000.0, 9000.0, 40.0, 90.0
    p.mElapsedTime, p.mLapStartET = 1200.0, 1100.0
    p.mUnfilteredThrottle, p.mFilteredThrottle = 0.9, 0.8
    p.mUnfilteredBrake, p.mFilteredBrake = 0.5, 0.4
    p.mUnfilteredSteering, p.mFilteredSteering = -0.3, -0.25
    p.mUnfilteredClutch, p.mFilteredClutch = 0.0, 0.0
    p.mSteeringShaftTorque = 12.5
    p.mEngineWaterTemp, p.mEngineOilTemp, p.mEngineTorque = 90.0, 105.0, 600.0
    p.mFrontWingHeight, p.mFrontDownforce, p.mRearDownforce, p.mDrag = 0.05, 2500.0, 3500.0, 1800.0
    p.mFront3rdDeflection, p.mRear3rdDeflection, p.mFrontRideHeight, p.mRearRideHeight = 0.01, 0.02, 0.04, 0.05
    p.mBatteryChargeFraction, p.mElectricBoostMotorState = 0.62, 2
    p.mElectricBoostMotorTorque, p.mElectricBoostMotorRPM, p.mElectricBoostMotorTemperature = 200.0, 9000.0, 70.0
    p.mDentSeverity[2] = 1
    p.mLastImpactET, p.mLastImpactMagnitude = 1180.0, 8000.0
    p.mLapInvalidated, p.mTrackLimitsSteps = True, 2
    p.mVirtualEnergy, p.mRearBrakeBias, p.mCurrentSector = 0.55, 0.46, 2
    p.mPhysicalSteeringWheelRange = 540.0
    p.mFrontTireCompoundName, p.mRearTireCompoundName = b"Medium", b"Medium"
    p.mTC, p.mTCMax, p.mABS, p.mABSMax, p.mMotorMap, p.mMotorMapMax = 3, 10, 2, 12, 1, 4
    p.mMigration, p.mMigrationMax, p.mFrontAntiSway, p.mFrontAntiSwayMax = 5, 10, 4, 8
    for i, w in enumerate(p.mWheels):
        w.mPressure, w.mWear, w.mTireLoad, w.mGripFract = 165.0, 0.9, 4200.0, 0.98
        w.mTemperature[:] = [358.15, 360.15, 356.15]
        w.mTireCarcassTemperature = 348.15
        w.mTireInnerLayerTemperature[:] = [350.15, 351.15, 352.15]
        w.mBrakeTemp, w.mBrakePressure = 450.0, 0.6
        w.mSuspensionDeflection, w.mRideHeight, w.mCamber, w.mToe = 0.03, 0.045, -0.04, 0.002
        w.mTerrainName = b"ROAD"
        w.mSurfaceType = 2 if i < ruote_fuori else 0
        w.mOptimalTemp = 363.15
    for k, v in extra.items():
        setattr(p, k, v)
    for i, (idd, pos, nome, cl) in enumerate([(3, 1, b"Rossi", b"Hypercar"), (7, 2, b"Otto", b"Hypercar"), (9, 3, b"Bianchi", b"LMP2")]):
        a = m.scoring.vehScoringInfo[i]
        a.mID, a.mPlace, a.mDriverName, a.mVehicleClass, a.mVehicleName = idd, pos, nome, cl, b"auto" + nome
        a.mLastLapTime, a.mBestLapTime = 100.0 + i, 99.0 + i
        a.mTotalLaps, a.mNumPitstops = 5, 1
        a.mTimeBehindLeader, a.mTimeBehindNext = i * 2.5, 2.5 if i else 0.0
    me = m.scoring.vehScoringInfo[1]
    me.mIsPlayer, me.mSector = True, 2
    me.mCurSector1, me.mCurSector2 = 30.0, 62.0
    me.mLastSector1, me.mLastSector2, me.mLastLapTime = 31.0, 66.0, 101.0       # settori 31 + 35 + 35
    me.mBestSector1, me.mBestSector2 = 30.5, 64.0
    me.mBestLapSector1, me.mBestLapSector2, me.mBestLapTime = 30.8, 65.8, 99.5
    me.mNumPenalties, me.mUnderYellow, me.mFlag, me.mPitState = 2, True, 1, 0
    return bytes(m)


def leggi_da(buf):
    return lambda pos, n: buf[pos:pos + n]


class TestCampiLMU(unittest.TestCase):
    def setUp(self):
        self.buf = finta(ruote_fuori=0)
        self.d = lmu.decodifica(leggi_da(self.buf), None, True)
        self.c = lmu.comune(self.d)

    # --- tempi
    def test_settori(self):
        self.assertEqual(self.c["settore"], 2)
        self.assertEqual(self.c["settori_corrente_ms"], [30000, 32000, None])
        self.assertEqual(self.c["ultimi_settori_ms"], [31000, 35000, 35000])
        self.assertEqual(self.c["settori_miglior_giro_ms"], [30800, 35000, 33700])
        self.assertEqual((self.c["migliore_s1_ms"], self.c["migliore_s1s2_ms"]), (30500, 64000))
        self.assertEqual(self.c["ultimo_giro_ms"], 101000)

    def test_settori_che_non_tornano_restano_vuoti(self):
        # se la somma non fa il tempo del giro, i numeri non sono quelli che credo: niente settori inventati
        self.assertEqual(E.settori_ms(31.0, 66.0, 60.0), [None, None, None])        # giro piu' corto dei settori
        self.assertEqual(E.settori_ms(-1.0, -1.0, 100.0), [None, None, None])
        self.assertEqual(E.settori_ms(31.0, 30.0, 100.0), [None, None, None])      # secondo cumulato minore del primo
        self.assertEqual(E.settori_ms(float("nan"), 66.0, 101.0), [None, None, None])

    def test_giro_attuale_ultimo_migliore_delta(self):
        self.assertEqual(self.c["giro_corrente_ms"], 100000)
        self.assertEqual(self.c["miglior_giro_ms"], 99500)
        self.assertEqual(self.c["giri_completati"], 5)
        self.assertIn("delta_migliore", self.d)

    def test_classifica_completa(self):
        cl = self.c["classifica"]
        self.assertEqual([r["posizione"] for r in cl], [1, 2, 3])
        self.assertEqual(cl[0]["pilota"], "Rossi")
        self.assertEqual(cl[2]["classe"], "LMP2")
        self.assertEqual(cl[1]["ultimo_ms"], 101000)
        self.assertEqual(cl[1]["migliore_ms"], 99500)
        self.assertEqual(cl[2]["dietro_leader_s"], 5.0)
        self.assertEqual(cl[2]["dietro_davanti_s"], 2.5)
        self.assertEqual(cl[1]["soste"], 1)
        self.assertTrue(cl[1]["giocatore"])
        self.assertEqual(cl[1]["ultimi_settori_ms"], [31000, 35000, 35000])

    def test_classifica_senza_lettura_piena_non_c_e(self):
        d = lmu.decodifica(leggi_da(self.buf), None, False)
        self.assertNotIn("classifica", d)
        self.assertEqual(d["posizione"], 2)     # la riga del giocatore si legge comunque

    # --- limiti pista
    def test_giro_annullato_e_limiti(self):
        self.assertFalse(self.c["giro_valido"])
        self.assertEqual(self.c["limiti_pista_passi"], 2)
        self.assertEqual(self.c["penalita"], 2)
        self.assertEqual(self.c["sessione_info"]["limiti_passi_per_penalita"], 3)
        self.assertEqual(self.c["ruote_fuori_n"], 0)

    def test_ruote_fuori(self):
        for n in (0, 2, 4):
            d = lmu.decodifica(leggi_da(finta(ruote_fuori=n)), None)
            c = lmu.comune(d)
            self.assertEqual(c["ruote_fuori_n"], n)
        self.assertEqual(c["superfici_ruote"], ["erba"] * 4)
        self.assertEqual(c["ruote"][0]["terreno"], "ROAD")

    def test_cordolo_non_e_fuori(self):
        m = lmu.Memoria.from_buffer_copy(finta())
        for w in m.telemetry.telemInfo[1].mWheels:
            w.mSurfaceType = 5
        c = lmu.comune(lmu.decodifica(leggi_da(bytes(m)), None))
        self.assertEqual(c["ruote_fuori_n"], 0)
        self.assertEqual(c["superfici_ruote"], ["cordolo"] * 4)

    def test_bandiere(self):
        b = self.c["bandiere"]
        self.assertEqual(b["gialla_sessione"], "ultimo giro")
        self.assertEqual(b["gialle_settore"], [False, True, False])
        self.assertTrue(b["blu"])
        self.assertTrue(b["sotto_gialla"])
        self.assertEqual((b["semaforo"], b["semafori_rossi"]), (3, 5))

    def test_bandiera_gialla_negativa_e_vuota(self):
        m = lmu.Memoria.from_buffer_copy(finta())
        m.scoring.scoringInfo.mYellowFlagState = b"\xff"       # -1 = non valido
        c = lmu.comune(lmu.decodifica(leggi_da(bytes(m)), None))
        self.assertIsNone(c["bandiere"]["gialla_sessione"])

    # --- auto
    def test_gomme_per_ruota(self):
        r = self.c["ruote"][0]
        self.assertEqual(r["pressione_kpa"], 165.0)
        self.assertEqual(r["temp_sup_c"], [85.0, 87.0, 83.0])
        self.assertEqual(r["temp_carcassa_c"], 75.0)
        self.assertEqual(r["temp_interno_c"], [77.0, 78.0, 79.0])
        self.assertEqual(r["usura_pct"], 10.0)
        self.assertEqual(r["carico_n"], 4200)
        self.assertEqual(r["temp_ottima_c"], 90.0)
        self.assertEqual(len(self.c["ruote"]), 4)

    def test_freni_sospensioni_aero(self):
        r = self.c["ruote"][1]
        self.assertEqual((r["freno_temp_c"], r["freno_pressione"]), (450, 0.6))
        self.assertEqual(r["sosp_escursione_m"], 0.03)
        self.assertEqual(r["altezza_m"], 0.045)
        self.assertEqual(self.c["aero"]["ala_ant_altezza_m"], 0.05)
        self.assertEqual(self.c["aero"]["deportanza_post_n"], 3500)
        self.assertEqual(self.c["sospensioni"]["altezza_post_m"], 0.05)
        self.assertEqual(self.c["sospensioni"]["terza_ant_m"], 0.01)

    def test_carburante_energia_ibrido(self):
        self.assertEqual(self.c["carburante"], 40.0)
        self.assertEqual(self.c["energia_virtuale"], 55.0)
        i = self.c["ibrido"]
        self.assertEqual((i["batteria_pct"], i["stato"], i["coppia_nm"], i["giri"], i["temp_motore_c"]), (62.0, "trazione", 200, 9000, 70.0))
        self.assertEqual(self.c["motore"]["acqua_c"], 90.0)

    def test_danni(self):
        self.assertEqual(self.c["danni"]["ammaccature"][2], 1)
        self.assertEqual(self.c["danni"]["massimo"], 1)
        self.assertEqual((self.c["impatto_et"], self.c["impatto_forza"]), (1180.0, 8000.0))

    def test_regolazioni_da_dentro(self):
        reg = self.c["regolazioni"]
        self.assertEqual(reg["tc"], {"v": 3, "max": 10})
        self.assertEqual(reg["abs"], {"v": 2, "max": 12})
        self.assertEqual(reg["mappa"], {"v": 1, "max": 4})
        self.assertEqual(reg["migrazione"], {"v": 5, "max": 10})
        self.assertEqual(reg["barra_ant"], {"v": 4, "max": 8})
        self.assertAlmostEqual(reg["ripartizione"]["v"], 54.0)

    def test_pedali_sterzo_coppia(self):
        p = self.c["pedali"]
        self.assertEqual((p["gas_grezzo"], p["gas"], p["freno_grezzo"], p["freno"]), (0.9, 0.8, 0.5, 0.4))
        self.assertEqual((p["sterzo_grezzo"], p["sterzo"]), (-0.3, -0.25))
        self.assertEqual(self.c["coppia_volante_nm"], 12.5)
        self.assertEqual(self.c["ffb_gioco"], 0.97)
        self.assertTrue(self.c["ffb_saturo"])
        self.assertEqual(self.c["angolo_volante_gradi"], 540)

    # --- sessione
    def test_sessione_e_meteo(self):
        m = self.c["meteo"]
        self.assertEqual((m["pioggia"], m["temp_aria_c"], m["temp_pista_c"], m["vento_ms"]), (0.1, 22.0, 31.0, 5.0))
        self.assertEqual(m["umidita_pista"], {"min": 0.0, "max": 0.3, "media": 0.1})
        self.assertEqual(self.c["sessione_info"]["fase_nome"], "verde")
        self.assertEqual(self.c["sessione_info"]["giri_massimi"], 20)
        self.assertEqual(self.c["tipo_sessione"], "Gara")
        self.assertEqual(self.c["sessione_info"]["pilota"], "Otto")

    # --- buon senso
    def test_valori_impossibili_diventano_vuoti(self):
        m = lmu.Memoria.from_buffer_copy(finta())
        p = m.telemetry.telemInfo[1]
        p.mFilteredThrottle = 7.0
        p.mSteeringShaftTorque = float("nan")
        p.mBatteryChargeFraction = 3.0
        p.mDentSeverity[0] = 99
        p.mWheels[0].mPressure = -5.0
        p.mWheels[0].mTireCarcassTemperature = 0.0         # gomma non letta (-273 C)
        p.mWheels[1].mWear = float("nan")
        p.mWheels[2].mBrakeTemp = 99999.0
        p.mWheels[3].mOptimalTemp = 9999.0
        m.generic.FFBTorque = 50.0
        m.scoring.scoringInfo.mAmbientTemp = 900.0
        c = lmu.comune(lmu.decodifica(leggi_da(bytes(m)), None))
        self.assertIsNone(c["pedali"]["gas"])
        self.assertIsNone(c["coppia_volante_nm"])
        self.assertIsNone(c["ibrido"]["batteria_pct"])
        self.assertIsNone(c["danni"]["ammaccature"][0])
        self.assertIsNone(c["ruote"][0]["pressione_kpa"])
        self.assertIsNone(c["ruote"][0]["temp_carcassa_c"])
        self.assertIsNone(c["ruote"][1]["usura_pct"])
        self.assertIsNone(c["ruote"][2]["freno_temp_c"])
        self.assertIsNone(c["ruote"][3]["temp_ottima_c"])
        self.assertIsNone(c["ffb_gioco"])
        self.assertIsNone(c["ffb_saturo"])
        self.assertIsNone(c["meteo"]["temp_aria_c"])

    def test_fuori_macchina_ha_solo_la_sessione(self):
        m = lmu.Memoria()
        m.scoring.scoringInfo.mTrackName = b"Monza"
        m.scoring.scoringInfo.mAmbientTemp = 20.0
        d = lmu.decodifica(leggi_da(bytes(m)), None, True)
        self.assertFalse(d["in_pista"])
        self.assertEqual(d["sess_estesa"]["temp_aria_c"], 20.0)
        self.assertNotIn("estesi", d)
        self.assertFalse(lmu.comune(d)["collegato"])

    def test_lettore_tiene_la_classifica_del_secondo_precedente(self):
        # il lettore rilegge tutta la classifica al massimo una volta al secondo, ma la tiene in ogni risposta
        l = lmu.LettoreLMU()
        l._ind, l._dim = 1, 0
        l._leggi = leggi_da(self.buf)
        l.apri = lambda: True
        a = l._stato()
        self.assertEqual(len(a["classifica"]), 3)
        l.ultimo -= 1          # simula 0,1 s dopo
        l._cache = None
        l._t_classifica = __import__("time").time()       # classifica appena letta: non si rilegge
        b = l._stato()
        self.assertEqual(len(b["classifica"]), 3)
        self.assertEqual(b["dubbi"], [])


def campione(giro, i, **k):
    d = {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "lmu_a", "pista": "lmu_p", "giri_completati": giro,
         "velocita": 150, "freno": 0.0, "acceleratore": 0.5, "sterzo": 0.0, "pos_norm": i / 300.0, "stato_codice": 2,
         "ultimo_giro_ms": 90000 - giro * 100, "giro_valido": True, "ruote_fuori_n": 0, "limiti_pista_passi": 0,
         "impatto_et": 0.0, "impatto_forza": 0.0, "ultimi_settori_ms": [30000, 30000, 30000 - giro * 100]}
    d.update(k)
    return d


class TestGiriConMotivo(unittest.TestCase):
    def giri(self, spec):
        """spec: per ogni giro salvato, cosa succede al campione 100 del giro (dict di campi). Il tempo del giro j (da 0) e' 89800 - 100*j."""
        a = Analisi(tempfile.mkdtemp())
        for i in range(300):          # il primo giro (collegamento a meta') non si salva mai: e' il giro di avvio
            a.alimenta(campione(0, i))
        for j, extra in enumerate(spec):
            for i in range(300):
                a.alimenta(campione(j + 1, i, **(extra if i == 100 else {})))
        a.alimenta(campione(len(spec) + 1, 0))
        return a

    def test_giro_pulito_e_veloce(self):
        a = self.giri([{}, {}, {}])
        g = a.giri
        self.assertEqual(len(g), 3)
        self.assertEqual(g[1]["settori"], [30000, 30000, 29700])
        self.assertFalse(g[1]["sporco"])
        self.assertIsNone(g[1]["sporco_motivo"])
        # i giri 1 e 2 sono sempre piu' veloci: sono il migliore della sessione e di sempre
        self.assertTrue(g[2]["veloce_sessione"] and g[2]["veloce_sempre"])
        self.assertTrue(g[1]["veloce_sessione"])

    def test_motivo_annullato_dal_gioco(self):
        a = self.giri([{}, {}, {"giro_valido": False}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "annullato")
        self.assertTrue(a.giri[-1]["sporco"])
        self.assertFalse(a.giri[-1]["veloce_sessione"])

    def test_motivo_limiti_pista_quattro_ruote_fuori(self):
        a = self.giri([{}, {}, {"ruote_fuori_n": 4}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "limiti_pista")
        self.assertTrue(a.giri[-1]["valido"])        # il gioco non l'ha annullato: il conteggio dei giri non cambia
        self.assertEqual(len(a.giri), 3)

    def test_due_ruote_fuori_non_bastano(self):
        a = self.giri([{}, {"ruote_fuori_n": 2}])
        self.assertFalse(a.giri[-1]["sporco"])

    def test_motivo_limiti_pista_del_gioco(self):
        a = self.giri([{}, {"limiti_pista_passi": 1}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "limiti_pista")

    def test_motivo_incidente(self):
        a = self.giri([{}, {"impatto_et": 55.0, "impatto_forza": 9000.0}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "incidente")
        # un urto piccolo non conta
        b = self.giri([{}, {"impatto_et": 55.0, "impatto_forza": 100.0}])
        self.assertFalse(b.giri[-1]["sporco"])

    def test_urto_vecchio_non_conta(self):
        # l'urto era gia' nella memoria prima del giro: non e' di questo giro
        a = Analisi(tempfile.mkdtemp())
        for giro in range(4):
            for i in range(300):
                a.alimenta(campione(giro, i, impatto_et=10.0, impatto_forza=9000.0))
        a.alimenta(campione(4, 0, impatto_et=10.0, impatto_forza=9000.0))
        self.assertTrue(a.giri)
        self.assertTrue(all(not g["sporco"] for g in a.giri))

    def test_giro_piu_lento_non_e_veloce(self):
        a = Analisi(tempfile.mkdtemp())
        for giro, t in enumerate((90000, 91000, 89000, 90500, 90500)):
            for i in range(300):
                a.alimenta(campione(giro, i, ultimo_giro_ms=t))
        a.alimenta(campione(5, 0, ultimo_giro_ms=90500))
        # il tempo di un giro e' quello che il gioco dichiara all'inizio del giro dopo
        v = [(g["tempo_ms"], g["veloce_sessione"]) for g in a.giri]
        self.assertEqual(v, [(89000, True), (90500, False), (90500, False), (90500, False)])

    def test_settori_senza_dati_non_si_inventano(self):
        a = Analisi(tempfile.mkdtemp())
        for giro in range(3):
            for i in range(300):
                a.alimenta(campione(giro, i, ultimi_settori_ms=[30000, None, None]))
        a.alimenta(campione(3, 0, ultimi_settori_ms=[30000, None, None]))
        self.assertTrue(a.giri)
        self.assertNotIn("settori", a.giri[0])

    def test_come_si_contano_i_giri_non_cambia(self):
        # un giro con limiti pista e uno annullato restano nel registro come prima (stessi campi di base)
        a = self.giri([{}, {"ruote_fuori_n": 4}, {"giro_valido": False}])
        self.assertEqual([g["tempo_ms"] for g in a.giri], [89800, 89700, 89600])
        self.assertEqual([g["sporco_motivo"] for g in a.giri], [None, "limiti_pista", "annullato"])

    def test_i_campi_arrivano_alle_sessioni(self):
        from simapex import sessioni_gioco
        a = self.giri([{}, {"ruote_fuori_n": 4}])
        stile = [{k: g[k] for k in ("ts", "auto", "pista", "tempo_ms", "gioco")} for g in a.giri]
        r = sessioni_gioco.arricchisci(stile, a.giri)
        self.assertEqual(r[1]["sporco_motivo"], "limiti_pista")
        self.assertEqual(r[0]["settori"], [30000, 30000, 29800])
        det = sessioni_gioco.dettaglio(r)["dettaglio"][0]["giri"]
        self.assertEqual(det[0]["s"], [30000, 30000, 29800])


if __name__ == "__main__":
    unittest.main()
