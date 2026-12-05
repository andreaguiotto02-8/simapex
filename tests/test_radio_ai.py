# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from simapex import radio_ai

RISPOSTA = "CAPITO: la macchina scivola in uscita\nTIPO: risposta\nRADIO: Alza il TC di uno. Gas più dolce, poi dimmi. Terza frase.\nBOX: Dettagli.\n"


class TestRadioAi(unittest.TestCase):
    def leggi(self, in_pista, passo):
        l = radio_ai.Lettore(in_pista)
        ev = []
        for i in range(0, len(RISPOSTA), passo):
            ev += l.aggiungi(RISPOSTA[i:i + passo])
        ev += l.aggiungi("", chiuso=True)
        return l, ev

    def test_frasi_a_pezzi_e_brevi_in_pista(self):
        for passo in (1, 7, 500):
            l, ev = self.leggi(True, passo)
            self.assertEqual(ev, [("capito", "la macchina scivola in uscita"), ("frase", "Alza il TC di uno."), ("frase", "Gas più dolce, poi dimmi.")])
            self.assertEqual((l.box, l.tipo), ("", "risposta"))

    def test_ai_box_testo_lungo(self):
        self.assertEqual(self.leggi(False, 9)[0].box, "Dettagli.")

    def test_numeri_con_la_virgola_non_spezzano(self):
        l = radio_ai.Lettore(True)
        l.aggiungi("CAPITO: x\nRADIO: Scendi a 26.5 davanti.", chiuso=True)
        self.assertEqual(l.frasi, ["Scendi a 26.5 davanti."])

    def test_contesto_e_memoria(self):
        with tempfile.TemporaryDirectory() as d:
            m = radio_ai.Memoria(os.path.join(d, "m.json"))
            t = radio_ai.titolo_memoria("base", "Spa", "296")
            m.aggiungi(t, "sottosterzo", "Barra davanti meno uno.", ora=1000)
            testo, in_pista = radio_ai.contesto({"collegato": True, "velocita": 200, "nome_pista": "Spa"},
                                                [{"tempo_ms": 109657}], None, "base", m.turni(t, ora=1100))
            self.assertTrue(in_pista)
            self.assertIn("1:49.657", testo)
            self.assertIn("Barra davanti meno uno.", testo)
            self.assertEqual(m.turni(t, ora=1000 + 7 * 3600), [])

    def test_registro(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.jsonl")
            for i in range(3):
                radio_ai.registra(p, {"id": i})
            self.assertEqual([r["id"] for r in radio_ai.leggi_registro(p, 2)], [1, 2])


if __name__ == "__main__":
    unittest.main()
