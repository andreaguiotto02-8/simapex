# -*- coding: utf-8 -*-
"""a01 (22/12): mentre si gioca la schermata cambia SOLO per un gesto di Otto. Controllo sul codice della finestra."""
import os
import re
import unittest

WEB = os.path.join(os.path.dirname(__file__), "..", "simapex", "web")


def leggi(n):
    with open(os.path.join(WEB, n), encoding="utf-8") as f:
        return f.read()


class TestSchermataSoloSeLoChiedeOtto(unittest.TestCase):
    def test_fine_sessione_e_annuncio_non_aprono_la_schermata(self):
        d = leggi("dafare.js")
        for nome in ("window.radioFinePronta=", "function annuncioGira"):
            i = d.index(nome)
            corpo = d[i:i + 900].split("\nsetInterval")[0].split("\n/*")[0]
            self.assertNotIn('vai("dafare")', corpo, nome)
            self.assertIn("avvisoApri(", corpo, nome)

    def test_non_si_rientra_nel_cruscotto_da_soli(self):
        self.assertNotIn("ANN.crusc=true", leggi("dafare.js"))
        self.assertNotIn("cruscotto(true);tvDici({cruscotto:true})}", leggi("dafare.js"))
        t = leggi("telefono-pc.js")
        self.assertNotIn("if(v.cruscotto){tvApplico=true;cruscotto(true)", t)

    def test_avviso_con_apri_e_comando_a_voce(self):
        d = leggi("dafare.js")
        self.assertIn('data-av="apri"', d)
        self.assertTrue(re.search(r"apri \(il \|lo \|i \)\?\(setup", d))
        self.assertIn("#avvisoApri", leggi("app.css"))

    def test_nessun_timer_cambia_fase_di_sessione(self):
        s = leggi("sessione.js")
        for riga in s.splitlines():
            if "setInterval" in riga:
                self.assertNotIn("sfFase(", riga)
                self.assertNotIn("vai(", riga)


if __name__ == "__main__":
    unittest.main()
