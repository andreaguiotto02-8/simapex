"""Le Mans Ultimate (LMU): lettura dei dati dalla memoria condivisa "LMU_Data" (solo Windows, SOLO LETTURA).

Il gioco (dalla versione 1.2) pubblica da solo i dati in un blocco di memoria chiamato "LMU_Data".
Serve l'interruttore in gioco: Impostazioni > Gameplay > "Enable Plugins" = ON (poi riavviare il gioco).

La disposizione dei dati NON e' indovinata: e' quella del file ufficiale del gioco
(Support\\SharedMemoryInterface\\SharedMemoryInterface.hpp + InternalsPlugin.hpp), trascritta come in
pyLMUSharedMemory di TinyPedal (licenza MIT, https://github.com/TinyPedal/pyLMUSharedMemory).

Regole per non disturbare il gioco:
- la memoria si APRE soltanto (OpenFileMapping), non si crea mai: se il gioco e' chiuso non esiste e basta;
- si legge solo (FILE_MAP_READ) e solo i pochi byte che servono (dati del giocatore, circa 3 KB),
  al massimo 10 volte al secondo (come per ACC): una copia di pochi KB, nessun peso per il gioco;
- nessun blocco/lucchetto del gioco viene toccato.
"""
import ctypes
import functools
import sys
import threading
import time

from . import lmu_estesi

NOME_MEMORIA = "LMU_Data"
PROCESSI = ("le mans ultimate.exe", "lemansultimate.exe")
MAX_AUTO = 104
MAX_PERCORSO = 260
INTERVALLO_PESANTE = 2.0      # b01: gomme/freni/ibrido/danni e meteo/bandiere di sessione... 1 volta ogni 2 secondi (i dati veloci restano a ogni lettura)
INTERVALLO_VELOCI = 0.2       # b04: pedali, ruote fuori, urti... 5 volte al secondo (lettura intera 10 volte: il resto si riusa)
INTERVALLO_CLASSIFICA = 2.0   # b01: tutta la classifica (tempi di tutte le auto) al massimo 1 volta al secondo
INTERVALLO = 0.1          # secondi minimi tra due letture vere (il resto e' copia in cache)

c_d, c_f, c_i, c_u8, c_b, c_ch = ctypes.c_double, ctypes.c_float, ctypes.c_int, ctypes.c_ubyte, ctypes.c_bool, ctypes.c_char


def _s(nome, campi):
    return type(nome, (ctypes.Structure,), {"_pack_": 4, "_fields_": campi})


Vect3 = _s("Vect3", [("x", c_d), ("y", c_d), ("z", c_d)])

Ruota = _s("Ruota", [
    ("mSuspensionDeflection", c_d), ("mRideHeight", c_d), ("mSuspForce", c_d), ("mBrakeTemp", c_d),
    ("mBrakePressure", c_d), ("mRotation", c_d), ("mLateralPatchVel", c_d), ("mLongitudinalPatchVel", c_d),
    ("mLateralGroundVel", c_d), ("mLongitudinalGroundVel", c_d), ("mCamber", c_d), ("mLateralForce", c_d),
    ("mLongitudinalForce", c_d), ("mTireLoad", c_d), ("mGripFract", c_d), ("mPressure", c_d),
    ("mTemperature", c_d * 3), ("mWear", c_d), ("mTerrainName", c_ch * 16), ("mSurfaceType", c_u8),
    ("mFlat", c_b), ("mDetached", c_b), ("mStaticUndeflectedRadius", c_u8), ("mVerticalTireDeflection", c_d),
    ("mWheelYLocation", c_d), ("mToe", c_d), ("mTireCarcassTemperature", c_d), ("mTireInnerLayerTemperature", c_d * 3),
    ("mOptimalTemp", c_f), ("mCompoundIndex", c_u8), ("mCompoundType", c_u8), ("mExpansion", c_u8 * 18)])

