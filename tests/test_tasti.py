# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import threading
import unittest

from simapex import mappa_volante, ptt, registro_tasti, scorciatoie, volante_raw


class Volante(unittest.TestCase):
    def test_pulsanti_uniti_e_tolti(self):
        s = volante_raw.Stato()
        s.aggiorna(1, [3, 6])
        s.aggiorna(2, [])
        self.assertEqual(s.premuti(), {3, 6})
        s.togli(1)
        self.assertEqual(s.premuti(), set())

    def test_cerchio_fa_radio_anche_con_un_altro_tasto_scelto(self):
        visti = []
        p = ptt.Ptt(1163, pulsanti=lambda: {mappa_volante.RADIO}, fisso=mappa_volante.RADIO)
        p.visto = visti.append
        p.passo()
        p.passo()
        self.assertEqual((p.premuto, visti), (True, [mappa_volante.RADIO]))

    @unittest.skipUnless(sys.platform.startswith("win"), "solo Windows")
    def test_ascolto_di_windows_parte(self):
        pronto = threading.Event()
        s = volante_raw.Stato()
        attivo = []
        originale = pronto.set
        pronto.set = lambda: (attivo.append(s.attivo), originale())
        volante_raw.avvia(s, pronto)
        self.assertTrue(pronto.wait(10))
        self.assertEqual((attivo[0], s.errore), (True, None))


class Registro(unittest.TestCase):
    def test_ultimo_tasto_e_riga(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1000.0]
            r = registro_tasti.Registro(lambda: os.path.join(d, "tasti.log"), gioco=lambda: "ACC",
                                        finestra=lambda: ("gioco.exe", False), ora=lambda: t[0])
            r.tasto("volante", 3, registro_tasti.nome_volante(3))
            t[0] += 2
            u = r.riepilogo()
            self.assertEqual((u["ultimo"], u["volante"]["secondi"], u["volante"]["testo"]), ("volante", 2, "tasto 5 · Cerchio"))
            self.assertIn("sorgente=volante | codice=3", r.coda()[-1])

    def test_gioco_amministratore_avvisa(self):
        with tempfile.TemporaryDirectory() as d:
            r = registro_tasti.Registro(lambda: os.path.join(d, "tasti.log"), finestra=lambda: ("F1_25.exe", True))
            r.controlla_primo_piano({"f1_25.exe"}, False)
            self.assertIn("amministratore", r.riepilogo()["avviso_admin"])
            r.controlla_primo_piano({"f1_25.exe"}, True)
            self.assertEqual(r.riepilogo()["avviso_admin"], "")

    @unittest.skipUnless(sys.platform.startswith("win"), "solo Windows")
    def test_finestra_attiva_non_si_rompe(self):
        nome, alto = registro_tasti.finestra_attiva()
        self.assertIsInstance(nome, str)
        self.assertIn(alto, (True, False, None))

    def test_tasti_spenti_annotati_ma_senza_effetto(self):
        giu, visti = set(), []
        s = scorciatoie.Scorciatoie(giu=lambda vk: vk in giu, finestra=lambda m: None, gioco=lambda: True)
        s.visto = lambda vk, nome, acceso: visti.append((nome, acceso))
        giu.add(0x75)
        s.passo()
        s.passo()
        self.assertEqual((visti, s.conta["mostra"]), ([("F6", False)], 0))


if __name__ == "__main__":
    unittest.main()
