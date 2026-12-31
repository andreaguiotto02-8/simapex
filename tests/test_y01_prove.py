# -*- coding: utf-8 -*-
"""y01 (23/12): le 10 prove si controllano da sole. Sessioni FINTE (LMU, ACC, F1 25) con dati inventati e orologio finto."""
import json
import os
import tempfile
import time
import unittest

from simapex import ing_setup, regia_radio, verifica_prove as vp

RADICE = os.path.join(os.path.dirname(__file__), "..")
T0 = 1766000000.0


class Orologio:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t


def stato(gioco, i, **k):
    """Uno stato finto: giro di 90 s, un campione ogni 2 s."""
    giro = i // 45
    s = {"collegato": True, "gioco": gioco, "auto": "auto1", "pista": "pista1", "nome_pista": "Imola", "sessione": 1, "stato_codice": 2,
         "in_box": False, "velocita": 150.0, "giri_completati": giro, "carburante": 60.0 - i * 0.05, "freno": 0.0, "sterzo": 0.0,
         "temp_gomme": [88.0, 87.0, 90.0, 89.0], "pressioni": [27.0] * 4, "usura_gomme": [95.0] * 4, "auto_in_pista": 12,
         "distacco_davanti_ms": 1500, "distacco_dietro_ms": 2200, "ultimo_giro_ms": 90000 + giro * 10 if giro else 0, "delta_ms": 120.0,
         "radio_livello": "essenziale", "ptt_n": 0}
    s.update(k)
    return s


def sessione(gioco="Le Mans Ultimate", giri=6, extra=None, raccolta=None, ck=None, **fisso):
    ck = ck or Orologio()
    r = raccolta or vp.Raccolta(ora=ck)
    for i in range(giri * 45):
        ck.t = T0 + i * 2.0
        k = dict(fisso)
        if extra:
            k.update(extra(i))
        r.campiona(stato(gioco, i, **k), run=1, cpu=i * 0.02)
    return r, ck


def giri_salvati(n=6):
    return [{"auto": "auto1", "pista": "pista1", "tempo_ms": 90000 + g * 10, "ts": T0 + g * 90} for g in range(1, n)]


def chiudi(r):
    rec = r.chiudi_ora()
    assert rec
    return rec


class TestRaccolta(unittest.TestCase):
    def test_campioni_ogni_2_secondi(self):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        for i in range(20):
            ck.t = T0 + i * 0.5
            r.campiona(stato("Le Mans Ultimate", i))
        self.assertEqual(len(chiudi(r)["campioni"]), 5)

    def test_cambio_pista_chiude_la_sessione(self):
        r, ck = sessione(giri=1)
        ck.t += 3
        chiuso = r.campiona(stato("Le Mans Ultimate", 99, pista="altra"))
        self.assertTrue(chiuso and chiuso["campioni"])
        self.assertEqual(chiuso["pista"], "pista1")

    def test_fermo_da_due_minuti_chiude(self):
        r, ck = sessione(giri=1)
        self.assertIsNone(r.chiudi_se_fermo(ck.t + 60))
        self.assertIsNotNone(r.chiudi_se_fermo(ck.t + 130))

    def test_non_collegato_non_campiona(self):
        r = vp.Raccolta(ora=Orologio())
        r.campiona({"collegato": False})
        self.assertIsNone(r.chiudi_ora())

    def test_peso_basso(self):
        r = vp.Raccolta(ora=Orologio())
        t = time.time()
        for i in range(3000):
            r.campiona(stato("Le Mans Ultimate", i), ora=T0 + i * 2.0)
        self.assertLess(time.time() - t, 1.0)


