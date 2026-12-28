# -*- coding: utf-8 -*-
"""k03: la radio dell'ingegnere rifatta. Parla da sola poco e solo con dati veri; risponde a Otto senza IA; l'IA ha 4 secondi.
Tutte le frasi di prova sono inventate."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simapex import box_radio, radio_ai, radio_auto, regia_radio, risposte_radio, server

BASE = {"collegato": True, "stato_codice": 2, "gioco": "Le Mans Ultimate", "auto": "lmu_x", "pista": "lmu_y", "sessione": 2,
        "giri_completati": 3, "velocita": 200.0, "in_box": False}


def st(**k):
    d = dict(BASE)
    d.update(k)
    return d


def tipi(eventi):
    return [e["tipo"] for e in eventi]


class Gara:
    """Un giro dopo l'altro con i tempi: ritorna gli eventi di ogni tick."""

    def __init__(self, **base):
        self.s = radio_auto.Spontanea()
        self.base = base

    def tick(self, **k):
        d = dict(self.base)
        d.update(k)
        return self.s.valuta(st(**d))


class TestBenzina(unittest.TestCase):
    def test_a_5_e_a_2_giri_dalla_fine_del_carburante(self):
        g = Gara(sessione=0, consumo_giro=2.0, giri_completati=4)
        self.assertEqual(g.tick(carburante=40.0), [])
        e = g.tick(carburante=10.0)                                # 5 giri
        self.assertEqual(tipi(e), ["carb"])
        self.assertIn("5 giri", e[0]["testo"])
        self.assertEqual(g.tick(carburante=9.0), [])               # non si ripete
        e = g.tick(carburante=4.0)                                 # 2 giri
        self.assertEqual(tipi(e), ["carb"])
        self.assertIn("2 giri", e[0]["testo"])

    def test_se_non_arrivi_al_traguardo(self):
        g = Gara(giri_totali=20, giri_completati=10, consumo_giro=2.0)
        e = g.tick(carburante=30.0)                                # 15 giri di benzina, ne mancano 10: arrivi
        self.assertEqual(e, [])
        e = g.tick(carburante=26.0, giri_completati=10, giri_totali=20)       # 13 giri: arrivi ancora
        self.assertEqual(e, [])
        e = g.tick(carburante=16.0, giri_totali=20)                # 8 giri, ne mancano 10: non basta
        self.assertIn("save", tipi(e))
        self.assertTrue([x for x in e if x["tipo"] == "save"][0]["ko"])

    def test_se_la_gara_finisce_prima_della_benzina_niente_allarmi(self):
        g = Gara(giri_totali=20, giri_completati=17, consumo_giro=2.0)
        self.assertEqual(g.tick(carburante=10.0), [])              # 5 giri di benzina, 3 alla fine: si arriva con margine

    def test_mai_da_fermo(self):
        g = Gara(sessione=0, consumo_giro=2.0)
        self.assertEqual(g.tick(carburante=4.0, velocita=0.0), [])
        self.assertEqual(g.tick(carburante=4.0, in_box=True), [])

    def test_dopo_il_rifornimento_si_riparte_da_capo(self):
        g = Gara(sessione=0, consumo_giro=2.0)
        g.tick(carburante=10.0)
        self.assertEqual(g.tick(carburante=60.0), [])
        self.assertEqual(tipi(g.tick(carburante=9.0)), ["carb"])

    def test_dato_mancante_nessun_errore(self):
        g = Gara(sessione=0)
        self.assertEqual(g.tick(carburante=None, consumo_giro=None), [])
        self.assertEqual(g.tick(carburante="boh", consumo_giro="x"), [])


