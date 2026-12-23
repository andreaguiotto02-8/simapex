# -*- coding: utf-8 -*-
"""b03: tutti i dati di F1 25 con pacchetti FINTI costruiti campo per campo dalla documentazione ufficiale EA (formato 2025).
I pacchetti qui sono impacchettati struct per struct (non con gli offset del programma), cosi' un offset sbagliato si vede."""
import json
import struct
import time
import unittest

from simapex import analisi, f1, f1_estesi

P = 3          # indice dell'auto del giocatore


def intest(pid, player=P):
    return struct.pack("<HBBBBBQfIIBB", 2025, 25, 1, 0, 1, pid, 1, 12.5, 100, 100, player, 255)


def lap_data(ultimo=0, corrente=0, s1=(0, 0), s2=(0, 0), dav=(0, 0), lead=(0, 0), dist=0.0, tot=0.0, scd=0.0, pos=1, giro=1, pit=0, soste=0,
             sett=0, inval=0, pen=0, avv=0, taglio=0, dt=0, sg=0, griglia=1, stato=4, ris=2, corsia=0, t_corsia=0, t_sosta=0, scontare=0, trap=0.0, trapgiro=255):
    return (struct.pack("<IIHBHBHBHB", ultimo, corrente, s1[0], s1[1], s2[0], s2[1], dav[0], dav[1], lead[0], lead[1])
            + struct.pack("<fff", dist, tot, scd)
            + struct.pack("<BBBBBBBBBBBBB", pos, giro, pit, soste, sett, inval, pen, avv, taglio, dt, sg, griglia, stato)
            + struct.pack("<B", ris) + struct.pack("<BHHB", corsia, t_corsia, t_sosta, scontare) + struct.pack("<fB", trap, trapgiro))


def pacchetto_giri(player=P, extra=None, altri=None):
    corpo = b""
    for k in range(22):
        kw = dict(altri.get(k, {})) if altri else {}
        kw.setdefault("pos", k + 1)
        if k == player:
            kw.update(extra or {})
        corpo += lap_data(**kw)
    return intest(2, player) + corpo + b"\xff\xff"


def telemetria(player=P, **kw):
    corpo = b""
    for k in range(22):
        if k == player:
            corpo += (struct.pack("<HfffBbHBBH", kw.get("vel", 200), 0.7, -0.1, 0.0, kw.get("frizione", 30), 5, 9500, kw.get("drs", 1), 80, 0x7FFF)
                      + struct.pack("<4H", 500, 510, 400, 410) + struct.pack("<4B", 95, 96, 85, 86) + struct.pack("<4B", 100, 101, 90, 91)
                      + struct.pack("<H", 112) + struct.pack("<4f", 22.0, 22.1, 23.0, 23.1) + struct.pack("<4B", *kw.get("sup", (0, 0, 0, 0))))
        else:
            corpo += bytes(60)
    return intest(6, player) + corpo + struct.pack("<BBb", 255, 255, 6)


def stato_auto(player=P, **kw):
    corpo = b""
    for k in range(22):
        if k == player:
            corpo += (struct.pack("<5B", 2, 1, 1, 56, kw.get("lim", 0)) + struct.pack("<3f", 42.5, 110.0, 21.3)
                      + struct.pack("<HHBBH", 15000, 4000, 8, 1, 120) + struct.pack("<BBB", 18, 17, 7) + struct.pack("<b", kw.get("fl", 2))
                      + struct.pack("<ff", 300000.0, 90000.0) + struct.pack("<f", 2000000.0) + struct.pack("<B", 2)
                      + struct.pack("<fff", 1000000.0, 500000.0, 1500000.0) + struct.pack("<B", 0))
        else:
            corpo += bytes(55)
    return intest(7, player) + corpo


def danni(player=P, ala=(0, 0, 0, 0, 0, 0)):
    corpo = b""
    for k in range(22):
        if k == player:
            corpo += (struct.pack("<4f", 10.0, 11.0, 20.0, 21.0) + struct.pack("<4B", 1, 2, 3, 4) + struct.pack("<4B", 5, 6, 7, 8)
                      + struct.pack("<4B", 9, 10, 11, 12) + struct.pack("<6B", *ala) + struct.pack("<2B", 1, 0)
                      + struct.pack("<10B", 13, 14, 15, 16, 17, 18, 19, 20, 0, 0))
        else:
            corpo += bytes(46)
    return intest(10, player) + corpo


