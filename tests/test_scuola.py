import tempfile
import unittest

from simapex import carriera as c, scuola


def giro(i, **k):
    g = {"ts": 2000 + i * 120, "tempo_ms": 120000 + i * 10, "auto": "lmu_ferrari_296_lmgt3_evo", "pista": "lmu_monza", "sess": 0,
         "gioco": c.LMU, "classe": "LMGT3", "lung": 5000, "valido": True,
         "frenate": [{"pos": p, "vin": 250, "vmin": 90, "gas": p + 0.05, "pattina": False, "blocco": None} for p in (0.1, 0.4, 0.7)]}
    g.update(k)
    return g


class TestScuola(unittest.TestCase):
    def test_esercizi_in_ordine_con_giri_nuovi(self):
        with tempfile.TemporaryDirectory() as d:
            s = c.stato(d, c.LMU, [], adesso=1000)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["totale"]), (1, 4))
            giri = [giro(i, valido=i != 2) for i in range(7)]       # fuori pista al terzo giro
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["ora"]["fatti"]), (1, 4))
            giri.append(giro(7))
            self.assertIn("superato", c.radio(d, giri))
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["superati"]), (2, 1))

    def test_frenata_e_blocchi(self):
        uguali = [giro(i) for i in range(4)]
        self.assertEqual(scuola.conta(scuola._es("frenata", 4, 25), uguali)[-1], 4)
        lontano = giro(4, frenate=[dict(f, pos=f["pos"] + 0.02) for f in uguali[0]["frenate"]])      # 100 m dopo
        self.assertLess(scuola.conta(scuola._es("frenata", 4, 25), uguali + [lontano])[-1], 4)
        blocco = giro(4, frenate=[dict(uguali[0]["frenate"][0], blocco=1)])
        self.assertEqual(scuola.conta(scuola._es("blocchi", 4), uguali + [blocco])[-1], 0)

    def test_debrief_dice_bene_male_e_prossimo(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            giri = [giro(i, valido=i < 3) for i in range(6)]
            s = c.azione(d, c.LMU, giri, "chiudi", adesso=giri[-1]["ts"] + 10)
            b = s["debrief"]
            self.assertTrue(b["bene"] and b["migliora"] and b["esercizio"])
            self.assertIn("Limiti pista", " ".join(b["migliora"]))
            self.assertFalse(b["visto"])
            self.assertTrue(c.azione(d, c.LMU, giri, "visto", adesso=giri[-1]["ts"] + 20)["debrief"]["visto"])

    def test_sessione_numerica_del_gioco(self):
        self.assertEqual([c.tipo_da(x) for x in (0, 1, 2, 3)], ["prove", "qualifica", "gara", None])

    def test_ogni_livello_ha_da_3_a_5_esercizi(self):
        for gioco, livelli in c.SCALE.items():
            self.assertEqual(len(scuola.ESERCIZI[gioco]), len(livelli))
            for v in scuola.ESERCIZI[gioco]:
                self.assertTrue(3 <= len(v) + 1 <= 5)
