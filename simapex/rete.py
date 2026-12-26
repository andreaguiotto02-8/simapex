# -*- coding: utf-8 -*-
"""Collegamento telefono-PC nella rete di casa.

Qui ci sono solo pezzi piccoli e senza effetti sul gioco: chiave di accoppiamento, controllo che la richiesta arrivi
dalla rete di casa, vista condivisa tra PC e telefono (cosa si mostra e a che passo si e'), codice QR.
Il server vero (che ascolta sulla rete di casa) e' in server.py."""
import hmac
import ipaddress
import secrets
import socket
import threading
import time

PORTA_RETE = 8766          # la porta del telefono (quella del PC, solo locale, e' un'altra)


# ---------- chiave di accoppiamento e rete di casa ----------

def nuova_chiave():
    return secrets.token_urlsafe(16)


def chiave_valida(attesa, ricevuta):
    """Confronto a tempo costante. Chiave vuota = mai valida."""
    if not attesa or not ricevuta:
        return False
    return hmac.compare_digest(str(attesa).encode("utf-8"), str(ricevuta).encode("utf-8"))


def indirizzo_di_casa(indirizzo):
    """Vero solo per indirizzi della rete locale (192.168.x.x, 10.x.x.x, 172.16-31.x.x, 169.254.x.x) o del PC stesso."""
    try:
        a = ipaddress.ip_address(str(indirizzo).split("%")[0])
        if getattr(a, "ipv4_mapped", None):
            a = a.ipv4_mapped
        return bool(a.is_loopback or a.is_private or a.is_link_local) and not a.is_multicast
    except ValueError:
        return False


def indirizzi_locali():
    """Indirizzi IPv4 del PC nella rete di casa, il piu probabile per primo."""
    trovati = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("10.255.255.255", 9))      # nessun pacchetto parte: serve solo per sapere quale scheda si userebbe
        trovati.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in trovati:
                trovati.append(ip)
    except Exception:
        pass
    return [ip for ip in trovati if indirizzo_di_casa(ip) and not ip.startswith("127.") and not ip.startswith("169.254.")]


def nome_pc():
    try:
        return socket.gethostname()
    except Exception:
        return ""


def indirizzo_telefono(porta=PORTA_RETE, chiave="", ip=None):
    """Indirizzo da aprire sul telefono. La chiave sta dopo il # : non viaggia mai nella rete come richiesta."""
    ip = ip or (indirizzi_locali() or [""])[0]
    if not ip:
        return ""
    return "http://%s:%d/m%s" % (ip, porta, ("#t=" + chiave) if chiave else "")


PAGINA_TELEFONO = "https://andreaguiotto02-8.github.io/simapex/telefono/"


def url_abbinamento(chiave, ip):
    """Quello che sta nel codice da inquadrare: apre l'app del telefono, che si ricorda PC e chiave.
    Tutto dopo il # resta nel telefono: non viene mai spedito a internet."""
    return "%s#c=%s&ip=%s" % (PAGINA_TELEFONO, chiave, ip)


class Limitatore:
    """Dopo troppi tentativi con la chiave sbagliata da uno stesso indirizzo, per un po' non si risponde piu."""

    def __init__(self, massimo=15, finestra=60.0):
        self.massimo, self.finestra = massimo, finestra
        self._v = {}
        self._l = threading.Lock()

    def sbagliato(self, ip, ora=None):
        ora = ora or time.time()
        with self._l:
            v = [t for t in self._v.get(ip, []) if ora - t < self.finestra]
            v.append(ora)
            self._v[ip] = v

    def bloccato(self, ip, ora=None):
        ora = ora or time.time()
        with self._l:
            return len([t for t in self._v.get(ip, []) if ora - t < self.finestra]) >= self.massimo


# ---------- vista condivisa: cosa mostra il PC e a che passo si e' ----------

CAMPI_VISTA = {"schermo": str, "gioco": str, "df_passo": int, "cruscotto": bool, "voce": bool, "segui": bool, "box": dict, "ing": str}
SCHERMI = ("guida", "adesso", "dafare", "carriera", "setup", "confronto", "volante", "sessioni", "pronto", "impostazioni")