def sessione(sc=0, forecast=(), zone=((0.1, 1), (0.5, 3), (0.9, 1)), tipo=15, pista=10, lung=7004):
    c = bytearray(753 - 29)
    struct.pack_into("<BbbB", c, 0, 1, 31, 24, 12)             # meteo, pista, aria, giri
    struct.pack_into("<HBb", c, 4, lung, tipo, pista)
    c[8] = 0                                                   # formula
    struct.pack_into("<HH", c, 9, 3000, 4000)                  # tempo rimasto, durata
    c[13] = 80                                                 # limite box
    c[18] = len(zone)
    for k, (inizio, fl) in enumerate(zone):
        struct.pack_into("<fb", c, 19 + k * 5, inizio, fl)
    c[124] = sc
    c[126] = len(forecast)
    for k, f in enumerate(forecast):
        struct.pack_into("<3B4bB", c, 127 + k * 8, *f)
    c[640] = 0                                                 # previsione perfetta
    c[641] = 90                                                # difficolta'
    struct.pack_into("<ff", c, 716, 2300.0, 4700.0)            # inizio settori 2 e 3
    return intest(1) + bytes(c)


def evento(codice, dettagli=b""):
    return intest(3) + codice.encode() + dettagli.ljust(12, b"\0")


def storico(car=P, laps=(), best=1, bs=(1, 1, 1)):
    c = struct.pack("<7B", car, len(laps), 1, best, *bs)
    for t, s1, s2, s3, fl in laps:
        c += struct.pack("<IHBHBHBB", t, s1 % 60000, s1 // 60000, s2 % 60000, s2 // 60000, s3 % 60000, s3 // 60000, fl)
    c += bytes(14 * (100 - len(laps)))
    c += struct.pack("<3B", 255, 18, 17) + bytes(21)
    return intest(11, car) + c


class TestDimensioni(unittest.TestCase):
    def test_dimensioni_documento(self):
        self.assertEqual(len(pacchetto_giri()), 1285)
        self.assertEqual(len(telemetria()), 1352)
        self.assertEqual(len(stato_auto()), 1239)
        self.assertEqual(len(danni()), 1041)
        self.assertEqual(len(sessione()), 753)
        self.assertEqual(len(storico()), 1460)
        self.assertEqual(len(evento("PENA")), 45)
        self.assertEqual(len(lap_data()), 57)


class TestF1Completo(unittest.TestCase):
    def setUp(self):
        self.r = f1.LettoreF1()

    def dai(self, *pk):
        for b in pk:
            self.r.elabora(b)
        return self.r.d

    def test_giri_penalita_settori(self):
        d = self.dai(pacchetto_giri(extra=dict(ultimo=90000, corrente=12000, s1=(30500, 0), s2=(25200, 1), dav=(500, 0), lead=(2500, 1),
                                               sett=2, pen=5, avv=3, taglio=2, dt=1, sg=0, griglia=7, pit=0, corsia=1, t_corsia=7000,
                                               trap=312.5, giro=4)))
        self.assertEqual(d["settori_corrente_ms"], [30500, 85200, None])      # 25200 + 1 minuto
        self.assertEqual(d["settore"], 3)
        self.assertEqual(d["dietro_davanti_s"], 0.5)
        self.assertEqual(d["dietro_leader_s"], 62.5)
        self.assertEqual((d["avvisi_totali"], d["avvisi_taglio"], d["penalita_tempo_s"]), (3, 2, 5))
        self.assertEqual(d["penalita_da_scontare"], {"drive_through": 1, "stop_and_go": 0})
        self.assertEqual(d["penalita"], 6)
        self.assertEqual(d["griglia"], 7)
        self.assertTrue(d["corsia_box"]["attiva"])
        self.assertEqual(d["velocita_trappola_kmh"], 312.5)
        self.assertEqual(d["stato_pilota"], "in pista")
        self.assertEqual(d["stato_gara"], "in corsa")

    def test_settori_al_cambio_di_giro_e_storico_esatto(self):
        self.dai(pacchetto_giri(extra=dict(giro=2, corrente=60000, s1=(30000, 0), s2=(28000, 0), sett=2)))
        d = self.dai(pacchetto_giri(extra=dict(giro=3, ultimo=88123, corrente=500)))
        self.assertEqual(d["ultimi_settori_ms"], [30000, 28000, 30123])
        # lo storico del gioco, se il tempo e' lo stesso, da' i settori esatti
        d = self.dai(storico(laps=[(88123, 30001, 28002, 30120, 15), (0, 0, 0, 0, 0)], best=1))
        self.assertEqual(d["ultimi_settori_ms"], [30001, 28002, 30120])
        self.assertTrue(d["ultimo_giro_valido"])
        self.assertEqual(d["settori_miglior_giro_ms"], [30001, 28002, 30120])
        self.assertEqual(d["migliori_settori_ms"], [30001, 28002, 30120])
        self.assertEqual(d["stint_gomme"][0]["mescola_visiva"], 17)

    def test_storico_di_un_altro_giro_non_sostituisce(self):
        self.dai(pacchetto_giri(extra=dict(giro=2, s1=(30000, 0), s2=(28000, 0), sett=2)))
        self.dai(pacchetto_giri(extra=dict(giro=3, ultimo=88123, corrente=500)))
        d = self.dai(storico(laps=[(91000, 31000, 29000, 31000, 15), (0, 0, 0, 0, 0)]))   # il giro prima: in ritardo
        self.assertEqual(d["ultimi_settori_ms"], [30000, 28000, 30123])

    def test_storico_giro_non_valido(self):
        d = self.dai(storico(laps=[(90000, 30000, 30000, 30000, 0b1100), (0, 0, 0, 0, 0)]))
        self.assertFalse(d["ultimo_giro_valido"])
        self.assertEqual(d["ultimo_giro_settori_validi"], [False, True, True])

    def test_storico_altra_auto_solo_per_classifica(self):
        d = self.dai(storico(car=7, laps=[(95000, 31000, 32000, 32000, 15)], best=1))
        self.assertNotIn("ultimi_settori_ms", d)
        self.assertEqual(self.r.est.migliori[7], 95000)

    def test_telemetria_superfici_e_ruote_fuori(self):
        d = self.dai(telemetria(sup=(7, 7, 4, 4)))                   # RL RR FL FR: tutte fuori
        self.assertEqual(d["ruote_fuori_n"], 4)
        self.assertEqual(d["superfici_ruote"], ["ghiaia", "ghiaia", "erba", "erba"])
        d = self.dai(telemetria(sup=(0, 1, 0, 0)))                   # il cordolo e' legale
        self.assertEqual(d["ruote_fuori_n"], 0)
        self.assertEqual(d["temp_gomme_sup"], [85.0, 86.0, 95.0, 96.0])
        self.assertEqual(d["temp_gomme"], [90.0, 91.0, 100.0, 101.0])
        self.assertAlmostEqual(d["pressioni_kpa"][0], 23.0 * 6.894757, delta=0.2)
        self.assertEqual(d["temp_motore_c"], 112)
        self.assertEqual(d["frizione"], 0.3)
        self.assertTrue(d["drs_attivo"])
        self.assertEqual(d["marcia_suggerita"], 6)

    def test_stato_auto_ers_carburante(self):
        d = self.dai(stato_auto())
        self.assertEqual(d["carburante_kg"], 42.5)
        self.assertEqual(d["serbatoio_kg"], 110.0)
        self.assertEqual(d["tc"], 2)
        self.assertEqual(d["ripartizione_freno"], 56)
        self.assertEqual(d["ibrido"]["batteria_pct"], 50)
        self.assertEqual(d["ibrido"]["modalita"], "giro veloce")
        self.assertEqual(d["ibrido"]["recuperata_mguk_mj"], 1.0)
        self.assertEqual(d["ibrido"]["schierata_mj"], 1.5)
        self.assertEqual(d["ibrido"]["potenza_ice_kw"], 300.0)
        self.assertTrue(d["drs_permesso"])
        self.assertEqual(d["drs_distanza_m"], 120)
        self.assertEqual(d["mescola_reale"], "C3")
        self.assertTrue(d["bandiere"]["blu"])
        self.assertEqual(d["giri_motore_max"], 15000)
        # le cose di prima restano
        self.assertEqual(d["carburante"], 42.5)
        self.assertEqual(d["ers_pct"], 50)

    def test_danni(self):
        d = self.dai(danni(ala=(10, 0, 5, 0, 0, 0)))
        self.assertEqual(d["danni_gomme_pct"], [3, 4, 1, 2])           # ordine ACC: ant sx, ant dx, post sx, post dx
        self.assertEqual(d["danni_freni_pct"], [7, 8, 5, 6])
        self.assertEqual(d["bolle_gomme_pct"], [11, 12, 9, 10])
        self.assertTrue(d["drs_guasto"])
        self.assertFalse(d["ers_guasto"])
        self.assertEqual(d["danni_cambio_pct"], 13)
        self.assertEqual(d["danni_motore_pct"], 14)
        self.assertEqual(d["usura_motore_pct"]["ice"], 18)
        self.assertEqual(d["danno_totale"], 15)
        self.assertEqual(d["danni_f1"]["ala davanti sinistra"], 10)    # come prima
        self.assertEqual(d["usura_gomme"], [20.0, 21.0, 10.0, 11.0])    # come prima

    def test_sessione_meteo_bandiere(self):
        prev = [(15, 0, 3, 28, 2, 22, 2, 70), (15, 10, 1, 29, 0, 23, 1, 10), (5, 0, 0, 30, 0, 24, 0, 0)]   # una e' di un'altra sessione
        d = self.dai(sessione(sc=1, forecast=prev))
        self.assertEqual(d["safety_car"], "safety car")
        self.assertEqual([p["tra_min"] for p in d["previsioni_meteo"]], [0, 10])
        self.assertEqual(d["previsioni_meteo"][0]["pioggia_pct"], 70)
        self.assertEqual(d["pioggia"], 0.7)
        self.assertEqual(d["meteo_dettaglio"]["temp_pista_c"], 31)
        self.assertEqual(d["bandiere"]["gialle_settore"], [False, True, False])     # zona a 0.5 * 7004 = 3502 m: dopo l'inizio del settore 3 a 4700? no, settore 2
        self.assertFalse(d["bandiere"]["rossa"])
        self.assertEqual(d["sessione_info"]["limite_box_kmh"], 80)
        self.assertEqual(d["sessione_info"]["giri_totali"], 12)
        self.assertEqual(d["finestra_sosta"], {"giro_ideale": None, "ultimo_giro": None, "rientro_posizione": None})
        # stato(): il meteo resta una frase, come per il resto del programma
        self.dai(telemetria(), pacchetto_giri(extra=dict(giro=2)), stato_auto())
        self.assertIsInstance(self.r.stato()["meteo"], str)

    def test_zona_gialla_nel_settore_giusto(self):
        d = self.dai(sessione(zone=((0.8, 3),)))                      # 0.8 * 7004 = 5603 m: settore 3
        self.assertEqual(d["bandiere"]["gialle_settore"], [False, False, True])
        d = self.dai(sessione(zone=((0.05, 3), (0.2, 4))))
        self.assertEqual(d["bandiere"]["gialle_settore"], [True, False, False])
        self.assertTrue(d["bandiere"]["rossa"])

    def test_eventi_penalita_e_collisioni(self):
        d = self.dai(evento("PENA", struct.pack("<7B", 5, 7, P, 255, 0, 3, 0)))      # avviso, taglio, tuo
        self.assertEqual(d["limiti_pista_eventi"], 1)
        self.assertEqual(d["penalita_eventi_n"], 1)
        self.assertTrue(d["ultima_penalita"]["limiti_pista"])
        d = self.dai(evento("PENA", struct.pack("<7B", 5, 7, 9, 255, 0, 3, 0)))      # di un altro: non conta
        self.assertEqual(d["limiti_pista_eventi"], 1)
        d = self.dai(evento("PENA", struct.pack("<7B", 4, 4, P, 8, 5, 3, 0)))        # tempo, collisione leggera: non e' limite pista
        self.assertEqual(d["limiti_pista_eventi"], 1)
        self.assertEqual(d["penalita_eventi_n"], 2)
        d = self.dai(evento("COLL", struct.pack("<2B", 2, P)))
        self.assertEqual(d["collisioni_n"], 1)
        d = self.dai(evento("COLL", struct.pack("<2B", 2, 5)))
        self.assertEqual(d["collisioni_n"], 1)
        d = self.dai(evento("SCAR", struct.pack("<2B", 1, 0)))
        self.assertEqual(d["ultimo_safety_car"], {"tipo": "safety car", "evento": "in arrivo"})
        d = self.dai(evento("DRSD", struct.pack("<B", 0)))
        self.assertFalse(d["drs_gara"]["abilitato"])
        d = self.dai(evento("CHQF"))
        self.assertTrue(d["bandiera_scacchi"])
        self.dai(evento("FLBK", struct.pack("<If", 1, 2.0)))
        self.assertEqual(self.r.d["flashback_n"], 1)

    def test_partecipanti_e_classifica(self):
        part = bytearray(29 + 1 + 22 * 57)
        part[:29] = intest(4)
        part[29] = 22
        for k in range(22):
            q = 30 + k * 57
            part[q + 3] = [1, 0, 2, 8][k % 4]
            part[q + 5] = 10 + k
        d = self.dai(bytes(part))
        self.assertEqual(self.r.squadra, "mclaren")                # k=3 -> 8
        self.assertEqual(d["auto_in_pista"], 22)
        self.assertEqual(d["numero_gara"], 13)
        d = self.dai(pacchetto_giri(extra=dict(giro=3, ultimo=88000, pit=1, pen=5), altri={0: dict(lead=(0, 0), ultimo=87000), 5: dict(lead=(12000, 0), dav=(2000, 0))}))
        c = d["classifica"]
        self.assertEqual(len(c), 22)
        self.assertEqual(c[0]["posizione"], 1)
        self.assertEqual(c[0]["squadra"], "ferrari")
        self.assertEqual(c[3]["giocatore"], True)
        self.assertTrue(c[3]["ai_box"])
        self.assertEqual(c[5]["dietro_leader_s"], 12.0)
        self.assertNotIn("pilota", c[0])                          # nessun nome di pilota
        self.assertEqual(self.r.stato()["classifica"][3]["penalita"], 5)

    def test_setup_prossima_ala(self):
        c = bytearray(1133 - 29)
        struct.pack_into("<f", c, 22 * 50, 7.0)
        d = self.dai(intest(5) + bytes(c))
        self.assertEqual(d["prossima_ala_anteriore"], 7.0)

    def test_gomme_set(self):
        c = bytearray(231 - 29)
        c[0] = P
        for j in range(20):
            struct.pack_into("<7BhB", c, 1 + j * 10, 18, 18, 10 + j, 1 if j < 5 else 0, 0, 20 - j, 25, -150 + j, 1 if j == 2 else 0)
        c[201] = 2
        d = self.dai(intest(12) + bytes(c))
        self.assertEqual(len(d["set_gomme"]), 5)
        self.assertEqual(d["set_montato"], 2)
        self.assertTrue(d["set_gomme"][2]["montato"])
        self.assertEqual(d["set_gomme"][2]["usura_pct"], 12)
        self.assertEqual(d["set_gomme"][0]["delta_ms"], -150)
        self.assertEqual(d["set_gomme"][0]["mescola"], "dura")
        c[0] = 9                                                     # un'altra auto: ignorata
        d = self.dai(intest(12) + bytes(c[:0]) + bytes(c))
        self.assertEqual(len(d["set_gomme"]), 5)

    def test_moto_ed_extra(self):
        c = bytearray(1349 - 29)
        o = P * 60
        struct.pack_into("<3f", c, o + 12, 10.0, 0.5, 60.0)
        struct.pack_into("<6f", c, o + 36, 1.5, -2.5, 0.9, 0.1, 0.02, -0.03)
        d = self.dai(intest(0) + bytes(c))
        self.assertEqual((d["g_laterale"], d["g_longitudinale"], d["g_verticale"]), (1.5, -2.5, 0.9))
        self.assertEqual(d["assetto"]["imbardata_rad"], 0.1)
        self.assertEqual(d["vel_mondo_ms"], [10.0, 0.5, 60.0])
        self.assertEqual(d["coordinate"][0], 0.0)                       # come prima

    def test_moto_ex(self):
        c = bytearray(273 - 29)
        struct.pack_into("<4f", c, 0, 0.01, 0.02, 0.03, 0.04)          # sospensioni RL RR FL FR
        struct.pack_into("<4f", c, 48, 33.0, 33.0, 30.0, 30.0)         # velocita' ruote (come prima)
        struct.pack_into("<3f", c, 132, 1.0, 2.0, 3.0)                  # velocita' locale
        struct.pack_into("<f", c, 168, 0.25)                            # angolo ruote anteriori
        struct.pack_into("<4f", c, 172, 4000.0, 4100.0, 3000.0, 3100.0)  # forza verticale
        struct.pack_into("<2f", c, 188, 0.03, 0.05)                     # altezze aero
        d = self.dai(intest(13) + bytes(c))
        self.assertEqual(d["sospensioni_m"], [0.03, 0.04, 0.01, 0.02])
        self.assertEqual(d["carico_ruote_n"], [3000.0, 3100.0, 4000.0, 4100.0])
        self.assertEqual(d["velocita_locale_ms"], [1.0, 2.0, 3.0])
        self.assertEqual(d["angolo_sterzo_ruote_rad"], 0.25)
        self.assertEqual(d["altezza_aero_m"], [0.03, 0.05])
        self.assertEqual(len(d["vel_ruote"]), 4)

    def test_finale_time_trial_posizioni(self):
        c = bytearray(1042 - 29)
        c[0] = 2
        struct.pack_into("<7B", c, 1, 1, 12, 3, 25, 1, 3, 2)
        struct.pack_into("<Id", c, 1 + 7, 88000, 4321.5)
        struct.pack_into("<3B", c, 1 + 19, 5, 1, 2)
        c[1 + 22:1 + 24] = bytes([17, 18])
        struct.pack_into("<7B", c, 1 + 46, 2, 12, 5, 18, 2, 3, 2)
        d = self.dai(intest(8, 1) + bytes(c))
        self.assertEqual(d["classifica_finale"][0]["posizione"], 1)
        self.assertEqual(d["classifica_finale"][0]["tempo_gara_s"], 4321.5)
        self.assertEqual(d["classifica_finale"][0]["gomme_usate"], [17, 18])
        self.assertEqual(d["classifica_finale"][0]["penalita_s"], 5)
        self.assertEqual(d["classifica_finale"][1]["punti"], 18)
        self.assertTrue(d["classifica_finale"][1]["giocatore"])        # player = 1
        self.assertEqual(d["risultato_finale"]["posizione"], 2)
        # time trial
        tt = bytearray(101 - 29)
        struct.pack_into("<2B4I6B", tt, 0, P, 2, 80000, 25000, 30000, 25000, 1, 3, 1, 0, 0, 1)
        struct.pack_into("<2B4I6B", tt, 24, P, 2, 79000, 24500, 29500, 25000, 1, 3, 1, 0, 1, 1)
        d = self.dai(intest(14) + bytes(tt))
        self.assertEqual(d["time_trial"]["sessione"]["tempo_ms"], 80000)
        self.assertEqual(d["time_trial"]["personale"]["settori_ms"], [24500, 29500, 25000])
        self.assertTrue(d["time_trial"]["personale"]["setup_proprio"])
        self.assertIsNone(d["time_trial"]["rivale"]["tempo_ms"])
        # posizioni per giro
        lp = bytearray(1131 - 29)
        lp[0], lp[1] = 3, 0
        for k, p in enumerate((5, 4, 3)):
            lp[2 + k * 22 + P] = p
        d = self.dai(intest(15) + bytes(lp))
        self.assertEqual(d["posizioni_giri"], [5, 4, 3])

    def test_pacchetti_corti_o_strani_non_rompono(self):
        for pid in range(16):
            for n in (29, 40, 100, 600):
                self.r.elabora(intest(pid) + bytes(max(0, n - 29)))
        self.assertIsNone(getattr(self.r, "diag_estesi", None))

    def test_valori_impossibili_vuoti(self):
        c = bytearray(1349 - 29)
        struct.pack_into("<6f", c, P * 60 + 36, float("nan"), 1e9, 0.0, 0.0, 0.0, 0.0)
        d = self.dai(intest(0) + bytes(c))
        self.assertIsNone(d["g_laterale"])
        self.assertIsNone(d["g_longitudinale"])

    def test_ruote_nel_formato_comune(self):
        self.dai(telemetria(sup=(0, 0, 7, 0)), danni())
        w = self.r.d["ruote"]
        self.assertEqual(len(w), 4)
        self.assertEqual(w[0]["temp_sup_c"], 85.0)
        self.assertEqual(w[0]["superficie_nome"], "erba")
        self.assertTrue(w[0]["fuori_pista"])
        self.assertEqual(w[3]["danno_pct"], 2)

    def test_stato_senza_nomi_e_json(self):
        self.dai(telemetria(), pacchetto_giri(extra=dict(giro=2)), stato_auto(), danni(), sessione())
        s = self.r.stato()
        json.dumps(s)
        self.assertEqual(s["gioco"], "F1 25")
        self.assertFalse(any(k.startswith("_") for k in s))


class TestDecodificaFuoriDalRicevitore(unittest.TestCase):
    def test_coda_e_lavoratore(self):
        r = f1.LettoreF1(porta=0)
        r._ferma = False
        import threading
        threading.Thread(target=r._lavora, daemon=True).start()
        for k in range(300):
            r._coda.put(telemetria())
        t0 = time.time()
        while r._coda.qsize() and time.time() - t0 < 5:
            time.sleep(0.01)
        self.assertEqual(r.diag_pacchetti[6][0], 300)             # nessun pacchetto perso
        r.ferma()


class TestGiriSalvatiF1(unittest.TestCase):
    """Giri salvati con settori, motivo dello sporco e giro veloce, senza cambiare come si salvano e contano."""

    def _stato(self, giro, **kw):
        d = {"collegato": True, "gioco": "F1 25", "auto": "f1_mclaren", "pista": "spa", "sessione": 0, "stato_codice": 2,
             "giri_completati": giro, "pos_norm": 0.1, "velocita": 200.0, "freno": 0.0, "acceleratore": 1.0, "ultimo_giro_ms": 90000,
             "giro_valido": True, "in_box": False, "avvisi_taglio": 0, "limiti_pista_eventi": 0, "collisioni_n": 0, "ruote_fuori_n": 0,
             "danno_totale": 0, "penalita_tempo_s": 0, "ultimi_settori_ms": [30000, 30000, 30000], "lunghezza_m": 7004}
        d.update(kw)
        return d

    def _giro(self, a, n, **fine):
        a.alimenta(self._stato(n))
        for k in range(300):
            a.alimenta(self._stato(n, pos_norm=k / 300.0))
        a.alimenta(self._stato(n, pos_norm=0.9, **{k: v for k, v in fine.items() if k in ("avvisi_taglio", "limiti_pista_eventi", "collisioni_n", "ruote_fuori_n", "penalita_tempo_s", "giro_valido")}))
        a.alimenta(self._stato(n + 1, **{k: v for k, v in fine.items() if k not in ("avvisi_taglio", "limiti_pista_eventi", "collisioni_n", "ruote_fuori_n", "penalita_tempo_s", "giro_valido")}))

    def setUp(self):
        import tempfile
        self.t = tempfile.TemporaryDirectory()
        self.a = analisi.Analisi(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def _inizia(self):
        self.a.alimenta(self._stato(1))
        self.a.alimenta(self._stato(2))       # il giro in cui ci si collega non e' intero

    def test_giro_pulito_con_settori_e_veloce(self):
        self._inizia()
        self._giro(self.a, 2)
        g = self.a.giri[-1]
        self.assertEqual(g["settori"], [30000, 30000, 30000])
        self.assertFalse(g["sporco"])
        self.assertTrue(g["veloce_sessione"])

    def test_taglio_curva_sporca(self):
        self._inizia()
        self.a.alimenta(self._stato(2))
        for k in range(300):
            self.a.alimenta(self._stato(2, pos_norm=k / 300.0, avvisi_taglio=1 if k > 150 else 0))
        self.a.alimenta(self._stato(3))
        g = self.a.giri[-1]
        self.assertTrue(g["sporco"])
        self.assertEqual(g["sporco_motivo"], "limiti_pista")
        self.assertIn("limiti", g["sporco_dove"])
        self.assertFalse(g["veloce_sessione"])

    def test_evento_pena_limiti_e_collisione(self):
        self._inizia()
        for k in range(300):
            self.a.alimenta(self._stato(2, pos_norm=k / 300.0, limiti_pista_eventi=1 if k > 100 else 0, collisioni_n=1 if k > 200 else 0))
        self.a.alimenta(self._stato(3))
        g = self.a.giri[-1]
        self.assertEqual(g["sporco_motivi"], ["incidente", "limiti_pista"])

    def test_penalita_di_tempo_da_sola_non_e_limiti_pista(self):
        self._inizia()
        for k in range(300):
            self.a.alimenta(self._stato(2, pos_norm=k / 300.0, penalita_tempo_s=5 if k > 100 else 0))
        self.a.alimenta(self._stato(3))
        self.assertFalse(self.a.giri[-1]["sporco"])

    def test_giro_non_valido_annullato(self):
        self._inizia()
        for k in range(300):
            self.a.alimenta(self._stato(2, pos_norm=k / 300.0, giro_valido=k < 100))
        self.a.alimenta(self._stato(3))
        self.assertEqual(self.a.giri[-1]["sporco_motivo"], "annullato")


if __name__ == "__main__":
    unittest.main()
