"""Le Mans Ultimate (LMU): lettura dei dati dalla memoria condivisa "LMU_Data" (solo Windows, solo lettura).

STATO: BOZZA, non collegata al programma e non pubblicata.
Il gioco pubblica i dati da solo, ma serve l'interruttore in gioco
Impostazioni > Gameplay > "Enable Plugins" = ON (poi riavviare il gioco).
Gli indirizzi dei singoli dati (velocita', marcia, giri, ecc.) NON sono indovinati:
si ricavano da una registrazione vera. Per questo c'e' registra_istantanea():
salva la memoria cosi' com'e' mentre Otto guida, e dal confronto con i valori noti
(velocita', marcia, giri motore) si scrive la tabella MAPPA con prove automatiche.
"""
import base64
import json
import mmap
import os
import sys
import time
import zlib

NOME_MEMORIA = "LMU_Data"
GRANDEZZA_LETTURA = 1 << 20     # 1 MB: basta per l'area dati; si legge solo, mai si scrive
PROCESSI = ("le mans ultimate.exe", "lemansultimate.exe")

# {campo: (offset in byte, formato struct)}: da compilare dopo la registrazione vera
MAPPA = {}


class LettoreLMU:
    def __init__(self, log=None):
        self.log = log or (lambda m: None)
        self._mm = None
        self.errore = None
        self.ultimo = 0.0

    def apri(self):
        if not sys.platform.startswith("win"):
            self.errore = "solo Windows"
            return False
        if self._mm is not None:
            return True
        try:
            self._mm = mmap.mmap(-1, GRANDEZZA_LETTURA, tagname=NOME_MEMORIA, access=mmap.ACCESS_READ)
            self.errore = None
            return True
        except Exception as e:
            self._mm = None
            self.errore = "memoria LMU non trovata (%s)" % e
            return False

    def chiudi(self):
        try:
            if self._mm:
                self._mm.close()
        except Exception:
            pass
        self._mm = None

    def problema(self):
        """Frase semplice per Otto se LMU e' aperto ma non manda dati."""
        if self._mm is not None or not self.errore:
            return None
        return ("Le Mans Ultimate non sta mandando dati a Simapex. In gioco vai su Impostazioni > Gameplay, "
                "metti \"Enable Plugins\" su ON e riavvia il gioco.")

    def stato(self):
        """Finche' MAPPA e' vuota non si inventa niente: gioco riconosciuto, dati non ancora letti."""
        s = {"gioco": "Le Mans Ultimate", "collegato": False, "mappa_trovata": self._mm is not None}
        if not (self._mm is not None and MAPPA):
            return s
        import struct
        for campo, (off, fmt) in MAPPA.items():
            try:
                s[campo] = struct.unpack_from(fmt, self._mm, off)[0]
            except Exception:
                s[campo] = None
        s["collegato"] = True
        return s

    def registra_istantanea(self, cartella, etichetta=""):
        """Salva una copia compressa della memoria (per ricavare gli indirizzi dei dati)."""
        if not self.apri():
            return None
        self._mm.seek(0)
        dati = self._mm.read(GRANDEZZA_LETTURA)
        os.makedirs(cartella, exist_ok=True)
        nome = os.path.join(cartella, "lmu_%s_%s.json" % (time.strftime("%Y%m%d_%H%M%S"), etichetta or "x"))
        with open(nome, "w") as f:
            json.dump({"ora": time.time(), "etichetta": etichetta, "byte": len(dati),
                       "dati": base64.b64encode(zlib.compress(dati, 6)).decode()}, f)
        return nome
