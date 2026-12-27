# -*- coding: utf-8 -*-
"""j01 (27/12/2026): telefono semplice - Pista = sessioni > tempi (una lista, icone, riga Box) > telemetria dei giri scelti. Cambia solo come si MOSTRANO i giri."""
import json
import os
import shutil
import subprocess
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def node():
    n = shutil.which("node") or r"C:\Users\andre\AppData\Local\Programs\nodejs\node.exe"
    if not os.path.exists(n) and not shutil.which("node"):
        raise unittest.SkipTest("node non trovato")
    return n


SCRIPT = """global.window={};global.document={getElementById(){return {}},createElement(){return {}},head:{appendChild(){}},addEventListener(){}};
require(process.argv[1]);const g=JSON.parse(process.argv[2]);console.log(JSON.stringify(window.P3Semplice(g)));"""


def semplice(giri):
    r = subprocess.run([node(), "-e", SCRIPT, os.path.join(RADICE, "telefono", "pista3.js"), json.dumps(giri)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def giri(tempi, pausa=0, ts0=1000000, **sp):
    """Giri di 'tempi' ms; `pausa` = secondi di sosta prima del giro (indice -> secondi)."""
    out, ts = [], ts0
    for i, ms in enumerate(tempi):
        ts += round(ms / 1000) + (pausa.get(i, 0) if isinstance(pausa, dict) else 0)
        g = {"k": "g%d" % i, "ts": ts, "tempo_ms": ms}
        g.update(sp.get(i, {}))
        out.append(g)
    return out


class TestRegolaIcone(unittest.TestCase):
    def test_giri_di_sebring_2_18_e_2_20_non_sono_puliti(self):
        # i giri veri di oggi (27/12): 2:20.9 / 2:09.7 / 2:19.5 / box / 2:09.8 / box / 2:06.2 / box / 2:07.2 / 2:07.2 / 2:06.1 / 2:18.2
        s = semplice(giri([140925, 129729, 139491, 129842, 126199, 127151, 127213, 126066, 138168], pausa={3: 520, 4: 610, 5: 680}))
        ic = [r["icona"] for r in s["righe"]]
        # k01: niente piu' «uscita» per il primo giro ne' «rientro» per l'ultimo: solo con una sosta vera e oltre il 103% del migliore (126066 -> 129848)
        self.assertEqual(ic[0], "pulito")
        self.assertEqual(ic[1], "pulito")
        self.assertEqual(ic[2], "sporco")        # rientro: 2:19.5 prima della sosta
        self.assertEqual(ic[3], "pulito")        # 2:09.842 e' dentro il 103%: mai sporco per uscita
        self.assertEqual(ic[7], "veloce")
        self.assertEqual(ic[8], "pulito")
        self.assertEqual(s["mig"], 126066)
        self.assertEqual(s["box"], 3)
        self.assertEqual([i for i, r in enumerate(s["righe"]) if r["boxPrima"]], [3, 4, 5])

    def test_giro_prima_e_dopo_i_box_sporchi(self):
        s = semplice(giri([100000] * 6, pausa={3: 400}))
        self.assertEqual([r["icona"] for r in s["righe"]], ["veloce", "pulito", "pulito", "pulito", "pulito", "pulito"])      # k01: tutti dentro il 103%
        s = semplice(giri([100000, 99000, 120000, 125000, 99000, 99000], pausa={3: 400}))
        self.assertEqual([r["icona"] for r in s["righe"]], ["pulito", "veloce", "sporco", "sporco", "pulito", "pulito"])
        self.assertEqual([s["righe"][2]["motivo"], s["righe"][3]["motivo"]], ["Rientro ai box", "Uscita dai box"])

    def test_un_giro_mancante_non_e_un_box(self):
        s = semplice(giri([100000] * 5, pausa={2: 100}))
        self.assertEqual(s["box"], 0)

    def test_giro_annullato_dal_gioco_resta_sporco_col_suo_motivo(self):
        g = giri([100000, 99000, 98000, 99500])
        g[2]["sp"] = 1
        g[2]["sm"] = "Fuori pista, curva 6"
        s = semplice(g)
        self.assertEqual(s["righe"][2]["icona"], "sporco")
        self.assertEqual(s["righe"][2]["motivo"], "Fuori pista, curva 6")
        self.assertIsNone(s["righe"][2]["tipo"])         # rosso: non e' un giro di box
        self.assertEqual(s["mig"], 99000)

    def test_un_solo_giro_viola(self):
        s = semplice(giri([101000, 100000, 100500, 100000, 102000]))
        self.assertEqual([r["icona"] for r in s["righe"]].count("veloce"), 1)

    def test_nessun_giro_pulito_nessun_viola(self):
        s = semplice(giri([100000]))
        self.assertEqual(s["mig"], 100000)      # k01: un solo giro e' il migliore della sua sessione
        g1 = giri([100000])
        g1[0]["sp"] = 1
        s = semplice(g1)
        self.assertIsNone(s["mig"])
        self.assertEqual(s["righe"][0]["icona"], "sporco")


class TestCodice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = leggi("telefono", "pista3.js")
        cls.html = leggi("telefono", "index.html")

    def test_telefono_e_pc_chiedono_la_versione_semplice(self):
        # j02: dal 27/12 anche il PC (prima solo il telefono)
        self.assertIn("semplice:true", self.html)
        self.assertIn("semplice:true", leggi("simapex", "web", "pistapc.js"))

    def test_guida_solo_con_gioco_collegato(self):
        self.assertIn("guidaOk(){return !!(P3.cfg&&P3.cfg.semplice)&&P3.vivo()&&!P3.scelta}", self.js)

    def test_nessun_dato_salvato_cambia(self):
        # si cambia solo il mostrare: il calcolo dei blocchi del PC e i test dei blocchi non si toccano
        self.assertIn("window.P3Blocchi=", self.js)
        self.assertIn("inverso:false", self.js)      # k01: dal primo all'ultimo giro


if __name__ == "__main__":
    unittest.main()
