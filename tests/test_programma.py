import unittest

from simapex import programma


def _g(ts, t, bl=0, sess=0, auto="ferrari", pista="imola"):
    return {"ts": ts, "tempo_ms": t, "blocchi": [{"ruota": "ant_sx"}] * bl, "sess": sess, "auto": auto, "pista": pista}


def _uscita(ts0, tempi, sess=0):
    out, ts = [], ts0
    for t in tempi:
        ts += t // 1000
        out.append(_g(ts, t, sess=sess))
    return out


class TestProgramma(unittest.TestCase):
    def test_dividi_uscite_con_sosta_ai_box(self):
        a = _uscita(1000, [100000] * 4)
        b = _uscita(a[-1]["ts"] + 300, [99000] * 4)
        self.assertEqual([len(x) for x in programma.dividi_uscite(a + b)], [4, 4])
        self.assertEqual(len(programma.dividi_uscite(a)), 1)

    def test_tieni_se_la_modifica_e_piu_veloce(self):
        a = _uscita(1000, [100000, 100100, 100200, 100300])
        b = _uscita(a[-1]["ts"] + 300, [99000, 99100, 99200, 99300])
        q = [{"id": a[-1]["ts"] + 100, "auto": "ferrari", "pista": "imola", "modifiche": [{"parametro": "Ala posteriore", "click": -1}]}]
        r = programma.riepilogo(a + b, q)
        self.assertEqual(r["decisioni"][0]["verdetto"], "tieni")
        self.assertIn("Ala posteriore -1", r["decisioni"][0]["testo"])
        self.assertIn("(base)", r["uscite"][0])

    def test_annulla_se_piu_lento(self):
        a = _uscita(1000, [99000, 99100, 99200, 99300])
        b = _uscita(a[-1]["ts"] + 300, [100000, 100100, 100200, 100300])
        q = [{"id": a[-1]["ts"] + 100, "auto": "ferrari", "pista": "imola", "modifiche": [{"parametro": "Barra antirollio", "click": 2}]}]
        self.assertEqual(programma.riepilogo(a + b, q)["decisioni"][0]["verdetto"], "annulla")

    def test_modifica_di_altra_pista_ignorata(self):
        a = _uscita(1000, [99000] * 4)
        b = _uscita(a[-1]["ts"] + 300, [100000] * 4)
        q = [{"id": a[-1]["ts"] + 100, "auto": "ferrari", "pista": "monza", "modifiche": [{"parametro": "Ala", "click": 1}]}]
        r = programma.riepilogo(a + b, q)
        self.assertEqual(r["decisioni"], [])
        self.assertTrue(any("UNA cosa" in x for x in r["lezione"]))

    def test_piu_modifiche_insieme_segnalate(self):
        v = {"modifiche": [{"parametro": "Ala", "click": 1}, {"parametro": "Barra", "click": -1}]}
        self.assertIn("una alla volta", programma.descrivi_modifica(v))

    def test_programma_per_tipo(self):
        p = programma.programma("prove", "ACC", None, 2.5, 100000)
        self.assertEqual(len(p["uscite"]), 3)
        self.assertIn("base", p["uscite"][0]["nome"])
        self.assertIn("18 L", p["uscite"][0]["carburante"])
        q = programma.programma("qualifica", "ACC")
        self.assertIn("giro secco", q["nome_tipo"])
        g = programma.programma("gara", "F1 25", passo_ms=90000)
        self.assertIn("Passo da tenere", g["uscite"][0]["nota"])
        self.assertEqual(programma.tipo_da_numero("2"), "gara")
        self.assertEqual(programma.tipo_da_numero(""), "prove")

    def test_programma_riparte_dalla_decisione(self):
        ultimo = {"decisioni": [{"verdetto": "annulla", "testo": "x"}]}
        p = programma.programma("prove", "ACC", ultimo=ultimo, setup_pendente="Ala +1")
        self.assertIn("senza", p["uscite"][0]["nota"])
        self.assertIn("Ala +1", p["uscite"][1]["nota"])

    def test_rivalutazione_ogni_5_sessioni(self):
        self.assertEqual(programma.rivalutazione([_uscita(i * 10000, [100000] * 4) for i in range(3)])["tra"], 2)
        r5 = programma.rivalutazione([_uscita(i * 10000, [100000] * 4) for i in range(5)])
        self.assertIn("Punto di partenza", r5["righe"][0])
        s = [_uscita(i * 10000, [101000] * 4) for i in range(5)] + [_uscita(60000 + i * 10000, [100000] * 4) for i in range(5)]
        r10 = programma.rivalutazione(s)
        self.assertIn("migliorato", r10["righe"][0])
        self.assertEqual(r10["tra"], 5)

    def test_pochi_giri(self):
        self.assertIsNone(programma.riepilogo([_g(1, 100000)]))


if __name__ == "__main__":
    unittest.main()
