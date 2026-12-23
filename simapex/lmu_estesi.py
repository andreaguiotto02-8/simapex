"""b01: tutti i dati utili di Le Mans Ultimate, decodificati dalla STESSA memoria che si legge gia' (nessuna lettura in piu').

Regole:
- valori impossibili -> None (mai numeri inventati); i controlli sono sui limiti fisici, non su stime;
- niente calcoli pesanti: solo conversioni di campi gia' letti (il ciclo di lettura resta di pochi decimi di millisecondo);
- la classifica completa si legge al massimo una volta al secondo (vedi LettoreLMU), il resto del ciclo e' invariato.
Elenco dei campi del formato comune: CAMPI-COMUNI.md.
"""

KELVIN = 273.15
SUPERFICI = {0: "asfalto", 1: "bagnato", 2: "erba", 3: "terra", 4: "ghiaia", 5: "cordolo", 6: "speciale"}
FUORI_PISTA = (2, 3, 4)        # erba, terra, ghiaia: il cordolo (5) e' legale
STATO_MOTORE_EL = {0: "non disponibile", 1: "inattivo", 2: "trazione", 3: "recupero"}
BANDIERA_GIALLA = {0: "nessuna", 1: "in arrivo", 2: "box chiusi", 3: "box aperti ai doppiati", 4: "box aperti", 5: "ultimo giro",
                   6: "ripresa", 7: "gara sospesa"}
FASI = {0: "prima della sessione", 1: "ricognizione", 2: "griglia", 3: "giro di formazione", 4: "semaforo", 5: "verde",
        6: "safety car", 7: "sessione ferma", 8: "finita", 9: "in pausa"}
FINE = {0: "in corsa", 1: "arrivato", 2: "ritirato", 3: "squalificato"}
SOSTA = {0: "no", 1: "richiesta", 2: "entra", 3: "fermo", 4: "esce"}
CONTROLLO = {-1: "nessuno", 0: "giocatore", 1: "IA", 2: "remoto", 3: "replay"}
SOGLIA_IMPATTO = 3000.0         # forza minima di un urto per dire «incidente» (da tarare col gioco vero: vedi PROSSIMO-AGGIORNAMENTO.md)
TOLLERANZA_SOMMA_S = 0.05       # somma dei settori contro il tempo del giro


def num(x, cifre=3, lo=-1e300, hi=1e300):
    """Numero arrotondato, oppure None se non e' un numero vero o sta fuori dai limiti fisici (NaN e infinito falliscono il confronto)."""
    if x.__class__ is not float:
        try:
            x = float(x)
        except (TypeError, ValueError):
            return None
    if lo <= x <= hi:
        return round(x, cifre)
    return None


def txt(b):
    try:
        return bytes(b).split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    except Exception:
        return ""


def i8(c):
    """Un campo 'char' del gioco (bytes di lunghezza 1) come numero con segno."""
    try:
        v = c[0] if isinstance(c, (bytes, bytearray)) else int(c)
    except Exception:
        return None
    return v - 256 if v > 127 else v


def gradi(kelvin, lo=-10.0, hi=160.0):
    """Kelvin -> gradi C; letture impossibili (gomma non letta = -273) -> None."""
    try:
        c = float(kelvin) - KELVIN
    except (TypeError, ValueError):
        return None
    return round(c, 1) if lo < c < hi else None


def _lista(v, f):
    return [f(x) for x in v]


def temp_ottima(x):
    """La temperatura ideale della gomma arriva in Kelvin (circa 330-400); se fosse gia' in gradi (0-200) la lascio, altrimenti vuoto."""
    v = num(x, 1)
    if v is None:
        return None
    if 250 < v < 450:
        return round(v - KELVIN, 1)
    return v if 20 <= v <= 200 else None


