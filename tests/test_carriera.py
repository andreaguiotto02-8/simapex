import tempfile
import unittest

from simapex import carriera as c


def giro(ts, t=120000, classe="LMGT3", pista="lmu_autodromo_nazionale_monza", auto="lmu_ferrari_296_lmgt3_evo", **k):
    g = {"ts": ts, "tempo_ms": t, "auto": auto, "pista": pista, "sess": 0, "gioco": c.LMU, "classe": classe, "lung": 5793,
         "valido": True, "carburante": 90 - (ts % 100000) / 120.0 * 3, "serbatoio": 100, "frenate": []}
    g.update(k)
    return g


def serie(da, n, **k):
    return [giro(da + i * 120, **k) for i in range(n)]


class TestCarriera(unittest.TestCase):
    def test_scelta_libera_e_promozione(self):
        with tempfile.TemporaryDirectory() as d:
            ora, giri = 1000, []
            s = c.stato(d, c.LMU, giri, adesso=ora)
            self.assertEqual((s["briefing"]["tappa"], s["briefing"]["fonte"], s["briefing"]["pista"]), ("prove", "consiglio", "Monza"))
            self.assertEqual(s["domanda"]["id"], "auto")
            for _ in range(2):
                s = c.azione(d, c.LMU, giri, "scegli", {"pista": "Imola", "classe": "LMGT3", "tipo": "gara"}, adesso=ora)
                b = s["briefing"]
                self.assertEqual((b["fonte"], b["pista"], b["tappa"]), ("tua", "Imola", "gara"))
                giri = giri + serie(ora + 10, b["giri"], pista="lmu_imola", sess=2)
                ora = giri[-1]["ts"] + 60
                s = c.azione(d, c.LMU, giri, "chiudi", adesso=ora)
                self.assertEqual(len(s["debrief"]["punti"]), 3)
            self.assertEqual((s["briefing"]["livello_n"], s["punti"], s["briefing"]["fonte"]), (2, 50, "consiglio"))
            self.assertIn("PROMOSSO", s["debrief"]["prossimo"])

    def test_si_adatta_al_gioco(self):
        with tempfile.TemporaryDirectory() as d:
            live = {"collegato": True, "gioco": c.LMU, "pista": "lmu_sebring", "auto": "lmu_ferrari_499p",
                    "nome_auto": "Ferrari 499P", "classe": "Hyper", "sessione": "Qualifica"}
            b = c.stato(d, c.LMU, [], adesso=1000, live=live)["briefing"]
            self.assertEqual((b["fonte"], b["pista"], b["auto"], b["tappa"]), ("gioco", "Sebring", "Ferrari 499P", "qualifica"))
            self.assertIn("impegnativa", b["nota"])

    def test_cambio_pista_chiude_la_sessione_di_prima(self):
        with tempfile.TemporaryDirectory() as d:
            n = c.stato(d, c.LMU, [], adesso=1000)["briefing"]["giri"]
            giri = serie(1100, n) + serie(1100 + n * 120, 2, pista="lmu_imola")
            for dopo in (10, 20):          # la seconda volta non deve fare doppioni
                s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + dopo)
                self.assertEqual((s["briefing"]["pista"], s["fatti"], len(s["storico"])), ("Imola", 2, 1))

    def test_pochi_giri_niente_punti(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            s = c.azione(d, c.LMU, serie(1100, 2), "chiudi", adesso=1500)
            self.assertEqual((s["punti"], s["fatti"]), (0, 0))
            self.assertIn("ne servono", s["debrief"]["punti"][0])

    def test_debrief_da_solo(self):
        with tempfile.TemporaryDirectory() as d:
            c.stato(d, c.LMU, [], adesso=1000)
            s = c.stato(d, c.LMU, serie(1100, 14), adesso=1100 + 14 * 120 + 3600)
            self.assertIsNotNone(s["debrief"])
            self.assertEqual((s["fatti"], len(s["storico"])), (0, 1))

    def test_cambio_sessione_nel_gioco(self):
        with tempfile.TemporaryDirectory() as d:
            n = c.stato(d, c.LMU, [], adesso=1000)["briefing"]["giri"]
            giri = serie(1100, n, sess="Prove libere") + serie(1100 + n * 120, 2, sess="Qualifica")
            s = c.stato(d, c.LMU, giri, adesso=giri[-1]["ts"] + 10)
            self.assertEqual((s["briefing"]["tappa"], s["fatti"], s["storico"][0]["tappa"]), ("qualifica", 2, "prove"))

    def test_risposte_altra_proposta_e_modifica(self):
        with tempfile.TemporaryDirectory() as d:
            s = c.azione(d, c.LMU, [], "risposta", {"id": "livello", "scelte": ["Guido già le hypercar"]}, adesso=1000)
            self.assertEqual(s["briefing"]["classe"], "Hyper")
            prima = s["briefing"]["pista"]
            s = c.azione(d, c.LMU, [], "altra", adesso=1001)
            self.assertNotEqual(s["briefing"]["pista"], prima)
            s = c.azione(d, c.LMU, [], "modifica", "Barra davanti -1", adesso=1003)
            self.assertEqual(s["briefing"]["da_provare"], "Barra davanti -1")
            s = c.azione(d, c.LMU, [], "risposta", {"id": "piste", "scelte": ["Spa"]}, adesso=1004)
            self.assertEqual(s["briefing"]["pista"], "Spa")

    def test_acc_f1_e_radio(self):
        with tempfile.TemporaryDirectory() as d:
            for g in (c.ACC, c.F1):
                self.assertEqual(c.stato(d, g, [], adesso=1000)["briefing"]["gioco"], g)
            s = c.stato(d, c.LMU, [], adesso=1000)
            n = s["briefing"]["giri"]
            self.assertIn("Programma finito", c.radio(d, serie(1100, n)))
            self.assertIsNone(c.radio(d, serie(1100, 1)))

    def test_carriere_separate_e_profilo_unico(self):
        with tempfile.TemporaryDirectory() as d:
            s = c.stato(d, c.ACC, [], adesso=1000)
            self.assertEqual((s["briefing"]["livelli"], s["scala"][-1]["nome"]), (4, "GT3 da campionato"))
            self.assertEqual([x["livelli"] for x in s["carriere"]], [5, 4, 3])
            self.assertNotEqual(s["domanda"]["id"], "auto")       # le domande sulle auto di LMU non si fanno in ACC
            f = c.stato(d, c.F1, [], adesso=1000)
            self.assertTrue(f["briefing"]["solo_dati"])
            self.assertIn("raccolgono i dati", f["briefing"]["setup_testo"])
            # un punto debole visto in un gioco diventa il consiglio dell'ingegnere anche negli altri
            frenata = [{"pos": 0.2, "vin": 250, "vmin": 90, "gas": 0.25, "blocco": 0, "pattina": False}]
            giri = serie(1100, 6, gioco=c.ACC, pista="monza", auto="porsche_991ii_gt3_r", classe="GT3", frenate=frenata, lung=5793)
            c.azione(d, c.ACC, giri, "chiudi", adesso=giri[-1]["ts"] + 60)
            altro = c.stato(d, c.LMU, [], adesso=giri[-1]["ts"] + 100)
            self.assertEqual(altro["pilota"]["debole"], "frenata (ruote bloccate)")
            self.assertIn("bloccare le ruote", altro["briefing"]["coach"])
            self.assertEqual(altro["pilota"]["giochi"], [c.ACC])

    def test_piste(self):
        self.assertTrue(c.pista_e("Spa", {"pista": "lmu_circuit_de_spa_francorchamps"}))
        self.assertTrue(c.pista_e("Spa", {"pista": "Spa"}))
        self.assertFalse(c.pista_e("Spa", {"pista": "lmu_circuito_de_españa"}))
        self.assertTrue(c.pista_e("Interlagos", {"pista": "lmu_autódromo_josé_carlos_pace"}))


if __name__ == "__main__":
    unittest.main()


class TestInsegnante(unittest.TestCase):
    """q06: l'insegnante alterna prove libere da solo e weekend di gara, con pista, auto, durata e perché."""

    def _fai(self, d, giri, ora, gioco=c.LMU):
        b = c.stato(d, gioco, giri, adesso=ora)["briefing"]
        nuovi = serie(ora + 10, b["giri"], sess=c.TAPPE.index(b["tappa"]))
        giri = giri + nuovi
        ora = giri[-1]["ts"] + 60
        s = c.azione(d, gioco, giri, "chiudi", adesso=ora)
        return b, s, giri, ora

    def test_alterna_libere_e_weekend(self):
        with tempfile.TemporaryDirectory() as d:
            ora, giri = 1000, []
            sequenza = []
            for _ in range(7):
                b, s, giri, ora = self._fai(d, giri, ora)
                sequenza.append((b["consiglio"]["tipo"], b["tappa"]))
            self.assertEqual(sequenza[:5], [("libera", "prove"), ("libera", "prove"), ("weekend", "prove"),
                                            ("weekend", "qualifica"), ("weekend", "gara")])
            self.assertEqual(sequenza[5], ("libera", "prove"))          # dopo il weekend si torna ad allenarsi
            self.assertIn("Prossima volta", s["debrief"]["prossimo"])

    def test_scheda_chiara(self):
        with tempfile.TemporaryDirectory() as d:
            k = c.stato(d, c.LMU, [], adesso=1000)["briefing"]["consiglio"]
            self.assertEqual((k["titolo"], k["pista"], k["auto"]), ("PROVA LIBERA", "Monza", "Ferrari 296 LMGT3"))
            self.assertTrue(k["obiettivo"].startswith("Impara") and "Monza" in k["obiettivo"])
            self.assertEqual(len(k["perche"]), 2)
            self.assertIn("minuti", k["durata"][0][1])
            f = c.stato(d, c.F1, [], adesso=1000)["briefing"]["consiglio"]
            self.assertEqual((f["titolo"], f["pista"]), ("PROVA LIBERA", "Austria"))

    def test_durata_cresce_con_il_livello(self):
        g1 = c._durata(c.LMU, 0, 90, "Monza")["gara_min"]
        g5 = c._durata(c.LMU, 4, 90, "Monza")["gara_min"]
        self.assertTrue(10 <= g1 <= 15 < g5)
        self.assertLessEqual(c._durata(c.LMU, 4, 30, "Monza")["gara_min"], 20)   # sta nel tempo che hai
        self.assertEqual(c._durata(c.F1, 0, 45, "Austria")["f1_distanza"], "5 giri")


class TestGaraVicina(unittest.TestCase):
    """q28b: se tra poco c'e' una gara in calendario, la sessione consigliata e' sulla sua pista, con il suo formato."""

    def setUp(self):
        self.vecchio = c.GARA_VICINA[0]
        c.GARA_VICINA[0] = lambda gioco, adesso: {
            "corta": "Imola", "pista": "Imola (WEC)", "quando": "2027-01-05 21:15", "giorni": 20, "nome": "MBM LMGT3 Manufacturers Cup",
            "sessioni": [{"tipo": "Prove", "durata": "10m"}, {"tipo": "Qualifica", "durata": "15m"}, {"tipo": "Gara", "durata": "60m"}]}

    def tearDown(self):
        c.GARA_VICINA[0] = self.vecchio

    def test_pista_della_gara_per_prima(self):
        with tempfile.TemporaryDirectory() as d:
            b = c.stato(d, c.LMU, [], adesso=1000)["briefing"]
            self.assertEqual((b["fonte"], b["pista"]), ("consiglio", "Imola"))
            self.assertIn("5/1", b["consiglio"]["perche"][0])
            self.assertIn("tra 20 giorni", b["consiglio"]["perche"][0])

    def test_senza_gara_come_prima(self):
        c.GARA_VICINA[0] = None
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(c.stato(d, c.LMU, [], adesso=1000)["briefing"]["pista"], "Monza")

    def test_gara_di_un_altro_gioco_non_conta(self):
        with tempfile.TemporaryDirectory() as d:
            b = c.stato(d, c.ACC, [], adesso=1000)["briefing"]
            self.assertNotIn("MBM", " ".join(b["consiglio"]["perche"]))

    def test_formato_vero_della_gara(self):
        self.assertEqual(c._durate_gara({"sessioni": [{"tipo": "Prove", "durata": "10m"}, {"tipo": "Qualifica", "durata": "15m"},
                                                      {"tipo": "Gara", "durata": "1h"}]}),
                         [["Prove libere", "10 minuti"], ["Qualifica", "15 minuti"], ["Gara", "60 minuti"]])
        self.assertEqual(c._durate_gara({"sessioni": [{"tipo": "Gara", "durata": "60m"}]}), [])      # incompleto: si tiene il formato solito

    def test_pista_dal_testo_del_calendario(self):
        self.assertEqual(c.corta_da_testo("Imola (WEC)"), "Imola")
        self.assertEqual(c.corta_da_testo("Spa-Francorchamps (WEC)"), "Spa")
        self.assertIsNone(c.corta_da_testo("Pista Inventata"))

    def test_litri_nel_briefing_della_gara(self):
        with tempfile.TemporaryDirectory() as d:
            giri = [giro(1000 + i * 114, t=113000, carburante=round(80 - 3.1 * i, 2), energia=round(92 - 3.8 * i, 1))
                    for i in range(5)]
            c.GARA_VICINA[0] = None
            b = c.azione(d, c.LMU, giri, "scegli", {"pista": "Monza", "classe": "LMGT3", "tipo": "gara"}, adesso=1000 + 5 * 114 + 7 * 86400)["briefing"]
            self.assertEqual(b["tappa"], "gara")
            self.assertTrue(any("litri" in x and "non partire con il pieno" in x for x in b["passi"]), b["passi"])
