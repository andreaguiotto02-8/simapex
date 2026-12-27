# -*- coding: utf-8 -*-
"""k01: lista dei giri dal primo all'ultimo; cambio di sessione = riga col nome (non «Box»); «Uscita/Rientro ai box» solo con una sosta vera
e oltre il 103% del migliore della sessione. Giri veri di Sebring 27/12 (prove libere > qualifica > gara). Solo come si MOSTRA."""
import json
import os
import subprocess
import unittest

from tests.test_j01_semplice import node, RADICE, leggi

SCRIPT = """global.window={};global.document={getElementById(){return {}},createElement(){return {}},head:{appendChild(){}},addEventListener(){}};
require(process.argv[1]);const a=JSON.parse(process.argv[2]);const tP=ms=>"t"+ms;
console.log(JSON.stringify(a.cmd==="vivo"?window.P3Semplice.vivo(a.t,tP):window.P3Semplice.lista(a.sess,tP)));"""


def js(**a):
    r = subprocess.run([node(), "-e", SCRIPT, os.path.join(RADICE, "telefono", "pista3.js"), json.dumps(a)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def g(i, ms, ts, ty=None, **x):
    d = {"k": "g%d" % i, "ts": ts, "tempo_ms": ms}
    if ty:
        d["ty"] = ty
    d.update(x)
    return d


class TestSessioniCambiano(unittest.TestCase):
    def test_primo_giro_di_ogni_sessione_non_e_uscita_dai_box(self):
        # Sebring 27/12: giri 4, 5, 6 = 2:09.8 (prove > qualifica), 2:06.2 (qualifica > gara) e 2:07.1 (gara), ognuno il primo di una sessione nuova
        s = [g(0, 139491, 1000, "prove libere"), g(1, 129842, 1700, "qualifica"), g(2, 126199, 2500, "gara"), g(3, 127151, 2630, "gara")]
        L = js(cmd="lista", sess=s)
        self.assertEqual([r["n"] for r in L["giri"]], [1, 2, 3, 4])
        self.assertEqual([r["sessione"] for r in L["giri"]], ["Prove libere", "Qualifica", "Gara", None])
        self.assertEqual([r["boxPrima"] for r in L["giri"]], [False, False, False, False])      # mai «Box» per un cambio di sessione
        self.assertTrue(all(r["icona"] != "sporco" for r in L["giri"]))
        self.assertTrue(all(r["tipo"] is None for r in L["giri"]))

    def test_dentro_il_103_per_cento_mai_sporco_per_la_sosta(self):
        s = [g(0, 127000, 1000, "gara"), g(1, 126000, 1127, "gara"), g(2, 129000, 1256, "gara"), g(3, 126500, 1900, "gara")]      # sosta tra 2 e 3; 129000 e' +2,4%
        L = js(cmd="lista", sess=s)
        self.assertTrue(L["giri"][3]["boxPrima"])
        self.assertEqual([r["icona"] for r in L["giri"]], ["pulito", "veloce", "pulito", "pulito"])

    def test_sosta_vera_e_giro_lento_resta_uscita_e_rientro(self):
        s = [g(0, 127000, 1000, "gara"), g(1, 126000, 1127, "gara"), g(2, 140000, 1267, "gara"), g(3, 139000, 1950, "gara"), g(4, 126500, 2077, "gara")]
        L = js(cmd="lista", sess=s)
        self.assertEqual([r["motivo"] for r in L["giri"]][2:4], ["Rientro ai box", "Uscita dai box"])
        self.assertEqual([r["icona"] for r in L["giri"]][2:4], ["sporco", "sporco"])

    def test_una_sola_sessione_senza_riga_col_nome(self):
        L = js(cmd="lista", sess=[g(0, 100000, 1000, "gara"), g(1, 99000, 1100, "gara")])
        self.assertEqual([r["sessione"] for r in L["giri"]], [None, None])

    def test_gioco_acceso_giri_in_fondo_e_sessioni(self):
        gr = [{"n": 1, "ts": 1000, "ms": 100000, "sp": False, "sm": None, "se": 1}, {"n": 2, "ts": 1100, "ms": 99000, "sp": False, "sm": None, "se": 1},
              {"n": 1, "ts": 1700, "ms": 98000, "sp": False, "sm": None, "se": 2}]
        L = js(cmd="vivo", t={"giri": [], "grezzi": gr})
        self.assertEqual([r["n"] for r in L["giri"]], [1, 2, 1])
        self.assertEqual([r["sessione"] for r in L["giri"]], ["Qualifica", None, "Gara"])
        self.assertTrue(L["vivo"])

    def test_dati_veri_sebring(self):
        # il file vero (se c'e' sul PC): nessun giro con riga Box a cavallo di un cambio di sessione
        p = r"C:\Centrale\progetti\simapex\.lavoro\simapex-data\pc\giri\lmu_ferrari_296_lmgt3__lmu_sebring_international_raceway.json"
        if not os.path.exists(p):
            self.skipTest("dati veri non presenti")
        with open(p, encoding="utf-8") as f:
            giri = json.load(f)["giri"]
        giri = sorted(giri, key=lambda x: x["ts"])[-9:]      # le ultime 9 righe, 27/12
        sess = [{"k": "k%d" % i, "ts": x["ts"], "tempo_ms": x["tempo_ms"], "ty": x.get("ty")} for i, x in enumerate(giri)]
        L = js(cmd="lista", sess=sess)
        for i, r in enumerate(L["giri"]):
            if i and sess[i]["ty"] != sess[i - 1]["ty"]:
                self.assertFalse(r["boxPrima"])
                self.assertTrue(r["sessione"])


class TestCodiceK01(unittest.TestCase):
    def test_lista_in_ordine_e_scorrimento_in_fondo(self):
        js_ = leggi("telefono", "pista3.js")
        self.assertIn("inverso:false", js_)
        self.assertNotIn("inverso:true", js_)
        self.assertIn("n.scrollTop=n.scrollHeight", js_)

    def test_il_pc_manda_il_tipo_di_sessione(self):
        self.assertIn('"se": g.get("sess")', leggi("simapex", "vista_pista.py"))


if __name__ == "__main__":
    unittest.main()
