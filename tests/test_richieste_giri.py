# -*- coding: utf-8 -*-
"""q09: risposte alle Richieste in comune tra PC e telefono, e giri da scegliere sul telefono."""
import json
import os
import tempfile
import unittest
from unittest import mock

from simapex import confronto, invio, server, tracce


def giro(ts, tempo, lento=0):
    t = [round(i * tempo / tracce.N + (lento if i > 100 else 0) * (i - 100) / 100) for i in range(tracce.N + 1)]
    t[-1] = tempo
    return {"ts": ts, "tempo_ms": tempo, "t": t, "v": [150] * tracce.N, "f": [0.25] * tracce.N, "g": [0.75] * tracce.N, "m": [4] * tracce.N}


class FintoGitHub:
    """Deposito finto: file in un dizionario; PUT senza sha su un file che c'è = 422, come GitHub."""
    def __init__(self):
        self.file = {}

    def elenco(self, repo, token, percorso):
        return [k.split("/")[-1] for k in self.file if k.rsplit("/", 1)[0] == percorso]

    def leggi(self, repo, token, percorso):
        return self.file.get(percorso)

    def crea(self, repo, token, percorso, testo, messaggio):
        if percorso in self.file:
            return False
        self.file[percorso] = testo
        return True


class TestRisposte(unittest.TestCase):
    def setUp(self):
        self.gh = FintoGitHub()
        self.p = [mock.patch.object(invio, "elenco_cartella", self.gh.elenco), mock.patch.object(invio, "leggi_file", self.gh.leggi),
                  mock.patch.object(invio, "crea_file", self.gh.crea)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()

    def test_tipi(self):
        self.assertEqual(server.tipo_richiesta({"id": "proposta-cruscotto"}), "idea")
        self.assertEqual(server.tipo_richiesta({"id": "prova-0790"}), "prova")
        self.assertEqual(server.tipo_richiesta({"id": "x", "tipo": "domanda"}), "domanda")
        self.assertEqual(server.nome_risposta("a b/c"), "a_b_c.json")

    def test_telefono_poi_pc(self):
        """Ha risposto prima il telefono: il PC la prende così, e la sua risposta diversa non vince."""
        self.gh.file["pc/risposte/idea-1.json"] = json.dumps({"id": "idea-1", "esito": "no", "testo": "non ora", "da": "telefono", "ora": "2026-12-10 21:30:00"})
        d = {"lista": [{"id": "idea-1", "titolo": "Idea", "passi": []}], "risposte": {}}
        server._sincronizza_risposte(d, "r", "k")
        self.assertEqual(d["risposte"]["idea-1"]["esito"], "no")
        self.assertEqual(d["risposte"]["idea-1"]["da"], "telefono")
        tutte = server.richieste_tutte(d)
        self.assertEqual(tutte[0]["risposta"]["testo"], "non ora")

    def test_pc_va_online_e_vince_chi_arriva_prima(self):
        d = {"lista": [{"id": "idea-1", "titolo": "Idea", "passi": []}, {"id": "prova-2", "titolo": "Prova", "passi": []}],
             "risposte": {"idea-1": {"esito": "si", "ora": "x", "da": "pc", "inviata": False},
                          "prova-2": {"esito": "funziona", "ora": "x", "da": "pc", "inviata": False}}}
        self.gh.file["pc/risposte/prova-2.json"] = json.dumps({"id": "prova-2", "esito": "non_funziona", "da": "telefono"})
        server._sincronizza_risposte(d, "r", "k")
        self.assertEqual(json.loads(self.gh.file["pc/risposte/idea-1.json"])["esito"], "si")
        self.assertTrue(d["risposte"]["idea-1"]["inviata"])
        # la prova-2 era già risposta dal telefono: resta una sola risposta, quella online
        self.assertEqual(d["risposte"]["prova-2"]["esito"], "non_funziona")
        self.assertEqual(json.loads(self.gh.file["pc/risposte/prova-2.json"])["esito"], "non_funziona")


class TestGiriDaScegliere(unittest.TestCase):
    def test_sessioni_giorni_e_migliore(self):
        with tempfile.TemporaryDirectory() as c:
            tr = tracce.Tracce(c)
            for g in (giro(1000, 110000), giro(1120, 108500), giro(90000, 109000, 300)):
                tr._cache.clear()
                tr._salva("lmu_ferrari", "lmu_monza", g)
            tr._cache.clear()
            d = confronto.giri_da_scegliere(tr, "lmu_ferrari", "lmu_monza", "Le Mans Ultimate")
            self.assertEqual(len(d["giri"]), 3)
            self.assertEqual([g["s"] for g in d["giri"]], [1000, 1000, 90000])      # giorni diversi = sessioni diverse
            self.assertEqual([g["record"] for g in d["giri"]], [False, True, False])
            self.assertEqual(d["giri"][0]["f"][0], 25)
            self.assertEqual(len(d["giri"][0]["t"]), tracce.N + 1)
            # il confronto calcolato dai giri scaricati è lo stesso di quello del PC
            a, b = d["giri"][2], d["giri"][1]
            c1 = confronto.confronta(tr, "lmu_ferrari", "lmu_monza", a["k"], b["k"])
            self.assertEqual(c1["totale_ms"], 500)
            giri = [{"auto": "lmu_ferrari", "pista": "lmu_monza", "ts": 90000, "tempo_ms": 109000}]
            ind = confronto.indice_giri(tr, giri)
            self.assertEqual(ind[0]["file"], "lmu_ferrari__lmu_monza.json")
            self.assertEqual(ind[0]["n"], 3)
            self.assertEqual(ind[0]["gioco"], "Le Mans Ultimate")

    def test_sha_git(self):
        self.assertEqual(invio.sha_git(""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")


if __name__ == "__main__":
    unittest.main()
