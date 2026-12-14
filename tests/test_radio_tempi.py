# -*- coding: utf-8 -*-
"""Radio con l'ingegnere: tempi di risposta con un finto Google (frasi inventate). Misura quanto tarda la prima frase
e prova i casi della sessione di rete incerta del 12/12: collegamento che cade, modello lento, secondo giro automatico."""
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from simapex import radio_ai

TESTO = "CAPITO: quanta benzina ho\nTIPO: risposta\nRADIO: Benzina per undici giri. Sei a posto.\n"


def finto(regola):
    """regola(modello, n) -> ("ok", secondi) | ("cade", 0) | ("503", 0) | ("muto", secondi)."""
    visti = []

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200)
            self.send_header("content-length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            modello = self.path.split("/models/")[1].split(":")[0]
            visti.append(modello)
            cosa, sec = regola(modello, len(visti))
            if cosa == "cade":
                self.close_connection = True
                self.connection.close()
                return
            if cosa == "503":
                b = b'{"error":{"code":503}}'
                self.send_response(503)
                self.send_header("content-length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            time.sleep(sec)
            corpo = ("data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": TESTO}]}}]}) + "\n\n").encode()
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("content-length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % srv.server_port
    return srv, visti


class TestTempiRadio(unittest.TestCase):
    def setUp(self):
        self.salvati = (radio_ai.TEMPO_MAX, radio_ai.TEMPO_TOTALE, radio_ai.ATTESA_RISERVA, radio_ai.PAUSA_GIRO)
        radio_ai.TEMPO_MAX, radio_ai.TEMPO_TOTALE, radio_ai.ATTESA_RISERVA, radio_ai.PAUSA_GIRO = 1.2, 4.0, 0.5, 0.05
        radio_ai.RETE.pronto = None

    def tearDown(self):
        radio_ai.TEMPO_MAX, radio_ai.TEMPO_TOTALE, radio_ai.ATTESA_RISERVA, radio_ai.PAUSA_GIRO = self.salvati
        os.environ.pop("SIMAPEX_GEMINI_API", None)

    def chiedi(self, regola):
        srv, visti = finto(regola)
        t0, ev, errore = time.time(), [], None
        try:
            for e in radio_ai.chiedi("chiave-finta", b"RIFF" + b"\0" * 40, "SCHEDA", True):
                ev.append((round(time.time() - t0, 2), e[0]))
        except radio_ai.Errore as e:
            errore = e.codice
        srv.shutdown()
        return ev, visti, errore, round(time.time() - t0, 2)

    def test_normale_risponde_subito(self):
        ev, visti, errore, tot = self.chiedi(lambda m, n: ("ok", 0.05))
        self.assertIsNone(errore)
        frase = [t for t, k in ev if k == "frase"][0]
        self.assertLess(frase, 0.5)
        self.assertEqual(len(visti), 1)

    def test_primo_modello_lento_vince_la_riserva(self):
        ev, visti, errore, tot = self.chiedi(lambda m, n: ("ok", 3.0) if n == 1 else ("ok", 0.05))
        self.assertIsNone(errore)
        self.assertLess([t for t, k in ev if k == "frase"][0], 1.2)

    def test_collegamento_che_cade_secondo_giro_automatico(self):
        # il primo giro (3 modelli, 2 prove ciascuno) cade tutto: il secondo giro risponde
        ev, visti, errore, tot = self.chiedi(lambda m, n: ("cade", 0) if n <= 6 else ("ok", 0.05))
        self.assertIsNone(errore)
        self.assertGreater(len(visti), 6)
        self.assertLess(tot, 3.0)

    def test_occupato_poi_risponde(self):
        ev, visti, errore, tot = self.chiedi(lambda m, n: ("503", 0) if n <= 3 else ("ok", 0.05))
        self.assertIsNone(errore)
        self.assertLess(tot, 2.0)

    def test_sempre_giu_si_arrende_entro_il_tempo(self):
        ev, visti, errore, tot = self.chiedi(lambda m, n: ("cade", 0))
        self.assertEqual(errore, "rete")
        self.assertLess(tot, radio_ai.TEMPO_TOTALE + 1.5)


if __name__ == "__main__":
    unittest.main()
