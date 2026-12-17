import tempfile
import time

from simapex import livelli, obiettivo_tempo as OT, prepost as P, squadra


def tracciato(n=400):
    """Pista inventata: due curve, una lenta a 25% e una veloce a 70%, rettilinei lunghi."""
    v = []
    for i in range(n):
        p = i / float(n)
        x = 250 - 150 * max(0, 1 - abs(p - 0.25) / 0.06) - 70 * max(0, 1 - abs(p - 0.7) / 0.05)
        v.append(x)
    return {"x": [float(i) for i in range(n)], "z": [0.0] * n, "v": v, "lunghezza_m": 4000, "curve": [0.25, 0.7]}


def giro(ts, ms, frena=0.2, blocco=None, nome="Pista Prova"):
    return {"ts": ts, "auto": "A", "pista": "P", "tempo_ms": ms, "valido": True, "lung": 4000, "nome_pista": nome, "nome_auto": "Auto", "gioco": "Le Mans Ultimate",
            "frenate": [{"pos": frena, "vin": 250, "vmin": 100, "gas": 0.3, "pattina": False, "blocco": blocco}]}


def test_passi_senza_giri_di_otto():
    pa = P.passi_pista(tracciato())
    assert [p["n"] for p in pa] == [1, 2]
    assert pa[0]["tipo"] == "lenta" and pa[1]["tipo"] == "media" or pa[1]["tipo"] == "veloce"
    assert pa[0]["frena_m"] and pa[0]["frena_m"] % 10 == 0 and pa[0]["tuo_frena_m"] is None
    assert 50 <= pa[0]["frena_m"] <= 450 and pa[1]["frena_m"] <= 450      # mai una frenata di un chilometro
    assert pa[0]["prima_m"] and pa[0]["prima_m"] >= 250            # rettilineo dalla curva precedente


def test_dati_di_otto_frenata_e_blocchi():
    giri = [giro(i, 95000, frena=0.2 + (i % 2) * 0.002, blocco=1 if i < 3 else None) for i in range(5)]
    pa = P.passi_pista(tracciato(), giri)
    assert pa[0]["giri_tuoi"] == 5 and pa[0]["blocchi"] == 3
    assert 180 <= pa[0]["tuo_frena_m"] <= 210                      # (0.25 - 0.2) * 4000 = 200 m
    t = P.costruisci_giro(pa, None, "Pista Prova")
    assert t["dati_tuoi"] and "bloccato le ruote in 3 giri su 5" in t["passi"][0]["testo"]
    assert "Tu di solito" in t["passi"][0]["testo"] or "Come fai di solito" in t["passi"][0]["testo"]


def test_un_solo_giro_non_basta_per_dire_i_dati_di_otto():
    pa = P.passi_pista(tracciato(), [giro(1, 95000)])
    assert pa[0]["giri_tuoi"] == 0 and pa[0]["tuo_frena_m"] is None


def test_riferimenti_validati_senza_inventare():
    ok = P.valida_riferimenti({"intro": "Pista veloce con due staccate.", "curve": {"1": {"rif": "il cartello dei 100", "errore": "Entrare troppo veloci."},
                                                                                    "9": {"rif": "ponte"}, "2": {"rif": "a 120 metri dal ponte"}}}, {1, 2})
    assert list(ok["curve"]) == ["1"]                              # la 9 non esiste, la 2 ha una distanza che non si puo' verificare
    assert P.valida_riferimenti({"curve": {"1": {"rif": None, "errore": "null"}}}, {1}) is None
    assert P.valida_riferimenti("boh", {1}) is None


def test_giro_di_circa_tre_minuti_anche_con_tante_curve():
    n = 400
    pa = P.passi_pista(dict(tracciato(n), curve=[i / 20.0 + 0.02 for i in range(20)]))
    # pista con 20 curve: ogni passo e' in ogni caso breve, il totale resta circa 3 minuti (con un po' di margine)
    t = P.costruisci_giro(pa, {"intro": "Intro.", "curve": {"3": {"rif": "il ponte", "errore": "Frenare tardi."}}}, "X")
    assert t["secondi"] <= P.OBIETTIVO_S * 1.2 or t["secondi"] <= 200
    assert "Riferimento: il ponte." in t["passi"][2]["testo"] and t["fonti_pubbliche"]
    assert "fonti pubbliche" in t["avviso"]


