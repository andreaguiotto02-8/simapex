# -*- coding: utf-8 -*-
"""d01 (23/12): correzioni dalla sessione del 22/12 (LMU, Portimao e Imola). Dati INVENTATI, orologio finto, gioco finto.
Il gioco finto riproduce i passaggi qualifica -> gara con rifornimento, e i menu tra una sessione e l'altra."""
import json
import os
import queue
import tempfile
import threading
import time
import unittest

from simapex import box_radio, conversazioni, inpista, radio_ai, regia_radio, riconoscimento_win, tracce

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def piano(m):
    return {"run": [{"nome": "Run 1", "testo": "uscita + 4 giri. Box.", "giri": 5},
                    {"nome": "Run 2", "testo": "8 giri, cinque puliti. Box.", "giri": 9},
                    {"nome": "Run 3", "testo": "8 giri, ritmo costante.", "giri": 9}], "obiettivo": "x"}


def st(**k):
    s = {"collegato": True, "gioco": "Le Mans Ultimate", "auto": "a", "pista": "p", "sessione": 1, "stato_codice": 2, "in_box": False, "velocita": 150.0,
         "giri_completati": 0, "carburante": 50.0, "freno": 0.0, "sterzo": 0.0}
    s.update(k)
    return s


class Ora:
    t = 1000.0

    def __call__(self):
        return self.t


# ---------- 1. benzina: sessione nuova e rifornimento azzerano gli avvisi ----------
class TestBenzina(unittest.TestCase):
    def avviso(self, chiave="carb2", testo="Benzina per un giro: box adesso."):
        return {"tipo": "carb", "priorita": 2, "chiave": chiave, "testo": testo, "ko": True}

    def test_qualifica_poi_gara_con_rifornimento(self):
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        # qualifica: 8 litri, in pista; l'avviso va in coda ma non c'e' un rettilineo libero (freno)
        r.tick(st(sessione=1, carburante=8.0, freno=0.5), 100.0)
        self.assertTrue(r.proponi(self.avviso(), 100.0))
        self.assertEqual(len(r.coda), 1)
        # la gara comincia: sessione nuova, benzina 87, fermo ai box: l'avviso vecchio sparisce, non viene detto
        for i in range(10):
            e = r.tick(st(sessione=2, carburante=87.0, in_box=True, velocita=0.0), 102.0 + i)
            self.assertIsNone(e)
        self.assertEqual(r.coda, [])
        self.assertGreaterEqual(r.motivi.get("benzina_vecchia", 0), 1)

    def test_rifornimento_senza_cambio_sessione(self):
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        r.tick(st(carburante=4.0), 100.0)
        r.proponi(self.avviso(), 100.5)
        r.tick(st(carburante=87.0, freno=0.5), 101.0)       # la benzina e' salita: rifornimento
        self.assertEqual(r.coda, [])

    def test_dopo_il_rifornimento_lo_stesso_avviso_si_puo_ridire(self):
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        r.tick(st(carburante=4.0), 100.0)
        r.proponi(self.avviso(), 100.0)
        self.assertIsNotNone(next((e for e in (r.tick(st(carburante=4.0), 100.5 + i * 0.3) for i in range(8)) if e), None))   # detto in pista, rettilineo
        r.tick(st(carburante=87.0, in_box=True, velocita=0.0), 130.0)  # rifornimento
        r.tick(st(carburante=3.0), 400.0)
        self.assertTrue(r.proponi(self.avviso(), 400.0))               # stesso valore: ora si puo' (prima era «ripetuto»)

    def test_mai_avvisi_benzina_da_fermo(self):
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        r.tick(st(carburante=4.0), 100.0)
        r.proponi(self.avviso(), 100.0)
        self.assertIsNone(r.tick(st(carburante=4.0, in_box=True, velocita=0.0), 100.5))
        self.assertEqual(r.coda, [])
        self.assertGreaterEqual(r.motivi.get("benzina_ferma", 0), 1)

    def test_gli_altri_avvisi_non_si_toccano(self):
        r = regia_radio.Regia(livello="essenziale", ora=lambda: 0.0)
        r.tick(st(sessione=1), 100.0)
        r.proponi({"tipo": "tr", "priorita": 3, "chiave": "tr300", "testo": "Mancano 5 minuti."}, 100.0)
        r.tick(st(sessione=2, freno=0.5), 101.0)
        self.assertEqual(len(r.coda), 1)

    def test_la_finestra_azzera_e_non_parla_da_ferma(self):
        js = leggi("simapex", "web", "app.js")
        self.assertIn("ING.cbPrev", js)
        self.assertIn("const benzinaOk=(u.velocita||0)>=25", js)
        self.assertRegex(js, r"cb>ING\.cbPrev\+0\.5\)\{delete ING\.vv\.carb1;delete ING\.vv\.carb2")
        self.assertIn("&&benzinaOk&&", js)


