from datetime import date
from unittest import TestCase

from lab_trajectory import trajectory_label
from lab_price_basis import ADJUSTED


class TrajectoryTest(TestCase):
    def setUp(self):
        # Viernes, lunes festivo expresamente ausente, martes a jueves.
        self.days = [date(2019, 1, i) for i in (18, 22, 23, 24)]
        self.params = dict(horizon=3, holdout_start=date(2020, 1, 1),
                           recovery_pct=5, adverse_pct=5, price_basis=ADJUSTED)

    def test_order_and_excursions(self):
        for marks, order in (((95, 105, 101), "adverse_then_recovery"),
                             ((105, 95, 101), "recovery_then_adverse"),
                             ((99, 102, 101), "neither")):
            bars = {d: (100, c) for d, c in zip(self.days[1:], marks)}
            r = trajectory_label(self.days[0], self.days, bars, **self.params)
            self.assertEqual(r["entry_day"], "2019-01-22")
            self.assertEqual(r["matures_on"], "2019-01-24")
            self.assertEqual(r["final_return_pct"], 1)
            self.assertEqual(r["touch_order"], order)
            self.assertAlmostEqual(r["adverse_excursion_pct"], min(0, min(marks)-100))
            self.assertIsNone(r["available_at"])

    def test_missing_and_holdout_without_price_access(self):
        params = dict(self.params, holdout_start=self.days[-1])
        class NoRead(dict):
            def __contains__(self, _):
                raise AssertionError("No inspeccionar la reserva")
        self.assertEqual(trajectory_label(self.days[0], self.days, NoRead(), **params)["reason"], "holdout")
        self.assertEqual(trajectory_label(self.days[0], self.days[:-1], {}, **self.params)["reason"], "calendar_window_incomplete")
        self.assertEqual(trajectory_label(self.days[0], self.days, {}, **self.params)["reason"], "price_window_incomplete")
        self.assertEqual(trajectory_label(self.days[0], None, {}, **self.params)["reason"], "calendar_unverified")
        with self.assertRaises(ValueError):
            trajectory_label(self.days[0], self.days + [self.days[-1]], {}, **self.params)

    def test_single_touches_and_invalid_price(self):
        for p, expected in ((95, "adverse_only"), (105, "recovery_only")):
            bars = {d: (100, p) for d in self.days[1:]}
            r = trajectory_label(self.days[0], self.days, bars, **self.params)
            self.assertEqual(r["touch_order"], expected)
            self.assertEqual(r["first_adverse_close"] if p == 95 else r["first_recovery_close"],
                             "2019-01-22")
        bars[self.days[1]] = (float("nan"), 100)
        self.assertEqual(trajectory_label(self.days[0], self.days, bars, **self.params)["reason"],
                         "invalid_price")
