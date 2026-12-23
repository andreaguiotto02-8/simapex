# -*- coding: utf-8 -*-
"""b02: tutti i dati di ACC dalla memoria condivisa (pagine INTERE physics, graphics, static), solo lettura.

Struttura delle pagine = documento ufficiale «ACC Shared Memory Documentation v1.8.12» (Kunos), controllata campo per campo
con la libreria di riferimento PyAccSharedMemory: physics 800 byte, graphics 1588 byte, static 820 byte.
Ogni pagina si decodifica con UNA sola `struct.unpack` (nessuna lettura in piu' della memoria: le pagine erano gia' lette).

Regole (come b01 per LMU):
- valore impossibile, non numero o campo «non usato da ACC» (tutti zeri) -> None, mai un numero inventato;
- niente calcoli pesanti: solo conversioni di campi gia' letti;
- nomi dei campi = formato comune di b01 (vedi CAMPI-COMUNI.md); i nuovi campi di ACC sono nella sezione ACC (b02).
"""
import struct

from .lmu_estesi import num

PSI_KPA = 6.894757


def _layout(campi):
    """campi = [(nome, formato)]; formato 'i', 'f', '3f', '30s', '2x'... Restituisce (Struct, {nome: (indice, quanti)}, byte totali, {nome: byte di inizio})."""
    fmt, indice, k, byte, off = "<", {}, 0, 0, {}
    for nome, f in campi:
        off[nome] = byte
        byte += struct.calcsize("<" + f)
        n = int("".join(c for c in f if c.isdigit()) or 1)
        t = f[-1]
        fmt += f
        if t in "if":
            indice[nome] = (k, n)
            k += n
        elif t == "s":
            indice[nome] = (k, 1)
            k += 1
    s = struct.Struct(fmt)
    return s, indice, s.size, off


