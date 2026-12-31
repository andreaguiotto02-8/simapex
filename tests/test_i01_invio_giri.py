# -*- coding: utf-8 -*-
"""i01-ripresa-2: i giri arrivano al telefono a ogni giro finito anche in gioco (thread a parte, tempo massimo, mai piu' di uno ogni 60 s),
recupero all'avvio, e con ingegnere Muto/Solo appunti + finestra ridotta ogni giro si salva intero. Gioco, rete e dati INVENTATI."""
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from simapex import server, invio, blocchi
from tests.test_b01_lmu_dati import campione


class FermatiFinto:
    """Al posto di _fermati: la rete di campionamento gira veloce e si ferma dopo N attese."""
    def __init__(self, n):
        self.n = n

    def is_set(self):
        return self.n <= 0

    def wait(self, t=None):
        self.n -= 1
        return self.n <= 0

    def set(self):
        self.n = 0


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = mock.patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.salvo = {k: getattr(server, k)[0] for k in ("_stile", "_analisi", "_tr")}
        for k in self.salvo:
            getattr(server, k)[0] = None
        self.addCleanup(lambda: [getattr(server, k).__setitem__(0, v) for k, v in self.salvo.items()])
        self.old = dict(server._giri_veloci), dict(server._giri_mandati)
        server._giri_mandati.clear()
        server._giri_veloci.update(firma=None, t=0.0, errori=0, ultimo_ms=None)
        self.addCleanup(lambda: (server._giri_veloci.update(self.old[0]), server._giri_mandati.clear(), server._giri_mandati.update(self.old[1])))


class GiriSalvatiConAssistenzaSpenta(Base):
    """Punto 4b: Muto/Solo appunti e finestra ridotta (nessuna richiesta dalla pagina) per tutta la sessione."""

    def guida(self, giri=5):
        stati = [campione(0, i) for i in range(300)]
        for j in range(giri):
            for i in range(300):
                kw = {}
                if j == 2 and i == 100:
                    kw = {"giro_valido": False}          # un giro annullato dal gioco: sporco
                stati.append(campione(j + 1, i, **kw))
        stati.append(campione(giri + 1, 0))
        it = iter(stati)
        ultimo = [stati[-1]]

        def stato():
            try:
                ultimo[0] = next(it)
            except StopIteration:
                pass
            return ultimo[0]
        with mock.patch.object(server, "_fermati", FermatiFinto(len(stati))), \
             mock.patch.object(server._lettore, "stato", stato), \
             mock.patch.object(server, "silenzioso", lambda: True), \
             mock.patch.object(server._regia, "livello", "muto"):
            server._ultima_richiesta[0] = time.time() - 3600      # finestra ridotta: nessuna richiesta da un'ora
            server._campionatore()

    def test_ogni_giro_si_salva_intero(self):
        self.guida(5)
        g = server.registro_stile().giri
        self.assertEqual([x["giro"] for x in g][-5:], [2, 3, 4, 5, 6], "ogni giro finito va nel registro, con il suo tempo")
        self.assertTrue(all(x["tempo_ms"] > 0 and x.get("blocchi") is not None for x in g))
        m = server.misure().giri
        self.assertEqual(len(m), 5)
        for x in m:
            self.assertGreater(x["tempo_ms"], 0)
            self.assertEqual(len(x["settori"]), 3)
            self.assertIn("sporco", x)
        self.assertTrue(m[2]["sporco"] and m[2]["sporco_motivo"] == "annullato")
        self.assertFalse(m[1]["sporco"])
        tr = server.tracce_giri().carica("lmu_a", "lmu_p")
        self.assertTrue(tr.get("giri") or tr.get("migliore"), "la traccia di telemetria deve esserci")
        self.assertGreaterEqual(len(tr.get("giri") or []), 3)

    def test_i_blocchi_si_calcolano_sui_giri_salvati(self):
        self.guida(5)
        giri = [{"ms": x["tempo_ms"], "ts": x["ts"], "sp": bool(x.get("sporco"))} for x in server.misure().giri]
        r = blocchi.dividi(giri)
        self.assertTrue(r and any(b["k"] == "blocco" for b in r))

    def test_il_salvataggio_non_dipende_da_ingegnere_o_finestra(self):
        sorgente = open(os.path.join(os.path.dirname(__file__), "..", "simapex", "server.py"), encoding="utf-8").read()
        c = sorgente[sorgente.index("def _campionatore():"):sorgente.index("def _percorso_setup")]
        for parola in ("silenzioso", "_regia", "_ultima_richiesta", "finestra", "livello"):
            self.assertNotIn(parola, c)


