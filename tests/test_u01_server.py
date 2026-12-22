# -*- coding: utf-8 -*-
"""u01: calendario dinamico dentro il programma (server), con date FINTE e cartella temporanea. Nessun dato vero."""
import datetime
import tempfile
import unittest
from unittest import mock

from simapex import server, calendario, piano

ORA = datetime.datetime(2026, 3, 2, 18, 0)      # lunedi' 2 marzo 2026 (finto)


def giri_finti(n=6):
    return [{"auto": "lmu_a", "pista": "lmu_monza", "nome_auto": "Auto Finta", "nome_pista": "Monza", "gioco": "Le Mans Ultimate", "ts": 1000 + i * 100,
             "tempo_ms": 100000 + (i % 3) * 200, "carburante": 80 - 3.0 * i, "serbatoio": 200} for i in range(n)]


class TestPianoServer(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.pp = [mock.patch.object(server, "cartella_dati", lambda: self.t.name), mock.patch.object(server, "carica_impostazioni", lambda: {}),
                   mock.patch.object(server, "giri_di", lambda gq="": giri_finti()), mock.patch.object(server, "scuola_dati", lambda gq="": {"ok": False})]
        for p in self.pp:
            p.start()
        server._ORA_PROVA[0] = ORA
        calendario.aggiungi(self.t.name, "2026-03-04 20:00", "Lezione con Marco", "lezione", True, "Frena piu' tardi in curva 1", "Le Mans Ultimate")
        calendario.aggiungi(self.t.name, "2026-03-10 21:00", "Gara Finta · Monza", "gara", True, "", "Le Mans Ultimate")

    def tearDown(self):
        server._ORA_PROVA[0] = None
        for p in self.pp:
            p.stop()
        self.t.cleanup()

    def test_piano_con_lezione_e_gara(self):
        p = server.piano_dati("Le Mans Ultimate")
        d = {s["data"]: s for s in p["sessioni"]}
        self.assertEqual(d["2026-03-05"]["k"], "lezione")
        self.assertEqual(d["2026-03-06"]["k"], "passo_gara")      # 4 giorni prima del 10
        self.assertEqual(d["2026-03-09"]["k"], "qualifica")
        self.assertNotIn("2026-03-10", d)

    def test_ogni_allenamento_apre_il_suo_foglio(self):
        f = server.foglio_dati(60, "Le Mans Ultimate", "2026-03-06")
        self.assertTrue(f["ok"])
        self.assertIn("passo gara", f["obiettivo"].lower())
        self.assertEqual(f["gara"]["nome"], "Gara Finta")      # pista e gara di quel giorno, anche se la gara e' a 4 giorni
        self.assertEqual(f["pista"], "Monza")
        self.assertEqual(f["piano"]["k"], "passo_gara")
        q = server.foglio_dati(60, "Le Mans Ultimate", "2026-03-09")
        self.assertEqual(q["piano"]["k"], "qualifica")
        self.assertIn("qualifica", q["tipo_sessione"].lower())
        self.assertEqual(len(q["run"]), 2)
        l = server.foglio_dati(30, "Le Mans Ultimate", "2026-03-05")
        self.assertIn("curva 1", l["obiettivo"])
        self.assertIsNone(l["gara"])
        self.assertEqual(l["minuti"], 30)

    def test_senza_data_il_foglio_e_quello_di_prima(self):
        f = server.foglio_dati(60, "Le Mans Ultimate")
        self.assertTrue(f["ok"])
        self.assertIsNone(f.get("piano"))
        g = server.foglio_dati(60, "Le Mans Ultimate", "1999-01-01")      # data senza allenamento: non si rompe
        self.assertTrue(g["ok"])

    def test_voce_dal_telefono_solo_tipi_sicuri(self):
        self.assertTrue(server.voce_dal_telefono({"tipo": "lezione", "quando": "2026-03-12 20:30", "titolo": "Lezione 2"}))
        self.assertFalse(server.voce_dal_telefono({"tipo": "cancella", "quando": "2026-03-12 20:30"}))
        self.assertFalse(server.voce_dal_telefono({"tipo": "gara", "quando": "boh"}))
        self.assertTrue(any(v["titolo"] == "Lezione 2" for v in calendario.carica(self.t.name)))
        p = server.piano_dati("Le Mans Ultimate")
        self.assertTrue(any(s["k"] == "lezione" and s["data"] == "2026-03-13" for s in p["sessioni"]))

    def test_sessione_saltata_nel_server(self):
        server._ORA_PROVA[0] = datetime.datetime(2026, 3, 9, 19, 0)      # lunedi' 9: passo gara del 6 non fatto (nessun giro quel giorno)
        p = server.piano_dati("Le Mans Ultimate")
        self.assertTrue(p["note"])
        ks = [s["k"] for s in p["sessioni"] if s["stato"] != "fatto" and s["k"] != "libero"]
        self.assertEqual(ks, ["qualifica"])      # un solo giorno libero prima della gara: tiene il suo posto la qualifica, niente arretrati
        self.assertEqual(len([s for s in p["sessioni"] if s["data"] == "2026-03-09"]), 1)

    def test_piano_per_telefono_ha_i_fogli(self):
        p = server.piano_per_telefono()
        self.assertTrue(p["fogli"])
        for dta, f in p["fogli"].items():
            self.assertTrue(f["ok"])

    def test_preferenze_cambiano_il_piano(self):
        piano.salva_prefs(self.t.name, {"giorni": [0, 1, 2, 3, 4], "weekend": [], "ora_sera": "22:00"})
        p = server.piano_dati("Le Mans Ultimate")
        self.assertTrue(all(s["ora"] == "22:00" for s in p["sessioni"] if s["stato"] != "fatto" and s["ora"]))


if __name__ == "__main__":
    unittest.main()
