# -*- coding: utf-8 -*-
"""Riassunto per la pagina telefono: piste, giri migliori, progressi, tempo da raggiungere, prossimo passo.
Viene mandato al deposito dati ogni 2-3 minuti mentre Simapex è aperto (solo lettura dal telefono)."""
import json
import os
import time

from . import benzina_gara, classi, coach, community, corso, giochi, livelli, obiettivi, sessioni_gioco, tracce
from .squadra import annota_gare
from .telemetria import formatta_tempo

FILE_DATI = "pc/telefono.json"
PAUSA_SESSIONE = 20 * 60      # più di 20 minuti senza giri = un'altra sessione
MAX_SESSIONI = 30             # per auto e pista
TIPI = {0: "Prove", 1: "Qualifica", 2: "Gara"}
RUOTE = {"ant_sx": "anteriore sinistra", "ant_dx": "anteriore destra", "post_sx": "posteriore sinistra", "post_dx": "posteriore destra"}


def sessioni(lst):
    """Giri (dal più vecchio) divisi in sessioni: stesso tipo e meno di 20 minuti tra un giro e l'altro. Dalla più recente."""
    out = []
    for g in lst:
        ts = g.get("ts") or 0
        s = out[-1] if out else None
        if s and g.get("sess") == s["_sess"] and ts - s["_fine"] <= PAUSA_SESSIONE:
            s["giri"] += 1
            s["migliore_ms"] = min(s["migliore_ms"], g["tempo_ms"])
            s["_fine"] = ts
        else:
            out.append({"ts": ts, "tipo": TIPI.get(g.get("sess"), "Sessione"), "giri": 1, "migliore_ms": g["tempo_ms"],
                        "_sess": g.get("sess"), "_fine": ts})
    for s in out:
        del s["_sess"], s["_fine"]
    return list(reversed(out))[:MAX_SESSIONI]


def punti_deboli(lst):
    """Al massimo 2 frasi corte sugli ultimi 20 giri: dove blocchi le ruote e quanto sei costante."""
    ultimi = lst[-20:]
    out = []
    zone, ruote, n = {}, {}, 0
    for g in ultimi:
        for b in g.get("blocchi") or []:
            n += 1
            ruote[b.get("ruota")] = ruote.get(b.get("ruota"), 0) + 1
            p = b.get("pos")
            if isinstance(p, (int, float)) and 0 <= p <= 1:
                z = coach._parte_giro(min(24, int(p * 25)))
                zone[z] = zone.get(z, 0) + 1
    if n >= 3:
        frase = "%d bloccaggi in %d giri" % (n, len(ultimi))
        if zone:
            frase += ", soprattutto " + max(zone, key=zone.get)
        r = max(ruote, key=ruote.get) if ruote else None
        if r:
            frase += " (%s)" % RUOTE.get(r, r)
        out.append(frase + ".")
    mig = min(x["tempo_ms"] for x in ultimi)
    puliti = sorted(x["tempo_ms"] for x in ultimi if x["tempo_ms"] <= mig * 1.07)
    if len(puliti) >= 3 and (puliti[-1] - puliti[0]) > 800:
        out.append("Costanza: %.1f s tra il giro pulito più veloce e il più lento." % ((puliti[-1] - puliti[0]) / 1000.0))
    return out