Telemetria = _s("Telemetria", [
    ("mID", c_i), ("mDeltaTime", c_d), ("mElapsedTime", c_d), ("mLapNumber", c_i), ("mLapStartET", c_d),
    ("mVehicleName", c_ch * 64), ("mTrackName", c_ch * 64), ("mPos", Vect3), ("mLocalVel", Vect3),
    ("mLocalAccel", Vect3), ("mOri", Vect3 * 3), ("mLocalRot", Vect3), ("mLocalRotAccel", Vect3),
    ("mGear", c_i), ("mEngineRPM", c_d), ("mEngineWaterTemp", c_d), ("mEngineOilTemp", c_d), ("mClutchRPM", c_d),
    ("mUnfilteredThrottle", c_d), ("mUnfilteredBrake", c_d), ("mUnfilteredSteering", c_d), ("mUnfilteredClutch", c_d),
    ("mFilteredThrottle", c_d), ("mFilteredBrake", c_d), ("mFilteredSteering", c_d), ("mFilteredClutch", c_d),
    ("mSteeringShaftTorque", c_d), ("mFront3rdDeflection", c_d), ("mRear3rdDeflection", c_d),
    ("mFrontWingHeight", c_d), ("mFrontRideHeight", c_d), ("mRearRideHeight", c_d), ("mDrag", c_d),
    ("mFrontDownforce", c_d), ("mRearDownforce", c_d), ("mFuel", c_d), ("mEngineMaxRPM", c_d),
    ("mScheduledStops", c_u8), ("mOverheating", c_b), ("mDetached", c_b), ("mHeadlights", c_b),
    ("mDentSeverity", c_u8 * 8), ("mLastImpactET", c_d), ("mLastImpactMagnitude", c_d), ("mLastImpactPos", Vect3),
    ("mEngineTorque", c_d), ("mCurrentSector", c_i), ("mSpeedLimiter", c_u8), ("mMaxGears", c_u8),
    ("mFrontTireCompoundIndex", c_u8), ("mRearTireCompoundIndex", c_u8), ("mFuelCapacity", c_d),
    ("mFrontFlapActivated", c_u8), ("mRearFlapActivated", c_u8), ("mRearFlapLegalStatus", c_u8), ("mIgnitionStarter", c_u8),
    ("mFrontTireCompoundName", c_ch * 18), ("mRearTireCompoundName", c_ch * 18), ("mSpeedLimiterAvailable", c_u8),
    ("mAntiStallActivated", c_u8), ("mUnused", c_u8 * 2), ("mVisualSteeringWheelRange", c_f), ("mRearBrakeBias", c_d),
    ("mTurboBoostPressure", c_d), ("mPhysicsToGraphicsOffset", c_f * 3), ("mPhysicalSteeringWheelRange", c_f),
    ("mDeltaBest", c_d), ("mBatteryChargeFraction", c_d), ("mElectricBoostMotorTorque", c_d),
    ("mElectricBoostMotorRPM", c_d), ("mElectricBoostMotorTemperature", c_d), ("mElectricBoostWaterTemperature", c_d),
    ("mElectricBoostMotorState", c_u8), ("mLapInvalidated", c_b), ("mABSActive", c_b), ("mTCActive", c_b),
    ("mSpeedLimiterActive", c_b), ("mWiperState", c_u8), ("mTC", c_u8), ("mTCMax", c_u8), ("mTCSlip", c_u8),
    ("mTCSlipMax", c_u8), ("mTCCut", c_u8), ("mTCCutMax", c_u8), ("mABS", c_u8), ("mABSMax", c_u8),
    ("mMotorMap", c_u8), ("mMotorMapMax", c_u8), ("mMigration", c_u8), ("mMigrationMax", c_u8),
    ("mFrontAntiSway", c_u8), ("mFrontAntiSwayMax", c_u8), ("mRearAntiSway", c_u8), ("mRearAntiSwayMax", c_u8),
    ("mLiftAndCoastProgress", c_u8), ("mTrackLimitsSteps", c_u8), ("mRegen", c_f), ("mStateOfCharge", c_f),
    ("mVirtualEnergy", c_f), ("mTimeGapCarAhead", c_f), ("mTimeGapCarBehind", c_f), ("mTimeGapPlaceAhead", c_f),
    ("mTimeGapPlaceBehind", c_f), ("mVehicleModel", c_ch * 30), ("mVehicleClass", c_u8), ("mVehicleChampionship", c_u8),
    ("mExpansion", c_u8 * 20), ("mWheels", Ruota * 4)])

AutoClassifica = _s("AutoClassifica", [
    ("mID", c_i), ("mDriverName", c_ch * 32), ("mVehicleName", c_ch * 64), ("mTotalLaps", ctypes.c_short),
    ("mSector", ctypes.c_byte), ("mFinishStatus", ctypes.c_byte), ("mLapDist", c_d), ("mPathLateral", c_d),
    ("mTrackEdge", c_d), ("mBestSector1", c_d), ("mBestSector2", c_d), ("mBestLapTime", c_d), ("mLastSector1", c_d),
    ("mLastSector2", c_d), ("mLastLapTime", c_d), ("mCurSector1", c_d), ("mCurSector2", c_d),
    ("mNumPitstops", ctypes.c_short), ("mNumPenalties", ctypes.c_short), ("mIsPlayer", c_b), ("mControl", ctypes.c_byte),
    ("mInPits", c_b), ("mPlace", c_u8), ("mVehicleClass", c_ch * 32), ("mTimeBehindNext", c_d), ("mLapsBehindNext", c_i),
    ("mTimeBehindLeader", c_d), ("mLapsBehindLeader", c_i), ("mLapStartET", c_d), ("mPos", Vect3), ("mLocalVel", Vect3),
    ("mLocalAccel", Vect3), ("mOri", Vect3 * 3), ("mLocalRot", Vect3), ("mLocalRotAccel", Vect3), ("mHeadlights", c_u8),
    ("mPitState", c_u8), ("mServerScored", c_u8), ("mIndividualPhase", c_u8), ("mQualification", c_i),
    ("mTimeIntoLap", c_d), ("mEstimatedLapTime", c_d), ("mPitGroup", c_ch * 24), ("mFlag", c_u8), ("mUnderYellow", c_b),
    ("mCountLapFlag", c_u8), ("mInGarageStall", c_b), ("mUpgradePack", c_u8 * 16), ("mPitLapDist", c_f),
    ("mBestLapSector1", c_f), ("mBestLapSector2", c_f), ("mSteamID", ctypes.c_ulonglong), ("mVehFilename", c_ch * 32),
    ("mAttackMode", ctypes.c_short), ("mFuelFraction", c_u8), ("mDRSState", c_b), ("mExpansion", c_u8 * 4)])

