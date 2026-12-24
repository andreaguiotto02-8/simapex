# -*- coding: utf-8 -*-
"""c01 (23/12): In pista = Guida, Tempi, Telemetria. Calcoli (vista_pista), giro sporco mai migliore, dove succede lo sporco, codice delle finestre."""
import os
import re
import tempfile
import time
import unittest

from simapex import vista_pista as V
from simapex import tracce
from simapex.analisi import Analisi

try:
    from test_b01_lmu_dati import campione
except Exception:      # eseguita da un'altra cartella
    campione = None

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def giro(n, ms, **k):
    g = {"giro": n, "ts": 1000 + n * 100, "auto": "a", "pista": "p", "tempo_ms": ms, "valido": True, "sporco": False, "sporco_motivi": []}
    g.update(k)
    return g


CURVE = [0.1, 0.3, 0.5, 0.8]


class TestFormati(unittest.TestCase):
    def test_tempi_e_differenze(self):
        self.assertEqual(V.tempo(102318), "1:42.318")
        self.assertEqual(V.tempo(59999), "0:59.999")
        self.assertIsNone(V.tempo(None))
        self.assertIsNone(V.tempo(0))
        self.assertEqual(V.settore(31719), "31.719")
        self.assertEqual(V.settore(62100), "1:02.100")
        self.assertEqual(V.differenza(-142), "-0.142")
        self.assertEqual(V.differenza(350), "+0.350")
        self.assertEqual(V.differenza(0), "+0.000")
        self.assertIsNone(V.differenza(None))
        self.assertIsNone(V.differenza(999999, 60000))
        self.assertEqual(V.orario(1458), "24:18")
        self.assertEqual(V.orario(4000), "1:06:40")

    def test_barra(self):
        b = V.barra({"nome_pista": "Imola", "sessione": 0, "posizione": 6, "tempo_rimasto_s": 1458})
        self.assertEqual(b, {"sx": "Imola, prove", "dx": "P6 · 24:18"})
        self.assertEqual(V.barra({"nome_pista": "Imola", "tipo_sessione": "Qualifica", "posizione": 3})["sx"], "Imola, qualifica")
        # senza posizione ne' tempo: la casella non c'e'
        self.assertEqual(V.barra({"nome_pista": "Imola", "sessione": 2})["dx"], "")
        self.assertEqual(V.barra({"nome_pista": "Imola", "sessione": 2, "giri_totali": 12, "giri_completati": 4})["dx"], "giro 5/12")


