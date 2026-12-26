# -*- coding: utf-8 -*-
"""0.86.0: modalità silenziosa — il tasto radio non fa niente, lo stato lo dice e la scelta resta salvata."""
import json
import os
import tempfile
import unittest
from unittest import mock

from simapex import server


class TestSilenzioso(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = mock.patch.object(server, "cartella_dati", lambda: t.name)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lambda: server._silenzio.__setitem__(0, None))
        server._silenzio[0] = None

    def test_spento_di_serie_e_salvato(self):
        self.assertFalse(server.silenzioso())
        imp = server.carica_impostazioni()
        imp["silenzioso"] = True
        server.salva_impostazioni(imp)
        server._silenzio[0] = None
        self.assertTrue(server.silenzioso())

    def test_tasto_radio_ascolta_solo_per_gli_appunti(self):
        """g01 (1.2.0): col Silenzioso il tasto radio parte (per dettare appunti); muti restano suoni, risposte e avvisi (vedi test_g01_appunti)."""
        server._silenzio[0] = True
        with mock.patch.object(server._radio, "premuto") as p, mock.patch.object(server, "radio_scalda"):
            server._ptt.alla_pressione()
            p.assert_called_once()
        self.assertTrue(server._radio.muto())

    def test_file_della_pagina(self):
        cart = os.path.join(os.path.dirname(server.__file__), "web")
        self.assertTrue(os.path.exists(os.path.join(cart, "silenzioso.js")))
        with open(os.path.join(cart, "index.html"), encoding="utf-8") as f:
            self.assertIn('src="/silenzioso.js?v=__VERSIONE__"', f.read())


if __name__ == "__main__":
    unittest.main()
