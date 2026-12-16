# -*- coding: utf-8 -*-
"""q28: ingegnere tutor: livello, giudizi, non capito, regolazioni da dentro l'auto (Le Mans Ultimate)."""
import json
import os
import tempfile
import unittest
from unittest import mock

from simapex import lmu, radio_ai, regolazioni_lmu as rl, server, squadra, tutor

REG = {"tc": {"v": 3, "max": 8}, "abs": {"v": 4, "max": 12}, "mappa": {"v": 2, "max": 5}, "barra_ant": {"v": 5, "max": 9},
       "barra_post": {"v": 4, "max": 9}, "migrazione": {"v": 3, "max": 10}, "ripartizione": {"v": 56.4, "max": None}}


def stato(reg=REG, **k):
    d = {"collegato": True, "gioco": "Le Mans Ultimate", "regolazioni": reg}
    d.update(k)
    return d


class TestTutor(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.T = tutor.Tutor(os.path.join(t.name, "tutor.json"))

    def test_livello_di_serie_e_ricordato(self):
        self.assertEqual(self.T.livello(), "normale")
        for l in ("meno", "piu", "normale"):
            self.assertTrue(self.T.imposta_livello(l))
            self.assertEqual(tutor.Tutor(self.T.percorso).livello(), l)
        self.assertFalse(self.T.imposta_livello("urlando"))
        self.assertEqual(self.T.livello(), "normale")
        self.assertTrue(self.T.imposta_livello("minima"))
        self.assertEqual(self.T.livello(), "meno")

    def test_giudizi_con_il_momento(self):
        v = self.T.giudica("Gomme a 62 gradi: sono fredde.", "inutile", "g_freddo", {"dove": "pista", "giro": 3, "sessione": "gara", "situazione": "g_freddo"})
        self.assertEqual(v["giudizio"], "inutile")
        self.assertEqual(v["momento"]["dove"], "pista")
        self.assertEqual(v["momento"]["giro"], 3)
        self.assertEqual(v["momento"]["sessione"], "gara")
        self.assertIsNone(self.T.giudica("", "utile"))
        self.assertIsNone(self.T.giudica("Ciao", "boh"))
        self.assertEqual(self.T.stato()["giudizi"], 1)

    def test_troppo_lunga_si_ricorda(self):
        self.T.giudica("Benzina per 3 giri: prepara la sosta.", "troppo lunga", "carb1")
        self.T.giudica("Una frase libera molto lunga.", "troppo_lunga")
        c = self.T.corte()
        self.assertIn("carb1", c)
        self.assertIn(tutor.normalizza("Una frase libera molto lunga."), c)

    def test_non_capita_registrata_e_riepilogo_senza_frasi(self):
        self.T.non_capita("la verdura ha il rosso", {"dove": "box"}, "voce")
        self.T.giudica("Frase segreta", "utile", "x")
        r = json.dumps(self.T.riepilogo())
        self.assertNotIn("segreta", r)
        self.assertEqual(self.T.riepilogo()["non_capite"], 1)

    def test_file_rovinato_non_rompe(self):
        with open(self.T.percorso, "w") as f:
            f.write("{non json")
        self.assertEqual(self.T.livello(), "normale")
        self.assertTrue(self.T.imposta_livello("piu"))

    def test_limite_dei_giudizi(self):
        for i in range(tutor.MAX_GIUDIZI + 20):
            self.T.giudica("frase %d" % i, "utile")
        self.assertEqual(self.T.stato()["giudizi"], tutor.MAX_GIUDIZI)

    def test_frasi_non_capito_naturali_e_diverse(self):
        for f in tutor.NON_CAPITO:
            self.assertNotIn("comando", f.lower())
            self.assertIn("parole", f.lower() + " parole" if "altro modo" in f else f.lower())
        prima = tutor.NON_CAPITO[0]
        self.assertNotEqual(tutor.frase_non_capito(prima), prima)


class TestLettoreNonCapito(unittest.TestCase):
    def test_parole_sentite_ma_non_capite_chiede_altre_parole(self):
        L = radio_ai.Lettore(True)
        ev = L.aggiungi("CAPITO: la verdura ha il rosso\nTIPO: non_capito\nRADIO: Non ti ho sentito bene, ripeti.\n", chiuso=True)
        frasi = [v for k, v in ev if k == "frase"]
        self.assertEqual(len(frasi), 1)
        self.assertIn(frasi[0], tutor.NON_CAPITO)
        self.assertNotIn("sentito", frasi[0])

    def test_audio_vuoto_resta_non_ti_ho_sentito(self):
        L = radio_ai.Lettore(True)
        ev = L.aggiungi("CAPITO: \nTIPO: non_capito\nRADIO: Non ti ho sentito bene, ripeti.\n", chiuso=True)
        self.assertEqual([v for k, v in ev if k == "frase"], [radio_ai.NON_SENTITO])

    def test_risposta_normale_non_cambia(self):
        L = radio_ai.Lettore(True)
        ev = L.aggiungi("CAPITO: quanta benzina ho\nTIPO: risposta\nRADIO: Benzina per undici giri.\n", chiuso=True)
        self.assertEqual([v for k, v in ev if k == "frase"], ["Benzina per undici giri."])

    def test_il_testo_dice_come_comportarsi(self):
        self.assertIn("altre parole", radio_ai.SISTEMA)
        self.assertIn("comando non riconosciuto", radio_ai.SISTEMA)     # solo come cosa da NON dire


class TestRegolazioni(unittest.TestCase):
    CASI = [("l'auto sottosterza, che faccio", "sotto", None), ("sottosterzo in ingresso", "sotto", "ingresso"), ("non gira in uscita", "sotto", "uscita"),
            ("la macchina scappa dietro", "sovra", None), ("mi scappa il dietro in uscita", "sovra", "uscita"), ("scappa il dietro in frenata", "frenata", None),
            ("pattina in uscita", "trazione", "uscita"), ("bloccano le gomme davanti", "blocco", None), ("cosa posso cambiare", "generico", None),
            ("cosa posso regolare", "generico", None)]

    def test_riconosce_le_frasi_di_otto(self):
        for f, p, fa in self.CASI:
            self.assertEqual(rl.riconosci(f), (p, fa), f)

    def test_non_scambia_altre_domande(self):
        for f in ("quanta benzina ho", "cambia il setup", "cosa cambia nel setup", "come sono le gomme", "pressioni da cambiare"):
            self.assertIsNone(rl.riconosci(f), f)

    def test_fase_come_risposta_breve(self):
        self.assertEqual(rl.fase_da("in uscita"), "uscita")
        self.assertEqual(rl.fase_da("a centro curva"), "centro")
        self.assertIsNone(rl.fase_da("non so cosa dire adesso davvero oggi ma forse uscita"))

    def test_generico_elenca_solo_quello_che_ce_davvero(self):
        r = rl.consiglia("cosa posso cambiare", stato())
        self.assertIn("ripartizione freni", r["testo"])
        self.assertIn("controllo di trazione, ora 3 su 8", r["testo"])
        self.assertIn("ABS", r["testo"])
        self.assertIn("barre antirollio", r["testo"])
        r = rl.consiglia("cosa posso cambiare", stato({"ripartizione": {"v": 55, "max": None}, "tc": {"v": 2, "max": 6}}))
        self.assertNotIn("ABS", r["testo"])                     # l'hypercar non ha ABS: il gioco dice massimo 0
        self.assertNotIn("barre", r["testo"])
        self.assertNotIn("mappa", r["testo"])

    def test_uscita_con_gas_tc_e_tasto_vero(self):
        r = rl.consiglia("pattina in uscita", stato())
        self.assertIn("tasto R2", r["testo"])                 # tabella approvata: R2 = TC +
        self.assertIn("ora 3 su 8", r["testo"])
        self.assertIn("Ai box:", r["testo"])
        self.assertEqual(r["sensazioni"], ["trazione"])
        self.assertEqual(r["azioni"][0], "tc")

    def test_blocco_davanti_ripartizione_indietro_e_abs_dal_menu(self):
        r = rl.consiglia("bloccano le gomme davanti", stato())
        self.assertIn("indietro di un tocco: tasto L3", r["testo"])
        self.assertIn("ABS un livello in più: menu MFD con la croce, ora 4 su 12", r["testo"])
        self.assertEqual(r["sensazioni"], ["blocco_ant"])

    def test_senza_abs_non_lo_propone(self):
        reg = dict(REG)
        del reg["abs"]
        r = rl.consiglia("bloccano le gomme davanti", stato(reg))
        self.assertNotIn("ABS", r["testo"])
        self.assertIn("tasto L3", r["testo"])

    def test_sottosterzo_senza_fase_chiede_dove(self):
        r = rl.consiglia("l'auto sottosterza", stato())
        self.assertTrue(r["chiede_fase"])
        self.assertIn("In ingresso, a centro curva o in uscita?", r["testo"])
        self.assertEqual(r["sensazioni"], [])
        r2 = rl.consiglia("", stato(), "sotto", "ingresso")
        self.assertFalse(r2["chiede_fase"])
        self.assertEqual(r2["sensazioni"], ["sotto_ingresso"])
        self.assertIn("tasto L3", r2["testo"])

    def test_voci_dei_box_sono_quelle_vere_del_setup(self):
        voci = {v[1] for v in squadra.MENU[squadra.LMU].values()}
        for p, fa in (("sotto", "centro"), ("sovra", "uscita"), ("trazione", None), ("blocco", None), ("frenata", None)):
            r = rl.consiglia("", stato(), p, fa)
            ai_box = r["testo"].split("Ai box: ")[1].split(":")[0].replace(", ", " > ")
            self.assertTrue(any(v.startswith(ai_box) for v in voci), (p, ai_box))

    def test_non_si_cambia_oltre_il_limite(self):
        reg = dict(REG, tc={"v": 8, "max": 8})
        r = rl.consiglia("pattina in uscita", stato(reg))
        self.assertNotIn("R2", r["testo"])
        reg = dict(REG, barra_ant={"v": 1, "max": 9})
        self.assertNotIn("anteriore un livello più morbida: menu", rl.consiglia("", stato(reg), "sotto", "centro")["testo"])

    def test_solo_le_mans_ultimate_e_collegato(self):
        self.assertIsNone(rl.consiglia("cosa posso cambiare", {"collegato": True, "gioco": "ACC", "regolazioni": REG}))
        self.assertIsNone(rl.consiglia("cosa posso cambiare", {"collegato": False, "gioco": "Le Mans Ultimate"}))

    def test_auto_senza_niente_lo_dice_senza_inventare(self):
        r = rl.consiglia("cosa posso cambiare", stato({}))
        self.assertIn("non leggo regolazioni", r["testo"])
        r = rl.consiglia("", stato({}), "sotto", "centro")
        self.assertIn("non c'è una regolazione adatta", r["testo"])

    def test_regolazioni_dal_gioco_solo_con_massimo(self):
        r = lmu.regolazioni_auto({"tc": (3, 8), "abs": (0, 0), "tc_cut": (1, 1), "mappa": (1, 255)}, 56.4)
        self.assertEqual(r["tc"], {"v": 3, "max": 8})
        self.assertNotIn("abs", r)                       # massimo 0: l'auto non ce l'ha
        self.assertNotIn("mappa", r)                     # massimo assurdo: dato non valido
        self.assertEqual(r["ripartizione"]["v"], 56.4)
        self.assertEqual(lmu.regolazioni_auto(None, None), {})


class TestServer(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        for p in (mock.patch.object(server, "cartella_dati", lambda: t.name),):
            p.start()
            self.addCleanup(p.stop)

    def test_setup_guida_risponde_e_annota_la_sensazione(self):
        sq = mock.Mock()
        with mock.patch.object(server._lettore, "stato", lambda: stato()), mock.patch.object(server, "box_squadra", lambda: sq):
            r = server.tutor_setup_guida({"problema": "trazione", "fase": None})
        self.assertTrue(r["ok"])
        self.assertIn("tasto R2", r["testo"])
        sq.sensazione.assert_called_once()
        self.assertEqual(sq.sensazione.call_args[0][1], ["trazione"])

    def test_setup_guida_altro_gioco_non_risponde(self):
        with mock.patch.object(server._lettore, "stato", lambda: {"collegato": True, "gioco": "ACC"}):
            self.assertEqual(server.tutor_setup_guida({"problema": "sotto"}), {"ok": False})
            self.assertEqual(server.tutor_setup_guida({"problema": "inventato"}), {"ok": False})

    def test_fase_strana_ignorata(self):
        with mock.patch.object(server._lettore, "stato", lambda: stato()), mock.patch.object(server, "box_squadra", lambda: mock.Mock()):
            r = server.tutor_setup_guida({"problema": "sotto", "fase": "../x"})
        self.assertTrue(r["ok"] and r["chiede_fase"])

    def test_momento_dal_gioco(self):
        with mock.patch.object(server._lettore, "stato", lambda: {"collegato": True, "velocita": 150, "giri_completati": 4, "sessione": 2, "gioco": "Le Mans Ultimate", "nome_pista": "Monza"}):
            m = server.tutor_momento({"situazione": "g_caldo"})
        self.assertEqual((m["dove"], m["giro"], m["sessione"], m["pista"]), ("pista", 4, "gara", "Monza"))

    def test_il_livello_arriva_all_ingegnere(self):
        server.tutor_dati().imposta_livello("meno")
        with mock.patch.object(server._lettore, "stato", lambda: {"collegato": False, "gioco": "Le Mans Ultimate"}):
            testo, _, _, _ = server._contesto_radio()
        self.assertIn("PARLA MENO", testo)


if __name__ == "__main__":
    unittest.main()
