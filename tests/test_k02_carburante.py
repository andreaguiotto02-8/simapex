# -*- coding: utf-8 -*-
"""k02 (1.4.2): calcolatore di carburante. Dati INVENTATI sul modello vero di Otto: Sebring, Ferrari 296 LMGT3, gara 27/12 mattina,
~3,65 L e ~4,3% di energia a giro, giri da 2:06-2:07 -> 20 minuti = 44 L / 52%."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from simapex import analisi, benzina_gara, telefono

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTO, PISTA = "lmu_ferrari_296_lmgt3", "lmu_sebring"


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


def node():
    n = shutil.which("node") or r"C:\Users\andre\AppData\Local\Programs\nodejs\node.exe"
    if not os.path.exists(n) and not shutil.which("node"):
        raise unittest.SkipTest("node non trovato")
    return n


def giro(i, tempo=126500, ts0=1000, **extra):
    g = {"auto": AUTO, "pista": PISTA, "tempo_ms": tempo, "ts": ts0 + i * 127, "sess": 2, "giro": i + 1, "serbatoio": 100.0, "lung": 6020}
    g.update(extra)
    return g


def giri_sebring(n=8, con_campo=True):
    out = []
    for i in range(n):
        t = 126000 + (i % 2) * 1000        # 2:06,0 / 2:07,0 -> media 126,5
        e = {"consumo": {"l": 3.65, "e": 4.3}} if con_campo else {"carburante": round(90 - 3.65 * i, 2), "energia": round(100 - 4.3 * i, 2)}
        out.append(giro(i, tempo=t, **e))
    return out


class ConsumoSalvatoColGiroTest(unittest.TestCase):
    def test_il_giro_porta_il_suo_consumo(self):
        with tempfile.TemporaryDirectory() as t:
            a = analisi.Analisi(t)
            a.carb0, a.en0 = 60.0, 80.0
            g = {}
            a._consumo({"carburante": 56.35, "energia_virtuale": 75.7}, g)
            self.assertEqual(g["consumo"], {"l": 3.65, "e": 4.3})

    def test_dopo_un_rifornimento_non_si_scrive(self):
        with tempfile.TemporaryDirectory() as t:
            a = analisi.Analisi(t)
            a.carb0, a.en0 = 10.0, 20.0
            g = {}
            a._consumo({"carburante": 80.0, "energia_virtuale": 100.0}, g)
            self.assertNotIn("consumo", g)
            a.carb0 = a.en0 = None      # ACC/F1 senza energia o gioco appena collegato
            a._consumo({"carburante": 30.0}, g)
            self.assertNotIn("consumo", g)

    def test_giro_intero_salva_il_campo_e_non_cambia_il_resto(self):
        with tempfile.TemporaryDirectory() as t:
            a = analisi.Analisi(t)

            def d(n, carb, en, pos):
                return {"collegato": True, "auto": AUTO, "pista": PISTA, "sessione": 2, "giri_completati": n, "pos_norm": pos, "velocita": 150,
                        "carburante": carb, "energia_virtuale": en, "stato_codice": 2, "ultimo_giro_ms": 126500, "gioco": "Le Mans Ultimate"}
            a.alimenta(d(3, 60.0, 80.0, 0.0))
            a.sporco = False
            for i in range(300):
                a.alimenta(d(3, 60.0 - i * 0.01, 80.0, i / 300.0))
            a.alimenta(d(4, 56.35, 75.7, 0.0))
            self.assertEqual(len(a.giri), 1)
            self.assertEqual(a.giri[0]["consumo"], {"l": 3.65, "e": 4.3})
            self.assertEqual(a.giri[0]["tempo_ms"], 126500)


class MisuraTest(unittest.TestCase):
    def test_numeri_di_sebring(self):
        m = benzina_gara.misura(giri_sebring(), AUTO, PISTA)
        self.assertEqual(m["consumo"], 3.65)
        self.assertEqual(m["energia"], 4.3)
        self.assertEqual(m["giro_s"], 126.5)
        self.assertEqual(m["n"], 8)
        self.assertEqual(m["serbatoio"], 100.0)

    def test_giri_vecchi_senza_campo_si_ricavano_dai_due_numeri(self):
        m = benzina_gara.misura(giri_sebring(con_campo=False), AUTO, PISTA)
        self.assertAlmostEqual(m["consumo"], 3.65, places=2)
        self.assertAlmostEqual(m["energia"], 4.3, places=2)
        self.assertEqual(m["n"], 7)      # 8 giri attaccati = 7 differenze

    def test_esclude_box_sporchi_e_oltre_il_107(self):
        g = giri_sebring()
        g.append(giro(8, tempo=190000, consumo={"l": 1.0, "e": 1.0}))                # rientro lento ai box
        g.append(giro(9, tempo=126500, sporco=True, consumo={"l": 9.0, "e": 9.0}))   # giro sporco
        g.append(giro(10, tempo=126500, valido=False, consumo={"l": 9.0, "e": 9.0}))  # annullato dal gioco
        g.append(giro(11, tempo=134000, consumo={"l": 9.0, "e": 9.0}))               # 105,9%: dentro, ma e' un giro vero
        m = benzina_gara.misura(g, AUTO, PISTA)
        self.assertEqual(m["n"], 9)
        self.assertEqual(m["n_giri"], 9)
        self.assertGreater(m["consumo"], 3.65)      # il giro a 134 s e' ammesso e pesa (9 L finti): conferma che gli altri sono fuori
        g.pop()
        m = benzina_gara.misura(g, AUTO, PISTA)
        self.assertEqual((m["consumo"], m["energia"], m["giro_s"], m["n"]), (3.65, 4.3, 126.5, 8))

    def test_il_rifornimento_non_e_consumo(self):
        for buco in (400, 0):       # fermata ai box (con un buco di tempo) oppure salto del pieno senza buco: in tutti e due i casi non e' consumo
            g = giri_sebring(con_campo=False)
            for i, x in enumerate(g[4:], start=4):
                x["carburante"] = round(95.0 - 3.65 * (i - 4), 2)
                x["ts"] += buco
            m = benzina_gara.misura(g, AUTO, PISTA)
            self.assertAlmostEqual(m["consumo"], 3.65, places=1)

    def test_senza_dati_di_consumo(self):
        g = [giro(i, tempo=126500 + i * 10) for i in range(4)]
        m = benzina_gara.misura(g, AUTO, PISTA)
        self.assertIsNone(m["consumo"])
        self.assertIsNone(benzina_gara.misura(g, "altra", PISTA))

    def test_stima_dalle_altre_piste_della_stessa_auto(self):
        monza = [giro(i, ts0=500000, consumo={"l": 3.0, "e": 3.0}, lung=5781, pista="lmu_monza") for i in range(6)]
        for x in monza:
            x["pista"] = "lmu_monza"
        qui = [giro(i, ts0=900000, lung=5781 * 2) for i in range(3)]
        for x in qui:
            x["pista"] = "lmu_spa"
        r = benzina_gara.per_telefono(monza + qui, AUTO, "lmu_spa")
        self.assertTrue(r["stima"])
        self.assertAlmostEqual(r["consumo"], 6.0, places=1)
        r2 = benzina_gara.per_telefono(monza + qui, AUTO, "lmu_monza")
        self.assertFalse(r2["stima"])

    def test_dentro_il_riassunto_del_telefono(self):
        with tempfile.TemporaryDirectory() as t:
            d = telefono.costruisci(t, giri_sebring(), "1.4.2")
            c = d["piste"][0]["carb"]
            self.assertEqual((c["consumo"], c["energia"], c["giro_s"], c["n"], c["stima"]), (3.65, 4.3, 126.5, 8, False))
            json.dumps(d)


SCRIPT = """const C=require(process.argv[1]);const a=JSON.parse(process.argv[2]);let o;
if(a.cmd==='calcola')o=C.calcola(a.c,a.min,a.tipo);
else if(a.cmd==='html'){const p=a.piste;o=C.html(p,C.iniziale(p,a.salvato),{pista:x=>'P '+x,auto:v=>v.nome_auto||v.auto})}
else if(a.cmd==='elenco')o=C.elencoPiste(a.piste).map(x=>[x.pista,x.auto.map(v=>v.auto)]);
else if(a.cmd==='iniziale')o=C.iniziale(a.piste,a.salvato);
console.log(JSON.stringify(o));"""

CARB = {"giro_s": 126.5, "consumo": 3.65, "energia": 4.3, "serbatoio": 100.0, "n": 8, "stima": False}


def js(**a):
    r = subprocess.run([node(), "-e", SCRIPT, os.path.join(RADICE, "telefono", "carburante.js"), json.dumps(a)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class CalcoloTest(unittest.TestCase):
    def test_sebring_20_minuti_gara_44_litri_52_per_cento(self):
        r = js(cmd="calcola", c=CARB, min=20, tipo="gara")
        self.assertEqual(r["giri"], 12)            # 1200/126,5 = 9,5 -> 10, +1 giro in corso, +1 di scorta
        self.assertEqual(r["litri"], 44)
        self.assertEqual(r["energia"], 52)
        self.assertEqual(r["soste"], 0)
        self.assertFalse(r["stima"])
        self.assertEqual(r["n"], 8)

    def test_qualifica_e_prove_un_giro_solo_in_piu(self):
        for tipo in ("qualifica", "prove"):
            r = js(cmd="calcola", c=CARB, min=20, tipo=tipo)
            self.assertEqual(r["giri"], 11)
            self.assertEqual(r["litri"], 41)       # 11 x 3,65 = 40,15 -> 41
            self.assertEqual(r["energia"], 48)     # 47,3 -> 48

    def test_arrotonda_per_eccesso_senza_errori_di_virgola(self):
        r = js(cmd="calcola", c={"giro_s": 100, "consumo": 3.7, "n": 3}, min=8, tipo="qualifica")   # 5 giri + 1 = 6? 480/100=4,8 -> 5, +1 = 6 -> 22,2
        self.assertEqual(r["litri"], 23)
        r = js(cmd="calcola", c={"giro_s": 60, "consumo": 3.7, "n": 3}, min=8, tipo="qualifica")    # 8 + 1 = 9 giri esatti? 480/60=8 -> 8+1 -> 33,3
        self.assertEqual(r["giri"], 9)
        r = js(cmd="calcola", c={"giro_s": 60, "consumo": 3.7, "n": 3}, min=9, tipo="qualifica")    # 9+1 = 10 giri x 3,7 = 37 esatti, non 38
        self.assertEqual(r["litri"], 37)

    def test_gara_lunga_serve_una_sosta_e_quanto_mettere_in_ogni_stint(self):
        r = js(cmd="calcola", c=CARB, min=60, tipo="gara")     # 3600/126,5 = 28,46 -> 29 + 2 = 31 giri; pieno 100/4,3 = 23 giri
        self.assertEqual(r["giri"], 31)
        self.assertEqual(r["soste"], 1)
        self.assertEqual([s["giri"] for s in r["stint"]], [16, 15])
        self.assertEqual([s["litri"] for s in r["stint"]], [59, 55])
        self.assertEqual([s["energia"] for s in r["stint"]], [69, 65])
        self.assertEqual(r["litri"], 59)

    def test_il_pieno_del_serbatoio_conta(self):
        c = dict(CARB, energia=None, serbatoio=50.0)           # 50/3,65 = 13 giri a pieno
        r = js(cmd="calcola", c=c, min=45, tipo="gara")        # 2700/126,5 = 21,3 -> 22 + 2 = 24 giri
        self.assertEqual(r["soste"], 1)
        self.assertTrue(all(s["litri"] <= 50 for s in r["stint"]))
        self.assertIsNone(r["energia"])

    def test_senza_dati_dice_perche(self):
        self.assertEqual(js(cmd="calcola", c=None, min=20, tipo="gara")["motivo"], "giri")
        self.assertEqual(js(cmd="calcola", c={"giro_s": 126.5}, min=20, tipo="gara")["motivo"], "consumo")
        self.assertEqual(js(cmd="calcola", c=CARB, min=0, tipo="gara")["motivo"], "durata")
        self.assertEqual(js(cmd="calcola", c=CARB, min="abc", tipo="gara")["motivo"], "durata")

    def test_stima_quando_non_misurato(self):
        r = js(cmd="calcola", c=dict(CARB, n=0, stima=True), min=20, tipo="gara")
        self.assertTrue(r["stima"])

    def test_schermata(self):
        piste = [{"auto": AUTO, "pista": PISTA, "nome_auto": "Ferrari 296 LMGT3", "ultimo_ts": 2000, "carb": CARB},
                 {"auto": "bmw", "pista": "lmu_monza", "ultimo_ts": 1000, "carb": dict(CARB, consumo=3.0)},
                 {"auto": "vuota", "pista": "lmu_spa", "ultimo_ts": 3000}]
        self.assertEqual(js(cmd="elenco", piste=piste), [[PISTA, [AUTO]], ["lmu_monza", ["bmw"]]])       # solo piste con giri e dati; la piu' recente prima
        i = js(cmd="iniziale", piste=piste, salvato={"m": 45, "t": "qualifica"})
        self.assertEqual((i["pista"], i["auto"], i["minuti"], i["tipo"]), (PISTA, AUTO, 45, "qualifica"))
        i = js(cmd="iniziale", piste=piste, salvato=None)
        self.assertEqual((i["minuti"], i["tipo"]), (30, "gara"))
        h = js(cmd="html", piste=piste, salvato={"m": 20, "t": "gara"})
        self.assertIn("Imbarca <b>44 L</b>", h)
        self.assertIn("Energia virtuale <b>52%</b>", h)
        self.assertIn("misurato su 8 giri", h)
        self.assertIn("3,65 L a giro", h)
        self.assertIn("giro medio 2:06,5", h)
        for m in (20, 30, 45, 60):
            self.assertIn('data-cbm="%d"' % m, h)
        self.assertIn('id="cbMin"', h)
        self.assertIn("Qualifica", h)
        self.assertIn("Prove", h)

    def test_schermata_con_sosta_e_senza_giri(self):
        piste = [{"auto": AUTO, "pista": PISTA, "ultimo_ts": 2000, "carb": CARB}]
        h = js(cmd="html", piste=piste, salvato={"m": 60, "t": "gara"})
        self.assertIn("Serve 1 sosta", h)
        self.assertIn("Al via <b>59 L</b>", h)
        self.assertIn("Non vedo ancora giri", js(cmd="html", piste=[], salvato=None))


class CollegamentiTest(unittest.TestCase):
    def test_menu_pc_e_telefono_e_file_serviti(self):
        t, pc, b, srv = leggi("telefono", "index.html"), leggi("simapex", "web", "index.html"), leggi("simapex", "web", "barra.js"), leggi("simapex", "server.py")
        self.assertIn('data-mn="carb">Carburante', t)
        self.assertIn('<script src="carburante.js"></script>', t)
        self.assertIn("function disegnaCarb(", t)
        self.assertIn("'carb'", t)
        self.assertIn('data-s="carb">Carburante', pc)
        self.assertIn('<section id="s-carb"', pc)
        self.assertIn('<script src="/carburante.js?v=__VERSIONE__"></script>', pc)
        self.assertIn("disegnaCarbPC", b)
        self.assertIn('"/carburante.js", "/m/carburante.js"', srv)
        self.assertIn("carburante.js", leggi("telefono", "sw.js"))

    def test_niente_calcoli_nel_ciclo_di_lettura_del_gioco(self):
        # la linea rossa: lmu.py, telemetria.py, f1.py non toccano il calcolatore
        for f in ("lmu.py", "telemetria.py", "f1.py", "lmu_estesi.py"):
            self.assertNotIn("benzina_gara.misura", leggi("simapex", f))
        self.assertNotIn("misura(", leggi("simapex", "stile.py"))

    def test_versione_e_novita(self):
        from simapex import versione
        self.assertEqual(versione.VERSIONE, "1.5.3")
        self.assertIn("1.4.2: Nuovo: Carburante nel menu ⋮", leggi("telefono", "index.html"))
        self.assertIn("1.4.2: Nuovo: Carburante nel menu ⋮", leggi("simapex", "web", "app.js"))


if __name__ == "__main__":
    unittest.main()