def test_senza_riferimenti_lo_dice():
    t = P.costruisci_giro(P.passi_pista(tracciato()), None, "X")
    assert not t["fonti_pubbliche"] and "fonti pubbliche e non sono verificati" not in t["avviso"]


def test_pista_senza_curve():
    assert P.passi_pista(None) == [] and P.passi_pista({"v": [1] * 100, "lunghezza_m": 100, "curve": []}) == []


def test_pista_nuova_e_dove_si_puo_parlare():
    g = [{"auto": "A", "pista": "P"}] * 5
    assert P.pista_nuova(g, "A", "P") and not P.pista_nuova(g + g, "A", "P") and P.pista_nuova(g * 3, "A", "Z")
    assert P.puo_parlare_guidato({"collegato": False})
    assert P.puo_parlare_guidato({"collegato": True, "in_box": True, "velocita": 80})
    assert P.puo_parlare_guidato({"collegato": True, "sessione": 0, "velocita": 100})            # giro lento in prove
    assert not P.puo_parlare_guidato({"collegato": True, "sessione": 2, "velocita": 100})        # mai in gara
    assert not P.puo_parlare_guidato({"collegato": True, "sessione": 0, "velocita": 200})        # mai veloce
    assert not P.puo_parlare_guidato({"collegato": True, "sessione": 1, "velocita": 60})         # mai in qualifica


def test_checklist_brevissima_e_onesta():
    c = P.checklist("Imola", 60, "Benzina: 60 litri, 1 sosta.", None, None, [])
    assert [r["k"] for r in c["righe"]] == ["durata", "benzina", "gomme", "setup"]
    assert "controlla" in c["righe"][2]["t"] and "controlla" in c["righe"][3]["t"]           # non sa: lo dice
    assert all(len(r["t"]) <= 150 for r in c["righe"])
    m = P.checklist("Imola", 60, "Benzina: x.", "Gomme: y.", "Setup: z.", ["Pit obbligatorio."], "meno")
    assert [r["k"] for r in m["righe"]] == ["benzina", "setup", "regole"]                    # «parla meno»: solo l'essenziale
    assert P.checklist_voce(c).startswith("Controllo prima del via, Imola.")


def test_gara_vicina_cinque_minuti():
    ora = time.mktime((2026, 12, 18, 21, 0, 0, 0, 0, -1))
    voci = [{"id": 1, "quando": "2026-12-18 21:05", "titolo": "Gara A", "tipo": "simgrid"},
            {"id": 2, "quando": "2026-12-18 22:30", "titolo": "Gara B", "tipo": "simgrid"},
            {"id": 3, "quando": "2026-12-18 21:03", "titolo": "Prove", "tipo": "sessione"},
            {"id": 4, "quando": "2026-12-18 21:02", "titolo": "Fatta", "tipo": "simgrid", "fatto": True}]
    assert P.gara_vicina(voci, ora)["id"] == 1
    assert P.gara_vicina(voci, ora - 600) is None                # 15 minuti prima: ancora troppo presto
    assert P.gara_vicina(voci, ora + 3 * 3600) is None
    assert P.gara_vicina(voci, ora - 600, prima=7 * 24 * 60)["id"] == 1        # a richiesta: la prossima


def test_regole_solo_se_scritte():
    v = {"sessioni": [{"tipo": "Qualifica", "durata": "10m"}, {"tipo": "Gara", "durata": "45m"}], "nota": "", "titolo": "GT3 · Spa"}
    assert P.durata_gara_min(v) == 45
    assert P.regole_gara(v) == ["Programma: Qualifica 10 min, Gara 45 min."]                    # niente pit inventati
    v2 = dict(v, nota="Pit stop obbligatorio, partenza lanciata")
    r = P.regole_gara(v2)
    assert any("Pit obbligatorio" in x for x in r) and any("lanciata" in x.lower() for x in r)


def test_gomme_testo():
    d = {"collegato": True, "gioco": "Le Mans Ultimate", "mescola": "Medie", "pressioni": [27.1, 27.0, 26.8, 26.9], "temp_gomme": [80, 80, 80, 80]}
    t = P.gomme_testo(d)
    assert "mescola Medie" in t and "27,1 e 27,0" in t and "in temperatura" in t
    assert P.gomme_testo({"collegato": True}) is None and P.gomme_testo({}) is None


