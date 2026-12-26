# -*- coding: utf-8 -*-
"""g01 (Simapex 1.2.0): appunti a voce. Frasi INVENTATE (mai quelle di Otto); gioco, Google e riconoscimento di Windows sono finti."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from simapex import appunti as A, radio, radio_ai, risposte_radio as R, server, versione
from tests.test_r02_radio_veloce import LMU, WAV, BaseVeloce, google_finto

CURVE = [0.10, 0.30, 0.55, 0.80]


class TestRiconoscimento(unittest.TestCase):
    def test_prefissi_espliciti(self):
        casi = {
            "appunto: guardare il segnale prima del ponte": "Guardare il segnale prima del ponte",
            "Appunto, tenere la sinistra": "Tenere la sinistra",
            "nota per me: rilassare le spalle": "Rilassare le spalle",
            "nota per me rilassare le spalle": "Rilassare le spalle",
            "ricordami di controllare le gomme dopo": "Controllare le gomme dopo",
            "ricordami che il vento gira": "Il vento gira",
            "consiglio: aspettare un attimo prima del gas": "Aspettare un attimo prima del gas",
            "consiglio per me tenere il ritmo": "Tenere il ritmo",
            "promemoria sorridere di piu": "Sorridere di piu",
        }
        for frase, atteso in casi.items():
            self.assertEqual(A.riconosci(frase), atteso, frase)

    def test_consiglio_a_se_stesso_senza_prefisso(self):
        for frase in ("devo frenare più tardi dopo il ponte", "bisogna aprire il gas prima all'uscita", "dovrei staccare più presto",
                      "non devo chiudere la traiettoria in ingresso"):
            self.assertIsNotNone(A.riconosci(frase), frase)
        self.assertEqual(A.riconosci("devo frenare più tardi dopo il ponte"), "Devo frenare più tardi dopo il ponte")

    def test_non_sono_appunti(self):
        for frase in ("", "appunto", "nota", "ricordami", "come devo frenare dopo il ponte?", "devo rientrare", "quanta benzina ho",
                      "come sono le gomme", "consigli spenti", "consiglio quale setup monto", "perché devo frenare prima",
                      "sottosterzo in ingresso", "devo andare a letto presto", "mi dici come frenare meglio", "nota come va il tempo?"):
            self.assertIsNone(A.riconosci(frase), frase)

    def test_codice_di_gemini(self):
        self.assertEqual(A.da_codice("tenere ferma la mano destra"), "Tenere ferma la mano destra")
        self.assertEqual(A.da_codice("appunto: tenere ferma la mano"), "Tenere ferma la mano")
        self.assertIsNone(A.da_codice("sì"))
        self.assertIsNone(A.da_codice("e questo come si fa?"))


class TestDati(unittest.TestCase):
    def test_curva_entro_il_5_per_cento(self):
        self.assertEqual(A.curva_vicina(CURVE, 0.33), 2)
        self.assertEqual(A.curva_vicina(CURVE, 0.35), 2)
        self.assertIsNone(A.curva_vicina(CURVE, 0.37))
        self.assertEqual(A.curva_vicina([0.98, 0.5], 0.01), 1)      # a cavallo del traguardo
        self.assertIsNone(A.curva_vicina([], 0.5))
        self.assertIsNone(A.curva_vicina(CURVE, None))

    def test_voce_completa(self):
        st = dict(LMU, auto="auto_x", pista="pista_y", nome_pista="Pista Y", nome_auto="Auto X", sessione=1, giri_completati=4, pos_norm=0.5321,
                  giro_corrente_ms=41200, ultimo_giro_ms=99800)
        giri = [{"ts": 1000 + i * 100, "auto": "auto_x", "pista": "pista_y", "tempo_ms": 99000} for i in range(4)]
        v = A.costruisci("Tenere il ritmo", st, CURVE, ora=1450, giri=giri, pausa=3600, via="gemini", tipo_sessione="qualifica")
        self.assertEqual((v["giro"], v["pos_norm"], v["curva"], v["tipo"], v["sessione"]), (5, 0.5321, None, "qualifica", 1))
        self.assertEqual((v["giro_intero"], v["curva_suggerita"]), (True, 3))      # g01d: nessuna curva detta = giro intero, la curva passata e' solo un suggerimento
        self.assertEqual((v["giro_corrente_ms"], v["ultimo_giro_ms"], v["sessione_id"]), (41200, 99800, 1000))
        self.assertEqual((v["gioco"], v["auto"], v["pista"]), ("Le Mans Ultimate", "auto_x", "pista_y"))
        self.assertIn("blocco", v)
        self.assertIsNone(v["blocco"])
        self.assertTrue(v["data"] and v["ora"] and v["testo"] == "Tenere il ritmo")

    def test_dato_mancante_resta_vuoto_e_il_gioco_spento_non_inventa(self):
        v = A.costruisci("Una nota qualsiasi", {"collegato": False, "gioco": "ACC"}, CURVE)
        for k in ("gioco", "auto", "pista", "giro", "pos_norm", "curva", "giro_corrente_ms", "ultimo_giro_ms", "sessione_id", "tipo"):
            self.assertIsNone(v[k], k)
        v = A.costruisci("Una nota qualsiasi", {"collegato": True, "gioco": "ACC"}, CURVE)
        self.assertIsNone(v["giro"])
        self.assertIsNone(v["curva"])

    def test_blocco_della_sessione_si_aggancia(self):
        with mock.patch.object(A, "BLOCCO", [lambda st: "passo gara"]):
            self.assertEqual(A.costruisci("Una nota qualsiasi", {"collegato": True}, [])["blocco"], "passo gara")

    def test_archivio_e_doppione(self):
        with tempfile.TemporaryDirectory() as d:
            a = A.Appunti(os.path.join(d, "appunti.json"))
            v1 = a.aggiungi(A.costruisci("Prima nota", {"collegato": True}, [], ora=5000))
            v2 = a.aggiungi(A.costruisci("Prima nota", {"collegato": True}, [], ora=5002))     # da due strade: una sola
            self.assertEqual(v1["id"], v2["id"])
            a.aggiungi(A.costruisci("Seconda nota", {"collegato": True}, [], ora=5100))
            self.assertEqual([x["testo"] for x in a.elenco()], ["Prima nota", "Seconda nota"])
            self.assertIsNone(a.aggiungi({}))


class Base2(BaseVeloce):
    def setUp(self):
        super().setUp()
        self.stato = dict(LMU, auto="auto_x", pista="pista_y", nome_pista="Pista Y", sessione=1, giri_completati=3, pos_norm=0.31,
                          giro_corrente_ms=30000, ultimo_giro_ms=101000, velocita=180)
        for p in (mock.patch.object(server, "_curve_pista", lambda pista: CURVE),
                  mock.patch.object(server, "silenzioso", lambda: self.silenzioso),
                  mock.patch.object(server, "_riconoscitore", mock.Mock(pronto=False))):
            p.start()
            self.addCleanup(p.stop)
        self.silenzioso = False
        self._regia = server._regia.livello
        self.addCleanup(lambda: server._regia.imposta_livello(self._regia))
        server._regia.imposta_livello("essenziale")
        server._snap_ptt.update(t=0.0, st=None)

    def salvati(self):
        return server.appunti_dati().elenco()

    def corri2(self, solo=False):
        t0, esito, ev = time.time(), {}, []
        for e in server.radio_veloce(WAV, {}, 1, esito, solo):
            ev.append((round(time.time() - t0, 2), e))
        return [e for _, e in ev], esito


class TestPercorsoRadio(Base2):
    def test_ingegnere_a_voce_dice_solo_segnato(self):
        self.srv = google_finto(0.05, "appunto|appunto: tenere la linea larga all'uscita")
        ev, esito = self.corri2()
        self.assertTrue(esito["fatto"])
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato."])
        self.assertFalse(any("bip" in e or "appunto" in e or "capito" in e for e in ev))
        (v,) = self.salvati()
        self.assertEqual((v["testo"], v["giro"], v["curva"], v["pos_norm"], v["tipo"]), ("Tenere la linea larga all'uscita", 4, None, 0.31, "qualifica"))
        self.assertEqual((v["giro_intero"], v["curva_suggerita"]), (True, 2))
        self.assertEqual((v["giro_corrente_ms"], v["ultimo_giro_ms"], v["via"]), (30000, 101000, "gemini"))

    def test_livello_muto_solo_un_bip(self):
        server._regia.imposta_livello("muto")
        self.srv = google_finto(0.05, "libera|nota per me guardare lontano")
        ev, esito = self.corri2()
        self.assertEqual([e for e in ev if "frase" in e], [])
        self.assertIn({"appunto": {"conferma": "bip", "scritta": "📝 giro intero"}}, ev)
        self.assertEqual(self.salvati()[0]["testo"], "Guardare lontano")

    def test_silenzioso_solo_un_bip_e_nessuna_risposta(self):
        self.silenzioso = True
        self.srv = google_finto(0.05, "libera|ricordami di respirare piano")
        ev, esito = self.corri2(solo=True)
        self.assertEqual([e for e in ev if "frase" in e or "capito" in e], [])
        self.assertIn({"appunto": {"conferma": "bip", "scritta": "📝 giro intero"}}, ev)
        self.assertEqual(self.salvati()[0]["testo"], "Respirare piano")

    def test_silenzioso_una_domanda_non_ha_risposta(self):
        """g01b: col Silenzioso nessuna risposta; una domanda diventa un appunto da confermare, un comando no."""
        self.silenzioso = True
        for testo in ("benzina|quanta benzina ho", "libera|perche sottosterza in curva", "muto|muto"):
            self.srv = google_finto(0.05, testo)
            ev, esito = self.corri2(solo=True)
            self.srv.shutdown()
            self.assertTrue(esito["fatto"], testo)
            self.assertEqual([e for e in ev if "frase" in e or "capito" in e], [], testo)
        self.assertEqual([x["testo"] for x in self.salvati()], ["Quanta benzina ho", "Perche sottosterza in curva"])
        self.assertTrue(all(x["confermare"] for x in self.salvati()))
        self.assertEqual(server._regia.livello, "essenziale")      # «muto» detto in Silenzioso non cambia niente

    def test_silenzioso_senza_rete_nessuna_frase(self):
        self.silenzioso = True
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:1"
        ev, esito = self.corri2(solo=True)
        self.assertEqual([e for e in ev if "frase" in e], [])
        self.assertIn({"appunto_no": True}, ev)

    def test_una_domanda_a_voce_resta_come_prima(self):
        self.srv = google_finto(0.05)
        ev, esito = self.corri2()
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Benzina 42 litri, 14 giri."])
        self.assertEqual(self.salvati(), [])

    def test_prefisso_esplicito_batte_la_domanda_fissa(self):
        self.srv = google_finto(0.05, "benzina|ricordami la benzina per la sosta")
        ev, esito = self.corri2()
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato."])
        self.assertEqual(self.salvati()[0]["testo"], "La benzina per la sosta")

    def test_il_testo_non_finisce_nel_registro_radio(self):
        self.srv = google_finto(0.05, "appunto|appunto: parola segretissima da non scrivere")
        self.corri2()
        giri = open(os.path.join(self.dir, "radio_ai.jsonl"), encoding="utf-8").read() if os.path.exists(os.path.join(self.dir, "radio_ai.jsonl")) else ""
        self.assertNotIn("segretissima", giri)
        self.assertNotIn("segretissima", json.dumps(server._regia.stato()))

    def test_stato_alla_pressione_del_tasto(self):
        pressione = dict(self.stato, pos_norm=0.80, giri_completati=1)
        server._snap_ptt.update(t=time.time(), st=pressione)
        self.srv = google_finto(0.05, "appunto|nota per me guardare il cielo")
        self.corri2()
        v = self.salvati()[0]
        self.assertEqual((v["giro"], v["curva"], v["curva_suggerita"]), (2, None, 4))

    def test_gemini_lento_l_appunto_si_salva_lo_stesso(self):
        with mock.patch.object(radio_ai, "CODIFICA_SCADENZA", 0.3):
            self.srv = google_finto(0.8, "appunto|appunto: provare un'altra linea")
            ev, esito = self.corri2()
            self.assertTrue(any(e.get("frase") == R.RIPETI_NON_SENTITO for e in ev))
            for _ in range(40):
                if self.salvati():
                    break
                time.sleep(0.1)
        self.assertEqual(self.salvati()[0]["testo"], "Provare un'altra linea")


class TestTastoRadioSilenzioso(unittest.TestCase):
    def test_ora_il_tasto_radio_parte_anche_col_silenzioso(self):
        server._silenzio[0] = True
        self.addCleanup(lambda: server._silenzio.__setitem__(0, None))
        with mock.patch.object(server._radio, "premuto") as p, mock.patch.object(server, "radio_scalda"):
            server._ptt.alla_pressione()
            p.assert_called_once()

    def test_col_silenzioso_niente_suoni_e_avvisi(self):
        suoni, voce = [], []
        r = radio.Radio(lambda m: None, voce=lambda t: voce.append(t) or b"", suono=suoni.append, scritta=lambda *a: None,
                        subito=lambda f: f())
        r.muto = lambda: True
        with mock.patch.object(radio, "suona"):
            for c in ("ascolto", "capito", "annullato", "niente", "bloccato"):
                r.esito(c)
            r.avvisa("non_parte")
        self.assertEqual((suoni, voce), ([], []))
        r.muto = lambda: False
        r.esito("ascolto")
        self.assertEqual(suoni, ["ascolto"])


class TestPagina(unittest.TestCase):
    def leggi(self, *p):
        with open(os.path.join(os.path.dirname(server.__file__), *p), encoding="utf-8") as f:
            return f.read()

    def test_silenzioso_js_lascia_passare_solo_gli_appunti(self):
        j = self.leggi("web", "silenzioso.js")
        self.assertNotIn('"micInizia","ingegnere"', j)
        self.assertIn("solo_appunti:true", j)
        self.assertIn("window.bipAppunto", j)
        self.assertIn("window.micInizia=", j)
        self.assertIn("window.aiChiedi=", j)

    def test_app_js_non_lascia_al_browser_gli_appunti(self):
        a = self.leggi("web", "app.js")
        self.assertIn("APPUNTO_RX", a)
        self.assertIn("ev.appunto||ev.appunto_no", a)

    def test_versione_e_novita(self):
        self.assertEqual(versione.VERSIONE, "1.3.1")
        self.assertIn("1.2.0: Appunti a voce", self.leggi("web", "app.js").split("const NOVITA=[")[1])


class TestCopiaOnline(unittest.TestCase):
    def test_copia_nei_dati_privati_solo_se_cambia(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "cartella_dati", lambda: d), \
                mock.patch.object(server.invio, "carica_file") as c:
            stato = {}
            server._invio_appunti({"gh_token": "x"}, stato)
            c.assert_not_called()                      # niente da mandare
            server.appunti_dati().aggiungi(A.costruisci("Una nota", {"collegato": True}, []))
            server._invio_appunti({"gh_token": "x"}, stato)
            server._invio_appunti({"gh_token": "x"}, stato)
            self.assertEqual(c.call_count, 1)
            self.assertEqual(c.call_args[0][2], "pc/appunti.json")
            self.assertNotIn("Una nota", c.call_args[0][4])


if __name__ == "__main__":
    unittest.main()