class TestProva1Radio(unittest.TestCase):
    def regia(self, r, ck):
        g = regia_radio.Regia(ora=ck)
        g.osserva = lambda tipo, d: (r.avviso(d["ev"], d["st"], ora=ck.t) if tipo == "avviso" else r.livello_cambiato(d["da"], d["a"], ora=ck.t))
        return g

    def giro_con_radio(self, livelli=True, avvisa=None):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        g = self.regia(r, ck)
        for i in range(6 * 45):
            ck.t = T0 + i * 2.0
            s = stato("Le Mans Ultimate", i)
            if avvisa and avvisa(i):
                g.proponi({"tipo": "distacco", "priorita": 4, "testo": "Davanti hai due secondi", "chiave": "d%d" % i}, ora=ck.t)
            if livelli and i == 100:
                g.imposta_livello("muto")
            if livelli and i == 200:
                g.imposta_livello("coach")
            g.tick(s, ora=ck.t)
            r.campiona(s, ora=ck.t)
        return r, chiudi(r)

    def radio_ok(self, rec):
        rec["radio"] = [{"id": int((T0 + 50) * 1000), "tipo": "locale", "codice": "benzina", "via": "windows", "radio": "Benzina per otto giri.", "ms_totale": 180},
                        {"id": int((T0 + 90) * 1000), "tipo": "libera", "radio": "Le gomme dietro sono un po' calde.", "ms_totale": 2400}]
        return rec

    def test_superata(self):
        r, rec = self.giro_con_radio(avvisa=lambda i: i % 9 == 0)
        e, m = vp.controlla_radio(self.radio_ok(rec))
        self.assertEqual(e, "superata", m)

    def test_nessun_cambio_livello_non_provata(self):
        r, rec = self.giro_con_radio(livelli=False, avvisa=lambda i: i % 9 == 0)
        e, m = vp.controlla_radio(self.radio_ok(rec))
        self.assertEqual(e, "non_provata")
        self.assertIn("livello", m)

    def test_avviso_in_curva(self):
        r, rec = self.giro_con_radio()
        rec["avvisi"].append({"t": T0, "giro": 1, "tipo": "x", "prio": 4, "ko": False, "richiesto": False, "testo": "ciao", "freno": 0.0, "sterzo": 0.4, "livello": "essenziale"})
        e, m = vp.controlla_radio(self.radio_ok(rec))
        self.assertEqual(e, "non_superata")
        self.assertIn("curva", m)

    def test_due_avvisi_stesso_giro(self):
        r, rec = self.giro_con_radio()
        for _ in range(2):
            rec["avvisi"].append({"t": T0, "giro": 2, "tipo": "x", "prio": 4, "ko": False, "richiesto": False, "testo": "ciao", "freno": 0, "sterzo": 0, "livello": "essenziale"})
        self.assertEqual(vp.controlla_radio(self.radio_ok(rec))[0], "non_superata")

    def test_muto_che_parla(self):
        r, rec = self.giro_con_radio()
        rec["avvisi"].append({"t": T0, "giro": 3, "tipo": "x", "prio": 4, "ko": False, "richiesto": False, "testo": "ciao", "freno": 0, "sterzo": 0, "livello": "muto"})
        e, m = vp.controlla_radio(self.radio_ok(rec))
        self.assertEqual(e, "non_superata")
        self.assertIn("muto", m)

    def test_risposta_lenta_e_lunga(self):
        r, rec = self.giro_con_radio()
        self.radio_ok(rec)
        rec["radio"][0]["ms_totale"] = 2500
        self.assertIn("aspettare", vp.controlla_radio(rec)[1])
        self.radio_ok(rec)
        rec["radio"][0]["radio"] = "una due tre quattro cinque sei sette otto nove dieci undici dodici tredici"
        self.assertIn("lunga", vp.controlla_radio(rec)[1])

    def test_silenzio_dopo_il_tasto(self):
        r, rec = self.giro_con_radio()
        rec = self.radio_ok(rec)
        rec["ptt"] = 6
        e, m = vp.controlla_radio(rec)
        self.assertEqual(e, "non_superata")
        self.assertIn("silenzio", m)

    def test_avviso_lungo(self):
        r, rec = self.giro_con_radio()
        rec["avvisi"].append({"t": T0, "giro": 4, "tipo": "x", "prio": 4, "ko": False, "richiesto": False, "testo": "uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici", "freno": 0, "sterzo": 0, "livello": "coach"})
        self.assertEqual(vp.controlla_radio(self.radio_ok(rec))[0], "non_superata")

    def test_altro_gioco(self):
        r, _ = sessione("ACC")
        self.assertEqual(vp.controlla_radio(chiudi(r))[0], "non_provata")

    def test_la_regia_vera_rispetta_un_avviso_per_giro(self):
        """Con la regia vera (non finta): tanti avvisi proposti, mai piu' di uno per giro e mai in curva."""
        r, rec = self.giro_con_radio(avvisa=lambda i: i % 3 == 0)
        self.assertEqual(vp.controlla_radio(self.radio_ok(rec))[0], "superata")
        self.assertTrue(rec["avvisi"])


