# -*- coding: utf-8 -*-
"""q29c: «giro sporco» accanto al tempo e sessioni di gioco con gli stint (dati inventati; un controllo sui giri veri di Imola 16/12 se ci sono)."""
import glob
import json
import os
import time
import unittest

from simapex import report, sessioni_gioco as sg, telefono

T0 = 1797450000


def giro(ts, ms, valido=True, auto="a", pista="p", **k):
    d = {"ts": ts, "tempo_ms": ms, "auto": auto, "pista": pista, "valido": valido, "sess": 0}
    d.update(k)
    return d


def serie(inizio, n, ms=100000, **k):
    return [giro(inizio + (i + 1) * ms // 1000, ms, **k) for i in range(n)]


class TestSessioni(unittest.TestCase):
    def test_pausa_lunga_divide_la_sessione_cambio_auto_pure(self):
        a = serie(T0, 3)
        b = serie(T0 + 3 * 3600, 2)
        c = serie(T0 + 4 * 3600, 2, auto="altra")
        s = sg.divide_sessioni(a + b + c)
        self.assertEqual([len(x) for x in s], [2, 2, 3])      # dalla piu' recente

    def test_pausa_di_40_minuti_resta_una_sessione_con_due_stint(self):
        a = serie(T0, 4)
        b = serie(T0 + 4 * 100 + 40 * 60, 3)
        s = sg.divide_sessioni(a + b)
        self.assertEqual(len(s), 1)
        st = sg.divide_stint(s[0])
        self.assertEqual([len(x) for x in st], [4, 3])

    def test_giri_regolari_sono_un_solo_stint(self):
        self.assertEqual(len(sg.divide_stint(serie(T0, 12))), 1)

    def test_giro_non_registrato_in_mezzo_e_un_rientro(self):
        a = serie(T0, 3)
        b = serie(T0 + 3 * 100 + 160, 2)      # ~un giro in piu' = box
        self.assertEqual(len(sg.divide_stint(a + b)), 2)

    def test_cambio_di_tipo_sessione_e_un_nuovo_stint(self):
        a = serie(T0, 2)
        b = serie(T0 + 200, 2, sess=2)
        self.assertEqual(len(sg.divide_stint(a + b)), 2)

    def test_sporco_lo_dice_il_gioco_e_non_conta_per_il_migliore(self):
        g = serie(T0, 4)
        g[1] = giro(g[1]["ts"], 90000, valido=False)
        d = sg.dettaglio(g)
        giri = d["dettaglio"][0]["giri"]
        self.assertEqual([x["sp"] for x in giri], [False, True, False, False])
        self.assertEqual(d["miglior_ms"], 100000)
        self.assertEqual(d["sporchi"], 1)
        self.assertEqual(d["dettaglio"][0]["miglior_ms"], 100000)

    def test_lento_oltre_il_7_per_cento(self):
        g = serie(T0, 3)
        g[2] = giro(g[2]["ts"], 109000)
        giri = sg.dettaglio(g)["dettaglio"][0]["giri"]
        self.assertEqual([x["ln"] for x in giri], [False, False, True])

    def test_benzina_gomme_settori_se_ci_sono(self):
        g = serie(T0, 2)
        g[0]["carburante"] = 55.04
        g[0]["usura"] = [98, 97, 96, 95]
        d = sg.dettaglio(g, lambda x: [30000, 40000, 30000])
        r = d["dettaglio"][0]["giri"][0]
        self.assertEqual((r["c"], r["u"], r["s"]), (55.0, 96.5, [30000, 40000, 30000]))
        self.assertNotIn("c", d["dettaglio"][0]["giri"][1])

    def test_stint_tutto_sporco_non_si_rompe(self):
        g = serie(T0, 2, valido=False)
        d = sg.dettaglio(g)
        self.assertTrue(d["dettaglio"][0]["tutti_sporchi"])

    def test_nessun_dato_non_si_rompe(self):
        self.assertEqual(sg.divide_sessioni([]), [])
        self.assertEqual(sg.divide_sessioni(None), [])
        self.assertEqual(sg.sessioni_per_telefono([]), [])

    def test_riga_ha_quel_che_serve(self):
        r = sg.riga_sessione(serie(T0, 5, nome_auto="Ferrari 296"))
        for k in ("id", "fine", "pista", "auto", "nome_auto", "giri", "stint", "miglior_giro", "sporchi"):
            self.assertIn(k, r)
        self.assertEqual((r["giri"], r["nome_auto"]), (5, "Ferrari 296"))

    def test_il_report_segna_sporco_senza_cambiare_i_conti(self):
        g = [dict(x, giro=i + 1) for i, x in enumerate(serie(T0, 4))]
        g[2]["valido"] = False
        r = report.crea_report(g)
        self.assertEqual([x["sporco"] for x in r["dettaglio_giri"]], [False, False, True, False])
        self.assertEqual(r["giri"], 4)
        self.assertEqual(r["miglior_ms"], 100000)

    def test_arricchisci_porta_il_dato_del_gioco_senza_toccare_i_registri(self):
        stile = [{"ts": T0 + 100, "tempo_ms": 100000, "auto": "a", "pista": "p", "carburante": 50.0},
                 {"ts": T0 + 200, "tempo_ms": 99000, "auto": "a", "pista": "p", "carburante": 48.0}]
        analisi = [giro(T0 + 101, 100000, valido=False, nome_auto="Ferrari", usura=[90, 90, 90, 90]), giro(T0 + 201, 99000, nome_auto="Ferrari"),
                   giro(T0 + 301, 98000, valido=False)]      # questo c'e' solo nell'analisi
        e = sg.arricchisci(stile, analisi)
        self.assertEqual([x.get("valido") for x in e], [False, True])
        self.assertEqual(e[0]["nome_auto"], "Ferrari")
        self.assertNotIn("valido", stile[0])      # il registro originale non cambia
        self.assertEqual(len(e), 2)
        self.assertEqual(len(sg.arricchisci(stile, analisi, aggiungi_mancanti=True)), 3)
        # stesso giro due volte (i due registri) = una riga sola; il giro dello stile senza controparte resta «non sporco»
        self.assertEqual(len(sg.arricchisci(stile, [])), 2)
        self.assertEqual(sg.arricchisci(stile, [])[0].get("valido", True), True)

    def test_il_report_con_dati_arricchiti_segna_sporco(self):
        stile = [{"ts": T0 + 100 * (i + 1), "tempo_ms": 100000, "auto": "a", "pista": "p", "giro": i + 1} for i in range(3)]
        analisi = [giro(T0 + 100 * (i + 1) + 1, 100000, valido=(i != 1)) for i in range(3)]
        r = report.dettaglio_sessione(sg.arricchisci(stile, analisi), stile[0]["ts"])
        self.assertEqual([x["sporco"] for x in r["dettaglio_giri"]], [False, True, False])

    def test_telefono_porta_le_sessioni(self):
        import tempfile
        with tempfile.TemporaryDirectory() as c:
            d = telefono.costruisci(c, serie(T0, 6), "0.0.0", adesso=T0 + 1000)
        self.assertEqual(len(d["sessioni_gioco"]), 1)
        self.assertEqual(len(d["sessioni_gioco"][0]["dettaglio"][0]["giri"]), 6)

    def test_imola_16_12_veri(self):
        """I giri veri di Imola 16/12 sera: uno stint prima delle 22:10 e uno dopo le 22:52, nella stessa sessione di gioco."""
        qui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        f = glob.glob(os.path.join(qui, "..", "simapex-data", "pc", "giri", "lmu_ferrari_296_lmgt3__lmu_autodromo_enzo*.json"))
        if not f:
            self.skipTest("giri veri non presenti")
        with open(f[0], encoding="utf-8") as fh:
            tutti = json.load(fh)["giri"]
        giri = [giro(g["ts"], g["tempo_ms"], auto="a", pista="p") for g in tutti
                if time.strftime("%Y-%m-%d", time.localtime(g["ts"])) == "2026-12-16" and time.localtime(g["ts"]).tm_hour >= 22]
        s = sg.divide_sessioni(giri)
        self.assertEqual(len(s), 1)
        st = sg.divide_stint(s[0])
        # qui ci sono solo i giri puliti (le tracce): i giri sporchi mancano, quindi uno stint in piu' puo' comparire dopo le 22:52
        self.assertGreaterEqual(len(st), 2)
        self.assertEqual(time.strftime("%H:%M", time.localtime(st[0][-1]["ts"])), "22:10")
        self.assertEqual(time.strftime("%H:%M", time.localtime(st[1][0]["ts"])), "22:52")


if __name__ == "__main__":
    unittest.main()