def ruota(w):
    """Una ruota con tutto quello che il gioco da'."""
    sup = _lista(w.mTemperature, gradi)
    inn = _lista(w.mTireInnerLayerTemperature, gradi)
    usura = num((1 - w.mWear) * 100, 1, 0, 100) if w.mWear == w.mWear else None
    sup_tipo = int(w.mSurfaceType)
    return {
        "pressione_kpa": num(w.mPressure, 1, 0, 1000), "usura_pct": usura,
        "temp_sup_c": sup, "temp_carcassa_c": gradi(w.mTireCarcassTemperature), "temp_interno_c": inn,
        "temp_ottima_c": temp_ottima(w.mOptimalTemp),
        "carico_n": num(w.mTireLoad, 0, 0, 200000), "grip": num(w.mGripFract, 3, 0, 1.5),
        "freno_temp_c": num(w.mBrakeTemp, 0, 0, 1500), "freno_pressione": num(w.mBrakePressure, 3, 0, 1.5),
        "sosp_escursione_m": num(w.mSuspensionDeflection, 4, -1, 1), "altezza_m": num(w.mRideHeight, 4, -0.2, 0.6),
        "campanatura_rad": num(w.mCamber, 4, -1, 1), "convergenza_rad": num(w.mToe, 4, -1, 1),
        "terreno": txt(w.mTerrainName), "superficie": sup_tipo, "superficie_nome": SUPERFICI.get(sup_tipo),
        "fuori_pista": sup_tipo in FUORI_PISTA, "piatta": bool(w.mFlat), "staccata": bool(w.mDetached),
        "mescola_n": int(w.mCompoundIndex), "mescola_tipo": int(w.mCompoundType)}


def auto_leggero(t, gen):
    """La parte che serve a ogni lettura (circa 10 volte al secondo): pochi campi, per i limiti pista, l'urto, i pedali e il volante."""
    sup = [int(w.mSurfaceType) for w in t.mWheels]
    fuori = [x in FUORI_PISTA for x in sup]
    return {
        "ruote_fuori": fuori, "ruote_fuori_n": sum(1 for x in fuori if x), "superfici_ruote": [SUPERFICI.get(x) for x in sup],
        "limiti_pista_passi": int(t.mTrackLimitsSteps),
        "pedali": {"gas_grezzo": num(t.mUnfilteredThrottle, 3, -0.05, 1.05), "gas": num(t.mFilteredThrottle, 3, -0.05, 1.05),
                   "freno_grezzo": num(t.mUnfilteredBrake, 3, -0.05, 1.05), "freno": num(t.mFilteredBrake, 3, -0.05, 1.05),
                   "frizione_grezza": num(t.mUnfilteredClutch, 3, -0.05, 1.05), "frizione": num(t.mFilteredClutch, 3, -0.05, 1.05),
                   "sterzo_grezzo": num(t.mUnfilteredSteering, 3, -1.05, 1.05), "sterzo": num(t.mFilteredSteering, 3, -1.05, 1.05)},
        "coppia_volante_nm": num(t.mSteeringShaftTorque, 2, -500, 500),
        "ffb_gioco": num(gen.FFBTorque, 3, -2, 2),
        "impatto_et": num(t.mLastImpactET, 2, 0, 1e7), "impatto_forza": num(t.mLastImpactMagnitude, 1, 0, 1e8)}


