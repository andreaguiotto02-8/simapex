# -*- coding: utf-8 -*-
"""Pulsanti del volante letti con l'«input grezzo» di Windows (Raw Input): non esclusivo (il gioco continua a ricevere tutto) e
anche quando Simapex è in sottofondo. I numeri sono gli stessi di joy.cpl. Si lavora solo quando il volante manda qualcosa."""
import sys
import threading

LOGITECH = 0x046D
G29 = (0xC24F, 0xC260)            # selettore PS3 e PS4


class Stato:
    """Pulsanti premuti per dispositivo e elenco di quello che Windows vede (finisce nella diagnostica)."""

    def __init__(self):
        self._giu = {}
        self._lock = threading.Lock()
        self.dispositivi = {}      # maniglia -> {"vid", "pid", "nome"}
        self.rapporti = 0
        self.errore = None
        self.attivo = False

    def aggiorna(self, disp, numeri):
        with self._lock:
            self._giu[disp] = frozenset(numeri)
            self.rapporti += 1

    def togli(self, disp):
        with self._lock:
            self._giu.pop(disp, None)
            self.dispositivi.pop(disp, None)

    def premuti(self):
        with self._lock:
            return set().union(*self._giu.values()) if self._giu else set()

    def diag(self):
        with self._lock:
            return {"attivo": self.attivo, "errore": self.errore, "rapporti": self.rapporti,
                    "dispositivi": ["%04X:%04X %s" % (d["vid"], d["pid"], d["nome"]) for d in self.dispositivi.values()]}


def nome_dispositivo(vid, pid):
    if vid == LOGITECH and pid in G29:
        return "Logitech G29"
    return "volante Logitech" if vid == LOGITECH else "controller"


def avvia(stato=None, pronto=None):
    """Avvia l'ascolto in un filo a parte e ritorna lo stato (fuori da Windows resta vuoto). «pronto» (Event) serve alle prove."""
    s = stato or Stato()
    if not sys.platform.startswith("win"):
        return s

    def ciclo():
        try:
            _ascolta(s, pronto)
        except Exception as e:
            s.errore = str(e)
        finally:
            s.attivo = False
            if pronto:
                pronto.set()
    threading.Thread(target=ciclo, daemon=True).start()
    return s