PHYSICS = [
    ("packetId", "i"), ("gas", "f"), ("brake", "f"), ("fuel", "f"), ("gear", "i"), ("rpm", "i"), ("steerAngle", "f"),
    ("speedKmh", "f"), ("velocity", "3f"), ("accG", "3f"), ("wheelSlip", "4f"), ("wheelLoad", "4f"), ("wheelPressure", "4f"),
    ("wheelAngularSpeed", "4f"), ("tyreWear", "4f"), ("tyreDirtyLevel", "4f"), ("tyreCoreTemp", "4f"), ("camberRAD", "4f"),
    ("suspensionTravel", "4f"), ("drs", "f"), ("tc", "f"), ("heading", "f"), ("pitch", "f"), ("roll", "f"), ("cgHeight", "f"),
    ("carDamage", "5f"), ("numberOfTyresOut", "i"), ("pitLimiterOn", "i"), ("abs", "f"), ("kersCharge", "f"), ("kersInput", "f"),
    ("autoshifterOn", "i"), ("rideHeight", "2f"), ("turboBoost", "f"), ("ballast", "f"), ("airDensity", "f"), ("airTemp", "f"),
    ("roadTemp", "f"), ("localAngularVel", "3f"), ("finalFF", "f"), ("performanceMeter", "f"), ("engineBrake", "i"),
    ("ersRecoveryLevel", "i"), ("ersPowerLevel", "i"), ("ersHeatCharging", "i"), ("ersIsCharging", "i"), ("kersCurrentKJ", "f"),
    ("drsAvailable", "i"), ("drsEnabled", "i"), ("brakeTemp", "4f"), ("clutch", "f"), ("tyreTempI", "4f"), ("tyreTempM", "4f"),
    ("tyreTempO", "4f"), ("isAIControlled", "i"), ("tyreContactPoint", "12f"), ("tyreContactNormal", "12f"),
    ("tyreContactHeading", "12f"), ("brakeBias", "f"), ("localVelocity", "3f"), ("P2PActivation", "i"), ("P2PStatus", "i"),
    ("currentMaxRpm", "f"), ("mz", "4f"), ("fx", "4f"), ("fy", "4f"), ("slipRatio", "4f"), ("slipAngle", "4f"),
    ("tcinAction", "i"), ("absInAction", "i"), ("suspensionDamage", "4f"), ("tyreTemp", "4f"), ("waterTemp", "f"),
    ("brakePressure", "4f"), ("frontBrakeCompound", "i"), ("rearBrakeCompound", "i"), ("padLife", "4f"), ("discLife", "4f"),
    ("ignitionOn", "i"), ("starterEngineOn", "i"), ("isEngineRunning", "i"), ("kerbVibration", "f"), ("slipVibrations", "f"),
    ("gVibrations", "f"), ("absVibrations", "f"),
]
# le stringhe «wchar_t» (UTF-16) sono seguite da 2 byte di riempimento quando la lunghezza e' dispari (15 e 33 caratteri)
GRAPHICS = [
    ("packetId", "i"), ("status", "i"), ("session", "i"), ("currentTime", "30s"), ("lastTime", "30s"), ("bestTime", "30s"),
    ("split", "30s"), ("completedLaps", "i"), ("position", "i"), ("iCurrentTime", "i"), ("iLastTime", "i"), ("iBestTime", "i"),
    ("sessionTimeLeft", "f"), ("distanceTraveled", "f"), ("isInPit", "i"), ("currentSectorIndex", "i"), ("lastSectorTime", "i"),
    ("numberOfLaps", "i"), ("tyreCompound", "66s"), ("_p1", "2x"), ("replayTimeMultiplier", "f"), ("normalizedCarPosition", "f"),
    ("activeCars", "i"), ("_coord", "720x"), ("_ids", "240x"), ("playerCarID", "i"), ("penaltyTime", "f"), ("flag", "i"),
    ("penalty", "i"), ("idealLineOn", "i"), ("isInPitLane", "i"), ("surfaceGrip", "f"), ("mandatoryPitDone", "i"),
    ("windSpeed", "f"), ("windDirection", "f"), ("isSetupMenuVisible", "i"), ("mainDisplayIndex", "i"),
    ("secondaryDisplayIndex", "i"), ("TC", "i"), ("TCCut", "i"), ("EngineMap", "i"), ("ABS", "i"), ("fuelXLap", "f"),
    ("rainLights", "i"), ("flashingLights", "i"), ("lightsStage", "i"), ("exhaustTemperature", "f"), ("wiperLV", "i"),
    ("driverStintTotalTimeLeft", "i"), ("driverStintTimeLeft", "i"), ("rainTyres", "i"), ("sessionIndex", "i"), ("usedFuel", "f"),
    ("deltaLapTime", "30s"), ("_p2", "2x"), ("iDeltaLapTime", "i"), ("estimatedLapTime", "30s"), ("_p3", "2x"),
    ("iEstimatedLapTime", "i"), ("isDeltaPositive", "i"), ("iSplit", "i"), ("isValidLap", "i"), ("fuelEstimatedLaps", "f"),
    ("trackStatus", "66s"), ("_p4", "2x"), ("missingMandatoryPits", "i"), ("Clock", "f"), ("directionLightsLeft", "i"),
    ("directionLightsRight", "i"), ("GlobalYellow", "i"), ("GlobalYellow1", "i"), ("GlobalYellow2", "i"), ("GlobalYellow3", "i"),
    ("GlobalWhite", "i"), ("GlobalGreen", "i"), ("GlobalChequered", "i"), ("GlobalRed", "i"), ("mfdTyreSet", "i"),
    ("mfdFuelToAdd", "f"), ("mfdTyrePressureLF", "f"), ("mfdTyrePressureRF", "f"), ("mfdTyrePressureLR", "f"),
    ("mfdTyrePressureRR", "f"), ("trackGripStatus", "i"), ("rainIntensity", "i"), ("rainIntensityIn10min", "i"),
    ("rainIntensityIn30min", "i"), ("currentTyreSet", "i"), ("strategyTyreSet", "i"), ("gapAhead", "i"), ("gapBehind", "i"),
]
STATIC = [
    ("smVersion", "30s"), ("acVersion", "30s"), ("numberOfSessions", "i"), ("numCars", "i"), ("carModel", "66s"),
    ("track", "66s"), ("playerName", "66s"), ("playerSurname", "66s"), ("playerNick", "66s"), ("_p1", "2x"),
    ("sectorCount", "i"), ("maxTorque", "f"), ("maxPower", "f"), ("maxRpm", "i"), ("maxFuel", "f"),
    ("suspensionMaxTravel", "4f"), ("tyreRadius", "4f"), ("maxTurboBoost", "f"), ("deprecated_1", "f"), ("deprecated_2", "f"),
    ("penaltiesEnabled", "i"), ("aidFuelRate", "f"), ("aidTireRate", "f"), ("aidMechanicalDamage", "f"),
    ("AllowTyreBlankets", "f"), ("aidStability", "f"), ("aidAutoclutch", "i"), ("aidAutoBlip", "i"), ("hasDRS", "i"),
    ("hasERS", "i"), ("hasKERS", "i"), ("kersMaxJ", "f"), ("engineBrakeSettingsCount", "i"), ("ersPowerControllerCount", "i"),
    ("trackSplineLength", "f"), ("trackConfiguration", "66s"), ("_p2", "2x"), ("ersMaxJ", "f"), ("isTimedRace", "i"),
    ("hasExtraLap", "i"), ("carSkin", "66s"), ("_p3", "2x"), ("reversedGridPositions", "i"), ("PitWindowStart", "i"),
    ("PitWindowEnd", "i"), ("isOnline", "i"), ("dryTyresName", "66s"), ("wetTyresName", "66s"),
]

