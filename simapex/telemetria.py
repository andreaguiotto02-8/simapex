# -*- coding: utf-8 -*-
"""Lettura della telemetria di ACC (memoria condivisa, solo lettura)."""
import struct
import sys
import time

from . import acc_estesi

NOMI_PAGINE = {
    "physics": "Local\\acpmf_physics",
    "graphics": "Local\\acpmf_graphics",
    "static": "Local\\acpmf_static",
}
BYTE_LETTI = 512
# b02: pagine INTERE (documento ufficiale ACC 1.8.12): physics 800, graphics 1588, static 820 byte.
# La vista della memoria e' sempre arrotondata a 4096 byte: leggere queste lunghezze non esce mai dalla pagina.
BYTE_PAGINA = {"physics": acc_estesi.N_FIS, "graphics": acc_estesi.N_GRA, "static": acc_estesi.N_STA}
INTERVALLO_STATICA = 5.0     # la pagina static non cambia mai durante la sessione: si rilegge ogni 5 secondi
STATI = {0: "spento", 1: "replay", 2: "in pista", 3: "pausa"}


def leggi_pagina_windows(nome):
    """Apre la pagina SOLO se esiste già (non la crea mai), la copia e la chiude.
    Restituisce i byte oppure None se ACC non è in esecuzione."""
    if not sys.platform.startswith("win"):
        return None
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.OpenFileMappingW.restype = wintypes.HANDLE
    k.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
    k.MapViewOfFile.restype = ctypes.c_void_p
    k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    FILE_MAP_READ = 0x0004
    h = k.OpenFileMappingW(FILE_MAP_READ, False, NOMI_PAGINE[nome])
    if not h:
        return None
    try:
        p = k.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
        if not p:
            return None
        try:
            return ctypes.string_at(p, BYTE_PAGINA.get(nome, BYTE_LETTI))
        finally:
            k.UnmapViewOfFile(p)
    finally:
        k.CloseHandle(h)


def _testo(b, inizio, n_car):
    raw = b[inizio:inizio + n_car * 2]
    try:
        return raw.decode("utf-16-le", errors="ignore").split("\x00")[0].strip()
    except Exception:
        return ""


def _f(b, off):
    return struct.unpack_from("<f", b, off)[0]


def _i(b, off):
    return struct.unpack_from("<i", b, off)[0]


def _4f(b, off):
    return list(struct.unpack_from("<4f", b, off))


def formatta_tempo(ms):
    if ms is None or ms <= 0 or ms > 36000000:
        return ""
    m, resto = divmod(int(ms), 60000)
    return "%d:%06.3f" % (m, resto / 1000.0)


def decodifica_physics(b):
    marcia = _i(b, 16)
    out = {
        "acceleratore": round(_f(b, 4), 3),
        "freno": round(_f(b, 8), 3),
        "carburante": round(_f(b, 12), 2),
        "marcia": "R" if marcia == 0 else "N" if marcia == 1 else str(marcia - 1),
        "giri_motore": _i(b, 20),
        "sterzo": round(_f(b, 24), 3),
        "velocita": round(_f(b, 28), 1),
        "pressioni": [round(x, 1) for x in _4f(b, 88)],       # psi: AS, AD, PS, PD
        "temp_gomme": [round(x, 1) for x in _4f(b, 152)],     # gradi C
    }
    if len(b) >= 416:  # letture aggiuntive (offset da verificare con guida reale)
        out["vel_ruote"] = [round(x, 2) for x in _4f(b, 104)]   # rad/s
        out["vettore_vel"] = [round(_f(b, 32), 2), round(_f(b, 40), 2)]   # velocità nel mondo (x, z) in m/s
        out["abs"] = round(_f(b, 252), 2)
        danni = [_f(b, 224 + 4 * i) for i in range(5)]       # carrozzeria: davanti, dietro, sx, dx, centro (da verificare)
        if all(0 <= x < 10000 for x in danni):
            out["danni"] = [round(x, 1) for x in danni]
        out["alt_terra"] = [round(_f(b, 268), 4), round(_f(b, 272), 4)]   # metri: davanti, dietro
        out["imbardata"] = round(_f(b, 300), 4)    # rotazione dell'auto, rad/s
        out["temp_aria"] = round(_f(b, 288), 1)
        out["temp_asfalto"] = round(_f(b, 292), 1)
        out["temp_freni"] = [round(x, 0) for x in _4f(b, 348)]
        zone = {"interna": [round(x, 1) for x in _4f(b, 368)],
                "centro": [round(x, 1) for x in _4f(b, 384)],
                "esterna": [round(x, 1) for x in _4f(b, 400)]}
        if any(v > 0 for riga in zone.values() for v in riga):  # ACC spesso lascia queste zone a zero
            out["temp_zone"] = zone
    return out


