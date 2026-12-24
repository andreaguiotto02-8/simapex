# -*- coding: utf-8 -*-
"""e04 (24/12/2026): l'app online si aggancia da sola al PC (collegamento diretto), le chiamate passano dal canale,
muoversi nell'app non cambia la schermata del PC (a01), «Mostra sul PC» e' un comando esplicito."""
import os
import re
import unittest
from unittest import mock

from simapex import collegamento_diretto as cd
from simapex import server

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


class TestRichiestePc(unittest.TestCase):
    def _c(self, gestisci=None):
        return cd.CollegamentoDiretto("k", lambda: {}, gestisci=gestisci)

    def test_percorsi_non_api_rifiutati(self):
        c = self._c(lambda r: {"c": 200, "t": "x"})
        for u in ("/etc/passwd", "http://altro/api/m/ping", "/api/../x", "api/m/ping", "/api/" + "a" * 500, None, 5):
            self.assertEqual(c._esegui({"m": "GET", "u": u, "b": None})["c"], 400, u)

    def test_metodi_e_misura(self):
        c = self._c(lambda r: {"c": 200, "t": "{}"})
        self.assertEqual(c._esegui({"m": "DELETE", "u": "/api/m/ping"})["c"], 400)
        self.assertEqual(c._esegui({"m": "POST", "u": "/api/m/vista", "b": "x" * (cd.MAX_RICHIESTA + 1)})["c"], 413)
        self.assertEqual(c._esegui({"m": "POST", "u": "/api/m/vista", "b": "{}"})["c"], 200)

    def test_senza_gestore_non_risponde(self):
        self.assertIsNone(self._c().gestisci)

    def test_flussi_lunghi_non_passano(self):
        r = server._richiesta_diretta({"m": "GET", "u": "/api/m/eventi", "b": None})
        self.assertEqual(r["c"], 400)

    def test_passa_dalla_porta_del_telefono_con_la_chiave(self):
        visti = {}

        class Fin:
            status = 200

            def read(self):
                return b'{"ok":true}'

        class Conn:
            def __init__(s, host, porta, timeout=0):
                visti["dove"] = (host, porta)

            def request(s, m, u, body=None, headers=None):
                visti["req"] = (m, u, body, headers)

            def getresponse(s):
                return Fin()

            def close(s):
                pass
        with mock.patch("http.client.HTTPConnection", Conn), mock.patch.object(server, "chiave_rete", return_value="CHIAVE"):
            r = server._richiesta_diretta({"m": "POST", "u": "/api/m/tasto", "b": '{"codice":"muto"}'})
        self.assertEqual(r, {"c": 200, "t": '{"ok":true}'})
        self.assertEqual(visti["dove"][0], "127.0.0.1")
        self.assertEqual(visti["req"][3]["X-Simapex"], "CHIAVE")

    def test_stato_diretto_e_leggero(self):
        with mock.patch.object(server, "stato_breve", return_value={"collegato": False}) as sb:
            d = server._stato_diretto()
        self.assertEqual(d["stato"], {"collegato": False})
        self.assertEqual(sb.call_count, 1)

    def test_parte_e_si_ferma_con_la_rete(self):
        t = leggi("simapex", "server.py")
        i = t.index("def avvia_rete")
        self.assertIn("avvia_diretto()", t[i:i + 1500])
        self.assertIn("ferma_diretto()", t[t.index("def ferma_rete"):t.index("def ferma_rete") + 200])


class TestApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = leggi("telefono", "index.html")
        cls.d = leggi("telefono", "diretto.js")
        cls.sw = leggi("telefono", "sw.js")

    def test_si_aggancia_da_sola(self):
        self.assertIn('<script src="diretto.js"></script>', self.h)
        self.assertIn("function linkAvvia()", self.h)
        self.assertIn(" linkAvvia();", self.h)
        self.assertIn("inPausa:()=>document.hidden||fuoriCasa()", self.h)       # fuori casa niente tentativi
        self.assertIn("./diretto.js", self.sw)

    def test_api_passa_dal_canale(self):
        i = self.h.index("async function api(")
        self.assertIn("LINK.c.chiama(", self.h[i:i + 700])
        self.assertIn("let SUL_PC=PAGINA_PC", self.h)
        self.assertIn("function linkGiu()", self.h)

    def test_niente_flusso_eventi_dalla_pagina_online(self):
        self.assertIn("setInterval(()=>{if(PAGINA_PC&&CHIAVE", self.h)
        self.assertNotIn("fetch('/api/", self.h)

    def test_a01_navigare_non_cambia_il_pc(self):
        self.assertNotIn("sx_segui", self.h)
        self.assertNotIn("data-segui", self.h)
        self.assertNotIn("SUL_PC_SCHERMO[s])comanda", self.h)
        self.assertNotIn("cruscotto:!segui", self.h)
        i = self.h.index("document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button[data-mpc]')")
        self.assertIn("comanda({schermo:b.dataset.mpc", self.h[i:i + 400])       # l'unico modo: il comando esplicito

    def test_comanda_il_pc_non_e_piu_un_menu(self):
        self.assertIn("comanda:'Ingegnere'", self.h)
        self.assertNotIn("<span>Comanda il PC<small", self.h)

    def test_canale_ha_le_chiamate(self):
        for p in ("chiama: function", "aperto: function", "inPausa", "fallisci('collegamento chiuso')", "d.r !== undefined"):
            self.assertIn(p, self.d)

    def test_menu_a_quattro_voci_resta(self):
        self.assertIn("const PRINC=['pista','sessione','calendario','setupbox']", self.h)


class ProvaCondividiCollegata(unittest.TestCase):
    """e05: «Condividi» con l'app collegata: la gara va al PC dal canale diretto (ntfy.sh blocca le pagine web)."""

    def test_coda_gare_va_dal_canale(self):
        import os
        html = open(os.path.join(os.path.dirname(__file__), "..", "telefono", "index.html"), encoding="utf-8").read()
        i = html.index("async function gcInviaCoda()")
        corpo = html[i:i + 1800]
        self.assertIn("LINK.su&&!PAGINA_PC", corpo)
        self.assertIn("/api/gara-link", corpo)
        self.assertIn("Mi collego al PC", corpo)
        self.assertIn("setTimeout(()=>{try{gcInviaCoda()}catch(e){}},300)", html)
