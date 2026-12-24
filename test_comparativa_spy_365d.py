from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from comparativa_spy_365d import Bar, annual_returns, read_prices, simulate


def bars(n):
    return [Bar(date(2026, 1, 1) + timedelta(days=i), 100 + 10*i, 101 + i)
            for i in range(n)]


class ComparisonTest(unittest.TestCase):
    def sim(self, values, **kwargs):
        p = bars(len(values))
        return simulate(p, values, 0, len(p)-1, 5000, 1, 5, **kwargs)

    def test_strict_thresholds_and_actual_next_open(self):
        r = self.sim([.03, .02, .25, .20, .27, .29, .241, .24, .26])
        reports = [(t['side'], t['signal_close_date'], t['execution_open_date'],
                    t['adjusted_open']) for t in r['trades']]
        self.assertEqual(reports, [
            ('buy', '2026-01-02', '2026-01-03', 120),
            ('sell', '2026-01-08', '2026-01-09', 180),
        ])
        self.assertGreater(r['estimated_cost_usd'], 2)

    def test_missing_and_terminal_order(self):
        r = self.sim([None, .07, .01, .31, None, .26])
        self.assertEqual(r['operations'], 1)
        self.assertTrue(r['position_open_at_end'])
        self.assertEqual(r['unfilled_last_signal'], 'sell')
        self.assertEqual(r['missing_signal_days'], 2)

    def test_benchmark_really_pays_same_cost(self):
        r = self.sim([.01, .05, .06], buy_hold=True)
        s = self.sim([.01, .05, .06])
        self.assertEqual(r['final_usd'], s['final_usd'])
        self.assertEqual(r['estimated_cost_usd'], s['estimated_cost_usd'])
        self.assertEqual(r['operations'], 1)
        self.assertEqual(r["drawdown_duration"], s["drawdown_duration"])
        self.assertIn("longest_underwater_observed_closes", r["drawdown_duration"])

    def test_annual_reference_no_future_or_old_gap(self):
        p = [Bar(date.fromisoformat(d), 100, close) for d, close in [
            ('2024-12-30',100), ('2025-01-06',150), ('2026-01-01',120),
            ('2026-01-16',121)]]
        a = list(annual_returns(p))
        self.assertAlmostEqual(a[2], .20)
        self.assertIsNone(a[3])
        self.assertEqual(a[:3], list(annual_returns(p[:3])))

    def test_read_rejects_bad_instrument_and_prices(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'data.csv'
            for symbol, op in [('QQQ', '100'), ('SPY', 'nan')]:
                p.write_text('date,open,close,symbol,price_basis\n'
                             f'2025-01-01,{op},99,{symbol},dividend_and_split_adjusted\n')
                with self.assertRaises(ValueError):
                    read_prices(p)


if __name__ == '__main__':
    unittest.main()
