"""h01 (1.3.0): schermata ordinata. Barra sola in alto, menu ⋮, Guida con ultimi giri, Tempi con Benzina e Note, tasti del volante dal menu."""
import os
import unittest

from simapex import scorciatoie, vista_pista

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


class TestBarra(unittest.TestCase):
    def setUp(self):
        self.h = leggi("simapex", "web", "index.html")

    def test_una_barra_sola_con_le_quattro_sezioni(self):
        top = self.h[self.h.index('<header id="top">'):self.h.index("</header>")]
        for s in ("inpista", "sessione", "community", "setup"):
            self.assertIn('data-s="%s"' % s, top)
        self.assertIn('id="ingSel"', top)
        self.assertIn('id="menuBtn"', top)
        for v in ("parla", "appunti", "muto"):
            self.assertIn('<option value="%s">' % v, top)

    def test_il_menu_ha_tutto(self):
        nav = self.h[self.h.index('<nav id="nav">'):self.h.index("</nav>", self.h.index('<nav id="nav">'))]
        for pezzo in ("giocoSel", "mnTel", "mnLez", "mnTasti", "mnIntero", "mnArch", 'data-s="impostazioni"', "mnNovita", "mnChiudi"):
            self.assertIn(pezzo, nav)
        # nessuna schermata di prima e' sparita
        for voce in ("carriera", "adesso", "allena", "setup", "dafare", "guida", "crusc", "pista", "volante", "sessgioco", "sessioni", "lezioni",
                     "prepost", "guidam", "migliora", "brief", "community", "tcomm", "richieste", "giochi", "pronto", "comandi", "aiuto"):
            self.assertIn('data-s="%s"' % voce, nav, voce)

    def test_barra_js_servito_e_caricato(self):
        self.assertIn('<script src="/barra.js?v=__VERSIONE__"></script>', self.h)
        self.assertIn('"/barra.js"', leggi("simapex", "server.py"))
        self.assertIn("/api/tasti-interruttore", leggi("simapex", "server.py"))

    def test_menu_non_cambia_schermata_da_solo(self):
        b = leggi("simapex", "web", "barra.js")
        self.assertNotIn("setTimeout(()=>vai", b)
        self.assertIn("Esc", leggi("simapex", "web", "app.js").replace("Escape", "Esc"))


class TestInterruttoreTasti(unittest.TestCase):
    def test_imposta_come_un_tocco_di_maiusc(self):
        gioco = [False]
        s = scorciatoie.Scorciatoie(gioco=lambda: gioco[0])
        self.assertTrue(s.attiva)
        self.assertFalse(s.imposta(False))
        self.assertFalse(s.attiva)
        self.assertTrue(s.imposta(True))
        gioco[0] = True                      # apre un gioco: si torna alla regola di sempre (spenti)
        self.assertFalse(s.attiva)
        self.assertTrue(s.imposta(True))
        self.assertTrue(s.attiva)


class TestTempiBenzinaNote(unittest.TestCase):
    def giri(self):
        base = {"auto": "a", "pista": "p", "valido": True, "sporco": False}
        return [dict(base, giro=1, tempo_ms=100000, carburante=40.0, ts=1),
                dict(base, giro=2, tempo_ms=99000, carburante=38.4, ts=2),
                dict(base, giro=3, tempo_ms=101000, ts=3)]

    def test_benzina_e_nota(self):
        t = vista_pista.tempi({}, self.giri(), [], None, {"tempi": {99000}, "giri": set()})
        self.assertTrue(t["ha_benzina"])
        per_giro = {r["n"]: r for r in t["giri"]}
        self.assertEqual(per_giro[2]["b"], "38.4")
        self.assertTrue(per_giro[2]["nota"])
        self.assertNotIn("nota", per_giro[1])
        self.assertNotIn("b", per_giro[3])

    def test_senza_benzina_ne_note_come_prima(self):
        g = [{k: v for k, v in x.items() if k != "carburante"} for x in self.giri()]
        t = vista_pista.tempi({}, g, [])
        self.assertFalse(t["ha_benzina"])
        self.assertTrue(all("nota" not in r and "b" not in r for r in t["giri"]))

    def test_guida_porta_gli_ultimi_giri(self):
        st = {"collegato": True, "auto": "a", "pista": "p", "gioco": "Le Mans Ultimate"}
        g = self.giri() * 3
        v = vista_pista.costruisci(st, g, g, [], None, "guida")
        self.assertEqual(len(v["guida"]["ultimi"]["giri"]), 6)

    def test_litri_con_i_giri_di_benzina(self):
        st = {"collegato": True, "auto": "a", "pista": "p", "gioco": "F1 25", "carburante": 41.6, "giri_carburante_gioco": 11.6}
        v = vista_pista.costruisci(st, [], [], [], None, "guida")
        b = v["guida"]["benzina"]
        if b:
            self.assertEqual(b["litri"], "42 kg")


class IngegnereDalTelefono(unittest.TestCase):
    def test_ing_si_accetta_solo_se_valido(self):
        from simapex import rete
        v = rete.Vista()
        self.assertEqual(v.copia()["ing"], "")
        for ok in ("parla", "appunti", "muto"):
            self.assertEqual(v.cambia({"ing": ok}, da="tel")["ing"], ok)
        self.assertEqual(v.cambia({"ing": "urla"}, da="tel")["ing"], "muto")      # valore strano: si ignora


if __name__ == "__main__":
    unittest.main()
