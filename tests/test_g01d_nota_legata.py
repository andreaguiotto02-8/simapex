# -*- coding: utf-8 -*-
"""g01d (Simapex 1.2.0): ogni nota e' legata a una curva (o al giro intero), a un giro, al tempo di quel giro e al tipo. Frasi INVENTATE."""
import os
import tempfile
import time
import unittest
from unittest import mock

from simapex import appunti as A, curve_ufficiali as cu, server
from tests.test_g01_appunti import Base2
from tests.test_r02_radio_veloce import google_finto

POS = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80]            # 8 curve «di Simapex» (non ufficiali)
POS6 = [0.05, 0.20, 0.40, 0.55, 0.70, 0.90]                         # 6 punti lenti come Monza
MONZA = "lmu_autodromo_nazionale_monza"


def nota(testo, pos, curve=POS, giro=3):
    st = {"collegato": True, "gioco": "lmu", "auto": "a", "pista": "p", "pos_norm": pos, "giri_completati": giro - 1,
          "giro_corrente_ms": 40000, "ultimo_giro_ms": 100000}
    return A.costruisci(testo, st, curve, ora=1000)


class TestCurvaDetta(unittest.TestCase):
    def test_numero_detto_vale(self):
        v = nota("frenare più tardi alla curva 5", 0.52)          # l'auto e' appena dopo la 5
        self.assertEqual((v["curva"], v["curva_num"], v["giro_intero"], v["da_chiarire"]), (5, "5", False, False))
        self.assertEqual(A.frase_conferma(v), "Segnato, curva 5.")
        self.assertEqual(A.scritta_conferma(v), "\U0001F4DD curva 5")

    def test_numero_a_parole(self):
        v = nota("più gas in uscita dalla curva sette", 0.72)
        self.assertEqual((v["curva"], v["curva_num"]), (7, "7"))

    def test_nessuna_curva_e_giro_intero_con_suggerimento(self):
        v = nota("tenere più ritmo in tutto il giro", 0.52)
        self.assertEqual((v["curva"], v["giro_intero"], v["curva_num"], v["da_chiarire"]), (None, True, None, False))
        self.assertEqual(v["curva_suggerita"], 5)                    # la curva appena passata, solo un suggerimento
        self.assertEqual(A.frase_conferma(v), "Segnato.")
        self.assertEqual(A.scritta_conferma(v), "\U0001F4DD giro intero")

    def test_giro_intero_senza_curva_vicina_niente_suggerimento(self):
        self.assertIsNone(nota("tenere più ritmo", 0.97)["curva_suggerita"])       # l'ultima curva e' a 0.17 di giro dietro: non e' «da poco»
        self.assertIsNone(nota("tenere più ritmo", None)["curva_suggerita"])

    def test_nota_detta_due_curve_dopo_torna(self):
        v = nota("curva 3 era troppo larga in uscita", 0.52)          # l'auto e' alla 5: due curve dopo
        self.assertEqual((v["curva"], v["da_chiarire"], v["curva_posizione"]), (3, False, None))

    def test_numero_sbagliato_si_salvano_tutti_e_due(self):
        v = nota("stacco troppo presto alla curva 1", 0.52)           # l'auto e' alla 5: 4 curve dopo
        self.assertEqual((v["curva"], v["da_chiarire"], v["curva_posizione"]), (1, True, 5))
        self.assertEqual(A.frase_conferma(v), "Segnato, curva 1.")      # si dice il numero capito, mai una domanda in pista

    def test_numero_che_non_esiste_si_chiarisce(self):
        v = nota("stacco troppo presto alla curva 15", 0.52)
        self.assertEqual((v["curva"], v["curva_num"], v["da_chiarire"], v["curva_posizione"]), (None, "15", True, 5))

    def test_la_curva_subito_davanti_torna(self):
        v = nota("frenare più tardi alla curva 6", 0.52)
        self.assertFalse(v["da_chiarire"])

    def test_senza_posizione_vale_il_numero_detto(self):
        v = nota("frenare più tardi alla curva 2", None)
        self.assertEqual((v["curva"], v["da_chiarire"]), (2, False))

    def test_a_cavallo_del_traguardo(self):
        v = nota("attenzione alla curva 8 in uscita", 0.02)             # appena passato il traguardo: l'8 e' due curve prima
        self.assertEqual((v["curva"], v["da_chiarire"]), (8, False))


