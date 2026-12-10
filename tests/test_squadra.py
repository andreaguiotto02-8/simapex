# -*- coding: utf-8 -*-
import json
import math
import os
import tempfile
import unittest
from unittest import mock

from simapex import squadra


def guida(sovra=False, gioco="Le Mans Ultimate", auto="lmu_ferrari_296_lmgt3", pista="lmu_autodromo_nazionale_monza"):
    """Giri finti: curve regolari; con sovra=True il dietro scappa in uscita (controsterzo)."""
    base = {"collegato": True, "gioco": gioco, "auto": auto, "pista": pista, "sessione": 0, "stato_codice": 2,
            "velocita": 130.0, "freno": 0.0, "temp_gomme": [80.0] * 4, "pressioni": [26.7] * 4, "classe": "LMGT3",
            "ripartizione_freno": 52.0, "tc": 4}
    for giro in range(4):
        for i in range(200):
            sterzo = 0.1 * math.sin(i / 200.0 * math.pi * 8)
            imb = 2.0 * sterzo
            gas = 0.9 if i % 50 > 25 else 0.2
            if sovra and i % 50 > 40 and abs(sterzo) > 0.03:
                imb = -imb
            yield dict(base, giri_completati=giro, sterzo=sterzo, imbardata=imb, acceleratore=gas)
    yield dict(base, giri_completati=4, in_box=True)


