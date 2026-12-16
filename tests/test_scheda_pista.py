# -*- coding: utf-8 -*-
"""q13: punti deboli di un'auto su una pista, scritti dallo script sui giri veri (testi corti, italiano semplice)."""
import unittest

from simapex import confronto, scheda_pista, tracce

N = tracce.N


def giro(tempo, perdita_ms=0, tratto=12, freno=0, gas=100, vmin=120):
    """Giro finto: tempo totale, con `perdita_ms` in più nel tratto dato."""
    per = N // tracce.SEGMENTI
    base = (tempo - perdita_ms) / float(N)
    t, acc = [0], 0.0
    for k in range(N):
        acc += base + (perdita_ms / float(per) if tratto * per <= k < (tratto + 1) * per else 0)
        t.append(round(acc))
    v = [200] * N
    f = [0] * N
    g = [100] * N
    if perdita_ms:
        for k in range(tratto * per, (tratto + 1) * per):
            v[k], f[k], g[k] = vmin, freno, gas
    else:
        for k in range(tratto * per, (tratto + 1) * per):
            v[k] = 140
    return {"tempo_ms": tempo, "ts": 1000, "t": t, "v": v, "f": f, "g": g}


class TestSchedaPista(unittest.TestCase):
    def test_pochi_giri_nessuna_frase(self):
        self.assertEqual(scheda_pista.deboli([giro(100000), giro(100500)]), [])

    def test_trova_il_tratto_dove_si_perde(self):
        giri = [giro(100000)] + [giro(100600, 600, tratto=22, gas=40, vmin=130) for _ in range(6)]
        frasi = scheda_pista.deboli(giri)
        self.assertTrue(frasi)
        self.assertIn("verso la fine", frasi[0])
        self.assertIn("gas", frasi[0])
        self.assertLessEqual(len(frasi), 4)
        self.assertTrue(all(len(x) < 220 for x in frasi))

    def test_costanza(self):
        giri = [giro(100000)] + [giro(100000 + 1000 * k) for k in range(1, 6)]
        self.assertTrue(any("giri puliti vanno da" in x for x in scheda_pista.deboli(giri)))

    def test_giri_sporchi_non_contano(self):
        giri = [giro(100000)] + [giro(100500) for _ in range(5)] + [giro(140000, 40000, tratto=3)]
        self.assertFalse(any("all'inizio" in x for x in scheda_pista.deboli(giri)))


class TestGommaNeiGiri(unittest.TestCase):
    def test_gomma_e_nome_auto_nei_giri_per_il_telefono(self):
        class Finta:
            def carica(self, auto, pista):
                g = giro(100000)
                g.update({"f": [0.0] * N, "g": [1.0] * N, "mc": "Soft", "ts": 5})
                return {"giri": [g], "migliore": g}
        d = confronto.giri_da_scegliere(Finta(), "a", "p", "ACC", None, "Ferrari 296 GT3")
        self.assertEqual(d["giri"][0]["mc"], "Soft")
        self.assertEqual(d["nome_auto"], "Ferrari 296 GT3")
        self.assertIn("deboli", d["scheda"])


if __name__ == "__main__":
    unittest.main()


class TestCurveNumerate(unittest.TestCase):
    """q28b: «alla curva 3» come sulla mappa, e la curva dove la velocita' minima cambia troppo da un giro all'altro."""

    def _giri(self):
        return [giro(100000)] + [giro(100600, 600, tratto=22, gas=40, vmin=130) for _ in range(6)]

    def test_dice_la_curva_se_c_e_la_mappa(self):
        curve = [0.2, 0.5, 0.89]          # la terza cade nel tratto 22 (0.88-0.92)
        frasi = scheda_pista.deboli(self._giri(), curve)
        self.assertIn("alla curva 3", frasi[0])
        self.assertNotIn("verso la fine", frasi[0])

    def test_senza_mappa_resta_la_frase_di_prima(self):
        self.assertIn("verso la fine", scheda_pista.deboli(self._giri())[0])

    def test_curva_dove_la_velocita_cambia(self):
        giri = [giro(100000 + 100 * k) for k in range(7)]
        per = N // tracce.SEGMENTI
        for k, g in enumerate(giri):                # curva a meta' giro: velocita' minima da 50 a 80 km/h
            for i in range(100 - 2, 100 + 3):
                g["v"][i] = 50 + 5 * k
        frasi = scheda_pista.deboli(giri, [0.5])
        self.assertTrue(any("Alla curva 1 la velocità più bassa cambia molto" in x for x in frasi), frasi)

    def test_un_errore_isolato_non_e_irregolarita(self):
        giri = [giro(100000 + 100 * k) for k in range(7)]
        for g in giri:
            for i in range(98, 103):
                g["v"][i] = 120
        for i in range(98, 103):
            giri[3]["v"][i] = 60            # un solo giro con un errore
        frasi = scheda_pista.deboli(giri, [0.5])
        self.assertFalse(any("cambia molto" in x for x in frasi))
