# -*- coding: utf-8 -*-
"""k10: weekend LMU completo (prove libere -> qualifica -> gara) dentro il campionatore vero: ogni giro finito deve entrare
nel registro, con la sessione giusta. Dati INVENTATI (stile di Imola 31/12: 3 giri di prove, 8-9 di qualifica, e poi niente)."""
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from simapex import server
from tests.test_b01_lmu_dati import campione
from tests.test_i01_invio_giri import FermatiFinto, Base


def giro(sess, n, ms, ai_box=False, **k):
    """300 letture di un giro intero: n = giri gia' fatti all'inizio, ms = tempo dell'ultimo giro che il gioco mostra."""
    return [campione(n, i, sessione=sess, ultimo_giro_ms=ms, in_box=ai_box, **k) for i in range(300)]


def menu(quante=30):
    return [{"collegato": False} for _ in range(quante)]


def weekend(qualifica_senza_tempo=False, garage_tra_i_giri=False):
    """Prove libere (sess 0): 5 giri, il primo e' d'uscita. Qualifica (sess 1): giri che ripartono da 0. Gara (sess 2): idem."""
    s = []
    s += giro(0, 0, 0)
    for j in range(1, 6):
        s += giro(0, j, 108000 - j * 100)
    s += giro(0, 6, 108000 - 600)[:1]
    s += menu()                                             # tra una sessione e l'altra
    s += giro(1, 0, 0)                                      # uscita dai box
    for j in range(1, 10):
        s += giro(1, j, 0 if qualifica_senza_tempo and j % 2 == 0 else 106000 - j * 100)
        if garage_tra_i_giri and j % 3 == 0:
            s += menu(10)
    s += giro(1, 10, 105000)[:1]
    s += menu()
    s += giro(2, 0, 0)
    for j in range(1, 5):
        s += giro(2, j, 107000 - j * 50)
    s += giro(2, 5, 107000)[:1]
    return s


class WeekendCompleto(Base):
    def guida(self, stati):
        it = iter(stati)
        ultimo = [stati[-1]]

        def stato():
            try:
                ultimo[0] = next(it)
            except StopIteration:
                pass
            return ultimo[0]
        with mock.patch.object(server, "_fermati", FermatiFinto(len(stati))), mock.patch.object(server._lettore, "stato", stato):
            server._campionatore()
        return server.registro_stile().giri

    def per_sessione(self, giri):
        out = {}
        for g in giri:
            out[g["sess"]] = out.get(g["sess"], 0) + 1
        return out

    def test_prove_qualifica_gara_tutti_i_giri(self):
        c = self.per_sessione(self.guida(weekend()))
        # 5 giri interi + quello che si chiude all'ultima lettura di ogni sessione
        self.assertEqual(c, {0: 6, 1: 10, 2: 5}, c)

    def test_qualifica_con_giri_senza_tempo_dal_gioco(self):
        # lo stesso weekend, ma in qualifica il gioco dà tempo 0 a un giro su due (RecuperoGiro li ricava nella lettura vera)
        c = self.per_sessione(self.guida(weekend(qualifica_senza_tempo=True)))
        self.assertEqual(c.get(0), 6, c)
        self.assertGreaterEqual(c.get(1, 0), 5, c)
        self.assertEqual(c.get(2), 5, c)

    def test_qualifica_con_rientri_ai_box(self):
        c = self.per_sessione(self.guida(weekend(garage_tra_i_giri=True)))
        self.assertEqual(c, {0: 6, 1: 10, 2: 5}, c)

    def test_un_pezzo_che_sbaglia_non_ferma_i_giri(self):
        """Se le tracce (o l'analisi) vanno in errore, i giri del registro e il resto continuano a essere contati."""
        with mock.patch.object(server, "tracce_giri", side_effect=RuntimeError("guasto finto")), \
             mock.patch.object(server, "scrivi_log"):
            c = self.per_sessione(self.guida(weekend()))
        self.assertEqual(c, {0: 6, 1: 10, 2: 5}, c)


