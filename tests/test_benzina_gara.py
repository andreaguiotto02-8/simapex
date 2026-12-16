# -*- coding: utf-8 -*-
"""q28b: benzina da caricare per la sessione. Dati INVENTATI ma con le proporzioni vere del 16/12 (Monza, 15 minuti, 85 litri)."""
import unittest

from simapex import benzina_gara as b


def giri(carb0=81.1, cons=3.1, n=4, en0=92.0, en=3.8, t0=1000, tempo=113000):
    return [{"auto": "a", "pista": "p", "ts": t0 + i * 114, "tempo_ms": tempo + (i % 2) * 150, "carburante": round(carb0 - cons * i, 2),
             "energia": round(en0 - en * i, 1), "serbatoio": 120.0} for i in range(n)]


class TestBenzinaGara(unittest.TestCase):
    def test_minuti(self):
        self.assertEqual(b.minuti_da_testo("60m"), 60)
        self.assertEqual(b.minuti_da_testo("1h"), 60)
        self.assertEqual(b.minuti_da_testo("1h30"), 90)
        self.assertEqual(b.minuti_da_testo("15 min"), 15)
        self.assertIsNone(b.minuti_da_testo("boh"))

    def test_consumo_e_passo_dai_giri(self):
        r = b.dai_giri(giri(), "a", "p")
        self.assertAlmostEqual(r["consumo"], 3.1, places=1)
        self.assertAlmostEqual(r["energia"], 3.8, places=1)
        self.assertAlmostEqual(r["giro_s"], 113.15, delta=0.2)
        self.assertEqual(r["serbatoio"], 120.0)

    def test_giri_non_attaccati_non_contano(self):
        g = giri(n=2)
        g[1]["ts"] += 3600          # un'ora dopo: tra le due uscite si e' ricaricato
        self.assertIsNone(b.dai_giri(g, "a", "p")["consumo"])

    def test_gara_15_minuti_con_85_litri(self):
        r = b.calcola(3.1, 113.0, minuti=15, serbatoio=120, energia_giro=3.8, litri_ora=85)
        self.assertEqual(r["giri"], 8)
        self.assertEqual(r["litri"], 28)       # 3,1 * (8 + 1) = 27,9
        self.assertEqual(r["soste"], 0)
        self.assertIn("togline circa 57", r["testo"])
        self.assertIn("circa 8 giri a 1:53", r["testo"])

    def test_gara_lunga_serve_una_sosta(self):
        r = b.calcola(3.2, 109.0, minuti=60, serbatoio=120, energia_giro=3.8)
        self.assertEqual(r["giri"], 34)
        self.assertEqual(r["autonomia_giri"], 26)       # l'energia finisce prima del serbatoio
        self.assertEqual(r["soste"], 1)
        self.assertIn("1 sosta", r["testo"])

    def test_poca_benzina_si_dice(self):
        r = b.calcola(3.1, 113.0, minuti=15, serbatoio=120, litri_ora=10)
        self.assertIn("aggiungine almeno 18", r["testo"])

    def test_senza_dati_niente_numeri_a_caso(self):
        self.assertIsNone(b.calcola(None, 113.0, minuti=15))
        self.assertIsNone(b.calcola(3.1, None, minuti=15))
        self.assertIsNone(b.calcola(3.1, 113.0, minuti=1))
        self.assertIsNone(b.calcola(3.1, 113.0))
        self.assertIsNone(b.dai_giri([], "a", "p"))

    def test_giri_fissi_senza_passo(self):
        r = b.calcola(3.0, None, giri=10)
        self.assertEqual(r["litri"], 33)
        self.assertIn("sono 10 giri", r["testo"])

    def test_qualifica_dice_anche_i_tre_giri_veloci(self):
        r = b.calcola(3.1, 113.0, minuti=15, serbatoio=120, tipo="Qualifica")
        self.assertIn("la qualifica", r["testo"])
        self.assertIn("3 giri veloci ne bastano circa 16", r["testo"])

    def test_autonomia_minuti(self):
        self.assertAlmostEqual(b.autonomia_minuti(85, 3.1, 113), 51.6, delta=0.2)
        self.assertIsNone(b.autonomia_minuti(None, 3.1, 113))
        self.assertIsNone(b.autonomia_minuti(85, 0, 113))


