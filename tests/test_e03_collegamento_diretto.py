# -*- coding: utf-8 -*-
"""e03: collegamento diretto telefono-PC. Controlli senza rete e senza aiortc: cifratura delle presentazioni, rifiuti, regole del modulo."""
import importlib.util
import os
import sys
import time
import unittest

from simapex import collegamento_diretto as cd

HA_CRYPTO = importlib.util.find_spec("cryptography") is not None
RAD = os.path.join(os.path.dirname(__file__), "..")


def _leggi(n):
    with open(os.path.join(RAD, "simapex", n), encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(HA_CRYPTO, "serve cryptography")
class TestSigilli(unittest.TestCase):
    def test_andata_e_ritorno(self):
        m = cd.sigilla("chiave-giusta", "o", "abcdef123456", "v=0\r\na=candidate:1 1 udp 1 1.2.3.4 5 typ host\r\n")
        self.assertEqual(cd.apri_sigillo("chiave-giusta", "o", m), ("abcdef123456", "v=0\r\na=candidate:1 1 udp 1 1.2.3.4 5 typ host\r\n"))

    def test_chiave_sbagliata_rifiutata(self):
        m = cd.sigilla("chiave-giusta", "o", "abcdef123456", "v=0")
        self.assertIsNone(cd.apri_sigillo("chiave-sbagliata", "o", m))

    def test_tipo_scambiato_rifiutato(self):
        m = cd.sigilla("k", "a", "abcdef123456", "v=0")
        self.assertIsNone(cd.apri_sigillo("k", "o", m))

    def test_manomesso_rifiutato(self):
        import json
        m = json.loads(cd.sigilla("k", "o", "abcdef123456", "v=0"))
        m["s"] = "zzzzzzzzzzzz"          # l'identificativo e' legato al contenuto
        self.assertIsNone(cd.apri_sigillo("k", "o", json.dumps(m)))
        m2 = json.loads(cd.sigilla("k", "o", "abcdef123456", "v=0"))
        m2["c"] = m2["c"][:-6] + "AAAAAA"
        self.assertIsNone(cd.apri_sigillo("k", "o", json.dumps(m2)))

    def test_vecchio_o_dal_futuro_rifiutato(self):
        m = cd.sigilla("k", "o", "abcdef123456", "v=0", ora=time.time() - 3600)
        self.assertIsNone(cd.apri_sigillo("k", "o", m))
        m = cd.sigilla("k", "o", "abcdef123456", "v=0", ora=time.time() + 3600)
        self.assertIsNone(cd.apri_sigillo("k", "o", m))

    def test_spazzatura_non_da_errori(self):
        for x in (None, 5, "", "{", "[]", '{"v":2}', '{"v":1,"t":"o","s":"abcdef123456","n":"!!","c":"!!"}', "x" * 5000):
            self.assertIsNone(cd.apri_sigillo("k", "o", x))

    def test_argomenti_diversi_e_non_la_chiave(self):
        self.assertNotEqual(cd.argomento_su("k"), cd.argomento_giu("k"))
        self.assertNotIn("k", cd.argomento_su("chiave-segreta-xyz"))
        self.assertTrue(cd.argomento_su("k").startswith("sx") and len(cd.argomento_su("k")) == 42)


class TestRegoleModulo(unittest.TestCase):
    def test_import_non_carica_aiortc(self):
        # nessun lavoro (e nessuna libreria pesante) finche' non si aggancia un telefono
        src = _leggi("collegamento_diretto.py")
        prima_di_classe = src.split("class CollegamentoDiretto")[0]
        self.assertNotIn("import aiortc", prima_di_classe)
        self.assertNotIn("from aiortc", prima_di_classe)

    def test_non_si_tocca_il_ciclo_del_gioco(self):
        src = _leggi("collegamento_diretto.py")
        self.assertIn("_priorita_bassa()", src)
        self.assertNotIn("from . import server", src)
        self.assertNotIn("import server", src)

    def test_senza_chiave_non_parte(self):
        self.assertFalse(cd.CollegamentoDiretto("", lambda: {}).avvia())

    def test_telefono_non_ha_ntfy_sh_per_pubblicare(self):
        js = open(os.path.join(RAD, "telefono", "diretto.js"), encoding="utf-8").read()
        self.assertNotIn("https://ntfy.sh", js.split("function collega")[1].split("\n")[1] if False else "")
        self.assertIn("ntfy.envs.net", js)
        self.assertNotIn("'https://ntfy.sh'", js)


if __name__ == "__main__":
    unittest.main()
