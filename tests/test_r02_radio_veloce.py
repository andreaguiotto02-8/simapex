# -*- coding: utf-8 -*-
"""r02: domande fisse con risposta locale (senza IA), segnalazioni per il setup, riconoscimento di Windows e Gemini solo per il codice.
Dati INVENTATI di Le Mans Ultimate, ACC e F1 25; Google e il riconoscimento di Windows sono finti."""
import json
import os
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from simapex import radio, radio_ai, riconoscimento_win, risposte_radio as R, server

LMU = {"collegato": True, "gioco": "Le Mans Ultimate", "carburante": 42.0, "consumo_giro": 3.0, "giri_totali": 20, "giri_completati": 8,
       "temp_gomme": [72, 74, 70, 71], "pressioni": [27.1, 27.3, 26.8, 26.9], "usura_gomme": [12, 14, 10, 11], "posizione": 5,
       "gap_lmu_davanti_ms": 3400, "gap_lmu_dietro_ms": 1200, "ultimo_giro_ms": 102345, "miglior_giro_ms": 101800, "delta_ms": 320,
       "tempo_rimasto_s": 1500, "temp_asfalto": 31.0, "temp_aria": 24.0, "pioggia": 0.0, "sessione": 2}
ACC = {"collegato": True, "gioco": "ACC", "carburante": 30.0, "consumo_giro": 2.5, "giri_totali": 0, "giri_completati": 6,
       "temp_gomme": [80, 82, 78, 79], "pressioni": [26.7, 26.7, 26.5, 26.6], "posizione": 3, "ultimo_giro_ms": 118200, "miglior_giro_ms": 117900,
       "delta_ms": -150, "tempo_rimasto_s": 1200, "temp_asfalto": 28.0, "temp_aria": 22.0, "sessione": 2}
F1 = {"collegato": True, "gioco": "F1 25", "carburante": 10.0, "giri_carburante_gioco": 4.0, "giri_totali": 10, "giri_completati": 4,
      "temp_gomme": [90, 92, 88, 89], "pressioni": [22.5, 22.6, 21.0, 21.1], "usura_gomme": [20, 22, 25, 24], "posizione": 7, "distacco_davanti_ms": 1500,
      "distacco_dietro_ms": 800, "ultimo_giro_ms": 91000, "miglior_giro_ms": 90500, "delta_ms": 0, "meteo": "Sereno", "temp_asfalto": 35.0,
      "temp_aria": 26.0, "sessione": 2}
VUOTO = {"collegato": True, "gioco": "Le Mans Ultimate"}
DOMANDE_DATI = [c for c in R.RISPOSTE]


def parole(t):
    return len(t.split())