class Vista:
    """Piccolo stato condiviso. Chi lo cambia (telefono o PC) fa salire `rev`; chi aspetta si sveglia subito."""

    def __init__(self):
        self._c = threading.Condition()
        self.rev = 1
        self.d = {"schermo": "adesso", "gioco": "", "df_passo": -1, "cruscotto": False, "voce": True, "segui": False,
                  "box": {}, "ing": "", "leggi": 0, "aggiorna": 0, "da": ""}

    def copia(self):
        with self._c:
            d = dict(self.d)
            d["rev"] = self.rev
            return d

    def cambia(self, patch, da=""):
        """patch: solo i campi noti, con il tipo giusto. Restituisce la vista nuova. `leggi` (numero) chiede al PC di leggere il passo."""
        with self._c:
            mod = False
            for k, tipo in CAMPI_VISTA.items():
                if k not in patch:
                    continue
                v = patch[k]
                if tipo is bool:
                    v = bool(v)
                elif tipo is int:
                    try:
                        v = max(-1, min(60, int(v)))
                    except (TypeError, ValueError):
                        continue
                elif tipo is str:
                    v = str(v)[:40]
                    if k == "schermo" and v not in SCHERMI:
                        continue
                    if k == "gioco" and v not in ("", "Le Mans Ultimate", "ACC", "F1 25"):
                        continue
                    if k == "ing" and v not in ("", "parla", "appunti", "muto"):      # h01: Ingegnere Parla / Solo appunti / Muto
                        continue
                elif tipo is dict:
                    if not isinstance(v, dict):
                        continue
                    v = {str(a)[:20]: str(b)[:600] for a, b in list(v.items())[:6]}
                if self.d.get(k) != v:
                    self.d[k] = v
                    mod = True
            for contatore in ("leggi", "aggiorna"):      # «leggi il passo» e «ricarica i dati»: contano le richieste
                if patch.get(contatore):
                    self.d[contatore] = self.d.get(contatore, 0) + 1
                    mod = True
            if mod:
                self.d["da"] = str(da)[:12]
                self.rev += 1
                self._c.notify_all()
            d = dict(self.d)
            d["rev"] = self.rev
            return d

    def aspetta(self, rev, secondi=20.0):
        """Aspetta che la vista sia piu nuova di `rev` (al massimo `secondi`). Restituisce la vista."""
        fine = time.time() + secondi
        with self._c:
            while self.rev <= rev:
                resto = fine - time.time()
                if resto <= 0:
                    break
                self._c.wait(resto)
        return self.copia()


# ---------- codice QR (versioni 1-6, correzione livello L, testo a byte) ----------
# (byte dati per blocco, byte di correzione per blocco, blocchi) ; versione = indice + 1
_QR_L = [(19, 7, 1), (34, 10, 1), (55, 15, 1), (80, 20, 1), (108, 26, 1), (68, 18, 2)]
_ALLINEA = {2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34]}

_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _rs_gen(n):
    g = [1]
    for i in range(n):
        nuovo = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            nuovo[j] ^= c
            if c:
                nuovo[j + 1] ^= _EXP[_LOG[c] + i]
        g = nuovo
    return g


def _rs_resto(dati, n):
    g = _rs_gen(n)
    r = list(dati) + [0] * n
    for i in range(len(dati)):
        c = r[i]
        if c:
            for j in range(1, len(g)):
                if g[j]:
                    r[i + j] ^= _EXP[_LOG[g[j]] + _LOG[c]]
    return r[len(dati):]


def _bch(valore, gen, bit_gen, bit_dati):
    v = valore << (bit_gen - 1)
    for i in range(bit_dati - 1, -1, -1):
        if v & (1 << (i + bit_gen - 1)):
            v ^= gen << i
    return (valore << (bit_gen - 1)) | v