S_FIS, I_FIS, N_FIS, O_FIS = _layout(PHYSICS)
S_GRA, I_GRA, N_GRA, O_GRA = _layout(GRAPHICS)
S_STA, I_STA, N_STA, O_STA = _layout(STATIC)

SESSIONI = {0: "Prove libere", 1: "Qualifica", 2: "Gara", 3: "Hotlap", 4: "Time attack", 5: "Drift", 6: "Drag", 7: "Hotstint",
            8: "Hotstint superpole"}
BANDIERE = {0: "nessuna", 1: "blu", 2: "gialla", 3: "nera", 4: "bianca", 5: "a scacchi", 6: "penalita", 7: "verde", 8: "arancione"}
PENALITA = {0: None, 1: "taglio: passaggio nei box", 2: "taglio: stop and go 10 s", 3: "taglio: stop and go 20 s",
            4: "taglio: stop and go 30 s", 5: "taglio: squalifica", 6: "taglio: giro migliore tolto",
            7: "limite box: passaggio nei box", 8: "limite box: stop and go 10 s", 9: "limite box: stop and go 20 s",
            10: "limite box: stop and go 30 s", 11: "limite box: squalifica", 12: "limite box: giro migliore tolto",
            13: "sosta obbligatoria saltata: squalifica", 14: "tempo aggiunto a fine gara", 15: "squalifica: comportamento scorretto",
            16: "squalifica: entrata ai box", 17: "squalifica: uscita dai box", 18: "squalifica: contromano",
            19: "stint ignorato: passaggio nei box", 20: "stint ignorato: squalifica", 21: "stint superato: squalifica"}
PENALITA_TAGLIO = (1, 2, 3, 4, 5, 6)
GRIP = {0: "verde", 1: "veloce", 2: "ottimale", 3: "unta", 4: "umida", 5: "bagnata", 6: "allagata"}
PIOGGIA = {0: "nessuna", 1: "pioviggine", 2: "pioggia leggera", 3: "pioggia media", 4: "pioggia forte", 5: "temporale"}
SOGLIA_DANNO = 10.0      # aumento del danno totale in un giro per dire «incidente» (scala non nota: da tarare col gioco vero)


def testo(b):
    """Stringa UTF-16 del gioco (fino al primo zero)."""
    try:
        return bytes(b).decode("utf-16-le", errors="ignore").split("\x00")[0].strip()
    except Exception:
        return ""


def _v(t, indice, nome):
    k, n = indice[nome]
    return t[k] if n == 1 else t[k:k + n]


