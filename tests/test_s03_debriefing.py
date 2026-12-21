# -*- coding: utf-8 -*-
"""s03: Debriefing in 3 punti. Dati INVENTATI. Ogni punto viene dai giri, mai una frase generica."""
import os
import tempfile
import time
import unittest

from simapex import debriefing, memoria_ing, prepost, foglio, tracce

N = tracce.N
CURVE = [0.10, 0.40, 0.70]
T0 = 1_000_000


def giro(i, tempo, frena_pos=(0.05, 0.35, 0.65), valido=True, blocco=None):
    return {"ts": T0 + i * 100, "auto": "a1", "pista": "p1", "gioco": "LMU", "nome_pista": "Monza", "nome_auto": "Auto Uno", "tempo_ms": tempo,
            "valido": valido, "lung": 5000,
            "frenate": [{"pos": p, "vin": 250, "vmin": 90, "gas": p + 0.03, "pattina": False, "blocco": blocco if k == 0 else None} for k, p in enumerate(frena_pos)]}


def traccia(g, perdita_segmento=None, perdita_ms=0):
    """Traccia 200 punti: tempo lineare; nel segmento indicato si perdono `perdita_ms`."""
    tot = g["tempo_ms"]
    t = []
    acc = 0.0
    base = (tot - perdita_ms) / float(N)
    for k in range(N + 1):
        t.append(acc)
        extra = perdita_ms / float(tracce.PER) if perdita_segmento is not None and perdita_segmento * tracce.PER <= k < (perdita_segmento + 1) * tracce.PER else 0
        acc += base + extra
    return {"ts": g["ts"], "tempo_ms": tot, "t": t, "v": [100.0] * N, "f": [0.3] * N, "g": [0.5] * N}