class TestRisposteLocali(unittest.TestCase):
    def test_ogni_domanda_ogni_gioco_massimo_12_parole(self):
        for nome, d in (("LMU", LMU), ("ACC", ACC), ("F1 25", F1)):
            for cod in DOMANDE_DATI:
                t = R.rispondi(cod, d)
                self.assertTrue(t, (nome, cod))
                self.assertLessEqual(parole(t), 12, (nome, cod, t))

    def test_dato_mancante_dice_che_il_gioco_non_lo_da(self):
        for cod in DOMANDE_DATI:
            if cod in ("benzina_sosta", "basta_benzina") or cod == "rientro":
                continue
            self.assertEqual(R.rispondi(cod, VUOTO), R.NON_DATO, cod)
        self.assertEqual(R.rispondi("basta_benzina", VUOTO), R.NON_DATO)
        self.assertEqual(R.rispondi("benzina_sosta", VUOTO), R.NON_DATO)
        self.assertEqual(R.rispondi("rientro", VUOTO), R.NON_DATO)

    def test_acc_non_ha_i_distacchi(self):
        self.assertEqual(R.rispondi("davanti", ACC), R.NON_DATO)
        self.assertEqual(R.rispondi("dietro", ACC), R.NON_DATO)
        self.assertEqual(R.rispondi("usura", ACC), R.NON_DATO)

    def test_non_collegato(self):
        self.assertEqual(R.rispondi("benzina", {"collegato": False}), R.NON_COLLEGATO)

    def test_benzina(self):
        self.assertEqual(R.rispondi("benzina", LMU), "Benzina 42 litri, 14 giri.")
        self.assertEqual(R.rispondi("benzina", F1), "Benzina 10 chili, 4 giri.")

    def test_basta_la_benzina(self):
        self.assertEqual(R.rispondi("basta_benzina", LMU), "Sì, la benzina basta: avanzano 2 giri.")
        poca = dict(LMU, carburante=20.0)
        self.assertEqual(R.rispondi("basta_benzina", poca), "No, mancano 5,3 giri di benzina.")
        self.assertEqual(R.rispondi("basta_benzina", F1), "No, mancano 2 giri di benzina.")
        self.assertEqual(R.rispondi("basta_benzina", dict(LMU, consumo_giro=None)), R.NON_MISURATO)

    def test_benzina_alla_sosta(self):
        self.assertEqual(R.rispondi("benzina_sosta", LMU), "Benzina: non serve aggiungerne. Gomme no, usura 14 per cento.")
        self.assertEqual(R.rispondi("benzina_sosta", dict(LMU, carburante=20.0)), "Metti 18 litri. Gomme no, usura 14 per cento.")
        self.assertEqual(R.rispondi("benzina_sosta", F1), "Metti 7 chili. Gomme no, usura 25 per cento.")

    def test_gomme_giudizio_e_asse(self):
        self.assertEqual(R.rispondi("gomme", LMU), "Gomme in temperatura: davanti 73, dietro 70.")
        self.assertIn("fredde", R.rispondi("gomme", dict(LMU, temp_gomme=[40, 41, 39, 40])))
        self.assertIn("calde", R.rispondi("gomme", dict(LMU, temp_gomme=[110, 112, 90, 90])))

    def test_pressioni_usura_distacchi_posizione(self):
        self.assertEqual(R.rispondi("pressioni", LMU), "Pressioni davanti 27,2, dietro 26,9.")
        self.assertIn("giuste", R.rispondi("pressioni", ACC))
        self.assertEqual(R.rispondi("usura", LMU), "Usura gomme: davanti 13 per cento, dietro 10.")
        self.assertEqual(R.rispondi("davanti", LMU), "Davanti hai 3,4 secondi.")
        self.assertEqual(R.rispondi("dietro", F1), "Dietro hai 8 decimi.")
        self.assertEqual(R.rispondi("posizione", F1), "Posizione 7.")

    def test_tempi_delta_giri_rimasti(self):
        self.assertTrue(R.rispondi("ultimo_giro", LMU).endswith("."))
        self.assertTrue(R.rispondi("giro_migliore", LMU).startswith("Migliore"))
        self.assertEqual(R.rispondi("delta", LMU), "Delta più 3 decimi.")
        self.assertEqual(R.rispondi("delta", ACC), "Delta meno 2 decimi.")
        self.assertEqual(R.rispondi("delta", F1), "Delta a zero.")
        self.assertEqual(R.rispondi("rimasti", LMU), "Mancano 25 minuti e 12 giri.")
        self.assertEqual(R.rispondi("rimasti", F1), "Mancano 6 giri.")

    def test_rientro_meteo_e_il_resto(self):
        self.assertEqual(R.rispondi("rientro", dict(LMU, carburante=20.0)), "Rientra entro 5 giri: la benzina non basta.")
        self.assertEqual(R.rispondi("rientro", LMU), "Per ora non serve rientrare.")
        self.assertIn("rientra presto", R.rispondi("rientro", dict(F1, carburante=30.0, giri_carburante_gioco=12.0, usura_gomme=[70, 70, 65, 66])))
        self.assertEqual(R.rispondi("meteo", F1), "Sereno, asfalto 35, aria 26.")
        self.assertEqual(R.rispondi("meteo", LMU), "Asciutto, asfalto 31, aria 24.")
        self.assertEqual(R.rispondi("mi_senti", None), "Forte e chiaro.")
        self.assertEqual(R.rispondi("ripeti", None, "Benzina 42 litri."), "Benzina 42 litri.")
        self.assertEqual(R.rispondi("ripeti", None, ""), "Non ho ancora detto niente.")


