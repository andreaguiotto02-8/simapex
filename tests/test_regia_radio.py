# -*- coding: utf-8 -*-
"""r01: la regia della radio decide da sola se e quando dire un avviso (frenata, curva, giro, ripetizioni, 3 livelli)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simapex import regia_radio as R

RETT = {"velocita": 200, "freno": 0.0, "sterzo": 0.01, "giri_completati": 1, "sessione": 2}


def ev(p=4, chiave="k", testo="Davanti a meno di un secondo.", **k):
    d = {"tipo": chiave, "priorita": p, "testo": testo, "chiave": chiave}
    d.update(k)
    return d


def regia(livello="coach"):
    return R.Regia(livello=livello, ora=lambda: 0.0)


def dice(r, st, t):
    """Chiama tick() per un paio di secondi di rettilineo e ritorna il primo avviso detto."""
    for i in range(6):
        e = r.tick(st, t + i * 0.3)
        if e:
            return e
    return None


class Momento(unittest.TestCase):
    def test_rettilineo_parla(self):
        r = regia()
        self.assertTrue(r.proponi(ev(), 100.0))
        e = dice(r, RETT, 100.0)
        self.assertIsNotNone(e)
        self.assertEqual(r.msg["testo"], e["testo"])

    def test_mai_mentre_frena(self):
        r = regia()
        r.proponi(ev(), 100.0)
        for i in range(10):
            self.assertIsNone(r.tick(dict(RETT, freno=0.4), 100.0 + i))
        self.assertIsNotNone(dice(r, RETT, 110.0 - 11))   # ancora in tempo (scade dopo 20 s)

    def test_mai_in_curva(self):
        r = regia()
        r.proponi(ev(), 100.0)
        for i in range(10):
            self.assertIsNone(r.tick(dict(RETT, sterzo=0.4), 100.0 + i))
        self.assertIsNotNone(dice(r, RETT, 112.0))         # esce dalla curva: parla

    def test_freno_5_per_cento_limite(self):
        r = regia()
        r.proponi(ev(), 100.0)
        self.assertIsNone(r.tick(dict(RETT, freno=0.06), 100.0))
        self.assertIsNotNone(dice(r, dict(RETT, freno=0.05), 101.0))

    def test_staccata_vicina_aspetta(self):
        r = regia()
        r.proponi(ev(), 100.0)
        st = dict(RETT, pos_norm=0.10, staccate={"pos": [0.11], "lung": 5000})   # 50 m = 0,9 s a 200 km/h
        for i in range(5):
            self.assertIsNone(r.tick(st, 100.0 + i * 0.3))

    def test_scade_dopo_20_secondi(self):
        r = regia()
        r.proponi(ev(), 100.0)
        for i in range(25):
            self.assertIsNone(r.tick(dict(RETT, freno=0.5), 100.0 + i))
        self.assertIsNone(dice(r, RETT, 130.0))
        self.assertEqual(r.stato()["in_coda"], 0)
        self.assertGreaterEqual(r.motivi.get("scaduto", 0), 1)

    def test_k03_da_fermo_o_ai_box_gli_avvisi_spontanei_tacciono(self):
        r = regia()
        r.proponi(ev(), 100.0)
        self.assertIsNone(r.tick({"velocita": 0, "freno": 0.0, "in_box": True, "giri_completati": 1}, 100.0))
        self.assertIsNone(r.tick({"velocita": 0, "freno": 0.0, "giri_completati": 1}, 101.0))

    def test_k03_la_risposta_a_otto_parla_anche_da_fermo(self):
        r = regia()
        r.proponi(ev(4, "risposta", "Gomme a 80 gradi.", richiesto=True), 100.0)
        self.assertIsNotNone(r.tick({"velocita": 0, "freno": 0.9, "in_box": True, "giri_completati": 1}, 100.0))

    def test_k03_rettilineo_solo_a_velocita_alta(self):
        r = regia()
        r.proponi(ev(), 100.0)
        for i in range(6):
            self.assertIsNone(r.tick(dict(RETT, velocita=60), 100.0 + i * 0.4))      # sterzo dritto ma lento: non è un rettilineo
        self.assertIsNotNone(dice(r, dict(RETT, velocita=100), 103.0))

    def test_k03_sterzo_quasi_dritto(self):
        r = regia()
        r.proponi(ev(), 100.0)
        for i in range(6):
            self.assertIsNone(r.tick(dict(RETT, sterzo=0.08), 100.0 + i * 0.4))
        self.assertIsNotNone(dice(r, dict(RETT, sterzo=0.05), 103.0))

    def test_bandiera_subito_anche_in_curva(self):
        r = regia()
        self.assertTrue(r.proponi(ev(1, "spot", "Macchina a destra.", subito=True), 100.0))
        self.assertEqual(r.msg["testo"], "Macchina a destra.")      # subito, senza aspettare il rettilineo
        self.assertEqual(r.stato()["in_coda"], 0)

    def test_bandiera_senza_subito_aspetta(self):
        r = regia()
        r.proponi(ev(1, "bg", "Bandiera gialla."), 100.0)
        self.assertIsNone(r.tick(dict(RETT, sterzo=0.5), 100.0))


class UnoPerGiro(unittest.TestCase):
    def test_un_solo_avviso_per_giro(self):
        r = regia()
        r.proponi(ev(4, "a", "Davanti a meno di un secondo."), 100.0)
        self.assertIsNotNone(dice(r, RETT, 100.0))
        r.proponi(ev(4, "b", "Dietro a meno di un secondo."), 110.0)
        self.assertIsNone(dice(r, RETT, 110.0))              # stesso giro: no
        e = dice(r, dict(RETT, giri_completati=2), 111.0)    # giro nuovo: sì (non scaduto)
        self.assertIsNotNone(e)

    def test_priorita_1_fuori_dal_limite(self):
        r = regia()
        r.proponi(ev(4, "a"), 100.0)
        dice(r, RETT, 100.0)
        r.proponi(ev(1, "bg", "Bandiera gialla: rallenta."), 105.0)
        self.assertEqual(dice(r, RETT, 105.0)["chiave"], "bg")

    def test_vince_la_priorita_piu_alta(self):
        r = regia()
        r.proponi(ev(4, "c", "Frena più tardi."), 100.0)
        r.proponi(ev(2, "carb2", "Benzina per un giro: box adesso.", ko=True), 100.0)
        self.assertEqual(dice(r, RETT, 100.0)["chiave"], "carb2")

    def test_risposta_al_pilota_senza_limite(self):
        r = regia()
        r.proponi(ev(4, "a"), 100.0)
        dice(r, RETT, 100.0)
        r.proponi(ev(6, "risposta", "Gomme a 80 gradi.", richiesto=True), 120.0)
        self.assertIsNotNone(dice(r, RETT, 120.0))


class Ripetizioni(unittest.TestCase):
    def test_stessa_chiave_stesso_dato_mai_due_volte(self):
        r = regia()
        self.assertTrue(r.proponi(ev(2, "carb1", "Benzina per 3 giri.", valore=3, ko=True), 100.0))
        dice(r, RETT, 100.0)
        self.assertFalse(r.proponi(ev(2, "carb1", "Benzina per 3 giri.", valore=3, ko=True), 130.0))
        self.assertTrue(r.proponi(ev(2, "carb1", "Benzina per 2 giri.", valore=2, ko=True), 131.0))   # il dato è cambiato

    def test_stessa_chiave_in_coda_resta_l_ultima(self):
        r = regia()
        r.proponi(ev(4, "k", "Uno.", valore=1), 100.0)
        r.proponi(ev(4, "k", "Due.", valore=2), 101.0)
        self.assertEqual(r.stato()["in_coda"], 1)
        self.assertEqual(dice(r, RETT, 101.0)["testo"], "Due.")


class Testi(unittest.TestCase):
    def test_massimo_8_parole_da_soli(self):
        t = "Gomme al 80 per cento a fine gara: apri il gas più piano nelle uscite lente e frena meno forte sul finale"
        r = regia()
        r.proponi(ev(4, "k", t), 100.0)
        e = dice(r, RETT, 100.0)
        self.assertLessEqual(len(e["testo"].split()), 8)
        self.assertLessEqual(len(R.accorcia(t, 12).split()), 12)

    def test_risposta_a_otto_fino_a_12_parole(self):
        t = "Gomme a 80 gradi davanti e 85 dietro, pressioni giuste, usura bassa, tutto in ordine per ora"
        r = regia()
        r.proponi(ev(4, "r", t, richiesto=True), 100.0)
        e = dice(r, RETT, 100.0)
        self.assertGreater(len(e["testo"].split()), 8)
        self.assertLessEqual(len(e["testo"].split()), 12)

    def test_testo_corto_resta_uguale(self):
        self.assertEqual(R.accorcia("Bandiera gialla: rallenta."), "Bandiera gialla: rallenta.")


class Livelli(unittest.TestCase):
    def _esiti(self, livello, **extra):
        r = regia(livello)
        return [r.proponi(ev(p, "k%d" % p, "Avviso %d." % p, **(extra if p in (2, 5) else {})), 100.0) for p in range(1, 7)]

    def test_muto(self):
        self.assertEqual(self._esiti("muto"), [True, False, False, False, False, False])

    def test_muto_benzina_solo_se_finisce_prima(self):
        self.assertEqual(self._esiti("muto", ko=True), [True, True, False, False, False, False])

    def test_essenziale(self):
        self.assertEqual(self._esiti("essenziale"), [True, True, True, True, False, False])

    def test_essenziale_tempo_giro_solo_se_migliore(self):
        self.assertEqual(self._esiti("essenziale", migliore=True), [True, True, True, True, True, False])

    def test_k03_coach_come_essenziale_e_senza_consigli_di_guida(self):
        self.assertEqual(self._esiti("coach"), self._esiti("essenziale"))
        self.assertEqual(self._esiti("coach")[5], False)      # priorità 6 = consigli di guida: non esistono più

    def test_predefinito_essenziale(self):
        self.assertEqual(R.Regia().livello, "essenziale")

    def test_mappa_vecchi_livelli(self):
        r = R.Regia()
        for vecchio, nuovo in (("meno", "essenziale"), ("normale", "essenziale"), ("piu", "coach")):
            r.imposta_da_tutor(vecchio)
            self.assertEqual(r.livello, nuovo)
        self.assertFalse(r.imposta_livello("urlo"))

    def test_livello_ricordato(self):
        visti = []
        r = R.Regia(salva=visti.append)
        r.imposta_livello("muto")
        self.assertEqual(visti, ["muto"])

    def test_passare_a_muto_svuota_la_coda(self):
        r = regia("coach")
        r.proponi(ev(4, "c", "Frena più tardi."), 100.0)
        r.imposta_livello("muto")
        self.assertIsNone(dice(r, RETT, 100.0))

    def test_silenzioso_tace_tutto(self):
        r = R.Regia(silenzioso=lambda: True)
        self.assertFalse(r.proponi(ev(1, "bg", "Bandiera gialla."), 100.0))


class Sessione15Giri(unittest.TestCase):
    """Sessione finta da 15 giri di 90 s con tanti eventi proposti: Essenziale <= 20 avvisi, Muto <= 3."""

    def _corri(self, livello):
        r = regia(livello)
        detti = []
        self.momenti = []
        t = 1000.0
        for giro in range(15):
            proposte = [ev(5, "giro", "Giro %d: il migliore." % giro, valore=giro, migliore=giro in (2, 6, 11)),
                        ev(6, "consiglio", "Curva 3: frena più tardi.", valore=giro),
                        ev(4, "dav1", "Davanti a meno di un secondo.", valore=giro),
                        ev(4, "dietro1", "Dietro a meno di un secondo.", valore=giro),
                        ev(3, "tempo", "Mancano %d minuti." % (15 - giro), valore=giro)]
            if giro in (4, 9):
                proposte.append(ev(2, "carb1", "Benzina per %d giri." % (15 - giro), valore=giro, ko=True))
            if giro == 7:
                proposte.append(ev(1, "bg", "Bandiera gialla: rallenta."))
            if giro == 12:
                proposte.append(ev(2, "us75", "Gomme al 78 per cento: box.", valore=1, ko=False))
            for i in range(300):                            # 90 s a passi di 0,3 s: 12 s di rettilineo, 6 di curva, ecc.
                s = i % 20
                st = {"velocita": 180, "freno": 0.6 if s in (4, 5) else 0.0, "sterzo": 0.4 if s in (6, 7, 8) else 0.02,
                      "giri_completati": giro, "sessione": 0}
                if i == 2:
                    for p in proposte:
                        r.proponi(p, t)
                e = r.tick(st, t)
                if e:
                    detti.append(e)
                    self.momenti.append(st)
                t += 0.3
        return detti

    def test_essenziale_max_20(self):
        d = self._corri("essenziale")
        self.assertLessEqual(len(d), 20, [x["testo"] for x in d])
        self.assertGreaterEqual(len(d), 5)
        self.assertTrue(all(x["priorita"] <= 4 or x["migliore"] for x in d))

    def test_muto_max_3(self):
        d = self._corri("muto")
        self.assertLessEqual(len(d), 3, [x["testo"] for x in d])
        self.assertTrue(all(x["priorita"] == 1 or x["ko"] for x in d))

    def test_coach_un_avviso_per_giro(self):
        d = self._corri("coach")
        self.assertLessEqual(len(d), 15 + 1)         # 15 giri + la bandiera (priorità 1)

    def test_mai_in_frenata_o_curva(self):
        self._corri("coach")
        self.assertGreater(len(self.momenti), 0)
        for st in self.momenti:
            self.assertLessEqual(st["freno"], 0.05)
            self.assertLess(abs(st["sterzo"]), 0.12)



class Programma(unittest.TestCase):
    """Il programma e la finestra: la regia è nel server, la finestra non decide più."""

    def setUp(self):
        import tempfile
        from unittest import mock
        from simapex import server
        self.server = server
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = mock.patch.object(server, "cartella_dati", lambda: t.name)
        p.start()
        self.addCleanup(p.stop)

    def test_livello_ricordato_nelle_impostazioni(self):
        self.server._salva_livello_radio("coach")
        self.assertEqual(self.server.carica_impostazioni().get("radio_livello"), "coach")

    def test_finestra_non_decide(self):
        w = os.path.join(os.path.dirname(self.server.__file__), "web")
        app = open(os.path.join(w, "app.js"), encoding="utf-8").read()
        i = app.index("function parla(chiave")
        corpo = app[i:app.index("function regiaDice")]
        self.assertIn("/api/radio-evento", app)
        self.assertIn("proponiRegia(chiave,testo,grave)", corpo)
        self.assertNotIn("ING.coda", corpo)            # niente più coda decisa dalla finestra
        self.assertIn("r.id===ING.regiaId", app[app.index("function regiaDice"):][:600])

    def test_voce_tre_livelli(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node non disponibile")
        w = os.path.join(os.path.dirname(self.server.__file__), "web")
        cod = ("const T=require(process.argv[1]);const c=T.regiaLivelloDa;"
               "const r=[c('muto'),c('essenziale'),c('coach'),c('livello coach'),c('passa a muto'),c('come va il coach'),c('parla meno')];"
               "process.stdout.write(JSON.stringify(r))")
        o = subprocess.run(["node", "-e", cod, os.path.join(w, "tutor.js")], capture_output=True, text=True)
        self.assertEqual(o.stdout, '["muto","essenziale","coach","coach","muto",null,null]', o.stderr)

    def test_lmu_gomme_carcassa_e_superficie(self):
        from simapex import lmu
        self.assertEqual(lmu._temp_carcassa(348.15), 75.0)
        self.assertIsNone(lmu._temp_carcassa(0.0))        # gomma non letta
        self.assertIsNone(lmu._temp_carcassa(None))


if __name__ == "__main__":
    unittest.main()
