# -*- coding: utf-8 -*-
"""Piste divise per classe di auto (0.75): regole della classe, assegnazione dei giri salvati, pacchetto per il telefono."""
import json
import os
import tempfile
import time
import unittest

from simapex import classi, giochi, telefono, consulta


class Regole(unittest.TestCase):
    def c(self, **k):
        return classi.sicura(k)

    def test_dati_veri_di_otto(self):
        # le auto viste nei dati dell'8/12
        self.assertEqual(self.c(auto="lmu_ferrari_499p", pista="lmu_monza"), ("Hypercar", True))
        self.assertEqual(self.c(auto="lmu_ferrari_296_lmgt3_evo", pista="lmu_monza"), ("LMGT3", True))
        self.assertEqual(self.c(auto="ferrari_296_gt3", pista="Imola"), ("GT3", True))
        self.assertEqual(self.c(auto="bmw_m4_gt4", pista="Laguna_Seca"), ("GT4", True))
        self.assertEqual(self.c(auto="f1_mercedes", pista="catalunya"), ("F1 25", True))

    def test_classe_letta_dal_gioco_vince(self):
        self.assertEqual(self.c(auto="lmu_qualcosa", gioco="Le Mans Ultimate", classe="Hyper")[0], "Hypercar")
        self.assertEqual(self.c(auto="lmu_qualcosa", gioco="Le Mans Ultimate", classe="LMP2_ELMS")[0], "LMP2")
        self.assertEqual(self.c(auto="lmu_qualcosa", gioco="Le Mans Ultimate", classe="GT3")[0], "LMGT3")
        self.assertEqual(self.c(auto="f1_mercedes", classe="F1 26")[0], "F1 26")

    def test_acc(self):
        for a, k in (("porsche_992_gt3_cup", "Cup e trofei"), ("lamborghini_huracan_st_evo2", "Cup e trofei"), ("ferrari_488_challenge_evo", "Cup e trofei"),
                     ("audi_r8_lms_gt2", "GT2"), ("bmw_m2_cs_racing", "TCX"), ("audi_r8_lms_evo_ii", "GT3"), ("jaguar_g3", "GT3"),
                     ("aston_martin_vantage_gt4", "GT4")):
            self.assertEqual(self.c(auto=a, pista="Spa")[0], k, a)

    def test_se_dubbio_altre(self):
        self.assertEqual(self.c(auto="lmu_auto", pista="lmu_spa"), ("Altre", False))
        self.assertEqual(self.c(auto="f1_team_12", pista="monza"), ("Altre", False))
        self.assertEqual(self.c(auto="macchina_strana", pista="Spa"), ("Altre", False))

    def test_ordine(self):
        self.assertEqual(classi.ordine("LMU")[0], "Hypercar")
        self.assertEqual(classi.ordine("F1 25"), ["F1 25", "F1 26", "Altre"])


class Migrazione(unittest.TestCase):
    def test_copia_prima_poi_solo_aggiunte(self):
        with tempfile.TemporaryDirectory() as c:
            giri = [{"auto": "lmu_ferrari_499p", "pista": "lmu_monza", "tempo_ms": 110000, "ts": 1},
                    {"auto": "lmu_auto", "pista": "lmu_spa", "tempo_ms": 130000, "ts": 2},
                    {"auto": "ferrari_296_gt3", "pista": "Imola", "tempo_ms": 100000, "ts": 3, "classe": "GT3"}]
            p = os.path.join(c, "stile.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(giri, f)
            r = classi.migra(c, "0.75.0")
            with open(os.path.join(c, classi.COPIA, "stile.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), giri)          # copia di sicurezza identica
            with open(p, encoding="utf-8") as f:
                dopo = json.load(f)
            self.assertEqual(len(dopo), 3)                     # nessun giro perso
            self.assertEqual(dopo[0]["classe"], "Hypercar")
            self.assertNotIn("classe", dopo[1])                # incerto: resta com'era, si vede in «Altre»
            self.assertEqual(r["assegnati"], 1)
            self.assertEqual(r["giri_altre"], 1)
            self.assertIn("Altre", classi.nota_novita(c))
            self.assertEqual(classi.migra(c, "0.75.1")["versione"], "0.75.0")   # una volta sola
            classi.segna_vista(c)
            self.assertEqual(classi.nota_novita(c), "")

    def test_senza_dati(self):
        with tempfile.TemporaryDirectory() as c:
            r = classi.migra(c)
            self.assertEqual(r["assegnati"], 0)
            self.assertEqual(classi.nota_novita(c), "")


class Pacchetti(unittest.TestCase):
    def test_telefono_classe_sessioni_punti_deboli(self):
        with tempfile.TemporaryDirectory() as c:
            t0 = time.time() - 5 * 86400
            giri = []
            for s, base in ((0, t0), (2, t0 + 3 * 3600)):           # due sessioni (pausa di 3 ore)
                for i in range(6):
                    giri.append({"auto": "lmu_ferrari_499p", "pista": "lmu_monza", "gioco": "Le Mans Ultimate", "sess": s, "tempo_ms": 110000 + i * 400,
                                 "ts": base + i * 110, "blocchi": [{"ruota": "ant_sx", "pos": 0.5}]})
            d = telefono.costruisci(c, giri, "0.75.0")
            v = d["piste"][0]
            self.assertEqual(v["classe"], "Hypercar")
            self.assertEqual([x["tipo"] for x in v["sessioni"]], ["Gara", "Prove"])
            self.assertEqual(v["sessioni"][0]["giri"], 6)
            self.assertTrue(any("bloccaggi" in x and "anteriore sinistra" in x for x in v["deboli"]))
            self.assertTrue(v["note"])
            json.dumps(d)

    def test_consulta_porta_la_classe(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as c, mock.patch.object(consulta, "_confronti_pronti", lambda *a: []):
            d = consulta.costruisci(None, [{"auto": "bmw_m4_gt4", "pista": "Spa", "tempo_ms": 100000, "ts": 1}], c)
        self.assertEqual(d["piste"][0]["classe"], "GT4")


class F1Formato(unittest.TestCase):
    def test_f1_26_dal_formato(self):
        from simapex import f1
        r = f1.LettoreF1.__new__(f1.LettoreF1) if hasattr(f1, "LettoreF1") else None
        if r is None:
            self.skipTest("lettore F1 con altro nome")
        r.formato = (2026, 26)
        self.assertEqual(r.classe(), "F1 26")
        r.formato = (2025, 25)
        self.assertEqual(r.classe(), "F1 25")
        r.formato = None
        self.assertEqual(r.classe(), "F1 25")


if __name__ == "__main__":
    unittest.main()
