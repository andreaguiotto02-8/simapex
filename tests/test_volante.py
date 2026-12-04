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


class DaAssegnare(unittest.TestCase):
    def test_numeri_uguali_alla_mappa(self):
        for g, righe in enumerate(m.DA_ASSEGNARE):
            self.assertEqual(len({r[0] for r in righe}), len(righe))
            attesi = {f for tasti, *v in m.RIGHE if not v[g].startswith("Liberi") for f in tasti}
            self.assertEqual({r[2] for r in righe}, attesi)

    def test_spunte_separate_per_gioco(self):
        a = m.segna_assegnato(None, "ACC", "marcia_su", True)
        a = m.segna_assegnato(a, "F1 25", "drs", True)
        self.assertEqual(a, {"ACC": ["marcia_su"], "F1 25": ["drs"]})
        self.assertEqual(m.segna_assegnato(a, "ACC", "marcia_su", False)["ACC"], [])
        with self.assertRaises(ValueError):
            m.segna_assegnato(a, "ACC", "drs", True)


class Scorciatoie(unittest.TestCase):
    def test_tasto_singolo_una_volta_e_mai_con_ctrl(self):
        giu, finestra = set(), []
        s = scorciatoie.Scorciatoie(giu=lambda vk: vk in giu, finestra=finestra.append)
        giu.add(0x75)
        s.passo()
        s.passo()
        self.assertEqual((s.conta["mostra"], finestra), (1, ["alterna"]))
        giu.clear()
        s.passo()
        giu.update({0x11, 0x75})
        s.passo()
        self.assertEqual(s.conta["mostra"], 1)

    def test_spenta_col_gioco_e_f9_la_accende(self):
        giu, gioco = set(), [True]
        s = scorciatoie.Scorciatoie(giu=lambda vk: vk in giu, finestra=lambda m: None, gioco=lambda: gioco[0])

        def premi(vk):
            giu.add(vk)
            s.passo()
            giu.clear()
            s.passo()
        premi(0x75)
        self.assertEqual((s.attiva, s.conta["mostra"]), (False, 0))
        premi(0x78)
        premi(0x75)
        self.assertEqual((s.attiva, s.conta["mostra"]), (True, 1))
        premi(0x78)
        self.assertFalse(s.attiva)
        gioco[0] = False
        self.assertTrue(s.attiva)          # senza gioco torna accesa
        gioco[0] = True
        self.assertFalse(s.attiva)         # a ogni gioco aperto riparte spenta

    def test_radio_da_tastiera_e_dal_cerchio(self):
        giu, volante = {0x7A}, set()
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

    def test_figura_con_tutti_i_tasti(self):
        self.assertEqual(sorted(m.POSIZIONI), list(range(1, 18)))
        self.assertEqual((m.funzione(8, 0), m.funzione(10, 0), m.funzione(16, 2)),
                         ("Bilanciamento freni +", "Bilanciamento freni −", "Libero (per ora)"))

    def test_manopola_una_volta_senza_togliere_scelte(self):
        imp = {"tasti_azioni": {"voce": 22}}
        self.assertTrue(server.applica_manopola(imp))
        self.assertEqual(imp["tasti_azioni"], {"voce": 22, "indietro": 23})
        self.assertFalse(server.applica_manopola(imp))
        self.assertFalse(set(scorciatoie.MANOPOLA.values()) & m.OCCUPATI)
