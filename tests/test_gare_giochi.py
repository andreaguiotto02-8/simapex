# -*- coding: utf-8 -*-
"""q18: gare online di Le Mans Ultimate e F1 25 (pagine INVENTATE con la stessa struttura di SimGrid)."""
import datetime
import tempfile
import unittest
from unittest import mock
from simapex import calendario as c, gare_giochi as g, giochi


def _blocco(quando, nome, num, sigla, org):
    return ('<div class="rounded-2 mb-2"><span><time datetime="%s">x</time></span><a class="fs-xs" href="/championships/%s">%s</a>'
            '<span class="text-uppercase"><span class="text-gray-400">%s</span><br /><a class="text-gray-400" href="/communities/x">%s</a></span></div>'
            % (quando, num, nome, sigla, org))


HTML = (_blocco("2026-12-16T19:30:00Z", "Lemur Multiclasse", 10, "LMU - PC", "Racing Club")
        + _blocco("2026-12-16T18:30:00Z", "Lega F1 Mercoledi", 20, "F1 2025 - Crossplay", "Lega Uno")
        + _blocco("2026-12-16T18:30:00Z", "Altro gioco", 30, "GT7 - PlayStation", "Boh")
        + _blocco("2026-12-17T20:00:00Z", "ACC Endurance GT3", 40, "ACC - PC", "ROMAGNOLI ESPORTS")
        + _blocco("2026-12-17T20:00:00Z", "LMU solo console", 50, "LMU - Xbox", "X"))

CAMPIONATO = ('<span class="badge badge-chunky"><i class="fa-solid fa-shield-halved fs-sm"></i>\n  Hypercar\n</span>'
              '<span class="badge badge-chunky"><i class="fa-solid fa-shield-halved fs-sm"></i> LMGT3</span>'
              '<div class="schedule-date"><span><time datetime="2026-12-16T19:30:00Z">16 Dec at 19:30</time></span></div>'
              '<div class="schedule-track">Spa-Francorchamps</div>'
              '<div class="schedule-date"><span><time datetime="2026-12-23T19:30:00Z">23 Dec at 19:30</time></span></div>'
              '<div class="schedule-track">Monza</div>')


class GareGiochi(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = self._t.name
        self.adesso = datetime.datetime(2026, 12, 15, 12, 0)

    def tearDown(self):
        self._t.cleanup()

    def test_parse_lmu_f1_e_acc_resta_com_era(self):
        ev = g.parse(HTML)
        self.assertEqual([e["gioco"] for e in ev], [giochi.LMU, giochi.F1, giochi.LMU])
        lmu = ev[0]
        self.assertEqual((lmu["quando"], lmu["id"], lmu["piattaforma"], lmu["organizzatore"]), ("2026-12-16 20:30", "10", "PC", "Racing Club"))
        self.assertEqual(len(c.parse(HTML)), 1)
        self.assertTrue(c.parse(HTML)[0]["nome"].startswith("ACC"))

    def test_filtra_per_gioco_e_solo_pc(self):
        ev = g.parse(HTML)
        self.assertEqual([e["id"] for e in g.filtra(ev, giochi.LMU, self.adesso)], ["10"])
        self.assertEqual([e["id"] for e in g.filtra(ev, giochi.F1, self.adesso)], ["20"])
        self.assertEqual(g.filtra(ev, giochi.LMU, datetime.datetime(2026, 12, 1)), [])

    def test_campionato_pista_e_classi(self):
        d = g.parse_campionato(CAMPIONATO)
        self.assertEqual(d["classi"], ["Hypercar", "LMGT3"])
        self.assertEqual(d["turni"]["2026-12-16T19:30"], "Spa-Francorchamps")

    def test_arricchisci_con_copia_e_senza_rete(self):
        ev = g.filtra(g.parse(HTML), giochi.LMU, self.adesso)
        chiamate = []

        def scarica(url):
            chiamate.append(url)
            return CAMPIONATO
        g.arricchisci(self.d, ev, ora=1000, scarica=scarica)
        self.assertEqual((ev[0]["pista"], ev[0]["classi"], len(chiamate)), ("Spa-Francorchamps", ["Hypercar", "LMGT3"], 1))
        g.arricchisci(self.d, ev, ora=2000, scarica=scarica)        # copia di un giorno: niente nuova richiesta
        self.assertEqual(len(chiamate), 1)

        def rotto(url):
            raise OSError("niente rete")
        ev2 = g.filtra(g.parse(HTML), giochi.LMU, self.adesso)
        g.arricchisci(self.d, ev2, ora=1000 + 3 * 86400, scarica=rotto)     # copia vecchia + niente rete: si usa la copia
        self.assertEqual(ev2[0]["pista"], "Spa-Francorchamps")

    def test_senza_rete_e_senza_copia_gara_senza_pista(self):
        ev = g.filtra(g.parse(HTML), giochi.F1, self.adesso)

        def rotto(url):
            raise OSError("niente rete")
        g.arricchisci(self.d, ev, ora=1000, scarica=rotto)
        self.assertEqual((ev[0]["pista"], ev[0]["classi"]), ("", []))

    def test_non_piu_di_dieci_pagine_per_volta(self):
        ev = [dict(gioco=giochi.LMU, id=str(i), link="u%d" % i, inizio_utc="2026-12-16T19:30:00") for i in range(25)]
        n = []
        g.arricchisci(self.d, ev, ora=1, scarica=lambda u: n.append(u) or CAMPIONATO)
        self.assertEqual(len(n), g.MAX_PAGINE_PER_VOLTA)

    def test_iscritto(self):
        ev = [{"id": "10"}, {"id": "20"}]
        g.segna_iscritto(self.d, "10", True)
        self.assertEqual([e["iscritto"] for e in g.con_iscrizione(self.d, ev)], [True, False])
        g.segna_iscritto(self.d, "10", False)
        self.assertEqual([e["iscritto"] for e in g.con_iscrizione(self.d, ev)], [False, False])

    def test_cache_calendario_tiene_anche_le_altre(self):
        class R:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self, n): return HTML.encode()
        with mock.patch.object(c.urllib.request, "urlopen", lambda *a, **k: R()):
            acc, altri, ok = c.eventi_tutti(self.d)
        self.assertTrue(ok)
        self.assertEqual((len(acc), len(altri)), (1, 3))

        def giu(*a, **k):
            raise OSError("giu")
        with mock.patch.object(c.urllib.request, "urlopen", giu):
            acc2, altri2, ok2 = c.eventi_tutti(self.d, forza=True)      # senza rete: ultima copia
            self.assertFalse(ok2)
            self.assertEqual((len(acc2), len(altri2)), (1, 3))
            self.assertEqual(len(c.eventi(self.d)[0]), 1)
