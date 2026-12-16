# -*- coding: utf-8 -*-
"""q24: le gare condivise dal telefono arrivano al PC dalla buca delle lettere (ntfy FINTO, nessuna rete)."""
import json
import tempfile
import unittest
from unittest import mock
from simapex import canale_gare, gare_condivise, server
from tests.test_gare_condivise import pagina


def riga(mid="1-ab.json", link="https://www.thesimgrid.com/championships/30248", nid="n1", extra=None):
    d = {"v": 1, "id": mid, "link": link}
    d.update(extra or {})
    return json.dumps({"id": nid, "event": "message", "message": json.dumps(d)})


class Messaggi(unittest.TestCase):
    def test_messaggio_buono(self):
        m = canale_gare.leggi_messaggio(riga())
        self.assertEqual((m["id"], m["link"]), ("1-ab.json", "https://www.thesimgrid.com/championships/30248"))

    def test_scarta_tutto_il_resto(self):
        for r in [riga(link="https://evil.example/championships/1"), riga(link="https://www.thesimgrid.com/login"),
                  riga(link="https://www.thesimgrid.com/championships/1/../../x"), riga(link="http://www.thesimgrid.com/championships/1"),
                  riga(mid="../x"), riga(mid=""), riga(extra={"v": 2}), "non json", "{}",
                  json.dumps({"event": "open"}), json.dumps({"event": "message", "message": "x" * 3000}),
                  json.dumps({"event": "message", "message": "[1]"})]:
            self.assertIsNone(canale_gare.leggi_messaggio(r), r[:60])

    def test_argomento_segreto_e_stabile(self):
        a, b = canale_gare.argomento("chiave-uno", "gare"), canale_gare.argomento("chiave-due", "gare")
        self.assertNotEqual(a, b)
        self.assertNotEqual(a, canale_gare.argomento("chiave-uno", "esiti"))
        self.assertTrue(a.startswith("sx") and len(a) == 42 and "chiave" not in a)
        # valore fisso: la pagina del telefono (gcArg) deve calcolare lo stesso
        self.assertEqual(canale_gare.argomento("abc", "gare"), "sx" + __import__("hashlib").sha256(b"simapex-gare|abc").hexdigest()[:40])

    def test_visti_senza_doppioni(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(canale_gare.gia_visto(t, "a"))
            canale_gare.segna_visto(t, "a")
            self.assertTrue(canale_gare.gia_visto(t, "a"))
            for i in range(100):
                canale_gare.segna_visto(t, "x%d" % i)
            self.assertLessEqual(len(canale_gare._stato(t)["visti"]), canale_gare.VISTI_MAX)

    def test_ascolta_passa_le_righe(self):
        class R:
            def __init__(s, righe): s.r = righe
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def __iter__(s): return iter(s.r)
        visti, richieste = [], []
        def apri(req, timeout=0):
            richieste.append(req.full_url)
            return R([b'{"event":"open"}\n', b"\n", (riga() + "\n").encode()])
        canale_gare.ascolta("sxprova", visti.append, lambda: False, apri=apri)
        self.assertEqual(len(visti), 2)
        self.assertEqual(richieste, ["https://ntfy.sh/sxprova/json?since=12h"])


class SulPc(unittest.TestCase):
    def prova(self, righe, in_pista=False, scarica=lambda u: pagina()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pubblicati, orig = [], gare_condivise.aggiungi
        server._canale["attesa"].clear()
        with mock.patch.object(server, "cartella_dati", lambda: tmp.name), mock.patch.object(server, "scrivi_log", lambda t: None), \
                mock.patch.object(server, "in_pista_ora", lambda: in_pista), mock.patch.object(server, "chiave_rete", lambda: "chiave-prova"), \
                mock.patch.object(server, "carica_impostazioni", lambda: {}), \
                mock.patch.object(gare_condivise, "aggiungi", lambda c, t, ora=None, scarica_=None: orig(c, t, ora, scarica)), \
                mock.patch.object(canale_gare, "pubblica", lambda a, d, **k: pubblicati.append((a, d)) or True):
            for r in righe:
                server._canale_gare_riga(r)
            self.stato = (tmp.name, list(server._canale["attesa"]))
            if in_pista:
                with mock.patch.object(server, "in_pista_ora", lambda: False):
                    server._canale_gare_lavora()
        return tmp.name, pubblicati

    def test_gara_arrivata_aggiunta_ed_esito_sulla_buca_degli_esiti(self):
        c, pub = self.prova([riga()])
        self.assertEqual(len(gare_condivise.gare(c, adesso=__import__("datetime").datetime(2027, 1, 1))), 2)
        self.assertEqual(len(pub), 1)
        self.assertEqual(pub[0][0], canale_gare.argomento("chiave-prova", "esiti"))
        self.assertTrue(pub[0][1]["ok"])
        self.assertEqual(pub[0][1]["id"], "1-ab.json")
        self.assertGreaterEqual(pub[0][1]["gare"], 1)

    def test_stesso_messaggio_due_volte_una_volta_sola(self):
        c, pub = self.prova([riga(), riga(nid="n2")])
        self.assertEqual(len(pub), 1)

    def test_link_falso_non_fa_niente(self):
        c, pub = self.prova([riga(link="https://evil.example/championships/1")])
        self.assertEqual(pub, [])
        self.assertEqual(gare_condivise.gare(c), [])

    def test_in_pista_non_legge_niente_poi_parte(self):
        chiamate = []
        c, pub = self.prova([riga()], in_pista=True, scarica=lambda u: chiamate.append(u) or pagina())
        self.assertEqual(len(self.stato[1]), 1)          # in pista: solo in attesa, nessuna lettura
        self.assertEqual(len(pub), 1)                    # finita la pista: letta e risposto
        self.assertEqual(len(chiamate), 1)

    def test_senza_rete_la_gara_resta_in_attesa(self):
        def giu(u):
            raise OSError("Network is unreachable")
        c, pub = self.prova([riga()], scarica=giu)
        self.assertIn("internet", gare_condivise._errore_rete(OSError("Network is unreachable")))
        self.assertEqual(pub, [])
        self.assertEqual(len(self.stato[1]), 1)
        self.assertFalse(canale_gare.gia_visto(c, "1-ab.json"))


if __name__ == "__main__":
    unittest.main()
