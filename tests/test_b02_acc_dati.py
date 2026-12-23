"""b02: tutti i dati di ACC dalle pagine intere della memoria condivisa (byte finti, nessun gioco)."""
import json
import struct
import tempfile
import unittest

from simapex import acc_estesi as E
from simapex import telemetria
from simapex.analisi import Analisi


def metti(buf, off, valore, tipo="f"):
    if tipo == "s":
        b = valore.encode("utf-16-le")
        buf[off:off + len(b)] = b
    elif isinstance(valore, (list, tuple)):
        struct.pack_into("<%d%s" % (len(valore), tipo), buf, off, *valore)
    else:
        struct.pack_into("<" + tipo, buf, off, valore)


def pagine(fis=None, gra=None, sta=None):
    """Tre pagine di ACC con quasi tutti i campi riempiti con valori credibili. fis/gra/sta: {nome: (valore, tipo)} da sovrascrivere."""
    f, g, s = bytearray(E.N_FIS), bytearray(E.N_GRA), bytearray(E.N_STA)
    O = E.O_FIS
    for nome, v, t in [
        ("gas", 0.8, "f"), ("brake", 0.0, "f"), ("fuel", 42.5, "f"), ("gear", 4, "i"), ("rpm", 6800, "i"), ("steerAngle", -0.2, "f"),
        ("speedKmh", 187.4, "f"), ("accG", [0.5, 1.0, -0.3], "f"), ("wheelSlip", [0.1, 0.1, 0.2, 0.2], "f"),
        ("wheelPressure", [27.1, 27.2, 26.5, 26.6], "f"), ("wheelAngularSpeed", [70, 71, 72, 73], "f"),
        ("tyreCoreTemp", [85, 86, 80, 81], "f"), ("suspensionTravel", [0.03, 0.031, 0.04, 0.041], "f"),
        ("tc", 0.0, "f"), ("carDamage", [1, 2, 3, 4, 5], "f"), ("numberOfTyresOut", 0, "i"), ("abs", 0.0, "f"),
        ("rideHeight", [0.05, 0.06], "f"), ("airTemp", 22.0, "f"), ("roadTemp", 31.0, "f"), ("finalFF", 0.5, "f"),
        ("brakeTemp", [420, 430, 380, 390], "f"), ("clutch", 0.0, "f"), ("brakeBias", 0.57, "f"), ("currentMaxRpm", 8000.0, "f"),
        ("slipRatio", [0.01, 0.01, 0.02, 0.02], "f"), ("slipAngle", [0.03, 0.03, 0.02, 0.02], "f"),
        ("suspensionDamage", [0, 0, 0, 0], "f"), ("waterTemp", 90.0, "f"), ("brakePressure", [0.6, 0.6, 0.4, 0.4], "f"),
        ("padLife", [28, 28, 27, 27], "f"), ("discLife", [30, 30, 29, 29], "f"), ("isEngineRunning", 1, "i"),
        ("heading", 0.1, "f"), ("pitch", 0.01, "f"), ("roll", 0.02, "f"), ("cgHeight", 0.3, "f"), ("turboBoost", 0.0, "f"),
        ("kerbVibration", 0.1, "f"), ("packetId", 1000, "i"),
    ]:
        metti(f, O[nome], v, t)
    O = E.O_GRA
    for nome, v, t in [
        ("packetId", 500, "i"), ("status", 2, "i"), ("session", 2, "i"), ("completedLaps", 3, "i"), ("position", 5, "i"),
        ("iCurrentTime", 40000, "i"), ("iLastTime", 118345, "i"), ("iBestTime", 117001, "i"), ("sessionTimeLeft", 1800000.0, "f"),
        ("distanceTraveled", 12000.0, "f"), ("isInPit", 0, "i"), ("currentSectorIndex", 1, "i"), ("lastSectorTime", 39000, "i"),
        ("numberOfLaps", 20, "i"), ("normalizedCarPosition", 0.42, "f"), ("activeCars", 20, "i"), ("playerCarID", 7, "i"),
        ("penaltyTime", 0.0, "f"), ("flag", 0, "i"), ("penalty", 0, "i"), ("isInPitLane", 0, "i"), ("mandatoryPitDone", 0, "i"),
        ("windSpeed", 3.5, "f"), ("windDirection", 1.0, "f"), ("TC", 4, "i"), ("TCCut", 1, "i"), ("EngineMap", 2, "i"), ("ABS", 3, "i"),
        ("fuelXLap", 2.9, "f"), ("wiperLV", 0, "i"), ("driverStintTotalTimeLeft", 3000000, "i"), ("driverStintTimeLeft", 900000, "i"),
        ("rainTyres", 0, "i"), ("usedFuel", 8.7, "f"), ("iDeltaLapTime", 350, "i"), ("iEstimatedLapTime", 118000, "i"),
        ("isDeltaPositive", 1, "i"), ("iSplit", 39000, "i"), ("isValidLap", 1, "i"), ("fuelEstimatedLaps", 14.6, "f"),
        ("missingMandatoryPits", 1, "i"), ("Clock", 50000.0, "f"), ("mfdTyreSet", 3, "i"), ("mfdFuelToAdd", 20.0, "f"),
        ("mfdTyrePressureLF", 27.0, "f"), ("mfdTyrePressureRF", 27.0, "f"), ("mfdTyrePressureLR", 26.0, "f"),
        ("mfdTyrePressureRR", 26.0, "f"), ("trackGripStatus", 2, "i"), ("rainIntensity", 1, "i"), ("rainIntensityIn10min", 2, "i"),
        ("rainIntensityIn30min", 3, "i"), ("currentTyreSet", 3, "i"), ("strategyTyreSet", 4, "i"), ("gapAhead", 1200, "i"),
        ("gapBehind", 800, "i"),
    ]:
        metti(g, O[nome], v, t)
    for nome, v in (("currentTime", "0:40.000"), ("lastTime", "1:58.345"), ("bestTime", "1:57.001"), ("tyreCompound", "dry_compound"),
                    ("trackStatus", "Green")):
        metti(g, O[nome], v, "s")
    ids = [0, 7] + [0] * 58
    metti(g, 976, ids, "i")
    metti(g, 256 + 12, [10.0, 2.0, -30.0], "f")
    metti(g, 1216, 7, "i")
    O = E.O_STA
    for nome, v in (("carModel", "ferrari_488_gt3"), ("track", "monza"), ("playerName", "Otto"), ("smVersion", "1.8.12"),
                    ("dryTyresName", "DHD2"), ("wetTyresName", "WH")):
        metti(s, O[nome], v, "s")
    for nome, v, t in (("maxRpm", 8000, "i"), ("maxFuel", 120.0, "f"), ("penaltiesEnabled", 1, "i"), ("sectorCount", 3, "i"),
                       ("PitWindowStart", 600000, "i"), ("PitWindowEnd", 1800000, "i"), ("isOnline", 0, "i"),
                       ("aidFuelRate", 1.0, "f"), ("aidTireRate", 1.0, "f"), ("aidMechanicalDamage", 0.0, "f")):
        metti(s, O[nome], v, t)
    for pag, extra, tab in ((f, fis, E.O_FIS), (g, gra, E.O_GRA), (s, sta, E.O_STA)):
        for nome, (v, t) in (extra or {}).items():
            metti(pag, tab[nome], v, t)
    return bytes(f), bytes(g), bytes(s)


