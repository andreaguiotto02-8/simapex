# -*- coding: utf-8 -*-
"""Telefono come comando: chiave, solo richieste permesse, comandi veloci, confronto giri, niente chiavi online."""
import http.client
import json
import math
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from simapex import confronto, consulta, rete, server, tracce

AUTO, PISTA = "lmu_ferrari_296_lmgt3", "lmu_monza_finta"


def dati_finti(cartella):
    """Due sessioni con disegno della pista: nella seconda si perde tempo in due punti."""
    os.makedirs(os.path.join(cartella, "tracce"), exist_ok=True)
    os.makedirs(os.path.join(cartella, "piste"), exist_ok=True)
    giri, tt = [], []
    for k, (ts, lenti) in enumerate([(1000000, ()), (1000100, (0.6,)), (1200000, (0.2, 0.6)), (1200100, (0.2, 0.6, 0.85))]):
        t, v, f, g, m, ora = [0.0], [], [], [], [], 0.0
        for i in range(tracce.N):
            p = i / float(tracce.N)
            vel = 250 - 140 * max(0.0, math.sin(p * math.pi * 8)) ** 4
            frena = max(0.0, math.sin(p * math.pi * 8 + 0.5)) ** 6
            for x in lenti:
                if abs(p - x) < 0.04:
                    vel -= 18
                    frena = min(1.0, frena + 0.3)
            ora += 5793.0 / tracce.N / (vel / 3.6) * 1000
            t.append(round(ora))
            v.append(round(vel))
            f.append(round(frena, 2))
            g.append(round(max(0.0, 1 - frena * 1.5), 2))
            m.append(max(2, min(6, int(vel // 40))))
        tt.append({"tempo_ms": t[-1], "t": t, "v": v, "f": f, "g": g, "m": m, "ts": ts, "giro": k + 1})
        giri.append({"auto": AUTO, "pista": PISTA, "tempo_ms": t[-1], "ts": ts, "sess": 0, "carburante": 60 - k * 3})
    with open(os.path.join(cartella, "tracce", "%s__%s.json" % (AUTO, PISTA)), "w") as fh:
        json.dump({"giri": tt, "migliore": min(tt, key=lambda x: x["tempo_ms"])}, fh)
    a = [i / 400.0 * 2 * math.pi for i in range(400)]
    with open(os.path.join(cartella, "piste", PISTA + ".json"), "w") as fh:
        json.dump({"x": [800 * math.cos(x) + 180 * math.cos(3 * x) for x in a], "z": [450 * math.sin(x) + 90 * math.sin(2 * x) for x in a],
                   "lunghezza_m": 5793}, fh)
    with open(os.path.join(cartella, "stile.json"), "w") as fh:
        json.dump(giri, fh)
    return giri


class Pezzi(unittest.TestCase):
    def test_solo_rete_di_casa(self):
        for ip in ("192.168.1.20", "10.0.0.5", "172.20.1.1", "127.0.0.1"):
            self.assertTrue(rete.indirizzo_di_casa(ip), ip)
        for ip in ("8.8.8.8", "93.40.1.2", "", "pippo"):
            self.assertFalse(rete.indirizzo_di_casa(ip), ip)

    def test_vista_sveglia_subito(self):
        v = rete.Vista()
        rev = v.copia()["rev"]
        esito = {}
        t = threading.Thread(target=lambda: esito.update(v.aspetta(rev, 5.0), t=time.time()))
        t.start()
        time.sleep(0.05)
        t0 = time.time()
        v.cambia({"df_passo": 2, "schermo": "inventato"}, da="tel")
        t.join(2)
        self.assertLess(esito["t"] - t0, 0.5)
        self.assertEqual((esito["df_passo"], esito["schermo"], esito["da"]), (2, "adesso", "tel"))

    def test_codice_da_inquadrare(self):
        u = rete.url_abbinamento(rete.nuova_chiave(), "192.168.100.200")
        self.assertIn("#c=", u)
        self.assertIn("<svg", rete.qr_svg(u))

    def test_confronto_e_consultazione(self):
        with tempfile.TemporaryDirectory() as c:
            giri = dati_finti(c)
            tr = tracce.Tracce(os.path.join(c, "tracce"))
            piste = os.path.join(c, "piste")
            lista = tracce.lista_giri(tr, AUTO, PISTA)
            r = confronto.confronta(tr, AUTO, PISTA, lista[0]["k"], "@record", piste)
            self.assertGreater(r["totale_ms"], 0)
            self.assertEqual(len(r["peggiori"]), 3)
            self.assertTrue(r["a"]["m"] and r["disegno"])
            self.assertEqual(len(confronto.elenco(tr, giri, piste)[0]["sessioni"]), 2)
            d = consulta.costruisci(tr, giri, piste, versione="x")
            self.assertTrue(d["piste"][0]["confronti"] and d["piste"][0]["disegno"])
            self.assertLess(len(json.dumps(d)), consulta.MAX_BYTE)

    def test_marcia_nei_giri_nuovi(self):
        camp = [(i / 400.0, i * 100.0, 100, 0, 1, 3) for i in range(400)]
        g = tracce.costruisci(camp, 40000, 40000)
        self.assertEqual(g["m"][10], 3)
        self.assertEqual([tracce.marcia_numero(x) for x in ("R", "N", "4", "?")], [-1, 0, 4, None])


class Porta(unittest.TestCase):
    """La porta del telefono vera, su un indirizzo locale."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.cartella = t.name
        dati_finti(t.name)
        for p in (mock.patch.object(server, "cartella_dati", lambda: self.cartella), mock.patch.object(server, "_stile", [None]),
                  mock.patch.object(server, "_tr", [None]), mock.patch.object(server, "_limite_rete", rete.Limitatore()),
                  mock.patch.object(server, "in_pista_ora", lambda: False)):
            p.start()
            self.addCleanup(p.stop)
        server.salva_impostazioni({"gh_token": "segreto-github", "claude_key": "segreto-claude"})
        self.srv = server.ServerUnico(("127.0.0.1", 0), server.GestoreRete)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.k = server.chiave_rete()

    def chiedi(self, percorso, corpo=None, chiave=True, intestazioni=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        h = dict(intestazioni or {})
        if chiave:
            h["X-Simapex"] = self.k
        c.request("POST" if corpo is not None else "GET", percorso, None if corpo is None else json.dumps(corpo), h)
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, b

    def test_senza_chiave_niente(self):
        for p in ("/api/stato", "/api/adesso", "/api/confronto/elenco", "/api/m/consulta", "/api/m/telefono", "/api/m/gare"):
            self.assertEqual(self.chiedi(p, chiave=False)[0], 401, p)
        self.assertEqual(self.chiedi("/api/m/vista", {"cruscotto": True}, chiave=False)[0], 401)
        for p in ("/m", "/confronto.js", "/api/m/ping"):
            self.assertEqual(self.chiedi(p, chiave=False)[0], 200, p)

    def test_cose_vietate_anche_con_la_chiave(self):
        for p in ("/api/chiudi", "/api/chiave", "/api/m/rete", "/api/dialoghi"):
            self.assertEqual(self.chiedi(p, {})[0], 403, p)
        self.assertEqual(self.chiedi("/api/m/info")[0], 404)       # il codice di abbinamento si vede solo sul PC
        self.assertEqual(self.chiedi("/api/m/vista", {"cruscotto": True}, intestazioni={"Origin": "http://male.example"})[0], 403)

    def test_contatori_uso_solo_nomi_e_numeri(self):
        """d03: il telefono manda solo contatori; testi, cifre nei nomi strani e app sconosciute non passano."""
        inviati, arrivato = [], threading.Event()
        with mock.patch.object(server.invio, "carica_file", lambda *a: (inviati.append(a), arrivato.set())):
            corpo = {"app": "simapex", "v": "0.74.0", "giorno": "2026-12-09",
                     "dati": {"s": {"home": 3, "Ciao Otto, il mio tempo è 1:42": 1}, "t": {"comanda-pc": 2}, "ok": {"comanda-pc": 1},
                              "tocchi": {"comanda-pc": [1, 1], "x": "testo"}, "err": {"rete": True}, "segreto": {"a": 1}}}
            s, b = self.chiedi("/api/m/uso", corpo)
            self.assertEqual((s, json.loads(b)), (200, {"ok": True}))
            self.assertEqual(self.chiedi("/api/m/uso", dict(corpo, app="altra"))[1], b'{"ok": false}')
            self.assertEqual(self.chiedi("/api/m/uso", dict(corpo, giorno="oggi"))[1], b'{"ok": false}')
            self.assertEqual(self.chiedi("/api/m/uso", corpo, chiave=False)[0], 401)
            self.assertTrue(arrivato.wait(5))
            time.sleep(0.2)
        self.assertEqual(len(inviati), 1)
        percorso, testo = inviati[0][2], inviati[0][3]
        self.assertEqual(percorso, "uso/simapex-2026-12-09.json")
        d = json.loads(testo)["dati"]
        self.assertEqual(d["s"], {"home": 3})
        self.assertEqual(d["tocchi"], {"comanda-pc": [1, 1]})
        self.assertEqual(d["err"], {})
        self.assertNotIn("segreto", d)
        self.assertNotIn("Otto", testo)

    def test_comando_e_confronto(self):
        t0 = time.time()
        s, b = self.chiedi("/api/m/vista", {"df_passo": 1, "leggi": 1})
        self.assertLess(time.time() - t0, 0.5)
        self.assertEqual((s, json.loads(b)["da"]), (200, "tel"))
        s, b = self.chiedi("/api/confronto/elenco")
        p = json.loads(b)["coppie"][0]
        s, b = self.chiedi("/api/confronto?auto=%s&pista=%s&a=%s&b=@record" % (p["auto"], p["pista"], p["giri"][0]["k"]))
        self.assertTrue(json.loads(b)["confronto"]["peggiori"])

    def test_niente_chiavi_nel_pacchetto_online(self):
        with mock.patch.object(server, "_cache_consulta", {"t": 0.0, "d": None}):
            testo = json.dumps(server.consulta_ora())
        for segreto in (self.k, "segreto-github", "segreto-claude"):
            self.assertNotIn(segreto, testo)

    def test_impostazioni_rotte_non_si_riscrivono(self):
        server._chiave_cache.clear()
        with open(os.path.join(self.cartella, "impostazioni.json"), "w") as fh:
            fh.write("{rotto")
        self.assertEqual(server.chiave_rete(), "")
        self.assertEqual(self.chiedi("/api/stato")[0], 401)


class SchermateDiPrima(unittest.TestCase):
    """08/12: il telefono-comando aveva perso Oggi, Piste, Calendario e community. Non deve ricapitare."""

    def setUp(self):
        with open(server.percorso_telefono("index.html"), encoding="utf-8") as f:
            self.pagina = f.read()

    def test_menu_e_schermate(self):
        # 10/12 (0.74.0, modello comune): una sola barra Home · Piste · Carriera · Altro; tutte le schermate di prima restano
        for pezzo in ("const PRINC=['pista','sessione','calendario','setupbox']",
                      "SEZ=PRINC.concat(['carriera','imp','home','piste','altro','rot','comanda','collega','calendario','gare','setup','setupbox','setupv','giri','storico','imp','novita','profilo','comeandata','passate','richieste','allena','tcomm','cruscotto','lezioni','prepost','guidam','sessg'])", "Setup ai box", "sx_spunte",
                      "Comanda il PC", "Prossima sessione", "Prossima gara", "Il tuo migliore", "Più veloci", "Confronta con il tuo migliore", "Come funziona", "Annulla",
                      "Primo della community", "Tu rispetto al primo", "p.obiettivo.fase", "Nessuna gara in programma.",
                      "Cerca una pista", "Punti deboli", "Setup provati", "Note dell’ingegnere", "Mostra tutte", "data-pauto",
                      "DOMANDE=", "data-df=\"fatto\"", "data-segui", "data-voce", "/api/m/gare", "ConfrontoSX.calcola", "pc/risposte/", "pc/giri/indice.json", "pc/gare.json", "pc/rotazioni.json", "Rotazione circuiti"):
            self.assertIn(pezzo, self.pagina, pezzo)
        self.assertNotIn('id="hamb"', self.pagina)       # niente più tre lineette: una sola navigazione

    def test_a_guida_in_corso_non_si_calcola_e_non_si_scarica(self):
        with mock.patch.object(server, "in_pista_ora", return_value=True), \
                mock.patch.object(server.telefono, "costruisci") as costruisci, \
                mock.patch.object(server.calendario, "eventi") as eventi, \
                mock.patch.dict(server._cache_telefono, {"t": 0.0, "d": None}):
            self.assertIsNone(server.telefono_ora())
            self.assertEqual(server.gare_ora(), {"occupato": True})
        costruisci.assert_not_called()
        eventi.assert_not_called()


if __name__ == "__main__":
    unittest.main()