# ---------- 2. run: ripartono da Run 1, mai annunciati nei menu ----------
class TestRun(unittest.TestCase):
    def setUp(self):
        self.ora = Ora()
        self.p = inpista.Percorso(ora=self.ora)

    def vai(self, s, dt=1.0):
        self.ora.t += dt
        return self.p.aggiorna(s, piano)

    def test_menu_non_annunciano_run(self):
        # sessione nuova: nei menu benzina letta 1 litro, auto non in pista, poi per un attimo «ai box»
        ev = []
        for i in range(8):
            ev += self.vai(st(sessione=0, carburante=1.0, in_box=bool(i % 3 == 0), stato_codice=3, velocita=0.0))
        self.assertEqual(ev, [])
        self.assertEqual(self.p.run, 1)

    def test_sessione_nuova_riparte_da_run_1(self):
        s0 = dict(sessione=0, carburante=60.0)
        self.vai(st(in_box=True, velocita=0.0, **s0))
        self.vai(st(in_box=False, **s0))
        ev = self.vai(st(in_box=True, velocita=0.0, **s0)) + self.vai(st(in_box=True, velocita=0.0, **s0), 4.0)
        self.assertEqual(len(ev), 1)
        self.assertIn("Run 2", ev[0]["testo"])
        # dopo Run 3 della sessione prima: nuova sessione nei menu (benzina 1 litro) e poi ai box con benzina vera
        self.p.run = 3
        ev = []
        for i in range(6):
            ev += self.vai(st(sessione=1, carburante=1.0, in_box=bool(i % 2), stato_codice=3, velocita=0.0))
        self.assertEqual(ev, [])
        self.assertEqual(self.p.run, 1)
        ev += self.vai(st(sessione=1, carburante=87.0, in_box=True, velocita=0.0)) + self.vai(st(sessione=1, carburante=87.0, in_box=True, velocita=0.0), 5.0)
        self.assertEqual(ev, [])                         # ai box con dati validi ma non e' mai uscito: nessun «Run 2»
        self.assertEqual(self.p.run, 1)

    def test_primo_run_poi_run_2_con_dati_validi(self):
        self.vai(st(sessione=2, carburante=87.0, in_box=True, velocita=0.0))
        self.vai(st(sessione=2, carburante=87.0, in_box=False))      # esce
        ev = self.vai(st(sessione=2, carburante=70.0, in_box=True, velocita=0.0), 1.0) + self.vai(st(sessione=2, carburante=70.0, in_box=True, velocita=0.0), 4.0)
        self.assertEqual([e["testo"][:5] for e in ev], ["Run 2"])

    def test_dati_non_validi_non_avanzano(self):
        self.assertFalse(inpista.dati_validi(st(carburante=1.0)))
        self.assertFalse(inpista.dati_validi(st(stato_codice=3)))
        self.assertFalse(inpista.dati_validi({"collegato": False}))
        self.assertTrue(inpista.dati_validi(st(carburante=1.5)))
        self.assertTrue(inpista.dati_validi({"collegato": True}))      # gioco senza benzina/stato: come prima


