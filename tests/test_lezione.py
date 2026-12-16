# -*- coding: utf-8 -*-
"""q23: Registra lezione. Collegamento ai giri, trascrizione a pezzi (con un finto Gemini), riassunto, privacy dell'audio."""
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from simapex import lezione

RISPOSTE = []


class FintoGemini(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        corpo = json.loads(self.rfile.read(n).decode("utf-8"))
        parti = corpo["contents"][0]["parts"]
        RISPOSTE.append(parti)
        if any("inlineData" in p for p in parti):
            testo = json.dumps([{"t": 5, "chi": "Coach", "testo": "Frena un po' più tardi alla curva 3"},
                                {"t": 12.5, "chi": "Otto", "testo": "Ok provo"}])
        else:
            testo = json.dumps({"sintesi": "Il coach ha lavorato sulla frenata.", "consigli": [{"testo": "Frena più tardi", "giro": 2, "curva": "curva 3"}],
                                "errori_ricorrenti": ["Stacchi troppo presto"], "esercizi": ["Dieci giri solo sulla curva 3"],
                                "come_il_coach": [{"idea": "Dire il punto di frenata in metri", "perche": "Il coach dà un riferimento fisso"}]})
        r = json.dumps({"candidates": [{"content": {"parts": [{"text": testo}]}}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(r)

    def log_message(self, *a):
        pass


def giri_finti(t0):
    # sessione: 3 giri da 100 s, il primo finisce a t0+100
    return [{"ts": int(t0 + 100 * i), "auto": "Ferrari", "pista": "Imola", "tempo_ms": 100000, "giro": i, "sess": 1} for i in (1, 2, 3)]


class Lezione(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.srv = HTTPServer(("127.0.0.1", 0), FintoGemini)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % self.srv.server_port
        RISPOSTE.clear()
        lezione.PAUSA = 0

    def tearDown(self):
        self.srv.shutdown()
        os.environ.pop("SIMAPEX_GEMINI_API", None)
        shutil.rmtree(self.d, ignore_errors=True)

    def _lezione(self, durata=1500, t0=None):
        t0 = t0 or time.time() - 4000
        c = lezione.cartella(self.d)
        nome = "lezione_2026-12-16_200000"
        with open(os.path.join(c, nome + ".mp3"), "wb") as f:
            f.write(b"\xff\xfb" * (durata * 2000))          # finto mp3: durata * 4000 byte
        lezione.scrivi_json(os.path.join(c, nome + ".json"), {"nome": nome, "inizio": t0, "inizio_txt": "2026-12-16 20:00:00", "stato": "finita",
                                                             "fine": t0 + durata, "durata_s": durata, "gioco": "Le Mans Ultimate", "cpu_percento_di_un_core": 0.3})
        return nome, t0

    def test_collega_e_giro(self):
        t0 = 1000000
        s = lezione.collega(giri_finti(t0), t0 + 50, t0 + 250)
        self.assertEqual(s["pista"], "Imola")
        self.assertEqual(len(s["giri"]), 3)
        self.assertEqual(lezione.giro_a(s, t0 + 50), 1)          # il giro 1 va da t0 a t0+100
        self.assertEqual(lezione.giro_a(s, t0 + 150), 2)
        self.assertIsNone(lezione.giro_a(s, t0 + 5000))
        self.assertIsNone(lezione.collega(giri_finti(t0), t0 + 90000, t0 + 90500))      # nessuna sessione a quegli orari

    def test_pezzi_da_12_minuti(self):
        nome, _ = self._lezione(durata=1500)
        p = lezione.pezzi(os.path.join(lezione.cartella(self.d), nome + ".mp3"), 1500)
        self.assertEqual([x[0] for x in p], [0, 720, 1440])
        self.assertEqual(sum(len(x[1]) for x in p), 1500 * 4000)

    def test_trascrizione_riassunto_e_privacy(self):
        nome, t0 = self._lezione(durata=1500)
        m = lezione.da_elaborare(self.d)
        self.assertEqual(m["nome"], nome)
        pub = lezione.elabora(self.d, m, "chiave-finta", giri_finti(t0))
        self.assertEqual(pub["frasi"], 6)                      # 3 pezzi x 2 frasi
        self.assertEqual(pub["sessione"]["pista"], "Imola")
        self.assertEqual(pub["consigli"][0]["giro"], 2)
        self.assertIn("Imola", pub["sessione"]["pista"])
        self.assertEqual(len(pub["come_il_coach"]), 1)
        c = lezione.cartella(self.d)
        self.assertTrue(os.path.exists(os.path.join(c, nome + ".trascrizione.txt")))
        txt = open(os.path.join(c, nome + ".trascrizione.txt"), encoding="utf-8").read()
        self.assertIn("giro", txt)
        self.assertIsNone(lezione.da_elaborare(self.d))        # fatta: non si rifà
        # sul telefono vanno SOLO i riassunti: niente audio, niente frasi della trascrizione
        tel = json.dumps(lezione.pubblico_per_telefono(self.d), ensure_ascii=False)
        self.assertIn("Il coach ha lavorato sulla frenata", tel)
        self.assertNotIn("Ok provo", tel)
        self.assertNotIn(".mp3", tel)
        # il riassunto vede le frasi con il giro
        self.assertTrue(any("giro" in str(p) for r in RISPOSTE for p in r if "text" in p))

    def test_cancella_audio_solo_audio(self):
        nome, t0 = self._lezione(durata=60)
        lezione.elabora(self.d, lezione.da_elaborare(self.d), "k", [])
        self.assertFalse(lezione.cancella_audio(self.d, "../../x"))
        self.assertTrue(lezione.cancella_audio(self.d, nome))
        c = lezione.cartella(self.d)
        self.assertFalse(os.path.exists(os.path.join(c, nome + ".mp3")))
        self.assertTrue(os.path.exists(os.path.join(c, nome + ".riassunto.json")))
        self.assertIsNotNone(lezione.righe_con_giri(self.d, nome, []))

    def test_troppo_corta_non_si_trascrive(self):
        self._lezione(durata=10)
        self.assertIsNone(lezione.da_elaborare(self.d))

    def test_gemini_giu_non_cancella_niente(self):
        nome, t0 = self._lezione(durata=60)
        self.srv.shutdown()
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:1"
        lezione.MODELLI, vecchi = lezione.MODELLI[:1], lezione.MODELLI
        try:
            with self.assertRaises(RuntimeError):
                lezione._gemini("k", "x", [{"text": "y"}], tempo=2, max_tentativi=1)
        finally:
            lezione.MODELLI = vecchi
        self.assertTrue(os.path.exists(os.path.join(lezione.cartella(self.d), nome + ".mp3")))

    def test_mono_da_multicanale(self):
        import array
        a = array.array("h", [1000, 3000, 7, 7, 7, 7] * 4)       # 3 canali... lo trattiamo come 6 canali: primi due = 1000, 3000
        out = lezione.a_mono(a.tobytes(), 6)
        self.assertEqual(len(out), 2 * 4)
        self.assertEqual(array.array("h", out)[0], 2000)


if __name__ == "__main__":
    unittest.main()
