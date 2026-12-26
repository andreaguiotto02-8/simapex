# -*- coding: utf-8 -*-
"""i01: il programma non si chiude mai mentre si gioca (LMU compreso) e aspetta gli invii in corso."""
import os
import threading
import time
import unittest
from unittest import mock

from simapex import server, invio

RADICE = os.path.join(os.path.dirname(__file__), "..")


class Guardiano(unittest.TestCase):
    def setUp(self):
        self.t0 = time.time()
        server._ultima_richiesta[0] = self.t0

    def passo(self, secondi, aperto="", lmu=False, collegato=False):
        with mock.patch.object(server, "gioco_aperto", lambda: aperto), \
             mock.patch.object(server, "lmu_aperto", lambda: lmu), \
             mock.patch.object(server._lettore, "stato", lambda: {"collegato": collegato}):
            return server._guardiano_passo(self.t0 + secondi)

    def test_lmu_aperto_nessuna_richiesta_120s_non_si_chiude(self):
        for s in range(46, 125, 2):
            self.assertFalse(self.passo(s, lmu=True))

    def test_gioco_collegato_non_si_chiude(self):
        self.assertFalse(self.passo(300, collegato=True))

    def test_f1_o_acc_aperto_non_si_chiude(self):
        self.assertFalse(self.passo(120, aperto="ACC"))

    def test_gioco_chiuso_si_chiude_come_prima(self):
        self.assertFalse(self.passo(30))
        self.assertTrue(self.passo(120))

    def test_aspetta_gli_invii_in_corso(self):
        fine = threading.Event()

        @invio._conta
        def lento():
            fine.wait(5)
        th = threading.Thread(target=lento)
        th.start()
        time.sleep(0.2)
        self.assertEqual(invio.invii_in_corso(), 1)
        self.assertFalse(invio.aspetta_invii(0.5))
        fine.set()
        th.join()
        self.assertTrue(invio.aspetta_invii(5))

    def test_battito_leggero_della_pagina(self):
        js = open(os.path.join(RADICE, "simapex", "web", "app.js"), encoding="utf-8").read()
        self.assertIn("fetch('/api/vivo')", js)
        self.assertIn("20000", js[js.index("/api/vivo"):js.index("/api/vivo") + 80])
        srv = open(os.path.join(RADICE, "simapex", "server.py"), encoding="utf-8").read()
        self.assertIn('"/api/vivo"', srv)


if __name__ == "__main__":
    unittest.main()