def decodifica_graphics(b):
    ultimo, migliore = _i(b, 144), _i(b, 148)
    out = _decodifica_graphics_base(b, ultimo, migliore)
    if len(b) >= 1220:  # posizione sul giro e coordinate dell'auto (offset da verificare con guida reale)
        out["pos_norm"] = round(_f(b, 248), 5)
        # ai box = nel box di servizio (160) oppure nella corsia box (1236, aggiunto come riserva)
        out["in_box"] = bool(_i(b, 160)) or bool(_i(b, 1236))
        if len(b) >= 1412:
            out["giro_valido"] = bool(_i(b, 1408))   # ACC: 0 se hai tagliato/sei uscito dai limiti pista (offset da verificare)
        tl = _f(b, 152)          # tempo rimasto nella sessione, in ms (offset da verificare con guida reale)
        if 0 < tl < 86400000:
            out["tempo_rimasto_s"] = round(tl / 1000.0)
        if len(b) >= 1288:       # regolazioni dal volante (offset da verificare con guida reale)
            tc, mappa, abs_, cons = _i(b, 1268), _i(b, 1276), _i(b, 1280), _f(b, 1284)
            if 0 <= tc <= 20 and 0 <= abs_ <= 20 and 0 <= mappa <= 20:
                out["tc"], out["abs_livello"], out["mappa_motore"] = tc, abs_, mappa + 1
            if 0.3 < cons < 20:
                out["consumo_gioco"] = round(cons, 2)
        nl = _i(b, 172)          # giri totali della sessione (0 se a tempo)
        if 0 < nl < 500:
            out["giri_totali"] = nl
        ids = list(struct.unpack_from("<60i", b, 976))
        mio = _i(b, 1216)
        idx = ids.index(mio) if mio in ids else 0
        out["coordinate"] = [round(x, 1) for x in struct.unpack_from("<3f", b, 256 + idx * 12)]
        n = max(0, min(60, _i(b, 252)))
        out["_altri"] = [[round(x, 1), round(z, 1)] for k in range(n) if k != idx
                         for x, _y, z in [struct.unpack_from("<3f", b, 256 + k * 12)]]
    return out


def calcola_vicini(coord, vel, altri, raggio=25.0):
    """Macchine vicine rispetto alla mia: lon = metri davanti (+) o dietro (-), lat = metri a destra (+) o sinistra (-).
    La direzione di marcia si ricava dalla velocità; serve almeno 5 m/s. (Il verso destra/sinistra si può invertire in Simapex.)"""
    if not coord or not vel or not altri:
        return []
    vx, vz = vel[0], vel[1]
    v = (vx * vx + vz * vz) ** 0.5
    if v < 5.0:
        return []
    fx, fz = vx / v, vz / v
    out = []
    for x, z in altri:
        dx, dz = x - coord[0], z - coord[2]
        lon, lat = dx * fx + dz * fz, dx * fz - dz * fx
        if abs(lon) <= raggio and abs(lat) <= raggio:
            out.append({"lon": round(lon, 1), "lat": round(lat, 1)})
    out.sort(key=lambda c: abs(c["lon"]) + abs(c["lat"]))
    return out[:6]


def _decodifica_graphics_base(b, ultimo, migliore):
    return {
        "stato_codice": _i(b, 4),
        "stato_gioco": STATI.get(_i(b, 4), "?"),
        "sessione": _i(b, 8),
        "giri_completati": _i(b, 132),
        "giro_corrente_ms": _i(b, 140),
        "posizione": _i(b, 136),
        "ultimo_giro_ms": ultimo,
        "miglior_giro_ms": migliore,
        "ultimo_giro": formatta_tempo(ultimo),
        "miglior_giro": formatta_tempo(migliore),
    }


def decodifica_static(b):
    return {"auto": _testo(b, 68, 33), "pista": _testo(b, 134, 33)}


class Lettore:
    def __init__(self, leggi_pagina=None):
        self._leggi = leggi_pagina or leggi_pagina_windows
        self._traccia = acc_estesi.Tracciatore()
        self._statica, self._t_statica = None, 0.0

    def stato(self):
        out = {"collegato": False}
        try:
            fisica = self._leggi("physics")
            if not fisica or len(fisica) < 168:
                return out
            out["collegato"] = True
            out["pacchetto"] = _i(fisica, 0)  # cambia di continuo solo se ACC sta davvero girando
            out.update(decodifica_physics(fisica))
            grafica = self._leggi("graphics")
            if grafica and len(grafica) >= 152:
                out.update(decodifica_graphics(grafica))
            if out.get("_altri") is not None:
                out["vicini"] = calcola_vicini(out.get("coordinate"), out.get("vettore_vel"), out.pop("_altri"))
            ora = time.monotonic()
            if self._statica is None or ora - self._t_statica >= INTERVALLO_STATICA:
                self._statica, self._t_statica = self._leggi("static"), ora
            statica = self._statica
            if statica and len(statica) >= 200:
                out.update(decodifica_static(statica))
            try:                      # b02: tutti gli altri campi; un errore qui non toglie mai i dati di base
                for k, v in acc_estesi.estesi(fisica, grafica, statica).items():
                    if v is not None or k not in out:
                        out[k] = v
                self._traccia.aggiorna(out)
            except Exception as e:
                out["errore_estesi"] = "%s: %s" % (type(e).__name__, e)
        except Exception as e:  # mai fermare il programma per un errore di lettura
            out["errore"] = "%s: %s" % (type(e).__name__, e)
        return out