class TestProva2Voce(unittest.TestCase):
    def rec(self, **k):
        r, _ = sessione()
        rec = chiudi(r)
        rec.update(k)
        return rec

    def test_senza_italiano(self):
        e, m = vp.controlla_voce_it(self.rec(win_it=False))
        self.assertEqual(e, "non_superata")
        self.assertIn("italiana", m)

    def test_veloce(self):
        rad = [{"id": 1, "codice": "benzina", "via": "windows", "ms_totale": 200}, {"id": 2, "codice": "gomme", "via": "windows", "ms_totale": 300}]
        self.assertEqual(vp.controlla_voce_it(self.rec(win_it=True, radio=rad))[0], "superata")

    def test_lento(self):
        rad = [{"id": 1, "codice": "benzina", "via": "windows", "ms_totale": 900}]
        self.assertEqual(vp.controlla_voce_it(self.rec(win_it=True, radio=rad))[0], "non_superata")

    def test_sconosciuto_e_senza_frasi(self):
        self.assertEqual(vp.controlla_voce_it(self.rec())[0], "non_provata")
        self.assertEqual(vp.controlla_voce_it(self.rec(win_it=True))[0], "non_provata")


class TestProve34Dati(unittest.TestCase):
    def test_lmu_superata(self):
        r, _ = sessione(giri=6)
        e, m = vp.controlla_dati_lmu(chiudi(r), giri_salvati())
        self.assertEqual(e, "superata", m)

    def test_lmu_benzina_ferma(self):
        r, _ = sessione(extra=lambda i: {"carburante": 40.0})
        e, m = vp.controlla_dati_lmu(chiudi(r), giri_salvati())
        self.assertEqual(e, "non_superata")
        self.assertIn("benzina", m.lower())

    def test_lmu_benzina_che_sale(self):
        r, _ = sessione(extra=lambda i: {"carburante": 20.0 + i * 0.3})
        self.assertIn("sale", vp.controlla_dati_lmu(chiudi(r), giri_salvati())[1])

    def test_lmu_gomme_della_superficie(self):
        """Il vecchio errore: 50-65 °C invece della carcassa."""
        r, _ = sessione(temp_gomme=[52.0, 51.0, 60.0, 58.0])
        e, m = vp.controlla_dati_lmu(chiudi(r), giri_salvati())
        self.assertEqual(e, "non_superata")
        self.assertIn("gomme", m)

    def test_lmu_distacchi_assenti_con_altre_auto(self):
        r, _ = sessione(distacco_davanti_ms=None, distacco_dietro_ms=None)
        e, m = vp.controlla_dati_lmu(chiudi(r), giri_salvati())
        self.assertEqual(e, "non_superata")
        self.assertIn("distacchi", m)

    def test_lmu_da_soli_in_pista_non_provata(self):
        r, _ = sessione(auto_in_pista=1, distacco_davanti_ms=None, distacco_dietro_ms=None)
        e, m = vp.controlla_dati_lmu(chiudi(r), giri_salvati())
        self.assertEqual(e, "non_provata")
        self.assertIn("altre auto", m)

    def test_lmu_tempo_salvato_diverso(self):
        r, _ = sessione()
        salvati = [dict(g, tempo_ms=g["tempo_ms"] + 500) for g in giri_salvati()]
        e, m = vp.controlla_dati_lmu(chiudi(r), salvati)
        self.assertEqual(e, "non_superata")
        self.assertIn("non coincide", m)

    def test_pochi_giri(self):
        r, _ = sessione(giri=2)
        self.assertEqual(vp.controlla_dati_lmu(chiudi(r), [])[0], "non_provata")

    def test_acc_superata_con_cambi(self):
        r, _ = sessione("ACC", extra=lambda i: {"tc": 3 if i < 120 else 4, "abs_livello": 2, "mappa_motore": 1})
        e, m = vp.controlla_dati_acc(chiudi(r), giri_salvati())
        self.assertEqual(e, "superata", m)

    def test_acc_senza_cambi_non_provata(self):
        r, _ = sessione("ACC", extra=lambda i: {"tc": 3, "abs_livello": 2, "mappa_motore": 1})
        e, m = vp.controlla_dati_acc(chiudi(r), giri_salvati())
        self.assertEqual(e, "non_provata")
        self.assertIn("TC", m)

    def test_acc_valore_impossibile(self):
        r, _ = sessione("ACC", extra=lambda i: {"tc": 999 if i == 50 else 3, "abs_livello": 2, "mappa_motore": 1})
        self.assertEqual(vp.controlla_dati_acc(chiudi(r), giri_salvati())[0], "non_superata")

    def test_lmu_non_vale_per_acc(self):
        r, _ = sessione("ACC")
        self.assertEqual(vp.controlla_dati_lmu(chiudi(r), giri_salvati())[0], "non_provata")


