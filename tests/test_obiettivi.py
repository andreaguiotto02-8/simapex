import tempfile
from simapex import obiettivi as O


def g(i, t, b=0):
    return {"auto": "A", "pista": "P", "tempo_ms": t, "ts": 1000 + i * 100, "blocchi": [1] * b}


def test_fase1_poi_fase2():
    d = tempfile.mkdtemp()
    assert O.stato(d, [], "A", "P")["fase"] == 1
    giri = [g(i, 95000) for i in range(2)]
    assert O.stato(d, giri, "A", "P")["fase"] == 1
    r = O.carica(d)
    for v in r.values():
        v["obiettivo"]["creato"] = 1150
    O.salva(d, r)
    giri += [g(i, 95000) for i in range(2, 9)]
    o = O.stato(d, giri, "A", "P")
    assert o["fase"] == 1 and o["raggiunto"] is True and "Ancora una volta" in o["esito"]      # una volta sola non basta per salire
    r = O.carica(d)
    for v in r.values():
        v["obiettivo"]["creato"] = 1900
    O.salva(d, r)
    giri += [g(i, 95000) for i in range(10, 17)]
    o = O.stato(d, giri, "A", "P")
    assert o["fase"] == 2 and o["raggiunto"] is True            # dopo due riusciti si sale


def _riparti(d, giri, ts):
    r = O.carica(d)
    for v in r.values():
        v["obiettivo"]["creato"] = ts
    O.salva(d, r)


def test_dopo_tre_falliti_diventa_piu_facile():
    d = tempfile.mkdtemp()
    giri = [g(0, 95000)]
    assert O.stato(d, giri, "A", "P")["fase"] == 1
    for n in range(3):
        base = 2000 + n * 1000
        _riparti(d, giri, base - 50)
        giri += [g(20 + n * 10 + i, 95000 + (i % 2) * 9000, 2) for i in range(5)]       # sempre giri sporchi
        giri[-5:] = [dict(x, ts=base + k) for k, x in enumerate(giri[-5:])]
        o = O.stato(d, giri, "A", "P")
        assert o["raggiunto"] is False
    assert "Fai 4 giri puliti" in O.stato(d, giri, "A", "P")["testo"]


def test_facilita_non_chiede_mai_zero_e_alleggerisce():
    o = O.nuovo(3, [g(0, 95000)])
    assert o["pct"] >= 1.0                                   # si parte da ciò che si fa davvero (non 0,7%)
    p = O.facilita(o)
    assert p["n"] == 2 and O.facilita(p)["pct"] > p["pct"]
    s = O.facilita(O.nuovo(1, [g(0, 95000)]))
    assert s["n"] == 4 and O.facilita(O.facilita(s))["n"] == 3


def test_non_raggiunto_resta():
    d = tempfile.mkdtemp()
    giri = [g(0, 95000), g(1, 95000)]
    O.stato(d, giri, "A", "P")
    r = O.carica(d)
    for v in r.values():
        v["obiettivo"]["creato"] = 1150
    O.salva(d, r)
    giri += [g(2, 95000), g(3, 99000), g(4, 95000), g(5, 95000)]
    o = O.stato(d, giri, "A", "P")
    assert o["fase"] == 1 and o["raggiunto"] is False
