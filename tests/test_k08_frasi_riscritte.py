# -*- coding: utf-8 -*-
"""k08: frasi riscritte (stesso senso di quelle dette in gara a Sebring il 27/12) e risposte giuste della radio 1.5.1."""
import unittest
from simapex import radio_ai, risposte_radio as R

LMU = {"collegato": True, "gioco": "Le Mans Ultimate", "carburante": 17.86, "consumo_giro": 3.6, "giri_completati": 4,
       "tempo_rimasto_s": 547, "miglior_giro_ms": 128600, "ultimo_giro_ms": 133106}


class FrasiRiscritte(unittest.TestCase):
    def test_domande_di_gara_vanno_alle_risposte_fisse(self):
        self.assertEqual(R.capisci("La benzina arriva fino alla fine?"), "basta_benzina")
        self.assertEqual(R.capisci("Quanti giri restano?"), "rimasti")
        self.assertEqual(R.capisci("Mi ricevi?"), "mi_senti")

    def test_un_giro_mai_1_giri(self):
        r = R.rispondi("basta_benzina", LMU)
        self.assertIn("un giro", r)
        self.assertNotIn("1 giri", r)
        self.assertNotIn(" 0 giri", R.rispondi("basta_benzina", dict(LMU, carburante=21.5)))

    def test_giri_rimasti_in_gara_a_tempo(self):
        self.assertEqual(R.rispondi("rimasti", dict(LMU, giri_completati=6, tempo_rimasto_s=385, ultimo_giro_ms=133106)),
                         "Mancano 6 minuti e circa 4 giri.")

    def test_domande_su_freno_e_pedali_vanno_all_ingegnere(self):
        for f in ("Come sto usando il pedale in frenata?", "Avvisami se in frenata non spingo a fondo"):
            self.assertIsNone(R.capisci(f))

    def test_ingegnere_non_promette_quello_che_non_sa(self):
        self.assertIn("Non prometti", radio_ai.SISTEMA)
        self.assertLess(len(radio_ai.SISTEMA), 2000)


if __name__ == "__main__":
    unittest.main()
