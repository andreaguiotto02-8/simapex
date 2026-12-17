# -*- coding: utf-8 -*-
"""q30: guida nei menu e nelle gare online (dati INVENTATI, nessuna rete vera, nessuno schermo vero)."""
import http.server
import json
import os
import re
import struct
import tempfile
import threading
import time
import unittest
import zlib

from simapex import guida_menu, memoria_ing, prepost, regolazioni_lmu, schermo

SORGENTI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "simapex")


def finta(w=64, h=36):
    def f(_max):
        return w, h, bytes((x * 7) % 256 for x in range(w * h * 3))
    return f


def leggi_png(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    i, idat, dim = 8, b"", None
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        tipo, dati = png[i + 4:i + 8], png[i + 8:i + 8 + n]
        assert struct.unpack(">I", png[i + 8 + n:i + 12 + n])[0] == zlib.crc32(tipo + dati) & 0xFFFFFFFF
        if tipo == b"IHDR":
            dim = struct.unpack(">II", dati[:8])
        elif tipo == b"IDAT":
            idat += dati
        i += 12 + n
    return dim, zlib.decompress(idat)


class TestSchermo(unittest.TestCase):
    def test_png_valido_e_pixel_giusti(self):
        rgb = bytes(range(0, 24))             # 2x4 pixel RGB
        dim, grezzo = leggi_png(schermo.png_rgb(2, 4, rgb))
        self.assertEqual(dim, (2, 4))
        righe = [grezzo[k * 7 + 1:(k + 1) * 7] for k in range(4)]
        self.assertEqual(b"".join(righe), rgb)
        self.assertTrue(all(grezzo[k * 7] == 0 for k in range(4)))

    def test_bgra_a_rgb(self):
        self.assertEqual(bytes(schermo.bgra_a_rgb(bytes([1, 2, 3, 255, 4, 5, 6, 255]))), bytes([3, 2, 1, 6, 5, 4]))

    def test_fotografa_con_misura_e_solo_in_memoria(self):
        prima = set(os.listdir(tempfile.gettempdir()))
        foto, m = schermo.fotografa(cattura=finta())
        self.assertEqual((foto["larghezza"], foto["altezza"]), (64, 36))
        self.assertTrue(foto["png"].startswith(b"\x89PNG"))
        self.assertTrue({"ms", "cpu_ms", "kb"} <= set(m))
        self.assertEqual(set(os.listdir(tempfile.gettempdir())) - prima, set())

    def test_schermo_tutto_nero_lo_dice(self):
        with self.assertRaises(RuntimeError) as c:
            schermo.fotografa(cattura=lambda m: (64, 36, bytes(64 * 36 * 3)))
        self.assertIn("nero", str(c.exception))
        r = guida_menu.LettoreSchermo(cattura=lambda m: (64, 36, bytes(64 * 36 * 3)), gemini=gemini_ok).leggi("k", "", ora=1000)
        self.assertEqual(r["motivo"], "schermo")

    def test_errore_di_lettura_e_pulito(self):
        def rotta(_m):
            raise OSError("no")
        with self.assertRaises(RuntimeError):
            schermo.fotografa(cattura=rotta)

    def test_nessun_modo_di_cliccare(self):
        """Il programma non puo' mai cliccare o premere tasti al posto di Otto: nei due moduli non c'e' niente per farlo."""
        vietate = ("SendInput", "mouse_event", "keybd_event", "SetCursorPos", "PostMessage", "SendMessage", "pyautogui", "pynput", "keyboard", "SendKeys", "SetForegroundWindow")
        for nome in ("schermo.py", "guida_menu.py"):
            with open(os.path.join(SORGENTI, nome), encoding="utf-8") as f:
                testo = f.read()
            # tolgo i commenti e le frasi: conta solo il codice
            codice = "\n".join(re.sub(r"#.*$", "", r) for r in testo.split("\n"))
            for v in vietate:
                self.assertNotIn(v, re.sub(r'"""[\s\S]*?"""', "", codice), "%s contiene %s" % (nome, v))


VOCE = {"id": 5, "quando": "2026-12-20 21:00", "titolo": "MBM LMGT3 Manufacturers Cup · Imola", "gioco": "Le Mans Ultimate", "online": True,
        "auto": ["Ferrari 296 LMGT3"], "sessioni": [{"tipo": "Gara", "durata": "60m"}]}


def ts(t):
    return time.mktime(time.strptime(t, "%Y-%m-%d %H:%M"))


class TestPrima(unittest.TestCase):
    def test_prossima_gara(self):
        voci = [dict(VOCE, id=1, quando="2026-12-18 21:00", fatto=True), dict(VOCE, id=2, quando="2026-12-20 21:00"),
                dict(VOCE, id=3, quando="2026-12-19 21:00", gioco="ACC"), dict(VOCE, id=4, quando="2026-12-21 21:00")]
        self.assertEqual(guida_menu.prossima_gara(voci, ts("2026-12-17 10:00"))["id"], 2)
        self.assertEqual(guida_menu.prossima_gara(voci, ts("2026-12-17 10:00"), "ACC")["id"], 3)
        self.assertIsNone(guida_menu.prossima_gara([], ts("2026-12-17 10:00")))
        # partita da meno di 3 ore: e' ancora quella; da piu' di 3 ore: no
        self.assertEqual(guida_menu.prossima_gara(voci, ts("2026-12-20 22:30"))["id"], 2)
        self.assertEqual(guida_menu.prossima_gara(voci, ts("2026-12-21 00:30"))["id"], 4)

    def test_classe_auto(self):
        self.assertEqual(guida_menu.classe_auto(VOCE), "GT3")
        self.assertEqual(guida_menu.classe_auto({"titolo": "Hypercar Cup · Spa", "auto": []}), "Hypercar")
        self.assertEqual(guida_menu.classe_auto({"titolo": "Qualcosa · Spa", "auto": ["Una Cosa"]}), "")

    def test_testo_lmu_con_campionato_auto_e_setup(self):
        r = guida_menu.prima_di_collegarti(VOCE, "Imola_sicuro", "", ora=ts("2026-12-17 10:00"))
        self.assertTrue(r["ok"] and r["gara"])
        t = r["testo"]
        self.assertTrue(t.startswith("Clicca Multiplayer in alto, cerca il server del tuo campionato"))
        for pezzo in ("MBM LMGT3 Manufacturers Cup", "l'auto GT3 (Ferrari 296 LMGT3)", "setup «Imola_sicuro»", "Imola", "20/12 alle 21:00"):
            self.assertIn(pezzo, t)

    def test_gara_di_oggi_e_gia_partita(self):
        self.assertIn("La gara è oggi alle 21:00", guida_menu.prima_di_collegarti(VOCE, None, "", ora=ts("2026-12-20 10:00"))["testo"])
        self.assertIn("già partita", guida_menu.prima_di_collegarti(VOCE, None, "", ora=ts("2026-12-20 21:30"))["testo"])

    def test_senza_setup_non_inventa_il_nome(self):
        r = guida_menu.prima_di_collegarti(VOCE, None, "Non ho trovato setup tuoi.", ora=ts("2026-12-17 10:00"))
        self.assertNotIn("«None»", r["testo"])
        self.assertIn("Non ho trovato setup tuoi.", r["testo"])
        self.assertIsNone(r["setup"])

    def test_senza_gare_non_inventa(self):
        r = guida_menu.prima_di_collegarti(None)
        self.assertTrue(r["ok"] and not r["gara"])
        self.assertIn("Non vedo gare", r["testo"])
        self.assertIn("Multiplayer", r["testo"])

    def test_acc_ha_parole_sue(self):
        t = guida_menu.prima_di_collegarti(dict(VOCE, gioco="ACC", titolo="GT3 Sprint · Monza"), None, "", "ACC", ts("2026-12-17 10:00"))["testo"]
        self.assertIn("menu principale", t)
        self.assertIn("«GT3 Sprint»", t)


class TestFaq(unittest.TestCase):
    def test_domande_note(self):
        self.assertIn("Confronto giri", guida_menu.risposta_simapex("Dove vedo i tempi?"))
        self.assertIn("Gare e calendario", guida_menu.risposta_simapex("come aggiungo una gara?"))
        self.assertIn("Calendario", guida_menu.risposta_simapex("come aggiungo una gara?", True))
        self.assertIn("Setup ai box", guida_menu.risposta_simapex("dove trovo il setup?", True))
        self.assertIn("Personalizza cruscotto", guida_menu.risposta_simapex("come cambio il cruscotto"))

    def test_domande_di_gioco_restano_all_ingegnere(self):
        for q in ("come sono le gomme", "quanta benzina ho", "come va il mio passo", "in che posizione sono", "quanto distacco ho", "", "ciao", "quando finisce la gara"):
            self.assertIsNone(guida_menu.risposta_simapex(q), q)

    def test_nessuna_risposta_cita_un_menu_che_non_c_e(self):
        with open(os.path.join(SORGENTI, "web", "index.html"), encoding="utf-8") as f:
            menu = f.read()
        voci = set(re.findall(r'<button data-s="[a-z]+"[^>]*>([^<]+)(?:<i|</button>)', menu)) | set(re.findall(r'<span class="navsep">([^<]+)</span>', menu))
        for _, pc, _ in guida_menu.FAQ:
            for nome in re.findall(r"«([^»]+)»", pc):
                if nome[0].isupper() and len(nome.split()) <= 4 and nome not in ("Aggiungi gara", "Registra lezione", "Telefono", "Silenzioso"):
                    self.assertTrue(any(nome.lower() in v.lower() for v in voci), "menu inesistente: " + nome)


class TestValida(unittest.TestCase):
    def test_risposta_buona(self):
        r = guida_menu.valida_schermo('{"schermata": "Menu principale", "passi": ["Clicca Multiplayer in alto", "Poi cerca il tuo server."], "dubbio": false}')
        self.assertEqual(r["passi"], ["Clicca Multiplayer in alto", "Poi cerca il tuo server."])
        self.assertTrue(r["testo"].startswith("Sei nella schermata «Menu principale». Clicca Multiplayer in alto."))

    def test_dubbio_non_descrive(self):
        r = guida_menu.valida_schermo('{"schermata": "boh", "passi": ["Non riesco a leggere bene: dimmi cosa vuoi fare."], "dubbio": true}')
        self.assertNotIn("Sei nella schermata", r["testo"])

    def test_massimo_tre_passi_e_corti(self):
        r = guida_menu.valida_schermo(json.dumps({"schermata": "x" * 200, "passi": ["a" * 500, "b", "c", "d", "e"], "dubbio": False}))
        self.assertEqual(len(r["passi"]), 3)
        self.assertLessEqual(len(r["passi"][0]), 140)
        self.assertLessEqual(len(r["schermata"]), 50)

    def test_risposte_rotte(self):
        for t in ("", "ciao", "{}", '{"passi": []}', '{"passi": "no"}', "[1,2]"):
            with self.assertRaises((ValueError, KeyError)):
                guida_menu.valida_schermo(t)


def gemini_ok(chiave, png, contesto):
    gemini_ok.visto.append({"len": len(png), "sig": png[:4], "ctx": contesto, "chiave": chiave})
    return '{"schermata": "Menu principale", "passi": ["Clicca Multiplayer in alto."], "dubbio": false}'


gemini_ok.visto = []


class TestLettore(unittest.TestCase):
    def setUp(self):
        gemini_ok.visto.clear()
        self.n = []

        def cattura(m):
            self.n.append(1)
            return finta()(m)
        self.l = guida_menu.LettoreSchermo(cattura=cattura, gemini=gemini_ok)

    def test_in_guida_non_guarda_niente(self):
        r = self.l.leggi("k", "ctx", in_pista=True, ora=1000)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "guida")
        self.assertEqual((self.n, gemini_ok.visto), ([], []))

    def test_senza_chiave_non_guarda_niente(self):
        r = self.l.leggi("", "ctx", ora=1000)
        self.assertEqual(r["motivo"], "chiave")
        self.assertEqual((self.n, gemini_ok.visto), ([], []))

    def test_una_lettura_buona(self):
        r = self.l.leggi("k", "Gioco: Le Mans Ultimate.", ora=1000)
        self.assertTrue(r["ok"])
        self.assertIn("Clicca Multiplayer in alto.", r["testo"])
        self.assertEqual(len(self.n), 1)
        self.assertEqual(len(gemini_ok.visto), 1)
        self.assertEqual(gemini_ok.visto[0]["sig"], b"\x89PNG")
        self.assertEqual(gemini_ok.visto[0]["ctx"], "Gioco: Le Mans Ultimate.")
        self.assertIn("ms", r["misura"])

    def test_non_salva_niente_su_disco(self):
        cartelle = [tempfile.gettempdir(), os.getcwd()]
        prima = [sorted(os.listdir(c)) for c in cartelle]
        self.l.leggi("k", "", ora=1000)
        self.assertEqual([sorted(os.listdir(c)) for c in cartelle], prima)
        self.assertNotIn("png", json.dumps({k: v for k, v in vars(self.l).items() if k != "gemini" and k != "cattura"}, default=str).lower())

    def test_pausa_e_limite_orario(self):
        self.assertTrue(self.l.leggi("k", "", ora=1000)["ok"])
        self.assertEqual(self.l.leggi("k", "", ora=1001)["motivo"], "pausa")
        for i in range(guida_menu.LIMITE_ORA - 1):
            self.assertTrue(self.l.leggi("k", "", ora=1010 + i * 10)["ok"])
        self.assertEqual(self.l.leggi("k", "", ora=1010 + 12 * 10)["motivo"], "limite")
        self.assertTrue(self.l.leggi("k", "", ora=1000 + 3700)["ok"])

    def test_gemini_che_non_risponde(self):
        def rotto(*a):
            raise RuntimeError("rete")
        r = guida_menu.LettoreSchermo(cattura=finta(), gemini=rotto).leggi("k", "", ora=1000)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "gemini")

    def test_risposta_strana(self):
        r = guida_menu.LettoreSchermo(cattura=finta(), gemini=lambda *a: "non so").leggi("k", "", ora=1000)
        self.assertEqual(r["motivo"], "formato")

    def test_schermo_non_leggibile(self):
        def rotta(_m):
            raise OSError("no")
        r = guida_menu.LettoreSchermo(cattura=rotta, gemini=gemini_ok).leggi("k", "", ora=1000)
        self.assertEqual(r["motivo"], "schermo")
        self.assertEqual(gemini_ok.visto, [])

    def test_contesto_solo_gioco_campionato_classe(self):
        c = guida_menu.contesto_schermo("Le Mans Ultimate", VOCE)
        self.assertIn("MBM LMGT3 Manufacturers Cup", c)
        self.assertIn("GT3", c)
        self.assertNotIn("Imola", c)
        self.assertIn("Gioco: Le Mans Ultimate", guida_menu.contesto_schermo("", None))


