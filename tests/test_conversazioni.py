# -*- coding: utf-8 -*-
"""Conversazioni salvate, analizzate e solo dopo cancellate; radio che non si mette in coda. Frasi inventate."""
import base64
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from simapex import conversazioni, dialoghi, radio_ai

ANALISI = {"errori": [{"tipo": "ritardo", "quante": 2, "esempio": "x" * 200, "correzione": "accorciare"}],
           "regole": ["Prima il numero."], "richieste": ["tempi più grandi"], "audio": []}


class Finto(BaseHTTPRequestHandler):
    """GitHub e Gemini finti nello stesso server."""
    protocol_version = "HTTP/1.1"
    file = {}
    rami = set()
    guasto = ""           # "gemini" o "lezioni"
    ritardo = {}          # modello -> secondi prima di rispondere
    chiesti = []

    def log_message(self, *a):
        pass

    def _risposta(self, codice, corpo, tipo="application/json"):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _chiave(self, percorso, ramo):
        return (ramo or "main", percorso)

    def do_GET(self):
        u, _, q = self.path.partition("?")
        if "/git/ref/heads/" in u:
            ramo = u.rsplit("/", 1)[1]
            return self._risposta(200 if ramo == "main" or ramo in self.rami else 404, {"object": {"sha": "abc"}})
        if "/contents/" in u:
            k = self._chiave(u.split("/contents/")[1], q[4:] if q.startswith("ref=") else None)
            if k in self.file:
                return self._risposta(200, {"sha": "1", "content": base64.b64encode(self.file[k]).decode()})
        self._risposta(404, {})

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.endswith("/git/refs"):
            self.rami.add(corpo["ref"].rsplit("/", 1)[1])
            return self._risposta(201, {})
        modello = self.path.split("/models/")[1].split(":")[0]
        self.chiesti.append(modello)
        time.sleep(self.ritardo.get(modello, 0))
        if "streamGenerateContent" in self.path:
            testo = "CAPITO: quanta benzina ho\nTIPO: risposta\nRADIO: Bastano.\n"
            riga = "data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": testo}]}}]}) + "\n"
            try:
                return self._risposta(200, riga.encode(), "text/event-stream")
            except OSError:
                return None
        if self.guasto == "gemini":
            return self._risposta(200, {"candidates": [{"content": {"parts": [{"text": "non lo so"}]}}]})
        self._risposta(200, {"candidates": [{"content": {"parts": [{"text": json.dumps(ANALISI)}]}}]})

    def do_PUT(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        percorso = self.path.split("/contents/")[1]
        if self.guasto == "lezioni" and percorso.endswith("lezioni.json"):
            return self._risposta(500, {})
        self.file[self._chiave(percorso, corpo.get("branch"))] = base64.b64decode(corpo["content"])
        self._risposta(200, {})


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Finto)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.prima = {k: os.environ.get(k) for k in ("SIMAPEX_GEMINI_API", "SIMAPEX_GH_API")}
        for k in cls.prima:
            os.environ[k] = "http://127.0.0.1:%d" % cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        for k, v in cls.prima.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def setUp(self):
        Finto.file, Finto.rami, Finto.guasto, Finto.ritardo, Finto.chiesti = {}, set(), "", {}, []


