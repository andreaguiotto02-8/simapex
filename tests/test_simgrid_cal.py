# -*- coding: utf-8 -*-
"""q19: calendario personale SimGrid (file iCal INVENTATO, nessun link vero)."""
import datetime
import os
import tempfile
import unittest
import urllib.error
from simapex import giochi, simgrid_cal as s

ICS = """BEGIN:VCALENDAR\r
VERSION:2.0\r
BEGIN:VEVENT\r
UID:abc-1@thesimgrid.com\r
DTSTART:20261216T193000Z\r
SUMMARY:Lemur Multiclasse - Round 3 (LMU\r
 )\r
LOCATION:Spa-Francorchamps\r
URL:https://www.thesimgrid.com/championships/10\r
DESCRIPTION:Le Mans Ultimate\\, Hypercar\\nSecondo turno\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:abc-2\r
DTSTART;TZID=Europe/Rome:20261218T210000\r
SUMMARY:Notturna ACC GT3\r
DESCRIPTION:Assetto Corsa Competizione\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:abc-3\r
DTSTART;VALUE=DATE:20261220\r
SUMMARY:Campionato iRacing GT3\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:rotto\r
SUMMARY:senza data\r
END:VEVENT\r
END:VCALENDAR\r
"""


class SimgridCal(unittest.TestCase):
    def test_link_solo_simgrid(self):
        self.assertEqual(s.normalizza_link(" webcal://www.thesimgrid.com/x/cal.ics?k=1 "), "https://www.thesimgrid.com/x/cal.ics?k=1")
        self.assertEqual(s.normalizza_link("https://pits.thesimgrid.com/c.ics"), "https://pits.thesimgrid.com/c.ics")
        for male in ("", "http://thesimgrid.com/a", "https://evil.com/thesimgrid.com", "https://thesimgrid.com.evil.com/a",
                     "file:///c:/x", "https://127.0.0.1/a", "ciao a tutti"):
            self.assertEqual(s.normalizza_link(male), "", male)

    def test_parse(self):
        g = s.parse_ics(ICS)
        self.assertEqual(len(g), 3)          # quello senza data si salta
        a, b, c = g
        self.assertEqual(a["gioco"], giochi.LMU)
        self.assertEqual(a["luogo"], "Spa-Francorchamps")
        self.assertEqual(a["quando"], "2026-12-16 20:30")      # inverno: UTC+1
        self.assertIn("Hypercar", a["descrizione"])
        self.assertTrue(a["nome"].endswith("(LMU)"))           # riga continuata riattaccata
        self.assertEqual(b["gioco"], giochi.ACC)
        self.assertEqual(b["quando"], "2026-12-18 21:00")      # gia' ora italiana
        self.assertEqual((c["gioco"], c["sigla"]), (s.ALTRO, "iRacing"))

    def test_file_strano(self):
        self.assertEqual(s.parse_ics(""), [])
        self.assertEqual(s.parse_ics("<html>403</html>"), [])

    def test_aggiorna_cache_e_errori(self):
        with tempfile.TemporaryDirectory() as t:
            chiamate = []
            def ok(l):
                chiamate.append(l)
                return ICS
            r = s.aggiorna(t, "https://x.thesimgrid.com/SEGRETO", ora=1000, scarica=ok)
            self.assertTrue(r["ok"])
            self.assertEqual(len(r["gare"]), 3)
            s.aggiorna(t, "https://x.thesimgrid.com/SEGRETO", ora=1000 + 3600, scarica=ok)
            self.assertEqual(len(chiamate), 1)                 # entro 3 ore non riscarica
            s.aggiorna(t, "https://x.thesimgrid.com/SEGRETO", ora=1000 + 4 * 3600, scarica=ok)
            self.assertEqual(len(chiamate), 2)
            def rotto(l):
                raise urllib.error.URLError("fail https://x.thesimgrid.com/SEGRETO")
            r = s.aggiorna(t, "https://x.thesimgrid.com/SEGRETO", ora=1000 + 9 * 3600, scarica=rotto)
            self.assertFalse(r["ok"])
            self.assertEqual(len(r["gare"]), 3)                # senza rete: l'ultima copia
            self.assertNotIn("SEGRETO", r["errore"])
            with open(os.path.join(t, s.FILE), encoding="utf-8") as f:
                self.assertNotIn("SEGRETO", f.read())          # il link non e' mai nella copia
            s.scollega(t)
            self.assertFalse(os.path.exists(os.path.join(t, s.FILE)))

    def test_non_calendario(self):
        with tempfile.TemporaryDirectory() as t:
            r = s.aggiorna(t, "https://x.thesimgrid.com/a", ora=5, scarica=lambda l: "<html>login</html>")
            self.assertFalse(r["ok"])

    def test_unisci_senza_doppioni(self):
        pers = s.parse_ics(ICS)
        pubbliche = [{"gioco": giochi.LMU, "inizio_utc": "2026-12-16T19:30:00", "quando": "2026-12-16 20:30", "nome": "Lemur Multiclasse", "id": "10",
                      "link": "https://www.thesimgrid.com/championships/10", "iscritto": False, "piattaforma": "PC", "italiana": False}]
        u = s.unisci(pubbliche, pers + pers)                  # anche la stessa gara due volte
        self.assertEqual(len(u), 3)
        lmu = [e for e in u if e["gioco"] == giochi.LMU]
        self.assertEqual(len(lmu), 1)
        self.assertTrue(lmu[0]["iscritto"] and lmu[0]["simgrid"])
        self.assertTrue(all(e["iscritto"] for e in u))

    def test_prossime_e_voci(self):
        pers = s.parse_ics(ICS)
        ora = datetime.datetime(2026, 12, 16, 12, 0)
        self.assertEqual(len(s.prossime(pers, ora)), 3)
        self.assertEqual(len(s.prossime(pers, datetime.datetime(2026, 12, 19, 0, 0))), 1)
        v = s.come_voci(pers)
        self.assertTrue(all(x["sola_lettura"] and x["id"].startswith("sg") for x in v))


if __name__ == "__main__":
    unittest.main()
