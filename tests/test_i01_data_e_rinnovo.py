"""i01-ripresa-3 (1.3.1): data «26/12/26 21:36» nelle liste e telefono che rilegge i dati online ogni 30 s."""
import os, re, unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leggi(*p):
    with open(os.path.join(RADICE, *p), encoding="utf-8") as f:
        return f.read()


class DataERinnovo(unittest.TestCase):
    def test_niente_giorni_della_settimana(self):
        for p in (("telefono", "pista3.js"), ("telefono", "index.html"), ("simapex", "web", "pistapc.js"), ("simapex", "web", "sessgioco.js")):
            t = leggi(*p)
            self.assertNotIn("weekday:", t, p)
            self.assertNotIn("'lunedì'", t, p)
            self.assertNotIn('"lunedì"', t, p)

    def test_data_a_due_cifre(self):
        self.assertIn('P2(d.getFullYear()%100)', leggi("telefono", "pista3.js"))
        self.assertIn("year:'2-digit'", leggi("telefono", "index.html"))
        self.assertIn('year:"2-digit"', leggi("simapex", "web", "sessgioco.js"))

    def test_rinnovo_ogni_30_secondi(self):
        t = leggi("telefono", "index.html")
        self.assertIn("Date.now()-IDXts>=30000", t)
        self.assertIn("'aggiornato alle '", t)
        self.assertIn('id="pAgg"', t)


if __name__ == "__main__":
    unittest.main()
