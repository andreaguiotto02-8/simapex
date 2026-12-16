# -*- coding: utf-8 -*-
"""q26: setup di partenza in Le Mans Ultimate prima del primo giro. File .svm INVENTATI per la prova."""
import os
import tempfile
import unittest

from simapex import setup_prima_box as sp, squadra

SVM = "[GENERAL]\nVehicleClassSetting=\"Ferrari 296 LMGT3\"\n[REARWING]\nRWSetting=4//P5\n[SUSPENSION]\nFrontAntiSwaySetting=3//Medium\nRearAntiSwaySetting=2//Soft\n"
LIVE = {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "lmu_ferrari_296_lmgt3", "nome_auto": "Ferrari 296 LMGT3",
        "pista": "lmu_autodromo_enzo_e_dino_ferrari", "nome_pista": "Autodromo Enzo e Dino Ferrari", "classe": "LMGT3",
        "velocita": 0.0, "in_box": True, "giri_completati": 0, "sessione": 0, "stato_codice": 2}


class TestPrimaBox(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.u = os.path.join(self.t.name, "UserData")
        os.makedirs(os.path.join(self.u, "player", "Settings", "Imola"))
        os.makedirs(os.path.join(self.u, "player", "Settings", "Spa"))

    def tearDown(self):
        self.t.cleanup()

    def file(self, cart, nome, testo=SVM):
        p = os.path.join(self.u, "player", "Settings", cart, nome + ".svm")
        with open(p, "w", encoding="utf-8") as f:
            f.write(testo)
        return p

    def test_tipi_di_circuito(self):
        self.assertEqual(sp.tipo_circuito("lmu_circuit_de_spa_francorchamps"), "veloce")
        self.assertEqual(sp.tipo_circuito("lmu_autodromo_enzo_e_dino_ferrari"), "tecnico")
        self.assertEqual(sp.tipo_circuito("lmu_sebring_international_raceway"), "sconnesso")
        self.assertEqual(sp.tipo_circuito("lmu_paesino"), "misto")

    def test_trova_il_file_giusto_e_non_quelli_di_altre_piste(self):
        self.file("Imola", "Mio Imola 296")
        self.file("Imola", "Altra auto", SVM.replace("Ferrari 296", "Porsche 911"))
        self.file("Spa", "Mio Spa 296")
        el = sp.elenco(self.u, LIVE["auto"], LIVE["pista"], LIVE["nome_auto"], LIVE["nome_pista"])
        self.assertEqual([x["nome"] for x in el], ["Mio Imola 296"])
        self.assertEqual(sp.da_caricare(el)[0], "Mio Imola 296")

    def test_senza_file_non_inventa_il_nome(self):
        nome, spiega = sp.da_caricare([])
        self.assertIsNone(nome)
        self.assertIn("setup di base del gioco", spiega)

    def test_prima_quello_che_funzionava(self):
        el = [{"nome": "B", "suo": True, "modificato": 2}, {"nome": "A", "suo": True, "modificato": 1}]
        self.assertEqual(sp.da_caricare(el, None, ["A"])[0], "A")

    def test_modifiche_poche_e_solo_voci_presenti_nel_file(self):
        v = squadra.leggi_svm(SVM)
        m = sp.modifiche("tecnico", squadra.MENU[squadra.LMU], v)
        ids = [x["id"] for x in m]
        self.assertTrue(3 <= len(ids) <= sp.MASSIMO, ids)
        self.assertIn("ala", ids)
        self.assertNotIn("diff", ids)
        m2 = sp.modifiche("sconnesso", squadra.MENU[squadra.LMU], v)       # alt_ant/alt_post non sono nel file finto
        self.assertNotIn("alt_ant", [x["id"] for x in m2])

    def test_benzina_solo_con_dati(self):
        self.assertIsNone(sp.benzina(None, giri=10))
        self.assertIsNone(sp.benzina(3.0))
        self.assertIn("33 litri", sp.benzina(3.0, giri=10))

    def test_squadra_prepara_prima_del_primo_giro_una_volta_sola(self):
        self.file("Imola", "Mio Imola 296")
        s = squadra.Squadra(self.t.name)
        d = dict(LIVE, cartella_utente=self.u)
        s.alimenta(d)
        f = s.d["combo"][s.d["ultima"]]["da_fare"]
        self.assertEqual(f["tipo"], "partenza")
        self.assertEqual(f["carica"], "Mio Imola 296")
        self.assertTrue(3 <= len(f["modifiche"]) <= 6)
        self.assertIn("tecnico", f["nota"])
        sch = s.scheda_box("Le Mans Ultimate")
        self.assertEqual(sch["carica"], "Mio Imola 296")
        self.assertTrue(sch["partenza"])
        voci = [r["parametro"] for r in sch["righe"]]
        self.assertEqual(len(voci), len(set(voci)))
        s.d["combo"][s.d["ultima"]]["da_fare"] = None       # Otto la scarta: non deve rifarsi da sola
        s.alimenta(d)
        self.assertIsNone(s.d["combo"][s.d["ultima"]]["da_fare"])

    def test_non_parte_mentre_si_guida(self):
        s = squadra.Squadra(self.t.name)
        s.alimenta(dict(LIVE, velocita=150.0, in_box=False, giri_completati=3, cartella_utente=self.u))
        self.assertEqual(s.d["combo"], {})

    def test_senza_file_dice_di_caricare_il_base(self):
        s = squadra.Squadra(self.t.name)
        s.alimenta(dict(LIVE, cartella_utente=self.u))
        f = s.d["combo"][s.d["ultima"]]["da_fare"]
        self.assertIn("base del gioco", f["carica"])
        s.annuncio = None
        s.prepara_ora(dict(LIVE, cartella_utente=self.u))
        self.assertTrue(any("setup di base" in r["t"] for r in s.annuncio["righe"]))

    def test_gara_in_calendario(self):
        g = sp.per_gara("LMGT3", "Sebring")
        self.assertEqual(g["tipo"], "sconnesso")
        self.assertTrue(g["voci"])


if __name__ == "__main__":
    unittest.main()


class TestGare(unittest.TestCase):
    def test_setup_per_ogni_gara_lmu(self):
        v = squadra.annota_gare([{"gioco": "Le Mans Ultimate", "titolo": "LMGT3 Campionato · Imola", "quando": "2026-12-20 20:00"},
                                 {"gioco": "ACC", "titolo": "x · Spa"}, {"gioco": "Le Mans Ultimate", "titolo": "Cena"}])
        self.assertIn("setup", v[0])
        self.assertEqual(v[0]["setup"]["circuito"], "tecnico, con molte frenate e curve lente")
        self.assertTrue(3 <= len(v[0]["setup"]["righe"]) <= 6)
        self.assertNotIn("setup", v[1])
        self.assertNotIn("setup", v[2])