class TestBandiere(unittest.TestCase):
    def test_gialla_blu_safety_car_una_volta(self):
        g = Gara()
        self.assertEqual(g.tick(bandiera=None), [])
        e = g.tick(bandiera="gialla")
        self.assertEqual(tipi(e), ["bg"])
        self.assertEqual(g.tick(bandiera="gialla"), [])
        self.assertEqual(tipi(g.tick(bandiera="blu")), ["bb"])
        self.assertEqual(tipi(g.tick(bandiera=None, safety_car="safety car")), ["sc"])

    def test_penalita_e_track_limits_vicini(self):
        g = Gara(avvisi_taglio=0)
        self.assertEqual(g.tick(avvisi_taglio=0), [])
        self.assertEqual(tipi(g.tick(avvisi_taglio=1)), ["tl"])
        e = g.tick(avvisi_taglio=2)
        self.assertEqual(tipi(e), ["tl"])
        self.assertIn("penalità", e[0]["testo"])
        self.assertEqual(tipi(g.tick(avvisi_taglio=2, penalita=1)), ["pen"])

    def test_priorita_uno(self):
        g = Gara()
        g.tick()
        self.assertEqual(g.tick(bandiera="gialla")[0]["priorita"], 1)


class TestDistacchi(unittest.TestCase):
    def giro(self, g, n, dav, die, **k):
        return g.tick(giri_completati=n, distacco_davanti_ms=dav, distacco_dietro_ms=die, **k)

    def test_solo_in_gara(self):
        for ses in (0, 1, 3):
            g = Gara(sessione=ses)
            self.giro(g, 3, 2000, 3000)
            self.assertEqual(self.giro(g, 4, 5000, 1000), [], "sessione %d" % ses)

    def test_si_dice_se_cambia_di_oltre_mezzo_secondo_o_ogni_3_giri(self):
        g = Gara()
        self.giro(g, 3, 2000, 3000)                                    # primo giro osservato: parte il conto
        e = self.giro(g, 4, 2000, 3000)                                # già detto sopra? no: la prima volta si dice
        pieno = [self.giro(g, 5 + i, 2000 + 100 * i, 3000) for i in range(2)]
        self.assertEqual(pieno, [[], []], "cambia di poco: zitta")
        e = self.giro(g, 7, 2900, 3000)                                # >0,5 s dall'ultimo detto
        self.assertEqual(tipi(e), ["dist"])
        self.assertEqual(self.giro(g, 8, 2950, 3000), [])
        self.assertEqual(self.giro(g, 9, 2950, 3010), [])
        self.assertEqual(tipi(self.giro(g, 10, 2950, 3010)), ["dist"])      # 3 giri dopo

    def test_testo_corto_e_con_i_numeri_veri(self):
        g = Gara()
        self.assertEqual(self.giro(g, 3, 1234, 800), [])               # il primo tick fissa il giro di partenza
        e = self.giro(g, 4, 1234, 800)
        self.assertEqual(e[0]["testo"], "Davanti 1,2, dietro 0,8 secondi.")

    def test_nessun_dato_nessun_avviso(self):
        g = Gara()
        self.assertEqual(self.giro(g, 3, None, None), [])
        self.assertEqual(self.giro(g, 4, None, None), [])


class TestGiroMigliore(unittest.TestCase):
    def chiudi(self, g, n, ms, **k):
        return g.tick(giri_completati=n, ultimo_giro_ms=ms, **k)

    def test_mai_il_primo_giro_nemmeno_se_lento(self):
        g = Gara(giri_completati=0)
        g.tick(giri_completati=0, in_box=False)
        self.assertEqual(self.chiudi(g, 1, 140000), [])            # 2:20 al primo giro: niente «giro migliore»

    def test_mai_giro_di_uscita(self):
        g = Gara(giri_completati=0)
        g.tick(giri_completati=0, in_box=True, velocita=0.0)
        self.assertEqual(self.chiudi(g, 1, 150000, in_box=True), [])      # esce dai box
        self.assertEqual(self.chiudi(g, 2, 120000), [])                   # giro di uscita: non conta mai
        self.assertEqual(self.chiudi(g, 3, 100000), [])                   # primo giro vero: nessun confronto
        e = self.chiudi(g, 4, 99000)
        self.assertEqual(tipi(e), ["giro_migliore"])

    def test_un_giro_piu_lento_non_e_il_migliore(self):
        g = Gara(giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 100000)
        self.assertEqual(self.chiudi(g, 3, 101000), [])
        self.assertEqual(tipi(self.chiudi(g, 4, 99000)), ["giro_migliore"])

    def test_mai_oltre_il_102_per_cento_del_migliore_del_gioco(self):
        g = Gara(giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 200000, miglior_giro_ms=100000)
        self.assertEqual(self.chiudi(g, 3, 150000, miglior_giro_ms=100000), [])      # 150 s: 150% del migliore vero

    def test_giro_annullato_o_rientro_non_contano(self):
        g = Gara(giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 100000)
        self.assertEqual(self.chiudi(g, 3, 90000, giro_valido=False), [])
        g.tick(giri_completati=3, in_box=True, velocita=30.0)
        self.assertEqual(self.chiudi(g, 4, 80000, in_box=True), [])       # giro di rientro

    def test_il_testo(self):
        g = Gara(giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 100000)
        e = self.chiudi(g, 3, 98300)
        self.assertEqual(e[0]["testo"], "Giro migliore: 1 e 38 e 3.")
        self.assertTrue(e[0]["migliore"])

    def test_nelle_prove_libere_muta(self):
        g = Gara(sessione=0, giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 100000)
        self.assertEqual(self.chiudi(g, 3, 90000), [])

    def test_in_qualifica_si(self):
        g = Gara(sessione=1, giri_completati=1)
        g.tick(giri_completati=1)
        self.chiudi(g, 2, 100000)
        self.assertEqual(tipi(self.chiudi(g, 3, 90000)), ["giro_migliore"])


