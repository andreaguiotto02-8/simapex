# -*- coding: utf-8 -*-
"""f01 (24/12/2026): a gioco spento si sceglie la sessione da rivedere (elenco dalla riga in alto), poi Guida / Tempi / Telemetria di quella."""
import os
import re
import tempfile
import unittest

from simapex import confronto, tracce, versione

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def giro(ts, ms, n):
    t = [round(ms * i / 200) for i in range(201)]
    return {"ts": ts, "tempo_ms": ms, "t": t, "v": [150 + (i % 40) for i in range(200)], "f": [0.0] * 200, "g": [1.0] * 200, "giro": n}


class TestTipoDiSessione(unittest.TestCase):
    def test_il_tipo_arriva_nei_giri_salvati(self):
        reg = [{"auto": "a", "pista": "p", "ts": 1000, "tempo_ms": 100000, "valido": True, "sess": 0},
               {"auto": "a", "pista": "p", "ts": 90000, "tempo_ms": 99000, "valido": True, "sess": 2}]
        with tempfile.TemporaryDirectory() as c:
            tr = tracce.Tracce(c)
            for g in (giro(1000, 100000, 1), giro(90000, 99000, 2)):
                tr._cache.clear()
                tr._salva("a", "p", g)
            tr._cache.clear()
            d = confronto.giri_da_scegliere(tr, "a", "p", "ACC", registro=reg)
        per = {g["tempo_ms"]: g for g in d["giri"]}
        self.assertEqual(per[100000]["ty"], "prove libere")
        self.assertEqual(per[99000]["ty"], "gara")
        self.assertNotEqual(per[100000]["s"], per[99000]["s"])       # due sessioni diverse

    def test_senza_tipo_nessun_campo(self):
        with tempfile.TemporaryDirectory() as c:
            tr = tracce.Tracce(c)
            tr._salva("a", "p", giro(1000, 100000, 1))
            tr._cache.clear()
            d = confronto.giri_da_scegliere(tr, "a", "p", "ACC", registro=[{"auto": "a", "pista": "p", "ts": 1000, "tempo_ms": 100000, "valido": True}])
        self.assertNotIn("ty", d["giri"][0])


class TestCodice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p3 = leggi("telefono", "pista3.js")
        cls.t = leggi("telefono", "index.html")
        cls.pc = leggi("simapex", "web", "pistapc.js")

    def test_versione_1_1_2(self):
        self.assertEqual(versione.VERSIONE, "1.1.2")
        self.assertIn("const VER='1.1.2'", self.t)
        self.assertIn("1.1.2:", self.t.split("const NOVITA=[")[1].split("]")[0].split("',")[0])

    def test_elenco_nello_stesso_file_di_pc_e_telefono(self):
        for pezzo in ("apriElenco", "data-p3r", "Torna alla diretta", "Scegli la sessione", "function sessioni("):
            self.assertIn(pezzo, self.p3)
        self.assertIn("elenco:pistaElenco", self.t)
        self.assertIn("elenco:ppElenco", self.pc)
        self.assertIn("P3.sessioni(", self.t)
        self.assertIn("P3.sessioni(", self.pc)

    def test_la_scelta_non_si_fa_da_sola(self):
        # la scelta nasce solo da un tocco su una riga (o su «Torna alla diretta»): nessun timer la cambia
        for riga in self.p3.splitlines():
            if "setInterval" in riga:
                self.assertNotIn("vaiA", riga)
                self.assertNotIn("torna", riga)
        self.assertEqual(len(re.findall(r"\.vaiA\(|vaiA\(", self.p3)), 2)      # definizione + click
        for corpo in (self.t[self.t.index("function pistaCalcola"):self.t.index("function disegnaPista")], self.pc):
            self.assertNotIn("P3.vaiA", corpo)
            self.assertNotIn("P3.torna", corpo)

    def test_gioco_acceso_non_si_legge_dal_pc(self):
        # a gioco acceso (in pista) l'elenco non pesa sul gioco: «occupato» si legge dall'indice, mai con letture forzate
        self.assertIn("occupato", self.pc)
        self.assertIn("stato:'occupato'", self.t)

    def test_a_gioco_spento_si_apre_con_l_elenco(self):
        # all'apertura (una volta sola) l'elenco; poi la freccia «‹ Sessioni» per tornarci; niente cambia da solo dopo
        self.assertIn("avvio:true", self.p3)
        self.assertIn("Sessioni</button>", self.p3)
        self.assertIn("P3.avvio=false", self.p3)
        self.assertIn("attesa:()=>", self.t)             # col PC che si sta collegando non si apre l'elenco al posto della diretta
        corpo = self.p3[self.p3.index("async tick()"):self.p3.index("collegato()")]
        self.assertEqual(corpo.count("apriElenco()"), 1)

    def test_i_giri_non_cambiano(self):
        # gli stessi giri e gli stessi tempi: la sessione ultima resta quella di prima senza scelta
        self.assertIn("sel!=null&&tutti.some(g=>g.s===sel)?sel:ult0.s", self.t)
        self.assertIn("sel!=null&&tutti.some(g=>g.s===sel)?sel:ult0.s", self.pc)


if __name__ == "__main__":
    unittest.main()
