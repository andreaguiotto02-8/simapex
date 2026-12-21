# -*- coding: utf-8 -*-
"""t01: punteggi 0-100, scuola a 5 gradini, focus del coach (foglio, debriefing, radio). Giri INVENTATI: nessun dato privato."""
import tempfile
import unittest

from simapex import debriefing, foglio, gradini, punteggi, regia_radio

T0 = 2_000_000


def giro(i, tempo=90000, sess=0, blocchi=None, freno_max=1.0, trail=0.35, pos=None, auto="a1", pista="p1"):
    return {"ts": T0 + sess * 10000 + i * 100, "auto": auto, "pista": pista, "gioco": "Le Mans Ultimate", "tempo_ms": tempo,
            "blocchi": blocchi or [], "freno_max": freno_max, "frenata_con_sterzo": trail, "tempo_in_frenata": 0.2, "pos": pos}


def bravo(sess, n=6):
    return [giro(i, 90000 + (i % 2) * 100, sess) for i in range(n)]


class TestPunteggi(unittest.TestCase):
    def test_sessioni_divise_per_pausa_e_auto(self):
        g = bravo(0, 3) + [giro(i, sess=1000) for i in range(3)] + [giro(i, sess=2000, auto="a2") for i in range(3)]
        self.assertEqual([len(s) for s in punteggi.sessioni(g)], [3, 3, 3])

    def test_pilota_perfetto_100_pilota_scarso_basso(self):
        p = punteggi.punteggi_sessione(bravo(0))
        self.assertEqual((p["frenata"], p["trail"]), (100, 100))
        self.assertGreaterEqual(p["costanza"], 95)
        scarso = [giro(i, 90000 + i * 900, 0, blocchi=[1], freno_max=0.5, trail=0.05) for i in range(6)]
        q = punteggi.punteggi_sessione(scarso)
        self.assertLess(q["frenata"], 20)
        self.assertLess(q["trail"], 20)
        self.assertLess(q["costanza"], 80)
        self.assertLess(q["gomme"], 50)          # passo che cala

    def test_dati_che_mancano_sono_none_mai_zero(self):
        p = punteggi.punteggi_sessione([giro(0), giro(1)])
        self.assertTrue(all(v is None for v in p.values()))
        senza = [dict(giro(i), freno_max=None, frenata_con_sterzo=None) for i in range(6)]
        p = punteggi.punteggi_sessione(senza)
        self.assertIsNone(p["frenata"])
        self.assertIsNone(p["trail"])
        self.assertIsNone(p["racecraft"])         # niente posizione = niente racecraft

    def test_racecraft_posizioni(self):
        g = [giro(i, pos=5 - i) for i in range(4)]
        self.assertGreater(punteggi.punteggi_sessione(g)["racecraft"], 89)
        g = [giro(i, pos=1 + i) for i in range(4)]
        self.assertLess(punteggi.punteggi_sessione(g)["racecraft"], 61)
        self.assertIsNone(punteggi.punteggi_sessione([giro(i, pos=1) for i in range(4)])["racecraft"])    # da solo in pista

    def test_storico_non_si_perde_e_non_raddoppia(self):
        with tempfile.TemporaryDirectory() as c:
            giri = bravo(0) + bravo(1000)
            s = punteggi.aggiorna(c, "LMU", giri)
            self.assertEqual(len(s), 2)
            s2 = punteggi.aggiorna(c, "LMU", giri)
            self.assertEqual(len(s2), 2)
            s3 = punteggi.aggiorna(c, "LMU", bravo(2000))          # il registro ha dimenticato le vecchie: lo storico no
            self.assertEqual(len(s3), 3)

    def test_ogni_punteggio_ha_la_spiegazione(self):
        for x in punteggi.punti([]):
            self.assertTrue(x["come"])
            self.assertIsNone(x["p"])
            self.assertTrue(x["serve"])
        self.assertEqual([x["k"] for x in punteggi.punti([])], list(punteggi.ORDINE))