class TestSporco(unittest.TestCase):
    def test_motivo_con_curva(self):
        g = giro(3, 100, sporco=True, sporco_motivi=["limiti_pista"], sporco_dove={"limiti": 0.51})
        self.assertEqual(V.motivo(g, CURVE), "Track limits, curva 3")
        g = giro(4, 100, sporco=True, sporco_motivi=["limiti_pista"], sporco_dove={"fuori": 0.29})
        self.assertEqual(V.motivo(g, CURVE), "Fuori pista, curva 2")
        g = giro(5, 100, valido=False, sporco=True, sporco_motivi=["annullato"], sporco_dove={"annullato": 0.8})
        self.assertEqual(V.motivo(g, CURVE), "Annullato dal gioco, curva 4")
        g = giro(6, 100, sporco=True, sporco_motivi=["incidente"], sporco_dove={"incidente": 0.65})
        self.assertEqual(V.motivo(g, CURVE), "Incidente")       # troppo lontano da una curva: niente numero inventato
        self.assertIsNone(V.motivo(giro(1, 100), CURVE))

    def test_giro_di_prima_senza_posizione(self):
        self.assertEqual(V.motivo(giro(1, 100, sporco=True, sporco_motivi=["limiti_pista"]), CURVE), "Track limits")
        self.assertEqual(V.motivo(giro(1, 100, valido=False), CURVE), "Annullato dal gioco")

    def test_giro_sporco_mai_migliore(self):
        giri = [giro(1, 103000), giro(2, 101000, sporco=True, sporco_motivi=["limiti_pista"]), giro(3, 102000, valido=False), giro(4, 102500)]
        self.assertEqual(V.migliore_pulito(giri)["tempo_ms"], 102500)
        self.assertIsNone(V.migliore_pulito([giro(2, 101000, sporco=True)]))
        # senza giri puliti vale il migliore delle tracce, mai uno sporco
        self.assertEqual(V.migliore_pulito([], {"tempo_ms": 99000})["tempo_ms"], 99000)
        self.assertIsNone(V.migliore_pulito([], {"tempo_ms": 99000, "sp": 1}))

    def test_tabella_tempi(self):
        giri = [giro(1, 103000), giro(2, 101000, sporco=True, sporco_motivi=["limiti_pista"], sporco_dove={"limiti": 0.5}), giro(3, 102000),
                giro(4, 102500, settori=[30000, 40000, 32500])]
        t = V.tempi({}, giri, CURVE)
        self.assertEqual([r["n"] for r in t["giri"]], [4, 3, 2, 1])          # dal piu' recente
        ic = {r["n"]: r["icona"] for r in t["giri"]}
        self.assertEqual(ic, {4: "pulito", 3: "veloce", 2: "sporco", 1: "pulito"})      # il veloce e' il 3: il 2 e' piu' rapido ma sporco
        self.assertEqual(t["giri"][2]["motivo"], "Track limits, curva 3")
        self.assertTrue(t["ha_settori"])
        self.assertEqual(t["giri"][0]["s"], ["30.000", "40.000", "32.500"])
        self.assertNotIn("s", t["giri"][1])        # il gioco non da' i settori di quel giro: la casella manca
        self.assertFalse(V.tempi({}, [giro(1, 100000)], CURVE)["ha_settori"])


class TestGuida(unittest.TestCase):
    def test_guida_completa(self):
        giri = [giro(1, 103000), giro(2, 101000, sporco=True), giro(3, 102000)]
        st = {"collegato": True, "delta_ms": -142, "ultimo_giro_ms": 102000, "gioco": "Le Mans Ultimate", "temp_gomme": [88, 90, 95, 112]}
        g = V.guida(st, giri, giri, None)
        self.assertEqual(g["delta"], {"txt": "-0.142", "segno": "meglio"})
        self.assertEqual(g["ultimo"], {"txt": "1:42.000", "icona": "veloce"})
        self.assertEqual(g["migliore"], {"txt": "1:42.000"})
        self.assertEqual(g["gomma"], {"ruota": "PD", "temp": 112, "txt": "PD 112°"})
        self.assertIsNone(g["benzina"])        # consumo non misurato: niente numero

    def test_ultimo_sporco_x_e_nessuna_gomma_critica(self):
        giri = [giro(1, 103000), giro(2, 101000, sporco=True)]
        g = V.guida({"collegato": True, "ultimo_giro_ms": 101000, "gioco": "ACC", "temp_gomme": [80, 82, 85, 88]}, giri, giri, None)
        self.assertEqual(g["ultimo"]["icona"], "sporco")
        self.assertEqual(g["migliore"]["txt"], "1:43.000")
        self.assertIsNone(g["gomma"])
        self.assertEqual(g["delta"], {"txt": None, "segno": None})

    def test_senza_dati(self):
        v = V.costruisci({"collegato": False}, [], [])
        self.assertTrue(v["ok"])
        self.assertNotIn("guida", v)
        v = V.costruisci({"collegato": True, "auto": "a", "pista": "p"}, [], [])
        self.assertIsNone(v["guida"]["ultimo"])
        self.assertIsNone(v["guida"]["migliore"])


def traccia(ms, base, ts, n, **k):
    t = {"tempo_ms": ms, "t": [round(ms * i / 200) for i in range(201)], "v": [base + (i % 7) for i in range(200)], "f": [0] * 200, "g": [1] * 200, "ts": ts, "giro": n}
    t.update(k)
    return t


