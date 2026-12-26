# -*- coding: utf-8 -*-
"""f02 (26/12/2026): l'elenco delle sessioni non si ferma per un file rovinato, l'errore va nel registro, il Silenzioso non cambia schermata all'avvio."""
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from simapex import server, versione

RADICE = os.path.join(os.path.dirname(__file__), "..")


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


class TestCodice(unittest.TestCase):
    def setUp(self):
        self.pc = leggi("simapex", "web", "pistapc.js")
        self.p3 = leggi("telefono", "pista3.js")
        self.t = leggi("telefono", "index.html")
        self.sil = leggi("simapex", "web", "silenzioso.js")

    def test_versione(self):
        self.assertEqual(versione.VERSIONE, "1.1.3")
        self.assertIn("1.1.3:", leggi("simapex", "web", "app.js").split("const NOVITA=[")[1].split('","')[0])

    def test_un_file_che_fallisce_non_blocca_gli_altri(self):
        self.assertIn("Promise.allSettled", self.pc)
        self.assertIn("Promise.allSettled", self.t)
        self.assertNotIn("Promise.all(idx", self.pc)

    def test_nuovo_tentativo_e_riprova(self):
        self.assertIn("setTimeout(f,2000)", self.p3)
        self.assertIn("data-p3rip", self.p3)
        self.assertIn("Riprova", self.p3)

    def test_messaggio_pc_senza_rete(self):
        self.assertIn("Non riesco a leggere le sessioni salvate.<br><small>Tocca Riprova.</small>", self.pc)

    def test_errori_nel_registro(self):
        self.assertIn("/api/m/diag", self.pc)
        self.assertIn("/api/m/diag", self.t)
        self.assertIn("diag:ppDiag", self.pc)
        self.assertIn("diag:pistaDiag", self.t)
        self.assertIn("file \"+(idx[i]", self.pc)

    def test_script_del_pc_con_versione(self):
        h = leggi("simapex", "web", "index.html")
        self.assertNotIn('<script src="/pista3.js">', h)
        for n in ("app", "pista3", "pistapc", "silenzioso"):
            self.assertIn('<script src="/%s.js?v=__VERSIONE__"></script>' % n, h)

    def test_silenzioso_all_avvio_non_cambia_schermata(self):
        fine = self.sil[self.sil.index("all'avvio si ricorda soltanto"):]
        self.assertNotIn("silImposta(true)", fine)
        self.assertIn("avvio:true", fine)

    def test_sintassi_dei_file_cambiati(self):
        node = shutil.which("node") or r"C:\Users\andre\AppData\Local\Programs\nodejs\node.exe"
        if not os.path.exists(node) and not shutil.which("node"):
            self.skipTest("node non trovato")
        for f in (("simapex", "web", "pistapc.js"), ("simapex", "web", "silenzioso.js"), ("telefono", "pista3.js")):
            r = subprocess.run([node, "--check", os.path.join(RADICE, *f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "%s: %s" % (f[-1], r.stderr[:300]))
        import re
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "tel.js")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(re.findall(r"<script>(.*?)</script>", self.t, re.S)))
            r = subprocess.run([node, "--check", p], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "telefono/index.html: " + r.stderr[:300])


class TestRegistro(unittest.TestCase):
    def test_scrivi_log_e_silenzioso_solo_se_cambia(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "cartella_dati", lambda: d):
            server._silenzio[0] = None
            self.addCleanup(lambda: server._silenzio.__setitem__(0, None))
            src = server.__file__
            testo = open(src, encoding="utf-8").read()
            self.assertIn("on != era and not corpo.get(\"avvio\")", testo)
            self.assertIn('"/api/m/diag"', testo)
            self.assertIn('".js?v=" in self.path', testo)


if __name__ == "__main__":
    unittest.main()
