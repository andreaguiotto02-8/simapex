import ctypes
import sys
import unittest
from simapex import lmu


def memoria_finta():
    m = lmu.Memoria()
    m.generic.gameVersion = 1300
    s = m.scoring.scoringInfo
    s.mTrackName = b"Circuit de la Sarthe"
    s.mSession = 10
    s.mNumVehicles = 3
    s.mAmbientTemp = 21.5
    t = m.telemetry
    t.activeVehicles, t.playerVehicleIdx, t.playerHasVehicle = 3, 1, True
    p = t.telemInfo[1]
    p.mID = 7
    p.mVehicleName = b"Ferrari 499P #50"
    p.mVehicleModel = b"Ferrari 499P"
    p.mTrackName = b"Circuit de la Sarthe"
    p.mLocalVel.z = -50.0          # 180 km/h
    p.mGear, p.mEngineRPM, p.mEngineMaxRPM = 5, 8123.0, 9000.0
    p.mFuel, p.mFuelCapacity, p.mLapNumber = 42.5, 90.0, 4
    p.mRearBrakeBias = 0.46
    for w in p.mWheels:
        w.mPressure = 165.0
        w.mTemperature[:] = [358.15, 358.15, 358.15]      # superficie 85 C
        w.mTireCarcassTemperature = 348.15                # carcassa 75 C (quella che si vede nel gioco)
        w.mWear = 0.95
    for i, (idd, pos) in enumerate([(3, 1), (7, 2), (9, 3)]):
        a = m.scoring.vehScoringInfo[i]
        a.mID, a.mPlace = idd, pos
        a.mLastLapTime, a.mBestLapTime = 210.5, 209.25
    m.scoring.vehScoringInfo[1].mIsPlayer = True
    m.scoring.vehScoringInfo[1].mTotalLaps = 3
    return bytes(m)


