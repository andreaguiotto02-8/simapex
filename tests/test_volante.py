import unittest

from simapex import mappa_volante as m
from simapex import ptt, server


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