def _ascolta(s, pronto):
    import ctypes
    from ctypes import wintypes as w
    u = ctypes.WinDLL("user32", use_last_error=True)
    hid = ctypes.WinDLL("hid")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    PROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

    class WNDCLASS(ctypes.Structure):
        _fields_ = [("style", w.UINT), ("proc", PROC), ("cls", ctypes.c_int), ("wnd", ctypes.c_int), ("inst", w.HINSTANCE),
                    ("icon", w.HANDLE), ("cursor", w.HANDLE), ("sfondo", w.HANDLE), ("menu", w.LPCWSTR), ("nome", w.LPCWSTR)]

    class DISPOSITIVO(ctypes.Structure):
        _fields_ = [("pagina", w.USHORT), ("uso", w.USHORT), ("flag", w.DWORD), ("finestra", w.HWND)]

    class TESTA(ctypes.Structure):
        _fields_ = [("tipo", w.DWORD), ("misura", w.DWORD), ("disp", w.HANDLE), ("wp", w.WPARAM)]

    class INFO(ctypes.Structure):          # RID_DEVICE_INFO nella forma HID (l'unione più grande è di 24 byte)
        _fields_ = [("cb", w.DWORD), ("tipo", w.DWORD), ("vid", w.DWORD), ("pid", w.DWORD), ("ver", w.DWORD),
                    ("pagina", w.USHORT), ("uso", w.USHORT), ("resto", w.DWORD * 2)]

    class IN_ELENCO(ctypes.Structure):
        _fields_ = [("disp", w.HANDLE), ("tipo", w.DWORD)]

    u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
    u.RegisterClassW.restype = w.ATOM
    u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    u.CreateWindowExW.restype = w.HWND
    u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.DefWindowProcW.restype = LRESULT
    u.RegisterRawInputDevices.argtypes = [ctypes.POINTER(DISPOSITIVO), w.UINT, w.UINT]
    u.GetRawInputData.argtypes = [w.HANDLE, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
    u.GetRawInputData.restype = w.UINT
    u.GetRawInputDeviceInfoW.argtypes = [w.HANDLE, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT)]
    u.GetRawInputDeviceInfoW.restype = w.UINT
    u.GetRawInputDeviceList.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
    u.GetRawInputDeviceList.restype = w.UINT
    u.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
    u.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
    k.GetModuleHandleW.argtypes = [w.LPCWSTR]
    k.GetModuleHandleW.restype = w.HMODULE
    hid.HidP_GetUsages.argtypes = [ctypes.c_int, w.USHORT, w.USHORT, ctypes.POINTER(w.USHORT), ctypes.POINTER(w.ULONG),
                                   ctypes.c_void_p, ctypes.c_void_p, w.ULONG]
    hid.HidP_GetUsages.restype = ctypes.c_long
    preparati = {}                 # maniglia -> descrizione dei rapporti (None = non è un volante o un controller)

    def prepara(h):
        if h in preparati:
            return preparati[h]
        preparati[h] = None
        info, n = INFO(), w.UINT(ctypes.sizeof(INFO))
        info.cb = n.value
        if u.GetRawInputDeviceInfoW(h, 0x2000000B, ctypes.byref(info), ctypes.byref(n)) in (0, 0xFFFFFFFF):
            return None
        if info.tipo != 2 or info.pagina != 1 or info.uso not in (4, 5, 8):      # solo joystick, gamepad, volanti
            return None
        n = w.UINT(0)
        u.GetRawInputDeviceInfoW(h, 0x20000005, None, ctypes.byref(n))
        if not n.value:
            return None
        dati = ctypes.create_string_buffer(n.value)
        if u.GetRawInputDeviceInfoW(h, 0x20000005, dati, ctypes.byref(n)) == 0xFFFFFFFF:
            return None
        s.dispositivi[h] = {"vid": info.vid, "pid": info.pid, "nome": nome_dispositivo(info.vid, info.pid)}
        preparati[h] = dati
        return dati

    def leggi(lp):
        testa = ctypes.sizeof(TESTA)
        n = w.UINT(0)
        u.GetRawInputData(lp, 0x10000003, None, ctypes.byref(n), testa)
        if n.value < testa + 8:
            return
        buf = ctypes.create_string_buffer(n.value)
        if u.GetRawInputData(lp, 0x10000003, buf, ctypes.byref(n), testa) != n.value:
            return
        t = TESTA.from_buffer(buf)
        if t.tipo != 2:
            return
        h = t.disp
        pre = prepara(h)
        if pre is None:
            return
        lungo, quanti = (w.DWORD * 2).from_buffer(buf, testa)
        for i in range(quanti):
            inizio = testa + 8 + i * lungo
            if not lungo or inizio + lungo > n.value:
                return
            rapporto = ctypes.create_string_buffer(buf.raw[inizio:inizio + lungo], lungo)
            usi, quanti_usi = (w.USHORT * 128)(), w.ULONG(128)
            if hid.HidP_GetUsages(0, 9, 0, usi, ctypes.byref(quanti_usi), pre, rapporto, lungo) == 0x00110000:    # pagina 9 = pulsanti
                s.aggiorna(h, usi[:quanti_usi.value])

    def finestra(hw, msg, wp, lp):
        try:
            if msg == 0x00FF:                          # WM_INPUT
                leggi(lp)
            elif msg == 0x00FE:                        # arrivo (1) o rimozione (2) di un dispositivo
                preparati.pop(lp, None)
                if wp == 2:
                    s.togli(lp)
                else:
                    prepara(lp)
        except Exception as e:
            s.errore = str(e)
        return u.DefWindowProcW(hw, msg, wp, lp)

    proc = PROC(finestra)
    c = WNDCLASS()
    c.proc, c.inst, c.nome = proc, k.GetModuleHandleW(None), "SimapexVolante%d" % threading.get_ident()
    if not u.RegisterClassW(ctypes.byref(c)):
        raise OSError("classe finestra, errore %d" % ctypes.get_last_error())
    hw = u.CreateWindowExW(0, c.nome, None, 0, 0, 0, 0, 0, w.HWND(-3), None, c.inst, None)   # finestra solo per i messaggi
    if not hw:
        raise OSError("finestra, errore %d" % ctypes.get_last_error())
    richieste = (DISPOSITIVO * 3)(*[DISPOSITIVO(1, uso, 0x100 | 0x2000, hw) for uso in (4, 5, 8)])   # anche in sottofondo
    if not u.RegisterRawInputDevices(richieste, 3, ctypes.sizeof(DISPOSITIVO)):
        raise OSError("registrazione, errore %d" % ctypes.get_last_error())
    n = w.UINT(0)
    u.GetRawInputDeviceList(None, ctypes.byref(n), ctypes.sizeof(IN_ELENCO))
    elenco = (IN_ELENCO * max(1, n.value))()
    tot = u.GetRawInputDeviceList(elenco, ctypes.byref(n), ctypes.sizeof(IN_ELENCO))
    for i in range(0 if tot == 0xFFFFFFFF else tot):
        if elenco[i].tipo == 2:
            prepara(elenco[i].disp)
    s.attivo = True
    if pronto:
        pronto.set()
    msg = w.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u.DispatchMessageW(ctypes.byref(msg))
