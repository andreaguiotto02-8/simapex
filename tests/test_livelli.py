# -*- coding: utf-8 -*-
"""q17: livello rispetto ai tempi della community (foglio pubblico di terzi): lettura, abbinamento sicuro, aggiornamento settimanale."""
import os
import tempfile
import unittest
from unittest import mock

from simapex import livelli

def _t(ms):
    return "%d:%05.2f" % (ms // 60000, (ms % 60000) / 1000.0)


def _csv(righe):
    import csv
    import io
    o = io.StringIO()
    csv.writer(o, lineterminator="\n").writerows(righe)
    return o.getvalue()


def _foglio_tempi():
    """Foglio INVENTATO con la stessa forma di quello vero (nessun dato di terzi nei file di prova)."""
    r = [["", "You can contact me"], ["", "Last updated: 2026.01.01. 12:00 CET"], [], [],
         ["", "", "", "", "L M G T 3"], [],
         ["", "", "", "", "Alien", "Competitive", "Good", "", "Midpack", "", "Tail-ender", "Offline"],
         ["", "Track", "Patch", "Class avgW", "~100%", "101%", "102%", "103%", "104%", "105%", "106%", "107%", "Fastest car", "Laptime", "Best/Avg"]]
    for cl, base in (("LMGT3", {"Imola": 100000, "Monza": 105000, "Fuji (chicane)": 98000, "Fuji (classic)": 90000}),
                     ("LMH", {"Imola": 90000, "Monza": 94000})):
        for pista, hot in base.items():
            al = int(hot * 1.005)
            t = [_t(int(al * (1 + k / 100.0))) for k in range(8)]
            r.append([pista + cl, pista, "1.4+", _t(hot)] + t + ["Auto finta", _t(hot), "-0.2%", _t(hot), cl, "9"])
    return _csv(r)


def _foglio_auto():
    return _csv([["Last updated: 2026.01.01. 12:00 CET"], ["", "", "", "", "", "", "", "1.4+", "1.4+"],
                 ["LMGT3", "AVG", "SUM", "Max", "", "", "", "Imola", "Monza", "Fuji (chicane)", "Car"],
                 ["Auto Uno", "100.00%", "", "", "", "", "", "1:39.90", "1:44.80"], ["Auto Due", "100.10%", "", "", "", "", "", "1:40.10", ""],
                 ["", ""]])


TEMPI, AUTO = _foglio_tempi(), _foglio_auto()


def _scarica_finto(gid):
    if gid == livelli.GID_TEMPI:
        return TEMPI
    if gid == livelli.GID_AUTO["LMGT3"]:
        return AUTO
    return ""       # le altre schede car% senza auto: non deve rompere niente


class Lettura(unittest.TestCase):
    def test_fasce_con_le_parole_del_foglio(self):
        t = livelli.leggi_tempi(TEMPI)
        self.assertEqual([f["nome"] for f in t["fasce"]], ["Alien", "Competitive", "Good", "Midpack", "Tail-ender", "Offline"])
        self.assertEqual([(f["da"], f["a"]) for f in t["fasce"]], [(100, 100), (101, 101), (102, 103), (104, 105), (106, 106), (107, 107)])
        self.assertEqual(t["pct"], [100, 101, 102, 103, 104, 105, 106, 107])
        self.assertEqual(livelli.data_foglio("\n,Last updated: 2026.12.13. 21:32 CET,,"), "2026.12.13. 21:32 CET")

    def test_tempi_per_classe_e_pista(self):
        t = livelli.leggi_tempi(TEMPI)["classi"]
        self.assertEqual(t["LMGT3"]["Imola"]["t"][0], livelli.tempo_ms("1:40.50"))
        self.assertIn("Monza", t["LMH"])
        self.assertEqual(sorted(t["LMGT3"]["Imola"]["t"]), t["LMGT3"]["Imola"]["t"])

    def test_scheda_non_riconosciuta(self):
        self.assertIsNone(livelli.leggi_tempi("a,b,c\n1,2,3\n"))
        self.assertIsNone(livelli.leggi_tempi(""))

    def test_auto_della_classe(self):
        a = livelli.leggi_auto(AUTO)
        self.assertEqual(a["Imola"][0], ["Auto Uno", livelli.tempo_ms("1:39.90")])
        self.assertEqual(len(a["Monza"]), 1)


class Abbinamento(unittest.TestCase):
    def test_piste_sicure(self):
        P = livelli.pista_foglio
        self.assertEqual(P("lmu_autodromo_enzo_e_dino_ferrari"), "Imola")
        self.assertEqual(P("lmu_autodromo_nazionale_monza"), "Monza")
        self.assertEqual(P("lmu_autodromo_nazionale_monza_curva_grande"), "Monza (curvagrande)")
        self.assertEqual(P("lmu_fuji_speedway"), "Fuji (chicane)")
        self.assertEqual(P("lmu_fuji_speedway_classic"), "Fuji (classic)")
        self.assertEqual(P("lmu_circuit_de_la_sarthe"), "Circuit de la Sarthe")
        self.assertEqual(P("lmu_bahrain_international_circuit"), "Bahrain (wec)")
        self.assertEqual(P("lmu_bahrain_international_circuit_endurance"), "Bahrain (endurance)")

    def test_tracciato_incerto_niente(self):
        P = livelli.pista_foglio
        self.assertIsNone(P("lmu_monza_chicane_nuova"))          # parola di tracciato che nessuna regola spiega
        self.assertIsNone(P("lmu_imola_reverse"))
        self.assertIsNone(P("lmu_pista_mai_vista"))
        self.assertIsNone(P(""))
        self.assertIsNone(P(None))

    def test_classi(self):
        C = livelli.classe_foglio
        self.assertEqual(C("Hypercar", "lmu_ferrari_499p"), "LMH")
        self.assertEqual(C("LMGT3", "lmu_ferrari_296_lmgt3_evo"), "LMGT3")
        self.assertEqual(C("LMP2", "lmu_oreca_07_elms"), "LMP2elms")
        self.assertIsNone(C("LMP2", "lmu_oreca_07"))              # elms o wec non si capisce: niente
        self.assertIsNone(C("Altre", "x"))
        self.assertIsNone(C("", "x"))


class Livello(unittest.TestCase):
    def setUp(self):
        t = livelli.leggi_tempi(TEMPI)
        self.d = {"fasce": t["fasce"], "pct": t["pct"], "classi": t["classi"]}
        self.al = self.d["classi"]["LMGT3"]["Imola"]["t"][0]

    def liv(self, ms, **k):
        return livelli.calcola(self.d, k.get("pista", "lmu_autodromo_enzo_e_dino_ferrari"), k.get("classe", "LMGT3"), "lmu_x", ms)

    def test_fasce_e_percentuale(self):
        self.assertEqual(self.liv(self.al)["sigla"], "Alien")
        self.assertEqual(self.liv(int(self.al * 0.99))["sigla"], "Alien")          # piu' veloce di Alien: resta Alien
        self.assertEqual(self.liv(int(self.al * 1.015)), {"pct": 101.5, "sigla": "Competitive"})
        self.assertEqual(self.liv(int(self.al * 1.025))["sigla"], "Good")
        self.assertEqual(self.liv(int(self.al * 1.035))["sigla"], "Good")          # 103% e' ancora Good (cella unita del foglio)
        self.assertEqual(self.liv(int(self.al * 1.045))["sigla"], "Midpack")
        self.assertEqual(self.liv(int(self.al * 1.061))["sigla"], "Tail-ender")
        self.assertEqual(self.liv(int(self.al * 1.2))["sigla"], "Offline")
        self.assertEqual(livelli.testo_livello({"pct": 105.2, "sigla": "Midpack"}), "105,2% · Midpack")

    def test_senza_corrispondenza_sicura_niente(self):
        self.assertIsNone(self.liv(self.al, pista="lmu_pista_mai_vista"))
        self.assertIsNone(self.liv(self.al, classe="Altre"))
        self.assertIsNone(self.liv(None))
        self.assertIsNone(self.liv(0))
        self.assertIsNone(livelli.calcola({}, "lmu_imola", "LMGT3", "x", 100000))


class Aggiornamento(unittest.TestCase):
    def test_scarica_poi_una_volta_a_settimana_e_solo_se_cambia(self):
        chiamate = []

        def sc(gid):
            chiamate.append(gid)
            return _scarica_finto(gid)
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(livelli.aggiorna(t, ora=1000, scarica=sc), "aggiornato")
            d = livelli.carica(t)
            self.assertEqual(d["foglio"], "2026.01.01. 12:00 CET")
            self.assertEqual(d["classi"]["LMGT3"]["Imola"]["auto"][0][0], "Auto Uno")
            n = len(chiamate)
            self.assertEqual(livelli.aggiorna(t, ora=1000 + 3 * 86400, scarica=sc), "recente")      # prima di una settimana: nessuna rete
            self.assertEqual(len(chiamate), n)
            self.assertEqual(livelli.aggiorna(t, ora=1000 + 8 * 86400, scarica=sc), "invariato")      # una sola scheda controllata
            self.assertEqual(len(chiamate), n + 1)
            self.assertEqual(livelli.carica(t)["controllo"], 1000 + 8 * 86400)

    def test_se_il_foglio_non_si_scarica_resta_la_copia(self):
        def rotto(gid):
            raise OSError("niente rete")
        with tempfile.TemporaryDirectory() as t:
            livelli.aggiorna(t, ora=1000, scarica=_scarica_finto)
            prima = livelli.carica(t)["classi"]
            self.assertEqual(livelli.aggiorna(t, ora=1000 + 9 * 86400, scarica=rotto), "errore")
            self.assertEqual(livelli.carica(t)["classi"], prima)
            self.assertEqual(livelli.aggiorna(t, ora=1000 + 9 * 86400 + 60, scarica=rotto), "recente")     # non martella la rete
            self.assertTrue(livelli.livello(t, "lmu_autodromo_enzo_e_dino_ferrari", "LMGT3", "x", 110000))

    def test_primo_scaricamento_fallito_non_blocca_niente(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(livelli.aggiorna(t, ora=5, scarica=lambda g: (_ for _ in ()).throw(OSError("no"))), "errore")
            self.assertEqual(livelli.carica(t), {})
            self.assertIsNone(livelli.livello(t, "lmu_autodromo_enzo_e_dino_ferrari", "LMGT3", "x", 110000))
            self.assertTrue(livelli.per_schermo(t)["vuoto"])


class Invio(unittest.TestCase):
    def test_la_copia_va_online_una_volta_sola_per_aggiornamento(self):
        from simapex import server
        with tempfile.TemporaryDirectory() as t:
            livelli.aggiorna(t, ora=1000, scarica=_scarica_finto)
            with mock.patch.object(server, "cartella_dati", lambda: t), mock.patch.object(server.invio, "carica_file") as cf:
                st = {}
                imp = {"gh_token": "x", "gh_repo": "r"}
                server._invio_livelli(imp, st)
                server._invio_livelli(imp, st)
                self.assertEqual(cf.call_count, 1)
                self.assertEqual(cf.call_args[0][2], "pc/community_lmu.json")
                self.assertIn("Alien", cf.call_args[0][3])

    def test_senza_copia_non_manda_niente(self):
        from simapex import server
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.object(server, "cartella_dati", lambda: t), mock.patch.object(server.invio, "carica_file") as cf:
                server._invio_livelli({"gh_token": "x"}, {})
                cf.assert_not_called()

    def test_telefono_e_sessioni_mostrano_il_livello_solo_in_lmu(self):
        from simapex import telefono
        with tempfile.TemporaryDirectory() as t:
            livelli.aggiorna(t, ora=1000, scarica=_scarica_finto)
            g = lambda auto, pista, gioco, classe: [{"ts": 1797000000 + i, "tempo_ms": 107641, "auto": auto, "pista": pista, "gioco": gioco, "classe": classe, "sess": 0} for i in range(3)]
            d = telefono.costruisci(t, g("lmu_ferrari_296_lmgt3", "lmu_autodromo_enzo_e_dino_ferrari", "Le Mans Ultimate", "LMGT3")
                                    + g("ferrari_296_gt3", "imola", "ACC", "GT3"), "0")
            per = {p["gioco"]: p for p in d["piste"]}
            self.assertEqual(per["Le Mans Ultimate"]["livello"], {"pct": 107.1, "sigla": "Offline"})
            self.assertNotIn("livello", per["ACC"])


if __name__ == "__main__":
    unittest.main()
