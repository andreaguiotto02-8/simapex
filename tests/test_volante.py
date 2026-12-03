import unittest

from simapex import mappa_volante as m
from simapex import ptt, scorciatoie, server


class Volante(unittest.TestCase):
    def test_mappa_completa_e_radio(self):
        usati = [f for riga in m.RIGHE for f in riga[0]]
        self.assertEqual(sorted(usati), list(range(1, 18)))
        self.assertEqual(m.RADIO, 3)
        self.assertEqual(m.nome_windows(3), "tasto 5 · Cerchio")

    def test_impostazioni_aggiornate_una_volta(self):
        imp = {"ptt_tasto": 25, "tasti_azioni": {"avanti": 20, "voce": 22}}
        self.assertTrue(server.applica_mappa_volante(imp))
        self.assertEqual((imp["ptt_tasto"], imp["tasti_azioni"]), (3, {"voce": 22}))
        imp["ptt_tasto"] = 1120                          # una scelta fatta dopo resta
        self.assertFalse(server.applica_mappa_volante(imp))
        self.assertEqual(imp["ptt_tasto"], 1120)

    def test_tasti_dei_giochi_non_assegnabili(self):
        premuti = iter([{20}, set(), {22}])
        p = ptt.Ptt(3, pulsanti=lambda: next(premuti), riservati=m.OCCUPATI)
        p.assegna = "avanti"
        for _ in range(3):
            p.passo()
        self.assertEqual(p.azioni, {"avanti": 22})


class Scorciatoie(unittest.TestCase):
    def test_solo_con_ctrl_alt_e_una_volta_per_pressione(self):
        giu, finestra = set(), []
        s = scorciatoie.Scorciatoie(giu=lambda vk: vk in giu, finestra=finestra.append)
        giu.add(0x53)                                    # la sola S non fa niente
        s.passo()
        self.assertEqual((s.conta["mostra"], finestra), (0, []))
        giu.update({0x11, 0x12})
        s.passo()
        s.passo()
        self.assertEqual((s.conta["mostra"], finestra), (1, ["alterna"]))

    def test_radio_da_tastiera_e_dal_cerchio(self):
        giu, volante = {0x11, 0x12, 0x50}, set()
        s = scorciatoie.Scorciatoie(giu=lambda vk: vk in giu)
        p = ptt.Ptt(m.RADIO, pulsanti=lambda: set(volante))
        p.extra = lambda: s.parla
        s.passo()
        p.passo()
        self.assertTrue(p.premuto)
        giu.clear()
        s.passo()
        p.passo()
        self.assertFalse(p.premuto)
        volante.add(3)
        p.passo()
        self.assertTrue(p.premuto)

    def test_manopola_una_volta_senza_togliere_scelte(self):
        imp = {"tasti_azioni": {"voce": 22}}
        self.assertTrue(server.applica_manopola(imp))
        self.assertEqual(imp["tasti_azioni"], {"voce": 22, "indietro": 23})
        self.assertFalse(server.applica_manopola(imp))
        self.assertFalse(set(scorciatoie.MANOPOLA.values()) & m.OCCUPATI)
