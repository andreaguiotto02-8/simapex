# -*- coding: utf-8 -*-
"""g03 (Simapex 1.2.0): gli appunti resi utili - numeri per curva dopo l'appunto, «Appunti per ...», frase ai box, «fatto» e «togli».
Frasi INVENTATE (mai quelle di Otto); giri, tracce e gioco sono finti."""
import os
import time
import unittest
from unittest import mock

from simapex import appunti as A, appunti_uso as U, blocchi, server
from tests.test_r02_radio_veloce import Base, LMU

CURVE = [0.10, 0.30, 0.50, 0.70]
AUTO, PISTA = "auto_x", "pista_y"
T0 = 1_800_000_000


def traccia(ms, pos, extra):
    """Traccia di un giro di `ms` con `extra` millisecondi in piu' dentro il tratto della curva in `pos`."""
    t = []
    for i in range(201):
        x = i / 200.0
        k = min(max((x - (pos - U.SEMI)) / (2 * U.SEMI), 0.0), 1.0)
        t.append(ms * x * (1 - 0.0) + extra * k)
    t[-1] = max(t[-1], t[-2])
    return t


def giri(tempi, primo=1, ts0=T0, sess=1, sporchi=(), extra=None, pos=0.50):
    """Giri di fila: `extra[j]` = millisecondi in piu' nel tratto della curva al giro j (0 se manca)."""
    out, ts = [], ts0
    for j, ms in enumerate(tempi):
        ts += ms // 1000
        g = {"ts": ts, "giro": primo + j, "auto": AUTO, "pista": PISTA, "gioco": "Le Mans Ultimate", "nome_pista": "Pista Y", "tempo_ms": ms,
             "valido": j not in sporchi, "sess": sess}
        g["_t"] = traccia(ms, pos, (extra or {}).get(j, 0))
        out.append(g)
    return out


def traccia_di(g):
    return g.get("_t")


def nota(giro, ts, curva=3, testo="Frenare piu' tardi al ponte", **k):
    v = {"id": int(ts * 1000), "testo": testo, "ts": ts, "giro": giro, "auto": AUTO, "pista": PISTA, "gioco": "Le Mans Ultimate", "tipo": "prove libere",
         "curva": curva, "curva_et": str(curva) if curva else None, "curva_num": str(curva) if curva else None, "giro_intero": curva is None,
         "da_chiarire": False, "confermare": False, "tempo_giro_ms": None, "blocco": None}
    v.update(k)
    return v


def uno(n, g, marche=None, curve=CURVE):
    return U.analizza_nota(n, g, marche or [], traccia_di, curve)


class TestTratto(unittest.TestCase):
    def test_tratto_lineare(self):
        t = [i * 500 for i in range(201)]            # 100 s in 200 punti: 500 ms per punto
        self.assertAlmostEqual(U.tratto_ms(t, 0.5), 0.08 * 100000, delta=1)

    def test_tratto_a_cavallo_del_traguardo(self):
        t = [i * 500 for i in range(201)]
        self.assertAlmostEqual(U.tratto_ms(t, 0.02), 0.08 * 100000, delta=1)
        self.assertAlmostEqual(U.tratto_ms(t, 0.98), 0.08 * 100000, delta=1)

    def test_senza_traccia_niente(self):
        self.assertIsNone(U.tratto_ms(None, 0.5))
        self.assertIsNone(U.tratto_ms([1, 2, 3], 0.5))


