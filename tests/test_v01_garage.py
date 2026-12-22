"""v01 Garage: campo visivo, guida G29, storico nel Garage. Il JavaScript (PC e telefono) è confrontato con la formula Python."""
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from simapex import garage, squadra

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node") or r"C:\Users\andre\AppData\Local\Programs\nodejs\node.exe"


class TestFov(unittest.TestCase):
    def test_monitor_27_16_9_a_70_cm(self):
        r = garage.calcola(27, "16:9", 70, 1)
        # 27" 16:9 = 59.8 x 33.6 cm; 2*atan(33.6/140) = 27.0 gradi verticali; 2*atan(59.8/140) = 46.2 orizzontali
        self.assertAlmostEqual(r["schermo_cm"][0], 59.8, 1)
        self.assertAlmostEqual(r["schermo_cm"][1], 33.6, 1)
        self.assertAlmostEqual(r["verticale"], 27.0, 1)
        self.assertAlmostEqual(r["orizzontale"], 46.2, 1)
        self.assertEqual(r["giochi"]["LMU"]["valore"], 27)
        self.assertEqual(r["giochi"]["ACC"]["valore"], 27)
        self.assertIn("verticali", r["giochi"]["LMU"]["unita"])

    def test_f1_e_la_scala_del_gioco_non_i_gradi(self):
        r = garage.calcola(27, "16:9", 70, 1)
        # (46.2 - 77) / 2 = -15.4 -> -15
        self.assertEqual(r["giochi"]["F1"]["valore"], -15)
        self.assertTrue(any("comunità" in n for n in r["giochi"]["F1"]["note"]))

    def test_tre_schermi_orizzontale_per_tre_verticale_di_uno(self):
        uno, tre = garage.calcola(27, "16:9", 70, 1), garage.calcola(27, "16:9", 70, 3)
        self.assertAlmostEqual(tre["orizzontale"], uno["orizzontale"] * 3, delta=0.2)
        self.assertEqual(tre["verticale"], uno["verticale"])
        self.assertEqual(tre["giochi"]["F1"]["valore"], 20)          # 139.5° -> oltre il cursore: limite
        self.assertTrue(any("fuori scala" in n for n in tre["giochi"]["F1"]["note"]))

    def test_piu_vicino_piu_angolo(self):
        self.assertGreater(garage.calcola(27, "16:9", 50, 1)["verticale"], garage.calcola(27, "16:9", 90, 1)["verticale"])

    def test_limiti_dei_cursori(self):
        r = garage.calcola(100, "16:9", 20, 1)
        self.assertEqual(r["giochi"]["LMU"]["valore"], garage.LMU_MAX)
        self.assertLessEqual(r["giochi"]["ACC"]["valore"], garage.ACC_MAX)

    def test_numeri_strani_non_si_calcolano(self):
        for a in [(0, "16:9", 70, 1), (27, "16:9", 5, 1), (27, "99:1", 70, 1), (27, "16:9", 70, 4), ("x", "16:9", 70, 1), (27, "16:9", None, 1)]:
            self.assertIsNone(garage.calcola(*a), a)

    def test_la_formula_e_spiegata_in_una_riga(self):
        self.assertNotIn("\n", garage.calcola(27, "16:9", 70, 1)["formula"])

    def test_la_fonte_di_f1_e_citata_nel_codice(self):
        testo = open(os.path.join(RADICE, "simapex", "garage.py"), encoding="utf-8").read()
        self.assertIn("https://", testo)


@unittest.skipUnless(os.path.exists(NODE), "node non trovato")
class TestJsUgualePython(unittest.TestCase):
    CASI = [(27, "16:9", 70, 1), (34, "21:9", 80, 1), (32, "16:9", 90, 3), (24, "16:10", 55, 2), (49, "32:9", 100, 1), (100, "4:3", 20, 1)]

    def _funzione(self, percorso, nome):
        t = open(os.path.join(RADICE, percorso), encoding="utf-8").read()
        m = re.search(r"const G_FORM=.*?\nlet G_PASSO", t, re.S) if nome == "gFov" else re.search(r"const GA_FORM=.*?\nfunction gaFreno", t, re.S)
        return m.group(0).rsplit("\n", 1)[0]

    def _esegui(self, codice):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "t.js")
            with open(f, "w", encoding="utf-8") as o:
                o.write(codice)
            return json.loads(subprocess.run([NODE, f], capture_output=True, text=True, check=True).stdout)

    def test_telefono_e_pc_danno_gli_stessi_numeri_di_python(self):
        for percorso, nome, ch in (("telefono/index.html", "gFov", ("lmu", "acc", "f1")), ("simapex/web/garage.js", "gaFov", ("lmu", "acc", "f1"))):
            codice = self._funzione(percorso, "gFov" if nome == "gFov" else "gaFov")
            if nome == "gaFov":
                codice = re.search(r"const GA_FORM=.*?\nfunction gaFreno", open(os.path.join(RADICE, percorso), encoding="utf-8").read(), re.S).group(0)
                codice = codice[:codice.rindex("function gaFreno")]
            js = self._esegui(codice + "\nconsole.log(JSON.stringify(%s.map(c=>%s(...c))))" % (json.dumps([list(c) for c in self.CASI]), nome))
            for caso, r in zip(self.CASI, js):
                py = garage.calcola(*caso)
                self.assertIsNotNone(py)
                self.assertEqual(r["lmu"], py["giochi"]["LMU"]["valore"], (nome, caso))
                self.assertEqual(r["acc"], py["giochi"]["ACC"]["valore"], (nome, caso))
                self.assertEqual(r["f1"], py["giochi"]["F1"]["valore"], (nome, caso))


