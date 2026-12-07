import unittest
from datetime import date, datetime

from comparativa_spy_365d import Bar, simulate
from lab_execution import ExecutionPrice, simulated_fill, simulated_next_open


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


class NextOpenTests(unittest.TestCase):
    def setUp(self):
        self.friday = dt("2022-01-14T16:00:00-05:00")
        self.monday = dt("2022-01-17T09:30:00-05:00")
        self.tuesday = dt("2022-01-18T09:30:00-05:00")
        self.monday_price = ExecutionPrice(dt("2022-01-17T14:30:00+00:00"), self.monday, 100)
        self.tuesday_price = ExecutionPrice(self.tuesday, self.tuesday, 120)

    def test_friday_to_monday_in_supplied_synthetic_calendar(self):
        self.assertEqual(simulated_next_open(self.friday, [self.monday, self.tuesday],
                         [self.monday_price, self.tuesday_price], side="buy"), 100)

    def test_friday_to_tuesday_in_supplied_synthetic_holiday_calendar(self):
        self.assertEqual(simulated_next_open(self.friday, [self.tuesday],
                         [self.tuesday_price], side="buy"), 120)

    def test_missing_first_price_cannot_skip_a_trading_day(self):
        with self.assertRaisesRegex(ValueError, "Falta el precio de la primera apertura"):
            simulated_next_open(self.friday, [self.monday, self.tuesday],
                                [self.tuesday_price], side="buy")

    def test_equal_open_in_another_zone_is_not_eligible(self):
        signal = dt("2022-01-17T14:30:00+00:00")
        self.assertEqual(simulated_next_open(signal, [self.monday, self.tuesday],
                         [self.monday_price, self.tuesday_price], side="buy"), 120)
        with self.assertRaisesRegex(ValueError, "No hay una apertura posterior"):
            simulated_next_open(signal, [self.monday], [self.monday_price], side="buy")

    def test_calendar_rejects_order_duplicates_and_naive_time(self):
        duplicate = dt("2022-01-17T14:30:00+00:00")
        for openings, error in (([self.tuesday, self.monday], "desordenadas"),
                                ([self.monday, duplicate], "duplicadas"),
                                ([self.monday.replace(tzinfo=None)], "con zona")):
            with self.subTest(openings=openings), self.assertRaisesRegex(ValueError, error):
                simulated_next_open(self.friday, openings, [self.monday_price], side="buy")

    def test_prices_reject_order_duplicates_and_naive_time(self):
        duplicate = ExecutionPrice(self.monday, self.monday, 90)
        naive = ExecutionPrice(self.monday.replace(tzinfo=None), self.monday, 90)
        for prices, error in (([self.tuesday_price, self.monday_price], "desordenadas"),
                              ([self.monday_price, duplicate], "duplicadas"),
                              ([naive], "con zona")):
            with self.subTest(prices=prices), self.assertRaisesRegex(ValueError, error):
                simulated_next_open(self.friday, [self.monday, self.tuesday], prices, side="buy")