class TestNumeriVeri(unittest.TestCase):
    def setUp(self):
        # 10 giri di passo gara: la nota e' detta nel giro 5; dal giro 6 il tratto della curva 3 guadagna 250 ms
        self.laps = giri([100000] * 10, extra={0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: -250, 6: -250, 7: -250, 8: -250, 9: -250})
        self.ts = self.laps[4]["ts"] - 40

    def test_migliorato_con_i_giri_prima_e_dopo(self):
        r = uno(nota(5, self.ts), self.laps)
        self.assertEqual((r["esito"], r["blocco"]), ("meglio", "passo gara"))
        m = r["misura"]
        self.assertEqual((m["tipo"], m["n_prima"], m["n_dopo"]), ("tratto", 3, 3))
        self.assertAlmostEqual(m["delta_ms"], -250, delta=2)
        self.assertEqual(r["frase"], "Curva 3: dopo l'appunto il tratto della curva −0,25 s in media (3 giri prima, 3 dopo).")
        self.assertEqual(r["tempo_giro_ms"], 100000)
        self.assertEqual(r["contesto"], "Passo gara, giro 5, 1:40.0, curva 3")

    def test_peggiorato_e_uguale(self):
        peggio = giri([100000] * 10, extra={5: 300, 6: 300, 7: 300, 8: 300, 9: 300})
        self.assertEqual(uno(nota(5, peggio[4]["ts"] - 40), peggio)["esito"], "peggio")
        uguale = giri([100000] * 10, extra={5: 20, 6: 20, 7: 20})
        self.assertEqual(uno(nota(5, uguale[4]["ts"] - 40), uguale)["esito"], "uguale")

    def test_pochi_giri_lo_dice_senza_numeri(self):
        corti = giri([100000] * 5, extra={})
        r = uno(nota(4, corti[3]["ts"] - 40), corti)
        self.assertEqual(r["esito"], "pochi")
        self.assertNotIn("delta_ms", r["misura"])
        self.assertIn("troppo pochi giri", r["frase"])
        self.assertNotIn("s in media", r["frase"])

    def test_i_giri_sporchi_non_contano(self):
        laps = giri([100000] * 10, sporchi=(3, 4, 6), extra={5: -250, 7: -250, 8: -250, 9: -250})
        r = uno(nota(5, laps[4]["ts"] - 40), laps)
        self.assertEqual((r["misura"]["n_prima"], r["misura"]["n_dopo"]), (3, 3))     # il giro 5 (sporco) e' quello della nota: 4 e 3 non contano
        self.assertAlmostEqual(r["misura"]["prima_ms"], 8000, delta=2)

    def test_senza_traccia_non_inventa(self):
        laps = giri([100000] * 10)
        r = U.analizza_nota(nota(5, laps[4]["ts"] - 40), laps, [], lambda g: None, CURVE)
        self.assertEqual(r["esito"], "nodati")
        self.assertIn("non ho la traccia", r["frase"])

    def test_giro_intero_confronta_il_tempo_del_giro(self):
        laps = giri([101000, 101000, 101000, 100000, 100000, 100000, 100000, 100000, 100000, 100000])
        r = uno(nota(4, laps[3]["ts"] - 30, curva=None, giro_intero=True, curva_et=None), laps)
        self.assertEqual((r["misura"]["tipo"], r["esito"]), ("giro", "meglio"))
        self.assertEqual(r["misura"]["delta_ms"], -1000)
        self.assertEqual(r["frase"], "Giro intero: dopo l'appunto il giro −1,00 s in media (3 giri prima, 3 dopo).")

    def test_curva_da_chiarire_non_ha_numeri(self):
        laps = giri([100000] * 10)
        r = uno(nota(5, laps[4]["ts"] - 40, da_chiarire=True, curva_posizione_et="2"), laps)
        self.assertEqual((r["esito"], r["misura"]), ("chiarire", None))
        self.assertEqual(r["curva_posizione_et"], "2")