class TestProva5F1(unittest.TestCase):
    def f1(self, **k):
        r, _ = sessione("F1 25", temp_gomme=None, giri=4, **k)
        rec = chiudi(r)
        rec["f1_pacchetti"] = 5000
        return rec

    def test_superata_con_non_dato(self):
        rec = self.f1()
        rec["radio"] = [{"id": int((T0 + 40) * 1000), "tipo": "locale", "codice": "gomme", "via": "windows", "radio": vp.NON_DATO, "ms_totale": 100}]
        e, m = vp.controlla_dati_f1(rec)
        self.assertEqual(e, "superata", m)

    def test_numeri_inventati(self):
        rec = self.f1()
        rec["radio"] = [{"id": int((T0 + 40) * 1000), "tipo": "locale", "codice": "gomme", "via": "windows", "radio": "Gomme a 85 gradi.", "ms_totale": 100}]
        e, m = vp.controlla_dati_f1(rec)
        self.assertEqual(e, "non_superata")
        self.assertIn("non dà", m)

    def test_pochi_pacchetti(self):
        rec = self.f1()
        rec["f1_pacchetti"] = 3
        self.assertEqual(vp.controlla_dati_f1(rec)[0], "non_superata")

    def test_pacchetti_sconosciuti(self):
        rec = self.f1()
        rec["f1_pacchetti"] = None
        self.assertEqual(vp.controlla_dati_f1(rec)[0], "non_provata")

    def test_valore_impossibile(self):
        r, _ = sessione("F1 25", giri=4, extra=lambda i: {"velocita": 900.0 if i == 60 else 150.0})
        rec = chiudi(r)
        rec["f1_pacchetti"] = 5000
        self.assertEqual(vp.controlla_dati_f1(rec)[0], "non_superata")


class TestProva6InPista(unittest.TestCase):
    def test_run_cambia_ai_box(self):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        for i in range(6 * 45):
            ck.t = T0 + i * 2.0
            box = 100 <= i < 112
            r.campiona(stato("Le Mans Ultimate", i, in_box=box, velocita=0.0 if box else 150.0), run=1 if i < 100 else 2, cpu=i * 0.02)
        e, m = vp.controlla_in_pista(chiudi(r))
        self.assertEqual(e, "superata", m)

    def test_run_che_non_cambia(self):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        for i in range(6 * 45):
            ck.t = T0 + i * 2.0
            box = 100 <= i < 112
            r.campiona(stato("Le Mans Ultimate", i, in_box=box, velocita=0.0 if box else 150.0), run=1, cpu=i * 0.02)
        e, m = vp.controlla_in_pista(chiudi(r))
        self.assertEqual(e, "non_superata")
        self.assertIn("run", m)

    def test_senza_box_non_provata(self):
        r, _ = sessione()
        self.assertEqual(vp.controlla_in_pista(chiudi(r))[0], "non_provata")

    def test_delta_mai_calcolato(self):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        for i in range(6 * 45):
            ck.t = T0 + i * 2.0
            box = 100 <= i < 112
            r.campiona(stato("Le Mans Ultimate", i, in_box=box, velocita=0.0 if box else 150.0, delta_ms=None), run=1 if i < 100 else 2, cpu=i * 0.02)
        self.assertIn("delta", vp.controlla_in_pista(chiudi(r))[1])

    def test_ciclo_lento_e_processore(self):
        ck = Orologio()
        r = vp.Raccolta(ora=ck)
        t = T0
        for i in range(6 * 45):
            t += 5.0 if i % 3 == 0 else 2.0
            box = 100 <= i < 112
            r.campiona(stato("Le Mans Ultimate", i, in_box=box, velocita=0.0 if box else 150.0), ora=t, run=1 if i < 100 else 2, cpu=i * 1.5)
        e, m = vp.controlla_in_pista(chiudi(r))
        self.assertEqual(e, "non_superata")
        self.assertIn("lento", m)
        self.assertIn("processore", m)