class TestMinuti(unittest.TestCase):
    def test_5_e_2_minuti_una_volta(self):
        g = Gara(sessione=1)
        self.assertEqual(g.tick(tempo_rimasto_s=420), [])
        e = g.tick(tempo_rimasto_s=299)
        self.assertEqual(e[0]["testo"], "Mancano 5 minuti.")
        self.assertEqual(g.tick(tempo_rimasto_s=250), [])
        self.assertEqual(g.tick(tempo_rimasto_s=119)[0]["testo"], "Mancano 2 minuti.")

    def test_se_si_parte_gia_sotto_non_li_dice(self):
        g = Gara(sessione=1)
        self.assertEqual(g.tick(tempo_rimasto_s=100), [])

    def test_prove_libere_niente_minuti(self):
        g = Gara(sessione=0)
        g.tick(tempo_rimasto_s=400)
        self.assertEqual(g.tick(tempo_rimasto_s=290), [])

    def test_ultimo_giro_in_gara(self):
        g = Gara(giri_totali=10, giri_completati=8)
        g.tick(giri_completati=8)
        e = g.tick(giri_completati=9)
        self.assertIn("ultimo", tipi(e))
        self.assertEqual([x for x in e if x["tipo"] == "ultimo"][0]["testo"], "Ultimo giro.")


