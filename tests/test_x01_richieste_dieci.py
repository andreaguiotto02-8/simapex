import unittest

from simapex import server


class RichiesteDieci(unittest.TestCase):
    def test_fino_a_dieci(self):
        lista = [{"id": "x%d" % i, "titolo": "t", "tipo": "prova", "passi": ["a"]} for i in range(14)]
        out = server._pulisci_richieste(lista)
        self.assertEqual(len(out), 10)
        self.assertEqual(out[0]["id"], "x0")
        self.assertEqual(out[9]["id"], "x9")

    def test_poche_restano_poche(self):
        self.assertEqual(len(server._pulisci_richieste([{"id": "a", "titolo": "t"}])), 1)


if __name__ == "__main__":
    unittest.main()
