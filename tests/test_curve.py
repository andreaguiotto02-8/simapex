import json, os, unittest
from simapex import circuito


class CurveTest(unittest.TestCase):
    def test_sette_curve_su_imola(self):
        v = [230.0] * 400
        for c, m in ((57, 108), (114, 116), (139, 86), (190, 129), (232, 100), (273, 71), (336, 92)):
            for k in range(-14, 15):
                v[c + k] = min(v[c + k], m + abs(k) * 8)
        curve = circuito.trova_curve(v)
        self.assertEqual(len(curve), 7)
        self.assertAlmostEqual(curve[0], 57 / 400.0, places=2)

    def test_chicane_vicina_conta_una(self):
        v = [230.0] * 400
        for c, m in ((100, 90), (110, 95)):
            for k in range(-8, 9):
                v[c + k] = min(v[c + k], m + abs(k) * 12)
        self.assertEqual(len(circuito.trova_curve(v)), 1)

    def test_pista_piatta_senza_curve(self):
        self.assertEqual(circuito.trova_curve([200.0] * 400), [])
        self.assertEqual(circuito.trova_curve([]), [])


if __name__ == "__main__":
    unittest.main()