class TestSessioni(unittest.TestCase):
    def test_prove_libere_solo_benzina_e_bandiere(self):
        g = Gara(sessione=0, consumo_giro=2.0, giri_completati=1)
        g.tick(giri_completati=1, carburante=40.0)
        e = g.tick(giri_completati=2, carburante=8.0, bandiera="gialla", distacco_davanti_ms=900, distacco_dietro_ms=900, tempo_rimasto_s=250,
                   ultimo_giro_ms=100000, finestra_sosta={"giro_ideale": 3})
        self.assertEqual(sorted(tipi(e)), ["bg", "carb"])

    def test_qualifica_solo_giro_migliore_e_minuti(self):
        g = Gara(sessione=1, consumo_giro=2.0, giri_completati=1)
        g.tick(giri_completati=1, carburante=40.0, tempo_rimasto_s=400)
        e = g.tick(giri_completati=2, carburante=4.0, bandiera="gialla", tempo_rimasto_s=250, distacco_davanti_ms=900)
        self.assertEqual(tipi(e), ["tr"])

    def test_gara_ha_tutto(self):
        g = Gara(sessione=2, consumo_giro=2.0, giri_completati=1, giri_totali=30)
        g.tick(giri_completati=1, carburante=40.0, distacco_davanti_ms=900)
        e = g.tick(giri_completati=2, carburante=8.0, bandiera="gialla", distacco_davanti_ms=900,
                   finestra_sosta={"giro_ideale": 3})
        self.assertTrue({"bg", "carb", "dist", "finestra"} <= set(tipi(e)), tipi(e))

    def test_tutti_i_testi_spontanei_stanno_in_8_parole(self):
        g = Gara(sessione=2, consumo_giro=2.0, giri_completati=1, giri_totali=30)
        tutti = g.tick(giri_completati=1, carburante=40.0, distacco_davanti_ms=900)
        tutti += g.tick(giri_completati=2, carburante=8.0, bandiera="gialla", distacco_davanti_ms=1900, distacco_dietro_ms=1200,
                        finestra_sosta={"giro_ideale": 3}, avvisi_taglio=2, ultimo_giro_ms=100000)
        tutti += g.tick(giri_completati=3, carburante=3.0, bandiera="blu", safety_car="safety car virtuale", penalita=1, penalita_taglio=True)
        tutti += g.tick(giri_completati=29, tempo_rimasto_s=400) + g.tick(giri_completati=29, tempo_rimasto_s=250)
        self.assertGreaterEqual(len(tutti), 8)
        for e in tutti:
            self.assertLessEqual(len(regia_radio.accorcia(e["testo"]).split()), 8, e["testo"])
            self.assertEqual(regia_radio.accorcia(e["testo"]), e["testo"], "il testo dev'essere già corto: " + e["testo"])

    def test_sessione_nuova_riparte_da_capo(self):
        g = Gara(sessione=0, consumo_giro=2.0)
        g.tick(carburante=10.0)
        self.assertEqual(g.tick(carburante=10.0), [])
        g.s.valuta(st(sessione=1))
        self.assertEqual(tipi(g.s.valuta(st(sessione=0, carburante=10.0, consumo_giro=2.0))), ["carb"])

    def test_gioco_non_collegato_o_stato_strano_mai_un_errore(self):
        s = radio_auto.Spontanea()
        for d in (None, {}, {"collegato": False}, {"collegato": True, "giri_completati": "x", "sessione": [], "bandiera": 5, "carburante": {}},
                  st(distacco_davanti_ms="x", tempo_rimasto_s="y", finestra_sosta="z", avvisi_taglio="q")):
            self.assertEqual(s.valuta(d), [])


class TestRegiaInsieme(unittest.TestCase):
    """Eventi veri di radio_auto dentro la regia vera: un solo avviso per giro, solo sul rettilineo veloce."""

    RETT = {"velocita": 200, "freno": 0.0, "sterzo": 0.01, "giri_completati": 5, "sessione": 2}

    def test_un_avviso_per_giro_anche_con_tanti_eventi(self):
        s = radio_auto.Spontanea()
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        s.valuta(st(consumo_giro=2.0, giri_completati=4, carburante=40.0, distacco_davanti_ms=900))
        for e in s.valuta(st(consumo_giro=2.0, giri_completati=5, carburante=8.0, bandiera="blu", distacco_davanti_ms=3000, giri_totali=30)):
            r.proponi(e, 100.0)
        detti = [x for x in (r.tick(self.RETT, 100.0 + i * 0.5) for i in range(40)) if x]
        self.assertEqual([x["chiave"] for x in detti if x["priorita"] > 1], [x["chiave"] for x in detti if x["priorita"] > 1][:1])
        self.assertEqual(detti[0]["chiave"], "bb")                 # la bandiera ha la precedenza

    def test_muto_dice_solo_la_sicurezza(self):
        s = radio_auto.Spontanea()
        r = regia_radio.Regia(livello="muto", ora=lambda: 0.0)
        s.valuta(st(giri_completati=4, distacco_davanti_ms=900))
        esiti = [r.proponi(e, 100.0) for e in s.valuta(st(giri_completati=5, bandiera="gialla", distacco_davanti_ms=3000))]
        self.assertEqual(esiti, [True, False])

    def test_la_finestra_propone_solo_spotter_e_promesse(self):
        for k in ("spot", "spotl", "promessa"):
            self.assertTrue(regia_radio.dalla_finestra_ok({"chiave": k}))
        for k in ("giro", "giro_migliore", "coach", "carb1", "ultimo", "boxcall3", "cgvoce", "ses_x", "run", "appunto_box", ""):
            self.assertFalse(regia_radio.dalla_finestra_ok({"chiave": k}), k)
        self.assertFalse(regia_radio.dalla_finestra_ok(None))