def qr_matrice(testo):
    """Matrice del codice QR (lista di liste di 0/1). Solleva ValueError se il testo e' troppo lungo."""
    dati = testo.encode("utf-8")
    ver = None
    for i, (d, e, b) in enumerate(_QR_L):
        if len(dati) <= d * b - 2:
            ver = i + 1
            break
    if ver is None:
        raise ValueError("testo troppo lungo")
    d_blocco, e_blocco, n_blocchi = _QR_L[ver - 1]
    capienza = d_blocco * n_blocchi
    bit = "0100" + format(len(dati), "08b") + "".join(format(c, "08b") for c in dati)
    bit += "0" * min(4, capienza * 8 - len(bit))
    bit += "0" * (-len(bit) % 8)
    cw = [int(bit[i:i + 8], 2) for i in range(0, len(bit), 8)]
    pad = [0xEC, 0x11]
    while len(cw) < capienza:
        cw.append(pad[(len(cw) - len(bit) // 8) % 2])
    blocchi = [cw[i * d_blocco:(i + 1) * d_blocco] for i in range(n_blocchi)]
    ecs = [_rs_resto(b, e_blocco) for b in blocchi]
    finale = []
    for i in range(d_blocco):
        for b in blocchi:
            finale.append(b[i])
    for i in range(e_blocco):
        for e in ecs:
            finale.append(e[i])
    n = 17 + 4 * ver
    M = [[None] * n for _ in range(n)]
    F = [[False] * n for _ in range(n)]      # celle di funzione (non si maschera)

    def metti(r, c, v):
        if 0 <= r < n and 0 <= c < n:
            M[r][c] = v
            F[r][c] = True

    def cerchio(r0, c0):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    v = 1 if (dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)) else 0
                else:
                    v = 0
                metti(r, c, v)
    cerchio(0, 0)
    cerchio(0, n - 7)
    cerchio(n - 7, 0)
    for i in range(8, n - 8):
        metti(6, i, 1 if i % 2 == 0 else 0)
        metti(i, 6, 1 if i % 2 == 0 else 0)
    pos = _ALLINEA.get(ver, [])
    for r in pos:
        for c in pos:
            if (r == 6 and c == 6) or (r == 6 and c == pos[-1]) or (r == pos[-1] and c == 6):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    metti(r + dr, c + dc, 1 if max(abs(dr), abs(dc)) != 1 else 0)
    metti(4 * ver + 9, 8, 1)
    for i in range(9):          # zone del formato (riempite dopo)
        for (r, c) in ((8, i), (i, 8)):
            if not F[r][c]:
                metti(r, c, 0)
    for i in range(8):
        for (r, c) in ((8, n - 1 - i), (n - 1 - i, 8)):
            if not F[r][c]:
                metti(r, c, 0)
    flusso = []
    for byte in finale:
        for k in range(7, -1, -1):
            flusso.append((byte >> k) & 1)
    # posizionamento a zig-zag
    idx = 0
    su = True
    col = n - 1
    while col > 0:
        if col == 6:
            col -= 1
        righe = range(n - 1, -1, -1) if su else range(n)
        for r in righe:
            for c in (col, col - 1):
                if not F[r][c]:
                    M[r][c] = flusso[idx] if idx < len(flusso) else 0
                    idx += 1
        su = not su
        col -= 2
    maschere = [lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0, lambda r, c: (r + c) % 3 == 0,
                lambda r, c: (r // 2 + c // 3) % 2 == 0, lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
                lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0, lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0]

    def con_maschera(k):
        R = [riga[:] for riga in M]
        for r in range(n):
            for c in range(n):
                if not F[r][c] and maschere[k](r, c):
                    R[r][c] ^= 1
        formato = _bch((0b01 << 3) | k, 0x537, 11, 5) ^ 0x5412        # livello L = 01
        for i in range(15):
            v = (formato >> i) & 1
            R[i if i < 6 else i + 1 if i < 8 else n - 15 + i][8] = v
            if i < 8:
                R[8][n - i - 1] = v
            elif i < 9:
                R[8][7] = v
            else:
                R[8][15 - i - 1] = v
        R[n - 8][8] = 1
        return R

    def penalita(R):
        p = 0
        for linee in (R, [list(x) for x in zip(*R)]):
            for riga in linee:
                corsa = 1
                for i in range(1, n):
                    if riga[i] == riga[i - 1]:
                        corsa += 1
                    else:
                        if corsa >= 5:
                            p += corsa - 2
                        corsa = 1
                if corsa >= 5:
                    p += corsa - 2
        for r in range(n - 1):
            for c in range(n - 1):
                if R[r][c] == R[r + 1][c] == R[r][c + 1] == R[r + 1][c + 1]:
                    p += 3
        pat = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
        for linee in (R, [list(x) for x in zip(*R)]):
            for riga in linee:
                for i in range(n - 10):
                    s = riga[i:i + 11]
                    if s == pat or s == pat[::-1]:
                        p += 40
        scuri = sum(sum(riga) for riga in R)
        p += (abs(scuri * 100 // (n * n) - 50) // 5) * 10
        return p
    return min((con_maschera(k) for k in range(8)), key=penalita)


def qr_svg(testo, lato=280):
    """Codice QR come immagine SVG (nero su bianco, con margine)."""
    m = qr_matrice(testo)
    n = len(m)
    q = 4
    pezzi = []
    for r in range(n):
        c = 0
        while c < n:
            if m[r][c]:
                s = c
                while c < n and m[r][c]:
                    c += 1
                pezzi.append("M%d %dh%dv1h-%dz" % (s + q, r + q, c - s, c - s))
            else:
                c += 1
    d = n + 2 * q
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges">'
            '<rect width="%d" height="%d" fill="#fff"/><path d="%s" fill="#000"/></svg>') % (d, d, lato, lato, d, d, "".join(pezzi))
