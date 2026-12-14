import tempfile
import unittest

from simapex import carriera as c, scuola


def giro(i, **k):
    g = {"ts": 2000 + i * 120, "tempo_ms": 120000 + i * 10, "auto": "lmu_ferrari_296_lmgt3_evo", "pista": "lmu_monza", "sess": 0,
         "gioco": c.LMU, "classe": "LMGT3", "lung": 5000, "valido": True,
         "frenate": [{"pos": p, "vin": 250, "vmin": 90, "gas": p + 0.05, "pattina": False, "blocco": None} for p in (0.1, 0.4, 0.7)]}
    g.update(k)
    return g


class TestScuola(unittest.TestCase):
    def test_esercizi_in_ordine_con_giri_nuovi(self):
        with tempfile.TemporaryDirectory() as d:
            s = c.stato(d, c.LMU, [], adesso=1000)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["totale"]), (1, 4))
            giri = [giro(i, valido=i != 0) for i in range(4)]       # fuori pista al primo giro: ne contano 3 su 4
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["ora"]["fatti"]), (1, 3))
            giri.append(giro(4))      # 4 giri buoni su 5: basta, un giro sbagliato non azzera tutto
            self.assertIn("superato", c.radio(d, giri))
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["scuola"]["ora"]["n"], s["scuola"]["superati"]), (2, 1))

    def test_frenata_e_blocchi(self):
        uguali = [giro(i) for i in range(4)]
        self.assertEqual(scuola.conta(scuola._es("frenata", 4, 25), uguali)[-1], 4)
        lontano = giro(4, frenate=[dict(f, pos=f["pos"] + 0.02) for f in uguali[0]["frenate"]])      # 100 m dopo
        self.assertLess(scuola.conta(scuola._es("frenata", 4, 25), uguali + [lontano])[-1], 4)
        blocco = giro(4, frenate=[dict(uguali[0]["frenate"][0], blocco=1)])
        # un bloccaggio in un giro è tollerato (mai «zero errori»): il giro conta ancora
        self.assertEqual(scuola.conta(scuola._es("blocchi", 4), uguali + [blocco], scuola.GR_FATTO)[-1], 5)
        troppi = giro(4, frenate=[dict(f, blocco=1) for f in uguali[0]["frenate"]])      # 3 bloccaggi in un giro
        self.assertEqual(scuola.conta(scuola._es("blocchi", 4), uguali + [troppi], scuola.GR_FATTO)[-1], 4)

    def test_pattinamento_tollerato_e_mai_zero(self):
        gas = scuola._es("gas", 5)
        for gr in range(scuola.GR_MAX + 1):
            self.assertGreaterEqual(scuola.GR_PER_GIRO[gr][2], 1)       # nessun gradino chiede zero errori
        # Otto pattina in uscita in 3 curve su 7 in ogni giro: è il suo livello di oggi
        reali = [giro(i, frenate=[dict(f, pattina=n < 2) for n, f in enumerate(giro(i)["frenate"])]) for i in range(5)]
        self.assertEqual(scuola.conta(gas, reali, 2)[-1], 5)             # 2 pattinamenti per giro: ok al gradino di partenza
        self.assertEqual(scuola.conta(gas, reali, 3)[-1], 0)             # 2 pattinamenti per giro: troppi al gradino dopo

    def test_gradini_su_dopo_due_riusciti_e_mai_giu(self):
        g = {"livello": 1, "dal": 0}
        brutti = lambda i0: [giro(i, frenate=[dict(f, pattina=True) for f in giro(i)["frenate"]]) for i in range(i0, i0 + 5)]
        buoni = lambda i0: [giro(i) for i in range(i0, i0 + 5)]
        lista = scuola.ESERCIZI[c.LMU][1]
        i_gas = next(i for i, e in enumerate(lista) if e["tipo"] == "gas")
        for i in range(i_gas):
            g.setdefault("scuola", scuola.stato_di(g))["fatti"][str(i)] = "10/12"
        s = scuola.stato_di(g)
        s["da"] = 0
        k = str(i_gas)
        scuola.aggiorna(g, c.LMU, [buoni(0)], 5000)
        self.assertEqual((s["gr"].get(k, scuola.GR_INIZIO), s["ok"][k]), (scuola.GR_INIZIO, 1))     # primo riuscito: si ripete uguale
        scuola.aggiorna(g, c.LMU, [buoni(10)], 9000)
        self.assertEqual(s["gr"][k], scuola.GR_INIZIO + 1)                                        # secondo: sale
        for n in range(4):                                                                      # sessioni senza riuscire: l'obiettivo NON si facilita mai da solo
            scuola.aggiorna(g, c.LMU, [brutti(100 + n * 10)], 20000 + n, chiusa=True)
        self.assertEqual(s["gr"][k], scuola.GR_INIZIO + 1)
        self.assertNotIn("Più facile", s.get("nota", ""))
        self.assertEqual(scuola.vista(g, c.LMU, {"testo": "x", "buone": 0, "servono": 2})["supera"].count("più facili da soli"), 0)

    def test_giri_per_una_sessione_di_dieci_minuti(self):
        self.assertEqual(scuola.giri_per_sessione(106000), 5)
        self.assertEqual(scuola.giri_per_sessione(210000), 3)
        for gr in range(scuola.GR_MAX + 1):
            for e in [x for v in scuola.ESERCIZI[c.LMU] for x in v]:
                k, m = scuola._km(e, gr, 106000)
                self.assertLessEqual(m * 106000, 10 * 60000 + 60000)
                self.assertLessEqual(k, m)

    def test_debrief_dice_bene_male_e_prossimo(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            giri = [giro(i, valido=i < 3) for i in range(6)]
            s = c.azione(d, c.LMU, giri, "chiudi", adesso=giri[-1]["ts"] + 10)
            b = s["debrief"]
            self.assertTrue(b["bene"] and b["migliora"] and b["esercizio"])
            self.assertIn("Limiti pista", " ".join(b["migliora"]))
            self.assertFalse(b["visto"])
            self.assertTrue(c.azione(d, c.LMU, giri, "visto", adesso=giri[-1]["ts"] + 20)["debrief"]["visto"])

    def test_sessione_numerica_del_gioco(self):
        self.assertEqual([c.tipo_da(x) for x in (0, 1, 2, 3)], ["prove", "qualifica", "gara", None])

    def test_ogni_livello_ha_da_3_a_5_esercizi(self):
        for gioco, livelli in c.SCALE.items():
            self.assertEqual(len(scuola.ESERCIZI[gioco]), len(livelli))
            for v in scuola.ESERCIZI[gioco]:
                self.assertTrue(3 <= len(v) + 1 <= 5)