class TestFinestraMuta(unittest.TestCase):
    def test_la_finestra_non_ha_piu_i_vecchi_avvisi(self):
        base = os.path.join(os.path.dirname(__file__), "..", "simapex", "web")
        js = open(os.path.join(base, "app.js"), encoding="utf-8").read() + open(os.path.join(base, "tutor.js"), encoding="utf-8").read()
        for vecchio in ('parla("giro"', 'parla("coach"', 'parla("ultimo"', 'parla("fine"', 'parla("sc"', 'parla("bg"', 'parla("bb"', 'parla("via"',
                        'parla("dav1"', 'parla("tr"', 'parla("save', 'parla("boxcall', 'parla("cgvoce"', 'parla("g_caldo"', 'parla("press"',
                        "function radioF1", "function consigliGiro", "parla(x.chiave"):
            self.assertNotIn(vecchio, js, vecchio)
        self.assertIn('parla("promessa"', js)                      # le promesse fatte a voce restano
        self.assertIn("function regiaDice", js)

    def test_il_server_non_legge_piu_riassunti_ne_appunti(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "simapex", "server.py"), encoding="utf-8").read()
        self.assertNotIn('"chiave": "run"', src)
        self.assertNotIn('"appunto_box"', src)
        self.assertIn("_spontanea.valuta(d)", src)


class TestDanniEContesto(unittest.TestCase):
    def test_danni_come_insieme_non_rompe(self):
        d = {"collegato": True, "gioco": "Le Mans Ultimate", "danni": {"ammaccature": [0, 0, 2, 0, 0, 0, 0, 0], "massimo": 2, "staccato": False}}
        t = "\n".join(box_radio.scheda(d))
        self.assertIn("DANNI: il gioco segna danni lato sinistro", t)

    def test_danni_in_ogni_forma(self):
        for danni in ({"massimo": 3}, {"ammaccature": None}, "boh", 7, [None, "x", 1], [], {}, None):
            d = {"collegato": True, "danni": danni}
            t = "\n".join(box_radio.scheda(d))
            self.assertIn("DANNI:", t, repr(danni))
            self.assertNotIn("non leggibile", t, repr(danni))

    def test_un_dato_rotto_toglie_solo_il_suo_gruppo(self):
        d = {"collegato": True, "gioco": "ACC", "carburante": {"x": 1}, "temp_gomme": [80, 80, 80, 80], "danni_f1": 5}
        righe = box_radio.scheda(d, giri=[{"tempo_ms": 90000}])
        t = "\n".join(righe)
        self.assertIn("GOMME: temperature", t)
        self.assertIn("TEMPI: ultimo", t)
        self.assertIn("BENZINA: dato non leggibile", t)

    def test_giri_strani_non_rompono(self):
        t = box_radio.scheda({"collegato": True}, giri=[{"tempo_ms": "x"}, None, {"tempo_ms": 90000}][:1] + [{"tempo_ms": 0}])
        self.assertTrue(t)

    def test_contesto_del_server_senza_gioco_e_con_dati_rotti(self):
        class L:
            def stato(self_):
                return {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "a", "pista": "p", "danni": {"ammaccature": [0] * 8}, "velocita": 100.0,
                        "carburante": "x"}
        with mock.patch.object(server, "_lettore", L()), mock.patch.object(server, "scrivi_log", lambda *a: None):
            testo, in_pista, titolo, stato = server._contesto_radio()
        self.assertIn("SCHEDA:", testo)
        self.assertIn("DANNI:", testo)

    def test_contesto_anche_se_un_pezzo_si_rompe(self):
        class L:
            def stato(self_):
                return {"collegato": True, "gioco": "ACC", "auto": "a", "pista": "p", "velocita": 100.0}
        with mock.patch.object(server, "_lettore", L()), mock.patch.object(server, "scrivi_log", lambda *a: None), \
                mock.patch.object(server.analisi, "riassunto", side_effect=RuntimeError("rotto")), \
                mock.patch.object(server.allenamento, "per_radio", side_effect=KeyError("slice(None, 5, None)")):
            testo, in_pista, titolo, stato = server._contesto_radio()
        self.assertIn("SCHEDA:", testo)
        self.assertIn("GOMME:", testo)