class TestLayout(unittest.TestCase):
    def test_dimensioni_documento_ufficiale(self):
        self.assertEqual((E.N_FIS, E.N_GRA, E.N_STA), (800, 1588, 820))

    def test_offset_noti(self):
        # offset del documento ufficiale ACC 1.8.12 (calcolati a mano) e quelli gia' usati da telemetria.py
        for nome, off in (("gas", 4), ("fuel", 12), ("wheelPressure", 88), ("wheelAngularSpeed", 104), ("tyreCoreTemp", 152),
                          ("carDamage", 224), ("numberOfTyresOut", 244), ("abs", 252), ("rideHeight", 268), ("airTemp", 288),
                          ("localAngularVel", 296), ("brakeTemp", 348), ("clutch", 364), ("tyreTempI", 368), ("tyreTempO", 400),
                          ("isAIControlled", 416), ("brakeBias", 564), ("currentMaxRpm", 588), ("slipRatio", 640), ("tcinAction", 672),
                          ("suspensionDamage", 680), ("waterTemp", 712), ("brakePressure", 716), ("padLife", 740), ("discLife", 756),
                          ("absVibrations", 796)):
            self.assertEqual(E.O_FIS[nome], off, nome)
        for nome, off in (("currentTime", 12), ("completedLaps", 132), ("iCurrentTime", 140), ("sessionTimeLeft", 152),
                          ("isInPit", 160), ("currentSectorIndex", 164), ("lastSectorTime", 168), ("numberOfLaps", 172),
                          ("tyreCompound", 176), ("normalizedCarPosition", 248), ("activeCars", 252), ("playerCarID", 1216),
                          ("penaltyTime", 1220), ("flag", 1224), ("penalty", 1228), ("isInPitLane", 1236), ("mandatoryPitDone", 1244),
                          ("TC", 1268), ("EngineMap", 1276), ("ABS", 1280), ("fuelXLap", 1284), ("usedFuel", 1324),
                          ("iDeltaLapTime", 1360), ("iEstimatedLapTime", 1396), ("iSplit", 1404), ("isValidLap", 1408),
                          ("fuelEstimatedLaps", 1412), ("trackStatus", 1416), ("missingMandatoryPits", 1484), ("Clock", 1488),
                          ("GlobalYellow", 1500), ("GlobalRed", 1528), ("mfdTyreSet", 1532), ("trackGripStatus", 1556),
                          ("currentTyreSet", 1572), ("gapAhead", 1580), ("gapBehind", 1584)):
            self.assertEqual(E.O_GRA[nome], off, nome)
        for nome, off in (("numberOfSessions", 60), ("carModel", 68), ("track", 134), ("playerNick", 332), ("sectorCount", 400),
                          ("maxRpm", 412), ("maxFuel", 416), ("penaltiesEnabled", 464), ("PitWindowStart", 676), ("isOnline", 684),
                          ("dryTyresName", 688), ("wetTyresName", 754)):
            self.assertEqual(E.O_STA[nome], off, nome)

    def test_pagine_finte_hanno_la_misura_giusta(self):
        f, g, s = pagine()
        self.assertEqual((len(f), len(g), len(s)), (800, 1588, 820))
        self.assertEqual(telemetria.BYTE_PAGINA, {"physics": 800, "graphics": 1588, "static": 820})


