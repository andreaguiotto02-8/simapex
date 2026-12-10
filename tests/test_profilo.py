# -*- coding: utf-8 -*-
"""q05: profilo pilota uguale per tutti i giochi, con numeri veri e senza contare due volte lo stesso giro."""
import json
import os
import tempfile
import time
import unittest

from simapex import carriera, consulta, profilo

T0 = int(time.mktime((2026, 12, 8, 21, 0, 0, 0, 0, -1)))     # 08/12 sera


def giro(i, gioco="Le Mans Ultimate", auto="lmu_ferrari_296_lmgt3", pista="lmu_autodromo_nazionale_monza", ms=95000, ts=None,
         valido=True, blocco=None, sess=0):
    return {"ts": ts or T0 + i * 100, "gioco": gioco, "auto": auto, "pista": pista, "sess": sess, "tempo_ms": ms, "valido": valido,
            "lung": 5793, "temp": [80, 82, 85, 84], "carburante": 50 - i,
            "frenate": [{"pos": 0.1, "vin": 300, "vmin": 90, "gas": 0.15, "pattina": False, "blocco": blocco}]}


class TestProfilo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_vuoto(self):
        p = profilo.aggiorna(self.c, [], [])
        self.assertEqual(p["totali"]["giri"], 0)
        self.assertEqual(p["dal"], "")
        self.assertEqual(p["tre"][0]["v"], "Ancora nessuna")
        self.assertEqual(p["livello"], 3)
        self.assertEqual(p["livello_max"], 12)

    def test_totali_e_niente_doppioni(self):
        coach = [giro(i, ms=95000 + i * 100) for i in range(6)]
        # lo stesso giro nel registro dello stile (1 secondo dopo) + un giro che c'è solo lì
        stile = [dict(coach[0], ts=coach[0]["ts"] + 1), {"ts": T0 + 50000, "gioco": "ACC", "auto": "ferrari_296_gt3", "pista": "monza", "tempo_ms": 108000}]
        p = profilo.aggiorna(self.c, coach, stile, lunghezza=lambda x: 5793 if x == "monza" else None)
        self.assertEqual(p["totali"]["giri"], 7)
        self.assertEqual(p["totali"]["km"], round(7 * 5793 / 1000.0))
        self.assertEqual(p["totali"]["sessioni"], 2)
        self.assertEqual(p["dal"], "08/12/2026")
        # di nuovo con gli stessi giri: non cambia niente (ogni giro una volta sola)
        p2 = profilo.aggiorna(self.c, coach, stile)
        self.assertEqual(p2["totali"]["giri"], 7)
        # i giri vecchi spariscono dai file (ne restano 300): i totali restano
        p3 = profilo.aggiorna(self.c, coach[-1:] + [giro(7, ms=94000, ts=T0 + 60000)], [])
        self.assertEqual(p3["totali"]["giri"], 8)
        per = {x["breve"]: x["giri"] for x in p3["per_gioco"]}
        self.assertEqual(per, {"LMU": 7, "ACC": 1})

    def test_serie_e_curiosi(self):
        coach = [giro(i, ms=95000 + (i % 3) * 200) for i in range(5)] + [giro(5, blocco=0)] + [giro(6 + i, ms=95100) for i in range(2)]
        p = profilo.aggiorna(self.c, coach, [])
        titoli = {x["t"]: x["v"] for x in p["curiosi"]}
        self.assertIn("5 di fila", titoli["Serie di giri puliti"])
        self.assertIn("Monza", titoli["Pista più guidata"])
        self.assertIn("LMGT3", titoli["Auto preferita"])
        self.assertTrue(titoli["Giro più veloce in LMU"].startswith("1:35.000"))
        self.assertLessEqual(len(p["curiosi"]), 8)

    def test_stile_dal_profilo_carriera(self):
        s = carriera.carica(self.c)
        s["pilota"] = {"sessioni": [{"gioco": "ACC", "ts": T0, "giri": 10, "tipi": {"blocco": 6, "pattina": 1}, "costanza": 0.9},
                                    {"gioco": "F1 25", "ts": T0 + 9000, "giri": 10, "tipi": {"blocco": 5}, "costanza": 0.7}]}
        s["profilo"] = {"minuti": "90", "obiettivo": "Gare vere online"}
        coach = [giro(i) for i in range(4)]
        stile = [{"ts": T0 + i, "auto": "x", "pista": "y", "tempo_ms": 1, "nervosismo_gas": 0.03, "nervosismo_sterzo": 0.017} for i in range(5)]
        p = profilo.costruisci(profilo.leggi(self.c), s, profilo.unisci(coach, []), profilo.medie_stile(stile))
        nomi = {b["k"]: b for b in p["stile"]}
        self.assertLess(nomi["frenata"]["p"], nomi["uscita"]["p"])
        self.assertEqual(nomi["gomme"]["p"], 100)
        self.assertEqual(p["aggressivita"]["parola"], "Decisa")
        self.assertIn("frenata (ruote bloccate)", p["errori"])
        self.assertTrue(p["debole"]["nome"].startswith("Frenata"))
        self.assertTrue(any("90 minuti" in x for x in p["ingegnere"]))
        self.assertTrue(2 <= len(p["ingegnere"]) <= 4)
        for b in p["stile"]:
            self.assertTrue(0 <= b["p"] <= 100)

    def test_giorni_di_fila(self):
        g = {"2026-12-06": {}, "2026-12-07": {}, "2026-12-08": {}, "2026-12-01": {}, "2026-12-02": {}}
        adesso = time.mktime((2026, 12, 9, 10, 0, 0, 0, 0, -1))
        self.assertEqual(profilo._giorni_di_fila(g, adesso), (3, 3))
        adesso = time.mktime((2026, 12, 12, 10, 0, 0, 0, 0, -1))
        self.assertEqual(profilo._giorni_di_fila(g, adesso), (0, 3))

    def test_nel_pacchetto_e_stabile(self):
        """Il profilo va nel pacchetto per il telefono e non cambia da solo (sennò si rimanda ogni 30 secondi)."""
        coach = [giro(i) for i in range(4)]
        a = profilo.aggiorna(self.c, coach, [])
        b = profilo.aggiorna(self.c, coach, [])
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        d = consulta.costruisci(None, [], self.c, profilo=a)
        self.assertEqual(d["profilo"]["totali"]["giri"], 4)
        self.assertTrue(os.path.exists(os.path.join(self.c, profilo.FILE)))


if __name__ == "__main__":
    unittest.main()