def auto_pesante(t):
    """La parte che cambia piano (gomme, freni, sospensioni, ibrido, danni...): si rilegge circa 3 volte al secondo, non a ogni lettura."""
    ruote = [ruota(w) for w in t.mWheels]
    dent = [int(x) if x <= 2 else None for x in t.mDentSeverity]
    batt = num(t.mBatteryChargeFraction * 100, 1, 0, 100) if t.mBatteryChargeFraction == t.mBatteryChargeFraction else None
    stato_el = int(t.mElectricBoostMotorState)
    return {
        "ruote": ruote,
        "angolo_volante_gradi": num(t.mPhysicalSteeringWheelRange, 0, 0, 3600),
        "motore": {"acqua_c": num(t.mEngineWaterTemp, 1, -50, 300), "olio_c": num(t.mEngineOilTemp, 1, -50, 300),
                   "coppia_nm": num(t.mEngineTorque, 0, -2000, 5000), "surriscaldato": bool(t.mOverheating),
                   "turbo_pressione": num(t.mTurboBoostPressure, 0, 0, 1e7), "limitatore": bool(t.mSpeedLimiterActive)},
        "aero": {"ala_ant_altezza_m": num(t.mFrontWingHeight, 4, -1, 2), "deportanza_ant_n": num(t.mFrontDownforce, 0, -1e5, 1e5),
                 "deportanza_post_n": num(t.mRearDownforce, 0, -1e5, 1e5), "resistenza_n": num(t.mDrag, 0, -1e5, 1e5),
                 "ala_ant_attiva": bool(t.mFrontFlapActivated), "ala_post_attiva": bool(t.mRearFlapActivated),
                 "ala_post_legale": int(t.mRearFlapLegalStatus)},
        "sospensioni": {"terza_ant_m": num(t.mFront3rdDeflection, 4, -1, 1), "terza_post_m": num(t.mRear3rdDeflection, 4, -1, 1),
                        "altezza_ant_m": num(t.mFrontRideHeight, 4, -0.2, 0.6), "altezza_post_m": num(t.mRearRideHeight, 4, -0.2, 0.6)},
        "ibrido": {"batteria_pct": batt, "stato": STATO_MOTORE_EL.get(stato_el), "stato_n": stato_el,
                   "coppia_nm": num(t.mElectricBoostMotorTorque, 0, -5000, 5000), "giri": num(t.mElectricBoostMotorRPM, 0, -1e5, 1e5),
                   "temp_motore_c": num(t.mElectricBoostMotorTemperature, 1, -50, 400),
                   "temp_acqua_c": num(t.mElectricBoostWaterTemperature, 1, -50, 400),
                   "recupero": num(t.mRegen, 3, -1e5, 1e5), "carica_raw": num(t.mStateOfCharge, 3, -1, 100)},
        "danni": {"ammaccature": dent, "massimo": max([x for x in dent if x is not None], default=None),
                  "staccato": bool(t.mDetached)},
        "luci": bool(t.mHeadlights), "tergicristalli": int(t.mWiperState), "soste_programmate": int(t.mScheduledStops),
        "abs_attivo": bool(t.mABSActive), "tc_attivo": bool(t.mTCActive),
        "g_laterale": num(t.mLocalAccel.x / 9.81, 2, -15, 15), "g_longitudinale": num(t.mLocalAccel.z / 9.81, 2, -15, 15),
        "marce_max": int(t.mMaxGears), "benzina_max": num(t.mFuelCapacity, 1, 0, 1000),
        "mescola_ant": txt(t.mFrontTireCompoundName), "mescola_post": txt(t.mRearTireCompoundName),
        "classe_auto_n": int(t.mVehicleClass), "settore_tel": int(t.mCurrentSector)}


def auto(t, gen, vecchia=None):
    """Tutto quello che si sa dell'auto del giocatore. `vecchia`: parte pesante letta poco fa (si riusa invece di rileggerla)."""
    e = dict(vecchia) if vecchia is not None else auto_pesante(t)
    e.update(auto_leggero(t, gen))
    return e


def sezione(s):
    """Settore attuale 1-3 dalla classifica (nel gioco: 0 = terzo settore, 1 = primo, 2 = secondo)."""
    return {0: 3, 1: 1, 2: 2}.get(int(s))


