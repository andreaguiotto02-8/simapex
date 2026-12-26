# -*- coding: utf-8 -*-
"""g01b (Simapex 1.2.0): gli appunti si capiscono da soli, senza parola chiave. Frasi INVENTATE; gioco, Google e riconoscimento di Windows sono finti."""
import os
import tempfile
import time
import unittest
from unittest import mock

from simapex import appunti as A, server
from tests.test_g01_appunti import Base2
from tests.test_r02_radio_veloce import google_finto


class TestClassifica(unittest.TestCase):
    def classe(self, frase, codice=None, solo=False):
        return A.classifica(frase, codice, solo)[0]

    def test_consigli_senza_prefisso_sono_appunti(self):
        for frase in ("frenare più tardi alla curva tre", "più gas in uscita dal tornante", "stacco troppo presto alla chicane",
                      "entrare più largo nella variante", "devo aprire il gas prima all'uscita", "evita il cordolo alto in uscita"):
            self.assertEqual(self.classe(frase), "appunto", frase)
            self.assertEqual(A.da_salvare(frase), (A._maiuscola(A._pulisci(frase)), False), frase)

    def test_domande_restano_domande(self):
        for frase in ("quanta benzina ho", "come sono le gomme", "dove perdo più tempo in questo giro", "a che punto è la sosta?", "quale curva è la più lenta",
                      "perché devo frenare prima", "puoi dirmi quanti giri mancano"):
            self.assertEqual(self.classe(frase), "domanda", frase)
            self.assertIsNone(A.da_salvare(frase), frase)
        self.assertEqual(self.classe("quanta benzina", "benzina"), "domanda")

    def test_comandi_non_si_salvano(self):
        for frase in ("parla meno", "stop", "giro guidato", "avvisami quando finiscono le gomme", "fammi un riassunto", "alza il tc di un punto",
                      "niente più consigli", "inizio passo gara"):
            self.assertEqual(self.classe(frase), "comando", frase)
            self.assertIsNone(A.da_salvare(frase), frase)

    def test_problemi_dell_auto_vanno_all_ingegnere(self):
        for frase in ("sottosterzo in uscita dalla curva due", "il posteriore pattina in accelerazione", "l'auto sembra instabile in frenata"):
            self.assertEqual(self.classe(frase), "problema", frase)
            self.assertIsNone(A.da_salvare(frase), frase)
        self.assertEqual(self.classe("sottosterzo in ingresso", "sotto_ingresso"), "problema")

    def test_frasi_ambigue_sono_da_confermare(self):
        for frase in ("il ponte è ingannevole con il sole basso", "questa curva è cieca", "ho perso il ritmo nel secondo settore"):
            self.assertEqual(self.classe(frase), "dubbio", frase)
            self.assertEqual(A.da_salvare(frase)[1], True, frase)
        self.assertEqual(A.da_salvare("boh forse qualcosa", "dubbio"), ("Boh forse qualcosa", True))
        self.assertEqual(A.da_salvare("tenere il ritmo", "appunto"), ("Tenere il ritmo", False))

    def test_rumore_e_convenevoli_non_si_salvano(self):
        for frase in ("", "ok", "sì", "grazie", "va bene", "ricevuto", "due parole"):
            self.assertIsNone(A.da_salvare(frase), frase)
        self.assertIsNone(A.da_salvare("sì", "dubbio"))

    def test_prefisso_batte_tutto(self):
        self.assertEqual(A.da_salvare("ricordami la benzina per la sosta", "benzina"), ("La benzina per la sosta", False))

    def test_col_silenzioso_tutto_cio_che_non_e_un_comando(self):
        self.assertEqual(A.da_salvare("quanta benzina ho", "benzina", solo=True), ("Quanta benzina ho", True))
        self.assertEqual(A.da_salvare("sottosterzo in uscita", "sotto_uscita", solo=True), ("Sottosterzo in uscita", True))
        self.assertEqual(A.da_salvare("curva cieca", solo=True), ("Curva cieca", True))          # due parole bastano
        self.assertIsNone(A.da_salvare("curva cieca"))                                         # a voce ne servono tre
        self.assertIsNone(A.da_salvare("parla meno", solo=True))
        self.assertIsNone(A.da_salvare("ok", solo=True))
        self.assertEqual(A.da_salvare("frenare più tardi alla curva tre", solo=True)[1], False)


