# -*- coding: utf-8 -*-
"""j03 (27/12/2026): barra = Pista, Calendario, Garage (via la sezione Sessione), calendario a mese normale, Garage essenziale."""
import json
import os
import re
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


SCRIPT = """const M=require(process.argv[1]);const a=JSON.parse(process.argv[2]);let o;
const adesso=new Date(2026,11,27,12,0);
if(a.cmd==='caselle')o=M.caselle(a.a,a.m);
else if(a.cmd==='filtra')o=M.filtra(a.voci).map(v=>v.titolo);
else if(a.cmd==='html')o=M.html(a.voci,a.st,null,adesso);
else if(a.cmd==='tocca')o=M.tocca(a.st,a.az);
else if(a.cmd==='iniziale')o=M.iniziale(adesso);
console.log(JSON.stringify(o));"""

VOCI = [
    {"quando": "2026-12-27 21:00", "titolo": "Gara Monza", "tipo": "gara", "online": True},
    {"quando": "2026-12-28 18:30", "titolo": "Lezione Marco", "tipo": "lezione"},
    {"quando": "2026-12-28 20:00", "titolo": "Allenamento a mano", "tipo": "allenamento"},
    {"quando": "2026-12-29 20:00", "titolo": "Proposta", "tipo": "proposta"},
    {"quando": "2026-12-30 20:00", "titolo": "Sessione libera", "tipo": "sessione"},
    {"quando": "2026-12-31 20:00", "titolo": "SimGrid Spa", "tipo": "simgrid", "sola_lettura": True},
    {"quando": "2026-12-31 22:00", "titolo": "Gara già fatta", "tipo": "gara", "fatto": True},
]


