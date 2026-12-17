# -*- coding: utf-8 -*-
"""q30: una sola fotografia dello schermo principale, SOLO quando Otto la chiede (mai da sola, mai durante la guida).

- L'immagine resta in memoria (bytes): NON si scrive su disco, NON finisce nei registri, NON va online oltre la richiesta a Gemini.
- Nessun clic, nessun tasto, nessun movimento del mouse: questo modulo legge soltanto (BitBlt di sola lettura).
- Windows, senza librerie in piu': GDI con riduzione fatta dal sistema (StretchBlt HALFTONE), PNG scritto a mano (zlib livello 1).
- Misura il proprio carico (tempo e lavoro del processore) e lo ritorna a chi chiama."""
import struct
import time
import zlib

LARGHEZZA_MAX = 1280


def png_rgb(larghezza, altezza, rgb):
    """PNG a 24 bit da righe RGB contigue (bytes/bytearray). Senza librerie."""
    riga = larghezza * 3
    if len(rgb) != riga * altezza:
        raise ValueError("dimensioni non coerenti")
    grezzo = bytearray()
    for y in range(altezza):
        grezzo += b"\x00" + rgb[y * riga:(y + 1) * riga]

    def blocco(tipo, dati):
        c = tipo + dati
        return struct.pack(">I", len(dati)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + blocco(b"IHDR", struct.pack(">IIBBBBB", larghezza, altezza, 8, 2, 0, 0, 0))
            + blocco(b"IDAT", zlib.compress(bytes(grezzo), 1)) + blocco(b"IEND", b""))


def bgra_a_rgb(dati):
    """Da BGRA (come lo da Windows) a RGB, con fette di byte (veloce)."""
    n = len(dati) // 4
    out = bytearray(n * 3)
    out[0::3] = dati[2::4]
    out[1::3] = dati[1::4]
    out[2::3] = dati[0::4]
    return out


def _cattura_windows(larghezza_max):
    """(larghezza, altezza, rgb) dello schermo principale, ridotto a larghezza_max. Solo lettura."""
    import ctypes
    from ctypes import wintypes
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    try:
        user32.SetProcessDPIAware()           # misure vere dello schermo, non quelle «scalate»
    except Exception:
        pass
    lw, lh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    if lw <= 0 or lh <= 0:
        raise RuntimeError("schermo non trovato")
    w = min(lw, larghezza_max)
    h = max(1, int(lh * w / lw))
    sorgente = user32.GetDC(0)
    memoria = gdi32.CreateCompatibleDC(sorgente)
    bmp = gdi32.CreateCompatibleBitmap(sorgente, w, h)
    vecchio = gdi32.SelectObject(memoria, bmp)
    try:
        gdi32.SetStretchBltMode(memoria, 4)       # HALFTONE: riduzione fatta bene dal sistema
        gdi32.SetBrushOrgEx(memoria, 0, 0, None)
        if not gdi32.StretchBlt(memoria, 0, 0, w, h, sorgente, 0, 0, lw, lh, 0x00CC0020):      # SRCCOPY
            raise RuntimeError("non riesco a leggere lo schermo")

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("pl", wintypes.WORD), ("bit", wintypes.WORD),
                        ("comp", wintypes.DWORD), ("img", wintypes.DWORD), ("xp", wintypes.LONG), ("yp", wintypes.LONG), ("u", wintypes.DWORD), ("i", wintypes.DWORD)]
        info = Info(ctypes.sizeof(Info), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)       # altezza negativa = dall'alto in basso
        buf = ctypes.create_string_buffer(w * h * 4)
        if not gdi32.GetDIBits(memoria, bmp, 0, h, buf, ctypes.byref(info), 0):
            raise RuntimeError("non riesco a leggere lo schermo")
        return w, h, bgra_a_rgb(buf.raw)
    finally:
        gdi32.SelectObject(memoria, vecchio)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(memoria)
        user32.ReleaseDC(0, sorgente)


def fotografa(larghezza_max=LARGHEZZA_MAX, cattura=None):
    """({png: bytes, larghezza, altezza}, misura). `cattura` serve alle prove (funzione che ritorna (w, h, rgb)).
    misura = {ms, cpu_ms, kb}: quanto e' costato. Solleva RuntimeError se non si riesce."""
    t0, c0 = time.perf_counter(), time.process_time()
    try:
        w, h, rgb = (cattura or _cattura_windows)(larghezza_max)
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError("non riesco a leggere lo schermo (%s)" % type(e).__name__)
    if rgb and max(rgb[::251]) < 8:          # tutto nero: il gioco a schermo intero «esclusivo» non si lascia fotografare
        raise RuntimeError("lo schermo risulta nero: se il gioco è a schermo intero, prova la finestra senza bordi")
    png = png_rgb(w, h, rgb)
    return ({"png": png, "larghezza": w, "altezza": h},
            {"ms": int((time.perf_counter() - t0) * 1000), "cpu_ms": int((time.process_time() - c0) * 1000), "kb": len(png) // 1024})
