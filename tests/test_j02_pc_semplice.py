# -*- coding: utf-8 -*-
"""j02 (27/12/2026): Pista sul PC come sul telefono - sessioni > lista tempi (numero, tempo, icona, riga Box) > telemetria dei giri scelti. Stesso codice (pista3.js)."""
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
require(process.argv[1]);const a=JSON.parse(process.argv[2]);const tP=ms=>'t'+ms,dP=ms=>'d'+ms;
const S=window.P3Semplice;let o;
if(a.cmd==='vivo')o=S.vivo(a.t,tP);else if(a.cmd==='tel')o=S.tel(a.sess,a.tutti,a.gsel,tP,dP);else o=S.lista(a.sess,tP);
console.log(JSON.stringify(o));"""


def js(**a):
    r = subprocess.run([node(), "-e", SCRIPT, os.path.join(RADICE, "telefono", "pista3.js"), json.dumps(a)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def giri(tempi, pausa=None):
    out, ts = [], 1000000
    for i, ms in enumerate(tempi):
        ts += round(ms / 1000) + (pausa or {}).get(i, 0)
        out.append({"k": "g%d" % i, "ts": ts, "tempo_ms": ms, "v": [100 + i, 120, 130], "t": [0, 1, 2]})
    return out


class TestListaCondivisa(unittest.TestCase):
    def test_lista_dall_ultimo_giro_con_box(self):
        L = js(cmd="lista", sess=giri([140000, 129000, 140000, 139500, 128000], pausa={3: 500}))
        self.assertEqual([r["n"] for r in L["giri"]], [1, 2, 3, 4, 5])      # k01: dal primo all'ultimo
        self.assertFalse(L["inverso"])
        self.assertEqual([r["boxPrima"] for r in L["giri"]], [False, False, False, True, False])
        self.assertEqual(L["giri"][2]["icona"], "sporco")      # rientro ai box
        self.assertEqual(L["giri"][3]["icona"], "sporco")      # uscita dai box
        self.assertEqual(L["giri"][4]["txt"], "t128000")

    def test_telemetria_di_due_giri_scelti(self):
        s = giri([100000, 99000, 98000, 99500])
        t = js(cmd="tel", sess=s, tutti=s, gsel=["g1", "g2"])
        self.assertEqual(len(t["serie"]), 2)
        self.assertEqual(t["diff"][0]["k"], "Giro 2 sul più veloce")
        self.assertIsNone(js(cmd="tel", sess=s, tutti=s, gsel=["nessuno"]))

    def test_gioco_acceso_stessa_regola_delle_icone(self):
        s = giri([140000, 129000, 140000, 139500, 128000], pausa={3: 500})
        gr = [{"n": i + 10, "ts": g["ts"], "ms": g["tempo_ms"], "sp": False, "sm": None} for i, g in enumerate(s)]
        L = js(cmd="vivo", t={"giri": [], "grezzi": gr})
        salvata = js(cmd="lista", sess=s)
        self.assertEqual([r["icona"] for r in L["giri"]], [r["icona"] for r in salvata["giri"]])
        self.assertEqual([r["boxPrima"] for r in L["giri"]], [r["boxPrima"] for r in salvata["giri"]])
        self.assertEqual([r["n"] for r in L["giri"]], [10, 11, 12, 13, 14])       # i numeri del gioco
        self.assertTrue(all(not r["k"] for r in L["giri"]))

    def test_senza_grezzi_resta_com_era(self):
        t = {"giri": [{"n": 1, "txt": "1:40.000", "icona": "pulito"}]}
        self.assertEqual(js(cmd="vivo", t=t), t)


class TestPc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc = leggi("simapex", "web", "pistapc.js")
        cls.tel = leggi("telefono", "index.html")

    def test_il_pc_usa_il_codice_condiviso(self):
        self.assertIn("P3Semplice.lista(sess,ppTP)", self.pc)
        self.assertIn("P3Semplice.tel(sess,tutti,gsel,ppTP,ppDP)", self.pc)
        self.assertIn("P3Semplice.lista(sess,tP)", self.tel)
        self.assertIn("P3Semplice.tel(sess,tutti,gsel,tP,dP)", self.tel)

    def test_il_pc_passa_i_giri_scelti(self):
        self.assertIn("async function ppCarica(sez,sc,gsel)", self.pc)
        self.assertIn("ppSalvata(sez,sc,gsel)", self.pc)

    def test_la_schermata_non_cambia_da_sola(self):
        # regola 22/12: niente setSchermo / vai() dentro pistapc.js
        import re
        self.assertIsNone(re.search(r"\bvai\(|mostra\(|schermo\s*=", self.pc.replace("schermo===", "").replace('schermo==="inpista"', "")))

    def test_il_programma_manda_i_giri_della_sessione(self):
        from simapex import vista_pista
        gi = [{"auto": "a", "pista": "p", "tempo_ms": 100000 + i, "ts": 1000 + i * 100, "giro": i + 1} for i in range(3)]
        gi[1]["valido"] = False
        t = vista_pista.tempi({}, gi, [])
        self.assertEqual([g["ms"] for g in t["grezzi"]], [100000, 100001, 100002])
        self.assertEqual([g["sp"] for g in t["grezzi"]], [False, True, False])
        self.assertTrue(t["grezzi"][1]["sm"])


if __name__ == "__main__":
    unittest.main()