def sess(ts0, tempi, **kw):
    return [dict(giro(ts0 + i, t), **kw) for i, t in enumerate(tempi)]


def test_riassunto_nuovo_migliore_e_costanza():
    prima = sess(1000, [96000, 95800, 96100])
    oggi = sess(100000, [95200, 95300, 95400, 95250, 95500])
    r = P.riassunto(oggi, prima + oggi, curve=[0.25, 0.7])
    assert r and "Nuovo giro migliore" in r["bene"][0] and "0,6 secondi" in r["bene"][0]
    assert any("costanti" in x for x in r["bene"])
    assert r["lavora"]                                        # c'e' sempre qualcosa da fare
    v = P.riassunto_voce(r)
    assert v.startswith("Sessione finita.") and "Da lavorare" in v
    assert P._parole(v) <= 110                                 # circa 30-40 secondi a voce


def test_riassunto_livelli_e_pochi_giri():
    prima = sess(1000, [96000, 95800, 96100])
    oggi = sess(100000, [95200, 95300, 95400, 95250, 95500])
    r = P.riassunto(oggi, prima + oggi, obiettivo={"fatto": False, "testo": "Obiettivo di tempo: ti mancano 0,4 secondi."}, community={"meglio": True, "testo": "Sei salito di fascia."})
    meno, normale, piu = (P.riassunto_pronto(r, x) for x in ("meno", "normale", "piu"))
    assert len(meno["bene"]) == 1 and len(meno["lavora"]) == 1 and len(normale["bene"]) == 2 and len(piu["bene"]) >= len(normale["bene"])
    assert meno["secondi"] < normale["secondi"] <= piu["secondi"]
    assert P.riassunto(sess(1, [95000]), sess(1, [95000])) is None and P.riassunto_pronto(None) is None


def test_riassunto_senza_giri_precedenti():
    oggi = sess(100000, [95200, 95300, 95400])
    r = P.riassunto(oggi, oggi)
    assert "Primo riferimento" in r["bene"][0]


def test_riassunto_giri_non_validi():
    oggi = sess(100000, [95200, 95300, 95400, 95500]) + [dict(giro(100010 + i, 99000), valido=False) for i in range(3)]
    r = P.riassunto(oggi, oggi)
    assert any("non validi" in x for x in r["lavora"])


# ---------------------------------------------------------------- obiettivo di tempo
def gl(i, ms, auto="A", pista="lmu_circuit_de_spa_francorchamps", valido=True):
    return {"ts": 1000 + i * 50, "auto": auto, "pista": pista, "tempo_ms": ms, "valido": valido, "classe": "LMGT3", "nome_pista": "Spa", "nome_auto": "Auto", "gioco": "Le Mans Ultimate"}


def test_obiettivo_nasce_dal_migliore_e_non_scende():
    d = tempfile.mkdtemp()
    assert OT.stato(d, [gl(0, 137000), gl(1, 138000)], "A", "lmu_circuit_de_spa_francorchamps") is None          # servono 3 giri validi
    giri = [gl(i, 137400 + i * 10) for i in range(4)]
    s = OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps", nome_pista="Spa")
    assert s["obiettivo"]["tipo"] == "passo" and s["target_ms"] == 137400 - 500 and "-0,5 s a Spa" in s["testo"]
    assert s["best_ms"] == 137400 and s["manca_ms"] == 500
    # peggiora: l'obiettivo NON si facilita
    peggio = giri + [gl(10 + i, 140000) for i in range(5)]
    assert OT.stato(d, peggio, "A", "lmu_circuit_de_spa_francorchamps")["target_ms"] == 136900


def test_obiettivo_raggiunto_poi_sale():
    d = tempfile.mkdtemp()
    giri = [gl(i, 137400) for i in range(3)]
    OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps")
    giri += [gl(10, 136800)]
    s = OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps")
    assert s["raggiunto_ora"] and s["raggiunto_ora"]["ms"] == 136800 and s["target_ms"] == 136800 - 500
    assert s["raggiunti"] == 1
    assert OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps")["raggiunto_ora"] is None            # detto una volta sola
    f = OT.frase_sessione(dict(s))
    assert f["fatto"] and "Obiettivo raggiunto" in f["testo"]