class _Finto(http.server.BaseHTTPRequestHandler):
    visti = []

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        _Finto.visti.append({"path": self.path, "chiave": self.headers.get("x-goog-api-key"), "corpo": corpo})
        r = json.dumps({"candidates": [{"content": {"parts": [{"text": '{"schermata": "Lobby", "passi": ["Clicca Entra."], "dubbio": false}'}]}}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(r)

    def log_message(self, *a):
        pass


class TestGeminiImmagine(unittest.TestCase):
    def test_la_richiesta_porta_immagine_e_istruzioni(self):
        srv = http.server.HTTPServer(("127.0.0.1", 0), _Finto)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        vecchio = os.environ.get("SIMAPEX_GEMINI_API")
        os.environ["SIMAPEX_GEMINI_API"] = "http://127.0.0.1:%d" % srv.server_address[1]
        try:
            _Finto.visti.clear()
            png = schermo.png_rgb(2, 2, bytes(12))
            testo = guida_menu.chiedi_gemini_immagine("chiave-finta", png, "ctx")
            self.assertIn("Lobby", testo)
            v = _Finto.visti[0]
            self.assertEqual(v["chiave"], "chiave-finta")
            parti = v["corpo"]["contents"][0]["parts"]
            self.assertEqual(parti[1]["inlineData"]["mimeType"], "image/png")
            import base64
            self.assertEqual(base64.b64decode(parti[1]["inlineData"]["data"]), png)
            self.assertIn("NON puoi cliccare", v["corpo"]["systemInstruction"]["parts"][0]["text"])
            self.assertEqual(len(_Finto.visti), 1)
        finally:
            srv.shutdown()
            srv.server_close()
            if vecchio is None:
                os.environ.pop("SIMAPEX_GEMINI_API", None)
            else:
                os.environ["SIMAPEX_GEMINI_API"] = vecchio


class TestDopoGara(unittest.TestCase):
    def test_box_per_sintomo(self):
        self.assertIn("Barra antirollio anteriore", regolazioni_lmu.box_per_sintomo("sotto_ingresso"))
        self.assertIn("Ripartizione", regolazioni_lmu.box_per_sintomo("blocco_ant"))
        self.assertEqual(regolazioni_lmu.box_per_sintomo("nervosa_veloce"), "")
        self.assertEqual(regolazioni_lmu.box_per_sintomo("boh"), "")

    def test_memoria_recenti(self):
        with tempfile.TemporaryDirectory() as d:
            m = memoria_ing.MemoriaIng(os.path.join(d, "m.json"))
            info = {"gioco": "Le Mans Ultimate", "auto": "a", "pista": "p"}
            m.problema(info, ["sotto_ingresso"], "curva 2", ora=10000)
            m.problema(info, ["trazione"], "", ora=10500)
            m.problema(dict(info, pista="altra"), ["blocco_ant"], "", ora=10600)
            self.assertEqual(m.recenti(info, 3 * 3600, ora=11000), ["trazione", "sotto_ingresso"])
            self.assertEqual(m.recenti(info, 3 * 3600, ora=10000 + 5 * 3600), [])

    def test_prossima_volta(self):
        p = guida_menu.prossima_volta("Alla curva 3 perdi un decimo.", "Setup: per sottosterzo in ingresso, ai box prova «x».")
        self.assertEqual(p["guida"], "Alla curva 3 perdi un decimo.")
        self.assertIn("sottosterzo", p["setup"])
        self.assertIn("nessun problema", guida_menu.prossima_volta("x", "")["setup"])

    def test_riassunto_voce_con_prossima(self):
        r = {"bene": ["Nuovo migliore."], "lavora": ["Curva 3."], "pista": "Imola", "ts": 1, "prossima": {"guida": "Curva 3.", "setup": "Setup: per sottosterzo in ingresso, ai box prova «x»."}}
        self.assertIn("Setup: per sottosterzo in ingresso", prepost.riassunto_voce(r, "normale"))
        self.assertIn("prova «x»", prepost.riassunto_pronto(r)["voce"])
        self.assertEqual(prepost.riassunto_pronto(r)["prossima"]["guida"], "Curva 3.")
        r["prossima"]["setup"] = "Setup: nessun problema segnalato, lascialo com'è."
        self.assertNotIn("nessun problema", prepost.riassunto_voce(r, "meno"))
        self.assertIn("nessun problema", prepost.riassunto_voce(r, "normale"))
        self.assertNotIn("Setup", prepost.riassunto_voce({"bene": ["a"], "lavora": ["b"]}, "normale"))


if __name__ == "__main__":
    unittest.main()