class TestFisica(unittest.TestCase):
    def setUp(self):
        self.f = E.fisica(pagine()[0])

    def test_gomme_per_ruota(self):
        r = self.f["ruote"]
        self.assertEqual(len(r), 4)
        self.assertAlmostEqual(r[0]["pressione_kpa"], 186.8, 1)          # 27,1 psi
        self.assertEqual(r[1]["temp_carcassa_c"], 86.0)
        self.assertEqual(r[2]["sosp_escursione_m"], 0.04)
        self.assertEqual(self.f["pressioni_kpa"][3], round(26.6 * 6.894757, 1))

    def test_campi_non_usati_da_acc_restano_vuoti(self):
        # tyreWear, wheelLoad, camber, tyreTempI/M/O arrivano a zero in ACC: mai «0 gradi» o «0% usura» inventati
        r = self.f["ruote"][0]
        for k in ("usura_pct", "carico_n", "campanatura_rad", "temp_sup_c", "sporco_gomma"):
            self.assertIsNone(r[k], k)
        self.assertIsNone(self.f["temp_gomme_sup"])

    def test_zone_gomma_se_ci_sono(self):
        f, _, _ = pagine({"tyreTempI": ([90, 91, 92, 93], "f"), "tyreTempM": ([80, 81, 82, 83], "f"), "tyreTempO": ([70, 71, 72, 73], "f"),
                          "wheelLoad": ([3000, 3100, 3200, 3300], "f")})
        r = E.fisica(f)["ruote"]
        self.assertEqual(r[1]["temp_sup_c"], [91.0, 81.0, 71.0])         # interna, centro, esterna
        self.assertEqual(r[2]["carico_n"], 3200.0)

    def test_freni(self):
        r = self.f["ruote"]
        self.assertEqual(r[0]["freno_temp_c"], 420.0)
        self.assertEqual(r[2]["freno_pressione"], 0.4)
        self.assertEqual(r[3]["freno_pastiglia"], 27.0)
        self.assertEqual(r[0]["freno_disco"], 30.0)
        self.assertEqual(self.f["ripartizione_freno"], 57.0)

    def test_slip_sospensioni_altezze_danni(self):
        self.assertEqual(self.f["ruote"][2]["slip"], 0.2)
        self.assertEqual(self.f["ruote"][0]["slip_rapporto"], 0.01)
        self.assertEqual(self.f["sospensioni"]["altezza_ant_m"], 0.05)
        self.assertEqual(self.f["sospensioni"]["altezza_post_m"], 0.06)
        self.assertEqual(self.f["danni_carrozzeria"], {"davanti": 1.0, "dietro": 2.0, "sinistra": 3.0, "destra": 4.0, "centro": 5.0})
        self.assertEqual(self.f["danno_totale"], 15.0)

    def test_motore_ffb_g_ruote_fuori(self):
        self.assertEqual(self.f["acqua_c"], 90.0)
        self.assertEqual(self.f["motore"]["giri_max"], 8000.0)
        self.assertIs(self.f["motore"]["acceso"], True)
        self.assertEqual(self.f["ffb_gioco"], 0.5)
        self.assertIs(self.f["ffb_saturo"], False)
        self.assertEqual(self.f["g_laterale"], 0.5)
        self.assertEqual(self.f["g_longitudinale"], -0.3)
        self.assertEqual(self.f["ruote_fuori_n"], 0)
        self.assertEqual(self.f["temp_aria_c"], 22.0)
        f, _, _ = pagine({"numberOfTyresOut": (4, "i"), "finalFF": (0.99, "f"), "tcinAction": (1, "i"), "absInAction": (0, "i")})
        d = E.fisica(f)
        self.assertEqual(d["ruote_fuori_n"], 4)
        self.assertIs(d["ffb_saturo"], True)
        self.assertIs(d["tc_attivo"], True)
        self.assertIs(d["abs_attivo"], False)

    def test_valori_impossibili_diventano_vuoti(self):
        nan = float("nan")
        f, _, _ = pagine({"wheelPressure": ([nan, 27, 27, 27], "f"), "waterTemp": (9999.0, "f"), "brakeTemp": ([420, 430, 380, 1e9], "f"),
                          "numberOfTyresOut": (9, "i"), "brakeBias": (3.5, "f"), "carDamage": ([1, 2, nan, 4, 5], "f"),
                          "accG": ([float("inf"), 0, 0], "f")})
        d = E.fisica(f)
        self.assertIsNone(d["pressioni_kpa"])
        self.assertIsNone(d["acqua_c"])
        self.assertIsNone(d["ruote"][0]["freno_temp_c"])
        self.assertIsNone(d["ruote_fuori_n"])
        self.assertIsNone(d["ripartizione_freno"])
        self.assertIsNone(d["danni_carrozzeria"])
        self.assertIsNone(d["g_laterale"])
        json.dumps(d, allow_nan=False)             # nessun NaN/infinito puo' arrivare al browser

    def test_tutto_zero_non_si_rompe(self):
        d = E.fisica(bytes(E.N_FIS))
        json.dumps(d, allow_nan=False)
        self.assertIsNone(d["ripartizione_freno"])

    def test_pagina_corta_o_assente(self):
        self.assertIsNone(E.fisica(None))
        self.assertIsNone(E.fisica(bytes(512)))
        self.assertEqual(E.estesi(bytes(512), bytes(1280), bytes(256)), {})