class TestGradini(unittest.TestCase):
    def storico(self, n, **kw):
        return [{"id": i, "ts": i, "giri": 6, "p": dict({k: None for k in punteggi.ORDINE}, **kw)} for i in range(n)]

    def test_parte_dal_gradino_1_senza_dati(self):
        r = gradini.costruisci([])
        self.assertEqual(r["gradino"], 1)
        self.assertEqual(r["focus"]["k"], "base")

    def test_sale_solo_quando_i_numeri_lo_dicono(self):
        self.assertEqual(gradini.costruisci(self.storico(1, costanza=90))["gradino"], 2)          # 1 sessione: costanza non basta per il 3
        self.assertEqual(gradini.costruisci(self.storico(3, costanza=50))["gradino"], 2)
        self.assertEqual(gradini.costruisci(self.storico(3, costanza=80, frenata=60, trail=80))["gradino"], 3)
        self.assertEqual(gradini.costruisci(self.storico(3, costanza=80, frenata=80, trail=60))["gradino"], 4)
        self.assertEqual(gradini.costruisci(self.storico(7, costanza=80, frenata=80, trail=60, gomme=70))["gradino"], 5)

    def test_non_scende_mai(self):
        self.assertEqual(gradini.costruisci(self.storico(3, costanza=10), minimo=4)["gradino"], 4)

    def test_un_solo_focus_il_punteggio_piu_basso(self):
        f = gradini.costruisci(self.storico(3, costanza=80, frenata=60, trail=40))["focus"]
        self.assertEqual((f["gradino"], f["k"]), (3, "trail"))
        f = gradini.costruisci(self.storico(3, costanza=80, frenata=40, trail=60))["focus"]
        self.assertEqual(f["k"], "frenata")
        self.assertIn("blocco", f["tipi"])
        self.assertEqual(len(gradini.costruisci([])["gradini"]), 5)


class TestFocusNelFoglioDebriefRadio(unittest.TestCase):
    FOC = {"k": "frenata", "gradino": 3, "nome_gradino": "Pedali", "testo": "Freno al 100% subito.", "tipi": ["blocco"]}

    def foglio(self, **kw):
        return foglio.costruisci(60, "Le Mans Ultimate", "a1", "Auto", "p1", "Monza", [], None, None, None, None, **kw)

    def test_foglio_con_focus(self):
        f = self.foglio(focus_coach=self.FOC)
        self.assertIn("Focus del coach", f["obiettivo"])
        self.assertEqual(f["focus"]["k"], "frenata")
        self.assertIn("freno al 100%", f["run"][0]["testo"])

    def test_foglio_obiettivo_debriefing_resta_uno_solo(self):
        f = self.foglio(focus_coach=self.FOC, obiettivo_debrief="Cinque giri validi.")
        self.assertTrue(f["obiettivo"].startswith("Dall'ultimo debriefing"))
        self.assertEqual(f["focus"]["gradino"], 3)

    def test_foglio_senza_focus_come_prima(self):
        f = self.foglio()
        self.assertIsNone(f["focus"])
        self.assertNotIn("Focus del coach", f["obiettivo"])

    def test_debriefing_porta_il_focus(self):
        g = [dict(giro(i, 90000 + i * 50), valido=True, lung=5000, nome_pista="Monza") for i in range(5)]
        d = debriefing.costruisci(g, [], [0.1], [], [], focus=dict(self.FOC, esito="Frenata 82 su 100 in questa sessione."))
        self.assertIn("Focus del coach: Frenata 82", d["voce"])
        d = debriefing.costruisci(g, [], [0.1], [], [])
        self.assertNotIn("Focus del coach", d["voce"])

    def test_radio_coach_parla_solo_del_focus(self):
        r = regia_radio.Regia(livello="coach")
        self.assertTrue(r.proponi({"tipo": "presto", "priorita": 6, "testo": "Frena piu' tardi"}, ora=1))          # senza focus: come prima
        r = regia_radio.Regia(livello="coach")
        r.imposta_focus(["blocco"])
        self.assertTrue(r.proponi({"tipo": "blocco", "priorita": 6, "testo": "Premi meno sul finale"}, ora=1))
        self.assertFalse(r.proponi({"tipo": "gas", "priorita": 6, "testo": "Apri il gas piu' tardi"}, ora=2))
        self.assertTrue(r.proponi({"tipo": "carb", "priorita": 2, "testo": "Benzina poca", "ko": True}, ora=3))      # la sicurezza passa sempre
        r.imposta_focus([])
        self.assertFalse(r.proponi({"tipo": "blocco", "priorita": 6, "testo": "x y"}, ora=4))                       # gradino 1: nessun consiglio di guida

    def test_radio_essenziale_e_muto_come_prima(self):
        for liv in ("essenziale", "muto"):
            r = regia_radio.Regia(livello=liv)
            r.imposta_focus(["blocco"])
            self.assertFalse(r.proponi({"tipo": "blocco", "priorita": 6, "testo": "Premi meno"}, ora=1))


if __name__ == "__main__":
    unittest.main()