class TestNomi(unittest.TestCase):
    def setUp(self):
        self.c = cu.abbina(MONZA, POS6)

    def test_nome_detto(self):
        v = nota("più gas in uscita dalla Variante Ascari", 0.92, self.c)
        self.assertEqual((v["curva"], v["curva_num"], v["curva_et"]), (5, "8-10", "8-10 Variante Ascari"))
        self.assertEqual(A.frase_conferma(v), "Segnato, curve 8-10.")

    def test_nome_con_numero_nel_nome(self):
        v = nota("frenare dopo il Lesmo 2", 0.72, self.c)
        self.assertEqual((v["curva"], v["curva_num"]), (4, "7"))

    def test_nome_ambiguo_prende_la_piu_vicina_dietro(self):
        v = nota("attenzione al Lesmo", 0.42, self.c)                  # appena passato il primo
        self.assertEqual(v["curva_num"], "6")
        v = nota("attenzione al Lesmo", 0.57, self.c)
        self.assertEqual(v["curva_num"], "7")

    def test_alboreto_senza_la_parola_curva(self):
        self.assertEqual(nota("più largo all'Alboreto", 0.02, self.c)["curva_num"], "11")

    def test_numero_ufficiale_dentro_un_gruppo(self):
        v = nota("sul cordolo della curva 9", 0.92, self.c)              # la 9 e' dentro «8-10»: Ascari
        self.assertEqual((v["curva"], v["curva_num"], v["da_chiarire"]), (5, "9", False))

    def test_curva_veloce_senza_punto_lento_vale_il_numero(self):
        v = nota("tenere il gas alla curva 3", 0.30, self.c)          # Biassono, non e' un punto lento di Simapex
        self.assertEqual((v["curva"], v["curva_num"], v["curva_et"], v["giro_intero"], v["da_chiarire"]), (None, "3", "3", False, False))

    def test_numero_oltre_il_totale_ufficiale(self):
        self.assertTrue(nota("alla curva 14 attenzione", 0.30, self.c)["da_chiarire"])


class TestGiro(unittest.TestCase):
    def test_tempo_di_quel_giro_si_aggancia_a_giro_finito(self):
        v = nota("tenere più ritmo", 0.52, giro=4)
        self.assertIsNone(v["tempo_giro_ms"])
        giri = [{"auto": "a", "pista": "p", "giro": 3, "ts": 995, "tempo_ms": 99000, "settori": [30000, 40000, 29000]},      # quello di prima: no
                {"auto": "a", "pista": "p", "giro": 4, "ts": 1030, "tempo_ms": 98500, "settori": [30100, 39000, 29400]},
                {"auto": "a", "pista": "p", "giro": 4, "ts": 90000, "tempo_ms": 90000},                                       # un altro giro 4 molto dopo: no
                {"auto": "altra", "pista": "p", "giro": 4, "ts": 1031, "tempo_ms": 1}]
        self.assertTrue(A.lega_giro(v, giri))
        self.assertEqual((v["tempo_giro_ms"], v["settori_ms"]), (98500, [30100, 39000, 29400]))

    def test_giro_non_finito_resta_vuoto(self):
        v = nota("tenere più ritmo", 0.52, giro=4)
        self.assertFalse(A.lega_giro(v, [{"auto": "a", "pista": "p", "giro": 3, "ts": 995, "tempo_ms": 99000}]))
        self.assertIsNone(v["tempo_giro_ms"])

    def test_archivio_completa_e_chiarisce(self):
        with tempfile.TemporaryDirectory() as d:
            a = A.Appunti(os.path.join(d, "appunti.json"))
            v = a.aggiungi(nota("stacco presto alla curva 1", 0.52, giro=2))
            self.assertTrue(v["da_chiarire"])
            self.assertEqual(a.completa([{"auto": "a", "pista": "p", "giro": 2, "ts": 1020, "tempo_ms": 97000}]), 1)
            self.assertEqual(a.completa([{"auto": "a", "pista": "p", "giro": 2, "ts": 1020, "tempo_ms": 97000}]), 0)
            self.assertEqual(a.elenco()[0]["tempo_giro_ms"], 97000)
            self.assertTrue(a.chiarisci(v["id"], "posizione"))
            x = a.elenco()[0]
            self.assertEqual((x["curva"], x["curva_num"], x["da_chiarire"], x["curva_scartata"]), (5, "5", False, "1"))
            self.assertFalse(a.chiarisci(v["id"], "detta"))