class TestGrafica(unittest.TestCase):
    def setUp(self):
        self.g = E.grafica(pagine()[1])

    def test_giro_valido_settore_stima_delta(self):
        self.assertIs(self.g["giro_valido"], True)
        self.assertEqual(self.g["settore"], 2)
        self.assertEqual(self.g["delta_migliore_s"], 0.35)
        self.assertEqual(self.g["stima_giro_s"], 118.0)
        self.assertEqual(self.g["ultimo_settore_ms"], 39000)
        self.assertEqual(self.g["tipo_sessione"], "Gara")
        _, g, _ = pagine(gra={"isValidLap": (0, "i"), "isDeltaPositive": (0, "i"), "currentSectorIndex": (2, "i")})
        d = E.grafica(g)
        self.assertIs(d["giro_valido"], False)
        self.assertEqual(d["delta_migliore_s"], -0.35)
        self.assertEqual(d["settore"], 3)
        _, g, _ = pagine(gra={"currentSectorIndex": (7, "i")})
        self.assertIsNone(E.grafica(g)["settore"])

    def test_penalita_e_bandiere(self):
        self.assertEqual(self.g["penalita"], 0)
        self.assertFalse(self.g["penalita_taglio"])
        _, g, _ = pagine(gra={"penalty": (2, "i"), "penaltyTime": (10.0, "f"), "flag": (1, "i"), "GlobalYellow": (1, "i"),
                              "GlobalYellow2": (1, "i"), "GlobalRed": (1, "i")})
        d = E.grafica(g)
        self.assertEqual(d["penalita"], 1)
        self.assertEqual(d["penalita_tempo_s"], 10.0)
        self.assertEqual(d["penalita_tipo"], "taglio: stop and go 10 s")
        self.assertTrue(d["penalita_taglio"])
        b = d["bandiere"]
        self.assertEqual(b["gialla_sessione"], "gialla")
        self.assertEqual(b["gialle_settore"], [False, True, False])
        self.assertTrue(b["blu"] and b["rossa"])
        self.assertEqual(b["bandiera_giocatore"], "blu")
        _, g, _ = pagine(gra={"penalty": (99, "i")})
        self.assertEqual(E.grafica(g)["penalita_tipo"], "sconosciuta 99")      # un codice nuovo del gioco non rompe nulla

    def test_gomme_carburante_regolazioni(self):
        g = self.g
        self.assertEqual(g["mescola"], "dry_compound")
        self.assertEqual(g["set_gomme_attuale"], 3)
        self.assertEqual(g["set_gomme_strategia"], 4)
        self.assertEqual(g["mfd"]["pressioni_psi"], [27.0, 27.0, 26.0, 26.0])
        self.assertEqual(g["consumo_giro_l"], 2.9)
        self.assertEqual(g["giri_di_benzina"], 14.6)
        self.assertEqual(g["benzina_usata"], 8.7)
        self.assertEqual(g["tc_taglio"], 1)
        self.assertEqual(g["stato_pista"], "Green")

    def test_pioggia_e_grip(self):
        g = self.g
        self.assertEqual(g["pioggia_livello"], 1)
        self.assertEqual(g["pioggia"], 0.2)
        self.assertEqual(g["pioggia_10min"], 0.4)
        self.assertEqual(g["pioggia_30min"], 0.6)
        self.assertEqual(g["aderenza_pista"], "ottimale")
        self.assertEqual(g["meteo"]["aderenza_pista"], "ottimale")
        self.assertEqual(g["meteo"]["vento_ms"], 3.5)
        _, g2, _ = pagine(gra={"rainIntensity": (42, "i"), "trackGripStatus": (-3, "i")})
        d = E.grafica(g2)
        self.assertIsNone(d["pioggia"])
        self.assertIsNone(d["aderenza_pista"])

    def test_distacchi_tempo_rimasto_soste(self):
        g = self.g
        self.assertEqual(g["gap_davanti_ms"], 1200)
        self.assertEqual(g["gap_dietro_ms"], 800)
        self.assertEqual(g["dietro_davanti_s"], 1.2)
        self.assertEqual(g["auto_in_pista"], 20)
        self.assertEqual(g["tempo_guida_rimasto_s"], 900)
        self.assertEqual(g["tempo_guida_totale_rimasto_s"], 3000)
        self.assertEqual(g["soste_obbligatorie_mancanti"], 1)
        self.assertIs(g["sosta_obbligatoria_fatta"], False)
        _, g2, _ = pagine(gra={"gapAhead": (-1, "i"), "gapBehind": (0, "i"), "missingMandatoryPits": (-5, "i")})
        d = E.grafica(g2)
        self.assertIsNone(d["gap_davanti_ms"])
        self.assertIsNone(d["gap_dietro_ms"])
        self.assertIsNone(d["soste_obbligatorie_mancanti"])

    def test_tutto_zero_e_corta(self):
        json.dumps(E.grafica(bytes(E.N_GRA)), allow_nan=False)
        self.assertIsNone(E.grafica(bytes(1420)))