def da_cumulativi(c1, c2, tot=None):
    """Settori [s1, s2, s3] in secondi da s1, s1+s2 (cumulato, come nel file ufficiale) e tempo del giro.
    Numeri che non tornano (negativi, secondo cumulato minore del primo, giro piu' corto dei settori) -> vuoti. Mai numeri inventati."""
    a = num(c1, 3, 0.001, 3600)
    b = num(c2, 3, 0.001, 3600)
    t = num(tot, 3, 0.001, 3600) if tot is not None else None
    if a is None:
        return [None, None, None]
    if b is None:
        return [a, None, None]
    if b <= a:
        return [None, None, None]
    s3 = round(t - b, 3) if t is not None and t > b else None
    if t is not None and s3 is None:
        return [None, None, None]
    return [a, round(b - a, 3), s3]


def _ms(v):
    return None if v is None else int(round(v * 1000))


def settori_ms(c1, c2, tot=None):
    return [_ms(x) for x in da_cumulativi(c1, c2, tot)]


def riga_classifica(a):
    """Una riga di classifica con classe, giri, tempi, distacchi, soste, penalita'."""
    sett = settori_ms(a.mLastSector1, a.mLastSector2, a.mLastLapTime if a.mLastLapTime > 0 else None)
    fine = int(a.mFinishStatus)
    return {
        "posizione": int(a.mPlace) or None, "id": int(a.mID), "pilota": txt(a.mDriverName), "auto": txt(a.mVehicleName),
        "classe": txt(a.mVehicleClass), "giri": int(a.mTotalLaps) if 0 <= a.mTotalLaps < 10000 else None,
        "ultimo_ms": _ms(num(a.mLastLapTime, 3, 0.001, 3600)), "migliore_ms": _ms(num(a.mBestLapTime, 3, 0.001, 3600)),
        "ultimi_settori_ms": sett, "settore": sezione(a.mSector),
        "dietro_leader_s": num(a.mTimeBehindLeader, 2, 0, 1e5), "giri_dietro_leader": int(a.mLapsBehindLeader),
        "dietro_davanti_s": num(a.mTimeBehindNext, 2, 0, 1e5), "giri_dietro_davanti": int(a.mLapsBehindNext),
        "ai_box": bool(a.mInPits), "in_garage": bool(a.mInGarageStall), "soste": int(a.mNumPitstops),
        "penalita": int(a.mNumPenalties), "stato": FINE.get(fine), "gialla": bool(a.mUnderYellow),
        "bandiera_blu": a.mFlag == 1, "controllo": CONTROLLO.get(int(a.mControl)), "giocatore": bool(a.mIsPlayer),
        "tempo_nel_giro_s": num(a.mTimeIntoLap, 2, 0, 3600), "stima_giro_s": num(a.mEstimatedLapTime, 2, 0.001, 3600),
        "sosta_stato": SOSTA.get(int(a.mPitState))}


_SETTORI_CACHE = [None, None]      # [valori grezzi, risultato]: i settori cambiano solo quando se ne finisce uno


def _settori_giocatore(a):
    chiave = (a.mCurSector1, a.mCurSector2, a.mLastSector1, a.mLastSector2, a.mLastLapTime, a.mBestLapSector1,
              a.mBestLapSector2, a.mBestLapTime, a.mBestSector1, a.mBestSector2)
    if _SETTORI_CACHE[0] == chiave:
        return _SETTORI_CACHE[1]
    giro_ultimo = a.mLastLapTime if a.mLastLapTime > 0 else None
    r = ([_ms(num(a.mCurSector1, 3, 0.001, 3600)),
          _ms(num(a.mCurSector2 - a.mCurSector1, 3, 0.001, 3600)) if a.mCurSector1 > 0 and a.mCurSector2 > a.mCurSector1 else None,
          None],
         settori_ms(a.mLastSector1, a.mLastSector2, giro_ultimo),
         settori_ms(a.mBestLapSector1, a.mBestLapSector2, a.mBestLapTime if a.mBestLapTime > 0 else None),
         _ms(num(a.mBestSector1, 3, 0.001, 3600)), _ms(num(a.mBestSector2, 3, 0.001, 3600)))
    _SETTORI_CACHE[0], _SETTORI_CACHE[1] = chiave, r
    return r