InfoSessione = _s("InfoSessione", [
    ("mTrackName", c_ch * 64), ("mSession", c_i), ("mCurrentET", c_d), ("mEndET", c_d), ("mMaxLaps", c_i),
    ("mLapDist", c_d), ("mResultsStreamPointer", c_u8 * 8), ("mNumVehicles", c_i), ("mGamePhase", c_u8),
    ("mYellowFlagState", c_ch), ("mSectorFlag", c_u8 * 3), ("mStartLight", c_u8), ("mNumRedLights", c_u8),
    ("mInRealtime", c_b), ("mPlayerName", c_ch * 32), ("mPlrFileName", c_ch * 64), ("mDarkCloud", c_d),
    ("mRaining", c_d), ("mAmbientTemp", c_d), ("mTrackTemp", c_d), ("mWind", Vect3), ("mMinPathWetness", c_d),
    ("mMaxPathWetness", c_d), ("mGameMode", c_u8), ("mIsPasswordProtected", c_b), ("mServerPort", ctypes.c_ushort),
    ("mServerPublicIP", ctypes.c_uint), ("mMaxPlayers", c_i), ("mServerName", c_ch * 32), ("mStartET", c_f),
    ("mAvgPathWetness", c_d), ("mSessionTimeRemaining", c_f), ("mTimeOfDay", c_f), ("mIsFixedSetup", c_b),
    ("mTrackGripLevel", c_u8), ("mCloudCoverage", c_u8), ("mTrackLimitsStepsPerPenalty", c_u8),
    ("mTrackLimitsStepsPerPoint", c_u8), ("mExpansion", c_u8 * 187), ("mVehiclePointer", c_u8 * 8)])

StatoApp = _s("StatoApp", [
    ("mAppWindow", ctypes.c_ulonglong), ("mWidth", ctypes.c_uint), ("mHeight", ctypes.c_uint),
    ("mRefreshRate", ctypes.c_uint), ("mWindowed", ctypes.c_uint), ("mOptionsLocation", c_u8),
    ("mOptionsPage", c_ch * 31), ("mExpansion", c_u8 * 204)])

Eventi = _s("Eventi", [(n, ctypes.c_uint) for n in (
    "SME_ENTER", "SME_EXIT", "SME_STARTUP", "SME_SHUTDOWN", "SME_LOAD", "SME_UNLOAD", "SME_START_SESSION",
    "SME_END_SESSION", "SME_ENTER_REALTIME", "SME_EXIT_REALTIME", "SME_UPDATE_SCORING", "SME_UPDATE_TELEMETRY",
    "SME_INIT_APPLICATION", "SME_UNINIT_APPLICATION", "SME_SET_ENVIRONMENT", "SME_FFB")])

Generale = _s("Generale", [("events", Eventi), ("gameVersion", c_i), ("FFBTorque", c_f), ("appInfo", StatoApp)])
Percorsi = _s("Percorsi", [(n, c_ch * MAX_PERCORSO) for n in
                           ("userData", "customVariables", "stewardResults", "playerProfile", "pluginsFolder")])
DatiClassifica = _s("DatiClassifica", [("scoringInfo", InfoSessione), ("scoringStreamSize", c_u8 * 12),
                                       ("vehScoringInfo", AutoClassifica * MAX_AUTO), ("scoringStream", c_ch * 65536)])
DatiTelemetria = _s("DatiTelemetria", [("activeVehicles", c_u8), ("playerVehicleIdx", c_u8), ("playerHasVehicle", c_b),
                                       ("telemInfo", Telemetria * MAX_AUTO)])
Memoria = _s("Memoria", [("generic", Generale), ("paths", Percorsi), ("scoring", DatiClassifica),
                         ("telemetry", DatiTelemetria)])

# posizioni (in byte) dei pezzi che servono, calcolate dalla disposizione ufficiale
OFF_GEN = Memoria.generic.offset
OFF_SESS = Memoria.scoring.offset + DatiClassifica.scoringInfo.offset
OFF_AUTO = Memoria.scoring.offset + DatiClassifica.vehScoringInfo.offset
OFF_TEL = Memoria.telemetry.offset
OFF_TEL_AUTO = OFF_TEL + DatiTelemetria.telemInfo.offset
GRANDEZZA = ctypes.sizeof(Memoria)

SESSIONI = {0: "Prove libere (test)", 9: "Warmup"}
SESSIONI.update({i: "Prove libere" for i in range(1, 5)})
SESSIONI.update({i: "Qualifica" for i in range(5, 9)})
SESSIONI.update({i: "Gara" for i in range(10, 14)})


def _txt(b):
    try:
        return bytes(b).split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    except Exception:
        return ""


def _temp_gomma(kelvin):
    """Media delle 3 letture (gradi Kelvin) in gradi C. Letture impossibili (gomma non letta = -273, o sopra 160) -> None:
    il 10/12 l'ingegnere ha detto «gomme a 194 gradi» per un valore sballato."""
    c = _num(sum(kelvin) / 3 - 273.15, 1)
    return c if c is not None and -10 < c < 160 else None