class InvioVeloce(Base):
    IMP = {"gh_token": "x", "gh_repo": "a/b"}

    def giri_finti(self, n=3):
        server.registro_stile().giri[:] = [{"auto": "a", "pista": "p", "tempo_ms": 90000 + i, "ts": 1000 + i} for i in range(n)]

    def test_un_invio_ogni_60_secondi_e_solo_se_c_e_un_giro_nuovo(self):
        self.giri_finti()
        chiamate = []
        with mock.patch.object(server, "_invio_giri", lambda imp, f, subito=False, solo=None: chiamate.append((subito, solo))):
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1000.0))
            self.assertEqual(chiamate, [(True, ("a", "p"))])
            self.assertFalse(server._invio_giri_subito_passo(self.IMP, ora=1030.0))     # nessun giro nuovo
            self.giri_finti(4)
            self.assertFalse(server._invio_giri_subito_passo(self.IMP, ora=1040.0))     # giro nuovo ma sono passati solo 40 s
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1061.0))
            self.assertEqual(len(chiamate), 2)
            self.assertFalse(server._invio_giri_subito_passo(self.IMP, ora=1200.0))     # niente di nuovo

    def test_senza_chiave_non_manda_niente(self):
        self.giri_finti()
        with mock.patch.object(server, "_invio_giri", side_effect=AssertionError):
            self.assertFalse(server._invio_giri_subito_passo({}, ora=5000.0))

    def test_invio_bloccato_non_ferma_il_ciclo_e_non_il_programma(self):
        self.giri_finti()
        libera = threading.Event()
        self.addCleanup(libera.set)
        with mock.patch.object(server, "TEMPO_MAX_INVIO", 0.3), mock.patch.object(server, "_invio_giri", lambda *a, **k: libera.wait(10)):
            t0 = time.time()
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1000.0))
            self.assertLess(time.time() - t0, 3)
        self.assertIsNone(server._giri_veloci["firma"], "l'invio lasciato indietro si riprova")

    def test_errore_scritto_nel_registro_e_il_ciclo_continua(self):
        self.giri_finti()
        righe = []
        with mock.patch.object(server, "_invio_giri", side_effect=RuntimeError("niente rete")), \
             mock.patch.object(server, "scrivi_log", righe.append):
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1000.0))
            self.assertTrue(any("niente rete" in r for r in righe))
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1100.0))     # riprova al giro dopo

    def test_invio_veloce_un_tentativo_e_tempo_massimo_sul_blocco(self):
        n = []
        with mock.patch.object(invio, "_carica_una_volta", lambda *a, **k: n.append(k.get("ultimo")) or True):
            invio.carica_file("r", "t", "p", "x", "m", veloce=True)
        self.assertEqual(n, [True])
        invio._LOCK.acquire()
        try:
            with mock.patch.object(invio, "TEMPO_MAX", 0.2):
                with self.assertRaises(RuntimeError):
                    invio.carica_file("r", "t", "p", "x", "m", veloce=True)
        finally:
            invio._LOCK.release()

    def test_il_ciclo_normale_di_prima_non_cambia(self):
        """Senza subito: in pista non manda niente, come prima."""
        self.giri_finti()
        with mock.patch.object(server, "in_pista_ora", lambda: True), \
             mock.patch.object(server.invio, "carica_se_diverso", side_effect=AssertionError):
            server._invio_giri(self.IMP, {})

    def test_il_thread_veloce_lavora_in_pista(self):
        """Col gioco in pista l'invio veloce parte lo stesso e passa veloce=True a ogni invio."""
        self.giri_finti()
        chiamate = []
        with mock.patch.object(server, "in_pista_ora", lambda: True), \
             mock.patch.object(server.confronto, "indice_giri", lambda tr, g: []), \
             mock.patch.object(server.invio, "carica_se_diverso", lambda *a, **k: chiamate.append(k) or True):
            self.assertTrue(server._invio_giri_subito_passo(self.IMP, ora=1000.0))
        self.assertEqual(chiamate, [{"veloce": True}])      # l'indice


class Recupero(Base):
    def test_all_avvio_manda_giri_e_riassunto(self):
        chiamate = []
        with mock.patch.object(server, "carica_impostazioni", lambda: {"gh_token": "x"}), \
             mock.patch.object(server, "_fermati", FermatiFinto(50)), \
             mock.patch.object(server, "in_pista_ora", lambda: False), \
             mock.patch.object(server, "_invio_giri", lambda imp, f, subito=False, solo=None: chiamate.append(("giri", subito, solo))), \
             mock.patch.object(server, "_invio_riassunto", lambda imp, u: chiamate.append(("riass",))), \
             mock.patch.object(server, "scrivi_log", lambda t: None):
            server._recupero_avvio()
        self.assertEqual(chiamate, [("giri", True, None), ("riass",)])

    def test_in_pista_manda_i_giri_e_il_riassunto_aspetta(self):
        chiamate, pista = [], [True]
        attese = [0]

        class F(FermatiFinto):
            def wait(s, t=None):
                attese[0] += 1
                if attese[0] == 3:
                    pista[0] = False
                return super().wait(t)
        with mock.patch.object(server, "carica_impostazioni", lambda: {"gh_token": "x"}), \
             mock.patch.object(server, "_fermati", F(50)), \
             mock.patch.object(server, "in_pista_ora", lambda: pista[0]), \
             mock.patch.object(server, "_invio_giri", lambda imp, f, subito=False, solo=None: chiamate.append("giri")), \
             mock.patch.object(server, "_invio_riassunto", lambda imp, u: chiamate.append("riass")), \
             mock.patch.object(server, "scrivi_log", lambda t: None):
            server._recupero_avvio()
        self.assertEqual(chiamate, ["giri", "riass"])

    def test_i_thread_partono_all_avvio(self):
        s = open(os.path.join(os.path.dirname(__file__), "..", "simapex", "server.py"), encoding="utf-8").read()
        self.assertIn("_thread_che_riparte(\"invio giri\", _invio_giri_subito)", s)
        self.assertIn("_thread_che_riparte(\"recupero avvio\", _recupero_avvio)", s)


if __name__ == "__main__":
    unittest.main()