def giocatore(a):
    """Cosa dice la classifica del giocatore (settori, penalita', bandiere); il resto sta gia' in decodifica."""
    corr, ult, mig, b1, b12 = _settori_giocatore(a)
    return {
        "settore_attuale": sezione(a.mSector),
        "settori_corrente_ms": list(corr), "settori_ultimo_ms": list(ult), "settori_miglior_giro_ms": list(mig),
        "migliore_s1_ms": b1, "migliore_s1s2_ms": b12,
        "penalita": int(a.mNumPenalties), "stato_fine": FINE.get(int(a.mFinishStatus)), "sotto_gialla": bool(a.mUnderYellow),
        "bandiera_blu": a.mFlag == 1, "in_garage": bool(a.mInGarageStall), "sosta_stato": SOSTA.get(int(a.mPitState)),
        "dietro_leader_s": num(a.mTimeBehindLeader, 2, 0, 1e5), "dietro_davanti_s": num(a.mTimeBehindNext, 2, 0, 1e5),
        "tempo_nel_giro_s": num(a.mTimeIntoLap, 2, 0, 3600), "stima_giro_s": num(a.mEstimatedLapTime, 2, 0.001, 3600)}


def sessione(s):
    """Meteo, bandiere e stato della sessione."""
    vento = s.mWind
    forza_vento = num((vento.x ** 2 + vento.y ** 2 + vento.z ** 2) ** 0.5, 1, 0, 100)
    gialla = i8(s.mYellowFlagState)
    fase = int(s.mGamePhase)
    return {
        "fase_nome": FASI.get(fase), "bandiera_gialla": BANDIERA_GIALLA.get(gialla) if gialla is not None and gialla >= 0 else None,
        "gialle_settore": [bool(x) for x in s.mSectorFlag], "semaforo": int(s.mStartLight), "semafori_rossi": int(s.mNumRedLights),
        "giri_massimi": int(s.mMaxLaps) if 0 < s.mMaxLaps < 500 else None,
        "fine_sessione_s": num(s.mEndET, 0, 0, 86400 * 3),
        "nuvole": num(s.mDarkCloud, 2, 0, 1), "pioggia": num(s.mRaining, 2, 0, 1),
        "temp_aria_c": num(s.mAmbientTemp, 1, -40, 80), "temp_pista_c": num(s.mTrackTemp, 1, -40, 100),
        "vento_ms": forza_vento,
        "umidita_pista": {"min": num(s.mMinPathWetness, 2, 0, 1), "max": num(s.mMaxPathWetness, 2, 0, 1),
                          "media": num(s.mAvgPathWetness, 2, 0, 1)},
        "copertura_nuvole": int(s.mCloudCoverage), "ora_del_giorno": num(s.mTimeOfDay, 1, 0, 100000),
        "aderenza_pista": int(s.mTrackGripLevel), "setup_fisso": bool(s.mIsFixedSetup),
        "limiti_passi_per_penalita": int(s.mTrackLimitsStepsPerPenalty), "limiti_passi_per_punto": int(s.mTrackLimitsStepsPerPoint),
        "pilota": txt(s.mPlayerName)}


CHIAVI_LENTE = ("ruote", "angolo_volante_gradi", "motore", "aero", "sospensioni", "ibrido", "danni", "luci", "tergicristalli",
                "soste_programmate", "abs_attivo", "tc_attivo", "g_laterale", "g_longitudinale")
CHIAVI_VELOCI = ("ruote_fuori", "ruote_fuori_n", "superfici_ruote", "limiti_pista_passi", "pedali", "coppia_volante_nm", "ffb_gioco",
                 "impatto_et", "impatto_forza")
_LENTA_CACHE = [None, None]


_E_CACHE = [None, None]      # [dati auto usati, campi pronti]
_S_CACHE = [None, None, None, None]      # [dati sessione usati, campi pronti]