class TestCapire(unittest.TestCase):
    def test_tutte_le_frasi_in_elenco_si_capiscono(self):
        for frase, cod in R.tutte_le_frasi():
            self.assertEqual(R.capisci(frase), cod, frase)

    def test_pulsanti_pc_e_telefono(self):
        pc = {"Distacco davanti": "davanti", "Vantaggio dietro": "dietro", "Gomme": "gomme", "Carburante": "benzina", "Quando rientro?": "rientro"}
        tel = {"carburante": "benzina", "gomme": "gomme", "devo rientrare ai box?": "rientro", "quanti giri mancano?": "rimasti",
               "in che posizione sono?": "posizione", "distacco davanti?": "davanti", "distacco dietro?": "dietro"}
        for q, cod in list(pc.items()) + list(tel.items()):
            self.assertEqual(R.capisci(q), cod, q)

    def test_frasi_lunghe_o_libere_vanno_all_ingegnere(self):
        for q in ["perché sottosterza così tanto in uscita dalla curva del tornantino", "dammi un consiglio per il setup", "come faccio a frenare meglio",
                  "che gomme monto per la prossima gara"]:
            self.assertIsNone(R.capisci(q), q)

    def test_segnalazioni(self):
        self.assertEqual(R.capisci("c'è sottosterzo in ingresso"), "sotto_ingresso")
        self.assertEqual(R.capisci("sovrasterzo in uscita"), "sovra_uscita")
        self.assertEqual(R.capisci("bloccaggio davanti"), "blocco_ant")
        self.assertEqual(R.capisci("pattina in uscita"), "trazione")
        self.assertEqual(R.conferma("sotto_ingresso"), "Ricevuto, sottosterzo in ingresso.")
        self.assertEqual(R.conferma("trazione"), "Ricevuto, pattina in uscita.")
        for cod in R.SEGNALAZIONI:
            self.assertLessEqual(parole(R.conferma(cod)), 12)

    def test_istruzioni_di_gemini_sotto_i_600_caratteri(self):
        self.assertLess(len(radio_ai.istruzioni_codifica()), 600)
        self.assertEqual(radio_ai.leggi_codice("benzina|quanta benzina ho"), ("benzina", "quanta benzina ho"))
        self.assertEqual(radio_ai.leggi_codice("boh|ciao")[0], "libera")
        self.assertIsNone(radio_ai.leggi_codice("risposta senza barra"))


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        server._squadra[0] = None
        self.addCleanup(lambda: server._squadra.__setitem__(0, None))
        server._ultima_segnalazione.update(k=None, t=0.0)
        server._ultima_detta[0] = ""
        for p in (mock.patch.object(server, "cartella_dati", lambda: self.dir),
                  mock.patch.object(server, "_dati_radio", lambda: dict(self.stato))):
            p.start()
            self.addCleanup(p.stop)
        self.stato = dict(LMU)


class TestSegnalazioni(Base):
    def prova(self, stato):
        with mock.patch.object(server._lettore, "stato", lambda: stato):
            return server.radio_risposta("sotto_ingresso", "sottosterzo in ingresso alla curva 5")

    def test_salvata_con_giro_curva_e_situazione(self):
        st = dict(LMU, auto="Ferrari 499P", pista="Monza", nome_pista="Monza", freno=0.8, sterzo=0.1, velocita=180, in_box=False)
        r = self.prova(st)
        self.assertEqual(r["testo"], "Ricevuto, sottosterzo in ingresso.")
        voci = server.memoria_dati()._leggi()["problemi"]
        self.assertEqual(len(voci), 1)
        self.assertEqual((voci[0]["k"], voci[0]["curva"], voci[0]["giro"], voci[0]["situazione"]), ("sotto_ingresso", 5, 9, "in frenata"))
        self.assertIn("sotto_ingresso", server.box_squadra()._combo(server.box_squadra()._info(st)).get("sensazioni", []))

    def test_curva_dalla_posizione_in_pista(self):
        tr = {"x": [0, 1], "z": [0, 1], "curve": [0.10, 0.50, 0.80], "lunghezza_m": 5000}
        st = dict(LMU, auto="A", pista="Monza", pos_norm=0.51, velocita=150)
        with mock.patch.object(server.circuito, "carica_tracciato", lambda p, c: tr):
            self.assertEqual(server._curva_vicina(st), 2)
            self.assertIsNone(server._curva_vicina(dict(st, pos_norm=0.65)))

    def test_stessa_frase_da_due_strade_una_nota_sola(self):
        st = dict(LMU, auto="A", pista="Monza", nome_pista="Monza")
        self.prova(st)
        self.prova(st)
        self.assertEqual(len(server.memoria_dati()._leggi()["problemi"]), 1)

    def test_problema_auto_e_tutte_le_segnalazioni_hanno_conferma_e_nota(self):
        st = dict(LMU, auto="A", pista="Monza", nome_pista="Monza")
        for cod in R.SEGNALAZIONI:
            server._ultima_segnalazione.update(k=None, t=0.0)
            with mock.patch.object(server._lettore, "stato", lambda: st):
                r = server.radio_risposta(cod)
            self.assertTrue(r["ok"] and r["tipo"] == "segnalazione" and r["testo"].startswith("Ricevuto"), cod)
        self.assertEqual(len(server.memoria_dati()._leggi()["problemi"]), len(R.SEGNALAZIONI))


