# -*- coding: utf-8 -*-
"""g02 (Simapex 1.2.0): la sessione divisa in blocchi (giri veloci / passo gara / giro di separazione). Giri e tempi INVENTATI;
nessuna frase di Otto; il gioco e Google sono finti."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from simapex import blocchi as B, confronto, server, vista_pista
from tests.test_g01_appunti import Base2
from tests.test_r02_radio_veloce import google_finto

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUALI, GARA = B.VELOCI, B.GARA


def sessione(tempi, t0=1_000_000, sp=()):
    """Giri di fila senza soste: [{"ms", "ts", "sp"}] con ts = fine del giro."""
    out, t = [], t0
    for i, ms in enumerate(tempi):
        t += ms / 1000.0
        out.append({"ms": ms, "ts": int(t), "sp": i in sp})
    return out


# l'esempio di Otto: qualifica (giri veloci), un giro molto lento che separa, poi simulazione di passo gara (1:47 circa, 8+ giri di fila)
QUALIFICA = [107900, 106900, 107300, 107100, 107600, 107000]
LENTO = [131500]
PASSO = [108300, 108200, 108600, 108100, 108400, 108500, 108200, 108300, 108400, 108100, 108300, 108500]


class TestDividi(unittest.TestCase):
    def test_qualifica_giro_lento_passo_gara(self):
        gi = sessione(QUALIFICA + LENTO + PASSO)
        r = B.dividi(gi)
        self.assertEqual([b["k"] for b in r], ["blocco", "sep", "blocco"])
        self.assertEqual((r[0]["tipo"], r[0]["i"]), (QUALI, list(range(6))))
        self.assertEqual(r[1]["i"], 6)
        self.assertEqual((r[2]["tipo"], r[2]["i"]), (GARA, list(range(7, 19))))
        self.assertEqual(B.titolo(gi, r[0]), "Giri veloci · 6 giri · migliore 1:46.9")
        self.assertRegex(B.titolo(gi, r[2]), r"^Passo gara · 12 giri · media 1:48\.3, costanza ±0,[0-9]$")

    def test_il_giro_di_separazione_non_e_mai_migliore_ne_nelle_medie(self):
        gi = sessione(QUALIFICA + LENTO + PASSO)
        r = B.dividi(gi)
        tutti = [j for b in r if b["k"] == "blocco" for j in b["i"]]
        self.assertNotIn(6, tutti)
        self.assertEqual(len(tutti), len(gi) - 1)          # nessun altro giro si perde

    def test_soglie(self):
        self.assertFalse(B.troppo_lento(115000, 100000))        # +15%: non oltre
        self.assertTrue(B.troppo_lento(115100, 100000))
        self.assertTrue(B.troppo_lento(121000, 106900))         # oltre 2 minuti con il migliore 1:46.9 (+13%): l'esempio di Otto
        self.assertFalse(B.troppo_lento(125000, 118000))        # su una pista lunga 2:05 e' un giro normale
        self.assertFalse(B.troppo_lento(0, 100000))
        self.assertFalse(B.troppo_lento(100000, None))

    def test_giro_di_uscita_dai_box_e_di_separazione(self):
        gi = sessione([131000] + PASSO[:5])
        r = B.dividi(gi)
        self.assertEqual([b["k"] for b in r], ["sep", "blocco"])
        self.assertEqual(r[1]["i"], [1, 2, 3, 4, 5])

    def test_i_box_aprono_un_blocco(self):
        a = sessione(QUALIFICA[:3])
        b = sessione(QUALIFICA[3:], t0=a[-1]["ts"] + 400)          # ~400 s senza giri registrati = si e' sostato
        r = B.dividi(a + b)
        self.assertEqual([x["i"] for x in r], [[0, 1, 2], [3, 4, 5]])

    def test_un_giro_solo_mancante_non_e_una_sosta(self):
        a = sessione(QUALIFICA[:3])
        b = sessione(QUALIFICA[3:], t0=a[-1]["ts"] + 108)          # manca un giro (annullato dal gioco, non salvato)
        r = B.dividi(a + b)
        self.assertEqual([x["i"] for x in r], [[0, 1, 2, 3, 4, 5]])

    def test_un_giro_sporco_non_separa_mai(self):
        t = list(PASSO)
        t[4] = 150000
        gi = sessione(t, sp=(4,))
        r = B.dividi(gi)
        self.assertEqual([b["k"] for b in r], ["blocco"])
        self.assertIn("costanza", B.titolo(gi, r[0]))
        self.assertNotIn("2:", B.titolo(gi, r[0]))           # il giro sporco non entra nella media

    def test_tutti_sporchi_e_giro_solo(self):
        gi = sessione([108000, 108500], sp=(0, 1))
        self.assertEqual(B.titolo(gi, B.dividi(gi)[0]), "Giri veloci · 2 giri · nessun giro pulito")
        gi = sessione([108000])
        self.assertEqual(B.titolo(gi, B.dividi(gi)[0]), "Giri veloci · 1 giro · migliore 1:48.0")
        gi = sessione([108000, 108400] + [108000] * 7)
        self.assertEqual(B.dividi(gi)[0]["tipo"], GARA)

    def test_soglia_8_giri_validi_per_il_passo_gara(self):
        self.assertEqual(B.dividi(sessione([108000 + 100 * i for i in range(7)]))[0]["tipo"], QUALI)
        self.assertEqual(B.dividi(sessione([108000 + 100 * i for i in range(8)]))[0]["tipo"], GARA)

    def test_la_parola_di_otto_vale(self):
        gi = sessione(QUALIFICA + PASSO[:4])
        marche = [{"ts": gi[5]["ts"] + 3, "tipo": GARA}]
        r = B.dividi(gi, marche)
        self.assertEqual([(b["tipo"], b["i"]) for b in r], [(QUALI, [0, 1, 2, 3, 4, 5]), (GARA, [6, 7, 8, 9])])
        self.assertTrue(r[1]["dich"])
        # una marca all'inizio vale per il primo blocco, e resta fino alla prossima
        r = B.dividi(sessione(QUALIFICA), [{"ts": 1, "tipo": GARA}])
        self.assertEqual((len(r), r[0]["tipo"]), (1, GARA))
        # marche inutili o sbagliate non rompono niente
        self.assertEqual(len(B.dividi(sessione(QUALIFICA), [{"ts": "x", "tipo": GARA}, {"ts": 5, "tipo": "boh"}, None])), 1)

    def test_nessun_giro(self):
        self.assertEqual(B.dividi([]), [])


class TestFrasi(unittest.TestCase):
    def test_riconosce_solo_il_comando(self):
        for f, t in (("inizio passo gara", GARA), ("Passo gara", GARA), ("ora qualifica", QUALI), ("giri veloci!", QUALI), ("adesso simulazione di gara", GARA)):
            self.assertEqual(B.riconosci(f), t, f)
        for f in ("", "come va il passo gara?", "devo frenare dopo la qualifica", "quanta benzina ho", "inizio a spingere nella prossima curva con calma"):
            self.assertIsNone(B.riconosci(f), f)


class TestMarche(unittest.TestCase):
    def test_salva_solo_momento_auto_pista_tipo(self):
        with tempfile.TemporaryDirectory() as d:
            m = B.Marche(os.path.join(d, "blocchi.json"))
            v = m.aggiungi(GARA, "auto_x", "pista_y", 1234.7)
            self.assertEqual(set(v), {"ts", "tipo", "auto", "pista"})
            m.aggiungi(QUALI, "altra", "pista_y", 1300)
            self.assertIsNone(m.aggiungi("boh", "a", "p"))
            self.assertEqual(m.per("auto_x", "pista_y"), [{"ts": 1234, "tipo": GARA}])
            self.assertEqual(m.per("zzz", "pista_y"), [])


class TestTabella(unittest.TestCase):
    def giri(self, tempi, kw=None):
        kw = kw or {}
        out, t = [], 2_000_000
        for i, ms in enumerate(tempi):
            t += ms // 1000
            g = {"auto": "a", "pista": "p", "tempo_ms": ms, "ts": t, "giro": i + 1, "sess": 1, "settori": [30000, 40000, ms - 70000]}
            g.update(kw.get(i, {}))
            out.append(g)
        return out

    def test_tempi_con_blocchi_e_settori(self):
        giri = self.giri(QUALIFICA + LENTO + PASSO)
        t = vista_pista.tempi({}, giri, [])
        self.assertEqual(len(t["giri"]), len(giri))                              # i giri sono gli stessi di prima
        self.assertEqual([g["n"] for g in t["giri"]], list(range(19, 0, -1)))
        self.assertTrue(t["ha_settori"])
        b = t["blocchi"]                                                          # dal piu' recente
        self.assertEqual([x.get("tipo") or "sep" for x in b], [GARA, "sep", QUALI])
        self.assertTrue(b[0]["titolo"].startswith("Passo gara · 12 giri · media 1:48.3"))
        self.assertEqual(b[2]["titolo"], "Giri veloci · 6 giri · migliore 1:46.9")
        self.assertEqual(b[1]["giri"][0]["motivo"], "Giro di separazione")
        self.assertEqual(b[1]["giri"][0]["icona"], "separazione")
        self.assertTrue(all(len(r["s"]) == 3 for r in b[2]["giri"]))              # S1-S3 nei giri veloci
        self.assertEqual(sum(len(x["giri"]) for x in b), len(giri))

    def test_il_migliore_della_sessione_non_e_il_giro_di_separazione(self):
        t = vista_pista.tempi({}, self.giri(QUALIFICA + LENTO), [])
        sep = next(x for x in t["blocchi"] if x.get("sep"))["giri"][0]
        self.assertNotEqual(sep["icona"], "veloce")

    def test_massimo_40_giri_come_prima(self):
        giri = self.giri([108000 + (i % 5) * 50 for i in range(60)])
        t = vista_pista.tempi({}, giri, [])
        self.assertEqual(len(t["giri"]), 40)
        self.assertEqual(sum(len(x["giri"]) for x in t["blocchi"]), 40)
        self.assertIn("60 giri", t["blocchi"][0]["titolo"])                       # il titolo conta tutti i giri del blocco

    def test_con_marche_e_nella_vista(self):
        giri = self.giri(QUALIFICA + PASSO[:3])
        marche = [{"ts": giri[5]["ts"] + 2, "tipo": GARA}]
        v = vista_pista.costruisci({"collegato": True, "auto": "a", "pista": "p"}, giri, giri, [], None, "tempi", marche)
        self.assertEqual([x["tipo"] for x in v["tempi"]["blocchi"]], [GARA, QUALI])
        v = vista_pista.costruisci({"collegato": True, "auto": "a", "pista": "p"}, giri, giri, [], None, "tempi")
        self.assertEqual(len(v["tempi"]["giri"]), 9)

    def test_un_errore_nei_blocchi_non_rompe_la_tabella(self):
        with mock.patch.object(B, "dividi", side_effect=RuntimeError("x")):
            t = vista_pista.tempi({}, self.giri(QUALIFICA), [])
        self.assertEqual(len(t["giri"]), 6)
        self.assertNotIn("blocchi", t)

    def test_gli_altri_dati_non_cambiano(self):
        giri = self.giri(QUALIFICA, {2: {"valido": False}})
        v = vista_pista.costruisci({"collegato": True, "auto": "a", "pista": "p"}, giri, giri, [], None, "guida")
        self.assertNotIn("tempi", v)
        self.assertEqual(v["guida"]["migliore"]["txt"], "1:46.900")


class TestRadio(Base2):
    def setUp(self):
        super().setUp()
        self.addCleanup(lambda: [os.remove(p) for p in (os.path.join(self.dir, "blocchi.json"),) if os.path.exists(p)])

    def test_inizio_passo_gara_a_voce(self):
        self.srv = google_finto(0.05, "libera|inizio passo gara")
        ev, esito = self.corri2()
        self.assertTrue(esito["fatto"])
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato."])
        m = server.marche_dati().per("auto_x", "pista_y")
        self.assertEqual([x["tipo"] for x in m], [GARA])
        self.assertEqual(server.appunti_dati().elenco(), [])                        # non e' un appunto

    def test_col_silenzioso_solo_un_bip(self):
        self.srv = google_finto(0.05, "libera|ora qualifica")
        ev, esito = self.corri2(solo=True)
        self.assertEqual([x["tipo"] for x in server.marche_dati().per("auto_x", "pista_y")], [QUALI])
        self.assertFalse(any("frase" in e for e in ev))

    def test_senza_gioco_non_si_segna(self):
        self.stato = dict(self.stato, collegato=False)
        self.srv = google_finto(0.05, "libera|inizio passo gara")
        self.corri2()
        self.assertEqual(server.marche_dati().per("auto_x", "pista_y"), [])

    def test_il_registro_radio_non_ha_la_frase(self):
        self.srv = google_finto(0.05, "libera|inizio passo gara")
        with mock.patch.object(server, "_registra_radio") as reg:
            self.corri2()
        self.assertNotIn("passo gara", json.dumps(reg.call_args_list))

    def test_il_blocco_nell_appunto(self):
        from simapex import appunti
        self.assertIs(appunti.BLOCCO[0], server._blocco_ora)
        with mock.patch.object(server, "misure", return_value=mock.Mock(sessione=[])):
            self.assertIsNone(server._blocco_ora({"auto": "a", "pista": "p"}))


class TestSalvati(unittest.TestCase):
    def test_i_giri_salvati_hanno_le_marche_e_restano_gli_stessi(self):
        class Tr:
            def carica(self, auto, pista):
                return {"giri": [], "migliore": None}
        d = confronto.giri_da_scegliere(Tr(), "a", "p", marche=[{"ts": 5, "tipo": GARA, "auto": "a", "pista": "p"}])
        self.assertEqual(d["marche"], [{"ts": 5, "tipo": GARA}])
        self.assertEqual(d["giri"], [])
        self.assertEqual(confronto.giri_da_scegliere(Tr(), "a", "p")["marche"], [])


class TestGemelloJavascript(unittest.TestCase):
    """Il telefono e il PC (sessioni salvate) calcolano i blocchi in JavaScript: stesso risultato del calcolo in Python."""
    def node(self):
        n = shutil.which("node") or r"C:\Users\andre\AppData\Local\Programs\nodejs\node.exe"
        if not os.path.exists(n) and not shutil.which("node"):
            self.skipTest("node non trovato")
        return n

    def corri(self, casi):
        script = ("global.window={};global.document={addEventListener(){},querySelector(){return null},getElementById(){return null},createElement(){return {style:{}}},head:{appendChild(){}}};"
                  "require('vm').runInThisContext(require('fs').readFileSync(process.argv[1],'utf8'));"
                  "const c=JSON.parse(process.argv[2]);const r=c.map(x=>{const b=window.P3Blocchi.dividi(x.gi,x.marche);"
                  "return b.map(y=>Object.assign({},y,{titolo:y.k==='blocco'?window.P3Blocchi.titolo(x.gi,y):null}))});process.stdout.write(JSON.stringify(r))")
        r = subprocess.run([self.node(), "-e", script, os.path.join(RADICE, "telefono", "pista3.js"), json.dumps(casi)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[:400])
        return json.loads(r.stdout)

    def test_stessi_blocchi_e_stessi_titoli(self):
        a = sessione(QUALIFICA[:3])
        casi = [{"gi": sessione(QUALIFICA + LENTO + PASSO), "marche": []},
                {"gi": sessione([131000] + PASSO[:5]), "marche": []},
                {"gi": a + sessione(QUALIFICA[3:], t0=a[-1]["ts"] + 400), "marche": []},
                {"gi": a + sessione(QUALIFICA[3:], t0=a[-1]["ts"] + 108), "marche": []},
                {"gi": sessione(PASSO, sp=(3,)), "marche": []},
                {"gi": sessione(QUALIFICA + PASSO[:4]), "marche": [{"ts": 1_000_000 + 640 + 3, "tipo": GARA}]},
                {"gi": sessione([108000, 108500], sp=(0, 1)), "marche": []},
                {"gi": sessione([108000 + 100 * i for i in range(8)]), "marche": []}]
        js = self.corri(casi)
        for caso, got in zip(casi, js):
            py = B.dividi(caso["gi"], caso["marche"])
            atteso = [dict(y, titolo=B.titolo(caso["gi"], y) if y["k"] == "blocco" else None) for y in py]
            self.assertEqual(got, atteso)


class TestPagine(unittest.TestCase):
    def leggi(self, *p):
        with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
            return f.read()

    def test_pc_e_telefono_usano_gli_stessi_blocchi(self):
        for f in (("simapex", "web", "pistapc.js"), ("telefono", "index.html")):
            t = self.leggi(*f)
            self.assertIn("P3Blocchi.costruisci", t)
            self.assertIn("dati.marche", t)
            self.assertIn("giri=righe.slice().reverse().slice(0,40)", t)

    def test_titolo_e_giro_di_separazione_nella_tabella(self):
        js = self.leggi("telefono", "pista3.js")
        for pezzo in ("p3-bl", "p3-sep", "t.blocchi", "p3-ss"):
            self.assertIn(pezzo, js)


if __name__ == "__main__":
    unittest.main()