class TestLMU(unittest.TestCase):
    def test_disposizione_ufficiale(self):
        # grandezze note del file del gioco (pack 4): se cambiano, qualcosa e' stato trascritto male
        self.assertEqual(ctypes.sizeof(lmu.Vect3), 24)
        self.assertEqual(lmu.GRANDEZZA, ctypes.sizeof(lmu.Memoria))
        self.assertTrue(300_000 < lmu.GRANDEZZA < 2_000_000)
        self.assertEqual(lmu.Memoria.generic.offset, 0)

    def test_decodifica(self):
        buf = memoria_finta()
        d = lmu.decodifica(lambda pos, n: buf[pos:pos + n])
        self.assertTrue(d["collegato"] and d["in_pista"])
        self.assertEqual(d["auto"], "Ferrari 499P")
        self.assertEqual(d["pista"], "Circuit de la Sarthe")
        self.assertEqual(d["sessione"], "Gara")
        self.assertAlmostEqual(d["velocita"], 180.0, places=1)
        self.assertEqual(d["marcia"], 5)
        self.assertEqual(d["benzina"], 42.5)
        self.assertEqual(d["posizione"], 2)
        self.assertEqual(d["giri_fatti"], 3)
        self.assertEqual(d["ultimo_giro"], 210.5)
        self.assertAlmostEqual(d["ripartizione_freno"], 54.0)
        self.assertAlmostEqual(d["gomme"][0]["temp"], 75.0, places=1)       # carcassa
        self.assertAlmostEqual(d["gomme"][0]["temp_sup"], 85.0, places=1)   # superficie, campo a parte
        self.assertEqual(lmu.controlla(d), [])

    def test_fuori_macchina(self):
        m = lmu.Memoria()
        m.scoring.scoringInfo.mTrackName = b"Monza"
        buf = bytes(m)
        d = lmu.decodifica(lambda pos, n: buf[pos:pos + n])
        self.assertFalse(d["in_pista"])
        self.assertEqual(d["pista"], "Monza")

    def test_controlla_numeri_strani(self):
        d = {"in_pista": True, "velocita": 9999, "marcia": 3, "giri_motore": 5000, "benzina": 10, "auto": "x", "pista": "y"}
        self.assertIn("velocita", lmu.controlla(d))

    def test_messaggio_semplice(self):
        l = lmu.LettoreLMU()
        l.errore = "x"
        self.assertIn("Enable Plugins", l.problema())
        l.errore = "versione_diversa"
        self.assertIn("aggiornato", l.problema())

    def test_formato_comune(self):
        # i dati LMU arrivano a Guida/Sessioni nello stesso formato di ACC, con auto e pista separate da ACC
        m = lmu.Memoria.from_buffer_copy(memoria_finta())
        m.scoring.scoringInfo.mLapDist = 13626.0
        m.scoring.scoringInfo.mInRealtime = True
        m.scoring.vehScoringInfo[1].mLapDist = 6813.0
        p = m.telemetry.telemInfo[1]
        p.mElapsedTime, p.mLapStartET = 100.0, 40.0
        p.mPos.x, p.mPos.z = 120.0, -45.0
        buf = bytes(m)
        d = lmu.decodifica(lambda pos, n: buf[pos:pos + n])
        c = lmu.comune(d)
        self.assertTrue(c["collegato"])
        self.assertEqual(c["gioco"], "Le Mans Ultimate")
        self.assertEqual(c["auto"], "lmu_ferrari_499p")
        self.assertEqual(c["pista"], "lmu_circuit_de_la_sarthe")
        self.assertEqual(c["sessione"], 2)               # gara
        self.assertEqual(c["stato_codice"], 2)
        self.assertEqual(c["marcia"], "5")
        self.assertAlmostEqual(c["pressioni"][0], 23.9, places=1)   # 165 kPa
        self.assertEqual(c["ultimo_giro_ms"], 210500)
        self.assertEqual(c["ultimo_giro"], "3:30.500")
        self.assertEqual(c["giri_completati"], 3)
        self.assertAlmostEqual(c["pos_norm"], 0.5)
        self.assertEqual(c["giro_corrente_ms"], 60000)
        self.assertEqual(c["coordinate"][0], 120.0)
        self.assertEqual(c["carburante"], 42.5)
        # la seconda lettura usa la riga gia' trovata
        d2 = lmu.decodifica(lambda pos, n: buf[pos:pos + n], d["_riga"])
        self.assertEqual(d2["posizione"], 2)

    def test_tipi_sessione(self):
        self.assertEqual([lmu.tipo_comune(n) for n in (0, 1, 5, 9, 10, 13)], [0, 0, 1, 0, 2, 2])

    def test_fuori_macchina_non_collegato(self):
        self.assertFalse(lmu.comune({"in_pista": False})["collegato"])

    def test_lettore_multi_usa_lmu_solo_se_gli_altri_sono_spenti(self):
        from simapex import f1

        class Spento:
            def stato(self):
                return {"collegato": False}
        dati = {"collegato": True, "gioco": "Le Mans Ultimate"}
        self.assertEqual(f1.LettoreMulti(Spento(), Spento(), lmu=lambda: dati).stato()["gioco"], "Le Mans Ultimate")
        self.assertFalse(f1.LettoreMulti(Spento(), Spento(), lmu=lambda: {"collegato": False}).stato()["collegato"])

        def rotto():
            raise RuntimeError("x")
        self.assertFalse(f1.LettoreMulti(Spento(), Spento(), lmu=rotto).stato()["collegato"])

    @unittest.skipUnless(sys.platform.startswith("win"), "solo Windows")
    def test_gioco_chiuso_non_crea_la_memoria(self):
        # senza gioco la memoria non deve esistere e Simapex non deve crearla
        l = lmu.LettoreLMU()
        self.assertFalse(l.apri())
        self.assertFalse(l.apri())
        s = l.stato()
        self.assertFalse(s["collegato"])
        self.assertIn("Enable Plugins", s["problema"])


if __name__ == "__main__":
    unittest.main()