# ---------- 3. «dove perde»: una perdita piu' grande del distacco e' un dato sballato ----------
class TestDovePerde(unittest.TestCase):
    def test_perdita_credibile(self):
        self.assertFalse(tracce.perdita_credibile(10700, 1500))         # il caso del 22/12
        self.assertTrue(tracce.perdita_credibile(1900, 1500))           # distacco + 0,5 s
        self.assertFalse(tracce.perdita_credibile(2100, 1500))
        self.assertTrue(tracce.perdita_credibile(300, -800))            # giro migliore: un tratto perso un po' e' possibile
        self.assertFalse(tracce.perdita_credibile(10700, -800))
        self.assertTrue(tracce.perdita_credibile(3000, None))           # distacco ignoto: non si puo' giudicare
        self.assertFalse(tracce.perdita_credibile(0, 100))

    def giro(self, tempo_ms, salto=0):
        n = tracce.N
        t = [round(tempo_ms * i / n) for i in range(n + 1)]
        t = [x + (salto if i >= 45 else 0) for i, x in enumerate(t)]     # tutta la perdita nel tratto 6 (punti 40-48)
        return {"tempo_ms": tempo_ms, "t": t, "v": [200.0] * n, "f": [0.0] * n, "g": [1.0] * n}

    def test_consiglio_giro_scarta_perdita_sballata(self):
        rif = self.giro(100000)
        # il giro e' a +1,5 s ma la traccia dice che un tratto ha perso 10,7 s: dato sballato
        self.assertIsNone(tracce.consiglio_giro(self.giro(101500, 10700), rif))
        # giro davvero lento di 10,7 s: la perdita e' vera
        c = tracce.consiglio_giro(self.giro(110700, 10700), rif)
        self.assertIsNotNone(c)
        self.assertEqual(c["micro"], 6)

    def test_scheda_non_dice_dove_perde_con_dato_sballato(self):
        d = {"collegato": True, "gioco": "Le Mans Ultimate", "carburante": 50.0, "ultimo_giro_ms": 101500}
        giri = [{"tempo_ms": 100000, "valido": True}, {"tempo_ms": 101500, "valido": True}]
        sballato = {"micro": 4, "perdita_ms": 10700, "breve": "frena prima"}
        vero = {"micro": 4, "perdita_ms": 900, "breve": "frena prima"}
        r = " | ".join(box_radio.scheda(d, giri, sballato))
        self.assertNotIn("tratto 4", r)
        self.assertIn("DOVE PERDE: non ancora misurabile", r)
        r = " | ".join(box_radio.scheda(d, giri, vero))
        self.assertIn("tratto 4", r)

    def test_voce_a_fine_giro_non_dice_tratto_sballato(self):
        import inspect
        self.assertIn("_perdita_ok(consiglio, ult, prima)", inspect.getsource(box_radio))


# ---------- 4. «Ripeti, non ti ho sentito»: attesa piu' lunga e risposta tardi ----------
class TestRipeti(unittest.TestCase):
    def setUp(self):
        self.orig = (radio_ai._flusso, radio_ai.CODIFICA_TARDI)
        radio_ai.CODIFICA_TARDI = 1.2
        self.addCleanup(lambda: (setattr(radio_ai, "_flusso", self.orig[0]), setattr(radio_ai, "CODIFICA_TARDI", self.orig[1])))

    def test_attesa_3_5_secondi(self):
        self.assertEqual(radio_ai.CODIFICA_SCADENZA, 3.5)
        self.assertEqual(self.orig[1], 6.0)

    def finto(self, dopo, testo="gomme|come sono le gomme"):
        def f(chiave, modello, dati, aperti=None):
            time.sleep(dopo)
            yield testo
        radio_ai._flusso = f

    def test_risposta_in_tempo_non_cambia(self):
        self.finto(0.05)
        self.assertEqual(radio_ai.codifica("k", b"x" * 100, scadenza=0.6), ("gomme", "come sono le gomme"))

    def test_risposta_dopo_il_ripeti_ma_entro_il_limite_si_dice(self):
        self.finto(0.5)
        arrivate = queue.Queue()
        with self.assertRaises(radio_ai.Errore):
            radio_ai.codifica("k", b"x" * 100, scadenza=0.2, tardi=lambda c, t: arrivate.put((c, t)))
        self.assertEqual(arrivate.get(timeout=3), ("gomme", "come sono le gomme"))

    def test_risposta_oltre_il_limite_si_butta(self):
        self.finto(2.0)
        arrivate = queue.Queue()
        with self.assertRaises(radio_ai.Errore):
            radio_ai.codifica("k", b"x" * 100, scadenza=0.2, tardi=lambda c, t: arrivate.put((c, t)))
        with self.assertRaises(queue.Empty):
            arrivate.get(timeout=2.0)

    def test_senza_tardi_come_prima(self):
        self.finto(0.5)
        arrivate = queue.Queue()
        with self.assertRaises(radio_ai.Errore):
            radio_ai.codifica("k", b"x" * 100, scadenza=0.2)
        with self.assertRaises(queue.Empty):
            arrivate.get(timeout=0.8)

    def test_il_server_usa_la_risposta_tardi(self):
        src = leggi("simapex", "server.py")
        self.assertIn("_risposta_tardi(c, t, st0)", src)      # g01: con lo stato di quando e' stato detto
        self.assertIn('"chiave": "risposta_tardi"', src)


