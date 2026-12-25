import unittest
from datetime import date
from comparativa_spy_365d import risk_summary, simulate, Bar

class RiskTest(unittest.TestCase):
    def test_formula_and_undefined(self):
        r = risk_summary([100, 110, 99])
        self.assertAlmostEqual(r["annualized_volatility_pct"], 224.4994, places=4)
        self.assertEqual(r["annualized_sharpe"], 0)
        self.assertEqual(r["annualized_sortino"], 0)
        flat = risk_summary([100, 100, 100])
        self.assertEqual(flat["annualized_volatility_pct"], 0)
        self.assertIsNone(flat["annualized_sharpe"])
        self.assertIsNone(flat["annualized_sortino"])
        self.assertIsNone(risk_summary([100, 101])["annualized_volatility_pct"])

    def test_invalid_marks(self):
        for marks in ([100, 0, 100], [100, float("nan")], [100, -1]):
            with self.subTest(marks=marks), self.assertRaises(ValueError):
                risk_summary(marks)

    def test_only_close_to_close_intervals(self):
        bars = [Bar(date(2019, 1, i), 100, close)
                for i, close in [(2, 100), (3, 110), (4, 99)]]
        for hold in (False, True):
            r = simulate(bars, [None] * 3, 0, 2, 100, 0, 0, hold)
            self.assertEqual(r["risk_metrics"]["observed_intervals"], 2)
        self.assertEqual(r["risk_metrics"], risk_summary([100, 110, 99]))

    def test_calmar_from_unrounded_returns_and_drawdown(self):
        bars = [Bar(date(2019, 1, i), 100, close)
                for i, close in [(2, 100), (3, 100.00003), (4, 100.00001)]]
        for hold in (False, True):
            r = simulate(bars, [.01] * 3, 0, 2, 100, 0, 0, hold)
            annual = (100.00001 / 100) ** (365 / 2) - 1
            dd = 1 - 100.00001 / 100.00003
            self.assertEqual(r["max_drawdown_pct"], 0.0)
            self.assertEqual(r["calmar"], round(annual / dd, 4))
        for closes, expected in (([100, 101, 102], None), ([100, 110, 90], "negative")):
            b = [Bar(date(2019, 1, i + 2), 100, v) for i, v in enumerate(closes)]
            value = simulate(b, [None] * 3, 0, 2, 100, 0, 0, True)["calmar"]
            if expected is None:
                self.assertIsNone(value)
            else:
                self.assertLess(value, 0)