class TestLivelloERipeti(Base):
    def test_livello_a_voce_e_ripeti(self):
        with mock.patch.object(server._lettore, "stato", lambda: self.stato):
            self.assertEqual(server.radio_risposta("coach")["tipo"], "livello")
            self.assertEqual(server._regia.livello, "coach")
            server.radio_risposta("essenziale")
            self.assertEqual(server._regia.livello, "essenziale")
            server.radio_risposta("benzina")
            self.assertEqual(server.radio_risposta("ripeti")["testo"], "Benzina 42 litri, 14 giri.")
            self.assertFalse(server.radio_risposta(testo="mi spieghi la teoria del setup per favore")["ok"])


# ---- Google finto: risponde «CODICE|frase» dopo un po' ----
def google_finto(secondi=0.15, testo="benzina|quanta benzina ho", stato=200):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200)
            self.send_header("content-length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            time.sleep(secondi)
            corpo = ("data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": testo}]}}]}) + "\n\n").encode()
            self.send_response(stato)
            self.send_header("content-type", "text/event-stream")
            self.send_header("content-length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % srv.server_port
    return srv


WAV = b"RIFF" + b"\0" * 8000


class BaseVeloce(Base):
    def setUp(self):
        super().setUp()
        radio_ai.RETE.pronto = None
        for p in (mock.patch.object(server, "chiave_radio", lambda: "chiave-finta"),
                  mock.patch.object(server._lettore, "stato", lambda: self.stato)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: os.environ.pop("SIMAPEX_GEMINI_API", None))
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()

    def corri(self, wav=WAV):
        t0, esito, ev = time.time(), {}, []
        for e in server.radio_veloce(wav, {}, 1, esito):
            ev.append((round(time.time() - t0, 2), e))
        return ev, esito, round(time.time() - t0, 2)

    def frase(self, ev):
        return next((e["frase"] for _, e in ev if "frase" in e), None)


class TestVeloce(BaseVeloce):
    def test_gemini_solo_per_il_codice_risposta_costruita_dal_programma(self):
        self.srv = google_finto(0.15)
        ev, esito, tot = self.corri()
        self.assertTrue(esito["fatto"])
        self.assertEqual(self.frase(ev), "Benzina 42 litri, 14 giri.")
        self.assertLess(tot, 1.0, "tempo dalla domanda alla risposta (Gemini finto da 0,15 s)")
        print("\n  [misura] Gemini per il solo codice: %.2f s" % tot)

    def test_domanda_libera_va_alla_strada_lunga(self):
        self.srv = google_finto(0.05, "libera|perche sottosterza in curva")
        ev, esito, tot = self.corri()
        self.assertFalse(esito.get("fatto"))
        self.assertEqual(ev, [])

    def test_senza_voce_un_bip_e_nessuna_frase(self):
        self.srv = google_finto(0.05, "niente|")
        ev, esito, tot = self.corri()
        self.assertTrue(esito["fatto"])
        self.assertTrue(any("bip" in e for _, e in ev))
        self.assertIsNone(self.frase(ev))

    def test_gemini_lento_entro_3_5_secondi_ripeti(self):
        self.srv = google_finto(6.0)
        ev, esito, tot = self.corri()
        self.assertEqual(self.frase(ev), R.RIPETI_NON_SENTITO)
        self.assertLess(tot, 4.3)      # d01: attesa 3,5 s (era 2,4)

    def test_senza_rete_frase_senza_rete(self):
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:1"
        ev, esito, tot = self.corri()
        self.assertEqual(self.frase(ev), R.SENZA_RETE)
        self.assertLess(tot, 4.3)      # d01: attesa 3,5 s (era 2,4)

    def test_segnalazione_a_voce(self):
        self.srv = google_finto(0.05, "sovra_uscita|sovrasterzo in uscita")
        self.stato = dict(LMU, auto="A", pista="Monza", nome_pista="Monza")
        ev, esito, tot = self.corri()
        self.assertEqual(self.frase(ev), "Ricevuto, sovrasterzo in uscita.")
        self.assertEqual(server.memoria_dati()._leggi()["problemi"][0]["k"], "sovra_uscita")

    def test_il_pulsante_e_la_voce_danno_la_stessa_risposta(self):
        self.srv = google_finto(0.05)
        ev, _, _ = self.corri()
        self.assertEqual(self.frase(ev), server.radio_risposta(testo="Carburante", da="pulsante")["testo"])


class TestDalServer(BaseVeloce):
    """Tutto il percorso vero: richiesta HTTP della finestra -> programma -> risposta riga per riga (Google finto)."""

    def setUp(self):
        super().setUp()
        self.web = server.ServerUnico(("127.0.0.1", 0), server.Gestore)
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)

    def posta(self, percorso, corpo):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.web.server_port, timeout=10)
        c.request("POST", percorso, json.dumps(corpo), {"Content-Type": "application/json"})
        return c.getresponse().read().decode("utf-8")

    def test_pulsante_subito_senza_ia(self):
        t0 = time.time()
        r = json.loads(self.posta("/api/radio-risposta", {"testo": "Carburante", "da": "pulsante"}))
        self.assertEqual(r["testo"], "Benzina 42 litri, 14 giri.")
        self.assertLess(time.time() - t0, 0.5)
        self.assertFalse(json.loads(self.posta("/api/radio-risposta", {"testo": "come devo cambiare le molle per Imola"}))["ok"])

    def test_audio_dal_tasto_alla_risposta(self):
        import base64
        self.srv = google_finto(0.15)
        t0 = time.time()
        righe = [json.loads(x) for x in self.posta("/api/radio-ai", {"audio": base64.b64encode(WAV).decode("ascii")}).splitlines() if x.strip()]
        tot = time.time() - t0
        self.assertEqual([x["frase"] for x in righe if "frase" in x], ["Benzina 42 litri, 14 giri."])
        self.assertTrue(any("fine" in x for x in righe))
        self.assertLess(tot, 1.0)
        print("\n  [misura] dal tasto alla risposta (HTTP + Gemini finto 0,15 s): %.2f s" % tot)


