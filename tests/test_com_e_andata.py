# -*- coding: utf-8 -*-
"""0.79: scheda «Com'è andata» a fine sessione, temperature gomme impossibili scartate, ora vera nella scheda dell'ingegnere."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simapex import carriera, lmu, radio_ai  # noqa: E402


def _voce(**k):
    v = {"ts": 1000, "quando": "10/12 19:40", "tappa": "prove", "pista": "Imola", "auto": "Ferrari 296", "setup": "SMX-Imola-03",
         "modifica": "", "verdetto": "", "weekend": False}
    v.update(k)
    return v


class TestComEAndata(unittest.TestCase):
    def test_record_e_progressi(self):
        giri = [{"tempo_ms": t, "valido": True} for t in (112000, 111800, 111000, 110700)]
        m = carriera.misura(giri)
        x = carriera.com_e_andata(_voce(), giri, m, 111500, ["Frena sempre nello stesso punto"], "SMX-Imola-02", True, True,
                                  "Tempi regolari.", ["Giri puliti"], ["Frena prima alla 1"], "Prossima volta: gara a Imola.",
                                  {"titolo": "Gas dolce", "fare": "5 giri."}, "Il tuo punto debole: frenata.")
        self.assertTrue(x["record"])
        testo = " ".join(x["progressi"])
        self.assertIn("Nuovo record personale", testo)
        self.assertIn("Esercizio superato", testo)
        self.assertIn("Setup cambiato", testo)
        self.assertTrue(x["concluso"].startswith("Obiettivo raggiunto"))
        self.assertEqual(len(x["ingegnere"]), 2)
        self.assertEqual(len(x["prossima"]), 3)

    def test_sessione_breve_senza_record(self):
        giri = [{"tempo_ms": 115000, "valido": True}]
        x = carriera.com_e_andata(_voce(), giri, carriera.misura(giri), 111000, [], None, False, False, "", [], [], "", {}, "")
        self.assertFalse(x["record"])
        self.assertIn("ti mancano 4,0 secondi", " ".join(x["progressi"]))
        self.assertIn("Sessione breve", x["concluso"])
        # niente termini tecnici nelle righe principali
        self.assertFalse(re.search(r"delta|stint|ms\b", " ".join(x["progressi"]) + x["concluso"]))


class TestLetture(unittest.TestCase):
    def test_gomme_impossibili(self):
        self.assertIsNone(lmu._temp_gomma([0, 0, 0]))              # gomma non letta: -273
        self.assertIsNone(lmu._temp_gomma([470, 470, 470]))        # 197 gradi: lettura sballata
        self.assertEqual(lmu._temp_gomma([353.15, 353.15, 353.15]), 80.0)

    def test_ora_di_casa_e_regole(self):
        testo, _ = radio_ai.contesto({"gioco": "LMU"})
        self.assertRegex(testo, r"ORA DI CASA: \d\d:\d\d")
        self.assertIn("Non lo so", radio_ai.SISTEMA)
        self.assertIn("dal volante", radio_ai.SISTEMA)


if __name__ == "__main__":
    unittest.main()