class TestVoce(unittest.TestCase):
    def test_campo_confermare(self):
        self.assertFalse(A.costruisci("Una nota", {"collegato": True}, [])["confermare"])
        self.assertTrue(A.costruisci("Una nota", {"collegato": True}, [], confermare=True)["confermare"])

    def test_tieni_o_scarta(self):
        with tempfile.TemporaryDirectory() as d:
            a = A.Appunti(os.path.join(d, "appunti.json"))
            v1 = a.aggiungi(A.costruisci("Prima nota", {"collegato": True}, [], ora=5000, confermare=True))
            v2 = a.aggiungi(A.costruisci("Seconda nota", {"collegato": True}, [], ora=5100, confermare=True))
            self.assertTrue(a.decidi(v1["id"], True))
            self.assertTrue(a.decidi(v2["id"], False))
            self.assertFalse(a.decidi(999, True))
            (x,) = a.elenco()
            self.assertEqual((x["testo"], x["confermare"]), ("Prima nota", False))


class TestPercorso(Base2):
    def test_consiglio_senza_prefisso_si_segna_da_solo(self):
        self.srv = google_finto(0.05, "libera|frenare più tardi alla curva tre")
        ev, esito = self.corri2()
        self.assertTrue(esito["fatto"])
        self.assertEqual([e["frase"] for e in ev if "frase" in e], ["Segnato, curva 3."])
        (v,) = self.salvati()
        self.assertEqual((v["testo"], v["confermare"], v["giro"]), ("Frenare più tardi alla curva tre", False, 4))

    def test_dubbio_si_salva_e_si_risponde_come_prima(self):
        self.srv = google_finto(0.05, "libera|il ponte è ingannevole con il sole basso")
        ev, esito = self.corri2()
        self.assertFalse(esito.get("fatto"))                       # va alla strada lunga: l'ingegnere risponde come oggi
        self.assertEqual([e for e in ev if "frase" in e or "bip" in e or "appunto" in e], [])      # nessuna interruzione, nessuna domanda
        (v,) = self.salvati()
        self.assertEqual((v["testo"], v["confermare"]), ("Il ponte è ingannevole con il sole basso", True))

    def test_dubbio_detto_da_gemini(self):
        self.srv = google_finto(0.05, "dubbio|boh magari con più rispetto")
        ev, esito = self.corri2()
        self.assertFalse(esito.get("fatto"))
        (v,) = self.salvati()
        self.assertTrue(v["confermare"])

    def test_dubbio_livello_muto_un_bip(self):
        server._regia.imposta_livello("muto")
        self.srv = google_finto(0.05, "libera|il ponte è ingannevole con il sole basso")
        with mock.patch.object(server._radio, "subito") as sub:
            ev, esito = self.corri2()
        self.assertEqual(sub.call_count, 1)
        self.assertEqual(len(self.salvati()), 1)

    def test_domanda_chiara_resta_domanda(self):
        self.srv = google_finto(0.05, "libera|dove perdo più tempo in questo giro")
        ev, esito = self.corri2()
        self.assertFalse(esito.get("fatto"))
        self.assertEqual(self.salvati(), [])

    def test_comando_e_problema_non_si_salvano(self):
        for t in ("libera|parla meno", "libera|sottosterzo in uscita dalla curva due", "sotto_uscita|sottosterzo in uscita"):
            self.srv = google_finto(0.05, t)
            self.corri2()
            self.srv.shutdown()
        self.assertEqual(self.salvati(), [])

    def test_silenzioso_tutto_diventa_appunto_da_confermare(self):
        self.silenzioso = True
        self.srv = google_finto(0.05, "libera|il ponte è ingannevole con il sole basso")
        ev, esito = self.corri2(solo=True)
        self.assertTrue(esito["fatto"])
        self.assertIn({"appunto": {"conferma": "bip", "scritta": "📝 giro intero"}}, ev)
        self.assertEqual([e for e in ev if "frase" in e or "capito" in e], [])
        (v,) = self.salvati()
        self.assertTrue(v["confermare"])
        self.srv.shutdown()
        self.srv = google_finto(0.05, "libera|stacca più tardi dopo il ponte")      # consiglio chiaro: nessun «da confermare»
        self.corri2(solo=True)
        self.assertEqual([x["confermare"] for x in self.salvati()], [True, False])
        self.srv.shutdown()
        self.srv = google_finto(0.05, "libera|parla meno")
        ev, esito = self.corri2(solo=True)
        self.assertIn({"appunto_no": True}, ev)
        self.assertEqual(len(self.salvati()), 2)

    def test_istruzioni_a_gemini_restano_corte(self):
        from simapex import radio_ai
        self.assertLess(len(radio_ai.istruzioni_codifica()), 600)
        self.assertIn("dubbio", radio_ai.istruzioni_codifica())
        self.assertEqual(radio_ai.leggi_codice("dubbio|forse una nota"), ("dubbio", "forse una nota"))


if __name__ == "__main__":
    unittest.main()