def _lista(t, indice, nome, f, cifre=3, lo=None, hi=None, zero_none=False):
    """4 valori (una per ruota). None se uno e' impossibile; se `zero_none` e tutti 0 -> None (campo non usato da ACC)."""
    x = _v(t, indice, nome)
    if zero_none and not any(x):
        return None
    out = [num(f(v), cifre, lo, hi) for v in x]
    return None if any(v is None for v in out) else out


def _si(x):
    return bool(x) if x in (0, 1) else None


def fisica(b):
    """Pagina physics intera (800 byte) -> campi del formato comune. None se la pagina e' troppo corta."""
    if not b or len(b) < N_FIS:
        return None
    t = S_FIS.unpack_from(b, 0)
    P = lambda n: _v(t, I_FIS, n)
    L = lambda n, f=lambda v: v, **kw: _lista(t, I_FIS, n, f, **kw)
    out = {}
    pr = L("wheelPressure", lambda v: v * PSI_KPA, cifre=1, lo=0, hi=1000)
    out["pressioni_kpa"] = pr
    core = L("tyreCoreTemp", cifre=1, lo=-60, hi=400)
    ti, tm, to = (L("tyreTempI", cifre=1, lo=-60, hi=400, zero_none=True), L("tyreTempM", cifre=1, lo=-60, hi=400, zero_none=True),
                  L("tyreTempO", cifre=1, lo=-60, hi=400, zero_none=True))
    fr_t = L("brakeTemp", cifre=0, lo=-60, hi=1500)
    fr_p = L("brakePressure", cifre=3, lo=0, hi=1000)
    pad = L("padLife", cifre=2, lo=0, hi=1000)
    disc = L("discLife", cifre=2, lo=0, hi=1000)
    slip = L("wheelSlip", cifre=3, lo=-1000, hi=1000)
    sr = L("slipRatio", cifre=3, lo=-1000, hi=1000)
    sa = L("slipAngle", cifre=3, lo=-1000, hi=1000)
    camb = L("camberRAD", cifre=4, lo=-1.5, hi=1.5, zero_none=True)
    sosp = L("suspensionTravel", cifre=4, lo=-1, hi=1)
    carico = L("wheelLoad", cifre=0, lo=0, hi=100000, zero_none=True)
    usura = L("tyreWear", cifre=3, lo=0, hi=100, zero_none=True)
    sporco = L("tyreDirtyLevel", cifre=3, lo=0, hi=100, zero_none=True)
    dsosp = L("suspensionDamage", cifre=3, lo=0, hi=100000)
    vang = L("wheelAngularSpeed", cifre=2, lo=-5000, hi=5000)
    ruote = []
    for i in range(4):
        g = lambda v, i=i: None if v is None else v[i]
        ruote.append({"pressione_kpa": g(pr), "usura_pct": g(usura), "temp_sup_c": None if not ti else [ti[i], tm[i], to[i]],
                      "temp_carcassa_c": g(core), "temp_interno_c": None, "carico_n": g(carico), "campanatura_rad": g(camb),
                      "freno_temp_c": g(fr_t), "freno_pressione": g(fr_p), "sosp_escursione_m": g(sosp),
                      "slip": g(slip), "slip_rapporto": g(sr), "slip_angolo": g(sa), "freno_pastiglia": g(pad), "freno_disco": g(disc),
                      "danno_sospensione": g(dsosp), "vel_angolare_rad_s": g(vang), "sporco_gomma": g(sporco)})
    out["ruote"] = ruote
    out["temp_gomme_sup"] = tm
    out["temp_gomme_interne"] = ti
    out["temp_gomme_esterne"] = to
    out["freni_pressione"] = fr_p
    out["freni_pastiglie"] = pad
    out["freni_dischi"] = disc
    out["slip_gomme"] = slip
    out["danno_sospensioni"] = dsosp
    out["pedali"] = {"frizione": num(P("clutch"), 3, -0.01, 1.01)}
    out["frizione"] = out["pedali"]["frizione"]
    acc = _v(t, I_FIS, "accG")
    out["g_laterale"] = num(acc[0], 3, -20, 20)
    out["g_longitudinale"] = num(acc[2], 3, -20, 20)
    out["ruote_fuori_n"] = P("numberOfTyresOut") if 0 <= P("numberOfTyresOut") <= 4 else None
    out["limitatore_box"] = _si(P("pitLimiterOn"))
    out["tc_attivo"] = _si(P("tcinAction"))
    out["abs_attivo"] = _si(P("absInAction"))
    out["tc_intervento"] = num(P("tc"), 3, 0, 100)
    out["abs_intervento"] = num(P("abs"), 3, 0, 100)
    bias = num(P("brakeBias"), 3, 0, 100)
    if bias is not None:
        bias = bias * 100 if bias <= 1.0 else bias
        bias = round(bias, 1) if 20 <= bias <= 90 else None
    out["ripartizione_freno"] = bias
    out["acqua_c"] = num(P("waterTemp"), 1, -40, 250)
    out["motore"] = {"acqua_c": out["acqua_c"], "turbo_pressione": num(P("turboBoost"), 3, -5, 10),
                     "giri_max": num(P("currentMaxRpm"), 0, 0, 30000), "acceso": _si(P("isEngineRunning")),
                     "accensione": _si(P("ignitionOn")), "avviamento": _si(P("starterEngineOn"))}
    out["sospensioni"] = {"altezza_ant_m": num(_v(t, I_FIS, "rideHeight")[0], 4, -1, 1),
                          "altezza_post_m": num(_v(t, I_FIS, "rideHeight")[1], 4, -1, 1),
                          "baricentro_m": num(P("cgHeight"), 4, 0, 5)}
    out["assetto_auto"] = {"imbardata_rad": num(P("heading"), 4, -10, 10), "beccheggio_rad": num(P("pitch"), 4, -10, 10),
                           "rollio_rad": num(P("roll"), 4, -10, 10)}
    out["danni_carrozzeria"] = None
    cd = _v(t, I_FIS, "carDamage")
    if all(num(v, 1, 0, 100000) is not None for v in cd):
        out["danni_carrozzeria"] = {"davanti": round(cd[0], 1), "dietro": round(cd[1], 1), "sinistra": round(cd[2], 1),
                                    "destra": round(cd[3], 1), "centro": round(cd[4], 1)}
        out["danno_totale"] = round(sum(cd), 1)
    out["temp_aria_c"] = num(P("airTemp"), 1, -60, 80)
    out["temp_pista_c"] = num(P("roadTemp"), 1, -60, 120)
    out["ffb_gioco"] = num(P("finalFF"), 3, -5, 5)
    ff = out["ffb_gioco"]
    out["ffb_saturo"] = None if ff is None else abs(ff) >= 0.95
    out["controllo_ia"] = _si(P("isAIControlled"))
    out["vibrazioni"] = {"cordoli": num(P("kerbVibration"), 3, 0, 100), "scivolamento": num(P("slipVibrations"), 3, 0, 100),
                         "g": num(P("gVibrations"), 3, 0, 100), "abs": num(P("absVibrations"), 3, 0, 100)}
    out["freni_mescola"] = {"ant": P("frontBrakeCompound"), "post": P("rearBrakeCompound")}
    return out


