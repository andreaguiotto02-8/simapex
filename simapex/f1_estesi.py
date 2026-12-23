# -*- coding: utf-8 -*-
"""b03: tutti i dati di F1 25 dal flusso UDP (formato 2025, documentazione ufficiale EA «F1 25 UDP Specification»).

Ogni pacchetto si decodifica con poche `struct.unpack_from` sull'auto del giocatore (nessun ciclo pesante: la classifica
di tutte le 22 auto si ricalcola al massimo una volta al secondo). Dimensioni dei pacchetti controllate sul documento:
Motion 1349, Session 753, LapData 1285, Event 45, Participants 1284, CarSetups 1133, CarTelemetry 1352, CarStatus 1239,
FinalClassification 1042, CarDamage 1041, SessionHistory 1460, TyreSets 231, MotionEx 273, TimeTrial 101, LapPositions 1131.

Regole (come b01 e b02): valore impossibile o campo non letto = None, mai un numero inventato; i nomi dei campi sono quelli
del formato comune (CAMPI-COMUNI.md). I pacchetti di altre auto servono solo per la classifica. Nessun nome di pilota:
le auto si riconoscono da squadra e numero di gara."""
import struct
import time

from .lmu_estesi import num

H = 29                      # intestazione
N_AUTO = 22

(P_MOTO, P_SESSIONE, P_GIRI, P_EVENTO, P_PARTECIPANTI, P_SETUP, P_TELEMETRIA, P_STATO, P_FINALE, P_LOBBY, P_DANNI, P_STORICO,
 P_GOMME, P_MOTO_EX, P_TT, P_POS_GIRI) = range(16)

# dimensioni attese dei pacchetti «semplici» (quelli con dimensione fissa nel documento)
LUNG = {P_MOTO: 1349, P_SESSIONE: 753, P_GIRI: 1285, P_EVENTO: 45, P_PARTECIPANTI: 1284, P_SETUP: 1133, P_TELEMETRIA: 1352,
        P_STATO: 1239, P_FINALE: 1042, P_DANNI: 1041, P_STORICO: 1460, P_GOMME: 231, P_MOTO_EX: 273, P_TT: 101, P_POS_GIRI: 1131}

SUPERFICI = {0: "asfalto", 1: "cordolo", 2: "cemento", 3: "roccia", 4: "ghiaia", 5: "fango", 6: "sabbia", 7: "erba", 8: "acqua",
             9: "ciottoli", 10: "metallo", 11: "rigata"}
FUORI = (3, 4, 5, 6, 7)     # roccia, ghiaia, fango, sabbia, erba: il cordolo (1) e' legale
METEO = {0: "sereno", 1: "poco nuvoloso", 2: "coperto", 3: "pioggia leggera", 4: "pioggia forte", 5: "temporale"}
ERS_MODI = {0: "nessuno", 1: "medio", 2: "giro veloce", 3: "sorpasso"}
FORMULE = {0: "F1", 1: "F1 classica", 2: "F2", 3: "F1 generica", 4: "beta", 6: "esports", 8: "F1 World", 9: "F1 eliminazione"}
STATO_GARA = {0: "non valido", 1: "inattivo", 2: "in corsa", 3: "arrivato", 4: "ritirato", 5: "squalificato", 6: "non classificato", 7: "ritirato"}
STATO_PILOTA = {0: "in garage", 1: "giro veloce", 2: "giro di rientro", 3: "giro di uscita", 4: "in pista"}
SC_EVENTI = {0: "in arrivo", 1: "rientra", 2: "rientrata", 3: "si riparte"}
SC_TIPI = {0: "nessuna", 1: "safety car", 2: "safety car virtuale", 3: "giro di formazione"}
# infrazioni dell'appendice del documento che sono «limiti pista»: taglio curva, uscita larga, giro annullato per taglio o muro
INFRAZIONI_LIMITI = (7, 8, 9, 25, 26, 27, 28, 29, 30)
INFRAZIONI = {0: "blocco lento", 1: "senso contrario", 2: "retromarcia in partenza", 3: "collisione forte", 4: "collisione leggera",
              5: "posizione non resa", 6: "posizione non resa (piu' auto)", 7: "taglio curva con vantaggio", 8: "taglio curva sorpasso",
              9: "taglio curva sorpassi", 10: "uscita corsia box", 11: "bandiere blu ignorate", 12: "bandiere gialle ignorate",
              17: "velocita' in corsia box", 18: "sosta troppo lunga", 25: "giro annullato per taglio", 26: "giro annullato, uscita larga",
              27: "uscita larga con vantaggio piccolo", 28: "uscita larga con vantaggio", 29: "uscita larga con vantaggio grande",
              30: "giro annullato, muro", 31: "giro annullato, flashback", 32: "giro annullato, rimessa in pista", 34: "falsa partenza"}
