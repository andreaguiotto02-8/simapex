import tempfile
import unittest

from simapex import allenamento as A
from simapex import carriera as c

LMU = c.LMU


def giro(i, ts0=1000, **k):
    g = {"ts": ts0 + i * 120, "tempo_ms": 106000 + (i % 3) * 300, "auto": "lmu_ferrari_296_lmgt3_evo", "pista": "lmu_fuji_speedway", "sess": 0,
         "gioco": LMU, "classe": "LMGT3", "lung": 4500, "valido": True, "nome_pista": "Fuji Speedway", "usura": [1.0 + i, 1.0 + i, 1.0 + i, 1.0 + i],
         "frenate": [{"pos": p, "vin": 250, "vmin": 90, "gas": p + 0.05, "pattina": n == 1, "blocco": None} for n, p in enumerate((0.1, 0.4, 0.7))]}
    g.update(k)
    return g


def storico(n=12):
    return [giro(i) for i in range(n)]


class TestAllenamento(unittest.TestCase):
    def test_imparare_a_guidare_sceglie_il_sottotema_e_si_puo_cambiare(self):
        with tempfile.TemporaryDirectory() as d:
            e = A.scegli(d, LMU, "guida", storico(), adesso=5000, punto_debole="pattina")
            self.assertEqual((e["tema"], e["area"]), ("trazione", "Imparare a guidare"))
            self.assertEqual(A.per_telefono(d, LMU, storico())["area"], "Imparare a guidare")
            self.assertEqual(A.scegli(d, LMU, "guida", storico(), adesso=5100)["tema"], "frenata")      # senza punto debole: frenata
            e = A.scegli(d, LMU, "passo", storico(), adesso=5200)                                     # «adesso passo gara»
            self.assertEqual(e["tema"], "passo")
            self.assertNotIn("area", e)
            self.assertIsNone(A.per_telefono(d, LMU, storico())["area"])

    def test_ogni_tema_ha_un_esercizio_breve_e_misurabile(self):
        for e in A.proposte(LMU, storico()):
            self.assertLessEqual(e["minuti"], 12 if e["tema"] == "setup" else 10)
            self.assertGreaterEqual(e["minuti"], 5)
            self.assertTrue(e["fare"] and e["obiettivo"] and e["misura"])
            self.assertEqual(e["pista"], "lmu_fuji_speedway")
            self.assertIn(e["scheda"], A.SCHEDE)

    def test_senza_giri_basta_raccogliere_dati(self):
        for e in A.proposte(LMU, []):
            self.assertTrue(e["fare"])
        self.assertEqual(A.esercizio("frenata", LMU, [])["tipo"], "dati")

    def test_trazione_parte_da_cio_che_fa_oggi_e_non_chiede_zero(self):
        e = A.esercizio("trazione", LMU, storico())
        self.assertEqual(e["curva"], 2)                       # la staccata dove pattina (in ogni giro)
        self.assertGreater(e["target"], 0)
        self.assertLess(e["target"], e["base"])
        for gr in range(A.GR_MAX + 1):
            self.assertGreater(A.esercizio("trazione", LMU, storico(), gr)["target"], 0)

    def test_frenata_piu_tardi_di_pochi_metri(self):
        giri = [giro(i, frenate=[{"pos": 0.1 + 0.004, "vin": 250, "vmin": 90, "gas": 0.2, "pattina": False, "blocco": None}] * 1) for i in range(11)]
        giri.append(giro(11, tempo_ms=104000, frenate=[{"pos": 0.1 + 0.012, "vin": 250, "vmin": 90, "gas": 0.2, "pattina": False, "blocco": None}]))
        e = A.esercizio("frenata", LMU, giri)
        self.assertEqual(e["curva"], 1)
        self.assertIn(e["target"], (4, 5, 6, 8))

    def test_valuta_trazione_migliorata(self):
        prima = storico()
        e = A.esercizio("trazione", LMU, prima)
        dopo = [giro(20 + i, ts0=5000, frenate=[dict(f, pattina=False) for f in giro(0)["frenate"]]) for i in range(5)]
        r = A.valuta(e, dopo, prima)
        self.assertTrue(r["raggiunto"])
        self.assertTrue(r["migliorato"])
        self.assertTrue(r["consiglio"])                        # UN solo consiglio
        self.assertIsInstance(r["consiglio"], str)

    def test_valuta_non_raggiunto_non_e_un_fallimento_grave(self):
        prima = storico()
        e = A.esercizio("trazione", LMU, prima)
        r = A.valuta(e, [giro(30 + i, ts0=5000) for i in range(5)], prima)
        self.assertFalse(r["raggiunto"])
        self.assertTrue(r["lavorare"])
        self.assertIsNone(A.valuta(e, [giro(40)], prima))     # un giro solo non basta

    def test_passo_e_veloce_e_setup(self):
        prima = storico()
        r = A.valuta(A.esercizio("passo", LMU, prima), [giro(50 + i, ts0=7000, tempo_ms=106000) for i in range(5)], prima)
        self.assertTrue(r["raggiunto"])
        r = A.valuta(A.esercizio("setup", LMU, prima), [giro(60 + i, ts0=8000, tempo_ms=105000) for i in range(5)], prima)
        self.assertIn("Tienila", r["consiglio"])
        e = A.esercizio("veloce", LMU, prima)
        r = A.valuta(e, [giro(70 + i, ts0=9000, tempo_ms=105500) for i in range(4)], prima)
        self.assertIn("migliore", r["misura"])

    def test_pedali_dalle_tracce(self):
        brutta = {"f": [50] * 100 + [0] * 100, "g": [50] * 100 + [100] * 100}
        bella = {"f": [60] * 90 + [0] * 110, "g": [0] * 90 + [100] * 110}
        self.assertGreater(A.sovrapposizione(brutta), A.sovrapposizione(bella))
        e = A.esercizio("pedali", LMU, storico())
        r = A.valuta(e, [giro(80 + i, ts0=9000) for i in range(4)], storico(), [bella] * 4, [brutta] * 12)
        self.assertTrue(r["raggiunto"])

    def test_gradini_su_dopo_due_riusciti_e_giu_dopo_tre_falliti(self):
        with tempfile.TemporaryDirectory() as d:
            giri = storico()
            A.scegli(d, LMU, "trazione", giri, adesso=5000)
            bravo = lambda i0, t0: [giro(i0 + i, ts0=t0, frenate=[dict(f, pattina=False) for f in giro(0)["frenate"]]) for i in range(4)]
            giri = giri + bravo(100, 6000)
            r = A.controlla(d, LMU, giri)
            self.assertTrue(r["raggiunto"])
            self.assertEqual(A._leggi(d)[LMU]["gr"]["trazione"], 1)       # una volta sola: resta
            giri = giri + bravo(200, 9000)
            r = A.controlla(d, LMU, giri)
            self.assertEqual(A._leggi(d)[LMU]["gr"]["trazione"], 2)       # due: sale
            for n in range(4):
                giri = giri + [giro(300 + n * 10 + i, ts0=20000 + n * 2000) for i in range(4)]
                A.controlla(d, LMU, giri)
            self.assertEqual(A._leggi(d)[LMU]["gr"]["trazione"], 2)       # falliti: NON scende mai da solo (Otto, 14/12)

    def test_per_telefono_e_radio(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(A.per_radio(d, LMU))
            A.scegli(d, LMU, "frenata", storico(), adesso=5000)
            p = A.per_telefono(d, LMU, storico(), "pattina")
            self.assertEqual(p["scelta"], "frenata")
            self.assertEqual(p["temi"][0]["tema"], "trazione")            # il tema del punto debole in cima
            self.assertEqual(len(p["temi"]), 7)
            self.assertIn("ALLENAMENTO SCELTO", A.per_radio(d, LMU))
            self.assertIsNone(A.scegli(d, LMU, "inesistente", []))

    def test_schede_di_tre_righe(self):
        for k, s in A.SCHEDE.items():
            self.assertEqual(len(s["righe"]), 3, k)
            self.assertIn("<path", s["svg"])
        for t in A.TEMI:
            self.assertIn(t["scheda"], A.SCHEDE)


if __name__ == "__main__":
    unittest.main()
