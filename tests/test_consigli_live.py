import tempfile
import unittest

from simapex import allenamento as A
from simapex import analisi
from simapex import carriera as c
from simapex import consigli_live as L
from simapex import ptt

from tests.test_allenamento import giro, storico, LMU


def fr(pos, vmin=90, pattina=False, blocco=None):
    return {"pos": pos, "vin": 250, "vmin": vmin, "gas": pos + 0.05, "pattina": pattina, "blocco": blocco}


class TestConsigliLive(unittest.TestCase):
    def setUp(self):
        self.rif = giro(0, frenate=[fr(0.1), fr(0.4), fr(0.7)])

    def test_trazione_dice_gas_piu_dolce_solo_alla_curva_dell_esercizio(self):
        e = A.esercizio("trazione", LMU, storico())
        n = e["curva"]
        fren = [fr(0.1), fr(0.4), fr(0.7)]
        fren[n - 1] = fr(fren[n - 1]["pos"], pattina=True)
        t = L.frase(e, giro(20, frenate=fren), self.rif)
        self.assertEqual(t["testo"], "Uscita curva %d: gas più dolce." % n)
        self.assertFalse(t["buono"])
        pulito = L.frase(e, giro(21, frenate=[fr(0.1), fr(0.4), fr(0.7)]), self.rif)
        self.assertTrue(pulito["buono"])                      # dice anche cosa va bene
        altra = [fr(0.1, pattina=n != 1), fr(0.4, pattina=n != 2), fr(0.7, pattina=n != 3)]
        self.assertTrue(L.frase(e, giro(22, frenate=altra), self.rif)["buono"])   # pattina solo in un'altra curva: non è il suo obiettivo

    def test_frenata_blocco_e_metri(self):
        e = dict(A.esercizio("frenata", LMU, storico()), curva=1, target=5, base=10)
        blocca = giro(30, frenate=[fr(0.1, blocco=1), fr(0.4), fr(0.7)])
        self.assertIn("bloccato", L.frase(e, blocca, self.rif)["testo"])
        presto = giro(31, frenate=[fr(0.1 - 10 / 4500.0), fr(0.4), fr(0.7)])        # ancora 10 m prima: non ha guadagnato niente
        t = L.frase(e, presto, self.rif)
        self.assertEqual(t["testo"], "Curva 1: frena 5 metri più tardi.")
        tardi = giro(32, frenate=[fr(0.1 - 4 / 4500.0), fr(0.4), fr(0.7)])           # 6 m guadagnati su 5 richiesti
        self.assertTrue(L.frase(e, tardi, self.rif)["buono"])

    def test_pedali_passo_veloce_e_setup(self):
        e = A.esercizio("pedali", LMU, storico())
        self.assertIn("insieme", L.frase(e, giro(1, sovr=0.1), self.rif)["testo"])
        self.assertTrue(L.frase(e, giro(1, sovr=0.0), self.rif)["buono"])
        self.assertIsNone(L.frase(e, giro(1), self.rif))                                  # senza la misura tace
        p = dict(A.esercizio("passo", LMU, storico()), target=1.0)
        prima = [giro(i, tempo_ms=106000) for i in range(4)]
        self.assertIn("più lento", L.frase(p, giro(9, tempo_ms=108500), self.rif, prima)["testo"])
        self.assertTrue(L.frase(p, giro(9, tempo_ms=106200), self.rif, prima)["buono"])
        self.assertIsNone(L.frase(p, giro(9, tempo_ms=106200), self.rif, prima[:1]))
        v = dict(A.esercizio("veloce", LMU, storico()), target=105000)
        self.assertIn("3 decimi", L.frase(v, giro(1, tempo_ms=105300), self.rif)["testo"])
        self.assertTrue(L.frase(v, giro(1, tempo_ms=104900), self.rif)["buono"])
        self.assertIsNone(L.frase(A.esercizio("setup", LMU, storico()), giro(1), self.rif))

    def test_frasi_brevissime(self):
        e = A.esercizio("trazione", LMU, storico())
        for tema in ("frenata", "corda", "trazione", "pedali", "passo", "veloce"):
            e = A.esercizio(tema, LMU, storico())
            for g in (giro(40, sovr=0.2, tempo_ms=109000, frenate=[fr(0.1 - 0.01, vmin=80, pattina=True, blocco=0), fr(0.4, pattina=True), fr(0.7, pattina=True)]),
                      giro(41, sovr=0.0, tempo_ms=100000)):
                t = L.frase(e, g, self.rif, [giro(i) for i in range(4)])
                if t:
                    self.assertTrue(L.corta(t["testo"]), t["testo"])

    def test_meglio_a_fine_sessione(self):
        self.assertIsNone(L.meglio([{"k": "a", "buono": False}]))
        self.assertIsNone(L.meglio([{"k": "a", "buono": False}] * 3))
        m = L.meglio([{"k": "a", "buono": b} for b in (False, False, True, True)])
        self.assertIn("2 giri su 4", m)
        self.assertIn("meglio", m)


