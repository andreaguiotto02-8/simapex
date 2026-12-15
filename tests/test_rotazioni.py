# -*- coding: utf-8 -*-
"""q10: rotazione dei circuiti (PC e telefono), gare e sessioni passate dai dati online, nessun indirizzo locale."""
import json
import os
import re
import tempfile
import unittest
from unittest import mock

from simapex import rotazioni, server


class Rotazioni(unittest.TestCase):
    def test_gradi_e_pulizia(self):
        self.assertEqual(rotazioni.gradi(-90), 270)
        self.assertEqual(rotazioni.gradi(450), 90)
        self.assertEqual(rotazioni.gradi("x"), 0)
        d = rotazioni.pulisci({"piste": {"Monza": {"g": 90, "t": 5}, "": {"g": 1}, "Spa": "no", "Imola": {"g": 725, "t": True}}})
        self.assertEqual(d, {"piste": {"Monza": {"g": 90, "t": 5}, "Imola": {"g": 5, "t": 0}}})

    def test_vince_la_modifica_piu_recente(self):
        pc = {"piste": {"Monza": {"g": 90, "t": 100}, "Spa": {"g": 180, "t": 300}}}
        tel = {"piste": {"Monza": {"g": 270, "t": 200}, "Spa": {"g": 0, "t": 250}, "Imola": {"g": 45, "t": 1}}}
        u = rotazioni.unisci(pc, tel)["piste"]
        self.assertEqual(u["Monza"]["g"], 270)
        self.assertEqual(u["Spa"]["g"], 180)
        self.assertEqual(u["Imola"]["g"], 45)

    def test_sincronizza_scrive_solo_se_serve(self):
        with tempfile.TemporaryDirectory() as c:
            rotazioni.imposta(c, "Monza", 90, t=1000)
            unite, nuovo = rotazioni.sincronizza(c, json.dumps({"piste": {"Spa": {"g": 180, "t": 5}}}))
            self.assertEqual(set(unite["piste"]), {"Monza", "Spa"})
            self.assertIsNotNone(nuovo)          # il PC ha Monza in più: va scritto online
            unite, nuovo = rotazioni.sincronizza(c, nuovo)
            self.assertIsNone(nuovo)             # già uguale: niente da scrivere
            self.assertEqual(rotazioni.leggi(c)["piste"]["Spa"]["g"], 180)


class GareOnline(unittest.TestCase):
    def test_gare_scritte_nei_dati_privati(self):
        scritti = []
        with mock.patch.object(server, "gare_ora", return_value={"online": True, "eventi": [{"nome": "Gara", "quando": "2026-12-12 21:00"}]}), \
                mock.patch.object(server.invio, "carica_file", side_effect=lambda r, t, p, testo, m: scritti.append((p, testo))):
            stato = {}
            server._invio_gare({"gh_token": "x"}, stato, ora=10000)
            server._invio_gare({"gh_token": "x"}, stato, ora=10000 + server.OGNI_GARE + 1)   # stesso elenco: non si riscrive
        self.assertEqual(len(scritti), 1)
        self.assertEqual(scritti[0][0], "pc/gare.json")
        self.assertEqual(json.loads(scritti[0][1])["eventi"][0]["nome"], "Gara")

    def test_niente_elenco_vuoto_se_il_pc_e_senza_rete(self):
        with mock.patch.object(server, "gare_ora", return_value={"online": False, "eventi": []}), \
                mock.patch.object(server.invio, "carica_file") as cf:
            server._invio_gare({"gh_token": "x"}, {}, ora=10000)
        cf.assert_not_called()


class TelefonoSenzaIndirizziLocali(unittest.TestCase):
    def setUp(self):
        with open(server.percorso_telefono("index.html"), encoding="utf-8") as f:
            self.pagina = f.read()

    def test_solo_il_comando_va_al_pc(self):
        self.assertIn("const DAL_PC=s=>s==='comanda'||s==='cruscotto';", self.pagina)
        self.assertNotIn("192.168.1", self.pagina)
        # gare, giri, sessioni passate e rotazione si leggono dai dati online
        for pezzo in ("scarica('pc/gare.json')", "scarica('pc/giri/indice.json')", "scarica('pc/rotazioni.json')", "function tutteSessioni()"):
            self.assertIn(pezzo, self.pagina)
        # un solo posto costruisce l'indirizzo del PC: apriPc, chiamato solo per il comando
        self.assertEqual(len(re.findall(r"location\.href='http://", self.pagina)), 1)


if __name__ == "__main__":
    unittest.main()
