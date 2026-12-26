# -*- coding: utf-8 -*-
"""Esito del tasto radio, dato dal programma e non dalla finestra (che dietro al gioco può essere lenta o muta):
suono «sto ascoltando», cartello sopra il gioco, frase a voce se il microfono non va, e una riga nel registro.
Si attiva solo alla pressione del tasto: mentre si guida non gira niente."""
import io
import math
import re
import struct
import sys
import threading
import time
import wave

ATTESA_FINESTRA = 4.0      # secondi entro cui la finestra deve dire che sta ascoltando

# codice -> (cartello, frase a voce)
GUASTI = {
    "nessuno": ("MICROFONO NON TROVATO", "Microfono non trovato."),
    "bloccato": ("MICROFONO BLOCCATO", "Il microfono è bloccato. Controlla la privacy del microfono in Windows."),
    "occupato": ("MICROFONO OCCUPATO", "Il microfono è occupato o non si apre."),
    "rete": ("VOCE: MANCA INTERNET", "Non riesco a capire la voce: manca internet."),
    "voce": ("VOCE NON DISPONIBILE", "Il riconoscimento della voce non è disponibile."),
    "non_parte": ("MICROFONO NON PARTE", "Il microfono non parte. Chiudi Simapex e riaprilo."),
    "finestra": ("SIMAPEX NON RISPONDE", "La finestra di Simapex non risponde. Chiudila e riaprila."),
    "niente": ("NON HO SENTITO", "Non ho sentito niente."),
    "spenti": ("TASTI SPENTI: TOCCA MAIUSC", "Tasti spenti. Tocca Maiusc."),
    "errore": ("MICROFONO: ERRORE", "Errore del microfono."),
}


def _privacy_negata():
    """Vero se Windows vieta il microfono ai programmi (Impostazioni → Privacy → Microfono)."""
    import winreg
    base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    for radice in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for chiave in (base, base + r"\NonPackaged"):
            try:
                with winreg.OpenKey(radice, chiave) as k:
                    if winreg.QueryValueEx(k, "Value")[0] == "Deny":
                        return True
            except OSError:
                pass
    return False


def stato_microfono():
    """(codice del guasto o None, dettagli per il registro). Apre l'ingresso predefinito e lo richiude subito: non registra."""
    if not sys.platform.startswith("win"):
        return None, ""
    try:
        import ctypes
        from ctypes import wintypes
        mm = ctypes.WinDLL("winmm")

        class CAPS(ctypes.Structure):
            _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("ver", wintypes.UINT), ("nome", ctypes.c_wchar * 32),
                        ("formati", wintypes.DWORD), ("canali", wintypes.WORD), ("r", wintypes.WORD)]

        class FORMATO(ctypes.Structure):
            _fields_ = [("tag", wintypes.WORD), ("canali", wintypes.WORD), ("hz", wintypes.DWORD), ("bps", wintypes.DWORD),
                        ("blocco", wintypes.WORD), ("bit", wintypes.WORD), ("extra", wintypes.WORD)]
        nomi = []
        for i in range(mm.waveInGetNumDevs()):
            c = CAPS()
            if mm.waveInGetDevCapsW(ctypes.c_size_t(i), ctypes.byref(c), ctypes.sizeof(c)) == 0:
                nomi.append(c.nome)
        info = "ingressi: " + (", ".join(nomi) or "nessuno")
        if _privacy_negata():
            return "bloccato", info
        if not nomi:
            return "nessuno", info
        h = ctypes.c_void_p()
        f = FORMATO(1, 1, 16000, 32000, 2, 16, 0)
        rc = mm.waveInOpen(ctypes.byref(h), ctypes.c_uint(0xFFFFFFFF), ctypes.byref(f), None, None, 0)   # WAVE_MAPPER = predefinito
        if rc:
            return "occupato", info + "; apertura non riuscita, codice %d" % rc
        mm.waveInClose(h)
        return None, info
    except Exception as e:
        return None, "controllo microfono non riuscito: %s" % e    # nel dubbio si prova lo stesso


def _wav_bip(note, volume=0.5, hz=22050):
    dati = bytearray()
    for freq, ms in note:
        n = int(hz * ms / 1000)
        for i in range(n):
            sfumo = min(1.0, i / 200.0, (n - i) / 200.0)
            dati += struct.pack("<h", int(32000 * volume * sfumo * math.sin(2 * math.pi * freq * i / hz)))
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(hz)
        w.writeframes(bytes(dati))
    return b.getvalue()


SUONI = {"ascolto": [(880, 80), (1320, 110)], "fine": [(660, 80)], "guasto": [(330, 160), (220, 220)], "bip": [(740, 70)]}


def suona(wav):
    if sys.platform.startswith("win") and wav:
        import winsound
        winsound.PlaySound(wav, winsound.SND_MEMORY | winsound.SND_NODEFAULT)


_cartello_n = [0]