def _temp_carcassa(kelvin):
    """Temperatura della carcassa (un solo valore, Kelvin) in gradi C: è quella che Otto vede nel gioco (70-75), non la superficie
    (50-65, che sembrava «gomme fredde»). Lettura impossibile -> None."""
    try:
        c = _num(float(kelvin) - 273.15, 1)
    except (TypeError, ValueError):
        return None
    return c if c is not None and -10 < c < 160 else None


def _num(x, cifre=3):
    try:
        x = float(x)
        if x != x or x in (float("inf"), float("-inf")):   # NaN o infinito: il gioco a volte li manda
            return None
        return round(x, cifre)
    except Exception:
        return None


def _tempo(x):
    v = _num(x)
    return v if v is not None and 0 < v < 3600 else None


def decodifica(leggi, riga_nota=None, classifica_piena=False, pesante_vecchio=None, sess_vecchia=None, estesi_pronti=None, giocatore_pronto=None):
    """Trasforma i byte in dati semplici. `leggi(posizione, quanti)` restituisce bytes.
    Separata dalla lettura vera per poterla provare senza il gioco.
    `riga_nota`: riga della classifica del giocatore trovata la volta prima (si legge solo quella).
    `classifica_piena`: b01, leggere TUTTE le righe della classifica (tempi e distacchi di tutte le auto): lo fa il lettore al massimo 1 volta al secondo.
    `pesante_vecchio`: parte lenta dei dati dell'auto (gomme, freni, ibrido...) letta pochi decimi fa: si riusa (vedi LettoreLMU)."""
    gen = Generale.from_buffer_copy(leggi(OFF_GEN, ctypes.sizeof(Generale)))
    ses = InfoSessione.from_buffer_copy(leggi(OFF_SESS, ctypes.sizeof(InfoSessione)))
    tel_testa = leggi(OFF_TEL, 3)
    n_tel, idx, ha_auto = tel_testa[0], tel_testa[1], bool(tel_testa[2])
    d = {"gioco": "Le Mans Ultimate", "versione_gioco": gen.gameVersion, "collegato": False,
         "in_pista": False, "pista": _txt(ses.mTrackName), "sessione": SESSIONI.get(ses.mSession, ""),
         "fase": ses.mGamePhase, "auto_in_pista": max(0, min(ses.mNumVehicles, MAX_AUTO)),
         "pioggia": _num(ses.mRaining, 2), "temp_aria": _num(ses.mAmbientTemp, 1), "temp_pista": _num(ses.mTrackTemp, 1),
         "tempo_rimasto": _num(ses.mSessionTimeRemaining, 0), "tempo_sessione": _num(ses.mCurrentET, 0),
         "sess_estesa": sess_vecchia if sess_vecchia is not None else lmu_estesi.sessione(ses)}
    if not ha_auto or idx >= MAX_AUTO:
        d["collegato"] = bool(d["pista"]) or gen.gameVersion > 0
        return d
    t = Telemetria.from_buffer_copy(leggi(OFF_TEL_AUTO + idx * ctypes.sizeof(Telemetria), ctypes.sizeof(Telemetria)))
    v = t.mLocalVel
    vel = _num(((v.x ** 2 + v.y ** 2 + v.z ** 2) ** 0.5) * 3.6, 1)
    d.update({
        "collegato": True, "in_pista": True,
        "auto": _txt(t.mVehicleModel) or _txt(t.mVehicleName), "nome_auto": _txt(t.mVehicleName),
        "pista": _txt(t.mTrackName) or d["pista"],
        "velocita": vel, "marcia": t.mGear, "giri_motore": _num(t.mEngineRPM, 0), "giri_max": _num(t.mEngineMaxRPM, 0),
        "giro": t.mLapNumber, "benzina": _num(t.mFuel, 2), "serbatoio": _num(t.mFuelCapacity, 1),
        "energia_virtuale": _num(t.mVirtualEnergy * 100 if t.mVirtualEnergy == t.mVirtualEnergy else None, 1),
        "imbardata": _num(t.mLocalRot.y, 4), "alt_terra": [_num(t.mFrontRideHeight, 4), _num(t.mRearRideHeight, 4)],
        "cartella_utente": _txt(leggi(Memoria.paths.offset, MAX_PERCORSO)),
        "gas": _num(t.mFilteredThrottle, 2), "freno": _num(t.mFilteredBrake, 2),
        "reg": {"tc": (t.mTC, t.mTCMax), "tc_slip": (t.mTCSlip, t.mTCSlipMax), "tc_cut": (t.mTCCut, t.mTCCutMax), "abs": (t.mABS, t.mABSMax),
                "mappa": (t.mMotorMap, t.mMotorMapMax), "migrazione": (t.mMigration, t.mMigrationMax),
                "barra_ant": (t.mFrontAntiSway, t.mFrontAntiSwayMax), "barra_post": (t.mRearAntiSway, t.mRearAntiSwayMax)},
        "tc": t.mTC, "abs": t.mABS, "mappa": t.mMotorMap, "ripartizione_freno": _num((1 - t.mRearBrakeBias) * 100, 1),
        "gap_davanti": _num(t.mTimeGapCarAhead, 2), "gap_dietro": _num(t.mTimeGapCarBehind, 2),
        "giro_annullato": bool(t.mLapInvalidated), "delta_migliore": _num(t.mDeltaBest),
        "gomme": [{"pressione": _num(w.mPressure, 1), "temp": _temp_carcassa(w.mTireCarcassTemperature), "temp_sup": _temp_gomma(w.mTemperature),
                   "usura": _num((1 - w.mWear) * 100 if w.mWear <= 1 else None, 1), "freno": _num(w.mBrakeTemp, 0)}
                  for w in t.mWheels],
        "mescola": _txt(t.mFrontTireCompoundName),
        # dati in piu' per il cruscotto comune (vedi comune())
        "sterzo": _num(t.mFilteredSteering, 3), "rot_ruote": [_num(abs(w.mRotation), 2) for w in t.mWheels],
        "pos": [_num(t.mPos.x, 1), _num(t.mPos.y, 1), _num(t.mPos.z, 1)],
        "tempo_giro_s": _num(t.mElapsedTime - t.mLapStartET, 3), "inizio_giro_et": _num(t.mLapStartET, 3), "lunghezza_pista": _num(ses.mLapDist, 1),
        "in_tempo_reale": bool(ses.mInRealtime), "sessione_n": ses.mSession,
        "giri_sessione": ses.mMaxLaps if 0 < ses.mMaxLaps < 500 else None,
        "estesi": estesi_pronti if estesi_pronti is not None else lmu_estesi.auto(t, gen, pesante_vecchio), "tempo_et": _num(t.mElapsedTime, 2)})
    # classifica: cerca la riga del giocatore (stesso mID; in riserva quella con mIsPlayer)
    dim = ctypes.sizeof(AutoClassifica)
    n = d["auto_in_pista"]
    if n:
        mia, riga = None, None
        if classifica_piena:
            # b01: tutte le righe in una sola copia (al massimo una volta al secondo); la riga del giocatore si trova qui
            righe = leggi(OFF_AUTO, dim * n)
            tutte = []
            for i in range(n):
                a = AutoClassifica.from_buffer_copy(righe, i * dim)
                tutte.append(lmu_estesi.riga_classifica(a))
                if a.mID == t.mID or (mia is None and a.mIsPlayer):
                    if mia is None or a.mID == t.mID:
                        mia, riga = a, i
            tutte.sort(key=lambda r: (r["posizione"] is None, r["posizione"] or 0))
            d["classifica"] = tutte
        elif riga_nota is not None and 0 <= riga_nota < n:    # di solito basta rileggere la stessa riga
            a = AutoClassifica.from_buffer_copy(leggi(OFF_AUTO + riga_nota * dim, dim))
            if a.mID == t.mID:
                mia, riga = a, riga_nota
        if mia is None and not classifica_piena:
            righe = leggi(OFF_AUTO, dim * n)
            for i in range(n):
                a = AutoClassifica.from_buffer_copy(righe, i * dim)
                if a.mID == t.mID or (mia is None and a.mIsPlayer):
                    mia, riga = a, i
                    if a.mID == t.mID:
                        break
        if mia is not None:
            d.update({"posizione": mia.mPlace, "giri_fatti": mia.mTotalLaps, "ultimo_giro": _tempo(mia.mLastLapTime),
                      "miglior_giro": _tempo(mia.mBestLapTime), "ai_box": bool(mia.mInPits), "soste": mia.mNumPitstops,
                      "pilota": _txt(mia.mDriverName), "classe": _txt(mia.mVehicleClass),
                      "dist_giro": _num(mia.mLapDist, 1), "_riga": riga,
                      "giocatore": giocatore_pronto[1] if giocatore_pronto is not None and giocatore_pronto[0] == (mia.mTotalLaps, mia.mSector)
                      else lmu_estesi.giocatore(mia),
                      "_gk": (mia.mTotalLaps, mia.mSector)})
    return d


