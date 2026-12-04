import tempfile
import unittest

from simapex import analisi, corso


def giro(ts, t=210000, pos=0.1, vmin=90, gas=0.12, pattina=False, blocco=None, **k):
    g = {"ts": ts, "tempo_ms": t, "auto": "lmu_499p", "pista": "lmu_le_mans", "sess": 0, "gioco": corso.GIOCO,
         "classe": "Hyper", "lung": 13626, "valido": True,
         "frenate": [{"pos": pos + i * 0.2, "vin": 300, "vmin": vmin, "gas": gas + i * 0.2, "pattina": pattina, "blocco": blocco} for i in range(3)]}
    g.update(k)
    return g


class TestCorso(unittest.TestCase):
    def test_lezione_misurata_e_segnata_a_mano(self):
        with tempfile.TemporaryDirectory() as d:
            giri = [giro(1000 + i * 220) for i in range(5)]
            self.assertTrue(corso.stato(d, giri)["superata"])
            s = corso.muovi(d, giri, "avanti", 0, adesso=5000)
            self.assertEqual(s["indice"], 1)
            self.assertTrue(s["lezioni"][0]["esito"]["misurata"])
            self.assertFalse(s["superata"])           # i giri vecchi non contano per la lezione nuova
            self.assertEqual(corso.muovi(d, giri, "avanti", 0)["indice"], 1)   # doppio tocco: non salta
            s = corso.muovi(d, giri, "avanti", 1)
            self.assertFalse(s["lezioni"][1]["esito"]["misurata"])
            self.assertEqual(corso.muovi(d, giri, "indietro", 2)["indice"], 1)

    def test_solo_hypercar_lmu(self):
        self.assertFalse(corso.hypercar(giro(1, classe="GT3")))
        self.assertFalse(corso.hypercar(giro(1, gioco="ACC")))

    def test_frenata_costante(self):
        buoni = [giro(i, pos=0.1 + 0.0003 * (i % 2)) for i in range(5)]
        sparsi = [giro(i, pos=0.1 + 0.004 * (i % 3)) for i in range(5)]
        self.assertTrue(corso.valuta("frenata", buoni)[0])
        self.assertFalse(corso.valuta("frenata", sparsi)[0])

    def test_tutte_le_lezioni_rispondono(self):
        giri = [giro(i, carburante=80 - i * 3, temp=[80, 81, 79, 80]) for i in range(10)]
        for l in corso.LEZIONI:
            ok, frase = corso.valuta(l["id"], giri)
            self.assertTrue(ok and frase, (l["id"], frase))

    def test_commento_con_contesto(self):
        with tempfile.TemporaryDirectory() as d:
            v = corso.aggiungi_commento(d, "sottosterzo", {"setup": "Base", "sessione": 3, "pista": "Le Mans"})
            self.assertEqual((v["setup"], v["sessione"], v["pista"]), ("Base", "3", "Le Mans"))
            self.assertIsNone(corso.aggiungi_commento(d, "  ", {}))


class TestAnalisi(unittest.TestCase):
    def test_frenata_troppo_presto_in_metri(self):
        p = analisi.problemi(giro(2, pos=0.099), giro(1, pos=0.1))
        self.assertIn("troppo presto", p[0]["testo"])
        self.assertIn("15 metri", p[0]["testo"])

    def test_senza_dati_tace(self):
        self.assertEqual(analisi.problemi(giro(2, pos=0.05, lung=None), giro(1, lung=None)), [])
        self.assertEqual(analisi.problemi(giro(2), None), [])
        self.assertEqual(analisi.riassunto([giro(1)]), [])

    def test_riassunto_tre_punti(self):
        r = analisi.riassunto([giro(1)] + [giro(i, t=212000, pos=0.098, pattina=True) for i in range(2, 6)])
        self.assertEqual(len(r), 3)

    def test_giro_registrato(self):
        with tempfile.TemporaryDirectory() as d:
            a = analisi.Analisi(d)
            base = {"collegato": True, "auto": "a", "pista": "p", "sessione": 0, "stato_codice": 2, "giri_completati": 0,
                    "vel_ruote": [100, 100, 100, 100], "gioco": corso.GIOCO}
            a.alimenta(dict(base, pos_norm=0.99, velocita=200))
            for giro_n in (1, 2):
                for i in range(1000):
                    p = i / 1000.0
                    frena = 0.3 <= p < 0.32
                    v = 300 - 200 * (p - 0.3) / 0.02 if frena else 100 if 0.32 <= p < 0.34 else 300
                    a.alimenta(dict(base, giri_completati=giro_n, pos_norm=p, velocita=v, freno=0.9 if frena else 0,
                                    acceleratore=0 if 0.3 <= p < 0.33 else 1), 5000)
            a.alimenta(dict(base, giri_completati=3, pos_norm=0.0, velocita=300, ultimo_giro_ms=90000), 5000)
            self.assertEqual(len(a.giri), 1)
            f = a.giri[0]["frenate"]
            self.assertEqual(len(f), 1)
            self.assertAlmostEqual(f[0]["pos"], 0.3, 2)


if __name__ == "__main__":
    unittest.main()
