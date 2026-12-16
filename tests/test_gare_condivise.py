# -*- coding: utf-8 -*-
"""q22: gare SimGrid da link condiviso (pagine FINTE: nessuna rete)."""
import datetime
import os
import tempfile
import unittest
from simapex import consigli_gare, gare_condivise as g, gare_giochi, giochi


def pagina(turni=(("2027-01-05T20:15:00Z", "Imola (WEC)"), ("2027-01-12T20:15:00Z", "Spa-Francorchamps (WEC)")), nome="MBM LMGT3 Cup", gioco="Le Mans Ultimate"):
    cards = "".join(
        '<div class="schedule-card h-100"><div class="schedule-meta h-100"><div class="schedule-date"><span><time datetime="%s" data-local="time">x</time></span></div>'
        '<div class="schedule-track">%s</div><div class="schedule-sessions"><div class="col"><strong class="d-block">\n 10m\n</strong><span class="fs-xxs">P</span></div>'
        '<div class="col"><strong>15m</strong><span>Q</span></div><div class="col"><strong>60m</strong><span>R</span></div></div></div></div>' % (t, p) for t, p in turni)
    return ('<html><head><title>%s | SimGrid</title><script type="application/ld+json">{"@type":"SportsEvent","startDate":"%s","organizer":{"@type":"Organization","name":"Team Uno"}}</script></head><body>'
            '<h1 class="event-title text-white">%s</h1><a class="text-gray-100" href="/games/le-mans-ultimate-pc">%s</a>'
            '<span class="badge"><i class="fa-solid fa-shield-halved fs-sm"></i>\n LMGT3\n</span>%s'
            '<div id="offcanvasCarList"><ul><li class="pb-2 mb-2 d-flex">\n Ferrari 296 GT3\n <span class="badge">DLC</span></li><li class="pb-2 mb-2">Porsche 911 GT3 R</li></ul></div></body></html>'
            % (nome, turni[0][0] if turni else "", nome, gioco, cards))


class Link(unittest.TestCase):
    def test_link_giusto_anche_dentro_un_testo(self):
        r = g.riconosci(["Guarda la gara!", "https://www.thesimgrid.com/championships/30248?ref=app. Ciao", ""])
        self.assertEqual(r[:3], ("ok", "30248", "https://www.thesimgrid.com/championships/30248"))

    def test_pagina_generica_non_si_blocca_e_spiega(self):
        st, _, _, msg = g.riconosci(["https://thesimgrid.com/games/le-mans-ultimate-pc"])
        self.assertEqual(st, "generico")
        self.assertIn("singola gara", msg)

    def test_altro_sito_e_vuoto(self):
        self.assertEqual(g.riconosci(["https://example.com/championships/1"])[0], "altro")
        self.assertEqual(g.riconosci(["", None])[0], "vuoto")
        self.assertEqual(g.riconosci(["https://thesimgrid.com.evil.it/championships/1"])[0], "altro")


class Pagina(unittest.TestCase):
    def test_legge_tutto(self):
        p = g.parse_pagina(pagina())
        self.assertEqual((p["nome"], p["gioco"], p["sigla"], p["organizzatore"]), ("MBM LMGT3 Cup", giochi.LMU, "LMU", "Team Uno"))
        self.assertEqual(p["classi"], ["LMGT3"])
        self.assertEqual(p["auto"], ["Ferrari 296 GT3", "Porsche 911 GT3 R"])
        self.assertEqual([(t["inizio_utc"], t["pista"]) for t in p["turni"]], [("2027-01-05T20:15:00", "Imola (WEC)"), ("2027-01-12T20:15:00", "Spa-Francorchamps (WEC)")])
        self.assertEqual([s["tipo"] + s["durata"] for s in p["turni"][0]["sessioni"]], ["Prove10m", "Qualifica15m", "Gara60m"])

    def test_pagina_senza_date_o_strana(self):
        self.assertIsNone(g.parse_pagina("<html><body>niente</body></html>"))
        self.assertIsNone(g.parse_pagina(""))


