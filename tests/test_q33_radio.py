# -*- coding: utf-8 -*-
"""21/12: correzioni dalle conversazioni della radio (frasi inventate, nessun dato di Otto)."""
import os
import shutil
import subprocess
import unittest

from simapex import analisi, server


def _giro(pos, vmin, gas=0.6):
    return {"lung": 5000, "frenate": [{"pos": pos, "vin": 250, "vmin": vmin, "gas": gas, "pattina": False, "blocco": None}]}


class TestScartiImpossibili(unittest.TestCase):
    def test_scarto_normale_si_dice(self):
        t = [p["testo"] for p in analisi.problemi(_giro(0.51, 90), _giro(0.50, 100))]
        self.assertTrue(any("troppo tardi" in x or "più piano" in x for x in t), t)

    def test_curva_molto_piu_lenta_non_e_un_consiglio(self):
        t = [p["testo"] for p in analisi.problemi(_giro(0.50, 20), _giro(0.50, 120))]
        self.assertEqual(t, [])

    def test_staccata_troppo_lontana_non_e_un_consiglio(self):
        self.assertEqual(analisi.problemi(_giro(0.526, 60), _giro(0.50, 120)), [])
        self.assertEqual(analisi.problemi(_giro(0.473, 120), _giro(0.50, 120)), [])

    def test_gas_in_ritardo_assurdo_non_si_dice(self):
        self.assertEqual(analisi.problemi(_giro(0.50, 100, 0.9), _giro(0.50, 100, 0.6)), [])
        t = [p["testo"] for p in analisi.problemi(_giro(0.50, 100, 0.62), _giro(0.50, 100, 0.60))]
        self.assertTrue(any("tutto gas" in x for x in t), t)


class TestSilenzioAVoce(unittest.TestCase):
    def test_frasi_di_silenzio(self):
        if not shutil.which("node"):
            self.skipTest("node non disponibile")
        cod = r'''
const T=require(process.argv[1]);const V=require(process.argv[2]);let ko=0;
for(const f of ["Puoi stare zitto da questo momento.","stai zitto","niente più consigli","non darmi più consigli","basta parlare","smetti di darmi consigli"])if(!T.silenzioDa(V.normalizza(f))){console.log("manca",f);ko++}
for(const f of ["quanta benzina ho","perché mi dai questi consigli","dammi dei consigli","parla di più","come sono le gomme"])if(T.silenzioDa(V.normalizza(f))){console.log("troppo",f);ko++}
process.exit(ko)'''
        w = os.path.join(os.path.dirname(server.__file__), "web")
        r = subprocess.run(["node", "-e", cod, os.path.join(w, "tutor.js"), os.path.join(w, "voce.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