KPA_PSI = 0.1450377


@functools.lru_cache(maxsize=256)       # b04: si chiama a ogni lettura con gli stessi nomi: il risultato non cambia
def nome_chiave(testo):
    """'Ferrari 499P' -> 'ferrari_499p' (per nomi di file e confronti)."""
    s = "".join(ch.lower() if ch.isalnum() else "_" for ch in (testo or ""))
    return "_".join(p for p in s.split("_") if p)[:60]


def regolazioni_auto(reg, freno_davanti=None):
    """q28: cosa si puo' cambiare DA DENTRO l'auto, letto dal gioco (massimo 0 = l'auto non ha quella regolazione).
    {nome: {"v": valore ora, "max": massimo}}; la ripartizione freni c'e' su ogni auto (percentuale davanti)."""
    out = {}
    for k, (v, m) in (reg or {}).items():
        if m and 0 < m < 100:
            out[k] = {"v": int(v), "max": int(m)}
    if freno_davanti is not None and 20 < freno_davanti < 90:
        out["ripartizione"] = {"v": freno_davanti, "max": None}
    return out


def tipo_comune(n):
    """Sessione LMU (0-13) -> codice comune di Simapex: 0 prove, 1 qualifica, 2 gara (come ACC)."""
    if n is None:
        return None
    return 2 if 10 <= n <= 13 else 1 if 5 <= n <= 8 else 0


