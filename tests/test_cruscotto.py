# -*- coding: utf-8 -*-
"""0.90.0 (q21): cruscotto di guida personalizzabile: salvataggio controllato, un cruscotto per gioco, file della pagina."""
import json
import os
import re
import tempfile
import unittest

from simapex import cruscotto, server

WEB = os.path.join(os.path.dirname(server.__file__), "web")


def versione(**k):
    d = {"riquadri": [{"id": "tempi", "x": 1, "y": 1, "w": 4, "h": 3}, {"id": "mappa", "x": 5, "y": 1, "w": 4, "h": 6}], "scala": 1.2, "tema": "alto", "blocco": True}
    d.update(k)
    return d


class TestCruscotto(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.c = t.name

    def test_vuoto_di_partenza(self):
        self.assertEqual(cruscotto.carica(self.c)["giochi"], {})

    def test_salva_e_rilegge_un_cruscotto_per_gioco(self):
        self.assertIsNotNone(cruscotto.applica(self.c, {"gioco": "ACC", "versione": "Gara", "dati": versione(), "attiva": True}))
        self.assertIsNotNone(cruscotto.applica(self.c, {"gioco": "F1 25", "versione": "Prove", "dati": versione(tema="giallo")}))
        d = cruscotto.carica(self.c)
        self.assertEqual(d["giochi"]["ACC"]["attiva"], "Gara")
        self.assertEqual(d["giochi"]["ACC"]["versioni"]["Gara"]["tema"], "alto")
        self.assertEqual(d["giochi"]["F1 25"]["versioni"]["Prove"]["tema"], "giallo")
        self.assertNotIn("Le Mans Ultimate", d["giochi"])

    def test_scelta_di_una_versione_anche_mai_modificata(self):
        cruscotto.applica(self.c, {"gioco": "ACC", "versione": "Gara", "dati": versione(), "attiva": True})
        cruscotto.applica(self.c, {"gioco": "ACC", "attiva": "Qualifica"})
        self.assertEqual(cruscotto.carica(self.c)["giochi"]["ACC"]["attiva"], "Qualifica")

    def test_togli_torna_alla_preimpostata(self):
        cruscotto.applica(self.c, {"gioco": "ACC", "versione": "Gara", "dati": versione(), "attiva": True})
        cruscotto.applica(self.c, {"gioco": "ACC", "togli": "Gara"})
        self.assertNotIn("Gara", cruscotto.carica(self.c)["giochi"]["ACC"]["versioni"])

    def test_numeri_nei_limiti_e_riquadri_sconosciuti_scartati(self):
        v = versione(scala=99, tema="rosa", riquadri=[{"id": "tempi", "x": 99, "y": -4, "w": 50, "h": 0}, {"id": "hacker", "x": 1, "y": 1, "w": 1, "h": 1},
                                                    {"id": "tempi", "x": 1, "y": 1, "w": 1, "h": 1}, {"id": "mappa", "x": "a", "y": 1, "w": 1, "h": 1}])
        p = cruscotto.pulisci_versione(v)
        self.assertEqual(p["scala"], 1.6)
        self.assertEqual(p["tema"], "std")
        self.assertEqual(p["riquadri"], [{"id": "tempi", "x": 1, "y": 1, "w": 12, "h": 1}])

    def test_richieste_non_valide(self):
        self.assertIsNone(cruscotto.applica(self.c, {"gioco": "Pong", "versione": "A", "dati": versione()}))
        self.assertIsNone(cruscotto.applica(self.c, {"gioco": "ACC", "versione": "", "dati": versione()}))
        self.assertIsNone(cruscotto.applica(self.c, {"gioco": "ACC"}))
        self.assertIsNone(cruscotto.applica(self.c, "x"))

    def test_massimo_versioni(self):
        for i in range(cruscotto.MAX_VERSIONI):
            self.assertIsNotNone(cruscotto.applica(self.c, {"gioco": "ACC", "versione": "V%d" % i, "dati": versione()}))
        self.assertIsNone(cruscotto.applica(self.c, {"gioco": "ACC", "versione": "Una in piu", "dati": versione()}))
        self.assertIsNotNone(cruscotto.applica(self.c, {"gioco": "ACC", "versione": "V0", "dati": versione(scala=1.5)}))

    def test_file_rovinato_non_rompe(self):
        with open(os.path.join(self.c, cruscotto.FILE), "w") as f:
            f.write("{non json")
        self.assertEqual(cruscotto.carica(self.c)["giochi"], {})


class TestPagina(unittest.TestCase):
    def leggi(self, n):
        with open(os.path.join(WEB, n), encoding="utf-8") as f:
            return f.read()

    def test_stessi_riquadri_in_python_e_in_pagina(self):
        js = self.leggi("cruscotto.js")
        blocco = js[js.index("CR.RQ={"):js.index("/* cosa NON dà")]
        ids = re.findall(r"^ (\w+):\{n:", blocco, re.M)
        self.assertEqual(tuple(ids), cruscotto.RIQUADRI)
        for i in cruscotto.RIQUADRI:
            self.assertIn('data-w="%s"' % i, self.leggi("index.html"))

    def test_preimpostate_dentro_la_griglia_e_senza_sovrapposizioni(self):
        js = self.leggi("cruscotto.js")
        for nome in ("Gara", "Prove", "Qualifica"):
            m = re.search(r'"%s":\[(.*?)\]\]' % nome, js, re.S)
            self.assertIsNotNone(m, nome)
            celle = set()
            for i, x, y, w, h in re.findall(r'\["(\w+)",(\d+),(\d+),(\d+),(\d+)\]', m.group(1) + "]"):
                x, y, w, h = int(x), int(y), int(w), int(h)
                self.assertIn(i, cruscotto.RIQUADRI)
                self.assertTrue(x >= 1 and y >= 1 and x + w <= 13 and y + h <= 13, (nome, i))
                for a in range(x, x + w):
                    for b in range(y, y + h):
                        self.assertNotIn((a, b), celle, (nome, i))
                        celle.add((a, b))

    def test_file_collegati_e_servibili(self):
        self.assertIn('src="/cruscotto.js?v=__VERSIONE__"', self.leggi("index.html"))
        self.assertIn('data-s="crusc"', self.leggi("index.html"))
        self.assertIn('"/cruscotto.js"', open(server.__file__, encoding="utf-8").read())
        self.assertIn("/api/m/cruscotto", open(server.__file__, encoding="utf-8").read())

    def test_il_cruscotto_non_aggiunge_richieste_in_guida(self):
        js = self.leggi("cruscotto.js")
        self.assertNotIn("setInterval", js)          # niente giri in sottofondo: la linea rossa e' non pesare sul gioco


if __name__ == "__main__":
    unittest.main()


class TestRete(unittest.TestCase):
    def test_telefono_puo_leggere_e_scrivere_il_cruscotto(self):
        self.assertIn("/api/m/cruscotto", server.GestoreRete.POST_OK)
        self.assertTrue(any("/api/m/cruscotto".startswith(x) for x in server.GestoreRete.GET_OK))

    def test_telefono_versione_e_schermata(self):
        t = os.path.join(os.path.dirname(server.__file__), "..", "telefono", "index.html")
        with open(t, encoding="utf-8") as f:
            h = f.read()
        self.assertIn("const VER='1.3.1'", h)
        self.assertIn("disegnaCruscotto", h)
        self.assertIn("cruscotto:'Cruscotto di guida'", h)

    def test_versione_senza_riquadri_vale_la_preimpostata(self):
        p = cruscotto.pulisci_versione({"scala": 1.3, "tema": "alto"})
        self.assertNotIn("riquadri", p)
        self.assertEqual((p["scala"], p["tema"]), (1.3, "alto"))