class TestProve7_8_9_10(unittest.TestCase):
    def rec(self, **k):
        r, _ = sessione()
        rec = chiudi(r)
        rec.update(k)
        return rec

    def test_setup(self):
        self.assertEqual(vp.controlla_setup(self.rec())[0], "non_provata")
        ok = [{"creato": True, "leggibile": True, "prima_intatto": True, "motivo": ""}]
        self.assertEqual(vp.controlla_setup(self.rec(setup=ok))[0], "superata")
        for campo in ("creato", "leggibile", "prima_intatto"):
            cattivo = [dict(ok[0], **{campo: False})]
            self.assertEqual(vp.controlla_setup(self.rec(setup=cattivo))[0], "non_superata", campo)

    def test_setup_file_vero(self):
        """scrivi_svm racconta davvero cosa ha fatto: file creato, leggibile, setup di prima intatto."""
        visti = []
        ing_setup.OSSERVA[0] = lambda c, l, i: visti.append((c, l, i))
        try:
            with tempfile.TemporaryDirectory() as d:
                cart = os.path.join(d, "Settings", "Imola")
                os.makedirs(cart)
                with open(os.path.join(cart, "base.svm"), "wb") as f:
                    f.write(b"[GENERAL]\nNOME=1//x\n")
                ing_setup._osserva_scrittura(os.path.join(cart, "base.svm"), b"[GENERAL]\nNOME=1//x\n", os.path.join(cart, "nuovo.svm"))
                self.assertEqual(visti[-1], (False, False, True))
                with open(os.path.join(cart, "nuovo.svm"), "wb") as f:
                    f.write(b"[GENERAL]\nNOME=2//x\n")
                ing_setup._osserva_scrittura(os.path.join(cart, "base.svm"), b"[GENERAL]\nNOME=1//x\n", os.path.join(cart, "nuovo.svm"))
                self.assertEqual(visti[-1], (True, True, True))
                ing_setup._osserva_scrittura(os.path.join(cart, "base.svm"), b"diverso", os.path.join(cart, "nuovo.svm"))
                self.assertEqual(visti[-1], (True, True, False))
        finally:
            ing_setup.OSSERVA[0] = None

    def test_telecomando(self):
        self.assertEqual(vp.controlla_telecomando(self.rec())[0], "non_provata")
        ok = [{"t": T0, "codice": "sottosterzo_ingresso", "conferma": True, "salvata": True}]
        self.assertEqual(vp.controlla_telecomando(self.rec(tasti=ok))[0], "superata")
        self.assertEqual(vp.controlla_telecomando(self.rec(tasti=[dict(ok[0], conferma=False)]))[0], "non_superata")
        self.assertEqual(vp.controlla_telecomando(self.rec(tasti=[dict(ok[0], salvata=False)]))[0], "non_superata")
        liv = [{"t": T0, "codice": "muto", "conferma": True, "salvata": True}]
        self.assertEqual(vp.controlla_telecomando(self.rec(tasti=liv))[0], "non_superata")
        self.assertEqual(vp.controlla_telecomando(self.rec(tasti=liv, livelli=[{"t": T0 + 1, "da": "coach", "a": "muto"}]))[0], "superata")

    def test_telefono(self):
        self.assertEqual(vp.controlla_telefono(self.rec())[0], "non_provata")
        self.assertEqual(vp.controlla_telefono(self.rec(telefono=["lezione_arrivata"]))[0], "non_provata")
        self.assertEqual(vp.controlla_telefono(self.rec(telefono=["lezione_arrivata", "dopo_letto"]))[0], "superata")

    def test_garage(self):
        self.assertEqual(vp.controlla_garage(self.rec(freno_max=1.0))[0], "superata")
        self.assertEqual(vp.controlla_garage(self.rec(freno_max=0.7))[0], "non_provata")
        self.assertEqual(vp.controlla_garage(self.rec(freno_max=0.0))[0], "non_provata")

    def test_freno_a_fondo_dalla_raccolta(self):
        r, _ = sessione(extra=lambda i: {"freno": 1.0 if i == 77 else 0.0})
        self.assertEqual(vp.controlla_garage(chiudi(r))[0], "superata")