def _ms(sec):
    return int(round(sec * 1000)) if sec else 0


def comune(d):
    """Dati LMU nello stesso formato di ACC/F1, cosi' Guida, Sessioni, mappa, delta e ingegnere funzionano da soli.
    Auto e pista hanno il prefisso 'lmu_': non si mescolano mai con i dati di ACC (stessi nomi di piste)."""
    if not d.get("in_pista"):
        return {"collegato": False}
    from .telemetria import formatta_tempo
    g = d.get("gomme") or []
    m = d.get("marcia")
    lung, dist = d.get("lunghezza_pista") or 0, d.get("dist_giro")
    tr = d.get("tempo_rimasto")
    out = {
        "collegato": True, "gioco": "Le Mans Ultimate",
        "stato_codice": 2 if d.get("in_tempo_reale") else 3, "stato_gioco": "in pista" if d.get("in_tempo_reale") else "pausa",
        "auto": "lmu_" + (nome_chiave(d.get("auto")) or "auto"), "nome_auto": d.get("nome_auto") or d.get("auto"),
        "pista": "lmu_" + (nome_chiave(d.get("pista")) or "pista"), "nome_pista": d.get("pista"),
        "sessione": tipo_comune(d.get("sessione_n")), "tipo_sessione": d.get("sessione"),
        "velocita": d.get("velocita") or 0.0, "marcia": "R" if m == -1 else "N" if not m else str(m),
        "giri_motore": int(d.get("giri_motore") or 0), "giri_motore_max": d.get("giri_max"),
        "acceleratore": d.get("gas") or 0.0, "freno": d.get("freno") or 0.0, "sterzo": d.get("sterzo") or 0.0,
        "carburante": d.get("benzina"), "serbatoio": d.get("serbatoio"), "energia_virtuale": d.get("energia_virtuale"),
        "pressioni": [round((x.get("pressione") or 0) * KPA_PSI, 1) for x in g],
        "pressioni_kpa": [x.get("pressione") for x in g],
        "temp_gomme": [x.get("temp") or 0.0 for x in g], "temp_gomme_sup": [x.get("temp_sup") or 0.0 for x in g], "temp_freni": [x.get("freno") or 0 for x in g],
        "usura_gomme": [x.get("usura") for x in g], "mescola": d.get("mescola"),
        "vel_ruote": [abs(x) for x in d["rot_ruote"]] if d.get("rot_ruote") and None not in d["rot_ruote"] else None, "tc": d.get("tc"), "abs_livello": d.get("abs"), "mappa_motore": d.get("mappa"),
        "ripartizione_freno": d.get("ripartizione_freno"),
        "giri_completati": d.get("giri_fatti") or 0, "posizione": d.get("posizione") or 0,
        "giro_corrente_ms": _ms(d.get("tempo_giro_s") if (d.get("tempo_giro_s") or 0) > 0 else 0),
        "ultimo_giro_ms": _ms(d.get("ultimo_giro")), "miglior_giro_ms": _ms(d.get("miglior_giro")),
        "in_box": bool(d.get("ai_box")), "giro_valido": not d.get("giro_annullato"),
        "temp_aria": d.get("temp_aria"), "temp_asfalto": d.get("temp_pista"), "pioggia": d.get("pioggia"),
        "auto_in_pista": d.get("auto_in_pista"), "classe": d.get("classe"),
        "imbardata": d.get("imbardata"), "alt_terra": d.get("alt_terra"), "cartella_utente": d.get("cartella_utente"),
    }
    if d.get("ultimo_giro_perso"):
        out["ultimo_giro_perso"] = True       # k01: tempo ricavato dall'orologio, il gioco aveva annullato il giro
    out["ultimo_giro"] = formatta_tempo(out["ultimo_giro_ms"])
    out["miglior_giro"] = formatta_tempo(out["miglior_giro_ms"])
    for k, nome in (("gap_davanti", "gap_lmu_davanti_ms"), ("gap_dietro", "gap_lmu_dietro_ms")):
        if d.get(k) and 0 < abs(d[k]) < 600:
            out[nome] = _ms(abs(d[k]))
    if lung and lung > 100:
        out["lunghezza_m"] = round(lung)
    if lung and dist is not None and lung > 100:
        out["pos_norm"] = round(min(1.0, max(0.0, dist / lung)), 5)
    p = d.get("pos")
    if p and None not in p:
        out["coordinate"] = p
    if tr is not None and 0 < tr < 86400:
        out["tempo_rimasto_s"] = int(tr)
    if d.get("giri_sessione"):
        out["giri_totali"] = d["giri_sessione"]
    out["regolazioni"] = regolazioni_auto(d.get("reg"), d.get("ripartizione_freno"))
    out["fase"] = d.get("fase")
    out.update(lmu_estesi.comune_esteso(d))     # b01: tutti gli altri campi (vedi CAMPI-COMUNI.md)
    ts = d.get("tempo_sessione")
    if ts is not None and 0 <= ts < 86400:
        out["tempo_sessione_s"] = int(ts)
    if ts is not None and -900 < ts < 0 and d.get("fase") is not None and d["fase"] <= 4:
        out["tempo_alla_partenza_s"] = int(-ts)      # q28: da verificare col gioco vero (il tempo della sessione e' negativo prima del via)
    return out


