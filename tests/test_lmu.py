import unittest
from simapex import lmu


class TestLMU(unittest.TestCase):
    def test_senza_mappa_non_inventa_dati(self):
        l = lmu.LettoreLMU()
        s = l.stato()
        self.assertFalse(s["collegato"])
        self.assertEqual(s["gioco"], "Le Mans Ultimate")

    def test_messaggio_semplice(self):
        l = lmu.LettoreLMU()
        l.errore = "x"
        self.assertIn("Enable Plugins", l.problema())


if __name__ == "__main__":
    unittest.main()
