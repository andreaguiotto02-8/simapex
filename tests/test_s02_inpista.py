# -*- coding: utf-8 -*-
"""s02: In pista (secondo schermo) e telecomando. Dati INVENTATI, orologio finto."""
import unittest

from simapex import foglio, inpista


class Ora:
    t = 1000.0

    def __call__(self):
        return self.t


PIANO = {"run": [{"nome": "Run 1", "testo": "uscita + 4 giri, frenata curva 1. Box.", "giri": 5},
                 {"nome": "Run 2", "testo": "4 giri, uscite di curva. Box.", "giri": 5},
                 {"nome": "Run 3", "testo": "4 giri, ritmo costante.", "giri": 5}], "obiettivo": "Cinque giri puliti."}


def piano(m):
    return PIANO


def stato(**k):
    s = {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "a", "pista": "p", "sessione": "prove", "in_box": False, "velocita": 150,
         "giri_completati": 0, "temp_gomme": [90, 92, 100, 102], "pressioni": [1.6, 1.6, 1.5, 1.5], "carburante": 50.0, "consumo_giro": 3.0, "delta_ms": -120}
    s.update(k)
    return s


class TestPercorso(unittest.TestCase):
    def setUp(self):
        self.ora = Ora()
        self.p = inpista.Percorso(ora=self.ora)

    def giro(self, **k):
        return self.p.aggiorna(stato(**k), piano)

    def test_parte_dal_run_1_e_conta_i_giri(self):
        self.giro(in_box=True)
        self.giro(in_box=False, giri_completati=0)
        v = inpista.vista(stato(giri_completati=2), self.p)
        self.assertEqual(v["etichetta"], "Run 1 · giro 3/5")
        self.assertEqual(v["run_tot"], 3)

    def test_ingresso_box_avanza_e_dice_il_prossimo_run(self):
        self.giro(in_box=True)
        self.giro(in_box=False)
        self.giro(in_box=True, giri_completati=5)
        self.ora.t += 4
        ev = self.giro(in_box=True, giri_completati=5)
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["tipo"], "ingresso")
        self.assertIn("Run 2", ev[0]["testo"])
        self.assertIn("uscite di curva", ev[0]["testo"])
        self.assertNotIn("Box", ev[0]["testo"])
        self.assertEqual(self.p.run, 2)
        self.assertEqual(self.giro(in_box=True, giri_completati=5), [])      # una volta sola

    def test_uscita_riparte_il_conto_dei_giri(self):
        self.giro(in_box=True)
        self.giro(in_box=False)
        self.giro(in_box=True, giri_completati=5)
        self.ora.t += 4
        self.giro(in_box=True, giri_completati=5)
        self.giro(in_box=False, giri_completati=5)
        v = inpista.vista(stato(giri_completati=6), self.p)
        self.assertEqual(v["etichetta"], "Run 2 · giro 2/5")

    def test_un_falso_contatto_non_chiude_il_run(self):
        self.giro(in_box=True)
        self.giro(in_box=False)
        self.giro(in_box=True)
        self.ora.t += 1
        self.giro(in_box=False)
        self.assertEqual(self.p.run, 1)

    def test_ultimo_run_finisce_il_piano(self):
        self.giro(in_box=False)
        for _ in range(3):
            self.giro(in_box=True)
            self.ora.t += 4
            ev = self.giro(in_box=True)
            self.giro(in_box=False)
        self.assertTrue(self.p.finito)
        self.assertEqual(ev[0]["tipo"], "fine_sessione")
        self.assertEqual(self.p.run, 3)
        self.assertEqual(inpista.vista(stato(), self.p)["etichetta"], "Piano finito")

    def test_fine_run_a_mano_non_conta_due_volte(self):
        self.giro(in_box=False)
        ev = self.p.fine_run()
        self.assertEqual(ev["tipo"], "ingresso")
        self.assertEqual(self.p.run, 2)
        self.giro(in_box=False)          # ancora in pista: nessuna uscita fasulla
        self.assertEqual(self.p.run, 2)
        self.giro(in_box=True)
        self.ora.t += 4
        self.assertEqual(self.giro(in_box=True), [])      # il run 2 non e' ancora cominciato davvero
        self.assertEqual(self.p.run, 2)

    def test_cambio_pista_riparte(self):
        self.giro(in_box=False)
        self.p.fine_run()
        self.giro(pista="altra")
        self.assertEqual(self.p.run, 1)

    def test_gioco_spento_a_lungo_riparte(self):
        self.giro()
        self.p.fine_run()
        self.p.aggiorna({"collegato": False}, piano)
        self.assertEqual(self.p.run, 2)
        self.ora.t += inpista.SILENZIO_RESET_S + 1
        self.p.aggiorna({"collegato": False}, piano)
        self.assertEqual(self.p.run, 1)

    def test_giri_che_scendono_sono_una_sessione_nuova(self):
        self.giro(giri_completati=9)
        self.p.fine_run()
        self.giro(giri_completati=0)
        self.assertEqual(self.p.run, 1)

    def test_piano_vuoto_non_rompe(self):
        p = inpista.Percorso(ora=self.ora)
        p.aggiorna(stato(), lambda m: {})
        v = inpista.vista(stato(), p)
        self.assertTrue(v["ok"])
        self.assertEqual(v["etichetta"].split(" ")[0], "Run")

    def test_cambio_minuti_rifa_il_piano_solo_prima_del_run_2(self):
        n = []

        def pf(m):
            n.append(m)
            return PIANO
        self.p.aggiorna(stato(), pf)
        self.p.imposta_minuti(30, pf)
        self.assertEqual(n, [60, 30])
        self.p.fine_run()
        self.p.imposta_minuti(90, pf)
        self.assertEqual(n, [60, 30])


