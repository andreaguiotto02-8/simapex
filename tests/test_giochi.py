import json, os, tempfile, time, unittest

from simapex import consulta, giochi, squadra, telefono
from simapex.stile import RegistroStile


def scrivi(c, nome, d):
    with open(os.path.join(c, nome), "w", encoding="utf-8") as f:
        json.dump(d, f)


def leggi(c, nome):
    with open(os.path.join(c, nome), "r", encoding="utf-8") as f:
        return json.load(f)


class TestAssegnazione(unittest.TestCase):
    def test_nomi(self):
        self.assertEqual(giochi.normalizza("LMU"), giochi.LMU)
        self.assertEqual(giochi.normalizza("Le Mans Ultimate"), giochi.LMU)
        self.assertEqual(giochi.normalizza("f1"), giochi.F1)
        self.assertEqual(giochi.normalizza("F1 25"), giochi.F1)
        self.assertEqual(giochi.normalizza("acc"), giochi.ACC)
        self.assertEqual(giochi.normalizza("boh"), "")
        self.assertEqual(giochi.normalizza(None), "")

    def test_dal_giro(self):
        self.assertEqual(giochi.di({"auto": "lmu_ferrari", "pista": "lmu_monza"}), giochi.LMU)
        self.assertEqual(giochi.di({"auto": "f1_mclaren", "pista": "f1_spa"}), giochi.F1)
        self.assertEqual(giochi.di({"auto": "ferrari_296_gt3", "pista": "monza"}), giochi.ACC)
        self.assertEqual(giochi.di({"gioco": "F1 25", "auto": "x", "pista": "y"}), giochi.F1)
        self.assertEqual(giochi.di({}), "")

    def test_filtra(self):
        g = [{"auto": "a", "pista": "b"}, {"auto": "lmu_a", "pista": "lmu_b"}, {"gioco": "F1 25", "auto": "q"}]
        self.assertEqual(len(giochi.filtra(g, "ACC")), 1)
        self.assertEqual(len(giochi.filtra(g, "LMU")), 1)
        self.assertEqual(len(giochi.filtra(g, "")), 3)

    def test_giro_nuovo_porta_il_gioco(self):
        with tempfile.TemporaryDirectory() as c:
            r = RegistroStile(os.path.join(c, "stile.json"))
            r.auto, r.pista, r.gioco = "lmu_a", "lmu_b", "Le Mans Ultimate"
            r.n = 300
            r.giro = 0
            r._chiudi({"ultimo_giro_ms": 90000})
            self.assertEqual(r.giri[-1]["gioco"], giochi.LMU)


class TestMigrazione(unittest.TestCase):
    def prepara(self, c):
        scrivi(c, "stile.json", [{"auto": "ferrari_296_gt3", "pista": "monza", "tempo_ms": 1, "ts": 1},
                                 {"auto": "lmu_oreca", "pista": "lmu_spa", "tempo_ms": 2, "ts": 2},
                                 {"auto": "f1_ferrari", "pista": "f1_monza", "tempo_ms": 3, "ts": 3},
                                 {"auto": None, "pista": None, "tempo_ms": 4, "ts": 4}])
        scrivi(c, "calendario.json", [{"id": 1, "quando": "2026-12-20 21:00", "titolo": "Gara a Spa con la F1", "nota": ""},
                                      {"id": 2, "quando": "2026-12-21 21:00", "titolo": "sera libera", "nota": ""}])
        scrivi(c, "carriera.json", {"profilo": {}, "giochi": {}})

    def test_assegna_copia_e_non_perde(self):
        with tempfile.TemporaryDirectory() as c:
            self.prepara(c)
            prima = leggi(c, "stile.json")
            r = giochi.migra(c, "0.73.0")
            dopo = leggi(c, "stile.json")
            self.assertEqual(len(dopo), 4)
            self.assertEqual([x["gioco"] for x in dopo], [giochi.ACC, giochi.LMU, giochi.F1, giochi.LMU])
            self.assertTrue(dopo[3]["gioco_incerto"])
            self.assertEqual(leggi(os.path.join(c, r["copia"]), "stile.json"), prima)      # la copia è quella di prima
            self.assertEqual(leggi(c, "calendario.json")[0]["gioco"], giochi.F1)
            self.assertEqual(leggi(c, "calendario.json")[1]["gioco"], giochi.LMU)
            self.assertEqual(r["da_rivedere"], 2)
            self.assertIn("2 voci", giochi.nota_novita(c))
            giochi.segna_vista(c)
            self.assertEqual(giochi.nota_novita(c), "")

    def test_si_fa_una_volta_sola(self):
        with tempfile.TemporaryDirectory() as c:
            self.prepara(c)
            giochi.migra(c, "0.73.0")
            nuovo = leggi(c, "stile.json") + [{"auto": "ferrari_296_gt3", "pista": "monza", "gioco": "ACC", "tempo_ms": 9, "ts": 9}]
            scrivi(c, "stile.json", nuovo)
            giochi.migra(c, "0.73.0")
            self.assertEqual(len(leggi(c, "stile.json")), 5)
            self.assertEqual(len(os.listdir(os.path.join(c, "copia_prima_della_divisione_giochi"))), 3)

    def test_senza_dati(self):
        with tempfile.TemporaryDirectory() as c:
            r = giochi.migra(c, "0.73.0")
            self.assertEqual(r["da_rivedere"], 0)
            self.assertEqual(giochi.nota_novita(c), "")