class TestTelemetria(unittest.TestCase):
    def test_settori_e_differenze(self):
        giri = [giro(1, 100000, settori=[30000, 40000, 30000]), giro(2, 100500, settori=[30100, 40200, 30200])]
        tr = {"giri": [traccia(100000, 150, giri[0]["ts"], 1), traccia(100500, 151, giri[1]["ts"], 2)], "migliore": traccia(100000, 150, giri[0]["ts"], 1)}
        t = V.telemetria({}, giri, tr)
        self.assertTrue(t["ok"])
        self.assertEqual(t["nome_rif"], "Migliore")
        self.assertEqual([d["k"] for d in t["diff"]], ["Settore 1", "Settore 2", "Settore 3", "Totale"])
        self.assertEqual([d["txt"] for d in t["diff"]], ["+0.100", "+0.200", "+0.200", "+0.500"])
        self.assertTrue(all(d["segno"] == "peggio" for d in t["diff"]))
        self.assertEqual(len(t["div"]), 2)
        self.assertAlmostEqual(t["div"][0], 0.3, delta=0.01)
        self.assertAlmostEqual(t["div"][1], 0.7, delta=0.01)
        self.assertEqual(len(t["ultimo"]["v"]), 200)

    def test_senza_settori_solo_totale(self):
        giri = [giro(1, 100000), giro(2, 99000)]
        tr = {"giri": [traccia(100000, 150, giri[0]["ts"], 1), traccia(99000, 151, giri[1]["ts"], 2)], "migliore": traccia(100000, 150, giri[0]["ts"], 1)}
        t = V.telemetria({}, giri, tr)
        self.assertIsNone(t["div"])
        self.assertEqual([(d["k"], d["txt"], d["segno"]) for d in t["diff"]], [("Totale", "-1.000", "meglio")])

    def test_ultimo_e_il_migliore_si_confronta_col_precedente(self):
        giri = [giro(1, 100000), giro(2, 99000)]
        a, b = traccia(100000, 150, giri[0]["ts"], 1), traccia(99000, 151, giri[1]["ts"], 2)
        t = V.telemetria({}, giri, {"giri": [a, b], "migliore": b})
        self.assertEqual(t["nome_rif"], "Migliore precedente")
        self.assertEqual(t["rif"]["tempo"], "1:40.000")

    def test_un_giro_solo_e_nessuna_traccia(self):
        t = V.telemetria({}, [], {"giri": [traccia(100000, 150, 1100, 1)], "migliore": traccia(100000, 150, 1100, 1)})
        self.assertTrue(t["ok"])
        self.assertIsNone(t["rif"])
        self.assertEqual(t["diff"], [])
        self.assertFalse(V.telemetria({}, [], {"giri": [], "migliore": None})["ok"])


class TestTracceSporco(unittest.TestCase):
    def test_un_giro_sporco_non_diventa_il_migliore(self):
        with tempfile.TemporaryDirectory() as d:
            t = tracce.Tracce(d)
            t._salva("a", "p", traccia(100000, 150, 1, 1))
            time.sleep(0.05)
            t._salva("a", "p", traccia(99000, 150, 2, 2, sp=1))
            dati = t.carica("a", "p")
            self.assertEqual(dati["migliore"]["tempo_ms"], 100000)
            self.assertEqual(len(dati["giri"]), 2)
            time.sleep(0.05)      # la lettura dei file e' ricordata per data: serve una data nuova
            t._salva("a", "p", traccia(99500, 150, 3, 3))
            self.assertEqual(t.carica("a", "p")["migliore"]["tempo_ms"], 99500)


@unittest.skipIf(campione is None, "serve test_b01_lmu_dati")
class TestDoveSuccede(unittest.TestCase):
    def test_posizione_del_problema_nel_giro(self):
        a = Analisi(tempfile.mkdtemp())
        for i in range(300):
            a.alimenta(campione(0, i))
        for j, extra in enumerate([{}, {"ruote_fuori_n": 4, "pos_norm": 0.31}, {"giro_valido": False, "pos_norm": 0.34}]):
            for i in range(300):
                a.alimenta(campione(j + 1, i, **(extra if i == 100 else {})))
        a.alimenta(campione(4, 0))
        g = a.giri
        self.assertNotIn("sporco_dove", g[0])
        self.assertEqual(g[1]["sporco_dove"]["fuori"], 0.31)
        self.assertEqual(g[2]["sporco_dove"]["annullato"], 0.34)
        self.assertEqual([x["giro"] for x in g], [2, 3, 4])       # numero del giro, per la lista dei tempi


