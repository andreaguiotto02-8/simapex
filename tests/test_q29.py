# -*- coding: utf-8 -*-
"""q29: l'ingegnere impara da ogni sessione, si ricorda delle conversazioni passate, dialoga in modo piu' naturale.
Tutte le frasi sono INVENTATE."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from simapex import conversazioni, impara, ingegnere, memoria_ing, radio_ai, server, squadra, tutor

T0 = 1_800_000_000      # un istante qualunque (le prove non dipendono dall'ora vera)


def riga(i, tipo="risposta", capito="quanta benzina ho", ora=None):
    return {"id": i, "tipo": tipo, "capito": capito, "radio": "x", "ora": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ora or T0 + i))}


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.T = tutor.Tutor(os.path.join(t.name, "tutor.json"))


class TestImpara(Base):
    def test_numeri_domande_capite_e_giudizi(self):
        righe = [riga(1), riga(2, "comando"), riga(3, "non_capito", "boh quel coso"), riga(4, "detto"), riga(5, "errore")]
        giud = [{"giudizio": "inutile"}, {"giudizio": "inutile"}, {"giudizio": "troppo_lunga"}, {"giudizio": "utile"}]
        n = impara.numeri(righe, giud, 1)
        self.assertEqual((n["capite"], n["non_capite"], n["domande"], n["pct"]), (2, 2, 4, 50))
        self.assertEqual((n["inutili"], n["lunghe"], n["utili"]), (2, 1, 1))
        self.assertIsNone(impara.numeri([], [], 0)["pct"])

    def test_correzioni_sicure_solo_con_prove_ripetute(self):
        g = lambda k, v, n: [{"chiave": k, "frase": "f", "giudizio": v}] * n
        sil, pref = impara.decidi(g("g_freddo", "inutile", 2) + g("press", "utile", 2) + g("us60", "inutile", 1))
        self.assertEqual((sil, pref), (["g_freddo"], ["press"]))
        # una sola volta non basta; se e' stata anche «utile» non si tocca; le frasi di sicurezza mai
        sil, pref = impara.decidi(g("us60", "inutile", 1) + g("dav1", "inutile", 3) + g("dav1", "utile", 1) + g("carb2", "inutile", 5) + g("spot_dx", "inutile", 4))
        self.assertEqual((sil, pref), ([], []))
        # senza chiave si usa la frase (numeri tolti)
        sil, _ = impara.decidi([{"frase": "Gomme a 62 gradi.", "giudizio": "inutile"}, {"frase": "Gomme a 71 gradi.", "giudizio": "inutile"}])
        self.assertEqual(sil, ["gomme a # gradi"])

    def test_intenti_sono_capiti_dal_programma(self):
        """Ogni domanda canonica deve arrivare alla stessa regola di rispostaLocale (stesso ordine, stesse parole) in app.js."""
        js = open(os.path.join(os.path.dirname(server.__file__), "web", "app.js"), encoding="utf-8").read()
        regole = {"benzina": "carburante|benzina|serbatoio", "gomme": "gomm|usura|pression", "pressioni": "gomm|usura|pression",
                  "posizione": "posizion|che sono|in che", "passo": "ritmo|passo|differenza|veloc", "giri_rimasti": "quanti giri|mancano|rimast",
                  "box": "box|rientr|pit|sosta", "meteo": "mete|piogg|bagnato|asciutto", "distacco_davanti": "distacc|davanti|chi ho",
                  "distacco_dietro": "dietro|vantaggio|difend"}
        import re
        for i, q in impara.INTENTI.items():
            self.assertIn(regole[i], js, i)
            self.assertTrue(re.search(regole[i], q.lower()), (i, q))
        self.assertEqual(set(regole), set(impara.INTENTI))

    def test_modi_solo_frasi_vere_e_intenti_dell_elenco(self):
        viste = ["quanto carburante mi rimane", "che temperatura hanno le coperture"]
        graz = {"modi": [{"frase": "Quanto carburante mi rimane?", "intento": "benzina"},
                         {"frase": "una frase inventata dal modello", "intento": "benzina"},
                         {"frase": "che temperatura hanno le coperture", "intento": "cancella_tutto"},
                         {"frase": "quanto carburante mi rimane", "intento": "benzina"}]}
        ok = impara.valida_modi(graz, viste, [])
        self.assertEqual(ok, [{"n": "quanto carburante mi rimane", "i": "benzina", "q": "quanta benzina ho"}])
        self.assertEqual(impara.valida_modi(graz, viste, ok), [])      # gia' imparata
        self.assertEqual(impara.valida_proposte({"proposte": ["breve", "Vuoi che l'ingegnere dica meno cose sulle gomme?"] * 2}),
                         ["Vuoi che l'ingegnere dica meno cose sulle gomme?"])

    def test_sessione_completa_con_gemini_finto(self):
        for i in range(2):
            self.T.giudica("Gomme a %d gradi." % (60 + i), "inutile", "g_freddo", ora=T0 + i)
        self.T.giudica("Pressioni da correggere.", "utile", "press", ora=T0 + 5)
        self.T.non_capita("quanto carburante mi rimane", {}, "voce", ora=T0 + 6)
        giud, nonc = self.T.eventi_dopo(0)
        finto = lambda chiave, frasi, num: {"modi": [{"frase": frasi[0], "intento": "benzina"}], "proposte": ["Vuoi che l'ingegnere ti dica la benzina a ogni giro?"]}
        v = impara.impara(self.T, [riga(1), riga(2), riga(3, "non_capito", "boh")], giud, nonc, "chiave", ora=T0 + 100, gemini=finto)
        self.assertEqual((v["capite"], v["non_capite"], v["pct"], v["inutili"], v["utili"]), (2, 2, 50, 2, 1))
        imp = self.T.imparato()
        self.assertEqual(imp["silenziate"], ["g_freddo"])
        self.assertEqual(imp["modi"][0]["q"], "quanta benzina ho")
        self.assertEqual(imp["proposte"][0]["id"][:4], "ing-")
        self.assertEqual(self.T.stato()["silenziate"], ["g_freddo"])
        # la seconda volta non c'e' piu' niente di nuovo da imparare
        self.assertEqual(self.T.eventi_dopo(imp["fino_a"]), ([], []))
        m = impara.migliora(imp)
        self.assertEqual((m["n_sessioni"], m["ultima"], m["modi"]), (1, 50, 1))
        self.assertNotIn("carburante", json.dumps(m))      # nessuna frase di Otto nei numeri che vanno online

    def test_gemini_che_non_risponde_non_perde_niente(self):
        self.T.non_capita("quanto carburante mi rimane", {}, "voce", ora=T0)
        giud, nonc = self.T.eventi_dopo(0)

        def guasto(*a):
            raise RuntimeError("rete")
        v = impara.impara(self.T, [], giud, nonc, "chiave", ora=T0 + 10, gemini=guasto)
        self.assertIs(v["gemini"], False)
        self.assertEqual(v["non_capite"], 1)      # i numeri ci sono comunque
        self.assertEqual(self.T.imparato()["arretrati"], ["quanto carburante mi rimane"])
        buono = lambda c, frasi, n: {"modi": [{"frase": "quanto carburante mi rimane", "intento": "benzina"}], "proposte": []}
        impara.impara(self.T, [], [], [], "chiave", ora=T0 + 20, gemini=buono)      # alla prossima sessione le riprova
        self.assertEqual(self.T.imparato()["modi"][0]["i"], "benzina")
        self.assertEqual(self.T.imparato()["arretrati"], [])

    def test_senza_chiave_restano_i_numeri_e_le_correzioni(self):
        self.T.giudica("Frase.", "inutile", "g_freddo", ora=T0)
        self.T.giudica("Frase.", "inutile", "g_freddo", ora=T0 + 1)
        g, n = self.T.eventi_dopo(0)
        v = impara.impara(self.T, [], g, n, None, ora=T0 + 5)
        self.assertEqual(v["inutili"], 2)
        self.assertEqual(self.T.imparato()["silenziate"], ["g_freddo"])

    def test_la_sessione_e_finita_solo_a_gioco_fermo(self):
        righe = [riga(1, ora=T0)]
        self.assertFalse(impara.pronta(righe, False, False, T0 + 60))
        self.assertTrue(impara.pronta(righe, False, False, T0 + 130))
        self.assertFalse(impara.pronta(righe, True, False, T0 + 130))      # gioco ancora aperto: aspetta un quarto d'ora
        self.assertTrue(impara.pronta(righe, True, False, T0 + 16 * 60))
        self.assertFalse(impara.pronta(righe, False, True, T0 + 500))      # mai in pista


class TestImparaNelServer(Base):
    def prova(self, stato, quando):
        with mock.patch.object(server, "cartella_dati", lambda: self.dir), mock.patch.object(server._lettore, "stato", lambda: stato), \
                mock.patch.object(server, "chiave_radio", lambda: "k"), \
                mock.patch.object(impara, "chiedi_modi", lambda c, f, n: {"modi": [{"frase": f[0], "intento": "posizione"}], "proposte": []}):
            server._impara_stato.update(prossima=0.0)
            return server.controlla_impara(quando)

    def test_a_gioco_chiuso_impara_una_volta_sola(self):
        t = tutor.Tutor(os.path.join(self.dir, "tutor.json"))
        t.non_capita("che posto occupo adesso", {}, "voce", ora=T0)
        self.assertIsNone(self.prova({"collegato": True, "velocita": 120}, T0 + 10 * 3600))      # in pista: mai
        self.assertIsNone(self.prova({"collegato": False}, T0 + 30))                                # troppo presto
        v = self.prova({"collegato": False}, T0 + 400)
        self.assertEqual((v["non_capite"], v["modi_nuovi"]), (1, 1))
        self.assertIsNone(self.prova({"collegato": False}, T0 + 800))                               # gia' imparato
        self.assertEqual(t.stato()["modi"][0]["q"], "in che posizione sono")

    def test_le_proposte_vanno_nelle_richieste_senza_toccare_quelle_vere(self):
        t = tutor.Tutor(os.path.join(self.dir, "tutor.json"))
        t.salva_imparato({"proposte": [{"id": "ing-1216-benzina", "titolo": "Vuoi che l'ingegnere dica la benzina a ogni giro?", "ts": 1}]})
        with mock.patch.object(server, "cartella_dati", lambda: self.dir):
            server.salva_richieste({"lista": [{"id": "prova-1", "titolo": "una prova", "tipo": "prova", "riga": False, "passi": []}], "risposte": {}, "t": 0})
            d = server.carica_richieste()
            self.assertEqual([r["id"] for r in d["lista"]], ["prova-1", "ing-1216-benzina"])
            self.assertEqual(server.richieste_aperte(d)[1]["tipo"], "idea")
            salvato = json.load(open(server._file_richieste(), encoding="utf-8"))
            self.assertEqual([r["id"] for r in salvato["lista"]], ["prova-1"])      # le proposte non finiscono nel file delle richieste vere
            d["risposte"]["ing-1216-benzina"] = {"esito": "no"}
            self.assertEqual([r["id"] for r in server.richieste_aperte(d)], ["prova-1"])


class TestMemoria(Base):
    def setUp(self):
        super().setUp()
        self.M = memoria_ing.MemoriaIng(os.path.join(self.dir, "m.json"))
        self.info = {"gioco": "Le Mans Ultimate", "auto": "296", "pista": "imola", "nome_pista": "Imola"}

    def test_curva_detta_da_otto(self):
        c = memoria_ing.curva_da
        self.assertEqual((c("sottosterzo alla curva due"), c("curva 12 non gira"), c("alla 5 scappa"), c("non gira"), c("curva ventitre")), (2, 12, 5, None, None))

    def test_l_altra_volta(self):
        ora = T0 + 5 * 86400
        self.assertIsNone(self.M.ricordo(self.info, [], ora))      # niente da ricordare
        self.M.problema(self.info, ["sotto_ingresso"], "in curva due non entra", ora=T0)
        self.M.problema({"gioco": "ACC", "auto": "x", "pista": "spa"}, ["sovra_uscita"], "", ora=T0)
        self.assertEqual(self.M.ricordo(self.info, [], ora), "L'altra volta a Imola avevi sottosterzo in ingresso alla curva 2.")
        self.assertIsNone(self.M.ricordo(self.info, [], T0 + 600))      # nella stessa uscita non e' «l'altra volta»
        self.assertIsNone(self.M.ricordo({"gioco": "Le Mans Ultimate", "auto": "296", "pista": "spa"}, [], ora))

    def test_con_la_modifica_gia_fatta(self):
        ora = T0 + 5 * 86400
        self.M.problema(self.info, ["sotto_ingresso"], "curva 2", ora=T0)
        q = time.strftime("%d/%m %H:%M", time.localtime(T0 + 86400))
        passi = [{"quando": q, "ritorno": False, "esito": "meglio", "modifiche": [{"id": "ala", "passi": -1, "voce": "Aerodinamica > Ala posteriore (clic)", "nuovo": "5"}]}]
        self.assertEqual(self.M.ricordo(self.info, passi, ora),
                         "L'altra volta a Imola avevi sottosterzo in ingresso alla curva 2. Ho già tolto uno scatto a «Ala posteriore»: è andata meglio.")
        passi[0]["esito"] = "peggio"      # andata peggio e tornata indietro: non lo vanta
        self.assertNotIn("Ho già", self.M.ricordo(self.info, passi, ora))

    def test_piu_volte_e_note_nella_stessa_uscita(self):
        for g in range(3):
            self.M.problema(self.info, ["sotto_ingresso"], "", ora=T0 + g * 86400)
        self.M.problema(self.info, ["sotto_ingresso"], "curva 4", ora=T0 + 2 * 86400 + 60)      # stessa uscita: conta una volta, aggiunge la curva
        self.assertEqual(len(self.M._leggi()["problemi"]), 3)
        self.assertTrue(self.M.ricordo(self.info, [], T0 + 9 * 86400).startswith("Le ultime volte a Imola avevi sottosterzo in ingresso alla curva 4"))

    def test_preferenze(self):
        self.assertEqual(self.M.preferenza("Preferisco il setup con meno ala dietro", ora=T0)["come"], "preferisce")
        self.assertIsNone(self.M.preferenza("non mi piace", ora=T0))
        self.M.preferenza("ho già provato ad alzare la pressione davanti", ora=T0 + 1)
        r = self.M.per_radio(self.info, [], "meno", ora=T0 + 3600)
        riga = " ".join(r)
        self.assertIn("preferisce il setup con meno ala dietro", riga)
        self.assertIn("ha gia provato ad alzare la pressione davanti", riga)
        self.assertIn("parli meno", riga)

    def test_fatti_per_la_radio(self):
        self.M.problema(self.info, ["sotto_ingresso", "trazione"], "curva 2", ora=T0)
        passi = [{"quando": "01/01 10:00", "ritorno": False, "esito": None, "modifiche": [{"id": "barra_ant", "passi": 1, "voce": "Sospensioni > Barra anteriore", "nuovo": "6"}]}]
        r = "\n".join(self.M.per_radio(self.info, passi, "normale", ora=T0 + 86400))
        self.assertIn("sottosterzo in ingresso (1 volta, curva 2", r)
        self.assertIn("poca trazione in uscita", r)
        self.assertIn("aggiunto uno scatto a «Barra anteriore»", r)
        self.assertEqual(self.M.per_radio({"gioco": "ACC", "auto": "z", "pista": "z"}, [], "normale", ora=T0), [])

    def test_si_dice_ai_box_una_volta(self):
        s = squadra.Squadra(self.dir)
        s.ricordo = lambda info, passi: "L'altra volta a Imola avevi sottosterzo."
        c = {"info": dict(self.info), "passi": []}
        self.assertEqual(s._frase_ricordo(c), [("L'altra volta a Imola avevi sottosterzo.", None)])
        self.assertEqual(len(s._frase_ricordo(c)), 1)      # annuncio rifatto subito: la stessa frase
        s._ricordo_ts["Le Mans Ultimate|296|imola"] -= 2000
        self.assertEqual(s._frase_ricordo(c), [])      # gia' detta da poco


class TestDialogo(Base):
    def test_il_seguito_si_capisce(self):
        turni = [{"ts": 1000, "pilota": "come sono le gomme", "ingegnere": "Gomme in temperatura, davanti 82 e dietro 80, pressioni giuste."}]
        recente, _ = radio_ai.contesto({"collegato": True, "velocita": 0}, [], [], turni, [], ora=1060)
        self.assertIn("APPENA DETTO", recente)
        self.assertIn("pressioni giuste.", recente)      # la risposta intera, per rispondere a «perche?»
        vecchio, _ = radio_ai.contesto({"collegato": True, "velocita": 0}, [], [], turni, [], ora=1500)
        self.assertNotIn("APPENA DETTO", vecchio)

    def test_lunghezza_secondo_il_momento(self):
        self.assertIn("IN PISTA", radio_ai.SISTEMA)
        self.assertEqual(radio_ai.Lettore(True).max_frasi, 2)
        self.assertEqual(radio_ai.Lettore(False).max_frasi, 4)
        for tema in ("perché?", "e se invece", "COME FUNZIONA SIMAPEX", "MEMORIA SU QUESTA PISTA"):
            self.assertIn(tema, radio_ai.SISTEMA)

    def test_ingegnere_online_riceve_storia_momento_e_memoria(self):
        visto = {}

        def finto(chiave, testo, **k):
            visto.update(testo=testo, **k)
            return "Perché hai poca benzina.", {}
        with mock.patch("simapex.claude_api.chiedi", finto):
            r = ingegnere.rispondi("k", "perche?", {"collegato": True, "carburante": 8.0}, storia=[{"q": "quanta benzina ho", "r": "Hai otto litri."}],
                                   momento="pista", memoria=["MEMORIA SU QUESTA PISTA E AUTO: sottosterzo."])
        self.assertEqual(r, "Perché hai poca benzina.")
        self.assertIn("Pilota: quanta benzina ho | Tu: Hai otto litri.", visto["testo"])
        self.assertIn("MEMORIA SU QUESTA PISTA", visto["testo"])
        self.assertIn("UNA frase cortissima", visto["testo"])
        self.assertEqual(visto["max_token"], 90)
        with mock.patch("simapex.claude_api.chiedi", finto):
            ingegnere.rispondi("k", "perche?", {}, momento="box")
        self.assertEqual(visto["max_token"], 220)
        self.assertIn("spiegare", visto["testo"])

    def test_contesto_radio_porta_la_memoria(self):
        m = memoria_ing.MemoriaIng(os.path.join(self.dir, "memoria_ing.json"))
        info = {"gioco": "Le Mans Ultimate", "auto": "296", "pista": "imola", "nome_pista": "Imola"}
        m.problema(info, ["sotto_ingresso"], "curva 2", ora=time.time() - 86400)
        tutor.Tutor(os.path.join(self.dir, "tutor.json")).salva_imparato({"modi": [{"n": "quanto carburante mi rimane", "i": "benzina", "q": "quanta benzina ho"}]})
        st = dict(info, collegato=True, velocita=0, in_box=True, giri_completati=3)
        with mock.patch.object(server, "cartella_dati", lambda: self.dir), mock.patch.object(server._lettore, "stato", lambda: st), \
                mock.patch.object(server, "box_squadra", lambda: mock.Mock(per_radio=lambda d: [], passi_di=lambda d: [])):
            testo, _, _, _ = server._contesto_radio()
        self.assertIn("MEMORIA SU QUESTA PISTA E AUTO", testo)
        self.assertIn("MODI DI DIRE IMPARATI", testo)
        self.assertIn("quanto carburante mi rimane", testo)


if __name__ == "__main__":
    unittest.main()