class TestPacchetti(unittest.TestCase):
    GIRI = [{"auto": "ferrari_296_gt3", "pista": "monza", "tempo_ms": 90000, "ts": 100},
            {"auto": "lmu_oreca", "pista": "lmu_spa", "tempo_ms": 120000, "ts": 200},
            {"auto": "f1_ferrari", "pista": "f1_monza", "tempo_ms": 80000, "ts": 300}]

    def test_telefono_piste_per_gioco(self):
        with tempfile.TemporaryDirectory() as c:
            d = telefono.costruisci(c, self.GIRI, "1")
            self.assertEqual(sorted(p["gioco"] for p in d["piste"]), sorted(giochi.GIOCHI))
            self.assertEqual(set(d["prossimo_per_gioco"]), set(giochi.GIOCHI))
            json.dumps(d)

    def test_consulta_non_mescola(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as c,                 mock.patch.object(consulta, "_confronti_pronti", lambda *a: []):
            d = consulta.costruisci(None, self.GIRI * 8, c, {}, [], {}, "1", carriere={"ACC": {"livello": "x"}}, ultimo_gioco="F1 25", nota_giochi="n")
            self.assertEqual({p["gioco"] for p in d["piste"]}, set(giochi.GIOCHI))
            self.assertEqual(d["ultimo_gioco"], "F1 25")
            self.assertEqual(d["carriere"]["ACC"]["livello"], "x")


class TestSquadraPerGioco(unittest.TestCase):
    def test_vista_di_un_gioco_non_prende_quello_di_un_altro(self):
        with tempfile.TemporaryDirectory() as c:
            s = squadra.Squadra(c)
            for gioco, auto in (("Le Mans Ultimate", "lmu_a"), ("ACC", "gt3")):
                s._combo({"gioco": gioco, "auto": auto, "pista": "p", "nome_auto": auto, "nome_pista": "P", "classe": None, "sessione": 1})
            self.assertEqual(s.vista(None, "Le Mans Ultimate")["gioco"], "Le Mans Ultimate")
            self.assertEqual(s.vista(None, "ACC")["gioco"], "ACC")
            self.assertTrue(s.vista(None, "F1 25")["vuoto"])
            s.scegli_ultima("Le Mans Ultimate")
            self.assertEqual(s.vista()["gioco"], "Le Mans Ultimate")
            # gioco aperto diverso da quello scelto: non si usa
            live = {"gioco": "ACC", "auto": "gt3", "pista": "p", "collegato": True}
            self.assertEqual(s.vista(live, "Le Mans Ultimate")["gioco"], "Le Mans Ultimate")


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- dal telefono: ogni gioco vede solo il suo
import http.client
import threading
from unittest import mock

from simapex import rete, server


class PortaGiochi(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.cartella = t.name
        scrivi(t.name, "stile.json", [
            {"auto": "ferrari_296_gt3", "pista": "monza", "tempo_ms": 90000, "ts": 1000000, "sess": 0, "gioco": "ACC"},
            {"auto": "ferrari_296_gt3", "pista": "monza", "tempo_ms": 90500, "ts": 1000100, "sess": 0, "gioco": "ACC"},
            {"auto": "lmu_oreca", "pista": "lmu_spa", "tempo_ms": 120000, "ts": 1100000, "sess": 0},       # senza gioco: lo si capisce dal nome
            {"auto": "lmu_oreca", "pista": "lmu_spa", "tempo_ms": 119000, "ts": 1100100, "sess": 0},
            {"auto": "f1_ferrari", "pista": "f1_monza", "tempo_ms": 80000, "ts": 1200000, "sess": 0, "gioco": "F1 25"}])
        for p in (mock.patch.object(server, "cartella_dati", lambda: self.cartella), mock.patch.object(server, "_stile", [None]),
                  mock.patch.object(server, "_tr", [None]), mock.patch.object(server, "_limite_rete", rete.Limitatore()),
                  mock.patch.object(server, "in_pista_ora", lambda: False), mock.patch.object(server, "_cache_consulta", {"t": 0.0, "d": None}),
                  mock.patch.object(server, "_cache_telefono", {"t": 0.0, "d": None}), mock.patch.object(server, "_box", [None], create=True)):
            p.start()
            self.addCleanup(p.stop)
        server.salva_impostazioni({})
        giochi.migra(self.cartella, "test")
        self.srv = server.ServerUnico(("127.0.0.1", 0), server.GestoreRete)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.k = server.chiave_rete()

    def chiedi(self, percorso, corpo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=20)
        c.request("POST" if corpo is not None else "GET", percorso, None if corpo is None else json.dumps(corpo), {"X-Simapex": self.k})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, json.loads(b)

    def test_sessioni_per_gioco(self):
        for g, auto, n in (("ACC", "ferrari_296_gt3", 1), ("Le Mans Ultimate", "lmu_oreca", 1), ("F1 25", "f1_ferrari", 1)):
            st, d = self.chiedi("/api/sessioni?g=" + g.replace(" ", "%20"))
            self.assertEqual(st, 200)
            self.assertEqual([x["auto"] for x in d["sessioni"]], [auto] * n, g)
        st, d = self.chiedi("/api/sessioni")
        self.assertEqual(len(d["sessioni"]), 3)

    def test_migrazione_ha_dato_il_gioco(self):
        self.assertEqual([x["gioco"] for x in leggi(self.cartella, "stile.json")], ["ACC", "ACC", "Le Mans Ultimate", "Le Mans Ultimate", "F1 25"])

    def test_pacchetto_consultazione_diviso(self):
        st, d = self.chiedi("/api/m/consulta")
        self.assertEqual(st, 200)
        self.assertEqual({p["gioco"] for p in d["piste"]}, set(giochi.GIOCHI))
        self.assertEqual(set(d["carriere"]), set(giochi.GIOCHI))
        for g in giochi.GIOCHI:
            self.assertEqual(d["carriere"][g].get("gioco"), g)
        self.assertEqual(d["ultimo_gioco"], "F1 25")
        st, t = self.chiedi("/api/m/telefono")
        self.assertEqual({p["gioco"] for p in t["piste"]}, set(giochi.GIOCHI))

    def test_confronto_e_setup_per_gioco(self):
        st, d = self.chiedi("/api/confronto/elenco?g=ACC")
        self.assertTrue(all(c["auto"] == "ferrari_296_gt3" for c in d["coppie"]))
        st, d = self.chiedi("/api/dafare?g=F1%2025")
        self.assertTrue(d.get("vuoto") or d.get("gioco") == "F1 25")

    def test_gioco_sconosciuto_non_passa(self):
        self.chiedi("/api/m/vista", {"gioco": "ACC"})
        st, v = self.chiedi("/api/m/vista", {"gioco": "Gioco Inventato"})
        self.assertEqual(v["gioco"], "ACC")