class TestSquadra(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.s = squadra.Squadra(self.t.name)

    def corri(self, sovra=False):
        for d in guida(sovra):
            self.s.alimenta(d)
        return self.s.vista()

    def test_guida_pulita_e_guidabile(self):
        v = self.corri()
        self.assertTrue(v["guidabile"], v["diagnosi"])
        self.assertIsNone(v["da_fare"])

    def test_sovrasterzo_poche_modifiche_e_memoria(self):
        v = self.corri(True)
        self.assertIn("sovra_uscita", [p["id"] for p in v["diagnosi"]["problemi"]])
        f = v["da_fare"]
        self.assertTrue(1 <= len(f["modifiche"]) <= 3)
        self.assertEqual(f["salva"], "SMX-Monza-01")
        self.assertEqual((f["modifiche"][0]["attuale"], f["modifiche"][0]["nuovo"]), ("4", "5"))
        self.s.conferma(True)
        self.assertEqual(self.s.vista()["caricato"], "SMX-Monza-01")
        v = self.corri()
        self.assertEqual(v["storia"][0]["esito"], "meglio")
        self.assertEqual(self.s.d["sapere"]["Le Mans Ultimate|lmu_ferrari_296_lmgt3"]["tc:+1"], [1, 0])

    def test_se_peggiora_torna_indietro(self):
        self.corri(True)
        self.s.conferma(True)
        c = self.s.d["combo"][self.s.d["ultima"]]
        c["passi"][-1]["prima"] = {"problemi": [], "punteggio": 0}
        v = self.corri(True)
        self.assertEqual(v["storia"][0]["esito"], "peggio")
        self.assertEqual(v["da_fare"]["tipo"], "ritorno")

    def test_acc_scrive_un_file_nuovo_e_non_tocca_gli_altri(self):
        cart = os.path.join(self.t.name, "doc", "Assetto Corsa Competizione", "Setups", "ferrari_296_gt3", "Imola")
        os.makedirs(cart)
        setup = {"carName": "ferrari_296_gt3", "basicSetup": {"tyres": {"tyrePressure": [50, 50, 50, 50]}},
                 "advancedSetup": {"mechanicalBalance": {"aRBRear": 3, "aRBFront": 3, "brakeBias": 44},
                                   "aeroBalance": {"rearWing": 5}, "drivetrain": {"preload": 5}}}
        mio = os.path.join(cart, "base.json")
        with open(mio, "w") as f:
            json.dump(setup, f)
        with open(mio, "rb") as f:
            prima = f.read()
        with mock.patch.dict(os.environ, {"SIMAPEX_DOCUMENTI": os.path.join(self.t.name, "doc")}):
            info = {"gioco": "ACC", "auto": "ferrari_296_gt3", "pista": "Imola"}
            self.s.partenza(info)
            self.s.partenza(info)
        with open(mio, "rb") as f:
            self.assertEqual(f.read(), prima)
        self.assertEqual(sorted(os.listdir(cart)), ["SMX-Imola-01.json", "SMX-Imola-02.json", "base.json"])
        with open(os.path.join(cart, "SMX-Imola-01.json")) as f:
            n = json.load(f)
        self.assertEqual(n["advancedSetup"]["aeroBalance"]["rearWing"], 6)
        self.assertEqual(n["advancedSetup"]["mechanicalBalance"]["aRBRear"], 2)

    def test_acc_senza_setup_di_partenza(self):
        with mock.patch.dict(os.environ, {"SIMAPEX_DOCUMENTI": self.t.name}):
            self.s.partenza({"gioco": "ACC", "auto": "x", "pista": "Spa"})
        self.assertIn("salva il setup", self.s.vista()["da_fare"]["errore"])

    def test_f1_valori_attuali(self):
        r = squadra.riga_modifica("F1 25", {"id": "ala", "passi": 2, "motivo": ""}, {"setup_f1": {"ala posteriore": 20}})
        self.assertEqual((r["attuale"], r["nuovo"]), ("20", "22"))

    def test_file_lmu_e_nomi(self):
        v = squadra.leggi_svm("[REARWING]\nRWSetting=4//P5\n[SUSPENSION]\nFrontAntiSwaySetting=3\n")
        self.assertEqual(v[("REARWING", "RWSetting")], "P5")
        self.assertEqual(v[("SUSPENSION", "FrontAntiSwaySetting")], "3")
        self.assertEqual(squadra.pista_corta("lmu_circuit_de_la_sarthe"), "LeMans")
        self.assertEqual(squadra.pista_corta("lmu_aut_dromo", "Autódromo José Carlos Pace"), "Interlagos")


if __name__ == "__main__":
    unittest.main()


class TestSetupAiBox(unittest.TestCase):
    """0.79: la scheda «Setup ai box» per il telefono (ordine del gioco, prima/nuovo/motivo, resta dopo i box)."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.s = squadra.Squadra(self.t.name)

    def test_scheda_da_fare_poi_resta_dopo_i_box(self):
        for d in guida(True):
            self.s.alimenta(d)
        x = self.s.vista()["scheda"]
        self.assertEqual(x["stato"], "da_fare")
        self.assertTrue(x["righe"])
        r = x["righe"][0]
        self.assertEqual((r["prima"], r["nuovo"]), ("4", "5"))
        self.assertTrue(r["motivo"] and r["parametro"])
        ordine = {k: v[0] for k, v in squadra.MENU["Le Mans Ultimate"].items()}
        voci = {v[1].replace(">", "›"): v[0] for v in squadra.MENU["Le Mans Ultimate"].values()}
        self.assertEqual([voci[r["parametro"]] for r in x["righe"]], sorted(voci[r["parametro"]] for r in x["righe"]))
        self.assertTrue(ordine)
        prima = x["id"]
        self.s.conferma(True)            # esce dai box con il setup nuovo
        y = self.s.scheda_box("Le Mans Ultimate")
        self.assertEqual(y["stato"], "fatto")
        self.assertEqual(y["id"], prima)                 # le spunte sul telefono restano
        self.assertEqual(y["righe"][0]["prima"], "4")
        self.assertIsNone(self.s.scheda_box("ACC"))

    def test_spuntato_vale_come_sentito(self):
        for d in guida(True):
            self.s.alimenta(d)
        self.assertTrue(self.s.spuntato())
        c = self.s.d["combo"][self.s.d["ultima"]]
        self.assertTrue(c["sentito"])
        self.s.conferma(False)
        self.assertFalse(self.s.spuntato())
