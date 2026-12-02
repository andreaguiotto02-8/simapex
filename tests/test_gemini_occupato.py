import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from simapex import claude_api

OK = {"candidates": [{"content": {"parts": [{"text": "Pronto."}]}, "finishReason": "STOP"}]}


def avvia(regola):
    """Finto Google: regola(modello, n) -> (codice, corpo). Registra modelli e intestazione chiave."""
    visti = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            modello = self.path.split("/models/")[1].split(":")[0]
            visti.append((modello, self.headers.get("x-goog-api-key"), "key=" in self.path))
            cod, corpo = regola(modello, len(visti))
            b = json.dumps(corpo).encode()
            self.send_response(cod)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % srv.server_port
    return srv, visti


class TestGeminiOccupato(unittest.TestCase):
    def setUp(self):
        self.dorme = claude_api.dorme
        claude_api.dorme = lambda s: None

    def tearDown(self):
        claude_api.dorme = self.dorme
        os.environ.pop("SIMAPEX_GEMINI_API", None)

    def prova(self):
        return claude_api.prova_gemini("AQ.chiave-finta")

    def test_200(self):
        srv, visti = avvia(lambda m, n: (200, OK))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertEqual((ok, msg), (True, "Pronto."))
        self.assertEqual(visti[0][1], "AQ.chiave-finta")   # chiave nell'intestazione...
        self.assertFalse(visti[0][2])                       # ...e mai nell'indirizzo

    def test_503_poi_ripiego_su_altro_modello(self):
        srv, visti = avvia(lambda m, n: (200, OK) if m == "gemini-3.1-flash-lite" else (503, {"error": {"code": 503}}))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertTrue(ok)
        self.assertGreater(len({v[0] for v in visti}), 1)

    def test_503_sempre_messaggio_semplice(self):
        srv, visti = avvia(lambda m, n: (503, {"error": {"code": 503}}))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertFalse(ok)
        self.assertIn("occupato", msg)
        self.assertNotIn("503", msg)
        self.assertGreaterEqual(len(visti), 10)   # più giri su più modelli

    def test_429_come_occupato(self):
        srv, _ = avvia(lambda m, n: (429, {"error": {}}))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertFalse(ok)
        self.assertIn("occupato", msg)

    def test_401_chiave_non_va_senza_riprovare(self):
        srv, visti = avvia(lambda m, n: (401, {"error": {}}))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertFalse(ok)
        self.assertIn("chiave", msg)
        self.assertEqual(len(visti), 1)
        self.assertNotRegex(msg, r"\d{3}")

    def test_400_chiave_non_valida(self):
        srv, _ = avvia(lambda m, n: (400, {"error": {"message": "API key not valid. Please pass a valid API key."}}))
        ok, msg = self.prova()
        srv.shutdown()
        self.assertIn("chiave", msg)

    def test_modello_ritirato_passa_al_successivo(self):
        srv, visti = avvia(lambda m, n: (404, {}) if n == 1 else (200, OK))
        ok, _ = self.prova()
        srv.shutdown()
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
