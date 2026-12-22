# -*- coding: utf-8 -*-
"""t02: ingegnere di setup dopo la sessione. File .svm INVENTATI (nel gioco vero mai visti: vedi PROSSIMO-AGGIORNAMENTO)."""
import os
import tempfile
import unittest

from simapex import debriefing, ing_setup, squadra

SVM = ("[GENERAL]\r\nVehicleClassSetting=\"Ferrari 296 LMGT3\"\r\n[REARWING]\r\nRWSetting=4//P5\r\n"
       "[SUSPENSION]\r\nFrontAntiSwaySetting=3//Medium\r\nRearAntiSwaySetting=2//Soft\r\n[DRIVELINE]\r\nDiffPreloadSetting=5//50 Nm\r\n")
LMU = "Le Mans Ultimate"
AUTO, PISTA = "lmu_ferrari_296_lmgt3", "lmu_autodromo_enzo_e_dino_ferrari"
INFO = {"gioco": LMU, "auto": AUTO, "pista": PISTA, "nome_auto": "Ferrari 296 LMGT3", "nome_pista": "Autodromo Enzo e Dino Ferrari",
        "classe": "LMGT3", "sessione": 0}


def problema(k, inten=1.0):
    return {"id": k, "testo": squadra.TESTI[k], "intensita": inten}


class TestFrasi(unittest.TestCase):
    def test_frase_didattica_con_il_perche(self):
        f = ing_setup.frase(LMU, "bil", -1, -0.5, "%")
        self.assertTrue(f.startswith("Sposto la ripartizione dei freni indietro di 0,5%: "), f)
        self.assertIn("muso gira meglio in ingresso", f)
        self.assertTrue(f.endswith("."))
        self.assertIn("Aumento l'ala posteriore di 1", ing_setup.frase(LMU, "ala", 1, 1, ""))

    def test_ogni_regola_ha_il_suo_perche(self):
        for rimedi in squadra.RIMEDI.values():
            for k, v in rimedi:
                self.assertIn((k, 1 if v > 0 else -1), ing_setup.PERCHE, (k, v))

    def test_risultato(self):
        self.assertIn("tornata indietro", ing_setup.risultato("peggio"))
        self.assertIn("tenuta", ing_setup.risultato("meglio"))
        self.assertIn("da vedere", ing_setup.risultato(None))


