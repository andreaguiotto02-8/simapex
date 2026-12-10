# -*- coding: utf-8 -*-
"""q04: la carriera di ogni gioco si vede sul telefono subito, anche senza dati dal PC."""
import os
import unittest

from simapex import carriera, consulta

PAGINA = os.path.join(os.path.dirname(__file__), "..", "telefono", "index.html")


class TestCarrieraTelefono(unittest.TestCase):
    def test_iniziali_tre_giochi(self):
        c = consulta.carriere_iniziali()
        self.assertEqual(set(c), set(carriera.GIOCHI))
        for g, r in c.items():
            self.assertEqual(r["livello_n"], 1)
            self.assertEqual(len(r["scala"]), len(carriera.SCALE[g]))
            self.assertTrue(r["scala"][0]["ora"])
            self.assertTrue(r["pista"] and r["auto"] and r["obiettivo"] and r["passi"])
            for x in r["scala"]:
                self.assertTrue(x["auto"] and x["piste"] and x["soglie"], (g, x))

    def test_pagina_ha_la_base_aggiornata(self):
        with open(PAGINA, encoding="utf-8") as f:
            html = f.read()
        a = html.index(consulta.SEGNO_BASE[0]) + len(consulta.SEGNO_BASE[0])
        self.assertEqual(html[a:html.index(consulta.SEGNO_BASE[1])], consulta.testo_base_telefono(),
                         "rigenera: python -m simapex.consulta telefono/index.html")
        self.assertNotIn("non è ancora arrivata", html)

    def test_riassunto_porta_la_struttura(self):
        r = consulta.riassunto_carriera({"carriera": {"briefing": {"gioco": "ACC", "livello_n": 2},
                                                      "scala": [{"n": 2, "nome": "x", "auto": "A", "piste": ["Spa"]}]}})
        self.assertEqual(r["scala"][0]["piste"], ["Spa"])
        self.assertIn("0,9%", r["scala"][0]["soglie"])


if __name__ == "__main__":
    unittest.main()