class TestAnalisiConsigli(unittest.TestCase):
    def _analisi(self, e):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        a = analisi.Analisi(d.name)
        a.esercizio = lambda gioco: e
        return a

    def _chiudi(self, a, i, pattina, rif=True):
        g = giro(i, ts0=int(1e6))
        a.giri = [giro(0, ts0=1000)] if rif else []
        a.camp = [(k / 300.0, 150, 0.0, 0.5, 0.0, None) for k in range(300)]
        a.camp[10] = (0.03, 100, 0.5, 0.5, 0.0, None)            # un campione con freno e gas insieme
        a.sessione = [giro(0, ts0=500)]
        a.nt = 0
        a.temp = [0.0] * 4
        fren = [fr(0.1), fr(0.4), fr(0.7)]
        if pattina:
            fren = [dict(f, pattina=True) for f in fren]
        orig = analisi.frenate
        analisi.frenate = lambda camp: fren
        try:
            a._chiudi_giro({"auto": g["auto"], "pista": g["pista"], "sessione": 0, "gioco": LMU, "ultimo_giro_ms": 106000, "lunghezza_m": 4500, "giro_valido": True}, 4500)
        finally:
            analisi.frenate = orig

    def test_il_consiglio_segue_l_esercizio_e_non_si_ripete_di_fila(self):
        e = dict(A.esercizio("trazione", LMU, storico()), auto="lmu_ferrari_296_lmgt3_evo", pista="lmu_fuji_speedway")
        a = self._analisi(e)
        self._chiudi(a, 1, True)
        self.assertTrue(a.msg["id"].endswith("-tip"))
        self.assertTrue(a.msg["tip"])
        self.assertTrue(a.msg["testo"].startswith("Uscita curva"))
        primo = a.msg
        self._chiudi(a, 2, True)
        self.assertIsNone(a.msg)                              # stessa frase di fila: tace (niente chiacchiere)
        self._chiudi(a, 3, False)
        self.assertIn("pulita", a.msg["testo"])
        self.assertEqual([t["buono"] for t in a.tips], [False, False, True])
        self.assertNotEqual(primo["testo"], a.msg["testo"])

    def test_senza_esercizio_o_su_un_altra_pista_resta_il_vecchio_comportamento(self):
        a = self._analisi(None)
        self._chiudi(a, 1, True)
        self.assertFalse((a.msg or {}).get("tip"))
        altra = dict(A.esercizio("trazione", LMU, storico()), pista="un_altra")
        b = self._analisi(altra)
        self._chiudi(b, 1, True)
        self.assertFalse((b.msg or {}).get("tip"))
        self.assertEqual(b.tips, [])

    def test_sovrapposizione_pedali_misurata(self):
        e = dict(A.esercizio("pedali", LMU, storico()), auto="lmu_ferrari_296_lmgt3_evo", pista="lmu_fuji_speedway")
        a = self._analisi(e)
        self._chiudi(a, 1, False)
        self.assertEqual(a.giri[-1]["sovr"], round(1 / 300.0, 3))
        self.assertIn("Pedali puliti", a.msg["testo"])

    def test_riepilogo_dice_cosa_e_andato_meglio(self):
        e = dict(A.esercizio("trazione", LMU, storico()), auto="lmu_ferrari_296_lmgt3_evo", pista="lmu_fuji_speedway")
        a = self._analisi(e)
        for i, p in enumerate((True, False, True, False, False)):
            self._chiudi(a, i + 1, p)
            a.sessione.append(a.giri[-1] if a.giri else giro(i))
        a.sessione = [dict(g, ts=1000 + k) for k, g in enumerate(a.sessione)]
        a.riepiloga()
        self.assertTrue(any(x.startswith("Meglio:") for x in a.fine["punti"]))


class TestTastoConsigli(unittest.TestCase):
    def test_azione_assegnabile_al_volante(self):
        self.assertIn("consigli", ptt.Ptt.AZIONI)
        p = ptt.Ptt(azioni={"consigli": 12})
        self.assertEqual(p.azioni["consigli"], 12)


if __name__ == "__main__":
    unittest.main()
