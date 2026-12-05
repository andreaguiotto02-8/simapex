import tempfile
import unittest

from simapex import carriera as c


def giro(ts, t=120000, classe="LMGT3", pista="lmu_autodromo_nazionale_monza", auto="lmu_ferrari_296_lmgt3_evo", **k):
    g = {"ts": ts, "tempo_ms": t, "auto": auto, "pista": pista, "sess": 0, "gioco": c.LMU, "classe": classe, "lung": 5793,
         "valido": True, "carburante": 90 - (ts % 100000) / 120.0 * 3, "serbatoio": 100, "frenate": []}
    g.update(k)
    return g


def serie(da, n, **k):
    return [giro(da + i * 120, **k) for i in range(n)]


class TestCarriera(unittest.TestCase):
    def test_weekend_completo_e_promozione(self):
        with tempfile.TemporaryDirectory() as d:
            ora, giri = 1000, []
            s = c.stato(d, c.LMU, giri, adesso=ora)
            self.assertEqual((s["briefing"]["tappa"], s["briefing"]["livello_n"], s["briefing"]["pista"]), ("prove", 1, "Monza"))
            self.assertEqual(s["domanda"]["id"], "auto")
            for n in range(9):            # 3 gare in calendario x 3 tappe
                b = s["briefing"]
                giri = giri + serie(ora + 10, b["giri"], pista="lmu_" + c.CHIAVI_PISTA[b["pista"]][0])
                ora = giri[-1]["ts"] + 60
                self.assertEqual(c.stato(d, c.LMU, giri, adesso=ora)["fatti"], b["giri"])
                s = c.azione(d, c.LMU, giri, "chiudi", adesso=ora)
                self.assertEqual(len(s["debrief"]["punti"]), 3)
                self.assertEqual(s["fatti"], 0)
            self.assertEqual(s["briefing"]["livello_n"], 2)
            self.assertIn("PROMOSSO", s["debrief"]["prossimo"])
            self.assertEqual(s["punti"], 3 * (5 + 10 + 25))

    def test_pochi_giri_la_tappa_resta(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            s = c.azione(d, c.LMU, serie(1100, 2), "chiudi", adesso=1500)
            self.assertEqual((s["briefing"]["tappa"], s["punti"]), ("prove", 0))
            self.assertIn("ne servono", s["debrief"]["punti"][0])

    def test_debrief_da_solo_e_auto_di_altra_classe(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            hyper = serie(1100, 5, classe="Hyper", auto="lmu_ferrari_499p")
            s = c.stato(d, c.LMU, hyper, adesso=1800)
            self.assertEqual((s["fatti"], s["fuori"]), (0, 5))
            s = c.stato(d, c.LMU, hyper + serie(2000, 14), adesso=2000 + 14 * 120 + 3600)
            self.assertEqual(s["briefing"]["tappa"], "qualifica")
            self.assertIsNotNone(s["debrief"])

    def test_cambio_sessione_nel_gioco(self):
        with tempfile.TemporaryDirectory() as d:
            n = c.stato(d, c.LMU, [], adesso=1000)["briefing"]["giri"]
            giri = serie(1100, n) + serie(1100 + n * 120, 2, sess=1)
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["briefing"]["tappa"], s["fatti"]), ("qualifica", 2))

    def test_risposte_salto_e_modifica(self):
        with tempfile.TemporaryDirectory() as d:
            s = c.azione(d, c.LMU, [], "risposta", {"id": "livello", "scelte": ["Guido già le hypercar"]}, adesso=1000)
            self.assertEqual(s["briefing"]["classe"], "Hyper")
            c.azione(d, c.LMU, [], "salta", "prove", adesso=1001)
            s = c.azione(d, c.LMU, [], "salta", "prove", adesso=1002)       # doppio tocco: non salta due tappe
            self.assertEqual(s["briefing"]["tappa"], "qualifica")
            s = c.azione(d, c.LMU, [], "modifica", "Barra davanti -1", adesso=1003)
            self.assertEqual(s["briefing"]["da_provare"], "Barra davanti -1")
            s = c.azione(d, c.LMU, [], "risposta", {"id": "piste", "scelte": ["Spa"]}, adesso=1004)
            self.assertEqual(s["briefing"]["pista"], "Spa")

    def test_acc_f1_e_radio(self):
        with tempfile.TemporaryDirectory() as d:
            for g in (c.ACC, c.F1):
                self.assertEqual(c.stato(d, g, [], adesso=1000)["briefing"]["gioco"], g)
            s = c.stato(d, c.LMU, [], adesso=1000)
            n = s["briefing"]["giri"]
            self.assertIn("Programma finito", c.radio(d, serie(1100, n)))
            self.assertIsNone(c.radio(d, serie(1100, 1)))

    def test_piste(self):
        self.assertTrue(c.pista_e("Spa", {"pista": "lmu_circuit_de_spa_francorchamps"}))
        self.assertTrue(c.pista_e("Spa", {"pista": "Spa"}))
        self.assertFalse(c.pista_e("Spa", {"pista": "lmu_circuito_de_españa"}))
        self.assertTrue(c.pista_e("Interlagos", {"pista": "lmu_autódromo_josé_carlos_pace"}))


if __name__ == "__main__":
    unittest.main()
