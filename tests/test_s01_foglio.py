# -*- coding: utf-8 -*-
"""s01: foglio di lavoro della fase PRIMA. Dati INVENTATI."""
import unittest

from simapex import foglio, risposte_radio as R

def giri(n=8, consumo=3.0, tempo=100000, auto="lmu_a", pista="lmu_monza"):
    out = []
    for i in range(n):
        out.append({"auto": auto, "pista": pista, "nome_auto": "Auto Finta", "nome_pista": "Monza", "ts": 1000 + i * 101,
                    "tempo_ms": tempo + (i % 3) * 200, "carburante": 80 - consumo * i, "serbatoio": 200})
    return out

SECCO = {"collegato": True, "meteo": "sereno", "pioggia": 0, "temp_asfalto": 31, "temp_aria": 22}
BAGNATO = {"collegato": True, "pioggia": 0.6, "temp_asfalto": 15, "temp_aria": 12}


class TestFoglio(unittest.TestCase):
    def f(self, minuti=60, **k):
        base = dict(gioco="Le Mans Ultimate", auto="lmu_a", nome_auto="Auto Finta", pista="lmu_monza", nome_pista="Monza",
                    giri_salvati=giri(), meteo=foglio.meteo_di(SECCO), punto_debole="presto")
        base.update(k)
        return foglio.costruisci(minuti, **base)

    def test_campi_del_foglio(self):
        f = self.f()
        for k in ("gioco", "auto", "pista", "meteo", "tipo_sessione", "imposta", "carburante", "gomme", "run", "obiettivo"):
            self.assertTrue(f[k], k)
        self.assertEqual(f["pista"], "Monza")
        self.assertIn("31", f["meteo"])

    def test_carburante_esatto_con_un_giro_di_margine(self):
        f = self.f(60)
        c = f["carburante"]
        self.assertFalse(c["stima"])
        self.assertEqual(c["litri"], 3 * (c["giri"] + 1))
        self.assertIn("1 di margine", c["testo"])
        self.assertIn("dai tuoi 8 giri", c["base"])

    def test_senza_giri_stima_prudente_e_lo_dice(self):
        f = self.f(giri_salvati=[])
        self.assertTrue(f["carburante"]["stima"])
        self.assertIn("stima prudente", f["carburante"]["testo"])
        self.assertTrue(f["avvisi"])

    def test_run_adatti_al_tempo(self):
        n = {m: len(self.f(m)["run"]) for m in (30, 60, 90)}
        self.assertEqual(n, {30: 2, 60: 3, 90: 4})
        self.assertTrue(self.f(30)["run"][0]["testo"].startswith("uscita +"))

    def test_minuti_strani_vanno_al_piu_vicino(self):
        self.assertEqual(foglio.minuti_validi(50), 60)
        self.assertEqual(foglio.minuti_validi("90"), 90)
        self.assertEqual(foglio.minuti_validi("boh"), 60)

    def test_un_solo_obiettivo_dal_punto_debole(self):
        self.assertIn("frenare", self.f(punto_debole="presto")["obiettivo"].lower())
        self.assertIn("costanza", self.f(punto_debole=None)["obiettivo"].lower())
        testi = [r["testo"] for r in self.f(90, punto_debole=None)["run"]]
        self.assertTrue(all(t.count("giri tutti uguali") <= 1 for t in testi))

    def test_gomme_e_meteo(self):
        self.assertIn("Medie", self.f()["gomme"])
        self.assertIn("Wet", self.f(meteo=foglio.meteo_di(BAGNATO))["gomme"])
        s = self.f(meteo=foglio.meteo_di(None))
        self.assertFalse(s["meteo_letto"])

    def test_serbatoio_piccolo(self):
        f = self.f(90, serbatoio=20)
        self.assertEqual(f["carburante"]["litri"], 20)
        self.assertIn("rabbocca", f["carburante"]["testo"])

    def test_gara_a_breve(self):
        g = {"nome": "Gara Finta", "quando": "2026-12-24 21:00", "giorni": 1.2, "durata_min": 40, "litri": None}
        f = self.f(60, gara=g)
        self.assertEqual(f["gara"]["nome"], "Gara Finta")
        self.assertIn("Gara 40 min", f["carburante"]["testo"])
        self.assertIn("Gara Finta", f["imposta"])
        g2 = dict(g, litri=77)
        self.assertEqual(self.f(60, gara=g2)["carburante"]["litri"], 77)

    def test_f1_chili(self):
        f = self.f(gioco="F1 25")
        self.assertEqual(f["carburante"]["unita"], "kg")

    def test_briefing_tre_frasi(self):
        f = self.f()
        b = foglio.briefing(f)
        self.assertEqual(len(b), 3)
        self.assertIn("Monza", b[0])
        self.assertIn("litri", b[1])
        self.assertTrue(b[2].startswith("Un solo obiettivo"))
        self.assertEqual(len(foglio.briefing(None)), 3)

    def test_briefing_a_voce_domanda_fissa(self):
        for frase in ("briefing", "fammi il briefing", "leggimi il foglio", "cosa facciamo oggi"):
            self.assertEqual(R.capisci(frase), "briefing", frase)
        self.assertIn("briefing", R.CODICI)


class TestServer(unittest.TestCase):
    def test_foglio_dati_non_si_rompe(self):
        from simapex import server
        r = server.foglio_dati(60, "")
        self.assertIn("briefing", r)
        self.assertEqual(len(r["briefing"]), 3)
        if r.get("ok"):
            self.assertEqual(r["minuti"], 60)

    def test_radio_briefing(self):
        from simapex import server
        r = server.radio_risposta(codice="briefing", da="test")
        self.assertTrue(r["ok"])
        self.assertTrue(r["testo"])


if __name__ == "__main__":
    unittest.main()