def cartello(testo, secondi=2.5):
    """Scritta in alto al centro, sopra il gioco in finestra senza bordi: non prende il fuoco e sparisce da sola."""
    _cartello_n[0] += 1
    mio = _cartello_n[0]
    if not sys.platform.startswith("win") or not testo:
        return

    def mostra():
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        g = ctypes.WinDLL("gdi32")
        u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + \
            [wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        u.CreateWindowExW.restype = wintypes.HWND
        g.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR]
        g.CreateFontW.restype = wintypes.HFONT
        g.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.UpdateWindow.argtypes = u.DestroyWindow.argtypes = [wintypes.HWND]
        larga, alta = 640, 70
        h = u.CreateWindowExW(0x8 | 0x80 | 0x08000000, "STATIC", testo, 0x80000000 | 0x10000000 | 0x00800000 | 0x1 | 0x200,
                              (u.GetSystemMetrics(0) - larga) // 2, 30, larga, alta, None, None, None, None)
        if not h:
            return
        font = g.CreateFontW(34, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        u.SendMessageW(h, 0x30, font, 1)
        u.UpdateWindow(h)
        msg = wintypes.MSG()
        fine = time.time() + secondi
        while time.time() < fine and mio == _cartello_n[0]:
            while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))
            time.sleep(0.05)
        u.DestroyWindow(h)
        g.DeleteObject(font)
    threading.Thread(target=mostra, daemon=True).start()


class Radio:
    def __init__(self, log, voce=None, microfono=stato_microfono, suono=None, scritta=cartello, subito=None, finestra_viva=None):
        self.log = log
        self.voce = voce or (lambda t: None)                 # testo -> audio WAV
        self.microfono = microfono
        self.suono = suono or (lambda nome: suona(_wav_bip(SUONI[nome])))
        self.scritta = scritta
        self.subito = subito or (lambda f: threading.Thread(target=f, daemon=True).start())
        self.finestra_viva = finestra_viva or (lambda: True)
        self.n = 0                  # pressioni da passare alla finestra (così non se ne perde nessuna, anche brevissima)
        self.ascolta = False
        self._da = 0.0
        self._risposta = 0          # cambia a ogni notizia dalla finestra
        self._fine = 0.0
        self.info = ""
        self.muto = lambda: False   # g01: col Silenzioso il tasto radio ascolta solo per gli appunti: niente note di inizio/fine, niente avvisi a voce

    def premuto(self):
        """Chiamata a ogni pressione del tasto radio: non blocca chi legge i tasti."""
        self.subito(self._premuto)

    def _premuto(self):
        if self.ascolta and time.time() - self._da < 15 and self.finestra_viva():   # secondo tocco: la finestra chiude l'ascolto
            self.log("radio: tasto premuto, chiudo l'ascolto")
            self.n += 1
            return
        guasto, self.info = self.microfono()
        self.log("radio: tasto premuto (%s)" % self.info)
        if guasto:
            self.avvisa(guasto)
            return
        if time.time() - self._fine < 0.5:    # rimbalzo subito dopo la fine
            return
        prima = self._risposta
        self.n += 1
        self.subito(lambda: self._controlla(prima))

    def _controlla(self, prima):
        time.sleep(ATTESA_FINESTRA)
        if self._risposta == prima:
            self.avvisa("non_parte" if self.finestra_viva() else "finestra")

    def esito(self, codice):
        """Notizia dalla finestra: «ascolto», «capito», «annullato» o il codice di un guasto."""
        codice = re.sub(r"[^a-z_-]", "", str(codice or ""))[:30]
        self._risposta += 1
        self.ascolta = codice == "ascolto"
        self._da = time.time()
        if codice == "ascolto":
            self.log("radio: in ascolto")
            self.scritta("", 0)        # niente scritte sopra il gioco: bastano le due note in cuffia
            if not self.muto():
                self.subito(lambda: self.suono("ascolto"))
            return
        self._fine = time.time()
        if self.muto():
            self.log("radio: " + codice + " (silenzioso: niente suoni)")
            return
        if codice in ("capito", "annullato"):
            self.log("radio: " + ("ho capito" if codice == "capito" else "annullato"))
            self.scritta("", 0)
            self.subito(lambda: self.suono("fine"))
            return
        if codice == "niente":      # r02: tasto premuto senza voce = un bip breve, niente frase e niente scritta
            self.log("radio: nessuna voce, bip")
            self.subito(lambda: self.suono("bip"))
            return
        self.subito(lambda: self.avvisa(codice))

    def avvisa(self, codice):
        testo, frase = GUASTI.get(codice, GUASTI["errore"])
        self.log("radio: %s (codice %s)" % (frase, codice))
        if self.muto():
            return
        self.scritta(testo, 4)
        try:
            self.suono("guasto")
            suona(self.voce(frase))
        except Exception as e:
            self.log("radio: avviso a voce non riuscito (%s)" % e)