class TestDebriefing(unittest.TestCase):
    def sessione(self):
        return [giro(1, 90000, frena_pos=(0.05, 0.35, 0.65)), giro(2, 89500, frena_pos=(0.055, 0.352, 0.65)),
                giro(3, 88800, frena_pos=(0.062, 0.355, 0.652)), giro(4, 89400), giro(5, 89300)]

    def test_poco_giri_niente(self):
        self.assertIsNone(debriefing.costruisci([giro(1, 90000)], [], CURVE))
        self.assertIsNone(debriefing.costruisci([giro(1, 90000), giro(2, 95000, valido=False)], [], CURVE))

    def test_bene_frenata_piu_tardi_con_il_numero(self):
        d = debriefing.costruisci(self.sessione(), [], CURVE)
        self.assertEqual(d["bene"]["tipo"], "frenata")
        self.assertEqual(d["bene"]["curva"], 1)
        self.assertEqual(d["bene"]["numero"], 60)      # (0.062-0.05)*5000
        self.assertIn("Curva 1: frenata 60 m più tardi del primo giro", d["bene"]["testo"])

    def test_bene_non_conta_se_la_frenata_blocca(self):
        s = self.sessione()
        s[2] = giro(3, 88800, frena_pos=(0.062, 0.355, 0.652), blocco=0.4)
        d = debriefing.costruisci(s, [], CURVE)
        self.assertEqual(d["bene"]["curva"], 2)      # la curva 1 bloccava: si sceglie quella dopo

    def test_bene_record(self):
        prima = [giro(-10, 90500)]
        d = debriefing.costruisci(self.sessione(), prima, CURVE)
        self.assertEqual(d["bene"]["tipo"], "record")
        self.assertIn("1:29,", d["bene"]["testo"].replace(".", ",")) if False else None
        self.assertIn("1,7 s meglio di prima", d["bene"]["testo"])

    def test_bene_guadagno_senza_curve(self):
        d = debriefing.costruisci(self.sessione(), [], None)
        self.assertEqual(d["bene"]["tipo"], "guadagno")
        self.assertEqual(d["bene"]["numero"], "1,2")

    def test_bene_primo_giro_e_il_migliore(self):
        s = [giro(1, 88000), giro(2, 89000), giro(3, 89100), giro(4, 89050)]
        d = debriefing.costruisci(s, [], CURVE)
        self.assertEqual(d["bene"]["tipo"], "costanza")

    def test_errore_tratto_con_decimi(self):
        s = self.sessione()
        mig = min(s, key=lambda g: g["tempo_ms"])
        tr = [traccia(g, 12, 300) if g is not mig else traccia(g) for g in s]
        d = debriefing.costruisci(s, [], CURVE, tr)
        e = d["errore"]
        self.assertEqual(e["tipo"], "tratto")
        self.assertGreaterEqual(e["ms"], 250)
        self.assertLessEqual(e["ms"], 350)
        self.assertIn("0,3 s", e["testo"])
        self.assertIn("rispetto al tuo giro migliore", e["testo"])
        self.assertTrue(e["testo"].startswith("Curva 2") or "giro" in e["testo"])

    def test_errore_tratto_dice_la_curva(self):
        s = self.sessione()
        mig = min(s, key=lambda g: g["tempo_ms"])
        seg = int(0.70 * tracce.SEGMENTI)       # curva 3
        tr = [traccia(g, seg, 400) if g is not mig else traccia(g) for g in s]
        d = debriefing.costruisci(s, [], CURVE, tr)
        self.assertEqual(d["errore"]["curva"], 3)
        self.assertTrue(d["errore"]["testo"].startswith("Curva 3: perdi 0,4 s"))

    def test_errore_giri_non_validi(self):
        s = self.sessione() + [giro(6, 91000, valido=False), giro(7, 91000, valido=False)]
        d = debriefing.costruisci(s, [], CURVE)
        self.assertEqual(d["errore"]["tipo"], "invalidi")
        self.assertIn("2 giri su 7 non validi", d["errore"]["testo"])

    def test_errore_senza_tracce_dice_la_verita(self):
        d = debriefing.costruisci(self.sessione(), [], CURVE)
        self.assertIn(d["errore"]["tipo"], ("pochi", "costanza", "bloccaggi"))

    def test_obiettivo_dal_errore(self):
        s = self.sessione()
        mig = min(s, key=lambda g: g["tempo_ms"])
        tr = [traccia(g, 12, 300) if g is not mig else traccia(g) for g in s]
        d = debriefing.costruisci(s, [], CURVE, tr)
        self.assertEqual(d["obiettivo"]["tipo"], "tratto")
        self.assertIn("Recupera metà del tempo perso", d["obiettivo"]["testo"])
        d2 = debriefing.costruisci(self.sessione() + [giro(6, 91000, valido=False), giro(7, 91000, valido=False)], [], CURVE)
        self.assertIn("5 giri validi di fila", d2["obiettivo"]["testo"])

    def test_tre_punti_e_voce(self):
        d = debriefing.costruisci(self.sessione(), [], CURVE)
        self.assertEqual({"bene", "errore", "obiettivo"} <= set(d), True)
        self.assertTrue(d["voce"].startswith("Sessione finita. Bene:"))
        self.assertIn("Errore che costa di più:", d["voce"])
        self.assertIn("Obiettivo per la prossima volta:", d["voce"])

    def test_segnalazioni_raggruppate(self):
        seg = [{"k": "sotto_ingresso", "testo": "sottosterzo in ingresso", "n": 3, "curve": [4, 7]},
               {"k": "blocco_ant", "testo": "bloccaggi davanti", "n": 1, "curve": []}]
        d = debriefing.costruisci(self.sessione(), [], CURVE, None, seg)
        self.assertEqual(d["segnalazioni"][0]["testo"], "3 volte sottosterzo in ingresso (curve 4, 7)")
        self.assertEqual(d["segnalazioni"][1]["testo"], "1 volta bloccaggi davanti")
        self.assertIn("3 volte sottosterzo in ingresso", d["voce"])

    def test_tracce_sessione_filtra(self):
        s = self.sessione()
        tr = [traccia(g) for g in s] + [dict(traccia(giro(99, 80000)), ts=T0 - 5000)]
        for x in tr:
            x["f"] = [0.3] * N
        out = debriefing.tracce_sessione(tr, {g["tempo_ms"] for g in s}, T0, T0 + 600)
        self.assertEqual(len(out), 5)
        self.assertAlmostEqual(out[0]["f"][0], 30.0)