class TestBlocchiSeparati(unittest.TestCase):
    def test_qualifica_e_passo_gara_non_si_mescolano(self):
        # 5 giri veloci a 98 s, uscita ai box (il giro dopo la sosta e' molto lento), poi 10 giri di passo gara a 100 s: la nota e' nel passo gara
        veloci = giri([98000] * 5, extra={0: -500, 1: -500, 2: -500, 3: -500, 4: -500})
        sosta = giri([100000] * 10, primo=6, ts0=veloci[-1]["ts"] + 400)           # dopo una sosta lunga: un altro blocco
        r = uno(nota(8, sosta[2]["ts"] - 40), veloci + sosta)
        self.assertEqual(r["blocco"], "passo gara")
        self.assertEqual(r["misura"]["n_prima"], 2)                  # solo i giri 6 e 7 dello stesso blocco: nessun giro veloce
        self.assertAlmostEqual(r["misura"]["prima_ms"], 8000, delta=2)

    def test_blocco_dichiarato_da_otto_vale(self):
        laps = giri([100000] * 10)
        marche = [{"ts": laps[0]["ts"] - 5, "tipo": "giri veloci"}]
        r = uno(nota(5, laps[4]["ts"] - 40), laps, marche)
        self.assertEqual(r["blocco"], "giri veloci")

    def test_giro_di_separazione_non_si_confronta(self):
        laps = giri([100000, 100000, 100000, 100000, 135000, 100000, 100000, 100000, 100000])
        r = uno(nota(5, laps[4]["ts"] - 60), laps)
        self.assertEqual((r["esito"], r["titolo_blocco"], r["misura"]), ("separazione", "Giro di separazione", None))

    def test_due_blocchi_dello_stesso_tipo_si_numerano(self):
        a = giri([100000] * 4)
        b = giri([100000] * 4, primo=5, ts0=a[-1]["ts"] + 900)
        v = U.vista_dopo([nota(2, a[1]["ts"] - 40), nota(6, b[1]["ts"] - 40)], a + b, lambda au, pi: [], traccia_di, lambda p: CURVE, lambda p: "Pista Y",
                         90 * 60)
        self.assertEqual([x["titolo"] for x in v["blocchi"]], ["Giri veloci (1)", "Giri veloci (2)"])


class TestVista(unittest.TestCase):
    def setUp(self):
        self.laps = giri([100000] * 10, extra={5: -250, 6: -250, 7: -250, 8: -250, 9: -250})
        ts = self.laps[4]["ts"] - 40
        self.n = [nota(5, ts, curva=3, testo="Uno"), nota(5, ts + 1, curva=1, testo="Due"), nota(5, ts + 2, curva=None, testo="Tre", curva_et=None, giro_intero=True)]

    def vista(self, note, **k):
        return U.vista_dopo(note, self.laps, lambda a, p: [], traccia_di, lambda p: CURVE, lambda p: "Pista Y", 90 * 60, **k)

    def test_dopo_diviso_per_curva_poi_giro_intero(self):
        v = self.vista(self.n)
        self.assertEqual((v["n"], len(v["blocchi"]), v["blocchi"][0]["titolo"]), (3, 1, "Passo gara"))
        self.assertEqual([r["testo"] for r in v["blocchi"][0]["righe"]], ["Due", "Uno", "Tre"])
        self.assertEqual(v["nome_pista"], "Pista Y")

    def test_dopo_senza_appunti(self):
        self.assertEqual(self.vista([])["n"], 0)

    def test_note_di_un_altra_pista_non_ci_sono(self):
        self.assertEqual(self.vista([nota(5, self.laps[4]["ts"] - 40, pista="altra")])["n"], 0)

    def test_da_decidere_si_conta(self):
        v = self.vista(self.n + [nota(5, self.laps[4]["ts"] - 30, confermare=True, testo="Dubbio")])
        self.assertEqual(v["da_decidere"], 1)

    def prima(self, note, gioco="Le Mans Ultimate"):
        return U.vista_prima(note, self.laps, lambda a, p: [], traccia_di, lambda p: CURVE, "Imola", AUTO, PISTA, gioco, 90 * 60)

    def test_prima_titolo_e_ordine_di_utilita(self):
        peggio = giri([100000] * 10, ts0=T0 - 86400 * 3, extra={5: 400, 6: 400, 7: 400})
        n_peggio = nota(5, peggio[4]["ts"] - 40, testo="Vecchia")
        v = U.vista_prima(self.n + [n_peggio], self.laps + peggio, lambda a, p: [], traccia_di, lambda p: CURVE, "Imola", AUTO, PISTA, "Le Mans Ultimate", 90 * 60)
        self.assertEqual(v["titolo"], "Appunti per Imola (4)")
        self.assertEqual(v["lista"][0]["esito"], "meglio")
        self.assertEqual([r["esito"] for r in v["lista"]][-1], "peggio")
        self.assertTrue(v["lista"][0]["contesto"].startswith("Passo gara, giro 5, 1:40.0"))

    def test_prima_non_mostra_i_fatti_ne_altre_auto_ne_altro_gioco(self):
        note = [dict(self.n[0], fatto=True), dict(self.n[1], auto="altra"), dict(self.n[2], gioco="ACC"), self.n[2].copy()]
        note[3]["id"] += 7
        v = self.prima(note)
        self.assertEqual(v["n"], 1)
        self.assertEqual(self.prima(note, gioco="ACC")["n"], 1)         # una nota senza gioco o con gioco uguale vale; con gioco diverso no

    def test_prima_nessuna_nota_nessuna_riga(self):
        v = self.prima([])
        self.assertEqual((v["n"], v["titolo"]), (0, ""))

    def test_telefono_ha_dopo_e_prima(self):
        r = U.riepilogo_telefono(self.n, self.laps, lambda a, p: [], traccia_di, lambda p: CURVE, lambda p: "Pista Y", 90 * 60)
        self.assertEqual((r["dopo"]["n"], r["prima"]["n"]), (3, 3))
        self.assertIsNone(U.riepilogo_telefono([], self.laps, lambda a, p: [], traccia_di, lambda p: CURVE, lambda p: "x", 90 * 60))