def controlla(d):
    """Prove di buon senso sui dati letti: se falliscono la disposizione del gioco e' cambiata (nuova versione)."""
    if not d.get("in_pista"):
        return []
    dubbi = []
    if d.get("velocita") is None or not 0 <= d["velocita"] < 450:
        dubbi.append("velocita")
    if not -1 <= int(d.get("marcia") or 0) <= 10:
        dubbi.append("marcia")
    if d.get("giri_motore") is None or not 0 <= d["giri_motore"] < 25000:
        dubbi.append("giri_motore")
    if d.get("benzina") is None or not 0 <= d["benzina"] <= max(200, d.get("serbatoio") or 0):
        dubbi.append("benzina")
    if not d.get("auto") or not d.get("pista"):
        dubbi.append("nomi")
    return dubbi


class RecuperoGiro:
    """k01: in qualifica (e a volte in gara) Le Mans Ultimate cancella il tempo di un giro con limiti pista superati o interrotto:
    il contatore dei giri sale ma «ultimo giro» resta vuoto, e Simapex non vedeva nessun giro (Monza 27/12: 8 giri, nessun tempo).
    Qui il tempo si ricava dall'orologio del gioco (inizio del giro nuovo meno inizio del giro prima): solo se il giro e' stato
    guidato di fila (mai ai box o in garage, un solo giro in piu', durata possibile per la pista). Il giro e' marcato
    «ultimo_giro_perso»: il gioco lo ha annullato, quindi resta «sporco» e non diventa mai il migliore.
    Se il gioco il tempo lo da', non cambia niente."""
    MIN_MS_PER_M = 9.0        # sotto 9 ms al metro (400 km/h di media) un «giro» non e' un giro intero

    def __init__(self):
        self.chiave = None        # (auto, pista, sessione) del giro in corso
        self.n = None             # giri fatti all'ultima lettura
        self.inizio = None        # inizio (secondi di gioco) del giro in corso
        self.box = False          # visto ai box o in garage durante il giro in corso
        self.perso = None         # (n, secondi) del giro appena chiuso senza tempo dal gioco

    def applica(self, d):
        n, inizio = d.get("giri_fatti"), d.get("inizio_giro_et")
        if not d.get("in_pista") or n is None or inizio is None:
            return d
        chiave = (d.get("auto"), d.get("pista"), d.get("sessione_n"))
        if chiave != self.chiave or self.n is None or n < self.n or n > self.n + 1 or inizio < (self.inizio or 0):
            self.chiave, self.perso = chiave, None
            self.n, self.inizio, self.box = n, inizio, bool(d.get("ai_box"))
            return d
        if n == self.n + 1:
            self.perso = None
            if not d.get("ultimo_giro") and not self.box and self.inizio is not None:
                durata = inizio - self.inizio
                lung = d.get("lunghezza_pista") or 0
                if 30 < durata < 3600 and (not lung or durata * 1000.0 >= lung * self.MIN_MS_PER_M):
                    self.perso = (n, round(durata, 3))
            self.n, self.inizio, self.box = n, inizio, False
        if d.get("ai_box") or ((d.get("giocatore") or {}).get("in_garage")):
            self.box = True
        if self.perso and self.perso[0] == n and not d.get("ultimo_giro"):
            d["ultimo_giro"] = self.perso[1]
            d["ultimo_giro_perso"] = True
        return d


