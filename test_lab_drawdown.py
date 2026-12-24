from unittest import TestCase

from lab_drawdown import drawdown_summary


class DrawdownTest(TestCase):
    def test_completed_and_open_episodes(self):
        r = drawdown_summary([100, 100, 90, 80, 100, 110, 108, 107, 106])
        self.assertEqual(r["max_drawdown_pct"], -20)
        self.assertEqual(r["completed_drawdowns"], 1)
        self.assertEqual(r["longest_completed_recovery_intervals"], 3)
        self.assertEqual(r["longest_underwater_observed_closes"], 3)
        self.assertEqual(r["current_underwater_observed_closes"], 3)
        self.assertAlmostEqual(r["current_drawdown_pct"], -3.6364)

    def test_no_drop_and_unrecovered_zero(self):
        up = drawdown_summary([10, 10, 11, 12])
        self.assertEqual(up["max_drawdown_pct"], 0)
        self.assertEqual(up["completed_drawdowns"], 0)
        self.assertIsNone(up["longest_completed_recovery_intervals"])
        zero = drawdown_summary([10, 0, 0])
        self.assertEqual(zero["max_drawdown_pct"], -100)
        self.assertEqual(zero["current_underwater_observed_closes"], 2)
        self.assertIsNone(zero["longest_completed_recovery_intervals"])

    def test_rejects_bad_curves(self):
        for curve in ([], [0], [1, -1], [1, float("nan")], [1, True], [float("inf")]):
            with self.subTest(curve=curve), self.assertRaises(ValueError):
                drawdown_summary(curve)