if __name__ == "__main__":
    unittest.main()


class TestSquadraBenzina(unittest.TestCase):
    def _sq(self, giri_salvati):
        import tempfile
        from simapex import squadra
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        sq = squadra.Squadra(self.dir.name)
        sq.storico = lambda auto, pista: b.dai_giri(giri_salvati, auto, pista)
        return sq

    def _d(self, **k):
        d = {"gioco": "Le Mans Ultimate", "collegato": True, "auto": "a", "pista": "p", "nome_auto": "A", "nome_pista": "P",
             "sessione": 2, "tipo_sessione": "Gara", "velocita": 0, "in_box": True, "giri_completati": 0, "tempo_rimasto_s": 900,
             "tempo_sessione_s": 5, "carburante": 85.0, "serbatoio": 120.0}
        d.update(k)
        return d

    def test_ai_box_prima_della_gara_dice_la_benzina_una_volta(self):
        sq = self._sq(giri())
        sq.benzina_sessione(self._d())
        self.assertIn("togline circa 57", sq.benzina_msg["testo"])
        self.assertIn("28", sq.annuncio["righe"][0]["t"])
        primo = sq.annuncio["id"]
        sq._benz_ora = 0
        sq.benzina_sessione(self._d(tempo_sessione_s=20, tempo_rimasto_s=880))
        self.assertEqual(sq.annuncio["id"], primo)         # stessa sessione: non si ripete

    def test_sessione_che_riparte_si_rifa(self):
        sq = self._sq(giri())
        sq.benzina_sessione(self._d(tempo_sessione_s=300))
        sq.annuncio = None
        sq._benz_ora = 0
        sq.benzina_sessione(self._d(tempo_sessione_s=3))
        self.assertIsNotNone(sq.annuncio)

    def test_in_pista_niente(self):
        sq = self._sq(giri())
        sq.benzina_sessione(self._d(velocita=120, in_box=False, giri_completati=3))
        self.assertIsNone(sq.annuncio)
        self.assertIsNone(sq.benzina_msg)

    def test_senza_consumo_misurato_niente(self):
        sq = self._sq([])
        sq.benzina_sessione(self._d())
        self.assertIsNone(sq.annuncio)

    def test_altro_gioco_niente(self):
        sq = self._sq(giri())
        sq.benzina_sessione(self._d(gioco="ACC"))
        self.assertIsNone(sq.annuncio)

    def test_dati_che_arrivano_dopo_non_si_perdono(self):
        sq = self._sq(giri())
        sq.benzina_sessione(self._d(tempo_rimasto_s=0))      # durata ancora non letta
        self.assertIsNone(sq.annuncio)
        sq._benz_ora = 0
        sq.benzina_sessione(self._d())
        self.assertIsNotNone(sq.annuncio)

    def test_se_c_e_gia_il_setup_da_leggere_la_benzina_si_aggiunge_in_fondo(self):
        sq = self._sq(giri())
        sq._di([("Hai 2 modifiche.", 1)])
        prima = sq.annuncio["id"]
        sq.benzina_sessione(self._d())
        self.assertEqual(sq.annuncio["id"], prima)
        self.assertEqual([x["t"][:6] for x in sq.annuncio["righe"]], ["Hai 2 ", "Benzin"])

    def test_primo_ingresso_non_mangia_l_annuncio_della_benzina(self):
        sq = self._sq(giri())
        sq.alimenta(self._d())              # come nel programma vero: prima_uscita + benzina_sessione
        self.assertIn("Benzina per questa gara", sq.annuncio["righe"][-1]["t"])