class LettoreLMU:
    def __init__(self, log=None):
        self.log = log or (lambda m: None)
        self._h = None
        self._ind = None
        self._dim = 0
        self.errore = None
        self.ultimo = 0.0
        self._cache = None
        self._riga = None
        self._classifica = None          # b01: ultima classifica completa (si rilegge al massimo 1 volta al secondo)
        self._t_classifica = 0.0
        self._pesante, self._t_pesante = None, 0.0
        self._sess_estesa = None
        self._gk, self._g = None, None
        self._recupero = RecuperoGiro()
        self._estesi, self._t_estesi = None, 0.0     # b04: dati dell'auto riusati per 0,2 s
        self._lucchetto = threading.RLock()   # mai leggere mentre un altro thread chiude la memoria

    # --- apertura in sola lettura (mai creare la memoria: se il gioco e' chiuso non esiste) ---
    def apri(self):
        if not sys.platform.startswith("win"):
            self.errore = "solo Windows"
            return False
        if self._ind:
            return True
        try:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenFileMappingW.restype = ctypes.c_void_p
            k.OpenFileMappingW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
            k.MapViewOfFile.restype = ctypes.c_void_p
            k.MapViewOfFile.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_size_t]
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            FILE_MAP_READ = 0x0004
            h = k.OpenFileMappingW(FILE_MAP_READ, 0, NOME_MEMORIA)
            if not h:
                self.errore = "memoria LMU assente (gioco chiuso o Enable Plugins spento)"
                return False
            ind = k.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
            if not ind:
                k.CloseHandle(h)
                self.errore = "memoria LMU non leggibile (%d)" % ctypes.get_last_error()
                return False

            class MBI(ctypes.Structure):
                _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                            ("AllocationProtect", ctypes.c_uint32), ("PartitionId", ctypes.c_uint16),
                            ("RegionSize", ctypes.c_size_t), ("State", ctypes.c_uint32),
                            ("Protect", ctypes.c_uint32), ("Type", ctypes.c_uint32)]
            mbi = MBI()
            k.VirtualQuery.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
            k.VirtualQuery.restype = ctypes.c_size_t
            dim = mbi.RegionSize if k.VirtualQuery(ctypes.c_void_p(ind), ctypes.byref(mbi), ctypes.sizeof(mbi)) else 0
            self._k, self._h, self._ind, self._dim = k, h, ind, dim
            if dim and dim < GRANDEZZA:
                self.errore = "versione_diversa"
                self.log("LMU: memoria piu' piccola del previsto (%d < %d): versione del gioco diversa" % (dim, GRANDEZZA))
            else:
                self.errore = None
            return True
        except Exception as e:
            self.errore = "memoria LMU non trovata (%s)" % e
            return False

    def chiudi(self):
        with self._lucchetto:
            self._chiudi()

    def _chiudi(self):
        try:
            if self._ind:
                self._k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
                self._k.UnmapViewOfFile(ctypes.c_void_p(self._ind))
            if self._h:
                self._k.CloseHandle(self._h)
        except Exception:
            pass
        self._h = self._ind = None
        self._dim = 0
        self._cache = None
        self._classifica, self._t_classifica = None, 0.0
        self._pesante = None

    def _leggi(self, pos, quanti):
        if self._dim and pos + quanti > self._dim:
            raise ValueError("fuori dalla memoria del gioco")
        return ctypes.string_at(self._ind + pos, quanti)

    def problema(self):
        """Frase semplice per Otto se LMU e' aperto ma non manda dati (None se va tutto bene)."""
        if self.errore == "versione_diversa":
            return ("Le Mans Ultimate si e' aggiornato e i dati sono cambiati: Simapex per ora non li legge. "
                    "Non devi fare niente, verra' sistemato.")
        if self._ind or not self.errore:
            return None
        return ("Le Mans Ultimate non sta mandando dati a Simapex. In gioco vai su Impostazioni > Gameplay, "
                "metti \"Enable Plugins\" su ON e riavvia il gioco.")

    def stato(self):
        """Dati del giocatore. Al massimo una lettura vera ogni decimo di secondo (pochi KB): per il gioco il costo e' nullo."""
        with self._lucchetto:
            return self._stato()

    def _stato(self):
        ora = time.time()
        if self._cache is not None and ora - self.ultimo < INTERVALLO:
            return self._cache
        base = {"gioco": "Le Mans Ultimate", "collegato": False, "mappa_trovata": False}
        if not self.apri() or self.errore == "versione_diversa":
            base["mappa_trovata"] = bool(self._ind)
            base["problema"] = self.problema()
            self._cache, self.ultimo = base, ora
            return base
        try:
            piena = ora - self._t_classifica >= INTERVALLO_CLASSIFICA
            vecchio = self._pesante if self._pesante is not None and ora - self._t_pesante < INTERVALLO_PESANTE else None
            sess_v = self._sess_estesa if self._sess_estesa is not None and ora - self._t_pesante < INTERVALLO_PESANTE else None
            pronti = self._estesi if vecchio is not None and self._estesi is not None and ora - self._t_estesi < INTERVALLO_VELOCI else None
            d = decodifica(self._leggi, self._riga, piena, vecchio, sess_v, pronti, (self._gk, self._g) if pronti is not None else None)
            gk = d.pop("_gk", None)
            if gk is not None:
                self._gk, self._g = gk, d.get("giocatore")      # b04: la classifica del giocatore si riusa finche' non cambia giro o settore
            if "estesi" in d and pronti is None:
                self._estesi, self._t_estesi = d["estesi"], ora
            if sess_v is None:
                self._sess_estesa = d["sess_estesa"]
                if "estesi" not in d:
                    self._t_pesante = ora
            if "estesi" in d and vecchio is None:
                self._pesante, self._t_pesante = d["estesi"], ora
            self._riga = d.pop("_riga", None)
            if "classifica" in d:
                self._classifica, self._t_classifica = d["classifica"], ora
            elif self._classifica is not None and d.get("in_pista"):
                d["classifica"] = self._classifica
            d["mappa_trovata"] = True
            self._recupero.applica(d)
            d["dubbi"] = controlla(d)
        except Exception as e:
            self.log("LMU: lettura non riuscita (%s)" % e)
            self._chiudi()         # il gioco potrebbe essersi chiuso: si riapre al prossimo giro
            base["problema"] = None
            d = base
        self._cache, self.ultimo = d, ora
        return d

    def diag(self):
        return {"errore": self.errore, "dimensione": self._dim, "attesa": GRANDEZZA, "aperta": bool(self._ind)}