class TestFraseBox(unittest.TestCase):
    def lista(self):
        return [dict(id=1, testo="Aprire il gas prima all'uscita", giro_intero=False, curva_num="4", confermare=False, da_chiarire=False),
                dict(id=2, testo="Dubbio", giro_intero=True, confermare=True, da_chiarire=False),
                dict(id=3, testo="Guardare lontano", giro_intero=True, confermare=False, da_chiarire=False)]

    def test_la_prima_utile(self):
        self.assertEqual(U.frase_box(self.lista()), (1, "Appunto da ultima volta: Aprire il gas prima all'uscita (curva 4)."))

    def test_non_ripete_e_salta_i_dubbi(self):
        self.assertEqual(U.frase_box(self.lista(), {1})[0], 3)
        self.assertIsNone(U.frase_box(self.lista(), {1, 3}))

    def test_frase_breve(self):
        t = " ".join(["parola"] * 60)
        f = U.frase_box([dict(id=9, testo=t, giro_intero=True)])[1]
        self.assertLessEqual(len(f.split()), 4 + U.FRASE_BOX_PAROLE)


class TestArchivio(unittest.TestCase):
    def setUp(self):
        import tempfile
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.a = A.Appunti(os.path.join(t.name, "appunti.json"))
        self.a.aggiungi(dict(id=1, testo="Uno uno", ts=100))
        self.a.aggiungi(dict(id=2, testo="Due due", ts=200))

    def test_fatto_riapri_togli(self):
        self.assertTrue(self.a.segna_fatto(1))
        self.assertTrue(self.a.elenco()[0]["fatto"])
        self.assertTrue(self.a.segna_fatto(1, False))
        self.assertNotIn("fatto", self.a.elenco()[0])
        self.assertTrue(self.a.togli(2))
        self.assertEqual([x["id"] for x in self.a.elenco()], [1])
        self.assertFalse(self.a.togli(99))
        self.assertFalse(self.a.segna_fatto(99))

    def test_le_note_vecchie_non_spariscono_da_sole(self):
        self.a.aggiungi(dict(id=3, testo="Tre tre", ts=1))
        self.assertEqual(len(self.a.elenco()), 3)