FINTO_WINDOWS = textwrap.dedent('''
    import sys
    print("PRONTO", flush=True)
    for riga in sys.stdin:
        ident = riga.split(" ")[0]
        print("RIS %s 0.91 quanta benzina ho" % ident, flush=True)
''')


class TestRiconoscimentoWindows(Base):
    def avvia(self, programma):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        f = os.path.join(t.name, "finto.py")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(programma)
        r = riconoscimento_win.Riconoscitore(t.name, comando=[sys.executable, f])
        self.addCleanup(r.chiudi)
        r.avvia()
        fine = time.time() + 10
        while r.stato == "avvio" and time.time() < fine:
            time.sleep(0.05)
        return r

    def test_risposta_sotto_mezzo_secondo_senza_gemini(self):
        r = self.avvia(FINTO_WINDOWS)
        self.assertTrue(r.pronto)
        with mock.patch.object(server, "_riconoscitore", r), mock.patch.object(server, "chiave_radio", lambda: None), \
                mock.patch.object(server._lettore, "stato", lambda: self.stato):
            os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:1"      # niente rete: Gemini non c'entra
            self.addCleanup(lambda: os.environ.pop("SIMAPEX_GEMINI_API", None))
            t0, esito = time.time(), {}
            ev = list(server.radio_veloce(WAV, {}, 1, esito))
            tot = time.time() - t0
        self.assertEqual(next(e["frase"] for e in ev if "frase" in e), "Benzina 42 litri, 14 giri.")
        self.assertLess(tot, 0.5)
        print("\n  [misura] riconoscimento di Windows finto: %.3f s" % tot)

    def test_non_sicuro_si_passa_a_gemini(self):
        r = self.avvia(FINTO_WINDOWS.replace("0.91", "0.40"))
        self.assertIsNone(r.riconosci(WAV))

    def test_senza_italiano_o_che_non_parte_non_blocca(self):
        r = self.avvia("print('NO_IT', flush=True)\n")
        self.assertFalse(r.pronto)
        self.assertEqual(r.stato, "no_it")
        self.assertIsNone(r.riconosci(WAV))
        r2 = riconoscimento_win.Riconoscitore(self.dir, comando=["programma-che-non-esiste-xyz"])
        r2.avvia()
        time.sleep(0.5)
        self.assertFalse(r2.pronto)

    def test_la_grammatica_ha_solo_frasi_normali(self):
        frasi = [R.normalizza(f) for f, _ in R.tutte_le_frasi()]
        self.assertGreater(len(frasi), 100)
        self.assertTrue(all(f and f == f.lower() and "'" not in f for f in frasi))


class TestBipSenzaVoce(unittest.TestCase):
    def test_tasto_premuto_senza_voce_solo_un_bip(self):
        suoni, voci, scritte = [], [], []
        r = radio.Radio(log=lambda m: None, voce=lambda t: voci.append(t) or b"", microfono=lambda: (None, "ok"), suono=suoni.append,
                        scritta=lambda t, s=0: scritte.append(t), subito=lambda f: f())
        r.esito("niente")
        self.assertEqual(suoni, ["bip"])
        self.assertEqual(voci, [])
        self.assertFalse([t for t in scritte if t])


if __name__ == "__main__":
    unittest.main()
