# -*- coding: utf-8 -*-
"""e02 (24/12/2026): il PC ha la stessa struttura del telefono - menu a 4 voci, rotellina, Pista (pistapc.js + pista3.js), Sessione in una pagina sola."""
import os
import re
import unittest

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


class TestPcUnaSolaApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = leggi("simapex", "web", "index.html")
        cls.s = leggi("simapex", "web", "sessione.js")
        cls.p = leggi("simapex", "web", "pistapc.js")
        cls.a = leggi("simapex", "web", "app.js")
        cls.c = leggi("simapex", "web", "app.css")

    def test_menu_a_quattro_voci(self):
        barra = self.h[self.h.index('<nav class="barra"'):]
        barra = barra[:barra.index("</nav>")]
        self.assertEqual(re.findall(r'data-s="([a-z]+)"', barra), ["inpista", "sessione", "community", "setup"])
        self.assertEqual([x.strip() for x in re.findall(r"</svg>([^<]+)</button>", barra)], ["Pista", "Sessione", "Calendario", "Garage"])
        self.assertNotIn("tabAltro", self.h)

    def test_rotellina_e_archivio(self):
        self.assertIn('id="menuBtn" class="menuBtn rotella"', self.h)
        nav = self.h[self.h.index('<nav id="nav">'):self.h.index("</nav>", self.h.index('<nav id="nav">'))]
        for voce in ("impostazioni", "adesso", "crusc", "sessioni", "setup", "dafare", "carriera", "richieste", "lezioni", "prepost"):
            self.assertIn('data-s="%s"' % voce, nav)

    def test_sessione_una_pagina_sola(self):
        for vecchio in ("data-fase", 'class="fasi"', "sessPista", "sessRun", "ipVista"):
            self.assertNotIn(vecchio, self.h)
        for voce in ("carriera", "prepost", "sessgioco", "sessioni", "lezioni", "crusc", "pista", "volante", "migliora"):
            self.assertIn('data-vai="%s"' % voce, self.h)
        self.assertIn('id="sessArchivio"', self.h)
        self.assertNotIn("sfFase", self.s)

    def test_pista_apre_e_usa_pista3(self):
        self.assertIn('<section id="s-inpista"', self.h)
        self.assertIn('<script src="/pistapc.js?v=__VERSIONE__"></script>', self.h)
        self.assertIn("P3.monta($(\"p3Vista\")", self.p)
        self.assertIn("/api/confronto/indice", self.p)
        self.assertIn("/api/m/inpista", self.p)
        self.assertIn('vai("inpista")', leggi("simapex", "web", "corso.js"))
        self.assertIn('"/pistapc.js"', leggi("simapex", "server.py"))

    def test_niente_cambia_da_solo(self):
        # a01: il menu non sparisce piu', nessun timer cambia scheda o schermo
        self.assertNotIn("p3on", self.c.replace("e02", ""))
        self.assertNotIn("p3on", self.s)
        self.assertNotIn("P3.imposta", self.p)
        self.assertNotIn("vai(", self.p)

    def test_sessione_resta_accesa_per_le_schermate_vecchie(self):
        self.assertIn("function voceMenu(s)", self.a)


if __name__ == "__main__":
    unittest.main()