class TestServer(Base):
    def setUp(self):
        super().setUp()
        self.stato = dict(LMU, auto=AUTO, pista=PISTA, nome_pista="Pista Y", in_box=False, velocita=120, sessione=1)
        self.laps = giri([100000] * 10, ts0=int(time.time()) - 1500, extra={5: -250, 6: -250, 7: -250, 8: -250, 9: -250})
        for p in (mock.patch.object(server, "giri_completi", lambda gioco="": [{k: v for k, v in g.items() if k != "_t"} for g in self.laps]),
                  mock.patch.object(server, "_appunti_strumenti", lambda: traccia_di_laps(self.laps)),
                  mock.patch.object(server, "_curve_pista", lambda pista: CURVE),
                  mock.patch.object(server, "in_pista_ora", lambda: False),
                  mock.patch.object(server, "_marche_di", lambda a, p: []),
                  mock.patch.object(server._lettore, "stato", lambda: self.stato)):
            p.start()
            self.addCleanup(p.stop)
        self.arch = server.appunti_dati()
        ts = self.laps[4]["ts"] - 40
        for n in (nota(5, ts, testo="Prima nota"), nota(5, ts + 1, curva=1, testo="Seconda nota")):
            self.arch.aggiungi(n)

    def test_vista_prima_e_dopo(self):
        d = server.appunti_vista("dopo")
        self.assertEqual((d["ok"], d["n"]), (True, 2))
        p = server.appunti_vista("prima")
        self.assertEqual(p["titolo"], "Appunti per Pista Y (2)")

    def test_in_pista_non_calcola(self):
        with mock.patch.object(server, "in_pista_ora", lambda: True):
            self.assertTrue(server.appunti_vista("prima")["occupato"])

    def test_tocchi(self):
        i = self.arch.elenco()[0]["id"]
        self.assertEqual(server.appunti_azione({"id": i, "azione": "fatto"}), {"ok": True})
        self.assertEqual(server.appunti_vista("prima")["n"], 1)               # il fatto non e' piu' tra gli appunti per la prossima volta
        self.assertEqual(server.appunti_vista("dopo")["n"], 2)                # ma in fine sessione c'e' ancora, e si puo' riaprire
        self.assertEqual(server.appunti_azione({"id": i, "azione": "riapri"}), {"ok": True})
        self.assertEqual(server.appunti_azione({"id": i, "azione": "togli"}), {"ok": True})
        self.assertEqual(server.appunti_vista("dopo")["n"], 1)
        for brutto in ({}, {"id": "x", "azione": "togli"}, {"id": True, "azione": "togli"}, {"id": 5, "azione": "boh"}, None):
            self.assertEqual(server.appunti_azione(brutto), {"ok": False})

    def test_il_testo_non_va_nel_registro(self):
        server.appunti_azione({"id": self.arch.elenco()[0]["id"], "azione": "fatto"})
        server.appunti_vista("dopo")
        log = os.path.join(self.dir, "simapex.log")
        if os.path.exists(log):
            self.assertNotIn("Prima nota", open(log, encoding="utf-8").read())

    def test_per_il_telefono(self):
        r = server.appunti_per_telefono()
        self.assertEqual((r["dopo"]["n"], r["prima"]["n"]), (2, 2))


def traccia_di_laps(laps):
    return lambda g: next((x["_t"] for x in laps if x["ts"] == g.get("ts")), None)