class TestVista(unittest.TestCase):
    def test_numeri_della_vista(self):
        p = inpista.Percorso(ora=Ora())
        p.aggiorna(stato(), piano)
        v = inpista.vista(stato(), p)
        self.assertEqual(v["delta"], "-0,12")
        self.assertEqual(v["delta_segno"], "meglio")
        self.assertEqual(v["gomme"]["temp_ant"], 91)
        self.assertEqual(v["gomme"]["temp_post"], 101)
        self.assertEqual(v["gomme"]["p_ant"], "1,6")
        self.assertTrue(v["gomme"]["giudizio"])
        self.assertEqual(v["benzina"]["litri"], 50.0)
        self.assertAlmostEqual(v["benzina"]["giri"], 16.7, places=1)
        self.assertEqual(v["obiettivo"], "Cinque giri puliti.")

    def test_dati_mancanti_non_si_inventano(self):
        p = inpista.Percorso(ora=Ora())
        v = inpista.vista({"collegato": False}, p)
        self.assertIsNone(v["delta"])
        self.assertIsNone(v["gomme"]["temp_ant"])
        self.assertIsNone(v["benzina"]["litri"])
        self.assertFalse(v["in_pista"])

    def test_f1_in_chili(self):
        p = inpista.Percorso(ora=Ora())
        v = inpista.vista(stato(gioco="F1 25", carburante=40.4, giri_carburante_gioco=12.0), p)
        self.assertEqual(v["benzina"]["unita"], "kg")
        self.assertEqual(v["benzina"]["giri"], 12.0)


class TestFoglioConGiri(unittest.TestCase):
    def test_ogni_run_ha_i_giri(self):
        giri = [{"auto": "a", "pista": "p", "ts": 1000 + i * 101, "tempo_ms": 100000, "carburante": 80 - 3.0 * i, "serbatoio": 200} for i in range(8)]
        for m in (30, 60, 90):
            f = foglio.costruisci(m, "Le Mans Ultimate", "a", "A", "p", "P", giri, foglio.meteo_di({"collegato": True}), "presto")
            self.assertTrue(all(r.get("giri", 0) >= 3 for r in f["run"]), m)