def esegui(**a):
    r = subprocess.run([node(), "-e", SCRIPT, os.path.join(RADICE, "telefono", "mese.js"), json.dumps(a)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestMese(unittest.TestCase):
    def test_settimane_intere_da_lunedi(self):
        c = esegui(cmd="caselle", a=2026, m=11)     # dicembre 2026: il 1 è un martedì
        self.assertEqual(len(c) % 7, 0)
        self.assertIsNone(c[0])
        self.assertEqual(c[1], 1)
        self.assertEqual([x for x in c if x][-1], 31)
        c = esegui(cmd="caselle", a=2026, m=5)      # giugno 2026: il 1 è un lunedì, nessun buco davanti
        self.assertEqual(c[0], 1)
        c = esegui(cmd="caselle", a=2027, m=1)      # febbraio 2027: 28 giorni, lunedì-domenica esatti
        self.assertEqual(len(c), 28)

    def test_solo_gare_e_lezioni(self):
        self.assertEqual(esegui(cmd="filtra", voci=VOCI), ["Gara Monza", "Lezione Marco", "SimGrid Spa"])

    def test_oggi_evidenziato_e_giorni_con_eventi(self):
        h = esegui(cmd="html", voci=VOCI, st={"a": 2026, "m": 11, "sel": ""})
        self.assertEqual(h.count('class="meseG oggi'), 1)
        self.assertIn('data-mese="g:2026-12-27"', h)
        self.assertEqual(h.count("conEv"), 3)             # 27, 28, 31
        self.assertIn('aria-current="date"', h)
        self.assertNotIn("Allenamento a mano", h)
        self.assertIn("Tocca un giorno", h)

    def test_giorno_toccato_mostra_i_suoi_eventi(self):
        h = esegui(cmd="html", voci=VOCI, st={"a": 2026, "m": 11, "sel": "2026-12-28"})
        self.assertIn("Lezione col coach", h)
        self.assertIn("Lezione Marco", h)
        self.assertNotIn("Allenamento a mano", h)
        self.assertNotIn("Gara Monza", h)
        h = esegui(cmd="html", voci=VOCI, st={"a": 2026, "m": 11, "sel": "2026-12-29"})
        self.assertIn("Niente in programma", h)            # c'è solo una «proposta»: non si vede

    def test_frecce_e_tocchi(self):
        self.assertEqual(esegui(cmd="tocca", st={"a": 2026, "m": 11, "sel": "x"}, az="succ"), {"a": 2027, "m": 0, "sel": ""})
        self.assertEqual(esegui(cmd="tocca", st={"a": 2026, "m": 0, "sel": ""}, az="prec"), {"a": 2025, "m": 11, "sel": ""})
        self.assertEqual(esegui(cmd="tocca", st={"a": 2026, "m": 11, "sel": ""}, az="g:2026-12-05")["sel"], "2026-12-05")
        self.assertEqual(esegui(cmd="tocca", st={"a": 2026, "m": 11, "sel": "2026-12-05"}, az="g:2026-12-05")["sel"], "")
        self.assertEqual(esegui(cmd="tocca", st={"a": 2026, "m": 11, "sel": ""}, az="cose<script>")["sel"], "")
        self.assertEqual(esegui(cmd="iniziale"), {"a": 2026, "m": 11, "sel": "2026-12-27"})

    def test_testi_con_caratteri_speciali_non_rompono_la_pagina(self):
        v = [{"quando": "2026-12-27 21:00", "titolo": "<img src=x onerror=1>", "tipo": "gara", "link": "https://x/\"y"}]
        h = esegui(cmd="html", voci=v, st={"a": 2026, "m": 11, "sel": "2026-12-27"})
        self.assertNotIn("<img", h)
        self.assertIn("&lt;img", h)


class TestBarraEPagine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc = leggi("simapex", "web", "index.html")
        cls.t = leggi("telefono", "index.html")
        cls.b = leggi("simapex", "web", "barra.js")
        cls.a = leggi("simapex", "web", "app.js")

    def test_barra_pc_tre_voci(self):
        barra = self.pc[self.pc.index('<nav class="barra"'):]
        barra = barra[:barra.index("</nav>")]
        self.assertEqual(re.findall(r'data-s="([a-z]+)"', barra), ["inpista", "community", "garage"])
        self.assertNotIn('class="tab" data-s="sessione"', self.pc)

    def test_barra_telefono_tre_voci(self):
        self.assertIn("const PRINC=['pista','calendario','setupbox'];", self.t)
        self.assertIn("vai(chiesta||'pista',!!chiesta)", self.t)

    def test_niente_schede_prima_dopo_progressi(self):
        self.assertNotIn("sezTab", self.b)
        self.assertNotIn('vai("sessione")', self.b)
        self.assertNotIn('vai("sessione")', leggi("simapex", "web", "piano.js"))

    def test_le_schermate_tolte_non_cancellano_dati(self):
        # le sezioni restano nel codice (nessun dato né file toccato): si tolgono solo dalla barra
        self.assertIn('<section id="s-sessione"', self.pc)
        self.assertIn('<section id="s-setup"', self.pc)
        self.assertIn("function foglioHtmlT", self.t)

    def test_calendario_a_mese_pc_e_telefono(self):
        self.assertIn('id="meseP"', self.pc)
        self.assertIn('<script src="/mese.js?v=__VERSIONE__"></script>', self.pc)
        self.assertIn('<script src="mese.js"></script>', self.t)
        self.assertIn("mese.js", leggi("telefono", "sw.js"))
        srv = leggi("simapex", "server.py")
        self.assertIn('"/mese.js", "/m/mese.js"', srv)
        self.assertIn("Mese.html(meseVoci()", self.t)
        self.assertIn("Mese.html(", self.b)

    def test_calendario_senza_allenamenti_e_suggerimenti_in_vista(self):
        sec = self.pc[self.pc.index('<section id="s-community"'):]
        sec = sec[:sec.index("</section>")]
        vis = sec[:sec.index('<div hidden id="meseVecchio">')]
        for parola in ("allenamenti", "Ti consiglio", "Tutte le altre gare", "Proponi la prossima"):
            self.assertNotIn(parola, vis)
        self.assertIn('id="cdAdd"', vis)               # il modulo per aggiungere lezione o gara resta
        self.assertIn("function pianoHtmlT(j){return pianoFormT()}", self.t)
        self.assertNotIn("I tuoi allenamenti", self.t)

    def test_garage_essenziale(self):
        self.assertIn('id="garageEss"', self.pc)
        self.assertIn("Auto usate", self.b)
        self.assertIn("Piste usate", self.b)
        self.assertIn("function disegnaGarageT()", self.t)
        self.assertIn("Auto usate · ", self.t)
        # il resto sta in Archivio (PC: Box; telefono: Setup ai box)
        self.assertIn('data-s="setup" class="arch">Box', self.pc)
        self.assertIn("r('setupmod','Setup ai box')", self.t)

    def test_telecomando_della_radio_non_toccato(self):
        self.assertIn("function telecomandoHtml()", self.t)
        self.assertIn("r('sessione','Telecomando'", self.t)
        self.assertIn('id="ingSel"', self.pc)


if __name__ == "__main__":
    unittest.main()
