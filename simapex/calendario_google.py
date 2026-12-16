# -*- coding: utf-8 -*-
"""q25: le gare a cui Otto e' iscritto vanno DA SOLE nel suo Google Calendar principale.

Come (il metodo piu' semplice e sicuro, senza password ne' chiavi Google sul PC):
- Otto mette UNA volta un piccolo script nel PROPRIO account Google (Apps Script, il testo lo crea Simapex qui sotto);
  lo script gira nel suo account, con il suo permesso «Calendario», e ascolta SOLO chi conosce una chiave casuale
  generata sul PC (resta nelle impostazioni del PC: mai in git, mai online);
- Simapex manda all'indirizzo dello script l'elenco delle gare future (titolo, ora, pista, programma, link):
  lo script crea quelle nuove, aggiorna quelle cambiate, toglie quelle future di campionati tolti, riconosce quelle
  gia' messe dalla chat (descrizione «(da Simapex)» + link) e le adotta, senza doppioni;
- si manda solo quando l'elenco cambia (o ogni 6 ore), mai in pista; senza rete si riprova dopo mezz'ora.
Qui non c'e' rete a meno che non si passi `manda`: i test usano un finto."""
import datetime
import hashlib
import json
import os
import re
import secrets
import time
import urllib.parse
import urllib.request

FILE = "calendario_google.json"
OGNI = 6 * 3600
RIPROVA = 30 * 60
MAX_EVENTI = 80
_URL = re.compile(r"^https://script\.google\.com/macros/s/[A-Za-z0-9_-]{10,200}/exec$")
_BREVI = {"Le Mans Ultimate": "LMU", "ACC": "ACC", "F1 25": "F1 25"}


def nuova_chiave():
    return secrets.token_urlsafe(24)


def url_valido(u):
    u = str(u or "").strip()
    return u if _URL.match(u) else ""


def pista_corta(p):
    t = re.sub(r"\s*\(.*?\)", "", str(p or "")).strip()
    return re.split(r"\s+[-–—]\s+|,", t)[0].strip()


def _fine(e):
    dt = datetime.datetime.strptime(e["inizio_utc"][:19], "%Y-%m-%dT%H:%M:%S")
    return dt, dt + datetime.timedelta(minutes=int(e.get("durata_min") or 90))


def costruisci(gare, ora=None):
    """Le gare iscritte e future -> elenco di eventi per lo script. Chiave stabile per gara: l'id della gara (es. sgc30248-1)."""
    ora = ora or datetime.datetime.utcnow()
    out = []
    for e in gare:
        if not e.get("iscritto") or not e.get("inizio_utc"):
            continue
        try:
            ini, fin = _fine(e)
        except Exception:
            continue
        if fin < ora:
            continue
        gioco = _BREVI.get(e.get("gioco"), e.get("gioco") or "")
        camp, turno = e.get("nome", ""), e.get("turno")
        m = re.match(r"^(.*) · gara (\d+) di (\d+)$", camp)
        tot = 0
        if m:
            camp, turno, tot = m.group(1), int(m.group(2)), int(m.group(3))
        pista = pista_corta(e.get("pista"))
        etichetta = "%s (%s%s)" % (pista, camp, ", %d/%d" % (turno, tot) if tot else "") if pista else camp
        riga = " · ".join(x for x in [e.get("gioco", ""), ", ".join(e.get("classi") or [])] if x)
        prog = ", ".join("%s %s" % (s.get("tipo", ""), re.sub(r"(\d+)\s*m$", r"\1 min", str(s.get("durata", "")).strip())) for s in e.get("sessioni") or [])
        desc = (riga + (" · " + prog if prog else "") + ".\n" if (riga or prog) else "") + (e.get("link") or "") + "\n(da Simapex)"
        out.append({"k": str(e.get("id")), "titolo": ("Gara %s · %s" % (gioco, etichetta)).strip(), "inizio": ini.isoformat() + "Z", "fine": fin.isoformat() + "Z",
                    "luogo": str(e.get("pista") or ""), "descrizione": desc, "link": e.get("link") or "", "turno": int(turno or 0), "tot": tot})
    out.sort(key=lambda x: x["inizio"])
    return out[:MAX_EVENTI]