class TestTelecomando(unittest.TestCase):
    def test_tasti_richiesti(self):
        nomi = [t[1] for t in inpista.TASTI]
        for n in ("Sottosterzo ingresso", "Sottosterzo uscita", "Sovrasterzo ingresso", "Sovrasterzo uscita", "Segna problema auto",
                  "Rientro ai box", "Radio muto", "Radio essenziale", "Radio coach", "Fine run"):
            self.assertIn(n, nomi)
        self.assertEqual(len(inpista.TASTI), 10)

    def test_ogni_codice_e_conosciuto_dalla_radio(self):
        from simapex import risposte_radio as R
        for c in inpista.CODICI_TASTI:
            self.assertTrue(c in R.CODICI or c == "fine_run", c)


class TestServer(unittest.TestCase):
    def test_tasto_sconosciuto(self):
        from simapex import server
        self.assertFalse(server.telecomando_tasto("boh")["ok"])

    def test_segnalazione_con_gioco_spento_dice_non_salvata(self):
        from simapex import server
        r = server.telecomando_tasto("sotto_uscita")
        self.assertTrue(r["ok"])
        self.assertEqual(r["tipo"], "segnalazione")
        self.assertIn("sottosterzo in uscita", r["testo"])
        self.assertIn("salvata", r)

    def test_livello_e_rientro_e_fine_run(self):
        from simapex import server
        prima = server._regia.livello
        salva, server._regia._salva = server._regia._salva, (lambda *a, **k: None)      # niente scritture nelle impostazioni vere
        try:
            for c in ("essenziale", "rientro", "fine_run"):
                r = server.telecomando_tasto(c)
                self.assertTrue(r["ok"], c)
                self.assertTrue(r["testo"], c)
            self.assertEqual(server._regia.livello, "essenziale")
        finally:
            server._regia.livello = prima
            server._regia._salva = salva

    def test_inpista_dati(self):
        from simapex import server
        v = server.inpista_dati()
        self.assertTrue(v["ok"])
        self.assertIn("etichetta", v)


class TestTastiSalvano(unittest.TestCase):
    """Ogni tasto delle segnalazioni salva la nota come a voce (r02): giro, curva se nota, situazione."""

    def test_nota_con_giro_e_curva(self):
        import tempfile
        from unittest import mock
        from simapex import server
        with tempfile.TemporaryDirectory() as d:
            st = stato(giri_completati=8, in_box=False, velocita=180, freno=0.0, sterzo=0.0, pos_norm=0.51)
            tr = {"x": [0, 1], "z": [0, 1], "curve": [0.10, 0.50, 0.80], "lunghezza_m": 5000}
            server._squadra[0] = None
            server._ultima_segnalazione.update(k=None, t=0.0)
            with mock.patch.object(server, "cartella_dati", lambda: d), mock.patch.object(server._lettore, "stato", lambda: st),                     mock.patch.object(server.circuito, "carica_tracciato", lambda p, c: tr):
                try:
                    r = server.telecomando_tasto("sovra_uscita")
                    self.assertTrue(r["salvata"])
                    self.assertEqual(r["testo"], "Ricevuto, sovrasterzo in uscita.")
                    v = server.memoria_dati()._leggi()["problemi"]
                    self.assertEqual(len(v), 1)
                    self.assertEqual((v[0]["k"], v[0]["giro"], v[0]["curva"], v[0]["situazione"]), ("sovra_uscita", 9, 2, "sul dritto"))
                    r2 = server.telecomando_tasto("sovra_uscita")      # doppio tocco: una nota sola, ma il pilota vede «salvata»
                    self.assertTrue(r2["salvata"])
                    self.assertEqual(len(server.memoria_dati()._leggi()["problemi"]), 1)
                finally:
                    server._squadra[0] = None
                    server._ultima_segnalazione.update(k=None, t=0.0)


if __name__ == "__main__":
    unittest.main()
