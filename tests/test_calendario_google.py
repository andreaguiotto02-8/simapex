# -*- coding: utf-8 -*-
"""q25: gare iscritte -> Google Calendar (script finto: nessuna rete)."""
import datetime
import re
import tempfile
import unittest
from simapex import calendario_google as cg, gare_condivise as g
from tests.test_gare_condivise import pagina


def gare_di_otto(d):
    g.aggiungi(d, ["https://www.thesimgrid.com/championships/30248"], ora=1, scarica=lambda u: pagina(turni=(
        ("2027-01-05T20:15:00Z", "Imola (WEC)"), ("2027-01-12T20:15:00Z", "Spa-Francorchamps (WEC)"))))
    return g.gare(d, datetime.datetime(2026, 12, 16))


class Costruzione(unittest.TestCase):
    def test_formato_come_quello_della_chat(self):
        with tempfile.TemporaryDirectory() as d:
            ev = cg.costruisci(gare_di_otto(d), datetime.datetime(2026, 12, 16))
        self.assertEqual(len(ev), 2)
        self.assertEqual(ev[0]["titolo"], "Gara LMU · Imola (MBM LMGT3 Cup, 1/2)")
        self.assertEqual(ev[0]["inizio"], "2027-01-05T20:15:00Z")          # 21:15 italiane
        self.assertEqual(ev[0]["fine"], "2027-01-05T21:50:00Z")            # 85 min di programma + 10
        self.assertIn("(da Simapex)", ev[0]["descrizione"])
        self.assertIn("https://www.thesimgrid.com/championships/30248", ev[0]["descrizione"])
        self.assertIn("Prove 10 min", ev[0]["descrizione"])

    def test_solo_iscritte_e_future(self):
        with tempfile.TemporaryDirectory() as d:
            gs = gare_di_otto(d)
            gs[0]["iscritto"] = False
            self.assertEqual(len(cg.costruisci(gs, datetime.datetime(2026, 12, 16))), 1)
            self.assertEqual(cg.costruisci(gs, datetime.datetime(2027, 3, 1)), [])


class Invio(unittest.TestCase):
    def test_manda_solo_se_cambia_e_riprova_dopo_errore(self):
        with tempfile.TemporaryDirectory() as d:
            gs = gare_di_otto(d)
            visti = []

            def ok(url, chiave, az, ev=None):
                visti.append(az)
                return {"ok": True, "creati": 2}

            def rete_giu(url, chiave, az, ev=None):
                raise OSError("no rete")
            t0 = 1.7660e9
            st = cg.sincronizza(d, "u", "k", gs, ora=t0, post=rete_giu)
            self.assertIn("internet", st["errore"])
            cg.sincronizza(d, "u", "k", gs, ora=t0 + 60, post=ok)
            self.assertEqual(visti, [])                                   # dopo un errore aspetta mezz'ora
            st = cg.sincronizza(d, "u", "k", gs, ora=t0 + 1900, post=ok)
            self.assertEqual((visti, st["errore"], st["n"]), (["sync"], "", 2))
            cg.sincronizza(d, "u", "k", gs, ora=t0 + 4000, post=ok)
            self.assertEqual(visti, ["sync"])                             # elenco uguale: niente
            cg.sincronizza(d, "u", "k", gs[:1], ora=t0 + 4100, post=ok)
            self.assertEqual(visti, ["sync", "sync"])                     # campionato cambiato: si manda
            cg.sincronizza(d, "u", "k", gs[:1], ora=t0 + 4100 + 7 * 3600, post=ok)
            self.assertEqual(len(visti), 3)                               # ogni 6 ore comunque

    def test_prova_chiave_sbagliata(self):
        r = cg.prova("x", "u", "k", post=lambda *a, **k: {"ok": False, "errore": "chiave"})
        self.assertFalse(r["ok"])
        self.assertIn("chiave", r["errore"])

    def test_indirizzo(self):
        self.assertTrue(cg.url_valido("https://script.google.com/macros/s/AKfycbxAAAAAAAAAAAAAAAA/exec"))
        self.assertEqual(cg.url_valido("https://evil.example/macros/s/AKfycbxAAAAAAAAAAAAAAAA/exec"), "")
        self.assertEqual(cg.url_valido("http://script.google.com/macros/s/AKfycbxAAAAAAAAAAAAAAAA/exec"), "")

    def test_script_ha_la_chiave_e_non_altro(self):
        s = cg.script_testo("CHIAVE-X")
        self.assertIn("'CHIAVE-X'", s)
        self.assertNotIn("__CHIAVE__", s)
        self.assertNotIn("password", s.lower().replace("nessuna password", ""))


if __name__ == "__main__":
    unittest.main()