def _s(t, indice, nome):
    return testo(_v(t, indice, nome))


def grafica(b):
    """Pagina graphics intera (1588 byte) -> campi grezzi e comuni. None se troppo corta."""
    if not b or len(b) < N_GRA:
        return None
    t = S_GRA.unpack_from(b, 0)
    P = lambda n: _v(t, I_GRA, n)
    out = {}
    idx = P("currentSectorIndex")
    out["settore"] = idx + 1 if idx in (0, 1, 2) else None
    out["tipo_sessione"] = SESSIONI.get(P("session"))
    out["giro_valido"] = _si(P("isValidLap"))
    fl = P("flag")
    out["bandiere"] = {"gialla_sessione": "gialla" if P("GlobalYellow") else "nessuna",
                       "gialle_settore": [bool(P("GlobalYellow1")), bool(P("GlobalYellow2")), bool(P("GlobalYellow3"))],
                       "blu": fl == 1, "sotto_gialla": fl == 2, "bianca": bool(P("GlobalWhite")), "verde": bool(P("GlobalGreen")),
                       "scacchi": bool(P("GlobalChequered")), "rossa": bool(P("GlobalRed")),
                       "nera": fl == 3, "arancione": fl == 8, "bandiera_giocatore": BANDIERE.get(fl)}
    pen = P("penalty")
    tp = num(P("penaltyTime"), 1, 0, 3600)
    out["penalita_tempo_s"] = tp
    out["penalita_tipo"] = PENALITA.get(pen) if pen in PENALITA else ("sconosciuta %d" % pen)
    out["penalita_taglio"] = pen in PENALITA_TAGLIO
    out["penalita"] = 1 if (pen and pen in PENALITA) or (tp or 0) > 0 else 0
    out["in_corsia_box"] = _si(P("isInPitLane"))
    out["mescola"] = _s(t, I_GRA, "tyreCompound") or None
    out["gomme_pioggia"] = _si(P("rainTyres"))
    out["set_gomme_attuale"] = P("currentTyreSet") if 0 <= P("currentTyreSet") < 100 else None
    out["set_gomme_strategia"] = P("strategyTyreSet") if 0 <= P("strategyTyreSet") < 100 else None
    out["mfd"] = {"set_gomme": P("mfdTyreSet") if 0 <= P("mfdTyreSet") < 100 else None,
                  "benzina_da_aggiungere": num(P("mfdFuelToAdd"), 1, 0, 500),
                  "pressioni_psi": [num(P("mfdTyrePressureLF"), 1, 0, 100), num(P("mfdTyrePressureRF"), 1, 0, 100),
                                    num(P("mfdTyrePressureLR"), 1, 0, 100), num(P("mfdTyrePressureRR"), 1, 0, 100)]}
    out["consumo_giro_l"] = num(P("fuelXLap"), 2, 0.05, 100)
    out["giri_di_benzina"] = num(P("fuelEstimatedLaps"), 1, 0, 1000)
    out["benzina_usata"] = num(P("usedFuel"), 2, 0, 10000)
    out["tc_taglio"] = P("TCCut") if 0 <= P("TCCut") <= 30 else None
    out["luci"] = {"pioggia": _si(P("rainLights")), "lampeggio": _si(P("flashingLights")), "livello": P("lightsStage"),
                   "freccia_sx": _si(P("directionLightsLeft")), "freccia_dx": _si(P("directionLightsRight"))}
    out["tergicristalli"] = P("wiperLV") if 0 <= P("wiperLV") <= 10 else None
    out["scarico_c"] = num(P("exhaustTemperature"), 1, -40, 2000)
    out["menu_setup_aperto"] = _si(P("isSetupMenuVisible"))
    out["linea_ideale"] = _si(P("idealLineOn"))
    out["schermo_principale"], out["schermo_secondario"] = P("mainDisplayIndex"), P("secondaryDisplayIndex")
    pg, p10, p30 = P("rainIntensity"), P("rainIntensityIn10min"), P("rainIntensityIn30min")
    gr = P("trackGripStatus")
    ok = lambda x: x in PIOGGIA
    out["pioggia_livello"] = pg if ok(pg) else None
    out["pioggia"] = round(pg / 5.0, 2) if ok(pg) else None
    vento = num(P("windSpeed"), 1, 0, 150)
    out["meteo"] = {"pioggia": out["pioggia"], "pioggia_nome": PIOGGIA.get(pg), "pioggia_tra_10min": p10 / 5.0 if ok(p10) else None,
                    "pioggia_tra_30min": p30 / 5.0 if ok(p30) else None, "temp_aria_c": None, "temp_pista_c": None,
                    "vento_ms": vento, "vento_direzione_rad": num(P("windDirection"), 3, -10, 10),
                    "aderenza_pista": GRIP.get(gr), "aderenza_codice": gr if gr in GRIP else None,
                    "ora_del_giorno_s": num(P("Clock"), 0, 0, 200000), "stato_pista": _s(t, I_GRA, "trackStatus") or None}
    out["aderenza_pista"] = GRIP.get(gr)
    out["aderenza_codice"] = gr if gr in GRIP else None
    out["pioggia_10min"] = p10 / 5.0 if ok(p10) else None
    out["pioggia_30min"] = p30 / 5.0 if ok(p30) else None
    out["stato_pista"] = _s(t, I_GRA, "trackStatus") or None
    out["gap_davanti_ms"] = P("gapAhead") if 0 < P("gapAhead") < 3600000 else None
    out["gap_dietro_ms"] = P("gapBehind") if 0 < P("gapBehind") < 3600000 else None
    out["dietro_davanti_s"] = round(out["gap_davanti_ms"] / 1000.0, 3) if out["gap_davanti_ms"] else None
    out["auto_in_pista"] = P("activeCars") if 0 <= P("activeCars") <= 60 else None
    d = P("iDeltaLapTime")
    if -600000 < d < 600000 and (d or P("isDeltaPositive") in (0, 1)):
        s = abs(d) / 1000.0
        out["delta_migliore_s"] = round(s if P("isDeltaPositive") else -s, 3) if d else 0.0
    est = P("iEstimatedLapTime")
    out["stima_giro_s"] = round(est / 1000.0, 3) if 0 < est < 3600000 else None
    out["ultimo_settore_ms"] = P("lastSectorTime") if 0 < P("lastSectorTime") < 3600000 else None
    out["split_ms"] = P("iSplit") if 0 < P("iSplit") < 3600000 else None
    out["tempo_guida_rimasto_s"] = round(P("driverStintTimeLeft") / 1000.0) if 0 < P("driverStintTimeLeft") < 86400000 else None
    out["tempo_guida_totale_rimasto_s"] = (round(P("driverStintTotalTimeLeft") / 1000.0)
                                           if 0 < P("driverStintTotalTimeLeft") < 86400000 else None)
    out["soste_obbligatorie_mancanti"] = P("missingMandatoryPits") if 0 <= P("missingMandatoryPits") < 20 else None
    out["sosta_obbligatoria_fatta"] = _si(P("mandatoryPitDone"))
    out["distanza_stint_m"] = num(P("distanceTraveled"), 0, 0, 5000000)
    out["indice_sessione"] = P("sessionIndex")
    return out