class TestGuida(unittest.TestCase):
    def test_tre_passi_con_dove_e_prova(self):
        g = garage.guida_g29()
        self.assertEqual([p["id"] for p in g], ["gradi", "freno", "forza"])
        for p in g:
            self.assertTrue(p["testo"] and p["dove"] and p["prova"])
        self.assertIn("900", g[0]["testo"])
        self.assertEqual(g[1]["telemetria"], "freno")

    def test_freno_100_per_cento_letto(self):
        self.assertTrue(garage.freno_verdetto(1.0, 0.0)["ok"])
        self.assertTrue(garage.freno_verdetto(0.98, 0.02)["ok"])

    def test_freno_che_non_arriva_al_100(self):
        r = garage.freno_verdetto(0.87, 0.0)
        self.assertFalse(r["ok"])
        self.assertIn("87%", r["testo"])

    def test_freno_zona_morta_in_basso_e_fermo(self):
        self.assertIn("già", garage.freno_verdetto(1.0, 0.1)["testo"])
        self.assertFalse(garage.freno_verdetto(0.0, 0.0)["ok"])
        self.assertFalse(garage.freno_verdetto(None)["ok"])

    def test_js_del_freno_come_python(self):
        if not os.path.exists(NODE):
            self.skipTest("node")
        t = open(os.path.join(RADICE, "simapex", "web", "garage.js"), encoding="utf-8").read()
        f = re.search(r"function gaFreno.*?\n(?=function gaPref)", t, re.S).group(0)
        casi = [(1.0, 0.0), (0.98, 0.02), (0.87, 0.0), (1.0, 0.1), (0.0, 0.0)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.js")
            with open(p, "w", encoding="utf-8") as o:
                o.write(f + "\nconsole.log(JSON.stringify(%s.map(c=>gaFreno(...c).ok)))" % json.dumps([list(c) for c in casi]))
            js = json.loads(subprocess.run([NODE, p], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(js, [garage.freno_verdetto(*c)["ok"] for c in casi])


class TestStoricoGarage(unittest.TestCase):
    def test_tutte_le_auto_e_piste_dalla_piu_recente(self):
        with tempfile.TemporaryDirectory() as d:
            s = squadra.Squadra(os.path.join(d, "dati"))
            os.makedirs(os.path.join(d, "dati"), exist_ok=True)
            mod = [{"voce": "Ala", "nuovo": "P6", "perche": "più carico dietro."}]
            for gioco, auto, pista, quando, esito in (("Le Mans Ultimate", "a1", "imola", "20/12 09:00", "meglio"), ("Le Mans Ultimate", "a2", "monza", "21/12 10:00", "peggio")):
                c = s._combo({"gioco": gioco, "auto": auto, "pista": pista})
                c["passi"] = [{"quando": quando, "tipo": "correzione", "nome": "x", "modifiche": mod, "esito": esito}]
            h = s.storico_garage()
            self.assertEqual([x["auto"] for x in h], ["a2", "a1"])
            self.assertEqual({x["pista"] for x in h}, {"imola", "monza"})
            self.assertTrue(all(x["modifiche"][0]["cosa"] == "Ala: P6" and x["risultato"] for x in h))

    def test_senza_modifiche_lista_vuota(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "dati"))
            self.assertEqual(squadra.Squadra(os.path.join(d, "dati")).storico_garage(), [])


class TestServerGarage(unittest.TestCase):
    def test_dati_garage_ha_guida_e_storico(self):
        from simapex import server
        with tempfile.TemporaryDirectory() as d:
            from unittest import mock
            sq = squadra.Squadra(os.path.join(d, "dati"))
            os.makedirs(os.path.join(d, "dati"), exist_ok=True)
            with mock.patch.object(server, "box_squadra", return_value=sq):
                j = server.dati_garage()
        self.assertEqual(len(j["guida"]), 3)
        self.assertEqual(j["storico"], [])
        json.dumps(j)

    def test_pagine_collegate(self):
        idx = open(os.path.join(RADICE, "simapex", "web", "index.html"), encoding="utf-8").read()
        self.assertIn('id="garageBox"', idx)
        self.assertIn("/garage.js", idx)
        srv = open(os.path.join(RADICE, "simapex", "server.py"), encoding="utf-8").read()
        self.assertGreaterEqual(srv.count('"/api/garage"'), 1)
        self.assertIn('"/garage.js"', srv)


if __name__ == "__main__":
    unittest.main()