class TestRisposteFisse(unittest.TestCase):
    """Le domande fisse hanno la risposta dai dati veri, senza IA, in meno di 1,5 s."""

    DATI = {"collegato": True, "gioco": "Le Mans Ultimate", "carburante": 52.0, "consumo_giro": 2.5, "giri_totali": 30, "giri_completati": 12,
            "temp_gomme": [88, 90, 86, 87], "pressioni": [26.8, 26.8, 26.6, 26.7], "usura_gomme": [10, 11, 9, 9], "posizione": 4,
            "gap_lmu_davanti_ms": 1800, "gap_lmu_dietro_ms": 2400, "ultimo_giro_ms": 101234, "miglior_giro_ms": 100500, "tempo_rimasto_s": 1500}

    FRASI = {"benzina": "quanta benzina ho", "davanti": "distacco davanti", "dietro": "quanto ho dietro", "gomme": "come sono le gomme",
             "pressioni": "come vanno le pressioni", "usura": "usura gomme", "rimasti": "quanto manca", "posizione": "che posizione sono",
             "ultimo_giro": "che tempo ho fatto", "giro_migliore": "il mio giro migliore"}

    def test_ogni_domanda_fissa_si_capisce_e_ha_il_dato(self):
        for codice, frase in self.FRASI.items():
            self.assertEqual(risposte_radio.capisci(frase), codice, frase)
            t0 = time.time()
            r = risposte_radio.rispondi(codice, self.DATI)
            self.assertLess(time.time() - t0, 1.5)
            self.assertTrue(r and r != risposte_radio.NON_DATO, "%s -> %r" % (codice, r))

    def test_i_numeri_sono_quelli_veri(self):
        self.assertIn("52", risposte_radio.rispondi("benzina", self.DATI))
        self.assertIn("1,8", risposte_radio.rispondi("davanti", self.DATI))
        self.assertIn("2,4", risposte_radio.rispondi("dietro", self.DATI))
        self.assertIn("4", risposte_radio.rispondi("posizione", self.DATI))
        self.assertIn("18", risposte_radio.rispondi("rimasti", self.DATI))

    def test_dato_mancante_non_rompe(self):
        for codice in self.FRASI:
            self.assertTrue(risposte_radio.rispondi(codice, {"collegato": True, "danni": {"x": 1}, "temp_gomme": "x", "carburante": "y"}))
            self.assertTrue(risposte_radio.rispondi(codice, {"collegato": True}))

    def test_radio_risposta_senza_ia_e_veloce(self):
        with mock.patch.object(server, "_dati_radio", lambda: dict(self.DATI)), mock.patch.object(server, "_registra_radio", lambda v: None), \
                mock.patch.object(radio_ai, "chiedi", side_effect=AssertionError("l'IA non deve partire")):
            for codice in self.FRASI:
                t0 = time.time()
                r = server.radio_risposta(codice, None, da="windows")
                self.assertTrue(r["ok"], codice)
                self.assertLess(time.time() - t0, 1.5)
                self.assertLess(r["ms"], 1500)