class InvioChePiantaTutto(Base):
    IMP = {"gh_token": "x", "gh_repo": "a/b"}

    def test_richiesta_di_rete_bloccata_scade_e_libera_il_lucchetto(self):
        from simapex import invio
        libera = threading.Event()
        self.addCleanup(libera.set)
        with mock.patch.object(invio, "SCADENZA_TOTALE", 0.3), mock.patch.object(invio, "_richiesta_diretta", lambda *a: libera.wait(20)):
            t0 = time.time()
            with self.assertRaises(RuntimeError):
                invio._richiesta("GET", "http://x", "t")
            self.assertLess(time.time() - t0, 3)
        self.assertGreaterEqual(invio.stato_invii["abbandonate"], 1)

    def test_un_invio_pianto_non_blocca_per_sempre_quelli_dopo(self):
        from simapex import invio
        libera = threading.Event()
        self.addCleanup(libera.set)
        chiamate = []

        def richiesta(m, u, t=None, c=None):
            chiamate.append(m)
            if len(chiamate) == 1:
                libera.wait(20)         # il primo si pianta
            return (404, None) if m == "GET" else (201, None)
        with mock.patch.object(invio, "SCADENZA_TOTALE", 0.3), mock.patch.object(invio, "_richiesta_diretta", richiesta), \
             mock.patch.object(invio.time, "sleep", lambda s: None):
            with self.assertRaises(RuntimeError):
                invio.carica_file("a/b", "t", "pc/x.json", "{}", "m")
            invio.carica_file("a/b", "t", "pc/x.json", "{}", "m")          # il lucchetto e' libero: il secondo invio passa
        self.assertIn("PUT", chiamate)

    def test_il_ciclo_non_resta_senza_il_lucchetto(self):
        from simapex import invio
        invio._LOCK.acquire()
        try:
            with mock.patch.object(invio, "ATTESA_LOCK", 0.2):
                with self.assertRaises(RuntimeError):
                    invio.carica_file("a/b", "t", "pc/x.json", "{}", "m")
        finally:
            invio._LOCK.release()


