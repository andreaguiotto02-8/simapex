# -*- coding: utf-8 -*-
"""e01 (24/12/2026): una sola app - menu a 4 voci (Pista, Sessione, Calendario, Garage), rotellina, Pista dai dati salvati o in diretta."""
import os
import re
import tempfile
import unittest

from simapex import confronto, tracce

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def giro(ts, ms, **k):
    t = [round(ms * i / 200) for i in range(201)]
    g = {"ts": ts, "tempo_ms": ms, "t": t, "v": [150 + (i % 40) for i in range(200)], "f": [0.0] * 200, "g": [1.0] * 200, "giro": 1}
    g.update(k)
    return g


class TestGiriSalvatiConSporco(unittest.TestCase):
    def test_sporco_e_motivo_nei_giri_salvati(self):
        reg = [{"auto": "a", "pista": "p", "ts": 1000, "tempo_ms": 100000, "valido": True, "sporco": False},
               {"auto": "a", "pista": "p", "ts": 1120, "tempo_ms": 99000, "valido": True, "sporco": True, "sporco_motivi": ["limiti_pista"], "sporco_dove": {"limiti": 0.5}},
               {"auto": "a", "pista": "p", "ts": 1240, "tempo_ms": 101000, "valido": False, "sporco": True, "sporco_motivi": ["annullato"], "sporco_dove": {}}]
        with tempfile.TemporaryDirectory() as c:
            tr = tracce.Tracce(c)
            for g in (giro(1000, 100000), giro(1120, 99000), giro(1240, 101000)):
                tr._cache.clear()
                tr._salva("a", "p", g)
            tr._cache.clear()
            d = confronto.giri_da_scegliere(tr, "a", "p", "Le Mans Ultimate", registro=reg)
        per = {g["tempo_ms"]: g for g in d["giri"]}
        self.assertNotIn("sp", per[100000])
        self.assertEqual(per[99000]["sp"], 1)
        self.assertEqual(per[99000]["sm"], "Track limits")
        self.assertEqual(per[101000]["sp"], 1)
        self.assertEqual(per[101000]["sm"], "Annullato dal gioco")


class TestTelefonoUnaSolaApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = leggi("telefono", "index.html")
        cls.p3 = leggi("telefono", "pista3.js")

    def test_menu_a_quattro_voci_e_rotellina(self):
        self.assertIn("const PRINC=['pista','sessione','calendario','setupbox'];", self.t)
        self.assertIn("pista:'Pista'", self.t)
        self.assertIn("setupbox:'Garage'", self.t)
        self.assertIn('id="rotellina"', self.t)
        self.assertIn("vai('imp',true)", self.t)
        self.assertIn("let TAB='pista',BASE='pista'", self.t)

    def test_niente_fasi_come_tasti(self):
        self.assertNotIn("data-sfase", self.t)
        self.assertNotIn("fasiT\" role", self.t)
        self.assertIn("telecomandoHtml()", self.t)
        for voce in ("data-go=\"carriera\"", "'carriera','Progressi'", "'altro','Archivio'", "r('prepost'", "r('sessg'"):
            self.assertIn(voce.replace('data-go="carriera"', "'carriera','Progressi'"), self.t)

    def test_pista_salvata_e_in_diretta_stessa_schermata(self):
        self.assertIn("async function pistaSalvata(", self.t)
        self.assertIn("pc/giri/", self.t)
        self.assertIn("salvato:true", self.t)
        self.assertIn("non in gioco", self.p3)
        self.assertIn("in diretta", self.p3)
        self.assertIn("Obiettivo prossima volta", self.p3)

    def test_la_sezione_non_cambia_da_sola(self):
        # a01: nessun timer che cambi la sezione di Pista o lo schermo del PC
        corpo = self.t[self.t.index("function pistaCalcola"):self.t.index("function disegnaPista")]
        self.assertNotIn("P3.imposta", corpo)
        self.assertNotIn("comanda(", corpo)
        self.assertNotIn("p3on')", self.t.replace("classList.remove('p3on')", ""))

    def test_impostazioni_ha_le_voci_spostate(self):
        imp = self.t[self.t.index("function disegnaImp()"):self.t.index("function clicImp")]
        for voce in ('data-go="richieste"', 'data-go="novita"', 'data-go="comanda"', 'data-go="altro"'):
            self.assertIn(voce, imp)

    def test_pista3_vecchio_comportamento_resta(self):
        self.assertIn("Distacco dal tuo migliore", self.p3)
        self.assertIn("window.ipVoce=P3.voce", self.p3)
        self.assertTrue(re.search(r"collegato\(\)\{[^}]*!v\.salvato", self.p3))


if __name__ == "__main__":
    unittest.main()
