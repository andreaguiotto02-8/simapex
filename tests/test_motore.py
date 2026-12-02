import os
import tempfile
import unittest
from simapex import claude_api, server


class TestMotore(unittest.TestCase):
    def setUp(self):
        self.imp_orig = server.carica_impostazioni

    def tearDown(self):
        server.carica_impostazioni = self.imp_orig

    def test_di_base_resta_claude(self):
        server.carica_impostazioni = lambda: {"claude_key": "sk-ant-x", "gemini_key": "AIza" + "x" * 35}
        self.assertEqual(claude_api.motore_attivo(), "claude")
        self.assertEqual(server.chiave_ai(), "sk-ant-x")

    def test_gemini_solo_con_chiave(self):
        server.carica_impostazioni = lambda: {"claude_key": "sk-ant-x", "motore": "gemini"}
        self.assertEqual(claude_api.motore_attivo(), "claude")
        self.assertEqual(server.chiave_ai(), "sk-ant-x")
        k = "AIza" + "y" * 35
        server.carica_impostazioni = lambda: {"claude_key": "sk-ant-x", "motore": "gemini", "gemini_key": k}
        self.assertEqual(claude_api.motore_attivo(), "gemini")
        self.assertEqual(server.chiave_ai(), k)

    def test_chiedi_passa_a_gemini_senza_limite_ne_costo(self):
        server.carica_impostazioni = lambda: {"motore": "gemini", "gemini_key": "AIza" + "z" * 35}
        orig_g, orig_p, orig_u = claude_api._chiedi_gemini, claude_api.PRIMA, claude_api.SU_USO
        chiamate = []
        try:
            claude_api._chiedi_gemini = lambda conf, *a: chiamate.append(conf) or ("ciao", {"motore": "gemini"})

            def blocca():
                raise RuntimeError("LIMITE")
            claude_api.PRIMA = blocca
            claude_api.SU_USO = lambda *a: self.fail("Gemini gratuito non va contato nella spesa")
            testo, uso = claude_api.chiedi("sk-ant-x", "domanda")
            self.assertEqual(testo, "ciao")
            self.assertEqual(chiamate[0]["modello"], claude_api.GEMINI_MODELLO)
        finally:
            claude_api._chiedi_gemini, claude_api.PRIMA, claude_api.SU_USO = orig_g, orig_p, orig_u

    def test_chiavi_gemini_nuove_accettate(self):
        for k in ["AIza" + "x" * 35, "AQ." + "Ab9_-~" * 8, "AQ" + "z" * 51]:
            self.assertTrue(claude_api.chiave_gemini_plausibile(k), k)
        for k in ["", "corta", "con spazio " + "x" * 30, "a" * 19, "x" * 30 + "\n" + "y" * 5]:
            self.assertFalse(claude_api.chiave_gemini_plausibile(k), k)

    def test_prova_gemini_dice_se_google_rifiuta(self):
        orig = claude_api._chiedi_gemini
        try:
            claude_api._chiedi_gemini = lambda *a: ("Sì, pronto.", {})
            self.assertEqual(claude_api.prova_gemini("AQ" + "x" * 30), (True, "Sì, pronto."))

            def rifiuta(*a):
                raise RuntimeError("la chiave Gemini non è valida")
            claude_api._chiedi_gemini = rifiuta
            ok, msg = claude_api.prova_gemini("AQ" + "x" * 30)
            self.assertFalse(ok)
            self.assertIn("non è valida", msg)
        finally:
            claude_api._chiedi_gemini = orig

    def test_corpo_e_risposta_gemini(self):
        c = claude_api.corpo_gemini("d", "sistema", 160, [{"type": "web_search_20250305", "name": "web_search"}])
        self.assertEqual(c["systemInstruction"]["parts"][0]["text"], "sistema")
        self.assertEqual(c["tools"], [{"google_search": {}}])
        self.assertGreaterEqual(c["generationConfig"]["maxOutputTokens"], 160)
        self.assertNotIn("tools", claude_api.corpo_gemini("d"))
        d = {"candidates": [{"content": {"parts": [{"text": "pensiero", "thought": True}, {"text": "Box "}, {"text": "ora."}]},
                             "finishReason": "STOP",
                             "groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://a"}}, {"web": {"uri": "https://a"}}]}}],
             "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 3}}
        testo, uso = claude_api.leggi_risposta_gemini(d)
        self.assertEqual(testo, "Box ora.")
        self.assertEqual(uso["fonti"], ["https://a"])
        self.assertEqual(uso["input_tokens"], 10)
        self.assertEqual(claude_api.leggi_risposta_gemini({})[0], "")


class TestCopiaUnica(unittest.TestCase):
    def test_porta_non_condivisa_su_windows(self):
        if os.name == "nt":
            self.assertFalse(server.ServerUnico.allow_reuse_address)

    def test_pressioni_una_volta_sola_anche_tra_copie(self):
        orig = server.cartella_dati
        d = tempfile.mkdtemp()
        try:
            server.cartella_dati = lambda: d
            k = ("ferrari_296_gt3", "Imola", 1795802379)
            self.assertFalse(server._gia_corretto(k))
            server._segna_corretto(k)
            self.assertTrue(server._gia_corretto(k))
            self.assertFalse(server._gia_corretto(("ferrari_296_gt3", "Imola", 1795802999)))
            import time
            sess = [{"ts": time.time() - 300}, {"ts": time.time() - 200}, {"ts": time.time() + 100}]
            self.assertEqual(len(server.giri_dopo_correzione(sess, "ferrari_296_gt3", "Imola")), 1)
            self.assertEqual(len(server.giri_dopo_correzione(sess, "ferrari_296_gt3", "Spa")), 3)
        finally:
            server.cartella_dati = orig


if __name__ == "__main__":
    unittest.main()