class TestIaQuattroSecondi(unittest.TestCase):
    def test_il_limite_e_4_secondi(self):
        self.assertEqual(radio_ai.TEMPO_TOTALE, 4.0)
        self.assertEqual(radio_ai.NON_HO_IL_DATO, "Non ho il dato.")

    def test_ia_lenta_non_aspetta_oltre_4_secondi(self):
        from tests.test_radio_tempi import finto
        srv, visti = finto(lambda m, n: ("ok", 9.0))
        radio_ai.RETE.pronto = None
        t0, errore = time.time(), None
        try:
            try:
                for _ in radio_ai.chiedi("chiave-finta", b"RIFF" + b"\0" * 40, "SCHEDA", True):
                    pass
            except radio_ai.Errore as e:
                errore = e.codice
        finally:
            srv.shutdown()
            os.environ.pop("SIMAPEX_GEMINI_API", None)
        self.assertIsNotNone(errore)
        self.assertLess(time.time() - t0, 5.5)

    def _eventi(self, errore):
        def senza_risposta_locale(wav, info, ident, esito, solo=False):
            return iter(())
        with mock.patch.object(server, "radio_veloce", senza_risposta_locale), \
                mock.patch.object(server, "_contesto_radio", lambda: ("SCHEDA", True, "tit", {"gioco": "ACC"})), \
                mock.patch.object(server, "_registra_radio", lambda v: None), mock.patch.object(server, "silenzioso", lambda: False), \
                mock.patch.object(server, "scrivi_log", lambda *a: None), mock.patch.object(server.conversazioni, "salva_audio", lambda *a: None), \
                mock.patch.object(server, "chiave_radio", lambda: "k"), mock.patch.object(radio_ai, "chiedi", side_effect=radio_ai.Errore(errore)):
            return list(server.radio_ai_eventi(b"RIFF" + b"\0" * 100, {}))

    def test_domanda_libera_senza_risposta_in_tempo_dice_non_ho_il_dato(self):
        for codice in ("scaduto", "rete", "occupato"):
            ev = self._eventi(codice)
            self.assertIn({"frase": "Non ho il dato."}, ev, codice)
            self.assertFalse([e for e in ev if "errore" in e], codice)

    def test_chiave_sbagliata_resta_un_errore_vero(self):
        ev = self._eventi("chiave")
        self.assertIn({"errore": "chiave"}, ev)


class TestK07Prova(unittest.TestCase):
    """k07: ritocchi dalla prova con i giri veri di Sebring (frasi inventate)."""

    def test_un_solo_giro_di_benzina_si_dice_un_giro(self):
        g = Gara(sessione=0, consumo_giro=2.0, giri_completati=4)
        g.tick(carburante=40.0)
        g.tick(carburante=10.0)
        e = g.tick(carburante=2.5)
        self.assertEqual(e[0]["testo"], "Benzina per un giro: box adesso.")

    def test_benzina_non_basta_non_si_ripete_a_ogni_giro(self):
        g = Gara(giri_totali=30, consumo_giro=2.2)
        dette = 0
        for gc in range(1, 12):
            e = g.tick(carburante=60.0 - 2.2 * gc, giri_completati=gc, giri_totali=30)
            dette += len([x for x in e if x["tipo"] == "save"])
        self.assertLessEqual(dette, 3)                           # primo avviso, poi solo dopo 5 giri (o se peggiora)

    def test_benzina_non_basta_si_ripete_subito_se_peggiora_di_un_giro(self):
        s = radio_auto.Spontanea()
        s.valuta(st(giri_completati=1, giri_totali=30, consumo_giro=2.0, carburante=50.0))      # primo «non basta»
        a = s.valuta(st(giri_completati=2, giri_totali=30, consumo_giro=2.0, carburante=48.0))
        b = s.valuta(st(giri_completati=3, giri_totali=30, consumo_giro=2.0, carburante=40.0))     # perde 3 giri in uno
        self.assertEqual([x["tipo"] for x in a if x["tipo"] == "save"], [])
        self.assertEqual([x["tipo"] for x in b if x["tipo"] == "save"], ["save"])

    def test_quanti_giri_mancano_in_gara_a_tempo_dice_anche_i_giri(self):
        d = {"collegato": True, "gioco": "Le Mans Ultimate", "tempo_rimasto_s": 780, "miglior_giro_ms": 126000, "giri_completati": 9}
        t = risposte_radio.rispondi("rimasti", d)
        self.assertIn("13 minuti", t)
        self.assertIn("circa 8 giri", t)

    def test_quando_rientro_dice_la_finestra(self):
        d = {"collegato": True, "gioco": "Le Mans Ultimate", "giri_completati": 9, "giri_totali": 30, "carburante": 80.0, "consumo_giro": 2.0,
             "finestra_sosta": {"giro_ideale": 14}}
        self.assertIn("giro 14", risposte_radio.rispondi("rientro", d))
        d.pop("finestra_sosta")
        self.assertEqual(risposte_radio.rispondi("rientro", d), "Per ora non serve rientrare.")


if __name__ == "__main__":
    unittest.main()