def costruisci(cartella, giri, versione, adesso=None, giri_pieni=None):
    adesso = adesso or time.time()
    per = {}
    try:
        note_otto = corso.commenti(cartella)
    except Exception:
        note_otto = []
    for g in giri or []:
        if g.get("tempo_ms") and g.get("auto") and g.get("pista"):
            per.setdefault((g["auto"], g["pista"]), []).append(g)
    piste = []
    for (auto, pista), lst in per.items():
        lst = sorted(lst, key=lambda x: x.get("ts") or 0)
        mig = min(x["tempo_ms"] for x in lst)
        ultimi = [x["tempo_ms"] for x in lst[-10:]]
        giorni = {}
        for x in lst:
            gg = time.strftime("%Y-%m-%d", time.localtime(x.get("ts") or 0))
            giorni[gg] = min(giorni.get(gg, 10 ** 9), x["tempo_ms"])
        progressi = [{"giorno": k, "migliore_ms": giorni[k]} for k in sorted(giorni)][-8:]
        con_classe = next((x for x in reversed(lst) if x.get("classe")), lst[-1])
        ses = sessioni(lst)
        voce = {"auto": auto, "pista": pista, "gioco": giochi.di(lst[-1]), "classe": classi.di(con_classe), "giri": len(lst),
                "migliore_ms": mig, "migliore": formatta_tempo(mig),
                "ultimo": formatta_tempo(lst[-1]["tempo_ms"]), "ultimi_ms": ultimi, "progressi": progressi,
                "ultimo_ts": lst[-1].get("ts") or 0, "sessioni": ses, "deboli": punti_deboli(lst)}
        try:      # k02: numeri per il calcolatore di carburante (consumo, energia, tempo medio): mai fuori posto se manca qualcosa
            cb = benzina_gara.per_telefono(giri_pieni if giri_pieni is not None else giri, auto, pista)
            if cb:
                voce["carb"] = cb
        except Exception:
            pass
        if voce["gioco"] == giochi.LMU:      # q17: livello rispetto ai tempi della community (solo se pista e classe si abbinano con certezza)
            lv = livelli.livello(cartella, pista, voce["classe"], auto, mig)
            if lv:
                voce["livello"] = lv
        nome = next((x.get("nome_auto") for x in reversed(lst) if x.get("nome_auto")), "")
        if nome:
            voce["nome_auto"] = str(nome)[:60]
        if ses:      # le note dell'ingegnere sull'ultima sessione (le stesse del coach di fine sessione)
            ultima = [x for x in lst if (x.get("ts") or 0) >= ses[0]["ts"]]
            r = coach.riepilogo(ultima)
            if r:
                voce["note"] = r["righe"][1:]
        tue = [c for c in note_otto if c.get("auto") == auto and c.get("pista") == pista][-2:]
        if tue:
            voce["tue_note"] = [{"ora": c.get("ora", ""), "testo": str(c.get("testo", ""))[:300]} for c in tue]
        c = community.stato(cartella, auto, pista, mig)
        if c:
            voce["community"] = {k: c.get(k) for k in ("primo_ms", "mediana_ms", "ultimo_ms", "pct_primo", "pct_mediana", "testo")}
        ob = obiettivi.carica(cartella).get("%s|%s" % (auto, pista)) or {}
        o = ob.get("obiettivo")
        if o:
            voce["obiettivo"] = {"fase": o.get("fase"), "titolo": o.get("titolo"), "testo": o.get("testo"), "esito": ob.get("esito", "")}
        piste.append(voce)
    piste.sort(key=lambda x: -x["ultimo_ts"])
    def passo(p):
        if p.get("obiettivo"):
            return p["obiettivo"]["testo"]
        return "Fai 5 giri puliti di fila."
    prossimo = passo(piste[0]) if piste else ""
    per_gioco = {}
    for p in piste:      # piste è già dalla più recente: il primo di ogni gioco è l'ultimo guidato in quel gioco
        per_gioco.setdefault(p["gioco"], passo(p))
    try:      # q29c: sessioni di gioco con gli stint (tutti i giri, anche quelli sporchi, solo da vedere)
        sg = sessioni_gioco.sessioni_per_telefono(giri_pieni if giri_pieni is not None else giri, sessioni_gioco.settori_di_tracce(tracce.Tracce(os.path.join(cartella, "tracce"))))
    except Exception:
        sg = []
    return {"aggiornato": int(adesso), "versione": versione, "piste": piste, "prossimo_passo": prossimo, "prossimo_per_gioco": per_gioco,
            "sessioni_gioco": sg,
            "calendario": annota_gare(sorted(carica_calendario(cartella) + _gare_simgrid(cartella), key=lambda x: str(x.get("quando", ""))), giri)}


def _gare_simgrid(cartella):
    """q19: le gare dell'account SimGrid collegato (dall'ultima copia, niente rete). Il link non c'e' mai qui."""
    out = []
    try:
        from . import simgrid_cal
        out += simgrid_cal.come_voci(simgrid_cal.prossime(simgrid_cal.copia(cartella)["gare"]))
    except Exception:
        pass
    try:      # q22: le gare condivise da Otto (pagine pubbliche di SimGrid; nessun dato personale oltre al fatto che e' iscritto)
        from . import gare_condivise
        out += gare_condivise.come_voci(gare_condivise.gare(cartella))
    except Exception:
        pass
    return out


def carica_calendario(cartella):
    import os
    try:
        with open(os.path.join(cartella, "calendario.json"), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def testo(cartella, giri, versione):
    return json.dumps(costruisci(cartella, giri, versione), ensure_ascii=False)
