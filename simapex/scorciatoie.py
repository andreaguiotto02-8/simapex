# -*- coding: utf-8 -*-
"""Scorciatoie valide anche a gioco aperto. Si leggono soltanto (nessun gancio, nessun tasto bloccato, il fuoco resta al gioco):
senza Ctrl+Alt premuti il controllo costa due letture ogni 30 ms. È l'unica fonte dell'elenco mostrato nell'app."""
import sys
import threading
import time

# azione -> (codice Windows della lettera, lettera, cosa fa)
TASTI = {
    "parla": (0x50, "P", "Radio: tieni premuto, parla, rilascia (come il Cerchio del volante)"),
    "mostra": (0x53, "S", "Apre Simapex sopra il gioco; premuto di nuovo lo chiude"),
    "avanti": (0x4E, "N", "Schermata successiva"),
    "indietro": (0x42, "B", "Schermata precedente"),
    "conferma": (0x4F, "O", "Conferma: «Ok» o «Sì» a schermo; in Richieste segna «Fatto»"),
    "ignora": (0x49, "I", "Ignora: chiude l'avviso o zittisce il consiglio; in Richieste «Salta»"),
    "richieste": (0x52, "R", "Apre Simapex su «Richieste»"),
}
MANOPOLA = {"avanti": 22, "indietro": 23}   # rotazione della manopola rossa (numeri Windows): non usata dalla mappa dei giochi
NOTA = ("Valgono anche con il gioco in primo piano. Il gioco deve essere in finestra senza bordi: a schermo intero esclusivo "
        "Simapex non può comparire sopra. Il gioco riceve comunque i tasti: se una scorciatoia fa qualcosa anche nel gioco, "
        "dillo e la cambio. Manopola del volante e conflitti sono da controllare al primo uso.")


def righe():
    return [("Cerchio (tasto 5 del volante)", "Radio: parla con Simapex")] + \
           [("Ctrl + Alt + " + l, cosa) for _, l, cosa in TASTI.values()] + \
           [("Manopola rossa girata a destra / sinistra", "Schermata successiva / precedente")]


def html():
    return ('<div class="card"><h2>Senza mouse: tastiera e volante</h2><table>%s</table><p class="mu">%s</p></div>'
            % ("".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % r for r in righe()), NOTA))


def _tasto_giu():
    import ctypes
    u = ctypes.WinDLL("user32")
    u.GetAsyncKeyState.argtypes = [ctypes.c_int]
    u.GetAsyncKeyState.restype = ctypes.c_short
    return lambda vk: bool(u.GetAsyncKeyState(vk) & 0x8000)


class Scorciatoie:
    def __init__(self, giu=None, finestra=None):
        self._giu = giu
        self.finestra = finestra or (lambda modo: mostra_finestra(modo))
        self.conta = {a: 0 for a in TASTI}
        self._prima = set()
        self.parla = False

    def passo(self):
        p = set()
        if self._giu and self._giu(0x11) and self._giu(0x12):      # Ctrl + Alt
            p = {a for a, (vk, _, _) in TASTI.items() if self._giu(vk)}
        for a in p - self._prima:
            self.conta[a] += 1
            if a in ("mostra", "richieste"):
                self.finestra("alterna" if a == "mostra" else "apri")
        self._prima = p
        self.parla = "parla" in p

    def avvia(self):
        if self._giu is None:
            if not sys.platform.startswith("win"):
                return False
            self._giu = _tasto_giu()

        def ciclo():
            while True:
                try:
                    self.passo()
                except Exception:
                    pass
                time.sleep(0.03)
        threading.Thread(target=ciclo, daemon=True).start()
        return True


def mostra_finestra(modo="alterna"):
    """Porta la finestra di Simapex sopra le altre senza darle il fuoco, oppure (modo «alterna») la riduce se è già sopra.
    Le chiamate sono asincrone: non aspettano mai né il gioco né il browser."""
    if not sys.platform.startswith("win"):
        return False
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = [PROC, wintypes.LPARAM]
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = [wintypes.HWND]
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
    trovate = []

    def cb(h, _):
        t, c = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(100)
        u.GetWindowTextW(h, t, 200)
        u.GetClassNameW(h, c, 100)
        if u.IsWindowVisible(h) and c.value.startswith("Chrome_WidgetWin") and (t.value == "Simapex" or t.value.startswith("Simapex - ")):
            trovate.append(h)
        return True
    u.EnumWindows(PROC(cb), 0)
    for h in trovate:
        sopra = not u.IsIconic(h) and bool(u.GetWindowLongW(h, -20) & 0x8)      # GWL_EXSTYLE, WS_EX_TOPMOST
        flag = 0x0001 | 0x0002 | 0x0010 | 0x4000                                # stessa misura e posto, senza fuoco, asincrono
        if modo == "alterna" and sopra:
            u.SetWindowPos(h, wintypes.HWND(-2), 0, 0, 0, 0, flag)              # non più sopra tutto
            u.ShowWindowAsync(h, 7)                                             # riduci senza attivare
        else:
            if u.IsIconic(h):
                u.ShowWindowAsync(h, 4)                                         # ripristina senza attivare
            u.SetWindowPos(h, wintypes.HWND(-1), 0, 0, 0, 0, flag | 0x0040)     # sopra tutto
    return bool(trovate)