class TestAiBox(Base):
    def setUp(self):
        super().setUp()
        self.stato = dict(LMU, auto=AUTO, pista=PISTA, in_box=True, velocita=0)
        self.proposte = []
        server._appunto_box.update(nel_box=False, detti=set())
        self.addCleanup(lambda: server._appunto_box.update(nel_box=False, detti=set()))
        self.livello, self.sil = "essenziale", False
        lista = [dict(id=1, testo="Aprire il gas prima all'uscita", giro_intero=True, confermare=False, da_chiarire=False),
                 dict(id=2, testo="Guardare lontano", giro_intero=True, confermare=False, da_chiarire=False)]
        for p in (mock.patch.object(server, "appunti_vista", lambda quale, q=None: {"ok": True, "lista": lista}),
                  mock.patch.object(server, "silenzioso", lambda: self.sil),
                  mock.patch.object(server._regia, "proponi", lambda ev, ora=None: self.proposte.append(ev) or True)):
            p.start()
            self.addCleanup(p.stop)
        self._liv = server._regia.livello
        self.addCleanup(lambda: server._regia.imposta_livello(self._liv))
        server._regia.imposta_livello("essenziale")

    def test_una_frase_per_visita_poi_la_seguente(self):
        server._appunto_ai_box(self.stato)
        server._appunto_ai_box(self.stato)                  # ancora fermo nello stesso box: niente di nuovo
        self.assertEqual([p["testo"] for p in self.proposte], ["Appunto da ultima volta: Aprire il gas prima all'uscita."])
        self.assertEqual((self.proposte[0]["priorita"], self.proposte[0].get("richiesto")), (4, None))
        server._appunto_ai_box(dict(self.stato, in_box=False, velocita=200))      # esce in pista
        server._appunto_ai_box(self.stato)                                          # torna ai box
        self.assertEqual(self.proposte[1]["testo"], "Appunto da ultima volta: Guardare lontano.")

    def test_muto_e_silenzioso_niente(self):
        server._regia.imposta_livello("muto")
        server._appunto_ai_box(self.stato)
        self.assertEqual(self.proposte, [])
        server._regia.imposta_livello("essenziale")
        server._appunto_box.update(nel_box=False)
        self.sil = True
        server._appunto_ai_box(self.stato)
        self.assertEqual(self.proposte, [])

    def test_mai_in_pista(self):
        server._appunto_ai_box(dict(self.stato, in_box=False, velocita=150))
        server._appunto_ai_box(dict(self.stato, in_box=True, velocita=60))          # corsia box ma in movimento
        self.assertEqual(self.proposte, [])

    def test_la_regia_la_dice_solo_da_fermo_e_non_in_muto(self):
        from simapex import regia_radio
        r = regia_radio.Regia("essenziale", ora=lambda: 1000.0)
        ev = {"tipo": "appunto_box", "priorita": 4, "chiave": "appunto_box", "testo": "Appunto da ultima volta: x.", "valore": "a"}
        self.assertTrue(r.proponi(ev))
        self.assertIsNone(r.tick({"in_box": False, "velocita": 200, "freno": 1.0}, 1001.0))     # in frenata: aspetta
        self.assertEqual(r.tick({"in_box": True, "velocita": 0}, 1002.0)["chiave"], "appunto_box")
        m = regia_radio.Regia("muto", ora=lambda: 1000.0)
        self.assertFalse(m.proponi(dict(ev)))


class TestFile(unittest.TestCase):
    def test_file_condiviso_e_collegato(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = open(os.path.join(base, "telefono", "appunti-ui.js"), encoding="utf-8").read()
        for k in ("dopoHtml", "primaHtml", "aggancia", "data-apaz"):
            self.assertIn(k, js)
        self.assertNotIn("fetch(", js)                       # il file disegna soltanto: i dati e i tocchi li porta chi lo usa
        pc = open(os.path.join(base, "simapex", "web", "index.html"), encoding="utf-8").read()
        self.assertIn("/appunti-ui.js", pc)
        for k in ("apPistaP", "apPrimaS", "apDopoS"):
            self.assertIn(k, pc)
        tel = open(os.path.join(base, "telefono", "index.html"), encoding="utf-8").read()
        self.assertIn('src="appunti-ui.js"', tel)
        self.assertIn("appunti-ui.js", open(os.path.join(base, "telefono", "sw.js"), encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
