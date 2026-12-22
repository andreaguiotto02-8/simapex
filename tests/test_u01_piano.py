# -*- coding: utf-8 -*-
"""u01 - calendario dinamico, con date FINTE (mai la data vera)."""
import datetime
import os
import tempfile
import unittest

from simapex import piano

ORA = datetime.datetime(2026, 3, 2, 18, 0)      # lunedi' 2 marzo 2026 (data finta)


def gara(quando, titolo="Gara Monza", **k):
    return dict({"id": 1, "quando": quando, "titolo": titolo, "tipo": "gara", "online": True, "gioco": "Le Mans Ultimate"}, **k)


def lezione(quando, nota=""):
    return {"id": 2, "quando": quando, "titolo": "Lezione col coach", "tipo": "lezione", "online": True, "nota": nota, "gioco": "Le Mans Ultimate"}


def giorni(p):
    return {s["data"]: s for s in p["sessioni"]}


class TestPiano(unittest.TestCase):
    def test_prima_della_gara(self):
        # gara sabato 14 marzo 21:00 (12 giorni dopo): 4 giorni prima = mar 10, il giorno prima = ven 13
        p = piano.costruisci([gara("2026-03-14 21:00")], [], None, ORA, libero=False)
        d = giorni(p)
        self.assertEqual(d["2026-03-10"]["k"], "passo_gara")
        self.assertEqual(d["2026-03-13"]["k"], "qualifica")
        self.assertEqual(d["2026-03-08"]["k"], "conoscenza")      # domenica = weekend, ma e' il giorno giusto
        self.assertNotIn("2026-03-14", d)      # mai il giorno della gara
        self.assertIn("prima di", d["2026-03-10"]["motivo"])

    def test_dopo_la_lezione(self):
        p = piano.costruisci([lezione("2026-03-04 20:00", "Frena piu' tardi in curva 1")], [], None, ORA, libero=False)
        d = giorni(p)
        self.assertEqual(list(d), ["2026-03-05"])
        self.assertEqual(d["2026-03-05"]["k"], "lezione")
        self.assertIn("curva 1", d["2026-03-05"]["focus"])
        self.assertEqual(d["2026-03-05"]["ora"], "21:00")

    def test_sessione_saltata_si_sposta_senza_arretrati(self):
        # oggi e' venerdi' 6; passo gara era mar 10 -> test: gara dom 8 marzo? usiamo gara sab 7: passo gara mer 3 (saltato), qualifica ven 6 (oggi)
        adesso = datetime.datetime(2026, 3, 6, 19, 0)
        p = piano.costruisci([gara("2026-03-07 21:00")], [], None, adesso, libero=False)
        d = giorni(p)
        # sono saltate conoscenza (1/3) e passo gara (3/3): resta UNA sola di recupero (passo gara, la piu' importante) + la qualifica di oggi
        self.assertEqual(len(p["sessioni"]), 1)      # un solo giorno libero (oggi) prima della gara: vince la piu' importante
        self.assertTrue(p["note"])
        # con due giorni liberi: recupero + qualifica
        p2 = piano.costruisci([gara("2026-03-08 21:00")], [], None, adesso, libero=False)
        ks = {s["k"]: s for s in p2["sessioni"]}
        self.assertLessEqual(len(p2["sessioni"]), 2)
        self.assertIn("passo_gara", ks)
        self.assertTrue(ks["passo_gara"]["spostata"])
        self.assertNotIn("conoscenza", ks)      # niente arretrati

    def test_giro_nel_giorno_previsto_non_e_saltata(self):
        adesso = datetime.datetime(2026, 3, 6, 19, 0)
        p = piano.costruisci([gara("2026-03-08 21:00")], ["2026-03-04"], None, adesso, libero=False)
        self.assertFalse(any(s["spostata"] for s in p["sessioni"]))      # il 4/3 era il giorno del passo gara: fatto

    def test_gara_piu_vicina_ha_la_precedenza(self):
        adesso = datetime.datetime(2026, 3, 6, 19, 0)
        voci = [gara("2026-03-09 21:00", "Gara vicina"), gara("2026-03-20 21:00", "Gara lontana")]
        p = piano.costruisci(voci, [], None, adesso, libero=False)
        d = giorni(p)
        primi = [s for s in p["sessioni"] if s["evento"] and s["evento"]["titolo"] == "Gara vicina"]
        self.assertTrue(primi)
        self.assertEqual(d["2026-03-06"]["evento"]["titolo"], "Gara vicina")

    def test_giorni_e_orari_preferiti(self):
        pref = {"giorni": [1, 3], "weekend": [], "ora_sera": "22:30"}
        p = piano.costruisci([], [], pref, ORA)
        self.assertTrue(p["sessioni"])
        for s in p["sessioni"]:
            self.assertIn(datetime.date.fromisoformat(s["data"]).weekday(), (1, 3))
            self.assertEqual(s["ora"], "22:30")

    def test_preferenze_sbagliate_non_rompono(self):
        pf = piano.prefs_valide({"giorni": "boh", "ora_sera": "99:99", "max_settimana": "x", "minuti": 47})
        self.assertEqual(pf["ora_sera"], "21:00")
        self.assertEqual(pf["minuti"], 60 if abs(47 - 60) < abs(47 - 30) else 30)
        self.assertTrue(pf["giorni"] == [] or isinstance(pf["giorni"], list))

    def test_salva_e_rileggi_preferenze(self):
        with tempfile.TemporaryDirectory() as c:
            piano.salva_prefs(c, {"giorni": [0, 2], "ora_sera": "20:15", "weekend": [6]})
            q = piano.carica_prefs(c)
            self.assertEqual(q["giorni"], [0, 2])
            self.assertEqual(q["ora_sera"], "20:15")
            self.assertEqual(q["weekend"], [6])

    def test_un_giorno_una_sessione_e_gare_occupano(self):
        p = piano.costruisci([gara("2026-03-05 21:00"), lezione("2026-03-04 20:00")], [], None, ORA, libero=True)
        date = [s["data"] for s in p["sessioni"]]
        self.assertEqual(len(date), len(set(date)))
        self.assertNotIn("2026-03-05", date)      # giorno di gara
        self.assertNotIn("2026-03-04", date)      # giorno di lezione

    def test_max_per_settimana(self):
        p = piano.costruisci([], [], {"max_settimana": 2}, ORA)
        sett = {}
        for s in p["sessioni"]:
            k = datetime.date.fromisoformat(s["data"]).isocalendar()[:2]
            sett[k] = sett.get(k, 0) + 1
        self.assertTrue(all(n <= 2 for n in sett.values()))

    def test_oggi_gia_fatto(self):
        p = piano.costruisci([], ["2026-03-02"], None, ORA)
        self.assertEqual(giorni(p)["2026-03-02"]["stato"], "fatto")
        self.assertEqual(sum(1 for s in p["sessioni"] if s["data"] == "2026-03-02"), 1)

    def test_lezione_vecchia_non_chiede_nulla(self):
        p = piano.costruisci([lezione("2026-02-20 20:00")], [], None, ORA, libero=False)
        self.assertEqual(p["sessioni"], [])

    def test_lezione_passata_ieri_recupero_oggi(self):
        p = piano.costruisci([lezione("2026-03-01 20:00")], [], None, ORA, libero=False)
        self.assertEqual([s["data"] for s in p["sessioni"]], ["2026-03-02"])      # ieri lezione: domani era oggi

    def test_serata_finita_oggi_slitta(self):
        tardi = datetime.datetime(2026, 3, 2, 23, 0)
        p = piano.costruisci([], [], None, tardi)
        self.assertNotIn("2026-03-02", giorni(p))

    def test_voci_strane_ignorate(self):
        p = piano.costruisci([{"quando": "boh", "tipo": "gara"}, {}, gara("2026-03-10 21:00", fatto=True)], [], None, ORA, libero=False)
        self.assertEqual(p["sessioni"], [])


if __name__ == "__main__":
    unittest.main()
