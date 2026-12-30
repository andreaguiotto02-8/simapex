# -*- coding: utf-8 -*-
"""k09: voce Orus per l'ingegnere. Archivio, tempo massimo, ripiego su Windows, nessuna frase personale inviata. Solo frasi INVENTATE."""
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from simapex import voce_orus as V

WIN = pcm_win = V.pcm_a_wav(b"\x01\x00" * 100, 22050)
ORUS = V.pcm_a_wav(b"\x02\x00" * 100, 24000)


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.dir = self._t.name
        self.log = []
        self.chiamate = []
        self.giorno = ["2026-12-29"]
        self.ritardo = 0.0

    def tearDown(self):
        self._t.cleanup()

    def chiama(self, chiave, testo, tempo):
        self.chiamate.append(testo)
        time.sleep(self.ritardo)
        return ORUS

    def crea(self, chiama=None, chiave="AIzaFinta", motore="orus"):
        return V.Orus(self.dir, chiave=lambda: chiave, motore=lambda: motore, log=self.log.append, chiama=chiama or self.chiama,
                      oggi=lambda: self.giorno[0])


class TestArchivio(Base):
    def test_nome_da_testo_normalizzato(self):
        self.assertEqual(V.nome_file("Bandiera  GIALLA: rallenta."), V.nome_file("bandiera gialla: rallenta."))
        self.assertNotEqual(V.nome_file("Benzina per 5 giri."), V.nome_file("Benzina per 6 giri."))
        self.assertTrue(V.nome_file("Bandiera gialla: rallenta.").startswith("bandiera-gialla-rallenta-"))

    def test_salva_e_rilegge_senza_internet(self):
        o = self.crea()
        self.assertIsNone(o.archivio.prendi("Ultimo giro."))
        o.archivio.metti("Ultimo giro.", ORUS)
        self.assertEqual(self.crea(chiama=lambda *a: 1 / 0).archivio.prendi("ultimo  giro."), ORUS)
        self.assertEqual(o.archivio.quante(), 1)

    def test_in_archivio_si_suona_orus_senza_rete(self):
        o = self.crea(chiama=lambda *a: self.fail("niente rete"))
        o.archivio.metti("Ultimo giro.", ORUS)
        win = lambda t: self.fail("Windows non serve")
        self.assertEqual(o.voce("Ultimo giro.", win), ORUS)
        self.assertEqual(o.misure()["archivio"]["n"], 1)
        self.assertLess(o.misure()["archivio"]["max_s"], 0.05)


class TestInPista(Base):
    def test_frase_nuova_lenta_parla_windows_subito_e_orus_si_salva(self):
        self.ritardo = 0.5
        o = self.crea()
        t0 = time.time()
        r = o.voce("Frase inventata uno.", lambda t: WIN)
        self.assertEqual(r, WIN)
        self.assertLess(time.time() - t0, 0.3)             # mai piu' tardi di Windows
        for _ in range(40):
            if o.archivio.ce("Frase inventata uno."):
                break
            time.sleep(0.05)
        self.assertEqual(o.voce("Frase inventata uno.", lambda t: self.fail("Windows")), ORUS)    # la volta dopo: Orus

    def test_frase_nuova_veloce_usa_orus_se_gia_pronto(self):
        o = self.crea()
        def lenta_windows(t):
            time.sleep(0.2)
            return WIN
        self.assertEqual(o.voce("Frase inventata due.", lenta_windows), ORUS)

    def test_senza_windows_orus_ha_al_massimo_0_8_secondi(self):
        self.ritardo = 2.0
        o = self.crea()
        t0 = time.time()
        self.assertIsNone(o.voce("Frase inventata tre.", lambda t: None))
        self.assertLess(time.time() - t0, 1.2)
        self.assertGreaterEqual(V.ATTESA_ORUS, 0.8)

    def test_senza_chiave_o_windows_scelta_niente_rete(self):
        for kw in ({"chiave": ""}, {"motore": "windows"}):
            o = self.crea(chiama=lambda *a: self.fail("niente rete"), **kw)
            self.assertEqual(o.voce("Frase inventata.", lambda t: WIN), WIN)

    def test_errore_di_rete_ripiega_su_windows(self):
        def guasta(*a):
            raise OSError("niente internet")
        o = self.crea(chiama=guasta)
        self.assertEqual(o.voce("Frase inventata.", lambda t: WIN), WIN)

    def test_una_sola_richiesta_per_frase(self):
        self.ritardo = 0.3
        o = self.crea()
        for _ in range(3):
            o.voce("Frase inventata.", lambda t: WIN)
        time.sleep(0.6)
        self.assertEqual(len(self.chiamate), 1)