class TestDomandeEFile(unittest.TestCase):
    def sessione_completa(self, **k):
        r, _ = sessione(**k)
        rec = chiudi(r)
        rec.update(livelli=[{"t": T0, "da": "essenziale", "a": "muto"}], radio=[{"id": int((T0 + 50) * 1000), "tipo": "locale", "codice": "benzina", "via": "windows", "radio": "Benzina per otto giri.", "ms_totale": 180}], tasti=[{"t": T0, "codice": "sottosterzo_ingresso", "conferma": True, "salvata": True}],
                   garage=True, setup=[{"creato": True, "leggibile": True, "prima_intatto": True, "motivo": ""}], win_it=True)
        return rec

    def test_file_e_massimo_3_domande(self):
        st = vp._vuoto()
        f = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1.0.2", st, None)
        self.assertEqual({"sessione", "versione", "prove", "domande"} <= set(f), True)
        self.assertEqual(len(f["prove"]), 10)
        self.assertLessEqual(len(f["domande"]), 3)
        self.assertTrue(all({"id", "testo", "scelte"} <= set(d) for d in f["domande"]))
        self.assertTrue(all(p["esito"] in ("superata", "non_superata", "non_provata") and "motivo" in p for p in f["prove"]))
        self.assertLess(f["calcolo_ms"], 1000)

    def test_domanda_risposta_non_si_ripete(self):
        st = vp._vuoto()
        ris = {"risposte": [{"id": "x01-01", "domanda": "La voce si sentiva bene in cuffia?", "risposta": "Sì", "sessione": "s", "il": "2026-12-23T07:22:26Z"}]}
        f = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1.0.2", st, ris)
        self.assertNotIn("La voce si sentiva bene in cuffia?", [d["testo"] for d in f["domande"]])
        self.assertIn("Le risposte erano giuste?", [d["testo"] for d in f["domande"]])

    def test_domanda_senza_risposta_non_si_rifa_subito(self):
        st = vp._vuoto()
        a = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1", st, None)
        b = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1", st, None)
        ta = {d["testo"] for d in a["domande"]}
        self.assertFalse(ta & {d["testo"] for d in b["domande"]})

    def test_mappa_solo_su_pista_nuova(self):
        st = vp._vuoto()
        ris = {"risposte": [{"id": "x01-01", "domanda": "La voce si sentiva bene in cuffia?", "risposta": "Sì", "il": "1"},
                            {"id": "x01-01", "domanda": "Le risposte erano giuste?", "risposta": "Sì", "il": "2"}]}
        a = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1", st, ris)
        self.assertTrue(any(d["testo"].startswith("La mappa della pista") for d in a["domande"]))
        self.assertIn("pista1", st["piste_viste"])
        for _ in range(4):
            b = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1", st, ris)
            self.assertFalse(any(d["testo"].startswith("La mappa della pista") for d in b["domande"]))

    def test_nessuna_domanda_per_acc_dati(self):
        st = vp._vuoto()
        r, _ = sessione("ACC", extra=lambda i: {"tc": 3 if i < 120 else 4, "abs_livello": 2, "mappa_motore": 1})
        f = vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
        self.assertEqual(f["domande"], [])
        self.assertEqual({p["id"]: p["esito"] for p in f["prove"]}["x01-04"], "superata")

    def test_garage_f1_piu_meno_giusto(self):
        st = vp._vuoto()
        r, _ = sessione("F1 25", giri=4)
        rec = chiudi(r)
        rec.update(garage=True, f1_pacchetti=900)
        f = vp.verifica_sessione(rec, [], "1", st, None)
        d = [x for x in f["domande"] if x["id"] == "x01-10"]
        self.assertEqual(d[0]["scelte"], ["Più", "Meno", "Giusto"])

    def test_superata_due_volte_si_chiude_e_sparisce(self):
        st = vp._vuoto()
        for n in (1, 2):
            r, _ = sessione("ACC", extra=lambda i: {"tc": 3 if i < 120 else 4, "abs_livello": 2, "mappa_motore": 1})
            f = vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
            esiti = {p["id"]: p for p in f["prove"]}
            self.assertEqual(esiti["x01-04"]["esito"], "superata")
        self.assertTrue(st["prove"]["x01-04"]["chiusa"])
        self.assertIn("x01-04", f["chiuse"])
        r, _ = sessione("ACC")
        f3 = vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
        self.assertNotIn("x01-04", [p["id"] for p in f3["prove"]])
        self.assertIn("x01-04", f3["chiuse"])

    def test_non_superata_resta_col_motivo(self):
        st = vp._vuoto()
        r, _ = sessione(extra=lambda i: {"carburante": 40.0})
        f = vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
        x = {p["id"]: p for p in f["prove"]}["x01-03"]
        self.assertEqual(x["esito"], "non_superata")
        self.assertTrue(x["motivo"])
        self.assertFalse(st["prove"]["x01-03"].get("chiusa"))
        self.assertEqual(st["prove"]["x01-03"]["passate"], 0)

    def test_una_sola_superata_poi_fallita_riparte_da_zero(self):
        st = vp._vuoto()
        r, _ = sessione()
        vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
        self.assertEqual(st["prove"]["x01-03"]["passate"], 1)
        r, _ = sessione(extra=lambda i: {"carburante": 40.0})
        vp.verifica_sessione(chiudi(r), giri_salvati(), "1", st, None)
        self.assertEqual(st["prove"]["x01-03"]["passate"], 0)

    def test_risposta_negativa_riapre_la_prova(self):
        st = vp._vuoto()
        st["prove"]["x01-01"] = {"passate": 2, "chiusa": True}
        ris = {"risposte": [{"id": "x01-01", "domanda": "La voce si sentiva bene in cuffia?", "risposta": "A metà", "il": "9"}]}
        vp.applica_risposte(st, ris)
        self.assertFalse(st["prove"]["x01-01"]["chiusa"])
        self.assertEqual(st["prove"]["x01-01"]["passate"], 0)
        self.assertIn("A metà", st["prove"]["x01-01"]["ultimo"]["motivo"])
        vp.applica_risposte(st, ris)            # la stessa risposta non si riapplica
        self.assertEqual(len(st["risposte_viste"]), 1)

    def test_senza_italiano_voce_in_da_fare(self):
        st = vp._vuoto()
        rec = self.sessione_completa()
        rec["win_it"] = False
        f = vp.verifica_sessione(rec, giri_salvati(), "1", st, None)
        self.assertEqual(len(f["da_fare"]), 1)
        self.assertIn("italiana", f["da_fare"][0]["testo"])

    def test_scrittura_e_stato_su_disco(self):
        with tempfile.TemporaryDirectory() as d:
            st = vp.carica_stato(d)
            f = vp.verifica_sessione(self.sessione_completa(), giri_salvati(), "1", st, None)
            vp.scrivi_locale(d, f)
            vp.salva_stato(d, st)
            self.assertEqual(vp.carica_stato(d)["piste_viste"], st["piste_viste"])
            nomi = vp.da_inviare(d)
            self.assertEqual(len(nomi), 1)
            self.assertEqual(json.loads(nomi[0][1])["sessione"], f["sessione"])
            vp.segna_inviato(d, nomi[0][0])
            self.assertEqual(vp.da_inviare(d), [])

    def test_un_controllo_rotto_non_ferma_gli_altri(self):
        r, _ = sessione()
        rec = chiudi(r)
        rec["tasti"] = [{"codice": "x"}]          # campi mancanti: il controllo 8 si rompe
        out = vp.controlla_tutto(rec, giri_salvati())
        self.assertEqual(len(out), 10)
        self.assertEqual(out["x01-08"]["esito"], "non_provata")
        self.assertEqual(out["x01-03"]["esito"], "superata")


