# -*- coding: utf-8 -*-
"""Analisi dei dialoghi alla radio: dal registro escono SOLO conteggi e temi, mai le frasi.

Uso: python -m simapex.dialoghi <diag.json> [altri diag.json ...]
Le frasi stanno solo nei dati privati; quello che stampa questo file si può riportare ovunque."""
import difflib
import json
import re
import sys
import time

TEMI = (
    ("pressioni gomme", r"pression"),
    ("gomme: temperature e usura", r"gomm|mescol|usur|temperatur\w* (delle )?ruot"),
    ("sottosterzo", r"sottosterz|non gira|non entra|va dritt|allarga"),
    ("sovrasterzo e trazione", r"sovrasterz|scivol|pattin|trazion|parte (il )?(dietro|posteriore)|si gira|nervos"),
    ("freni e bloccaggi", r"fren|blocc|staccat|ripartizion"),
    ("carburante ed energia", r"benzin|carburant|energia|consum|ibrid|batteria"),
    ("tempi e passo", r"temp[oi]\b|passo|delta|ultimo giro|miglior\w* giro|quanto (ho )?fatto"),
    ("distacchi e posizione", r"distacc|posizion|davanti a me|dietro di me|chi (ho|c e) (davanti|dietro)"),
    ("box e strategia", r"\bbox\b|\bpit\b|sosta|strategi|stint|quanti giri"),
    ("elettronica", r"\babs\b|\btc\b|controllo di trazione|mappa"),
    ("meteo", r"piogg|piov|meteo|asfalto|pista bagnat"),
    ("assetto", r"setup|assetto|barr[ae]|molle|ammortizzat|altezz|camber|convergenz|\bala\b|differenzial|precarico"),
    ("guida in curva", r"curva|traiettori|uscita|ingresso|inserimento"),
)


def _norma(t):
    t = str(t or "").lower().replace("à", "a").replace("è", "e").replace("é", "e").replace("ì", "i").replace("ò", "o").replace("ù", "u")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _quando(r):
    try:
        return time.mktime(time.strptime(r.get("ora", ""), "%Y-%m-%d %H:%M:%S"))
    except (ValueError, OverflowError):
        return 0


def _percentile(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p * (len(v) - 1))))] if v else None


def unisci(righe):
    """Una voce per frase, anche se la stessa arriva da più invii."""
    per_id = {}
    for r in righe:
        if isinstance(r, dict) and r.get("id") is not None:
            per_id.setdefault(r["id"], {}).update(r)
    return [per_id[k] for k in sorted(per_id)]


def analizza(righe):
    righe = unisci(righe)
    detti = [r for r in righe if r.get("tipo") == "detto"]
    righe = [r for r in righe if r.get("tipo") != "detto"]
    c = {"frasi": len(righe), "capite": 0, "non_capite": 0, "errori": {}, "comandi": 0, "domande_dell_ingegnere": 0,
         "dette_di_nuovo": 0, "in_pista": 0, "temi": {}, "temi_non_riusciti": {}}
    attese, prima = [], None
    for r in righe:
        tipo, frase = r.get("tipo"), _norma(r.get("capito"))
        if tipo == "errore":
            k = str(r.get("errore") or "altro")
            c["errori"][k] = c["errori"].get(k, 0) + 1
        elif tipo == "non_capito":
            c["non_capite"] += 1
        else:
            c["capite"] += 1
        c["comandi"] += tipo == "comando"
        c["domande_dell_ingegnere"] += tipo == "domanda"
        c["in_pista"] += bool(r.get("in_pista"))
        if r.get("ms_voce"):
            attese.append(r["ms_voce"])
        # ripetuta entro 40 secondi quasi uguale, o che corregge: probabile che l'ingegnere avesse capito male
        ripetuta = bool(prima and frase and _quando(r) - _quando(prima) <= 40 and (
            difflib.SequenceMatcher(None, frase, _norma(prima.get("capito"))).ratio() >= 0.7
            or re.match(r"(no ho detto|ho detto|non (ho detto|intendevo|hai capito))\b", frase)))
        c["dette_di_nuovo"] += ripetuta
        if frase and tipo != "comando":
            nomi = [n for n, rx in TEMI if re.search(rx, frase)] or ["altro"]
            for n in nomi:
                c["temi"][n] = c["temi"].get(n, 0) + 1
                if tipo == "non_capito" or ripetuta:
                    c["temi_non_riusciti"][n] = c["temi_non_riusciti"].get(n, 0) + 1
        prima = r
    c["avvisi_spontanei"] = len(detti)
    c["avvisi_ripetuti"] = sum(1 for i, r in enumerate(detti) if any(
        _norma(p.get("radio")) == _norma(r.get("radio")) and _quando(r) - _quando(p) <= 300 for p in detti[max(0, i - 20):i]))
    c["temi"] = dict(sorted(c["temi"].items(), key=lambda x: -x[1]))
    c["attesa_voce_ms"] = {"tipica": _percentile(attese, 0.5), "nove_su_dieci": _percentile(attese, 0.9), "misurate": len(attese)}
    c["dal"] = righe[0].get("ora") if righe else None
    c["al"] = righe[-1].get("ora") if righe else None
    return c


def main(percorsi):
    righe = []
    for p in percorsi:
        with open(p, "r", encoding="utf-8-sig") as f:
            righe += json.load(f).get("radio_ai") or []
    print(json.dumps(analizza(righe), ensure_ascii=True, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
