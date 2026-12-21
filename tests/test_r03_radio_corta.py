# -*- coding: utf-8 -*-
"""r03: domande libere con IA corta. Solo frasi INVENTATE (mai frasi vere di Otto)."""
import tempfile
import os
import unittest

from simapex import radio_ai, risposte_radio as R, box_radio, squadra

LMU = {"collegato": True, "gioco": "Le Mans Ultimate", "carburante": 20.0, "consumo_giro": 3.0, "giri_totali": 20, "giri_completati": 8,
       "temp_gomme": [72, 74, 70, 71], "usura_gomme": [12, 14, 10, 11], "sessione": 2, "velocita": 0}
GOMME_VECCHIE = dict(LMU, usura_gomme=[55, 60, 52, 58])


class TestIstruzioni(unittest.TestCase):
    def test_istruzioni_corte(self):
        self.assertLess(len(radio_ai.SISTEMA), 2000)       # erano circa 12.500

    def test_nessuna_frase_fissa_superflua(self):
        self.assertNotIn("Annotato per il programma", radio_ai.SISTEMA)
        self.assertNotIn("Forte e chiaro", radio_ai.SISTEMA)
        self.assertIn("Non lo so", radio_ai.SISTEMA)
        self.assertIn("Non so quale setup hai caricato", radio_ai.SISTEMA)
        self.assertIn("15 parole", radio_ai.SISTEMA)

    def test_regole_imparate_non_entrano(self):
        t, _ = radio_ai.contesto({"collegato": True, "velocita": 0}, [], [], [], ["regola inventata uno", "regola inventata due"])
        self.assertNotIn("regola inventata", t)
        self.assertNotIn("Imparato", t)

    def test_memoria_ultime_tre_frasi(self):
        self.assertEqual(radio_ai.MEMORIA_TURNI, 3)
        with tempfile.TemporaryDirectory() as d:
            m = radio_ai.Memoria(os.path.join(d, "m.json"))
            for i in range(6):
                m.aggiungi("t", "domanda %d" % i, "risposta %d" % i, ora=1000 + i)
            self.assertEqual([x["pilota"] for x in m.turni("t", ora=1010)], ["domanda 3", "domanda 4", "domanda 5"])

    def test_scheda_solo_righe_utili(self):
        righe = ["GOMME: in temperatura", "BENZINA: 20 litri", "CURVE (numerate): 1 a 100 m", "ESERCIZIO DI OGGI: frenata",
                 "MODI DI DIRE IMPARATI: x", "SOSTA (se chiede): Metti 18 litri."]
        pista = radio_ai.righe_utili(righe, True)
        self.assertEqual([x.split(":")[0] for x in pista], ["GOMME", "BENZINA", "SOSTA (se chiede)"])
        fermo = radio_ai.righe_utili(righe, False)
        self.assertIn("ESERCIZIO DI OGGI: frenata", fermo)
        self.assertNotIn("MODI DI DIRE IMPARATI: x", radio_ai.contesto({"collegato": True, "velocita": 100}, righe)[0])


class TestRisposteInventate(unittest.TestCase):
    def leggi(self, in_pista, testo):
        L = radio_ai.Lettore(in_pista)
        return [v for k, v in L.aggiungi(testo, chiuso=True) if k == "frase"]

    def test_in_pista_al_massimo_15_parole(self):
        t = "CAPITO: quanta benzina ho\nTIPO: risposta\nRADIO: Benzina per sei giri, ne mancano dodici. Devi rientrare presto per fare la sosta con calma.\n"
        f = self.leggi(True, t)
        self.assertEqual(f, ["Benzina per sei giri, ne mancano dodici."])
        self.assertLessEqual(sum(len(x.split()) for x in f), 15)

    def test_fermo_al_massimo_4_frasi(self):
        t = "CAPITO: com'e andata\nTIPO: risposta\nRADIO: Uno. Due. Tre. Quattro. Cinque. Sei.\n"
        self.assertEqual(len(self.leggi(False, t)), 4)

    def test_frasi_vietate_non_si_dicono(self):
        for vietata in ("Annotato per il programma.", "Come va?", "Certo."):
            t = "CAPITO: la schermata e storta\nTIPO: risposta\nRADIO: Gomme in temperatura. %s\n" % vietata
            f = self.leggi(False, t)
            self.assertEqual(f, ["Gomme in temperatura."], vietata)


class TestSostaESetup(unittest.TestCase):
    def test_litri_con_mezzo_giro_di_margine(self):
        # 12 giri rimasti, 3 litri a giro, mezzo giro di margine: 37,5 - 20 = 17,5 -> 18
        self.assertEqual(R.litri_sosta(LMU), 18)
        self.assertEqual(R.litri_sosta(dict(LMU, carburante=60.0)), 0)

    def test_gomme_si_no_dall_usura(self):
        self.assertEqual(R.gomme_alla_sosta(LMU), (False, 14))
        self.assertEqual(R.gomme_alla_sosta(GOMME_VECCHIE), (True, 60))
        self.assertEqual(R.gomme_alla_sosta(dict(LMU, usura_gomme=None)), (None, None))

    def test_risposta_sosta_mai_non_posso(self):
        for d in (LMU, GOMME_VECCHIE, dict(LMU, consumo_giro=None), dict(LMU, giri_totali=0), dict(LMU, usura_gomme=None)):
            t = R.testo_sosta(d)
            self.assertNotIn("non posso", t.lower())
            self.assertTrue(t)
        self.assertEqual(R.testo_sosta(GOMME_VECCHIE), "Metti 18 litri. Gomme sì, usura 60 per cento.")

    def test_la_scheda_ha_la_riga_sosta(self):
        self.assertTrue(any(x.startswith("SOSTA") and "Metti 18 litri" in x for x in box_radio.scheda(LMU)))

    def test_setup_non_letto(self):
        with tempfile.TemporaryDirectory() as d:
            sq = squadra.Squadra(d)
            r = " ".join(sq.per_radio({"gioco": "ACC", "auto": "auto finta", "pista": "pista finta"}))
            self.assertIn("SETUP IN USO: non letto", r)
            self.assertIn("Non so quale setup hai caricato", r)


if __name__ == "__main__":
    unittest.main()