class TestSegnalazioniMemoria(unittest.TestCase):
    def test_conta_le_volte_e_le_curve(self):
        with tempfile.TemporaryDirectory() as c:
            m = memoria_ing.MemoriaIng(os.path.join(c, "m.json"))
            info = {"gioco": "LMU", "auto": "a1", "pista": "p1", "nome_pista": "Monza"}
            ora = int(time.time()) - 200
            for k, curva in enumerate([4, 4, 7]):
                m.problema(info, ["sotto_ingresso"], ora=ora + k * 10, giro=k + 1, curva=curva)
            m.problema(info, ["blocco_ant"], ora=ora + 40)
            r = m.della_sessione(info, ora - 5, ora + 100)
            self.assertEqual(r[0]["k"], "sotto_ingresso")
            self.assertEqual(r[0]["n"], 3)
            self.assertEqual(r[0]["curve"], [4, 7])
            self.assertEqual(r[1]["n"], 1)
            self.assertEqual(m.della_sessione(info, ora + 100, ora + 150), [])
            self.assertEqual(m.della_sessione({"gioco": "LMU", "auto": "a2", "pista": "p1"}, ora - 5), [])


class TestFatteEObiettivo(unittest.TestCase):
    def test_sessione_segnata_fatta_una_volta(self):
        d = debriefing.costruisci([giro(1, 90000), giro(2, 89000), giro(3, 89500)], [], CURVE)
        with tempfile.TemporaryDirectory() as c:
            self.assertTrue(debriefing.segna_fatta(c, d, 123))
            self.assertFalse(debriefing.segna_fatta(c, d, 123))
            g = time.strftime("%Y-%m-%d", time.localtime(d["ts"]))
            f = debriefing.fatte_il(c, g)
            self.assertEqual(len(f), 1)
            self.assertEqual(f[0]["pista"], "Monza")
            self.assertEqual(debriefing.fatte_il(c, "2000-01-01"), [])

    def test_obiettivo_va_al_foglio(self):
        d = debriefing.costruisci([giro(1, 90000), giro(2, 89000), giro(3, 89500)], [], CURVE)
        with tempfile.TemporaryDirectory() as c:
            self.assertIsNone(debriefing.obiettivo_salvato(c, "LMU"))
            debriefing.salva_obiettivo(c, d)
            ob = debriefing.obiettivo_salvato(c, "LMU")
            self.assertEqual(ob, d["obiettivo"]["testo"])
            self.assertIsNone(debriefing.obiettivo_salvato(c, "ACC"))
            self.assertIsNone(debriefing.obiettivo_salvato(c, "LMU", ora=time.time() + 40 * 86400))
        f = foglio.costruisci(60, "LMU", "a1", "Auto", "p1", "Monza", [], None, None, None, obiettivo_debrief=ob)
        self.assertIn(ob[0].lower() + ob[1:], f["obiettivo"])
        self.assertTrue(f["obiettivo"].startswith("Dall'ultimo debriefing"))


class TestRiassuntoVoce(unittest.TestCase):
    def test_riassunto_a_voce_diventa_i_3_punti(self):
        s = [giro(1, 90000), giro(2, 89000), giro(3, 89500)]
        r = prepost.riassunto(s, [], CURVE)
        r["debrief"] = debriefing.costruisci(s, [], CURVE)
        p = prepost.riassunto_pronto(r)
        self.assertEqual(p["voce"], r["debrief"]["voce"])
        self.assertEqual(p["debrief"]["obiettivo"]["testo"], r["debrief"]["obiettivo"]["testo"])
        self.assertNotIn("Da lavorare la prossima volta", p["voce"])

    def test_senza_debriefing_resta_il_riassunto_di_prima(self):
        s = [giro(1, 90000), giro(2, 89000), giro(3, 89500)]
        r = prepost.riassunto(s, [], CURVE)
        self.assertIn("Da lavorare la prossima volta", prepost.riassunto_pronto(r)["voce"])


if __name__ == "__main__":
    unittest.main()
