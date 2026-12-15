# -*- coding: utf-8 -*-
"""q22: il PC legge i link di gare lasciati dal telefono nei dati privati (archivio FINTO, nessuna rete)."""
import json
import tempfile
import unittest
from unittest import mock
from simapex import gare_condivise, server
from tests.test_gare_condivise import pagina


class FintoArchivio:
    DEPOSITO_PREDEFINITO = "a/b"

    def __init__(self, files):
        self.files, self.scritti, self.cancellati = dict(files), {}, []

    def elenco_cartella(self, repo, tok, perc):
        return [k.rsplit("/", 1)[1] for k in self.files if k.startswith(perc + "/")]

    def leggi_file(self, repo, tok, perc):
        return self.files.get(perc)

    def carica_file(self, repo, tok, perc, testo, msg, ramo=None):
        self.scritti[perc] = testo

    def elimina_file(self, repo, tok, perc):
        self.cancellati.append(perc)
        self.files.pop(perc, None)
        return True


class DalTelefono(unittest.TestCase):
    def prova(self, files, scarica):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        arch = FintoArchivio(files)
        orig = gare_condivise.aggiungi
        with mock.patch.object(server, "cartella_dati", lambda: tmp.name), mock.patch.object(server, "invio", arch), \
                mock.patch.object(gare_condivise, "aggiungi", lambda c, t, ora=None, scarica_=None: orig(c, t, ora, scarica)), \
                mock.patch.object(server, "scrivi_log", lambda t: None):
            server._stato_gare.clear()
            server._gare_dal_telefono({"gh_token": "x", "gh_repo": "a/b"})
        return tmp.name, arch

    def test_legge_il_link_scrive_l_esito_e_cancella_il_file(self):
        c, a = self.prova({"pc/gare-condivise/1-ab.json": json.dumps({"link": "https://www.thesimgrid.com/championships/30248"})}, lambda u: pagina())
        self.assertEqual(len(gare_condivise.gare(c, adesso=__import__("datetime").datetime(2027, 1, 1))), 2)
        esiti = json.loads(a.scritti[server.ESITI_GARE_CONDIVISE])
        self.assertEqual((esiti[-1]["file"], esiti[-1]["ok"], esiti[-1]["gare"]), ("1-ab.json", True, 2))
        self.assertEqual(a.cancellati, ["pc/gare-condivise/1-ab.json"])
        self.assertEqual(server._stato_gare.get("t"), 0)       # l'elenco per il telefono riparte subito

    def test_link_generico_esito_chiaro_e_file_cancellato(self):
        c, a = self.prova({"pc/gare-condivise/2-cd.json": json.dumps({"link": "https://www.thesimgrid.com/games/le-mans-ultimate-pc"})}, lambda u: self.fail("non si legge"))
        e = json.loads(a.scritti[server.ESITI_GARE_CONDIVISE])[-1]
        self.assertFalse(e["ok"])
        self.assertIn("singola gara", e["errore"])
        self.assertEqual(a.cancellati, ["pc/gare-condivise/2-cd.json"])

    def test_senza_rete_il_file_resta_per_riprovare(self):
        def rotto(u):
            raise OSError("rete")
        c, a = self.prova({"pc/gare-condivise/3-ef.json": json.dumps({"link": "https://www.thesimgrid.com/championships/5"})}, rotto)
        self.assertEqual(a.cancellati, [])
        self.assertEqual(json.loads(a.scritti[server.ESITI_GARE_CONDIVISE]), [])

    def test_nessun_file_nessuna_scrittura(self):
        c, a = self.prova({}, lambda u: pagina())
        self.assertEqual(a.scritti, {})


if __name__ == "__main__":
    unittest.main()