class TestPercorso(Base2):
    """Dal tasto radio al file: lo stato del gioco e' quello di Base2 (pos 0.31, giro 4, curve 0.10 0.30 0.55 0.80)."""
    def test_numero_detto_a_voce_conferma_con_il_numero(self):
        self.srv = google_finto(0.05, "appunto|appunto: frenare più tardi alla curva 2")
        ev, _ = self.corri2()
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato, curva 2."])
        (v,) = self.salvati()
        self.assertEqual((v["curva"], v["giro"], v["giro_intero"], v["da_chiarire"]), (2, 4, False, False))

    def test_nessuna_curva_dice_solo_segnato(self):
        self.srv = google_finto(0.05, "appunto|appunto: tenere la linea larga")
        ev, _ = self.corri2()
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato."])
        (v,) = self.salvati()
        self.assertTrue(v["giro_intero"])

    def test_muto_bip_e_scritta_sullo_schermo(self):
        server._regia.imposta_livello("muto")
        self.srv = google_finto(0.05, "appunto|appunto: frenare più tardi alla curva 2")
        ev, _ = self.corri2()
        self.assertIn({"appunto": {"conferma": "bip", "scritta": "\U0001F4DD curva 2"}}, ev)
        self.assertFalse(any("frase" in e for e in ev))

    def test_solo_appunti_bip_e_scritta_giro_intero(self):
        self.srv = google_finto(0.05, "appunto|appunto: più calma in tutto il giro")
        ev, _ = self.corri2(solo=True)
        self.assertIn({"appunto": {"conferma": "bip", "scritta": "\U0001F4DD giro intero"}}, ev)

    def test_numero_sbagliato_non_interrompe_e_resta_da_chiarire(self):
        self.srv = google_finto(0.05, "appunto|appunto: frenare più tardi alla curva 9")        # la pista ha 4 curve: la 9 non esiste
        ev, _ = self.corri2()
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato, curva 9."])
        (v,) = self.salvati()
        self.assertEqual((v["curva"], v["curva_num"], v["da_chiarire"], v["curva_posizione"]), (None, "9", True, 2))

    def test_il_tempo_del_giro_arriva_quando_il_giro_finisce(self):
        self.srv = google_finto(0.05, "appunto|appunto: tenere più ritmo")
        self.corri2()
        (v,) = self.salvati()
        self.assertIsNone(v["tempo_giro_ms"])
        giro = {"auto": "auto_x", "pista": "pista_y", "giro": 4, "ts": int(time.time()) + 20, "tempo_ms": 98000}
        with mock.patch.object(server, "registro_stile", lambda: mock.Mock(giri=[giro])):
            server.appunti_dati().completa(server.registro_stile().giri)
        self.assertEqual(self.salvati()[0]["tempo_giro_ms"], 98000)


class TestPagina(unittest.TestCase):
    def leggi(self, *p):
        with open(os.path.join(os.path.dirname(server.__file__), *p), encoding="utf-8") as f:
            return f.read()

    def test_scritta_piccola_per_3_secondi_senza_cambiare_schermata(self):
        a = self.leggi("web", "app.js")
        self.assertIn("window.scrittaNota=", a)
        self.assertIn("},3000)", a.split("window.scrittaNota=")[1])
        self.assertIn("ev.appunto.scritta", a)
        self.assertIn("scrittaNota", self.leggi("web", "silenzioso.js"))


if __name__ == "__main__":
    unittest.main()