class TestFineSessione(Base):
    def registro(self, d):
        p = os.path.join(d, "radio_ai.jsonl")
        conversazioni.aggiungi(p, {"id": 1, "ora": "2026-01-01 10:00:00", "tipo": "risposta", "capito": "per Claude ingrandisci i tempi",
                                   "radio": "Annotato.", "scheda": "TEMPI: nessuno"})
        conversazioni.aggiungi(p, {"id": 1, "ms_voce": 1500})
        conversazioni.aggiungi(p, {"id": 2, "ora": "2026-01-01 10:01:00", "tipo": "errore", "errore": "rete", "audio": True})
        conversazioni.aggiungi(p, {"id": 3, "ora": "2026-01-01 10:02:00", "tipo": "detto", "radio": "Ultimo giro."})
        conversazioni.salva_audio(d, 2, b"RIFF" + b"0" * 100)
        return p

    def chiudi(self, d):
        return conversazioni.chiudi_sessione(d, "k", "u/dati", "t", "9.9.9")

    def test_archivia_riassume_e_poi_cancella(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.registro(d)
            v = self.chiudi(d)
            self.assertEqual((v["scambi"], v["numeri"]["avvisi_spontanei"], v["note_per_claude"]), (2, 1, ["per Claude ingrandisci i tempi"]))
            self.assertEqual(len(v["errori"][0]["esempio"]), 80)
            grezzo = [x for (ramo, nome), x in Finto.file.items() if ramo == conversazioni.RAMO]
            self.assertEqual(len(grezzo), 1)
            grezzo = json.loads(grezzo[0])
            self.assertEqual(len(grezzo["radio_ai"]), 3)
            self.assertEqual(grezzo["radio_ai"][0]["ms_voce"], 1500)
            self.assertIn("2", grezzo["audio"])
            lezioni = Finto.file[("main", conversazioni.LEZIONI)].decode()
            self.assertNotIn("scheda", lezioni)
            self.assertEqual(conversazioni.leggi(p), [])
            self.assertEqual(os.listdir(os.path.join(d, "radio_audio")), [])
            self.assertEqual(conversazioni.regole(d), ["Prima il numero."])

    def test_se_un_passo_fallisce_non_cancella_niente(self):
        for guasto in ("gemini", "lezioni"):
            Finto.guasto = guasto
            with tempfile.TemporaryDirectory() as d:
                p = self.registro(d)
                with self.assertRaises(Exception):
                    self.chiudi(d)
                self.assertEqual(len(conversazioni.leggi(p)), 4, guasto)
                self.assertEqual(os.listdir(os.path.join(d, "radio_audio")), ["2.wav"])

    def test_gia_analizzate_dal_lenovo(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.registro(d)
            Finto.file[("main", conversazioni.ANALIZZATE)] = json.dumps({"fino_a": "2026-01-01 10:01:00"}).encode()
            self.assertEqual(conversazioni.pulisci_analizzate(d, "u/dati", "t"), 2)
            self.assertEqual([r["id"] for r in conversazioni.leggi(p)], [3])

    def test_quando_la_sessione_e_finita(self):
        r = [{"ora": "2026-01-01 10:00:00"}]
        t = dialoghi._quando(r[0])
        self.assertFalse(conversazioni.finita(r, True, False, t + 300))
        self.assertTrue(conversazioni.finita(r, False, False, t + 300))
        self.assertTrue(conversazioni.finita(r, True, False, t + 1000))
        self.assertFalse(conversazioni.finita(r, False, True, t + 1000))
        self.assertFalse(conversazioni.finita([], False, False, t))


class TestRadioVeloce(Base):
    def chiedi(self):
        t = []
        t0 = time.time()
        ev = list(radio_ai.chiedi("k", b"0" * 100, "SCHEDA", True, tentativi=t))
        return ev, t, time.time() - t0

    def test_se_il_primo_tarda_risponde_la_riserva(self):
        Finto.ritardo = {radio_ai.MODELLI[0]: 6}
        prima, radio_ai.ATTESA_RISERVA = radio_ai.ATTESA_RISERVA, 0.3
        try:
            ev, t, durata = self.chiedi()
        finally:
            radio_ai.ATTESA_RISERVA = prima
        self.assertEqual(ev[-1][1]["modello"], radio_ai.MODELLI[1])
        self.assertLess(durata, 3)
        self.assertEqual([x[1] for x in t], ["lasciato", "ok"])

    def test_una_domanda_nuova_non_aspetta_quella_vecchia(self):
        Finto.ritardo = {radio_ai.MODELLI[0]: 2}
        vecchia = threading.Thread(target=self.chiedi)
        vecchia.start()
        time.sleep(0.2)
        Finto.ritardo = {}
        durata = self.chiedi()[2]
        vecchia.join()
        self.assertLess(durata, 1)


class TestRispostePulite(unittest.TestCase):
    def leggi(self, testo, prima=None, in_pista=True):
        l = radio_ai.Lettore(in_pista, prima)
        for c in testo:
            l.aggiungi(c)
        l.aggiungi("", chiuso=True)
        return l

    def test_senza_parole_non_risponde_a_caso(self):
        testo = "CAPITO: \nTIPO: risposta\nRADIO: Tutto a posto, esci pure.\n"
        self.assertEqual(self.leggi(testo).frasi, [radio_ai.NON_SENTITO])
        self.assertEqual(self.leggi(testo, {"tipo": "non_capito"}).frasi, [radio_ai.ANCORA_NON_SENTITO])

    def test_frase_che_va_a_capo_intera(self):
        l = self.leggi("CAPITO: danni\nTIPO: risposta\nRADIO: I danni non li\nleggo qui.\nAVVISA: stop\n")
        self.assertEqual(l.frasi, ["I danni non li leggo qui."])

    def test_non_legge_le_righe_della_scheda_ricopiate(self):
        l = self.leggi("CAPITO: benzina\nTIPO: risposta\nRADIO: Sei a posto.\nBENZINA: 38 kg\n", in_pista=False)
        self.assertEqual(l.frasi, ["Sei a posto."])

    def test_niente_setup_da_un_comando_o_dal_force_feedback(self):
        coda = "\nTIPO: risposta\nRADIO: Va bene.\nSENSAZIONE: trazione\nAZIONE: prepara_setup\n"
        for detto in ("scendo, passa alla schermata", "il force feedback è fastidioso, la macchina vibra"):
            self.assertEqual(self.leggi("CAPITO: " + detto + coda).sensazione, [], detto)
        self.assertEqual(self.leggi("CAPITO: scendo adesso" + coda).azione, "")

    def test_non_ripete_la_stessa_frase(self):
        l = self.leggi("CAPITO: continua ad andare dritta\nTIPO: risposta\nRADIO: Annotato. Aspetta col gas.\n",
                       {"radio": "Annotato. Aspetta col gas."})
        self.assertEqual(l.frasi, [radio_ai.ANCORA_RICEVUTO])


if __name__ == "__main__":
    unittest.main()
