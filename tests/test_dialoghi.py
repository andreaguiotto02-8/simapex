# -*- coding: utf-8 -*-
import json
import unittest

from simapex import dialoghi


def riga(i, sec, capito, tipo="risposta", **x):
    return dict(id=i, ora="2026-12-05 15:00:%02d" % sec, capito=capito, tipo=tipo, **x)


class TestDialoghi(unittest.TestCase):
    def test_solo_conteggi_e_temi(self):
        righe = [riga(1, 0, "che pressioni ho", ms_voce=1800), riga(2, 10, "che pressioni ho adesso", ms_voce=2200),
                 riga(3, 20, "zzz parola segreta", "non_capito"), riga(4, 30, "", "errore", errore="rete")]
        c = dialoghi.analizza(righe + righe[:1])      # la stessa frase in due invii conta una volta
        self.assertEqual((c["frasi"], c["capite"], c["non_capite"], c["errori"], c["dette_di_nuovo"]), (4, 2, 1, {"rete": 1}, 1))
        self.assertEqual(c["temi"], {"pressioni gomme": 2, "altro": 1})
        self.assertEqual(c["temi_non_riusciti"], {"pressioni gomme": 1, "altro": 1})
        self.assertNotIn("segreta", json.dumps(c))
        self.assertNotIn("che pressioni", json.dumps(c))

    def test_registro_vuoto(self):
        self.assertEqual(dialoghi.analizza([])["frasi"], 0)


if __name__ == "__main__":
    unittest.main()