def test_guardare_la_pagina_non_consuma_il_raggiunto():
    d = tempfile.mkdtemp()
    giri = [gl(i, 137400) for i in range(3)]
    OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps")
    giri += [gl(10, 136800)]
    assert OT.lista(d, giri, scrivi=False)[0]["raggiunto_ora"]
    assert OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps")["raggiunto_ora"]                    # lo scrive solo la fine sessione


def dati_com():
    fasce = [{"nome": "Alien", "da": 100, "a": 100}, {"nome": "Competitive", "da": 101, "a": 101}, {"nome": "Good", "da": 102, "a": 103}, {"nome": "Midpack", "da": 104, "a": 105}]
    return {"foglio": "x", "scaricato": 1, "fasce": fasce, "pct": [100, 101, 102, 103, 104, 105],
            "classi": {"LMGT3": {"Spa": {"t": [136000, 137360, 138720, 140080, 141440, 142800]}}}}


def test_fascia_successiva_e_obiettivo_in_fascia():
    com = dati_com()
    f = livelli.fascia_successiva(com, "lmu_circuit_de_spa_francorchamps", "LMGT3", "lmu_auto", 142000)
    assert f["ora"] == "Midpack" and f["prossima"] == "Good" and 141440 - 40 <= f["tempo_ms"] < 141440
    assert livelli.calcola(com, "lmu_circuit_de_spa_francorchamps", "LMGT3", "lmu_auto", f["tempo_ms"])["sigla"] == "Good"
    assert livelli.fascia_successiva(com, "lmu_circuit_de_spa_francorchamps", "LMGT3", "lmu_auto", 136000) is None            # gia' Alien
    assert livelli.fascia_successiva(com, "lmu_circuit_de_zzz", "LMGT3", "lmu_auto", 142000) is None
    d = tempfile.mkdtemp()
    giri = [gl(i, 142000) for i in range(4)]
    s = OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps", com, "LMGT3", "Spa")
    assert s["obiettivo"]["tipo"] == "fascia" and s["target_ms"] == f["tempo_ms"] and "fascia Good" in s["testo"]       # vicina: si punta alla fascia


def test_fascia_lontana_si_fa_un_passo_alla_volta():
    com = dati_com()
    d = tempfile.mkdtemp()
    giri = [gl(i, 143500) for i in range(4)]
    s = OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps", com, "LMGT3", "Spa")
    assert s["obiettivo"]["tipo"] == "passo" and s["obiettivo"]["verso"] == "Good"
    assert s["target_ms"] == 143500 - OT.passo_ms(143500) and "Poi verso la fascia" in s["testo"]


def test_progressi_per_sessione():
    giri = [gl(0, 138000), gl(1, 137800), gl(2, 137900), gl(1000, 137500), gl(1001, 137600), gl(1002, 137700)]
    pr = OT.progressi(OT.giri_validi(giri, "A", "lmu_circuit_de_spa_francorchamps"))
    assert [p["ms"] for p in pr] == [137800, 137500]


def test_giri_non_validi_non_contano():
    d = tempfile.mkdtemp()
    giri = [gl(i, 137000, valido=False) for i in range(5)] + [gl(9, 139000)]
    assert OT.stato(d, giri, "A", "lmu_circuit_de_spa_francorchamps") is None


# ---------------------------------------------------------------- setup per la checklist
def test_setup_testo():
    d = tempfile.mkdtemp()
    sq = squadra.Squadra(d)
    info = {"gioco": "Le Mans Ultimate", "auto": "A", "pista": "P"}
    assert sq.setup_testo(info) is None
    c = sq._combo(dict(info, nome_auto="x", nome_pista="y", classe="z"))
    c["caricato"] = "Spa_base"
    assert "Setup caricato" in sq.setup_testo(info)


# ---- il progetto prova con unittest: ogni funzione test_* sopra diventa una prova
import unittest


def _crea():
    f = {k: v for k, v in globals().items() if k.startswith("test_") and callable(v)}
    return type("ProvePrePost", (unittest.TestCase,), {k: (lambda fn: lambda self: fn())(v) for k, v in f.items()})


ProvePrePost = _crea()
