# -*- coding: utf-8 -*-
"""g01c: numeri ufficiali delle curve (solo dove la fonte e' chiara e il conto torna), «non ufficiali» altrove."""
import json, os, tempfile, unittest
from simapex import circuito, curve_ufficiali as cu, prepost, scheda_pista, vista_pista, debriefing, appunti

MONZA = "lmu_autodromo_nazionale_monza"
POS6 = [0.1625, 0.3725, 0.4425, 0.4975, 0.6825, 0.89]


def _scrivi(percorso, d):
    with open(percorso, "w", encoding="utf-8") as f:
        json.dump(d, f)


def _traccia(posizioni, n=400):
    """Un disegno finto con un punto lento in ogni posizione (x, z su un cerchio)."""
    import math
    v = [230.0] * n
    for c in posizioni:
        i = int(c * n)
        for k in range(-14, 15):
            v[(i + k) % n] = min(v[(i + k) % n], 90 + abs(k) * 8)
    return {"x": [round(1000 * math.cos(2 * math.pi * i / n)) for i in range(n)], "z": [round(1000 * math.sin(2 * math.pi * i / n)) for i in range(n)],
            "v": v, "lunghezza_m": 5740}


class UfficialiTest(unittest.TestCase):
    def test_monza_con_il_conto_giusto(self):
        c = cu.abbina(MONZA, POS6)
        self.assertTrue(cu.e_ufficiale(c))
        self.assertEqual(cu.num(c, 3), "6 Lesmo 1")
        self.assertEqual(cu.cv(c, 3), "curva 6 Lesmo 1")
        self.assertEqual(cu.cv(c, 1), "curve 1-2 Prima Variante")
        self.assertEqual(cu.alla(c, 1), "alle curve 1-2 Prima Variante")
        self.assertEqual(cu.Alla(c, 4), "Alla curva 7 Lesmo 2")
        self.assertEqual(cu.numero(c, 5), "8-10")
        self.assertEqual(cu.etichette(c)[5], {"n": 6, "num": "11", "nome": "Curva Alboreto"})

    def test_se_il_conto_non_torna_restano_i_numeri_di_simapex(self):
        c = cu.abbina(MONZA, POS6[:5])
        self.assertFalse(cu.e_ufficiale(c))
        self.assertEqual(cu.cv(c, 3), "curva 3")
        self.assertIn("non ufficiali", cu.avviso(c))

    def test_pista_senza_fonte_chiara_non_e_ufficiale(self):
        for nome in ("misano", "laguna_seca", "catalunya", "lmu_fuji_speedway"):
            c = cu.abbina(nome, [0.1 * k for k in range(1, 8)])
            self.assertFalse(cu.e_ufficiale(c), nome)
            self.assertIn(nome, cu.NON_UFFICIALI)

    def test_g05_imola_spa_portimao(self):
        casi = {"lmu_autodromo_enzo_e_dino_ferrari": (7, "2-4 Variante Tamburello", "7 Tosa", "17-18 Rivazza"),
                "imola": (7, "2-4 Variante Tamburello", "7 Tosa", "17-18 Rivazza"),
                "lmu_circuit_de_spa_francorchamps": (8, "1 La Source", "8 Bruxelles", "18-19 Bus Stop"),
                "spa": (8, "1 La Source", "5-6 Les Combes", "18-19 Bus Stop"),
                "lmu_algarve_international_circuit": (8, "1", "5", "14")}
        for nome, (n, primo, secondo, ultimo) in casi.items():
            self.assertIn("http", cu.UFFICIALI[nome]["fonte"], nome)
            self.assertNotIn(nome, cu.NON_UFFICIALI)
            c = cu.abbina(nome, [0.1 * k for k in range(1, n + 1)])
            self.assertTrue(cu.e_ufficiale(c), nome)
            self.assertEqual(cu.num(c, 1), primo)
            self.assertEqual(cu.num(c, n), ultimo)
            self.assertEqual(cu.num(c, 3), secondo)
            self.assertFalse(cu.e_ufficiale(cu.abbina(nome, [0.1] * (n - 1))), nome)
        c = cu.abbina("imola", [0.1 * k for k in range(1, 8)])
        self.assertEqual(cu.cv(c, 4), "curve 9-10")
        self.assertEqual(cu.etichette(c)[3], {"n": 4, "num": "9-10", "nome": ""})

    def test_lista_semplice_funziona_come_prima(self):
        self.assertEqual(cu.cv([0.1, 0.2, 0.3], 2), "curva 2")
        self.assertEqual(cu.Alla(None, 4), "Alla curva 4")
        self.assertEqual(cu.num(None, 1), "1")

    def test_ogni_voce_ufficiale_ha_numero_e_fonte(self):
        for nome, d in cu.UFFICIALI.items():
            self.assertTrue(d["fonte"].startswith("Formula1.com") or "http" in d["fonte"], nome)
            self.assertTrue(d["voci"] and all(n for n, t in d["voci"]), nome)

    def test_carica_tracciato_da_monza(self):
        with tempfile.TemporaryDirectory() as cart:
            _scrivi(os.path.join(cart, MONZA + ".json"), _traccia(POS6))
            t = circuito.carica_tracciato(MONZA, cart)
            self.assertEqual(len(t["curve"]), 6)
            self.assertTrue(cu.e_ufficiale(t["curve"]))
            m = cu.mappa_piccola(t)
            self.assertTrue(m["ufficiale"] and m["et"][2]["num"] == "6" and len(m["x"]) <= 110)
            self.assertEqual(cu.per_json(t)["curve_et"][0]["num"], "1-2")
            _scrivi(os.path.join(cart, "imola.json"), _traccia(POS6[:4]))
            t2 = circuito.carica_tracciato("Imola", cart)
            self.assertFalse(cu.e_ufficiale(t2["curve"]))
            self.assertEqual(cu.mappa_piccola(t2)["et"][0]["num"], "1")

    def test_testi_con_i_numeri_ufficiali(self):
        with tempfile.TemporaryDirectory() as cart:
            _scrivi(os.path.join(cart, MONZA + ".json"), _traccia(POS6))
            t = circuito.carica_tracciato(MONZA, cart)
        passi = prepost.passi_pista(t)
        g = prepost.costruisci_giro(passi, None, "Monza")
        self.assertTrue(g["ufficiale"])
        self.assertTrue(g["passi"][2]["testo"].startswith("Curva 6 Lesmo 1,"))
        self.assertTrue(g["passi"][0]["testo"].startswith("Curve 1-2 Prima Variante,"))
        self.assertIn("numeri ufficiali", g["avviso"])
        self.assertEqual(g["passi"][2]["num"], "6")
        # senza numeri ufficiali: come prima, e lo dice
        t["curve"] = list(t["curve"])
        g2 = prepost.costruisci_giro(prepost.passi_pista(t), None, "Pista")
        self.assertFalse(g2["ufficiale"])
        self.assertTrue(g2["passi"][2]["testo"].startswith("Curva 3,"))
        self.assertIn("non ufficiali", g2["avviso"])
        # «Dove perdi» e giri sporchi
        c = t_curve = cu.abbina(MONZA, POS6)
        self.assertIn("curva 6 Lesmo 1", vista_pista.motivo({"valido": False, "sporco": True, "sporco_dove": {"limiti": 0.44}, "sporco_motivi": ["limiti_pista"]}, c))
        self.assertIn("alla curva 6 Lesmo 1", scheda_pista._frase_perdita(int(0.4425 * scheda_pista.SEGMENTI), 300, "gas", False, True, c))
        self.assertEqual(debriefing.segnalazioni_testo([{"k": "x", "n": 2, "testo": "sottosterzo", "curve": [3]}], c)[0]["testo"], "2 volte sottosterzo (curva 6 Lesmo 1)")
        self.assertEqual(debriefing.segnalazioni_testo([{"k": "x", "n": 2, "testo": "sottosterzo", "curve": [3]}])[0]["testo"], "2 volte sottosterzo (curva 3)")

    def test_appunto_ricorda_il_numero_ufficiale(self):
        c = cu.abbina(MONZA, POS6)
        st = {"collegato": True, "pos_norm": 0.45, "giri_completati": 2, "gioco": "lmu"}
        v = appunti.costruisci("appunto frena più tardi", st, c)
        self.assertEqual((v["curva"], v["giro_intero"]), (None, True))
        self.assertEqual((v["curva_suggerita"], v["curva_suggerita_et"]), (3, "6 Lesmo 1"))


if __name__ == "__main__":
    unittest.main()
