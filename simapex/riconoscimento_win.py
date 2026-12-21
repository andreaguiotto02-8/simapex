# -*- coding: utf-8 -*-
"""r02: riconoscimento vocale di Windows con un elenco di frasi fisse (grammatica), senza rete e senza IA.

Un piccolo programma PowerShell resta acceso con il riconoscimento ITALIANO già caricato (System.Speech): riceve l'audio
(16 kHz, 16 bit, mono) e restituisce la frase dell'elenco che ha riconosciuto con quanto è sicuro. Se sul PC non c'è il
riconoscimento italiano, o qualcosa non parte, `pronto` resta falso e la radio usa Gemini: mai bloccante, mai un errore a voce.
Obiettivo: meno di mezzo secondo dalla fine della frase."""
import atexit
import base64
import os
import subprocess
import sys
import threading
import time

from . import risposte_radio

SOGLIA = 0.70           # sotto questa sicurezza la frase si manda a Gemini
ATTESA_AVVIO = 25.0     # secondi per caricare il riconoscimento (in sottofondo)
ATTESA_RISPOSTA = 1.6   # oltre, si passa a Gemini

SCRIPT = r"""param([string]$grammatica)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
try {
  Add-Type -AssemblyName System.Speech
  $frasi = @(Get-Content -LiteralPath $grammatica -Encoding UTF8 | Where-Object { $_ })
  $info = $null
  foreach ($r in [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()) { if ($r.Culture.Name -like 'it*') { $info = $r; break } }
  if (-not $info) { 'NO_IT'; exit 0 }
  $e = New-Object System.Speech.Recognition.SpeechRecognitionEngine($info)
  $c = New-Object System.Speech.Recognition.Choices
  foreach ($f in $frasi) { $c.Add($f) }
  $gb = New-Object System.Speech.Recognition.GrammarBuilder
  $gb.Culture = $info.Culture
  $gb.Append($c)
  $e.LoadGrammar((New-Object System.Speech.Recognition.Grammar($gb)))
  $fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
  'PRONTO'
} catch { 'ERRORE'; exit 0 }
while (($riga = [Console]::In.ReadLine()) -ne $null) {
  $id = '0'
  try {
    $p = $riga.Split(' ')
    $id = $p[0]
    $b = [Convert]::FromBase64String($p[1])
    $ms = New-Object System.IO.MemoryStream(, $b)
    $e.SetInputToAudioStream($ms, $fmt)
    $r = $e.Recognize([TimeSpan]::FromSeconds(3))
    if ($r -and $r.Text) { 'RIS ' + $id + ' ' + [string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:0.00}', $r.Confidence) + ' ' + $r.Text }
    else { 'RIS ' + $id + ' 0 -' }
  } catch { 'RIS ' + $id + ' 0 -' }
}
"""


class Riconoscitore:
    def __init__(self, cartella, log=None, comando=None):
        self.cartella = cartella
        self.log = log or (lambda m: None)
        self._comando = comando         # per le prove: lista di argomenti di un programma finto con lo stesso protocollo
        self.stato = "spento"           # spento | avvio | pronto | no_it | errore
        self._p = None
        self._lock = threading.Lock()
        self._cond = threading.Condition()
        self._risposte = {}
        self._n = 0
        self.ultimo_ms = None

    @property
    def pronto(self):
        return self.stato == "pronto"

    def avvia(self):
        """Non blocca: carica tutto in un filo a parte. Su altri sistemi o senza riconoscimento italiano resta spento."""
        if self.stato not in ("spento", "errore"):
            return
        if self._comando is None and not sys.platform.startswith("win"):
            self.stato = "no_it"
            return
        self.stato = "avvio"
        threading.Thread(target=self._avvia, daemon=True).start()

    def _avvia(self):
        try:
            if self._comando is not None:
                cmd = list(self._comando)
            else:
                os.makedirs(self.cartella, exist_ok=True)
                script = os.path.join(self.cartella, "riconoscimento.ps1")
                gram = os.path.join(self.cartella, "grammatica.txt")
                with open(script, "w", encoding="utf-8-sig") as f:
                    f.write(SCRIPT)
                with open(gram, "w", encoding="utf-8") as f:
                    f.write("\n".join(dict.fromkeys(risposte_radio.normalizza(fr) for fr, _ in risposte_radio.tutte_le_frasi())) + "\n")
                cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script, gram]
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self._p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       creationflags=flags)
            atexit.register(self.chiudi)
            threading.Thread(target=self._leggi, daemon=True).start()
            fine = time.time() + ATTESA_AVVIO
            with self._cond:
                while self.stato == "avvio" and time.time() < fine:
                    self._cond.wait(0.2)
            if self.stato == "avvio":
                self.stato = "errore"
                self.log("riconoscimento di Windows: non parte entro %d s, uso Gemini" % ATTESA_AVVIO)
                self.chiudi()
        except Exception as e:
            self.stato = "errore"
            self.log("riconoscimento di Windows: non disponibile (%s)" % e)

    def _leggi(self):
        try:
            for riga in self._p.stdout:
                t = riga.decode("utf-8", "replace").strip()
                with self._cond:
                    if t == "PRONTO":
                        self.stato = "pronto"
                        self.log("riconoscimento di Windows: italiano pronto")
                    elif t == "NO_IT":
                        self.stato = "no_it"
                        self.log("riconoscimento di Windows: manca l'italiano, uso Gemini")
                    elif t == "ERRORE":
                        self.stato = "errore"
                        self.log("riconoscimento di Windows: non disponibile su questo PC, uso Gemini")
                    elif t.startswith("RIS "):
                        p = t.split(" ", 3)
                        if len(p) >= 4:
                            self._risposte[p[1]] = (p[3], p[2])
                    self._cond.notify_all()
        except Exception:
            pass
        with self._cond:
            if self.stato in ("avvio", "pronto"):
                self.stato = "errore"
            self._cond.notify_all()

    def riconosci(self, wav, attesa=ATTESA_RISPOSTA):
        """(codice, sicurezza, testo) della domanda fissa riconosciuta, oppure None (non pronto, non sicuro, non in elenco)."""
        if not self.pronto or self._p is None or len(wav) < 1000:
            return None
        pcm = wav[44:] if wav[:4] == b"RIFF" else wav
        with self._lock:
            self._n += 1
            ident = str(self._n)
            t0 = time.time()
            try:
                self._p.stdin.write(("%s %s\n" % (ident, base64.b64encode(pcm).decode("ascii"))).encode("ascii"))
                self._p.stdin.flush()
            except Exception:
                self.stato = "errore"
                return None
            with self._cond:
                while ident not in self._risposte and time.time() - t0 < attesa and self.pronto:
                    self._cond.wait(0.05)
                r = self._risposte.pop(ident, None)
            self.ultimo_ms = int((time.time() - t0) * 1000)
        if not r or r[0] == "-":
            return None
        try:
            conf = float(r[1])
        except ValueError:
            return None
        cod = risposte_radio.capisci(r[0])
        return (cod, conf, r[0]) if cod and conf >= SOGLIA else None

    def chiudi(self):
        p, self._p = self._p, None
        if p is not None:
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.kill()
            except Exception:
                pass