class TestCollegamenti(unittest.TestCase):
    def test_il_programma_e_collegato(self):
        def leggi(*p):
            with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
                return f.read()
        s = leggi("simapex", "server.py")
        for pezzo in ("verifica_prove.RACCOLTA.radio(voce)", "_campiona_prove(d)", "_invio_verifica(imp)", "_prove_chiudi_se_fermo()",
                      "_regia.osserva = _osserva_regia", "verifica_prove.RACCOLTA.tasto(", "evento_telefono(\"lezione_arrivata\")", "garage_usato()"):
            self.assertIn(pezzo, s)
        self.assertIn("self.osserva", leggi("simapex", "regia_radio.py"))

    def test_il_controllo_aspetta_che_non_si_guidi(self):
        with open(os.path.join(RADICE, "simapex", "server.py"), encoding="utf-8") as f:
            s = f.read()
        i = s.index("def _verifica_prove_lavoro")
        self.assertIn("while in_pista_ora()", s[i:i + 600])


class FintoArchivioLetture:
    DEPOSITO_PREDEFINITO = "a/b"

    def __init__(self, files):
        self.files, self.cancellati = dict(files), []

    def elenco_cartella(self, repo, tok, perc):
        return [k.rsplit("/", 1)[1] for k in self.files if k.startswith(perc + "/")]

    def leggi_file(self, repo, tok, perc):
        return self.files.get(perc)

    def elimina_file(self, repo, tok, perc):
        self.cancellati.append(perc)
        self.files.pop(perc, None)
        return True


