# -*- coding: utf-8 -*-
"""q31 ripresa 1: profilo pilota arricchito (giri puliti, piste e auto usate, record per pista, nome dalle impostazioni)."""
import tempfile
import unittest

from simapex import profilo
from tests.test_profilo import giro, T0


class TestProfiloQ31(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_nome_dalle_impostazioni_non_dal_codice(self):
        self.assertEqual(profilo.aggiorna(self.c, [], [])["nome"], "Pilota")
        self.assertEqual(profilo.aggiorna(self.c, [], [], nome="  Marco  ")["nome"], "Marco")
        self.assertEqual(len(profilo.aggiorna(self.c, [], [], nome="x" * 80)["nome"]), 30)

    def test_giri_puliti_percentuale(self):
        coach = [giro(i, ms=95000 + i * 10) for i in range(8)] + [giro(8, blocco=1), giro(9, valido=False)]
        p = profilo.aggiorna(self.c, coach, [])
        self.assertEqual(p["puliti"]["tot"], 10)
        self.assertEqual(p["puliti"]["si"], 8)
        self.assertEqual(p["puliti"]["pct"], 80)

    def test_pochi_giri_niente_percentuale(self):
        p = profilo.aggiorna(self.c, [giro(i) for i in range(3)], [])
        self.assertIsNone(p["puliti"])

    def test_piste_auto_e_record(self):
        coach = [giro(i, ms=96000 - i * 100) for i in range(5)]
        coach += [giro(10 + i, gioco="ACC", auto="ferrari_296_gt3", pista="spa", ms=140000 - i * 50, ts=T0 + 5000 + i * 200)
                  for i in range(3)]
        p = profilo.aggiorna(self.c, coach, [])
        self.assertEqual(p["piste"][0]["giri"], 5)
        self.assertEqual(len(p["piste"]), 2)
        self.assertEqual(len(p["auto"]), 2)
        rec = {r["breve"]: r for r in p["record"]}
        self.assertEqual(len(p["record"]), 2)
        self.assertEqual(rec["LMU"]["ms"], 96000 - 400)
        self.assertTrue(rec["LMU"]["data"])
        # il record non si sposta contando di nuovo
        p2 = profilo.aggiorna(self.c, coach, [])
        self.assertEqual(p2["record"], p["record"])
        self.assertEqual(p2["totali"]["giri"], 8)

    def test_giro_annullato_non_e_record(self):
        coach = [giro(i, ms=96000) for i in range(5)] + [giro(6, ms=90000, valido=False)]
        p = profilo.aggiorna(self.c, coach, [])
        self.assertEqual(p["record"][0]["ms"], 96000)

    def test_vecchio_file_senza_campi_nuovi(self):
        d = profilo._vuoto()
        for k in ("rec_info", "puliti"):
            d.pop(k)
        d["record"]["Le Mans Ultimate|lmu_x|lmu_monza"] = 95000
        profilo._scrivi(self.c, d)
        d2 = profilo.leggi(self.c)
        self.assertIn("puliti", d2)
        p = profilo.aggiorna(self.c, [], [])
        self.assertEqual(p["record"][0]["ms"], 95000)
        self.assertEqual(p["record"][0]["data"], "")


if __name__ == "__main__":
    unittest.main()