PENALITA = {0: "drive through", 1: "stop and go", 2: "penalita' in griglia", 3: "promemoria", 4: "tempo", 5: "avviso", 6: "squalifica",
            7: "tolto dal giro di formazione", 10: "giro annullato", 11: "giro e prossimo annullati", 14: "giro e precedente annullati",
            16: "ritirato", 17: "bandiera nera"}


def _ms(ms, minuti):
    """Il documento da' i tempi parziali come millisecondi + minuti interi."""
    t = ms + minuti * 60000
    return t if t > 0 else None


def ruote(v):
    """F1 numera le ruote RL, RR, FL, FR; il formato comune FL, FR, RL, RR (come ACC)."""
    return [v[2], v[3], v[0], v[1]]


class Estesi:
    """Decodificatori dei pacchetti di F1 25 oltre a quelli di base di `f1.py`. Tiene solo lo stato che serve (settori, contatori, classifica)."""

    def __init__(self, squadre=None):
        self.squadre = squadre or {}
        self.giro = None                    # numero del giro in corso (da LapData)
        self._s1 = self._s2 = None          # settori del giro in corso, raccolti prima del cambio di giro
        self.n_avvisi = self.n_taglio = 0
        self.n_pena, self.n_limiti, self.n_coll, self.n_flash = 0, 0, 0, 0
        self.part = {}                      # {indice auto: (squadra, numero gara, ai?)}
        self.migliori = {}                  # {indice auto: miglior giro ms} dalla storia giri
        self.ultimo_class = 0.0
        self.pos_giri = {}                  # {numero giro: posizione} del giocatore
        self.lunghezza = 0
        self.s2_inizio = self.s3_inizio = None
        self.zone = []                      # [(inizio 0..1, bandiera)]
        self.ultimi_ms = None

    # ---- ingresso unico ----
    def pacchetto(self, pid, b, i, d):
        """Decodifica il pacchetto `pid` nel dizionario `d`. Un pacchetto di lunghezza inattesa si salta in silenzio (lo annota f1.py)."""
        att = LUNG.get(pid)
        if att is None or len(b) < att:
            return
        f = self._DEC.get(pid)
        if f:
            f(self, b, i, d)

    # ---- Motion (0) ----
    def _moto(self, b, i, d):
        o = H + i * 60
        vx, vy, vz = struct.unpack_from("<3f", b, o + 12)
        gl, gg, gv, yaw, pitch, roll = struct.unpack_from("<6f", b, o + 36)
        d["g_laterale"], d["g_longitudinale"], d["g_verticale"] = num(gl, 2, -20, 20), num(gg, 2, -20, 20), num(gv, 2, -20, 20)
        d["assetto"] = {"imbardata_rad": num(yaw, 3, -7, 7), "beccheggio_rad": num(pitch, 3, -7, 7), "rollio_rad": num(roll, 3, -7, 7)}
        d["vel_mondo_ms"] = [num(vx, 2, -150, 150), num(vy, 2, -150, 150), num(vz, 2, -150, 150)]

    # ---- Session (1) ----
    def _sessione(self, b, i, d):
        zone_n, = struct.unpack_from("<B", b, 47)
        zone_n = min(zone_n, 21)
        self.zone = [struct.unpack_from("<fb", b, 48 + k * 5) for k in range(zone_n)]
        self.s2_inizio, self.s3_inizio = struct.unpack_from("<2f", b, 745)
        self.lunghezza = struct.unpack_from("<H", b, 33)[0]
        sc, = struct.unpack_from("<B", b, 153)
        d["safety_car"] = SC_TIPI.get(sc, "") if sc else ""
        n, = struct.unpack_from("<B", b, 155)
        prev = []
        tipo = b[35]
        for k in range(min(n, 64)):
            st, off, w, tp, _tpc, ta, _tac, pioggia = struct.unpack_from("<3B4bB", b, 156 + k * 8)
            if st != tipo or len(prev) >= 8:
                continue
            prev.append({"tra_min": off, "meteo": METEO.get(w, ""), "pioggia_pct": min(100, pioggia), "temp_pista_c": tp, "temp_aria_c": ta})
        d["previsioni_meteo"] = prev
        if prev and prev[0]["tra_min"] == 0:
            d["pioggia"] = round(prev[0]["pioggia_pct"] / 100.0, 2)
        meteo, tp, ta = b[29], struct.unpack_from("<b", b, 30)[0], struct.unpack_from("<b", b, 31)[0]
        d["meteo_dettaglio"] = {"testo": METEO.get(meteo, ""), "temp_pista_c": tp, "temp_aria_c": ta,
                                "pioggia": d.get("pioggia"), "previsione_precisa": (b[668] == 0) if len(b) > 668 else None}
        d["sessione_info"] = {"giri_totali": b[32] or None, "fine_sessione_s": struct.unpack_from("<H", b, 38)[0],
                              "durata_s": struct.unpack_from("<H", b, 40)[0], "limite_box_kmh": b[42] or None,
                              "formula": FORMULE.get(b[37], ""), "difficolta_ai": b[669] if b[669] <= 110 else None,
                              "danni": b[716], "taglio_curve_severo": bool(b[722]), "safety_car_impostata": b[725],
                              "bandiere_rosse_impostate": b[729], "gioco_online": bool(b[154]),
                              "safety_car_chiamate": b[705], "virtuali_chiamate": b[706], "bandiere_rosse": b[707],
                              "settore2_inizio_m": num(self.s2_inizio, 0, 0, 20000), "settore3_inizio_m": num(self.s3_inizio, 0, 0, 20000),
                              "gomme_temp_con_carcassa": bool(b[714]), "ora_del_giorno_min": struct.unpack_from("<I", b, 696)[0]}
        d["finestra_sosta"] = {"giro_ideale": b[682] or None, "ultimo_giro": b[683] or None, "rientro_posizione": b[684] or None}
        self._bandiere(d)

    def _bandiere(self, d):
        """Gialle per settore dalle zone dei commissari; blu e gialla del giocatore dallo stato auto; rossa se una zona e' rossa."""
        sett = [False, False, False]
        rossa = False
        L = float(self.lunghezza or 0)
        for inizio, fl in self.zone:
            if fl == 4:
                rossa = True
            if fl == 3 and L > 0:
                m = inizio * L
                k = 0 if (self.s2_inizio is None or m < self.s2_inizio) else (1 if (self.s3_inizio is None or m < self.s3_inizio) else 2)
                sett[k] = True
        b = d.setdefault("bandiere", {})
        b["gialle_settore"] = sett
        b["rossa"] = rossa
        b["safety_car"] = d.get("safety_car") or "nessuna"

    # ---- Lap Data (2) ----
    def _giri(self, b, i, d):
        o = H + i * 57
        s1 = _ms(*struct.unpack_from("<HB", b, o + 8))
        s2 = _ms(*struct.unpack_from("<HB", b, o + 11))
        dav = _ms(*struct.unpack_from("<HB", b, o + 14))
        lead = _ms(*struct.unpack_from("<HB", b, o + 17))
        sc_delta, = struct.unpack_from("<f", b, o + 28)
        gara, pit, soste, sett, inval, pen, avv, taglio, dt, sg, griglia, stato, risultato = struct.unpack_from("<13B", b, o + 33)
        # (indice 33 = numero giro)
        giro = gara
        in_corsia, t_corsia, t_sosta, scontare = struct.unpack_from("<BHHB", b, o + 46)
        trappola, = struct.unpack_from("<f", b, o + 52)
        ultimo, = struct.unpack_from("<I", b, o)
        # settori del giro in corso, tenuti per il cambio di giro
        if self.giro is not None and giro == self.giro + 1:
            if self._s1 and self._s2 and ultimo > self._s1 + self._s2:
                self.ultimi_ms = [self._s1, self._s2, ultimo - self._s1 - self._s2]
                d["ultimi_settori_ms"] = list(self.ultimi_ms)
                d["_ultimi_per_giro"] = ultimo
            else:
                d.pop("ultimi_settori_ms", None)
                self.ultimi_ms = None
            self._s1 = self._s2 = None
        elif self.giro is not None and giro < self.giro:
            self._s1 = self._s2 = None          # sessione nuova
        self.giro = giro
        if s1:
            self._s1 = s1
        if s2:
            self._s2 = s2
        d["settore"] = min(3, sett + 1)
        d["settori_corrente_ms"] = [self._s1 if sett >= 1 else None, self._s2 if sett >= 2 else None, None]
        d["dietro_davanti_s"] = round(dav / 1000.0, 3) if dav else None
        d["dietro_leader_s"] = round(lead / 1000.0, 3) if lead else None
        d["safety_car_delta_s"] = num(sc_delta, 2, -600, 600)
        self.n_avvisi, self.n_taglio = avv, taglio
        d["avvisi_totali"] = avv
        d["avvisi_taglio"] = taglio
        d["penalita_tempo_s"] = pen
        d["penalita_da_scontare"] = {"drive_through": dt, "stop_and_go": sg}
        d["penalita"] = pen + dt + sg
        d["griglia"] = griglia
        d["stato_pilota"] = STATO_PILOTA.get(stato, "")
        d["stato_gara"] = STATO_GARA.get(risultato, "")
        d["soste"] = soste
        d["corsia_box"] = {"attiva": bool(in_corsia), "tempo_in_corsia_ms": t_corsia if in_corsia else None,
                           "tempo_sosta_ms": t_sosta or None, "deve_scontare": bool(scontare)}
        d["velocita_trappola_kmh"] = num(trappola, 1, 0, 500) or None
        d["limiti_pista_eventi"], d["collisioni_n"] = self.n_limiti, self.n_coll
        d["penalita_eventi_n"], d["flashback_n"] = self.n_pena, self.n_flash
        ora = time.time()
        if ora - self.ultimo_class >= 1.0:
            self.ultimo_class = ora
            self._classifica(b, i, d)
        # n_pit_status: 1 in corsia, 2 nell'area box; il campo in_box di f1.py resta com'e'

    def _classifica(self, b, i, d):
        righe = []
        for k in range(N_AUTO):
            q = H + k * 57
            pos = b[q + 32]
            if pos <= 0:
                continue
            ultimo, = struct.unpack_from("<I", b, q)
            dav = _ms(*struct.unpack_from("<HB", b, q + 14))
            lead = _ms(*struct.unpack_from("<HB", b, q + 17))
            gara, pit, soste = b[q + 33], b[q + 34], b[q + 35]
            pen, avv = b[q + 38], b[q + 39]
            ris = b[q + 45]
            sq, num_g = self.part.get(k, (None, None))
            righe.append({"posizione": pos, "id": k, "squadra": sq, "numero_gara": num_g, "giri": max(0, gara - 1),
                          "ultimo_ms": ultimo or None, "migliore_ms": self.migliori.get(k),
                          "dietro_leader_s": round(lead / 1000.0, 3) if lead else None,
                          "dietro_davanti_s": round(dav / 1000.0, 3) if dav else None,
                          "ai_box": pit > 0, "soste": soste, "penalita": pen, "avvisi": avv,
                          "stato": STATO_GARA.get(ris, ""), "giocatore": k == i})
        righe.sort(key=lambda r: r["posizione"])
        d["classifica"] = righe

    # ---- Event (3) ----
    def _evento(self, b, i, d):
        codice = bytes(b[H:H + 4]).decode("ascii", "replace")
        o = H + 4
        ev = {"codice": codice, "t": round(time.time(), 1)}
        if codice == "PENA":
            tp, inf, veic, altro, tempo, giro, posti = struct.unpack_from("<7B", b, o)
            ev.update({"penalita": PENALITA.get(tp, "tipo %d" % tp), "infrazione": INFRAZIONI.get(inf, "infrazione %d" % inf),
                       "tempo_s": tempo, "giro": giro, "tua": veic == i})
            if veic == i:
                self.n_pena += 1
                if inf in INFRAZIONI_LIMITI:
                    self.n_limiti += 1
                d["ultima_penalita"] = {"penalita": ev["penalita"], "infrazione": ev["infrazione"], "tempo_s": tempo, "giro": giro,
                                        "limiti_pista": inf in INFRAZIONI_LIMITI}
        elif codice == "COLL":
            v1, v2 = b[o], b[o + 1]
            if i in (v1, v2):
                self.n_coll += 1
            ev["tua"] = i in (v1, v2)
        elif codice == "SCAR":
            ev["tipo"], ev["evento"] = SC_TIPI.get(b[o], ""), SC_EVENTI.get(b[o + 1], "")
            d["ultimo_safety_car"] = {"tipo": ev["tipo"], "evento": ev["evento"]}
        elif codice == "FTLP":
            ev["auto"], ev["tempo_s"] = b[o], num(struct.unpack_from("<f", b, o + 1)[0], 3, 0, 3600)
        elif codice == "RTMT":
            ev["auto"], ev["motivo"] = b[o], b[o + 1]
        elif codice in ("DRSE", "DRSD"):
            d["drs_gara"] = {"abilitato": codice == "DRSE", "motivo": b[o] if codice == "DRSD" else None}
        elif codice == "SPTP":
            ev["auto"], ev["kmh"] = b[o], num(struct.unpack_from("<f", b, o + 1)[0], 1, 0, 500)
        elif codice == "STLG":
            d["semafori"] = b[o]
        elif codice == "LGOT":
            d["semafori"] = 0
        elif codice == "FLBK":
            self.n_flash += 1
        elif codice == "CHQF":
            d["bandiera_scacchi"] = True
        elif codice == "SSTA":
            d["bandiera_scacchi"] = False
        elif codice == "RDFL":
            d.setdefault("bandiere", {})["rossa"] = True
        elif codice == "OVTK":
            ev["chi"], ev["chi_subisce"] = b[o], b[o + 1]
        elif codice == "RCWN":
            ev["auto"] = b[o]
        d["ultimo_evento"] = ev
        d["limiti_pista_eventi"], d["collisioni_n"] = self.n_limiti, self.n_coll
        d["penalita_eventi_n"], d["flashback_n"] = self.n_pena, self.n_flash

    # ---- Participants (4) ----
    def _partecipanti(self, b, i, d):
        n = b[H]
        d["auto_in_pista"] = n
        for k in range(min(n, N_AUTO)):
            q = H + 1 + k * 57
            team, numero = b[q + 3], b[q + 5]
            self.part[k] = (self.squadre.get(team, "team_%d" % team), numero)
        if i in self.part:
            d["numero_gara"] = self.part[i][1]

    # ---- Car Setup (5): il resto lo fa f1.py; qui solo il valore dopo la prossima sosta ----
    def _setup(self, b, i, d):
        v, = struct.unpack_from("<f", b, H + N_AUTO * 50)
        d["prossima_ala_anteriore"] = num(v, 1, 0, 100)

    # ---- Car Telemetry (6) ----
    def _telemetria(self, b, i, d):
        o = H + i * 60
        frizione, = struct.unpack_from("<B", b, o + 14)
        drs, luci_pct, luci_bit = struct.unpack_from("<BBH", b, o + 18)
        sup = struct.unpack_from("<4B", b, o + 30)
        t_motore, = struct.unpack_from("<H", b, o + 38)
        press = struct.unpack_from("<4f", b, o + 40)
        sf = ruote(struct.unpack_from("<4B", b, o + 56))
        fuori = [x in FUORI for x in sf]
        d["frizione"] = round(frizione / 100.0, 2) if frizione <= 100 else None
        d["drs_attivo"] = bool(drs)
        d["giri_motore_pct"] = luci_pct if luci_pct <= 100 else None
        d["temp_gomme_sup"] = [float(x) for x in ruote(sup)]
        d["temp_motore_c"] = t_motore if t_motore < 2000 else None
        d["pressioni_kpa"] = [num(x * 6.894757, 1, 0, 700) for x in ruote(press)]
        d["superfici_ruote"] = [SUPERFICI.get(x, "sconosciuta") for x in sf]
        d["ruote_fuori"] = fuori
        d["ruote_fuori_n"] = sum(fuori)
        mfd, mfd2, sugg = struct.unpack_from("<BBb", b, H + N_AUTO * 60)
        d["marcia_suggerita"] = sugg if sugg > 0 else None
        d["pannello_mfd"] = None if mfd == 255 else mfd
        self._ruote(d)

    # ---- Car Status (7) ----
    def _stato(self, b, i, d):
        o = H + i * 55
        tc, abs_, mix, bias, limitatore = struct.unpack_from("<5B", b, o)
        carb, capacita, giri_c = struct.unpack_from("<3f", b, o + 5)
        max_rpm, idle_rpm, marce, drs_ok, drs_dist, reale, visiva, eta = struct.unpack_from("<2HBBHBBB", b, o + 17)
        ice, mguk, ers, modo, h_k, h_h, schierata, pausa = struct.unpack_from("<3fB3fB", b, o + 29)
        flag = struct.unpack_from("<b", b, o + 28)[0]
        d["tc"], d["abs_livello"], d["ripartizione_freno"] = tc, abs_, bias
        d["carburante_kg"] = num(carb, 2, 0, 200)
        d["serbatoio_kg"] = num(capacita, 1, 0, 200)
        d["miscela_carburante"] = ["magra", "standard", "ricca", "massima"][mix] if mix < 4 else None
        d["giri_motore_max"] = max_rpm if 0 < max_rpm < 30000 else None
        d["giri_minimo"] = idle_rpm if idle_rpm < 30000 else None
        d["marce"] = marce
        d["drs_permesso"] = bool(drs_ok)
        d["drs_distanza_m"] = drs_dist or None
        d["mescola_reale"] = {16: "C5", 17: "C4", 18: "C3", 19: "C2", 20: "C1", 21: "C0", 7: "intermedia", 8: "bagnato"}.get(reale, "")
        d["bandiere"] = dict(d.get("bandiere") or {}, blu=(flag == 2), sotto_gialla=(flag == 3))
        d["limitatore_box"] = bool(limitatore)
        d["ibrido"] = {"batteria_pct": max(0, min(100, round(ers / 4000000.0 * 100))) if ers == ers else None,
                       "modalita": ERS_MODI.get(modo, ""), "recuperata_mguk_mj": num(h_k / 1e6, 2, 0, 20),
                       "recuperata_mguh_mj": num(h_h / 1e6, 2, 0, 20), "schierata_mj": num(schierata / 1e6, 2, 0, 20),
                       "potenza_ice_kw": num(ice / 1000.0, 0, 0, 1500), "potenza_mguk_kw": num(mguk / 1000.0, 0, -1500, 1500)}
        d["in_pausa_rete"] = bool(pausa)

    # ---- Final Classification (8) ----
    def _finale(self, b, i, d):
        n = min(b[H], N_AUTO)
        righe = []
        for k in range(n):
            q = H + 1 + k * 46
            pos, giri, griglia, punti, soste, ris, motivo = struct.unpack_from("<7B", b, q)
            migliore, = struct.unpack_from("<I", b, q + 7)
            totale, = struct.unpack_from("<d", b, q + 11)
            pen_s, n_pen, n_stint = struct.unpack_from("<3B", b, q + 19)
            gomme = list(b[q + 22:q + 22 + min(n_stint, 8)])
            sq, num_g = self.part.get(k, (None, None))
            righe.append({"posizione": pos, "id": k, "squadra": sq, "numero_gara": num_g, "giri": giri, "griglia": griglia, "punti": punti,
                          "soste": soste, "stato": STATO_GARA.get(ris, ""), "migliore_ms": migliore or None,
                          "tempo_gara_s": num(totale, 3, 0, 86400) or None, "penalita_s": pen_s, "penalita_n": n_pen,
                          "gomme_usate": gomme, "giocatore": k == i})
        righe.sort(key=lambda r: r["posizione"] or 99)
        d["classifica_finale"] = righe
        d["risultato_finale"] = next((r for r in righe if r["giocatore"]), None)

    # ---- Car Damage (10) ----
    def _danni(self, b, i, d):
        o = H + i * 46
        gom = ruote(struct.unpack_from("<4B", b, o + 16))
        fre = ruote(struct.unpack_from("<4B", b, o + 20))
        bol = ruote(struct.unpack_from("<4B", b, o + 24))
        ala_s, ala_d, ala_p, fondo, diff, fianco, drs, ers, cambio, motore, mguh, es, ce, ice, mguk, tc, scoppiato, grippato = struct.unpack_from("<18B", b, o + 28)
        d["danni_gomme_pct"], d["danni_freni_pct"], d["bolle_gomme_pct"] = gom, fre, bol
        d["drs_guasto"], d["ers_guasto"] = bool(drs), bool(ers)
        d["danni_cambio_pct"], d["danni_motore_pct"] = cambio, motore
        d["usura_motore_pct"] = {"mguh": mguh, "batteria": es, "centralina": ce, "ice": ice, "mguk": mguk, "turbo": tc}
        d["motore_rotto"], d["motore_bloccato"] = bool(scoppiato), bool(grippato)
        d["danno_totale"] = ala_s + ala_d + ala_p + fondo + diff + fianco
        self._ruote(d)

    # ---- Session History (11) ----
    def _storico(self, b, i, d):
        k, n_giri, _n_stint, best_g, b1, b2, b3 = struct.unpack_from("<7B", b, H)
        if k >= N_AUTO or n_giri > 100:
            return
        def giro(j):
            q = H + 7 + j * 14
            t, s1ms, s1m, s2ms, s2m, s3ms, s3m, fl = struct.unpack_from("<IHBHBHBB", b, q)
            return t, [_ms(s1ms, s1m), _ms(s2ms, s2m), _ms(s3ms, s3m)], fl
        if 1 <= best_g <= n_giri:
            t, _s, fl = giro(best_g - 1)
            if t > 0:
                self.migliori[k] = t
        if k != i:
            return
        trovato = None
        for j in range(n_giri - 1, -1, -1):
            t, s, fl = giro(j)
            if t > 0:
                trovato = (j, t, s, fl)
                break
        if trovato:
            j, t, s, fl = trovato
            if None not in s and abs(sum(s) - t) <= 50:
                d["storico_ultimo_giro_ms"] = t
                # settori esatti del gioco per l'ultimo giro finito: sostituiscono quelli raccolti al cambio di giro se il tempo e' lo stesso
                if d.get("ultimo_giro_ms") == t:
                    d["ultimi_settori_ms"] = list(s)
            d["ultimo_giro_valido"] = bool(fl & 1)
            d["ultimo_giro_settori_validi"] = [bool(fl & 2), bool(fl & 4), bool(fl & 8)]
        if 1 <= best_g <= n_giri:
            t, s, fl = giro(best_g - 1)
            if t > 0 and None not in s:
                d["settori_miglior_giro_ms"] = list(s)
                d["miglior_giro_gioco_ms"] = t
        mig = []
        for lap, idx in ((b1, 0), (b2, 1), (b3, 2)):
            if 1 <= lap <= n_giri:
                mig.append(giro(lap - 1)[1][idx])
            else:
                mig.append(None)
        d["migliori_settori_ms"] = mig
        stint = []
        for s in range(min(_n_stint, 8)):
            q = H + 7 + 1400 + s * 3
            stint.append({"ultimo_giro": None if b[q] == 255 else b[q], "mescola_reale": b[q + 1], "mescola_visiva": b[q + 2]})
        d["stint_gomme"] = stint

    # ---- Tyre Sets (12) ----
    def _gomme(self, b, i, d):
        k = b[H]
        if k != i:
            return
        montato = b[H + 1 + 20 * 10]
        sets = []
        for j in range(20):
            q = H + 1 + j * 10
            reale, visiva, usura, disp, _rec, giri_rest, vita, delta, fit = struct.unpack_from("<7BhB", b, q)
            if disp or fit or j == montato:
                sets.append({"set": j, "mescola_reale": reale, "mescola": {16: "morbida", 17: "media", 18: "dura", 7: "intermedia", 8: "bagnato"}.get(visiva, ""),
                             "usura_pct": usura, "giri_rimasti": giri_rest, "vita_max": vita, "delta_ms": delta, "montato": bool(fit)})
        d["set_gomme"] = sets
        d["set_montato"] = montato if montato < 20 else None

    # ---- Motion Ex (13) ----
    def _moto_ex(self, b, i, d):
        def q4(off, cifre=4, lo=None, hi=None):
            return [num(x, cifre, lo, hi) for x in ruote(struct.unpack_from("<4f", b, off))]
        d["sospensioni_m"] = q4(29, 4, -1, 1)
        d["scivolamento_longitudinale"] = q4(93, 3, -20, 20)
        d["angolo_deriva_rad"] = q4(109, 3, -7, 7)
        d["forza_laterale_n"] = q4(125, 0, -100000, 100000)
        d["forza_longitudinale_n"] = q4(141, 0, -100000, 100000)
        d["carico_ruote_n"] = q4(201, 0, -100000, 100000)
        d["campanatura_rad"] = q4(241, 4, -1, 1)
        d["campanatura_guadagno_rad"] = q4(257, 4, -1, 1)
        alt_a, alt_p, roll_a, roll_p, yaw, pitch = struct.unpack_from("<6f", b, 217)
        d["altezza_aero_m"] = [num(alt_a, 4, -1, 1), num(alt_p, 4, -1, 1)]
        d["rollio_assi_rad"] = [num(roll_a, 4, -3.2, 3.2), num(roll_p, 4, -3.2, 3.2)]
        d["telaio_imbardata_rad"], d["telaio_beccheggio_rad"] = num(yaw, 4, -7, 7), num(pitch, 4, -7, 7)
        d["angolo_sterzo_ruote_rad"] = num(struct.unpack_from("<f", b, 197)[0], 4, -2, 2)
        d["altezza_baricentro_m"] = num(struct.unpack_from("<f", b, 157)[0], 3, 0, 5)
        lv = struct.unpack_from("<3f", b, 161)
        d["velocita_locale_ms"] = [num(x, 2, -150, 150) for x in lv]

    # ---- Time Trial (14) ----
    def _tt(self, b, i, d):
        def set_(o):
            _car, _team, giro, s1, s2, s3, _tc, _gb, _abs, _eq, custom, valido = struct.unpack_from("<2B4I6B", b, o)
            return {"tempo_ms": giro or None, "settori_ms": [s1 or None, s2 or None, s3 or None], "setup_proprio": bool(custom), "valido": bool(valido)}
        d["time_trial"] = {"sessione": set_(H), "personale": set_(H + 24), "rivale": set_(H + 48)}

    # ---- Lap Positions (15) ----
    def _pos_giri(self, b, i, d):
        n, inizio = b[H], b[H + 1]
        for k in range(min(n, 50)):
            p = b[H + 2 + k * N_AUTO + i]
            if p:
                self.pos_giri[inizio + k + 1] = p
        d["posizioni_giri"] = [self.pos_giri[g] for g in sorted(self.pos_giri)][-100:]

    # ---- ruote nel formato comune (come LMU) ----
    def _ruote(self, d):
        try:
            sup, car = d.get("temp_gomme_sup"), d.get("temp_gomme")
            pk, us = d.get("pressioni_kpa"), d.get("usura_gomme")
            fr, su = d.get("temp_freni"), d.get("superfici_ruote")
            dg, bo, fu = d.get("danni_gomme_pct"), d.get("bolle_gomme_pct"), d.get("ruote_fuori")
            if not (sup and car and pk):
                return
            d["ruote"] = [{"pressione_kpa": pk[k], "usura_pct": us[k] if us else None, "temp_sup_c": sup[k], "temp_carcassa_c": car[k],
                           "freno_temp_c": fr[k] if fr else None, "superficie_nome": su[k] if su else None,
                           "fuori_pista": fu[k] if fu else None, "danno_pct": dg[k] if dg else None,
                           "bolle_pct": bo[k] if bo else None} for k in range(4)]
        except (IndexError, TypeError):
            pass

    _DEC = {P_MOTO: _moto, P_SESSIONE: _sessione, P_GIRI: _giri, P_EVENTO: _evento, P_PARTECIPANTI: _partecipanti, P_SETUP: _setup,
            P_TELEMETRIA: _telemetria, P_STATO: _stato, P_FINALE: _finale, P_DANNI: _danni, P_STORICO: _storico, P_GOMME: _gomme,
            P_MOTO_EX: _moto_ex, P_TT: _tt, P_POS_GIRI: _pos_giri}
