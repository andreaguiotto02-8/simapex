# -*- coding: utf-8 -*-
"""k01: LMU cancella il tempo di un giro annullato (qualifica Monza 27/12: 8 giri contati, nessun tempo) -> Simapex non vedeva il giro.
Ora il tempo si ricava dall'orologio del gioco e il giro resta «sporco». Dati INVENTATI."""
import tempfile
import unittest

from simapex import lmu, analisi


def lettura(n, inizio, ultimo=None, box=False, et=None, sess=6):
    """Una lettura come esce da decodifica(): giri fatti n, inizio del giro in corso (secondi di gioco)."""
    return {"in_pista": True, "auto": "Ferrari 296", "pista": "Monza", "sessione_n": sess, "giri_fatti": n,
            "inizio_giro_et": inizio, "tempo_et": et if et is not None else inizio + 5, "ultimo_giro": ultimo,
            "ai_box": box, "lunghezza_pista": 5781.0}


class RecuperoGiroTest(unittest.TestCase):
    def test_giro_senza_tempo_viene_ricavato(self):
        r = lmu.RecuperoGiro()
        r.applica(lettura(4, 1000.0))
        r.applica(lettura(4, 1000.0, et=1100))
        d = r.applica(lettura(5, 1118.4))                 # giro 5 chiuso in 118,4 s, il gioco non da' il tempo
        self.assertEqual(d["ultimo_giro"], 118.4)
        self.assertTrue(d["ultimo_giro_perso"])
        d2 = r.applica(lettura(5, 1118.4, et=1130))       # resta lo stesso finche' non cambia giro
        self.assertEqual(d2["ultimo_giro"], 118.4)
        d3 = r.applica(lettura(6, 1230.0))
        self.assertEqual(round(d3["ultimo_giro"], 1), 111.6)

    def test_se_il_gioco_da_il_tempo_non_cambia_niente(self):
        r = lmu.RecuperoGiro()
        r.applica(lettura(4, 1000.0))
        d = r.applica(lettura(5, 1112.0, ultimo=111.9))
        self.assertEqual(d["ultimo_giro"], 111.9)
        self.assertNotIn("ultimo_giro_perso", d)

    def test_giro_con_box_o_troppo_corto_non_si_inventa(self):
        r = lmu.RecuperoGiro()
        r.applica(lettura(3, 1000.0))
        r.applica(lettura(3, 1000.0, box=True))           # visto ai box durante il giro
        self.assertIsNone(r.applica(lettura(4, 1170.0)).get("ultimo_giro"))
        r.applica(lettura(4, 1170.0))
        self.assertIsNone(r.applica(lettura(5, 1217.0)).get("ultimo_giro"))      # 47 s a Monza: non e' un giro intero
        r2 = lmu.RecuperoGiro()
        r2.applica(lettura(1, 0.0))
        self.assertIsNone(r2.applica(lettura(3, 300.0)).get("ultimo_giro"))      # saltati due giri: non si sa quale

    def test_sessione_nuova_riparte(self):
        r = lmu.RecuperoGiro()
        r.applica(lettura(4, 1000.0, sess=6))
        d = r.applica(lettura(5, 1120.0, sess=10))        # cambia sessione: niente tempo inventato
        self.assertIsNone(d.get("ultimo_giro"))

    def test_comune_porta_il_segno(self):
        d = {"in_pista": True, "auto": "Ferrari", "pista": "Monza", "ultimo_giro": 118.4, "ultimo_giro_perso": True, "gomme": []}
        c = lmu.comune(d)
        self.assertEqual(c["ultimo_giro_ms"], 118400)
        self.assertTrue(c["ultimo_giro_perso"])


class GiroSalvatoConSegno(unittest.TestCase):
    def _stato(self, n, ms, perso, pos):
        return {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "lmu_f", "pista": "lmu_monza", "nome_auto": "F", "nome_pista": "Monza",
                "sessione": 1, "giri_completati": n, "ultimo_giro_ms": ms, "miglior_giro_ms": 0, "giro_valido": True, "stato_codice": 2,
                "pos_norm": pos, "velocita": 200.0, "freno": 0.0, "acceleratore": 1.0, "marcia": "5", "in_box": False,
                "ultimo_giro_perso": perso, "carburante": 50.0, "classe": "GT3"}

    def test_giro_perso_registrato_sporco(self):
        with tempfile.TemporaryDirectory() as t:
            a = analisi.Analisi(t)
            a.alimenta(self._stato(3, 0, False, 0.5), 5781)      # ci si collega a meta' giro 3
            a.alimenta(self._stato(4, 0, False, 0.001), 5781)    # giro 3 non intero: non conta; parte il giro 4
            for i in range(300):
                a.alimenta(self._stato(4, 0, False, i / 300.0), 5781)
            a.alimenta(self._stato(5, 118400, True, 0.001), 5781)
            self.assertEqual(len(a.giri), 1)
            g = a.giri[-1]
            self.assertEqual(g["tempo_ms"], 118400)
            self.assertTrue(g["sporco"])
            self.assertIn("annullato", g["sporco_motivi"])

    def test_giro_normale_non_diventa_sporco(self):
        with tempfile.TemporaryDirectory() as t:
            a = analisi.Analisi(t)
            a.alimenta(self._stato(3, 0, False, 0.5), 5781)
            a.alimenta(self._stato(4, 0, False, 0.001), 5781)
            for i in range(300):
                a.alimenta(self._stato(4, 0, False, i / 300.0), 5781)
            a.alimenta(self._stato(5, 112000, False, 0.001), 5781)
            self.assertFalse(a.giri[-1]["sporco"])


if __name__ == "__main__":
    unittest.main()