def statica(b):
    """Pagina static intera (820 byte) -> dati fissi della sessione. Nomi del giocatore NON letti (privacy)."""
    if not b or len(b) < N_STA:
        return None
    t = S_STA.unpack_from(b, 0)
    P = lambda n: _v(t, I_STA, n)
    out = {"serbatoio": num(P("maxFuel"), 1, 1, 1000), "giri_motore_max": P("maxRpm") if 0 < P("maxRpm") < 30000 else None,
           "sessioni_n": P("numberOfSessions") if 0 <= P("numberOfSessions") < 50 else None,
           "auto_n": P("numCars") if 0 <= P("numCars") < 200 else None,
           "settori_pista": P("sectorCount") if 0 < P("sectorCount") < 20 else None,
           "penalita_attive": _si(P("penaltiesEnabled")), "online": _si(P("isOnline")),
           "finestra_soste": [P("PitWindowStart"), P("PitWindowEnd")] if 0 <= P("PitWindowStart") <= P("PitWindowEnd") < 10 ** 9 else None,
           "mescola_secco": _s(t, I_STA, "dryTyresName") or None, "mescola_bagnato": _s(t, I_STA, "wetTyresName") or None,
           "versione_memoria": _s(t, I_STA, "smVersion") or None, "versione_gioco": _s(t, I_STA, "acVersion") or None,
           "aiuti": {"consumo": num(P("aidFuelRate"), 2, 0, 20), "gomme": num(P("aidTireRate"), 2, 0, 20),
                     "danni": num(P("aidMechanicalDamage"), 2, 0, 20), "stabilita": num(P("aidStability"), 2, 0, 1),
                     "frizione_auto": _si(P("aidAutoclutch")), "coperte_gomme": num(P("AllowTyreBlankets"), 0, 0, 1)}}
    return out


