# -*- coding: utf-8 -*-
import tempfile
import unittest

from simapex import box_radio, radio_ai, squadra
from tests.test_squadra import guida

LMU = {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "lmu_ferrari_296_lmgt3", "pista": "lmu_autodromo_nazionale_monza",
       "sessione": 0, "stato_codice": 2, "in_box": True, "velocita": 0.0, "tc": 4, "ripartizione_freno": 52.0}


class TestRientro(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.s = squadra.Squadra(self.t.name)

    def detto(self):
        return " ".join(r["t"] for r in self.s.annuncio["righe"])

    def corri(self, sovra=False, **extra):
        for d in guida(sovra):
            self.s.alimenta(dict(d, **extra))

    def test_rientro_annuncia_modifiche_con_sensazioni(self):
        self.corri(True)
        self.assertIn("modific", self.detto())
        self.assertIn("pattinamento", self.detto())
        self.assertIn("S M X, Monza, zero uno", self.detto())

    def test_niente_da_cambiare(self):
        self.corri()
        self.assertEqual(self.s.annuncio["righe"][0]["t"], "Il setup va bene così, puoi uscire tranquillo.")

    def test_gara_parco_chiuso(self):
        self.corri(True, sessione=2)
        self.assertIn("va bene così", self.detto())
        self.assertIn("Dal volante", self.detto())
        self.assertIsNone(self.s.vista()["da_fare"])

    def test_parole_di_otto_senza_giri(self):
        self.s.alimenta(dict(LMU, in_box=False, velocita=120.0))
        self.assertTrue(self.s.sensazione(LMU, ["sotto_ingresso", "inventata"]))
        self.s.alimenta(LMU)
        v = self.s.vista()
        self.assertEqual(v["da_fare"]["modifiche"][0]["id"], "bil")

    def test_confermato_solo_se_sentito(self):
        self.corri(True)
        fuori = dict(LMU, in_box=False, velocita=120.0)
        self.s.alimenta(fuori)
        self.assertIsNone(self.s.vista()["caricato"])
        self.s.alimenta(LMU)
        self.corri(True)
        self.s.sentito(self.s.annuncio["id"])
        self.s.alimenta(fuori)
        self.assertEqual(self.s.vista()["caricato"], "SMX-Monza-01")
        self.assertTrue(self.s.annulla())
        self.assertIsNone(self.s.vista()["caricato"])

    def test_richiesta_ai_box_e_pressioni_dette(self):
        self.s.sensazione(LMU, ["pressioni_basse"])
        self.s.prepara_ora(LMU)
        self.assertEqual([m["id"] for m in self.s.vista()["da_fare"]["modifiche"]], ["press0", "press1", "press2", "press3"])
        self.s.sensazione(LMU, ["nervosa_veloce"])
        self.s.prepara_ora(LMU)
        ids = [m["id"] for m in self.s.vista()["da_fare"]["modifiche"]]
        self.assertIn("ala", ids)
        self.assertIn("press0", ids)        # quello di prima non si perde
        self.assertIn("SETUP NUOVO PRONTO", " ".join(self.s.per_radio(LMU)))


class TestAccSoloVolante(unittest.TestCase):
    def test_niente_file_nuovo_se_cambia_solo_il_volante(self):
        with tempfile.TemporaryDirectory() as t:
            s = squadra.Squadra(t)
            for d in guida(True, gioco="ACC", auto="ferrari_296_gt3", pista="Imola"):
                s.alimenta(d)
            detto = " ".join(r["t"] for r in s.annuncio["righe"])
            self.assertIn("Il setup resta lo stesso", detto)
            self.assertIn("TC: da 4 a 5", detto)
            self.assertNotIn("Carica", detto)


class TestSchedaEAvvisi(unittest.TestCase):
    ST = {"collegato": True, "gioco": "ACC", "temp_gomme": [74, 82, 71, 73], "pressioni": [25.1, 25.5, 25.0, 25.2],
          "carburante": 84.0, "consumo_giro": 3.0, "velocita": 150, "giri_completati": 2, "ultimo_giro_ms": 109000}

    def test_scheda(self):
        t = "\n".join(box_radio.scheda(self.ST, [{"tempo_ms": 109657}]))
        for x in ("in temperatura", "basse tutte e quattro", "per 28 giri", "1:49.657", "distacchi dagli avversari non disponibili",
                  "DANNI: non li leggi"):
            self.assertIn(x, t)

    def test_avvisi(self):
        a = box_radio.Avvisi()
        a.chiedi("gomme")
        a.alimenta(self.ST, ora=100)
        self.assertIsNone(a.msg)
        a.alimenta(self.ST, ora=106)
        self.assertIn("puoi spingere", a.msg["testo"])
        a.chiedi("tempi")
        a.alimenta(self.ST, ora=110)
        a.alimenta(dict(self.ST, giri_completati=3), [{"tempo_ms": 109500}], ora=200)
        self.assertIn("nuovo migliore di 5 decimi", a.msg["testo"])

    def test_lettore_righe_in_piu(self):
        l = radio_ai.Lettore(True)
        l.aggiungi("CAPITO: scivola in uscita\nTIPO: risposta\nRADIO: TC uno in più. Come va?\nSENSAZIONE: sovra_uscita\n"
                   "AZIONE: prepara_setup\nAVVISA: tempi\n", chiuso=True)
        self.assertEqual((l.frasi, l.sensazione, l.azione, l.avvisa), (["TC uno in più."], ["sovra_uscita"], "prepara_setup", ""))


if __name__ == "__main__":
    unittest.main()
