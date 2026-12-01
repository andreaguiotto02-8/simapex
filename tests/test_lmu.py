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
        w.mTemperature[:] = [358.15, 358.15, 358.15]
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
        self.assertAlmostEqual(d["gomme"][0]["temp"], 85.0, places=1)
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