class TestLimite(Base):
    def test_troppe_richieste_ferma_fino_a_domani(self):
        def limite(*a):
            self.chiamate.append(1)
            raise V.Limite()
        o = self.crea(chiama=limite)
        n = o.precarica(["Frase inventata uno.", "Frase inventata due."], pausa=0)
        self.assertEqual(n, 0)
        self.assertEqual(len(self.chiamate), 1)             # si e' fermata subito
        self.assertTrue(o.bloccata_oggi())
        self.assertEqual(o.voce("Altra frase.", lambda t: WIN), WIN)
        self.assertEqual(len(self.chiamate), 1)
        self.giorno[0] = "2026-12-30"                      # il giorno dopo si riprova
        self.assertFalse(o.bloccata_oggi())
        o2 = self.crea()
        self.assertEqual(o2.precarica(["Frase inventata uno."], pausa=0), 1)

    def test_precarica_salta_quelle_gia_fatte(self):
        o = self.crea()
        o.archivio.metti("Frase inventata uno.", ORUS)
        self.assertEqual(o.precarica(["Frase inventata uno.", "Frase inventata due."], pausa=0), 1)
        self.assertEqual(self.chiamate, ["Frase inventata due."])


class TestPrivacy(Base):
    def test_frasi_personali_non_partono(self):
        for t in ("Segnato, Otto ha detto che il freno è lungo e sono le tre del pomeriggio ma continua a dire cose " * 3,
                  "Ciao Otto.", "Scrivi a pippo@esempio.it", "Vai su https://esempio.it", "Il tuo numero 3331234567.", "Andrea ha un problema."):
            self.assertFalse(V.inviabile(t), t)
        for t in ("Benzina per 5 giri.", "Bandiera gialla: rallenta.", "Davanti 1,2 secondi.", "Segnato, curva 7."):
            self.assertTrue(V.inviabile(t), t)

    def test_voce_non_invia_frasi_personali(self):
        o = self.crea(chiama=lambda *a: self.fail("non deve partire"))
        self.assertEqual(o.voce("Ciao Otto, come stai?", lambda t: WIN), WIN)

    def test_frasi_fisse_tutte_inviabili_e_senza_doppioni(self):
        f = V.frasi_fisse()
        self.assertGreater(len(f), 100)
        self.assertEqual(len({V.normalizza(x) for x in f}), len(f))
        self.assertTrue(all(V.inviabile(x) for x in f), [x for x in f if not V.inviabile(x)])
        self.assertIn("Benzina per 40 giri.", f)
        self.assertIn("Bandiera gialla: rallenta.", f)
        self.assertIn("Non ho il dato.", f)


class _Falso(BaseHTTPRequestHandler):
    risposta = (200, None)
    ricevuto = []

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        _Falso.ricevuto.append((self.path, self.headers.get("x-goog-api-key"), json.loads(self.rfile.read(n))))
        st, corpo = _Falso.risposta
        b = json.dumps(corpo or {}).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