# ---------- 5. riconoscimento di Windows: all'avvio veloce, non blocca, anche se manca l'italiano ----------
class TestRiconoscimentoVeloce(unittest.TestCase):
    def test_manca_l_italiano_avvio_non_blocca(self):
        import sys
        with tempfile.TemporaryDirectory() as t:
            prog = os.path.join(t, "finto.py")
            with open(prog, "w") as f:
                f.write("print('NO_IT', flush=True)\n")
            r = riconoscimento_win.Riconoscitore(t, comando=[sys.executable, prog])
            t0 = time.time()
            r.avvia()
            self.assertLess(time.time() - t0, 0.5)          # il thread parte, il programma non aspetta
            fine = time.time() + 10
            while r.stato == "avvio" and time.time() < fine:
                time.sleep(0.05)
            self.assertEqual(r.stato, "no_it")
            self.assertFalse(r.pronto)
            r.chiudi()
            if getattr(r, "_p", None) is not None:
                for fl in (r._p.stdin, r._p.stdout):
                    try:
                        fl.close()
                    except Exception:
                        pass


# ---------- 6. analisi lezioni: ogni frase con la sua pista, mai col contesto vecchio ----------
class TestAnalisiLezioni(unittest.TestCase):
    def test_ogni_frase_porta_la_sua_pista(self):
        righe = [
            {"id": 1, "ora": "2026-12-22 19:56:35", "tipo": "risposta", "capito": "che pista e'", "radio": "Algarve, 15 curve.",
             "scheda": "SCHEDA Algarve", "contesto": {"gioco": "Le Mans Ultimate", "pista": "lmu_algarve_international_circuit", "sessione": 0, "giro": 0}},
            {"id": 2, "ora": "2026-12-22 20:41:08", "tipo": "risposta", "capito": "dove siamo", "radio": "Siamo a Imola.",
             "scheda": "SCHEDA Imola", "contesto": {"gioco": "Le Mans Ultimate", "pista": "lmu_autodromo_enzo_e_dino_ferrari", "sessione": 0, "giro": 0}},
        ]
        t = conversazioni._testo_righe(righe)
        self.assertIn("algarve international circuit", t)
        self.assertIn("autodromo enzo e dino ferrari", t)
        self.assertIn("la pista e' cambiata", t)
        self.assertIn("scheda dati (di questa frase, autodromo enzo e dino ferrari s0): SCHEDA Imola", t)
        self.assertLess(t.index("SCHEDA Algarve"), t.index("la pista e' cambiata"))
        self.assertGreater(t.index("SCHEDA Imola"), t.index("la pista e' cambiata"))

    def test_le_istruzioni_chiedono_la_scheda_della_stessa_frase(self):
        self.assertIn("SOLO con la scheda della stessa frase", conversazioni.ISTRUZIONI)


if __name__ == "__main__":
    unittest.main()