class TestSvm(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.u = os.path.join(self.t.name, "UserData")
        self.cart = os.path.join(self.u, "player", "Settings", "Imola")
        os.makedirs(self.cart)
        self.src = self.scrivi("Mio Imola 296", SVM)

    def scrivi(self, nome, testo):
        p = os.path.join(self.cart, nome + ".svm")
        with open(p, "wb") as f:
            f.write(testo.encode("utf-8"))
        return p

    def leggi(self, p):
        with open(p, "rb") as f:
            return f.read().decode("utf-8")

    def test_file_nuovo_copia_con_le_sole_modifiche(self):
        r = [{"id": "ala", "chiave": ("REARWING", "RWSetting"), "passi": 1},
             {"id": "barra_post", "chiave": ("SUSPENSION", "RearAntiSwaySetting"), "passi": -1}]
        nome = ing_setup.nome_nuovo(self.cart, "Imola", 1_766_300_000)
        self.assertRegex(nome, r"^Simapex Imola \d\d-\d\d v2$")
        scritte, dove = ing_setup.scrivi_svm(self.u, "Mio Imola 296", nome, r)
        self.assertEqual(os.path.dirname(dove), self.cart)
        self.assertEqual((scritte["ala"]["prima"], scritte["ala"]["dopo"], scritte["ala"]["etichetta"]), (4, 5, "P6"))
        self.assertEqual(scritte["barra_post"]["dopo"], 1)
        nuovo = self.leggi(dove)
        self.assertIn("RWSetting=5//P6\r\n", nuovo)
        self.assertIn("RearAntiSwaySetting=1//Simapex: era 2 Soft\r\n", nuovo)
        # tutto il resto è identico, fine riga compresi
        self.assertEqual(nuovo.replace("RWSetting=5//P6", "RWSetting=4//P5").replace("RearAntiSwaySetting=1//Simapex: era 2 Soft", "RearAntiSwaySetting=2//Soft"), SVM)
        self.assertEqual(self.leggi(self.src), SVM)             # l'originale non è toccato
        v = squadra.leggi_svm(nuovo)                            # e il file nuovo si legge con lo stesso lettore di prima
        self.assertEqual(v[("REARWING", "RWSetting")], "P6")

    def test_mai_sovrascrivere(self):
        r = [{"id": "ala", "chiave": ("REARWING", "RWSetting"), "passi": 1}]
        self.scrivi("Simapex Imola 21-12 v2", "[X]\r\nA=1\r\n")
        s, dove = ing_setup.scrivi_svm(self.u, "Mio Imola 296", "Simapex Imola 21-12 v2", r)
        self.assertIsNone(s)
        self.assertEqual(self.leggi(os.path.join(self.cart, "Simapex Imola 21-12 v2.svm")), "[X]\r\nA=1\r\n")
        # e il nome nuovo sceglie la prima versione libera
        self.assertTrue(ing_setup.nome_nuovo(self.cart, "Imola", __import__("time").mktime((2026, 12, 21, 12, 0, 0, 0, 0, -1))).endswith("21-12 v3"))

    def non_sicuro(self, testo, chiave, passi=1):
        self.scrivi("Strano", testo)
        prima = sorted(os.listdir(self.cart))
        s, motivo = ing_setup.scrivi_svm(self.u, "Strano", "Simapex Imola 21-12 v2", [{"id": "ala", "chiave": chiave, "passi": passi}])
        self.assertIsNone(s, motivo)
        self.assertEqual(sorted(os.listdir(self.cart)), prima)      # niente file nuovo

    def test_valori_non_sicuri_niente_file(self):
        k = ("REARWING", "RWSetting")
        self.non_sicuro("[REARWING]\nRWSetting=4.5//P5\n", k)               # non intero
        self.non_sicuro("[REARWING]\nRWSetting=4//P9\n", k)                 # il commento non torna con il numero
        self.non_sicuro("[REARWING]\nRWSetting=4//P5\nRWSetting=3//P4\n", k)   # compare due volte
        self.non_sicuro("[REARWING]\nRWSetting=0//P1\n", k, -1)             # andrebbe sotto zero
        self.non_sicuro("[ALTRO]\nRWSetting=4//P5\n", k)                    # sezione diversa
        self.non_sicuro("[REARWING]\nAltra=4//P5\n", k)                     # voce assente

    def test_una_riga_non_sicura_blocca_tutto(self):
        self.scrivi("Mezzo", "[REARWING]\nRWSetting=4//P5\n[SUSPENSION]\nRearAntiSwaySetting=2.5//Soft\n")
        s, _ = ing_setup.scrivi_svm(self.u, "Mezzo", "Simapex Imola 21-12 v2",
                                    [{"id": "ala", "chiave": ("REARWING", "RWSetting"), "passi": 1},
                                     {"id": "barra_post", "chiave": ("SUSPENSION", "RearAntiSwaySetting"), "passi": -1}])
        self.assertIsNone(s)
        self.assertFalse(os.path.exists(os.path.join(self.cart, "Simapex Imola 21-12 v2.svm")))


class TestDopoSessione(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.u = os.path.join(self.t.name, "UserData")
        self.cart = os.path.join(self.u, "player", "Settings", "Imola")
        os.makedirs(self.cart)
        with open(os.path.join(self.cart, "Mio Imola 296.svm"), "wb") as f:
            f.write(SVM.encode("utf-8"))
        self.s = squadra.Squadra(os.path.join(self.t.name, "dati"))
        os.makedirs(os.path.join(self.t.name, "dati"))
        self.s.live = {"auto": AUTO, "cartella_utente": self.u, "tc": 4, "ripartizione_freno": 52.0}
        c = self.s._combo(INFO)
        c["caricato"] = "Mio Imola 296"
        c["diagnosi"] = {"quando": "21/12 10:00", "giri": 6, "punteggio": 1.0, "problemi": [problema("sovra_centro", 1.2)],
                         "bilancio_letto": True, "extra": {}}

    def file_nuovi(self):
        return sorted(x for x in os.listdir(self.cart) if x.startswith("Simapex "))

    def test_incrocia_pilota_e_dati_massimo_due_con_il_perche(self):
        b = self.s.dopo_sessione(INFO, [{"k": "sovra_centro", "testo": "sovrasterzo a centro curva", "n": 3, "curve": [4]},
                                        {"k": "trazione", "testo": "pattina in uscita", "n": 2, "curve": []}])
        self.assertTrue(1 <= len(b["modifiche"]) <= 2, b["modifiche"])
        self.assertTrue(all(m["frase"].endswith(".") and ": " in m["frase"] for m in b["modifiche"]))
        fonti = {m["id"]: m["fonte"] for m in b["modifiche"]}
        self.assertEqual(fonti.get("barra_post"), "tu e i dati")        # lo senti e i dati lo confermano
        self.assertEqual(fonti.get("tc"), "tu")

    def test_lmu_scrive_file_nuovo_e_non_tocca_l_originale(self):
        b = self.s.dopo_sessione(INFO, [{"k": "sovra_centro", "testo": "x", "n": 1, "curve": []}])
        self.assertTrue(b["file_scritto"], b)
        nuovi = self.file_nuovi()
        self.assertEqual(len(nuovi), 1)
        self.assertRegex(nuovi[0], r"^Simapex Imola \d\d-\d\d v2\.svm$")
        self.assertEqual(b["file"] + ".svm", nuovi[0])
        with open(os.path.join(self.cart, "Mio Imola 296.svm"), "rb") as f:
            self.assertEqual(f.read().decode("utf-8"), SVM)
        with open(os.path.join(self.cart, nuovi[0]), "rb") as f:
            nuovo = f.read().decode("utf-8")
        self.assertIn("RearAntiSwaySetting=1//", nuovo)             # barra dietro più morbida
        self.assertIn("Mio Imola 296", b["testo"])
        # richiamata (debriefing ricalcolato): niente secondo file
        self.s.dopo_sessione(INFO, [{"k": "sovra_centro", "testo": "x", "n": 1, "curve": []}])
        self.assertEqual(self.file_nuovi(), nuovi)

    def test_voci_a_mano_restano_a_mano(self):
        b = self.s.dopo_sessione(INFO, [{"k": "trazione", "testo": "x", "n": 1, "curve": []}])
        tc = [m for m in b["modifiche"] if m["id"] == "tc"]
        self.assertTrue(tc and tc[0]["a_mano"])
        self.assertEqual((tc[0]["prima"], tc[0]["nuovo"]), ("4", "5"))

    def test_file_non_sicuro_istruzioni_a_mano(self):
        with open(os.path.join(self.cart, "Mio Imola 296.svm"), "wb") as f:
            f.write(b"[SUSPENSION]\nRearAntiSwaySetting=2.5//Soft\n")
        b = self.s.dopo_sessione(INFO, [{"k": "sovra_centro", "testo": "x", "n": 1, "curve": []}])
        self.assertFalse(b["file_scritto"])
        self.assertEqual(self.file_nuovi(), [])
        self.assertIn("Cambia a mano", b["testo"])
        self.assertIn("niente file", b["testo"])

    def test_nessun_problema_nessuna_modifica(self):
        c = self.s._combo(INFO)
        c["diagnosi"]["problemi"] = []
        b = self.s.dopo_sessione(INFO, [])
        self.assertEqual(b["modifiche"], [])
        self.assertIn("Nessuna modifica", b["testo"])
        self.assertEqual(self.file_nuovi(), [])

    def test_parco_chiuso_non_tocca_niente(self):
        b = self.s.dopo_sessione(dict(INFO, sessione=2), [{"k": "sovra_centro", "testo": "x", "n": 1, "curve": []}])
        self.assertEqual(b["modifiche"], [])
        self.assertEqual(self.file_nuovi(), [])

    def test_f1_solo_istruzioni(self):
        info = dict(INFO, gioco="F1 25", auto="f1_x", pista="f1_monza", sessione=0)
        c = self.s._combo(info)
        c["diagnosi"] = {"quando": "x", "giri": 5, "punteggio": 1, "problemi": [problema("sovra_uscita")], "bilancio_letto": True, "extra": {}}
        b = self.s.dopo_sessione(info, [])
        self.assertTrue(b["modifiche"] and not b["file_scritto"])
        self.assertIn("Cambia a mano", b["testo"])

    def test_storico_tenuta_o_tornata_indietro(self):
        c = self.s._combo(INFO)
        mod = [{"id": "ala", "passi": 1, "voce": "Aerodinamica > Ala posteriore", "nuovo": "P6", "perche": "più carico dietro."}]
        c["passi"] = [{"quando": "20/12 10:00", "tipo": "correzione", "nome": "A", "modifiche": mod, "esito": "meglio"},
                      {"quando": "20/12 11:00", "tipo": "correzione", "nome": "B", "modifiche": mod, "esito": "peggio"},
                      {"quando": "21/12 09:00", "tipo": "correzione", "nome": "C", "modifiche": mod, "esito": None}]
        h = self.s.storico_modifiche(INFO)
        self.assertEqual([x["nome"] for x in h], ["C", "B", "A"])
        self.assertIn("da vedere", h[0]["risultato"])
        self.assertIn("tornata indietro", h[1]["risultato"])
        self.assertIn("tenuta", h[2]["risultato"])
        self.assertEqual(h[0]["modifiche"][0]["perche"], "più carico dietro.")
        self.assertEqual(self.s.vista()["storia"][1]["risultato"], h[1]["risultato"])

    def test_debriefing_a_voce_dice_le_modifiche(self):
        d = {"bene": {"testo": "Bene."}, "errore": {"testo": "Errore."}, "obiettivo": {"testo": "Obiettivo."},
             "setup": {"modifiche": [{"frase": "Aumento l'ala posteriore di 1: più carico dietro."}]}}
        self.assertIn("Setup: Aumento l'ala posteriore di 1", debriefing.voce(d))


if __name__ == "__main__":
    unittest.main()
