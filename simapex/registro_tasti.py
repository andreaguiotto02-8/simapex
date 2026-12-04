# -*- coding: utf-8 -*-
"""Registro dei tasti che Simapex usa (volante e tastiera): quando sono arrivati, con quale gioco e programma davanti.
Mai testi digitati: solo il codice dei tasti di Simapex. Si scrive soltanto quando un tasto viene premuto."""
import os
import sys
import threading
import time

from . import mappa_volante

LIMITE = 200000        # byte: oltre, si tiene la seconda metà


def nome_volante(n):
    return mappa_volante.nome_windows(n) or "tasto numero %d (fuori mappa)" % n


def finestra_attiva():
    """(nome del programma in primo piano, amministratore: True, False o None se non si può sapere). Solo lettura."""
    if not sys.platform.startswith("win"):
        return "", None
    try:
        import ctypes
        from ctypes import wintypes as w
        u, k, a = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("advapi32", use_last_error=True)
        u.GetForegroundWindow.restype = w.HWND
        u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.OpenProcess.restype = w.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        k.CloseHandle.argtypes = [w.HANDLE]
        a.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
        a.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
        pid = w.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        p = k.OpenProcess(0x1000, False, pid.value)
        if not p:
            return "", None
        try:
            buf, n = ctypes.create_unicode_buffer(520), w.DWORD(520)
            nome = os.path.basename(buf.value) if k.QueryFullProcessImageNameW(p, 0, buf, ctypes.byref(n)) else ""
            gettone = w.HANDLE()
            if not a.OpenProcessToken(p, 0x8, ctypes.byref(gettone)):
                return nome, None
            try:
                alto, lungo = w.DWORD(), w.DWORD()
                if not a.GetTokenInformation(gettone, 20, ctypes.byref(alto), 4, ctypes.byref(lungo)):    # TokenElevation
                    return nome, None
                return nome, bool(alto.value)
            finally:
                k.CloseHandle(gettone)
        finally:
            k.CloseHandle(p)
    except Exception:
        return "", None


def simapex_amministratore():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _si_no(v):
    return "non si sa" if v is None else ("si" if v else "no")


class Registro:
    def __init__(self, percorso, gioco=lambda: "", finestra=finestra_attiva, ora=time.time):
        self.percorso = percorso          # funzione che dà il file
        self.gioco, self.finestra, self.ora = gioco, finestra, ora
        self.ultimi = {}                  # sorgente -> (quando, testo, accettato)
        self._primo_piano = None
        self.avviso_admin = ""
        self._lock = threading.Lock()

    def _scrivi(self, riga):
        try:
            with self._lock:
                f = self.percorso()
                if os.path.exists(f) and os.path.getsize(f) > LIMITE:
                    with open(f, "rb") as h:
                        coda = h.read()[-LIMITE // 2:]
                    with open(f, "wb") as h:
                        h.write(coda[coda.find(b"\n") + 1:])
                with open(f, "a", encoding="utf-8") as h:
                    h.write(time.strftime("%Y-%m-%d %H:%M:%S ", time.localtime(self.ora())) + riga + "\n")
        except Exception:
            pass

    def tasto(self, sorgente, codice, nome, acceso=True):
        """sorgente: «volante» o «tastiera». acceso=False: il tasto è arrivato ma i tasti di Simapex erano spenti."""
        programma, alto = self.finestra()
        testo = nome if sorgente == "volante" else "tasto " + nome
        self.ultimi[sorgente] = (self.ora(), testo, acceso)
        self._scrivi("sorgente=%s | codice=%d | %s | gioco=%s | primo piano=%s | amministratore=%s | usato=%s"
                     % (sorgente, codice, nome, self.gioco() or "nessuno", programma or "?", _si_no(alto), "si" if acceso else "no (tasti spenti)"))

    def controlla_primo_piano(self, giochi, io_alto):
        """Quando un gioco va in primo piano lo annota, con i suoi permessi: se è amministratore i tasti della tastiera non arrivano."""
        programma, alto = self.finestra()
        if programma.lower() not in giochi:
            return
        stato = (programma.lower(), alto)
        if stato != self._primo_piano:
            self._primo_piano = stato
            self._scrivi("gioco in primo piano=%s | amministratore=%s | simapex amministratore=%s" % (programma, _si_no(alto), _si_no(io_alto)))
        if io_alto or alto is False:
            self.avviso_admin = ""
        elif alto:
            self.avviso_admin = "Il gioco è avviato come amministratore: così Windows non fa arrivare i tasti a Simapex."
        else:
            self.avviso_admin = "Non riesco a leggere i permessi del gioco."

    def riepilogo(self):
        adesso = self.ora()
        d = {s: {"testo": t, "secondi": int(adesso - q), "usato": u} for s, (q, t, u) in self.ultimi.items()}
        if self.ultimi:
            d["ultimo"] = max(self.ultimi, key=lambda s: self.ultimi[s][0])
        d["avviso_admin"] = self.avviso_admin
        return d

    def coda(self, n=80):
        try:
            with open(self.percorso(), "r", encoding="utf-8", errors="replace") as f:
                return f.read().splitlines()[-n:]
        except Exception:
            return []