def estesi(fis, gra, sta):
    """Tutti i campi nuovi di ACC in un solo dizionario piatto (formato comune b01). Le pagine corte o assenti non danno errori."""
    out = {}
    f = fisica(fis)
    if f:
        out.update(f)
    g = grafica(gra)
    if g:
        out.update(g)
        if f and isinstance(out.get("meteo"), dict):
            out["meteo"]["temp_aria_c"], out["meteo"]["temp_pista_c"] = f["temp_aria_c"], f["temp_pista_c"]
    s = statica(sta)
    if s:
        out.update(s)
    return out


class Tracciatore:
    """Tiene a mente poche cose tra una lettura e la successiva (solo confronti di numeri gia' letti):
    - settori del giro: ACC da' solo «ultimo settore» al cambio di settore; qui si raccolgono s1 e s2 del giro in corso e, a giro finito,
      s3 = tempo del giro - s1 - s2. Se il gioco da' tempi cumulativi invece che singoli, lo si capisce confrontando con il tempo del giro in
      corso nel momento del cambio (tolleranza 1,5 s); se nessuna delle due ipotesi torna, i settori restano vuoti (mai sbagliati);
    - cambi di TC, taglio TC, ABS, mappa motore e ripartizione dei freni (ultimi 20, con giro e punto della pista)."""
    TOLL_MS = 1500
    MAX_CAMBI = 20

    def __init__(self):
        self._azzera()

    def _azzera(self):
        self.chiave, self.giro, self.prec = None, None, None
        self.sett = [None, None, None]
        self.ultimi, self.migliori = None, None
        self.reg, self.cambi = None, []

    def aggiorna(self, d):
        chiave = (d.get("auto"), d.get("pista"), d.get("sessione"))
        if chiave != self.chiave:
            self._azzera()
            self.chiave = chiave
        giro, sett, cur = d.get("giri_completati"), d.get("settore"), d.get("giro_corrente_ms")
        ultimo, mig = d.get("ultimo_giro_ms"), d.get("miglior_giro_ms")
        if giro is not None and self.giro is not None and giro != self.giro:
            s = self.sett
            self.ultimi = None
            if giro == self.giro + 1 and s[0] and s[1] and ultimo and ultimo - s[0] - s[1] > 0:
                self.ultimi = [s[0], s[1], ultimo - s[0] - s[1]]
                if mig and ultimo == mig:
                    self.migliori = list(self.ultimi)
            self.sett = [None, None, None]
        self.giro = giro
        if self.prec is not None and sett is not None and sett != self.prec:
            k = self.prec - 1
            r = d.get("ultimo_settore_ms")
            if sett == self.prec % 3 + 1 and k in (0, 1) and r:
                if k == 0:
                    self.sett[0] = r
                elif self.sett[0]:
                    s0 = self.sett[0]
                    if cur and cur > 0:
                        e_sing, e_cum = abs(s0 + r - cur), abs(r - cur)
                        if e_sing <= self.TOLL_MS and e_sing <= e_cum:
                            self.sett[1] = r
                        elif e_cum <= self.TOLL_MS and r > s0:
                            self.sett[1] = r - s0
        if sett is not None:
            self.prec = sett
        d["settori_corrente_ms"] = [self.sett[0], self.sett[1], None]
        d["ultimi_settori_ms"] = self.ultimi
        d["settori_miglior_giro_ms"] = self.migliori
        reg = {"tc": d.get("tc"), "tc_taglio": d.get("tc_taglio"), "abs": d.get("abs_livello"), "mappa": d.get("mappa_motore"),
               "ripartizione": None if d.get("ripartizione_freno") is None else round(d["ripartizione_freno"], 1)}
        if self.reg is not None:
            for nome, nuovo in reg.items():
                vecchio = self.reg.get(nome)
                if nuovo is not None and vecchio is not None and nuovo != vecchio:
                    self.cambi = (self.cambi + [{"cosa": nome, "da": vecchio, "a": nuovo, "giro": giro,
                                                 "pos": d.get("pos_norm")}])[-self.MAX_CAMBI:]
        self.reg = {k: (v if v is not None else (self.reg or {}).get(k)) for k, v in reg.items()}
        d["regolazioni_acc"] = reg
        d["cambi_regolazioni"] = list(self.cambi)