def firma(eventi):
    return hashlib.sha256(json.dumps(eventi, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def carica(cartella):
    try:
        with open(os.path.join(cartella, FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def salva(cartella, d):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, FILE), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def manda(url, chiave, azione, eventi=None, timeout=40):
    """POST all'indirizzo dello script. Apps Script risponde con un reindirizzamento: urllib lo segue da solo. Ritorna il dizionario di risposta."""
    corpo = json.dumps({"chiave": chiave, "azione": azione, "eventi": eventi or [], "completo": True}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=corpo, headers={"Content-Type": "text/plain; charset=utf-8", "User-Agent": "Simapex"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(200000).decode("utf-8", "replace"))


def _errore(e):
    code = getattr(e, "code", 0)
    if code in (401, 403):
        return "Google non ha lasciato entrare lo script: rifai la pubblicazione con «Chiunque» (vedi i passi)."
    return "Non riesco a parlare con lo script di Google (internet?). Riprovo fra poco."


def prova(cartella, url, chiave, post=manda):
    """Controlla che lo script risponda e conosca la chiave. Ritorna {'ok','errore'}."""
    try:
        r = post(url, chiave, "prova")
    except Exception as e:
        return {"ok": False, "errore": _errore(e)}
    if r.get("ok"):
        return {"ok": True, "errore": ""}
    return {"ok": False, "errore": "Lo script risponde ma non riconosce la chiave: incolla di nuovo tutto il codice che ti ho preparato." if r.get("errore") == "chiave" else "Lo script ha dato un errore: " + str(r.get("errore", ""))[:120]}


def sincronizza(cartella, url, chiave, gare, ora=None, post=manda, forza=False):
    """Manda l'elenco se e' cambiato (o ogni 6 ore); dopo un errore riprova fra mezz'ora. Mai un'eccezione. Ritorna lo stato scritto."""
    ora = ora or time.time()
    st = carica(cartella)
    eventi = costruisci(gare, datetime.datetime.utcfromtimestamp(ora))
    f = firma(eventi)
    if not forza:
        if st.get("errore") and ora - st.get("t", 0) < RIPROVA:
            return st
        if not st.get("errore") and st.get("firma") == f and ora - st.get("t", 0) < OGNI:
            return st
    try:
        r = post(url, chiave, "sync", eventi)
        if not r.get("ok"):
            raise ValueError(r.get("errore") or "errore")
        st = {"t": ora, "firma": f, "errore": "", "n": len(eventi), "creati": r.get("creati", 0), "aggiornati": r.get("aggiornati", 0),
              "adottati": r.get("adottati", 0), "tolti": r.get("tolti", 0), "ultimo_ok": ora}
    except Exception as e:
        msg = "Lo script ha rifiutato l'elenco." if isinstance(e, ValueError) else _errore(e)
        st = dict(st, t=ora, errore=msg)
    try:
        salva(cartella, st)
    except Exception:
        pass
    return st


def script_testo(chiave):
    """Il codice che Otto incolla nel suo Apps Script. La chiave e' dentro: il testo si mostra solo sul PC."""
    return SCRIPT.replace("__CHIAVE__", chiave)


SCRIPT = r"""// Simapex: mette le tue gare nel tuo Google Calendar. Non cambiare niente, incolla tutto.
var CHIAVE = '__CHIAVE__';
var TAG = 'simapex';
function risposta(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function doGet() { return risposta({ ok: true, nota: 'Simapex' }); }
function doPost(e) {
  try {
    var d = JSON.parse(e.postData.contents);
    if (d.chiave !== CHIAVE) return risposta({ ok: false, errore: 'chiave' });
    if (d.azione === 'prova') return risposta({ ok: true });
    return risposta(sincronizza(d));
  } catch (x) { return risposta({ ok: false, errore: String(x).slice(0, 150) }); }
}
function sincronizza(d) {
  var cal = CalendarApp.getDefaultCalendar();
  var adesso = new Date();
  var fino = new Date(adesso.getTime() + 450 * 86400000);
  var nostri = cal.getEvents(adesso, fino).filter(function (ev) {
    return ev.getTag(TAG) || String(ev.getDescription()).indexOf('(da Simapex)') >= 0;
  });
  var usati = {}, r = { ok: true, creati: 0, aggiornati: 0, adottati: 0, tolti: 0 };
  (d.eventi || []).forEach(function (x) {
    var ini = new Date(x.inizio), fin = new Date(x.fine);
    if (fin < adesso) return;
    var ev = null, i;
    for (i = 0; i < nostri.length && !ev; i++) if (nostri[i].getTag(TAG) === x.k && !usati[nostri[i].getId()]) ev = nostri[i];
    if (!ev) {
      for (i = 0; i < nostri.length && !ev; i++) {
        var o = nostri[i];
        if (o.getTag(TAG) || usati[o.getId()]) continue;
        var stessoLink = x.link && String(o.getDescription()).indexOf(x.link) >= 0;
        var stessoTurno = x.tot && String(o.getTitle()).indexOf(', ' + x.turno + '/' + x.tot + ')') >= 0;
        if (stessoLink && (stessoTurno || !x.tot || o.getStartTime().getTime() === ini.getTime())) ev = o;
      }
      if (ev) r.adottati++;
    }
    if (!ev) {
      ev = cal.createEvent(x.titolo, ini, fin, { location: x.luogo, description: x.descrizione });
      r.creati++;
    } else if (ev.getTitle() !== x.titolo || ev.getStartTime().getTime() !== ini.getTime() || ev.getEndTime().getTime() !== fin.getTime() ||
               ev.getLocation() !== x.luogo || ev.getDescription() !== x.descrizione) {
      ev.setTitle(x.titolo); ev.setTime(ini, fin); ev.setLocation(x.luogo); ev.setDescription(x.descrizione);
      r.aggiornati++;
    }
    ev.setTag(TAG, x.k);
    usati[ev.getId()] = true;
  });
  var daTogliere = nostri.filter(function (ev) { return !usati[ev.getId()]; });
  if (d.completo && daTogliere.length <= 25) {
    daTogliere.forEach(function (ev) { ev.deleteEvent(); r.tolti++; });
  }
  return r;
}
"""