class CicloEBattito(Base):
    IMP = {"gh_token": "x", "gh_repo": "a/b"}

    def test_un_passo_che_sbaglia_non_ferma_gli_altri(self):
        fatti = []
        passi = ("_invio_rete", "_invio_consulta", "_invio_giri", "_invio_rotazioni", "_invio_gare", "_invio_livelli", "_invio_prepost",
                 "_invio_appunti", "_invio_verifica", "_invio_riassunto", "_calendario_dal_telefono", "_letture_dal_telefono", "_gare_dal_telefono")
        patch = [mock.patch.object(server, n, (lambda nome: lambda *a, **k: fatti.append(nome))(n)) for n in passi]
        patch.append(mock.patch.object(server, "carica_impostazioni", lambda: self.IMP))
        patch.append(mock.patch.object(server, "scrivi_log"))
        for p in patch:
            p.start()
            self.addCleanup(p.stop)

        def guasto(*a, **k):
            raise RuntimeError("guasto finto")
        with mock.patch.object(server, "_invio_giri", guasto), mock.patch.object(server, "_invio_gare", guasto):
            server._un_ciclo_telefono({}, [None], [0], [None], {}, {}, pista=lambda: False)
        self.assertIn("_invio_riassunto", fatti, "il riassunto per il telefono parte anche se altri passi sbagliano")
        self.assertIn("_invio_appunti", fatti)

    def test_in_pista_il_ciclo_non_manda_niente(self):
        with mock.patch.object(server, "carica_impostazioni", lambda: self.IMP), mock.patch.object(server, "_invio_riassunto", side_effect=AssertionError):
            server._un_ciclo_telefono({}, [None], [0], [None], {}, {}, pista=lambda: True)

    def test_thread_che_muore_riparte(self):
        n = [0]

        def instabile():
            n[0] += 1
            if n[0] < 3:
                raise RuntimeError("guasto finto")
        with mock.patch.object(server, "scrivi_log"), mock.patch.object(server, "_fermati", threading.Event()):
            th = server._thread_che_riparte("prova", instabile, pausa=0.01)
            th.join(5)
        self.assertEqual(n[0], 3)
        self.assertFalse(th.is_alive())

    def test_battito_ha_i_campi_e_non_chiama_il_gioco(self):
        with mock.patch.object(server._lettore, "stato", side_effect=AssertionError("non deve leggere il gioco")):
            d = server.battito_dati()
        for k in ("ora", "versione", "gioco", "sessione", "giri_contati", "ultimo_invio_ok", "ultimo_errore", "campionatore_s", "ciclo_passo"):
            self.assertIn(k, d)
        self.assertEqual(d["versione"], server.VERSIONE)

    def test_battito_va_in_pista_con_tempo_massimo(self):
        mandati = []
        with mock.patch.object(server.invio, "carica_file", lambda repo, tok, perc, testo, msg, ramo=None, veloce=False: mandati.append((perc, veloce, testo))):
            self.assertTrue(server._battito_passo(self.IMP))
        self.assertEqual(mandati[0][0], "pc/diag_breve.json")
        self.assertTrue(mandati[0][1])
        self.assertIn("giri_contati", mandati[0][2])

    def test_battito_con_rete_bloccata_non_aspetta_per_sempre(self):
        libera = threading.Event()
        self.addCleanup(libera.set)
        with mock.patch.object(server, "_con_tempo_max", lambda f, s=None: False):
            self.assertFalse(server._battito_passo(self.IMP))
        self.assertEqual(server._battito["ultimo_errore"], "oltre 25 secondi")

    def test_battito_senza_chiave_non_fa_niente(self):
        self.assertFalse(server._battito_passo({}))

    def test_dati_fermi_non_sono_in_pista(self):
        """Menu o monitor del gioco: i numeri restano uguali (anche con velocita' vecchia > 20): dopo 10 s non e' piu' «in pista»."""
        fisso = {"collegato": True, "velocita": 120.0, "pos_norm": 0.4, "giri_motore": 7000, "sterzo": 0.1, "gioco": "Le Mans Ultimate"}
        server._cache_breve.update(t=0.0)
        server._fermo.update(firma=None, da=0.0)
        with mock.patch.object(server._lettore, "stato", lambda: fisso):
            self.assertTrue(server.stato_breve()["in_pista"])
            server._cache_breve["t"] = 0.0
            server._fermo["da"] -= 11
            self.assertFalse(server.stato_breve()["in_pista"])
            server._cache_breve["t"] = 0.0
            fisso2 = dict(fisso, pos_norm=0.41)
        with mock.patch.object(server._lettore, "stato", lambda: fisso2):
            self.assertTrue(server.stato_breve()["in_pista"], "se riprende a muoversi e' di nuovo in pista")


class PrecaricaOrusLenta(unittest.TestCase):
    """La preparazione delle frasi di Orus e' lenta o bloccata: non deve toccare ne' il campionatore ne' l'invio dei giri."""

    def test_precarica_lenta_non_blocca_il_resto(self):
        from simapex import voce_orus
        libera = threading.Event()
        self.addCleanup(libera.set)
        with tempfile.TemporaryDirectory() as t:
            o = voce_orus.Orus(t, chiave=lambda: "k", chiama=lambda k, testo, tempo: (libera.wait(30), b"RIFFxxxx")[1])
            th = threading.Thread(target=o.precarica, args=(["Ultimo giro.", "Mancano 2 minuti."], 0.0), daemon=True)
            th.start()
            time.sleep(0.2)
            self.assertTrue(th.is_alive(), "la preparazione e' ferma ad aspettare internet")
            # intanto il weekend viene contato senza ritardi
            c = WeekendCompleto("test_prove_qualifica_gara_tutti_i_giri")
            c.setUp()
            try:
                t0 = time.time()
                giri = c.guida(weekend())
                self.assertEqual(c.per_sessione(giri), {0: 6, 1: 10, 2: 5})
                self.assertLess(time.time() - t0, 20)
            finally:
                c.doCleanups()
            libera.set()
            th.join(5)


if __name__ == "__main__":
    unittest.main()