class Archivio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_aggiungi_segna_iscritto_e_ora_italiana(self):
        r = g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1, scarica=lambda u: pagina())
        self.assertTrue(r["ok"])
        self.assertEqual((r["nome"], r["gare"]), ("MBM LMGT3 Cup", 2))
        self.assertIn("77", gare_giochi.iscritti(self.c))
        e = g.gare(self.c, adesso=datetime.datetime(2027, 1, 1))
        self.assertEqual([x["quando"] for x in e], ["2027-01-05 21:15", "2027-01-12 21:15"])      # inverno: UTC+1
        self.assertTrue(all(x["iscritto"] and x["simgrid"] and x["gioco"] == giochi.LMU for x in e))
        self.assertEqual(e[0]["pista"], "Imola (WEC)")
        self.assertEqual(e[0]["durata_min"], 95)
        self.assertIn("gara 1 di 2", e[0]["nome"])

    def test_link_che_non_si_legge_lo_dice_chiaro(self):
        def rotto(u):
            raise OSError("rete")
        r = g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/5"], scarica=rotto)
        self.assertFalse(r["ok"])
        self.assertIn("internet", r["errore"])
        r = g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/5"], scarica=lambda u: "<html>boh</html>")
        self.assertFalse(r["ok"])
        self.assertIn("date", r["errore"])
        r = g.aggiungi(self.c, ["https://www.thesimgrid.com/games/lmu"], scarica=rotto)
        self.assertIn("singola gara", r["errore"])
        self.assertEqual(g.gare(self.c), [])

    def test_niente_doppioni_con_elenco_pubblico_e_stesso_link(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1, scarica=lambda u: pagina())
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=2, scarica=lambda u: pagina())
        mie = g.gare(self.c, adesso=datetime.datetime(2027, 1, 1))
        self.assertEqual(len(mie), 2)
        pub = [{"id": "77", "gioco": giochi.LMU, "inizio_utc": "2027-01-05T20:15:00", "nome": "MBM", "etichetta": "fattibile"},
               {"id": "78", "gioco": giochi.LMU, "inizio_utc": "2027-01-06T20:15:00", "nome": "Altra"}]
        u = g.unisci(pub, mie)
        self.assertEqual([e["id"] for e in u], ["sgc77-1", "sgc77-2", "78"])

    def test_aggiornamento_leggero_orari_cambiati(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1000, scarica=lambda u: pagina())
        chiamate = []

        def nuova(u):
            chiamate.append(u)
            return pagina(turni=(("2027-01-05T19:00:00Z", "Imola (WEC)"), ("2027-01-12T20:15:00Z", "Spa-Francorchamps (WEC)")))
        ora = datetime.datetime(2026, 12, 15, 12).replace(tzinfo=datetime.timezone.utc).timestamp()
        self.assertEqual(g.aggiorna(self.c, ora=1000 + 60, scarica=nuova), [])      # troppo presto: nessuna richiesta
        self.assertEqual(chiamate, [])
        self.assertEqual(g.aggiorna(self.c, ora=1000 + 7 * 3600, scarica=nuova), ["MBM LMGT3 Cup"])
        self.assertEqual(len(chiamate), 1)
        e = g.gare(self.c, adesso=datetime.datetime(2027, 1, 1))
        self.assertEqual(e[0]["quando"], "2027-01-05 20:00")

    def test_errore_di_rete_tiene_la_copia(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1000, scarica=lambda u: pagina())

        def rotto(u):
            raise OSError("rete")
        g.aggiorna(self.c, ora=1000 + 7 * 3600, scarica=rotto)
        self.assertEqual(len(g.gare(self.c, adesso=datetime.datetime(2027, 1, 1))), 2)

    def test_finito_si_dimentica_dopo_due_settimane(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1000, scarica=lambda u: pagina())
        ora = datetime.datetime(2027, 2, 15).replace(tzinfo=datetime.timezone.utc).timestamp()
        g.aggiorna(self.c, ora=ora, scarica=lambda u: self.fail("non deve leggere"))
        self.assertEqual(g._carica(self.c)["campionati"], {})

    def test_togli(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1, scarica=lambda u: pagina())
        g.togli(self.c, "77")
        self.assertEqual(g.gare(self.c), [])
        self.assertNotIn("77", gare_giochi.iscritti(self.c))

    def test_voci_per_il_calendario(self):
        g.aggiungi(self.c, ["https://www.thesimgrid.com/championships/77"], ora=1, scarica=lambda u: pagina())
        v = g.come_voci(g.gare(self.c, adesso=datetime.datetime(2027, 1, 1)))
        self.assertEqual((v[0]["quando"], v[0]["tipo"], v[0]["gioco"], v[0]["sola_lettura"]), ("2027-01-05 21:15", "simgrid", giochi.LMU, True))
        self.assertIn("Imola", v[0]["titolo"])
        self.assertEqual(v[0]["inizio_utc"], "2027-01-05T20:15:00")


class Consigli(unittest.TestCase):
    ADESSO = datetime.datetime(2026, 12, 15, 12)
    GIRI = [{"gioco": giochi.LMU, "auto": "lmu_ferrari", "pista": "lmu_spa", "classe": "LMGT3"}] * 40

    def gara(self, **k):
        d = {"id": "1", "gioco": giochi.LMU, "inizio_utc": "2026-12-17T20:00:00", "nome": "Gara", "pista": "Spa-Francorchamps (WEC)", "classi": ["LMGT3"],
             "etichetta": "fattibile", "iscritto": False, "italiana": False}
        d.update(k)
        return d

    def test_propone_quella_adatta_con_motivi(self):
        c = consigli_gare.consiglia([self.gara()], self.GIRI, self.ADESSO)
        self.assertEqual(len(c), 1)
        self.assertTrue(c[0]["molto"])
        self.assertIn("pista che conosci", c[0]["motivo"])

    def test_non_propone_cio_che_non_va(self):
        non = [self.gara(id="2", gioco=giochi.ACC), self.gara(id="3", etichetta="fuori orario"), self.gara(id="4", iscritto=True),
               self.gara(id="5", etichetta="tosta"), self.gara(id="6", inizio_utc="2026-12-10T20:00:00"),
               self.gara(id="7", inizio_utc="2026-12-15T20:00:00")]      # stasera: non fa in tempo a iscriversi
        self.assertEqual(consigli_gare.consiglia(non, self.GIRI, self.ADESSO), [])
        self.assertEqual(consigli_gare.consiglia([self.gara()], [], self.ADESSO), [])      # senza giri non so cosa gli piace

    def test_al_massimo_tre_dalla_piu_adatta(self):
        gare = [self.gara(id=str(i), pista="Monza" if i < 3 else "Spa-Francorchamps (WEC)") for i in range(6)]
        c = consigli_gare.consiglia(gare, self.GIRI, self.ADESSO)
        self.assertEqual(len(c), 3)
        self.assertTrue(all(x["pista"].startswith("Spa") for x in c))


if __name__ == "__main__":
    unittest.main()