def _campi_auto(e):
    out = {}
    lenta = e.get("ruote")
    if _LENTA_CACHE[0] is not lenta or lenta is None:
        _LENTA_CACHE[0] = lenta
        _LENTA_CACHE[1] = {k: e[k] for k in CHIAVI_LENTE if k in e}
    out.update(_LENTA_CACHE[1])
    out.update({k: e[k] for k in CHIAVI_VELOCI if k in e})
    ffb = e.get("ffb_gioco")
    out["ffb_saturo"] = None if ffb is None else abs(ffb) >= 0.95
    return out


def _campi_sessione(s, g):
    return {"bandiere": {"gialla_sessione": s.get("bandiera_gialla"), "gialle_settore": s.get("gialle_settore"),
                         "blu": g.get("bandiera_blu"), "sotto_gialla": g.get("sotto_gialla"), "semaforo": s.get("semaforo"),
                         "semafori_rossi": s.get("semafori_rossi")},
            "meteo": {k: s.get(k) for k in ("nuvole", "pioggia", "temp_aria_c", "temp_pista_c", "vento_ms", "umidita_pista",
                                            "copertura_nuvole", "ora_del_giorno", "aderenza_pista")},
            "sessione_info": {k: s.get(k) for k in ("fase_nome", "giri_massimi", "fine_sessione_s", "setup_fisso",
                                                    "limiti_passi_per_penalita", "limiti_passi_per_punto", "pilota")}}


_C_CACHE = [None, None, None, None, None]


def comune_esteso(d):
    """I campi nuovi nel formato comune (nomi chiari, unita' nel nome). Aggiunge soltanto: i campi di prima non cambiano.
    b04: la parte che non cambia tra due letture (stessi dati dell'auto o della sessione) si prepara una volta e si riusa."""
    e = d.get("estesi") or {}
    g = d.get("giocatore") or {}
    s = d.get("sess_estesa") or {}
    cl = d.get("classifica")
    c = _C_CACHE
    if c[0] is e and c[1] is g and c[2] is s and c[3] is cl and e and g and s:    # niente di nuovo dall'ultima volta: stesso risultato
        out = dict(c[4])
        out["tempo_et_s"] = d.get("tempo_et")
        return out
    out = {}
    if e:
        if _E_CACHE[0] is not e:
            _E_CACHE[0], _E_CACHE[1] = e, _campi_auto(e)
        out.update(_E_CACHE[1])
        out["tempo_et_s"] = d.get("tempo_et")
    if g:
        out.update({"settore": g.get("settore_attuale"), "settori_corrente_ms": g.get("settori_corrente_ms"),
                    "ultimi_settori_ms": g.get("settori_ultimo_ms"), "settori_miglior_giro_ms": g.get("settori_miglior_giro_ms"),
                    "migliore_s1_ms": g.get("migliore_s1_ms"), "migliore_s1s2_ms": g.get("migliore_s1s2_ms"),
                    "penalita": g.get("penalita"), "stato_gara": g.get("stato_fine"), "sotto_gialla": g.get("sotto_gialla"),
                    "bandiera_blu": g.get("bandiera_blu"), "in_garage": g.get("in_garage"), "sosta_stato": g.get("sosta_stato"),
                    "dietro_leader_s": g.get("dietro_leader_s"), "dietro_davanti_s": g.get("dietro_davanti_s"),
                    "stima_giro_s": g.get("stima_giro_s")})
    if s:
        if _S_CACHE[0] is not s or _S_CACHE[2:] != [g.get("bandiera_blu"), g.get("sotto_gialla")]:
            _S_CACHE[:] = [s, _campi_sessione(s, g), g.get("bandiera_blu"), g.get("sotto_gialla")]
        out.update(_S_CACHE[1])
    if cl is not None:
        out["classifica"] = cl
    c[:] = [e, g, s, cl, out]
    return out
