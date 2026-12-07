import unittest
from datetime import date, datetime

from comparativa_spy_365d import Bar, simulate
from lab_execution import ExecutionPrice, simulated_fill


def dt(s):
    return datetime.fromisoformat(s)


class ExecutionTests(unittest.TestCase):
    def test_same_instant_different_zones_is_not_future(self):
        signal = dt("2022-01-03T16:00:00-05:00")
        end = dt("2022-01-03T21:00:00+00:00")
        with self.assertRaisesRegex(ValueError, "posteriores"):
            simulated_fill(signal, ExecutionPrice(end, end, 100), side="buy")

    def test_event_and_quote_both_strictly_later(self):
        signal = dt("2022-01-03T16:00:00-05:00")
        same = dt("2022-01-03T21:00:00+00:00")
        prev = dt("2022-01-03T20:59:59+00:00")
        later = dt("2022-01-04T09:30:00-05:00")
        for event, price_at in [(prev, later), (later, prev), (later, same)]:
            with self.subTest(event=event, price_at=price_at), self.assertRaisesRegex(ValueError, "posteriores"):
                simulated_fill(signal, ExecutionPrice(event, price_at, 100), side="sell")

    def test_reject_naive_timestamps_and_late_clock_inconsistency(self):
        signal = dt("2022-01-03T21:00:00+00:00")
        event = dt("2022-01-04T14:30:00+00:00")
        with self.assertRaisesRegex(ValueError, "con zona"):
            simulated_fill(signal, ExecutionPrice(event.replace(tzinfo=None), event, 100), side="buy")
        with self.assertRaisesRegex(ValueError, "posteriores"):
            simulated_fill(signal, ExecutionPrice(event, dt("2022-01-04T14:29:59+00:00"), 100), side="buy")

    def test_trade_at_next_open_and_spread_both_sides(self):
        signal = dt("2022-01-03T16:00:00-05:00")
        event = dt("2022-01-04T09:30:00-05:00")
        quote = ExecutionPrice(event, dt("2022-01-04T14:30:01+00:00"), 120)
        self.assertAlmostEqual(simulated_fill(signal, quote, side="buy", half_spread_bps=50), 120.6)
        self.assertAlmostEqual(simulated_fill(signal, quote, side="sell", half_spread_bps=50), 119.4)

    def test_comparativa_uses_next_bar_with_different_open_on_entry_and_exit(self):
        rows = [Bar(date(2022, 1, i), op, cl) for i, op, cl in
                [(3, 10, 11), (4, 100, 101), (5, 200, 201), (6, 300, 301)]]
        report = simulate(rows, [0.02, 0.30, 0.24, None], 0, 3,
                          capital=10_000, commission=2, half_spread_bps=50)
        self.assertEqual([(t["side"], t["signal_close_date"], t["execution_open_date"])
                          for t in report["trades"]],
                         [("buy", "2022-01-03", "2022-01-04"), ("sell", "2022-01-05", "2022-01-06")])
        self.assertAlmostEqual(report["trades"][0]["modeled_fill"], 100.5)
        self.assertAlmostEqual(report["trades"][1]["modeled_fill"], 298.5)