class TestStatica(unittest.TestCase):
    def test_dati_fissi_senza_nomi(self):
        s = E.statica(pagine()[2])
        self.assertEqual(s["serbatoio"], 120.0)
        self.assertEqual(s["giri_motore_max"], 8000)
        self.assertEqual(s["mescola_secco"], "DHD2")
        self.assertEqual(s["mescola_bagnato"], "WH")
        self.assertEqual(s["finestra_soste"], [600000, 1800000])
        self.assertIs(s["penalita_attive"], True)
        self.assertIs(s["online"], False)
        self.assertEqual(s["versione_memoria"], "1.8.12")
        self.assertNotIn("Otto", json.dumps(s))          # il nome del pilota non viene letto
        self.assertIsNone(E.statica(bytes(256)))


class TestTracciatore(unittest.TestCase):
    def campione(self, giro, sett, cur, ultimo_s, ultimo_giro=None, **k):
        d = {"auto": "a", "pista": "p", "sessione": 2, "giri_completati": giro, "settore": sett, "giro_corrente_ms": cur,
             "ultimo_settore_ms": ultimo_s, "ultimo_giro_ms": ultimo_giro, "miglior_giro_ms": ultimo_giro, "pos_norm": 0.1}
        d.update(k)
        return d

    def giro(self, t, giro, s1, s2, tot, cumulativo=False):
        """Un giro: s1 e s2 (ms) e tempo del giro; il gioco da' i tempi singoli oppure cumulativi."""
        t.aggiorna(self.campione(giro, 1, 100, None))
        t.aggiorna(self.campione(giro, 1, s1 - 200, None))
        d = self.campione(giro, 2, s1 + 100, s1)
        t.aggiorna(d)
        t.aggiorna(self.campione(giro, 2, s1 + s2 - 200, s1))
        d = self.campione(giro, 3, s1 + s2 + 100, s1 + s2 if cumulativo else s2)
        t.aggiorna(d)
        t.aggiorna(self.campione(giro, 3, tot - 100, d["ultimo_settore_ms"]))
        return t.aggiorna(self.campione(giro + 1, 1, 50, tot - s1 - s2 if not cumulativo else tot, tot))

    def test_settori_singoli(self):
        t = E.Tracciatore()
        d = {}
        t.aggiorna(self.campione(0, 1, 100, None))
        self.giro(t, 0, 30000, 40000, 118000)
        d = self.campione(1, 1, 60, None, 118000)
        t.aggiorna(d)
        self.assertEqual(d["ultimi_settori_ms"], [30000, 40000, 48000])
        self.assertEqual(sum(d["ultimi_settori_ms"]), 118000)
        self.assertEqual(d["settori_miglior_giro_ms"], [30000, 40000, 48000])

    def test_settori_cumulativi_si_riconoscono(self):
        t = E.Tracciatore()
        self.giro(t, 0, 30000, 40000, 118000, cumulativo=True)
        d = self.campione(1, 1, 60, None, 118000)
        t.aggiorna(d)
        self.assertEqual(d["ultimi_settori_ms"], [30000, 40000, 48000])

    def test_settori_incoerenti_restano_vuoti(self):
        t = E.Tracciatore()
        t.aggiorna(self.campione(0, 1, 100, None))
        t.aggiorna(self.campione(0, 1, 29800, None))
        t.aggiorna(self.campione(0, 2, 30100, 30000))
        t.aggiorna(self.campione(0, 2, 69800, 30000))
        t.aggiorna(self.campione(0, 3, 70100, 12345))                  # ne' singolo (42345) ne' cumulativo (12345) vicino a 70 s
        d = self.campione(1, 1, 60, None, 118000)
        t.aggiorna(d)
        self.assertIsNone(d["ultimi_settori_ms"])

    def test_il_giro_in_corso_mostra_i_settori_gia_fatti(self):
        t = E.Tracciatore()
        t.aggiorna(self.campione(0, 1, 100, None))
        t.aggiorna(self.campione(0, 2, 30100, 30000))
        d = self.campione(0, 2, 31000, 30000)
        t.aggiorna(d)
        self.assertEqual(d["settori_corrente_ms"], [30000, None, None])

    def test_cambio_auto_azzera(self):
        t = E.Tracciatore()
        t.aggiorna(self.campione(0, 1, 100, None))
        t.aggiorna(self.campione(0, 2, 30100, 30000))
        d = self.campione(0, 2, 31000, 30000, auto="b")
        t.aggiorna(d)
        self.assertEqual(d["settori_corrente_ms"], [None, None, None])

    def test_cambi_regolazioni(self):
        t = E.Tracciatore()
        base = {"tc": 4, "tc_taglio": 1, "abs_livello": 3, "mappa_motore": 2, "ripartizione_freno": 57.0}
        t.aggiorna(self.campione(5, 1, 100, None, **base))
        d = self.campione(5, 1, 200, None, **dict(base, tc=5, ripartizione_freno=57.04))
        t.aggiorna(d)
        self.assertEqual([c["cosa"] for c in d["cambi_regolazioni"]], ["tc"])          # 57.0 -> 57.04 e' solo rumore
        self.assertEqual(d["cambi_regolazioni"][0]["da"], 4)
        self.assertEqual(d["cambi_regolazioni"][0]["a"], 5)
        self.assertEqual(d["cambi_regolazioni"][0]["giro"], 5)
        d = self.campione(5, 1, 300, None, **dict(base, tc=5, abs_livello=6, ripartizione_freno=58.0))
        t.aggiorna(d)
        self.assertEqual([c["cosa"] for c in d["cambi_regolazioni"]], ["tc", "abs", "ripartizione"])
        self.assertEqual(d["regolazioni_acc"]["abs"], 6)

    def test_un_valore_che_manca_non_e_un_cambio(self):
        t = E.Tracciatore()
        t.aggiorna(self.campione(5, 1, 100, None, tc=4))
        d = self.campione(5, 1, 200, None, tc=None)
        t.aggiorna(d)
        d = self.campione(5, 1, 300, None, tc=4)
        t.aggiorna(d)
        self.assertEqual(d["cambi_regolazioni"], [])

    def test_massimo_20_cambi(self):
        t = E.Tracciatore()
        for i in range(40):
            d = self.campione(5, 1, 100 + i, None, tc=i)
            t.aggiorna(d)
        self.assertEqual(len(d["cambi_regolazioni"]), 20)