class TestCodice(unittest.TestCase):
    def test_icone_come_approvate(self):
        js = leggi("telefono", "pista3.js")
        for pezzo in ('stroke="#a855f7" stroke-width="1.8"', '<circle cx="8" cy="9.3" r="5.4"/>', 'd="M8 9.3V6.4"', 'd="M6.3 1.4H9.7M8 1.4V3.6"', 'd="M12.4 4.2L13.3 3.3"',
                      'd="M4 8.6L7 11.4L12.2 5.4"', 'stroke-width="1.5"', 'd="M5 5L11 11M11 5L5 11"', 'stroke="#e5484d"'):
            self.assertIn(pezzo, js)
        self.assertEqual(len(re.findall(r'width="16" height="16"', js)), 3)

    def test_misure_della_bozza(self):
        js = leggi("telefono", "pista3.js")
        self.assertIn("min-height:56px", js)           # tasti >= 48 px
        self.assertIn("repeat(3,1fr)", js)             # 3 colonne
        self.assertIn("font-size:60px", js)            # telefono
        self.assertIn("font-size:88px", js)            # PC
        self.assertIn("tabular-nums", js)

    def test_la_sezione_cambia_solo_con_un_gesto(self):
        js = leggi("telefono", "pista3.js")
        self.assertEqual(len(re.findall(r"imposta\(", js)), 4)         # definizione + click + voce + tasto
        self.assertNotIn("orientation", js.split("imposta(sez)")[1].split("disegna()")[0])
        # il timer chiama solo tick (aggiorna i numeri): mai imposta
        for riga in js.splitlines():
            if "setInterval" in riga:
                self.assertNotIn("imposta", riga)
        for nome, tel in (("sessione.js", False), ("index.html", True)):
            s = leggi("telefono", nome) if tel else leggi("simapex", "web", nome)
            for riga in s.splitlines():
                if "setInterval" in riga:
                    self.assertNotIn("P3.imposta", riga)
                    self.assertNotIn("sfFase(", riga)
        # nessun ascolto della rotazione che cambi sezione
        for s in (leggi("telefono", "index.html"), leggi("simapex", "web", "sessione.js")):
            self.assertNotIn("orientationchange", s)

    def test_pc_e_telefono_usano_lo_stesso_file(self):
        self.assertIn('<script src="/pista3.js"></script>', leggi("simapex", "web", "index.html"))
        self.assertIn('<script src="pista3.js"></script>', leggi("telefono", "index.html"))
        self.assertIn("./pista3.js", leggi("telefono", "sw.js"))
        srv = leggi("simapex", "server.py")
        self.assertIn('"/pista3.js", "/m/pista3.js"', srv)
        self.assertIn("sez=", leggi("simapex", "web", "sessione.js"))
        self.assertIn("sez=", leggi("telefono", "index.html"))

    def test_le_funzioni_di_prima_restano(self):
        # vista scura di prima = fase «Run»; telecomando del telefono = fase «Run»
        self.assertIn('data-fase="run"', leggi("simapex", "web", "index.html"))
        self.assertIn('id="ipVista"', leggi("simapex", "web", "index.html"))
        t = leggi("telefono", "index.html")
        # e1: sul telefono le fasi non sono piu' tasti: il telecomando sta dentro Sessione
        self.assertIn("telecomandoHtml()", t)
        self.assertNotIn("data-sfase", t)

    def test_voce_e_tasti(self):
        self.assertIn("window.ipVoce", leggi("telefono", "pista3.js"))
        self.assertIn("window.ipVoce&&window.ipVoce(cm)", leggi("simapex", "web", "app.js"))


if __name__ == "__main__":
    unittest.main()
