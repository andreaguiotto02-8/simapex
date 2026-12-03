# -*- coding: utf-8 -*-
"""Tasti singoli della tastiera, validi anche a gioco aperto. Si leggono soltanto (nessun gancio, nessun tasto bloccato, il fuoco resta
al gioco): a tastiera spenta si guarda un tasto solo, quello che la riaccende. È l'unica fonte dell'elenco mostrato nell'app."""
import sys
import threading
import time

# azione -> (codice Windows, nome del tasto, cosa fa). Scartati: F1-F5 (menu di F1 25), F12 (foto dello schermo), Ins (menu di ACC).
INTERRUTTORE = (0x78, "F9", "Accende e spegne i tasti di Simapex (funziona sempre, anche a gioco aperto)")
TASTI = {
    "mostra": (0x75, "F6", "Apre Simapex sopra il gioco; premuto di nuovo lo chiude"),
    "indietro": (0x76, "F7", "Schermata precedente"),
    "avanti": (0x77, "F8", "Schermata successiva"),
    "richieste": (0x79, "F10", "Apre Simapex su «Richieste»"),
    "parla": (0x7A, "F11", "Radio Simapex: tieni premuto, parla, rilascia (come il Cerchio del volante)"),
    "conferma": (0x21, "Pag Su", "Conferma il consiglio: «Ok» o «Sì» a schermo; in Richieste segna «Fatto»"),
    "ignora": (0x22, "Pag Giù", "Ignora il consiglio: chiude l'avviso o zittisce; in Richieste «Salta»"),
}
MANOPOLA = {"avanti": 22, "indietro": 23}   # rotazione della manopola rossa (numeri Windows): non usata dalla mappa dei giochi
NOTA = ("Un tasto solo per volta, mai combinazioni. I tasti sono spenti da soli quando è aperto un gioco (F9 li accende, con un suono) "
        "e accesi quando non c'è nessun gioco. In alto vedi sempre se sono accesi o spenti. Il gioco deve essere in finestra senza bordi. "
        "Il gioco riceve comunque i tasti: i tasti scelti vanno controllati al primo uso nei tre giochi.")


def righe():
    return [(INTERRUTTORE[1], INTERRUTTORE[2])] + [(n, cosa) for _, n, cosa in TASTI.values()]


def html():
    return ('<div class="card"><h2>Tasti della tastiera</h2><table>%s</table><p class="mu">%s</p>'
            '<p class="mu">Volante: Cerchio (tasto 5) = radio; manopola rossa girata = schermata successiva / precedente.</p></div>'
            % ("".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % r for r in righe()), NOTA))


def _tasto_giu():
    import ctypes
    u = ctypes.WinDLL("user32")
    u.GetAsyncKeyState.argtypes = [ctypes.c_int]
    u.GetAsyncKeyState.restype = ctypes.c_short
    return lambda vk: bool(u.GetAsyncKeyState(vk) & 0x8000)


class Scorciatoie:
    def __init__(self, giu=None, finestra=None, gioco=None):
        self._giu = giu
        self.finestra = finestra or (lambda modo: mostra_finestra(modo))
        self.gioco = gioco or (lambda: False)
        self.conta = {a: 0 for a in list(TASTI) + ["tastiera"]}
        self._prima = set()
        self._scelta = None            # scelta fatta con F9; vale finché non si apre o chiude un gioco
        self._c_era_gioco = False
        self.parla = False

    @property
    def attiva(self):
        gioco = bool(self.gioco())
        if gioco != self._c_era_gioco:
            self._c_era_gioco, self._scelta = gioco, None
        return (not gioco) if self._scelta is None else self._scelta

    def passo(self):
        p = set()
        if self._giu:
            attiva = self.attiva
            if self._giu(INTERRUTTORE[0]):
                p.add("tastiera")
            if attiva:
                p |= {a for a, (vk, _, _) in TASTI.items() if self._giu(vk)}
            if p and (self._giu(0x11) or self._giu(0x12)):      # con Ctrl o Alt è un'altra scorciatoia: non è per Simapex
                p = set()
        for a in p - self._prima:
            self.conta[a] += 1
            if a == "tastiera":
                self._scelta = not self.attiva
            elif a in ("mostra", "richieste"):
                self.finestra("alterna" if a == "mostra" else "apri")
        self._prima = p
        self.parla = "parla" in p and self.attiva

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