class TestLettore(unittest.TestCase):
    def test_stato_con_tutto(self):
        f, g, s = pagine()
        d = telemetria.Lettore(lambda n: {"physics": f, "graphics": g, "static": s}[n]).stato()
        self.assertTrue(d["collegato"])
        # i campi di sempre non cambiano
        self.assertEqual(d["marcia"], "3")
        self.assertEqual(d["pressioni"][0], 27.1)
        self.assertEqual(d["temp_gomme"], [85.0, 86.0, 80.0, 81.0])
        self.assertEqual(d["pista"], "monza")
        self.assertIs(d["giro_valido"], True)
        # e quelli nuovi ci sono
        self.assertEqual(d["ruote"][1]["freno_temp_c"], 430.0)
        self.assertEqual(d["tc_taglio"], 1)
        self.assertEqual(d["serbatoio"], 120.0)
        self.assertEqual(d["settore"], 2)
        self.assertEqual(d["mescola"], "dry_compound")
        self.assertNotIn("errore_estesi", d)
        json.dumps(d, allow_nan=False)

    def test_pagine_vecchie_corte_funzionano_come_prima(self):
        f, g, s = pagine()
        d = telemetria.Lettore(lambda n: {"physics": f[:512], "graphics": g[:1420], "static": s[:256]}[n]).stato()
        self.assertTrue(d["collegato"])
        self.assertEqual(d["pista"], "monza")
        self.assertNotIn("ruote", d)

    def test_errore_nei_campi_nuovi_non_toglie_i_vecchi(self):
        f, g, s = pagine()
        L = telemetria.Lettore(lambda n: {"physics": f, "graphics": g, "static": s}[n])
        from simapex import acc_estesi
        orig = acc_estesi.estesi
        acc_estesi.estesi = lambda *a: 1 / 0
        try:
            d = L.stato()
        finally:
            acc_estesi.estesi = orig
        self.assertTrue(d["collegato"])
        self.assertEqual(d["pista"], "monza")
        self.assertIn("errore_estesi", d)

    def test_static_si_rilegge_solo_ogni_5_secondi(self):
        f, g, s = pagine()
        n = {"static": 0}

        def leggi(nome):
            if nome == "static":
                n["static"] += 1
            return {"physics": f, "graphics": g, "static": s}[nome]
        L = telemetria.Lettore(leggi)
        for _ in range(20):
            L.stato()
        self.assertEqual(n["static"], 1)
        L._t_statica -= 6
        L.stato()
        self.assertEqual(n["static"], 2)

    def test_nuovo_giro_porta_i_settori_nel_formato_comune(self):
        L = telemetria.Lettore(lambda n: {"physics": self.f, "graphics": self.g, "static": self.s}[n])
        self.f, _, self.s = pagine()

        def passo(giro, sett, cur, ultimo_s, ultimo_giro=0, miglior=0):
            _, self.g, _ = pagine(gra={"completedLaps": (giro, "i"), "currentSectorIndex": (sett - 1, "i"), "iCurrentTime": (cur, "i"),
                                       "lastSectorTime": (ultimo_s, "i"), "iLastTime": (ultimo_giro, "i"), "iBestTime": (miglior, "i")})
            return L.stato()
        passo(2, 1, 100, 0)
        passo(2, 1, 29800, 0)
        passo(2, 2, 30100, 30000)
        passo(2, 2, 69800, 30000)
        passo(2, 3, 70100, 40000)
        passo(2, 3, 117900, 40000)
        d = passo(3, 1, 80, 48000, 118000, 118000)
        self.assertEqual(d["ultimi_settori_ms"], [30000, 40000, 48000])
        self.assertEqual(d["giri_completati"], 3)