class TestLetturaDalTelefono(unittest.TestCase):
    """Prova 9: il telefono (FINTO) lascia un segno in pc/telefono-letture, il PC lo legge, lo cancella e avvisa il controllo."""

    def giro(self, files, imp=None):
        from unittest import mock
        from simapex import server
        arch = FintoArchivioLetture(files)
        r = vp.Raccolta(ora=Orologio())
        with mock.patch.object(server, "invio", arch), mock.patch.object(server, "verifica_prove", mock.Mock(RACCOLTA=r)),                 mock.patch.object(server, "scrivi_log", lambda t: None):
            server._letture_dal_telefono(imp or {"gh_token": "x", "gh_repo": "a/b"})
        return r, arch

    SEGNO = json.dumps({"ora": "2026-12-23-101500", "fuori_casa": True, "cosa": "dopo_letto"})

    def test_il_segno_diventa_evento_e_il_file_si_cancella(self):
        r, a = self.giro({"pc/telefono-letture/2026-12-23-101500.json": self.SEGNO})
        self.assertEqual(r.telefono, ["dopo_letto"])
        self.assertEqual(a.cancellati, ["pc/telefono-letture/2026-12-23-101500.json"])

    def test_con_la_lezione_la_prova_9_e_superata(self):
        r, _ = self.giro({"pc/telefono-letture/a.json": self.SEGNO})
        r.evento_telefono("lezione_arrivata")
        self.assertEqual(vp.controlla_telefono({"telefono": r.telefono})[0], "superata")

    def test_a_casa_o_segno_strano_non_conta_ma_si_cancella(self):
        r, a = self.giro({"pc/telefono-letture/a.json": json.dumps({"ora": "x", "fuori_casa": False, "cosa": "dopo_letto"}),
                          "pc/telefono-letture/b.json": "non json", "pc/telefono-letture/c.json": json.dumps(["x"]),
                          "pc/telefono-letture/d.txt": self.SEGNO})
        self.assertEqual(r.telefono, [])
        self.assertEqual(len(a.cancellati), 3)      # il .txt non e' un segno: resta dov'e'

    def test_senza_chiave_o_senza_cartella_non_succede_niente(self):
        r, a = self.giro({"pc/telefono-letture/a.json": self.SEGNO}, imp={"gh_repo": "a/b"})
        self.assertEqual((r.telefono, a.cancellati), ([], []))
        r, a = self.giro({})
        self.assertEqual((r.telefono, a.cancellati), ([], []))

    def test_il_segno_non_ha_dati_personali_e_il_ciclo_lo_chiama(self):
        def leggi(*p):
            with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
                return f.read()
        s, h = leggi("simapex", "server.py"), leggi("telefono", "index.html")
        i = s.index("_ciclo_passo(\"letture dal telefono\", _letture_dal_telefono, imp)")
        self.assertIn("if not in_pista():", s[i - 200:i])      # solo a PC fermo, accanto alle altre letture dal telefono
        j = h.index("async function segnoDopoLetto")
        corpo = h[j:j + 900]
        self.assertIn("{ora:o,fuori_casa:true,cosa:'dopo_letto'}", corpo)
        self.assertIn("pc/telefono-letture/", corpo)
        self.assertIn("if(SUL_PC", corpo)      # a casa il segno non serve
        self.assertGreaterEqual(h.count("segnoDopoLetto()"), 2)      # pagina Prima e dopo + Dopo della sessione


if __name__ == "__main__":
    unittest.main()
