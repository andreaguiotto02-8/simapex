# -*- coding: utf-8 -*-
import unittest

from simapex import ptt, radio, scorciatoie


class Maiusc(unittest.TestCase):
    def setUp(self):
        self.giu, self.t = set(), [0.0]
        self.s = scorciatoie.Scorciatoie(giu=lambda vk: vk in self.giu, finestra=lambda m: None, gioco=lambda: True, ora=lambda: self.t[0])

    def stato(self, *tasti, dopo=0.1):
        self.t[0] += dopo
        self.giu.clear()
        self.giu.update(tasti)
        self.s.passo()

    def test_tocco_da_solo_accende_e_spegne(self):
        self.stato(0x10, 0xA0)
        self.stato()
        self.assertEqual((self.s.attiva, self.s.conta["tastiera"]), (True, 1))
        self.stato(0x10, 0xA1)
        self.stato()
        self.assertEqual((self.s.attiva, self.s.conta["tastiera"]), (False, 2))

    def test_con_altro_tasto_o_tenuto_non_conta(self):
        for sequenza in ([(0x10,), (0x10, 0x41), (0x10,)], [(0x41,), (0x10, 0x41), (0x10,)], [(0x10,), (0x10, 0x01)]):
            for tasti in sequenza:
                self.stato(*tasti)
            self.stato()
        self.stato(0x10)
        self.stato(0x10, dopo=1.0)
        self.stato()
        self.assertEqual((self.s.attiva, self.s.conta["tastiera"]), (False, 0))

    def test_f11_a_tasti_spenti_avvisa_una_volta(self):
        detti = []
        self.s.parla_spenta = lambda: detti.append(1)
        self.stato(0x7A)
        self.stato(0x7A)
        self.assertEqual((detti, self.s.parla), ([1], False))


class Radio(unittest.TestCase):
    def nuova(self, guasto=None):
        self.log, self.suoni, self.scritte, self.dopo = [], [], [], []
        return radio.Radio(log=self.log.append, microfono=lambda: (guasto, "ingressi: x"), suono=self.suoni.append,
                           scritta=lambda t, s=0: self.scritte.append(t), subito=lambda f: self.dopo.append(f))

    def esegui(self):
        self.dopo.pop(0)()

    def test_suono_quando_la_finestra_ascolta(self):
        r = self.nuova()
        r.premuto()
        self.esegui()
        self.assertEqual(r.n, 1)
        r.esito("ascolto")
        self.dopo.pop()()
        self.assertEqual((self.suoni, self.scritte), (["ascolto"], ["SIMAPEX TI ASCOLTA"]))

    def test_microfono_assente(self):
        r = self.nuova("nessuno")
        r.premuto()
        self.esegui()
        self.assertEqual((r.n, self.suoni, self.scritte), (0, ["guasto"], ["MICROFONO NON TROVATO"]))
        self.assertIn("Microfono non trovato", self.log[-1])

    def test_finestra_muta(self):
        r = self.nuova()
        vecchia, radio.ATTESA_FINESTRA = radio.ATTESA_FINESTRA, 0
        try:
            r.premuto()
            self.esegui()
            self.esegui()
        finally:
            radio.ATTESA_FINESTRA = vecchia
        self.assertIn("non_parte", self.log[-1])

    def test_una_chiamata_per_pressione(self):
        volte, premuti = [], iter([{3}, {3}, set(), {3}])
        p = ptt.Ptt(3, pulsanti=lambda: next(premuti))
        p.alla_pressione = lambda: volte.append(1)
        for _ in range(4):
            p.passo()
        self.assertEqual(len(volte), 2)


if __name__ == "__main__":
    unittest.main()