class TestGiriSalvati(unittest.TestCase):
    """I giri di ACC arrivano al registro con settori e motivo dello sporco (stessa logica di b01)."""

    def campione(self, giro, i, **k):
        d = {"collegato": True, "gioco": "ACC", "auto": "ferrari_488_gt3", "pista": "monza", "sessione": 2, "giri_completati": giro,
             "ultimo_giro_ms": 89800 - 100 * giro, "miglior_giro_ms": 89000, "pos_norm": i / 300.0, "velocita": 150.0, "marcia": "4",
             "acceleratore": 0.7, "freno": 0.0, "sterzo": 0.0, "giro_valido": True, "ruote_fuori_n": 0, "danno_totale": 15.0,
             "penalita_tempo_s": 0.0, "penalita_taglio": False, "temp_gomme": [85] * 4, "pressioni": [27] * 4, "carburante": 40.0,
             "ultimi_settori_ms": [30000, 30000, 29800 - giro * 100], "coordinate": [i, 0.0, 0.0], "in_box": False, "giro_corrente_ms": i * 300}
        d.update(k)
        return d

    def giri(self, spec):
        a = Analisi(tempfile.mkdtemp())
        for i in range(300):
            a.alimenta(self.campione(0, i))
        for j, extra in enumerate(spec):
            for i in range(300):
                a.alimenta(self.campione(j + 1, i, **(extra if i == 100 else {})))
        a.alimenta(self.campione(len(spec) + 1, 0))
        return a

    def test_pulito_con_settori(self):
        a = self.giri([{}, {}])
        self.assertEqual(len(a.giri), 2)
        self.assertEqual(a.giri[0]["settori"], [30000, 30000, 29600])
        self.assertFalse(a.giri[0]["sporco"])

    def test_annullato(self):
        a = self.giri([{}, {"giro_valido": False}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "annullato")

    def test_quattro_ruote_fuori(self):
        a = self.giri([{}, {"ruote_fuori_n": 4}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "limiti_pista")
        self.assertTrue(a.giri[-1]["valido"])

    def test_taglio_con_penalita_di_tempo(self):
        a = self.giri([{}, {"penalita_tempo_s": 5.0}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "limiti_pista")

    def test_penalita_vecchia_non_sporca_i_giri_dopo(self):
        a = Analisi(tempfile.mkdtemp())
        for giro in range(4):
            for i in range(300):
                a.alimenta(self.campione(giro, i, penalita_taglio=True, penalita_tempo_s=10.0))
        a.alimenta(self.campione(4, 0, penalita_taglio=True, penalita_tempo_s=10.0))
        self.assertTrue(a.giri)
        self.assertTrue(all(not g["sporco"] for g in a.giri))

    def test_penalita_nuova_di_taglio(self):
        a = Analisi(tempfile.mkdtemp())
        for giro in range(4):
            for i in range(300):
                a.alimenta(self.campione(giro, i, penalita_taglio=(giro == 2 and i > 100)))
        a.alimenta(self.campione(4, 0))
        self.assertEqual([g["sporco_motivo"] for g in a.giri], [None, "limiti_pista", None][:len(a.giri)])

    def test_incidente_dal_danno(self):
        a = self.giri([{}, {"danno_totale": 60.0}])
        self.assertEqual(a.giri[-1]["sporco_motivo"], "incidente")
        b = self.giri([{}, {"danno_totale": 17.0}])           # un graffio non conta
        self.assertFalse(b.giri[-1]["sporco"])

    def test_come_si_contano_i_giri_non_cambia(self):
        a = self.giri([{}, {"ruote_fuori_n": 4}, {"giro_valido": False}])
        self.assertEqual([g["tempo_ms"] for g in a.giri], [89600, 89500, 89400])
        self.assertEqual([g["sporco_motivo"] for g in a.giri], [None, "limiti_pista", "annullato"])
        self.assertEqual(len(a.giri), 3)


class TestMeteoComeInsieme(unittest.TestCase):
    """`meteo` di ACC/LMU e' un insieme di campi: foglio e radio non devono leggerlo come una frase (la parola «pioggia» e' una chiave)."""

    def test_asciutto_resta_asciutto(self):
        from simapex import foglio, risposte_radio
        f, g, s = pagine(gra={"rainIntensity": (0, "i")})
        d = telemetria.Lettore(lambda n: {"physics": f, "graphics": g, "static": s}[n]).stato()
        self.assertIsInstance(d["meteo"], dict)
        self.assertFalse(foglio.meteo_di(d)["bagnato"])
        self.assertNotIn("{", foglio.meteo_di(d)["testo"])
        self.assertNotIn("{", risposte_radio.r_meteo(d))

    def test_pioviggine_e_bagnato(self):
        from simapex import foglio
        f, g, s = pagine()           # rainIntensity = 1 (pioviggine)
        d = telemetria.Lettore(lambda n: {"physics": f, "graphics": g, "static": s}[n]).stato()
        self.assertTrue(foglio.meteo_di(d)["bagnato"])


if __name__ == "__main__":
    unittest.main()
