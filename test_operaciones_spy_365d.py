from datetime import date
from unittest import TestCase

from comparativa_spy_365d import Bar, closed_trade_summary, simulate


class ClosedTradesTest(TestCase):
    def test_summary_gains_losses_and_flat(self):
        r = closed_trade_summary([(100, 120), (120, 110), (110, 110)])
        self.assertEqual(r["closed_count"], 3)
        self.assertEqual((r["positive_count"], r["negative_count"], r["flat_count"]), (1, 1, 1))
        self.assertEqual(r["positive_pct"], 33.3333)
        self.assertEqual(r["mean_net_gain_usd"], 20)
        self.assertEqual(r["mean_net_loss_usd"], -10)
        self.assertEqual(r["mean_gain_to_abs_mean_loss_ratio"], 2)
        self.assertEqual(r["mean_net_return_pct"], 3.8889)
        for pairs in ([], [(100, 110)], [(100, 90)], [(100, 100)]):
            self.assertIsNone(closed_trade_summary(pairs)["mean_gain_to_abs_mean_loss_ratio"])
        self.assertIsNone(closed_trade_summary([])["positive_pct"])
        with self.assertRaises(ValueError):
            closed_trade_summary([(0, 100)])

    def test_executed_roundtrip_net_costs_excludes_open_position(self):
        # Compra día 2, venta día 5; segundo ciclo entra día 6 y queda abierto.
        bars = [Bar(date(2019, 1, i), px, px)
                for i, px in enumerate([100, 100, 120, 120, 120, 120, 150], 1)]
        annual = [.01, .30, .30, .24, .01, .30, .24]
        r = simulate(bars, annual, 0, 6, 100, 1, 100)
        self.assertEqual(r["operations"], 3)
        self.assertTrue(r["position_open_at_end"])
        self.assertEqual(r["unfilled_last_signal"], "sell")
        after = (100 - 1) / 101 * 118.8 - 1
        self.assertEqual(r["closed_trades"], closed_trade_summary([(100, after)]))
        benchmark = simulate(bars, annual, 0, 6, 100, 1, 100, buy_hold=True)
        self.assertEqual(benchmark["closed_trades"]["closed_count"], 0)
        self.assertIsNone(benchmark["closed_trades"]["mean_net_return_pct"])