class TestGoogleFinto(Base):
    def setUp(self):
        Base.setUp(self)
        self.srv = HTTPServer(("127.0.0.1", 0), _Falso)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self._vecchio = os.environ.get("SIMAPEX_GEMINI_API")
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % self.srv.server_port
        _Falso.ricevuto = []

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        if self._vecchio is None:
            os.environ.pop("SIMAPEX_GEMINI_API", None)
        else:
            os.environ["SIMAPEX_GEMINI_API"] = self._vecchio
        Base.tearDown(self)

    def test_richiesta_con_voce_orus_e_wav_dalla_risposta(self):
        import base64
        _Falso.risposta = (200, {"candidates": [{"content": {"parts": [{"inlineData": {
            "mimeType": "audio/L16;codec=pcm;rate=24000", "data": base64.b64encode(b"\x05\x00" * 50).decode()}}]}}]})
        wav = V.chiedi_a_gemini("AIzaFinta", "Ultimo giro.", 5)
        self.assertEqual(wav[:4], b"RIFF")
        p, k, corpo = _Falso.ricevuto[0]
        self.assertIn("gemini-2.5-flash-preview-tts", p)
        self.assertEqual(k, "AIzaFinta")
        self.assertEqual(corpo["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], "Orus")
        self.assertEqual(corpo["contents"][0]["parts"][0]["text"], "Ultimo giro.")      # solo la frase, niente altro

    def test_429_e_limite(self):
        _Falso.risposta = (429, {"error": {}})
        with self.assertRaises(V.Limite):
            V.chiedi_a_gemini("AIzaFinta", "Ultimo giro.", 5)


class TestComandiVoce(unittest.TestCase):
    """k09b: «voce vecchia» / «voce nuova» a voce, senza IA, in qualsiasi momento."""

    def setUp(self):
        from unittest import mock
        from simapex import server, radio_ai
        self.server = server
        self.imp = {"voce_motore": "orus"}
        self.reg = []
        self._p = [mock.patch.object(server, "carica_impostazioni", lambda: dict(self.imp)),
                   mock.patch.object(server, "salva_impostazioni", lambda i: self.imp.update(i)),
                   mock.patch.object(server, "_registra_radio", lambda r: self.reg.append(r)),
                   mock.patch.object(server, "scrivi_log", lambda m: None),
                   mock.patch.object(radio_ai, "chiedi", side_effect=AssertionError("l'IA non deve partire"))]
        for p in self._p:
            p.start()

    def tearDown(self):
        for p in self._p:
            p.stop()

    def test_frasi_riconosciute_senza_ia(self):
        from simapex import risposte_radio as rr
        for f in ("voce vecchia", "Voce vecchia!", "voce di prima", "torna alla voce di prima", "passa alla voce vecchia", "voce di Windows"):
            self.assertEqual(rr.capisci(f), "voce_vecchia", f)
        for f in ("voce nuova", "Voce nuova.", "voce Orus", "torna alla voce nuova", "rimetti la voce nuova"):
            self.assertEqual(rr.capisci(f), "voce_nuova", f)
        self.assertIsNone(rr.capisci("la voce dell'ingegnere e' troppo alta, secondo te"))

    def test_voce_vecchia_passa_a_windows_e_si_salva(self):
        r = self.server.radio_risposta(None, "voce vecchia", da="windows")
        self.assertTrue(r["ok"])
        self.assertEqual(r["testo"], "Voce vecchia.")
        self.assertEqual(self.imp["voce_motore"], "windows")
        self.assertEqual(self.server.motore_voce(), "windows")
        self.assertEqual(self.reg[-1]["tipo"], "locale")

    def test_voce_nuova_torna_a_orus(self):
        self.imp["voce_motore"] = "windows"
        r = self.server.radio_risposta(None, "voce nuova", da="windows")
        self.assertEqual(r["testo"], "Voce nuova.")
        self.assertEqual(self.imp["voce_motore"], "orus")
        self.assertEqual(self.server.motore_voce(), "orus")

    def test_anche_senza_gioco_e_in_pista(self):
        from unittest import mock
        with mock.patch.object(self.server, "_dati_radio", lambda: {"collegato": True}):
            self.assertEqual(self.server.radio_risposta("voce_vecchia", None, da="tel")["testo"], "Voce vecchia.")
        with mock.patch.object(self.server, "_dati_radio", lambda: {"collegato": False}):
            self.assertEqual(self.server.radio_risposta("voce_nuova", None, da="tel")["testo"], "Voce nuova.")

    def test_il_cambio_vale_dalla_frase_successiva(self):
        o = V.Orus(self._dir(), chiave=lambda: "AIzaFinta", motore=lambda: self.server.motore_voce(),
                   chiama=lambda k, t, n: ORUS)
        o.archivio.metti("Voce nuova.", ORUS)
        self.imp["voce_motore"] = "windows"
        self.assertEqual(o.voce("Voce nuova.", lambda t: WIN), WIN)
        self.server.radio_risposta(None, "voce nuova", da="windows")
        self.assertEqual(o.voce("Voce nuova.", lambda t: WIN), ORUS)
        self.server.radio_risposta(None, "voce vecchia", da="windows")
        self.assertEqual(o.voce("Voce vecchia.", lambda t: WIN), WIN)

    def _dir(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        return t.name

    def test_risposte_nelle_frasi_preparate(self):
        n = [V.normalizza(x) for x in V.frasi_fisse()]
        self.assertIn("voce nuova.", n)
        self.assertIn("voce vecchia.", n)


if __name__ == "__main__":
    unittest.main()
