import unittest
from datetime import date, datetime, timezone
from unittest.mock import Mock, patch

import pandas as pd

import radar_multiactivo as rm


@patch("radar_multiactivo.time.sleep")
class RecoveryTests(unittest.TestCase):
    ref = date(2026, 12, 16)
    now = datetime(2026, 12, 17, 3, 30, tzinfo=timezone.utc)

    def setUp(self):
        self.retries = dict.fromkeys(rm.ASSETS, 0)
        self.full = pd.Series(range(100, 190), index=pd.date_range(end=self.ref, periods=90))
        self.old = self.full.iloc[:-1]

    def fetch(self, symbol, responses, now=None):
        with patch.object(rm, "download_close", side_effect=responses) as source:
            data = rm.download_core(symbol, self.ref, now or self.now, self.retries)
            self.assertTrue(all(call.args == (symbol,) for call in source.call_args_list))
            return data

    def test_quota_and_empty_spy_then_recovery(self, sleep):
        quota = Exception()
        quota.response = Mock(status_code=429)
        self.assertIs(self.fetch("SPY", [quota, rm.EmptyDownload(), self.full]), self.full)
        self.assertEqual(self.retries["SPY"], 2)
        self.assertEqual([x.args[0] for x in sleep.call_args_list], [5, 20])

    def test_btc_pending_then_recovered_and_stale_stays_invalid(self, sleep):
        self.assertIs(self.fetch("BTC-USD", [self.old, self.full]), self.full)
        self.assertEqual(sleep.call_count, 1)
        self.retries["BTC-USD"] = 0
        data = self.fetch("BTC-USD", [self.old] * 3)
        self.assertEqual(self.retries["BTC-USD"], 2)
        with self.assertRaisesRegex(
            ValueError, "sesión 2026-12-16; último disponible al corte: 2026-12-15"
        ):
            rm.ranking_close(data, "BTC-USD", self.ref, self.now)

    def test_open_day_and_structural_errors_are_not_retried(self, sleep):
        before = datetime(2026, 12, 16, 23, 37, tzinfo=timezone.utc)
        self.assertIs(self.fetch("BTC-USD", [self.old], before), self.old)
        with self.assertRaisesRegex(
            ValueError, r"2026-12-16 aún abierta; cierre previsto 2026-12-17T00:00:00\+00:00"
        ):
            rm.ranking_close(self.full, "BTC-USD", self.ref, before)
        with self.assertRaisesRegex(ValueError, "duplicada"):
            self.fetch("SPY", [ValueError("sesión duplicada")])
        denied = Exception()
        denied.response = Mock(status_code=403)
        with self.assertRaises(Exception) as failed:
            self.fetch("QQQ", [denied])
        self.assertIs(failed.exception, denied)
        sleep.assert_not_called()

    def test_global_budget_limits_failures_and_never_uses_an_old_price(self, sleep):
        for ticker in ("SPY", "SMH", "QQQ", "ASML"):
            with self.assertRaises(TimeoutError):
                self.fetch(ticker, [TimeoutError()] * 3)
        self.assertEqual(sum(self.retries.values()), 6)
        self.assertEqual(self.retries["ASML"], 0)
        self.assertIs(self.fetch("GLD", [self.full]), self.full)

    def test_priority_preserves_budget_for_independent_closes(self, sleep):
        order = rm.core_download_order()
        self.assertEqual(order[:3], ("SPY", "BTC-USD", "GLD"))
        self.assertEqual(len(order), len(rm.ASSETS))
        self.assertEqual(set(order), set(rm.ASSETS))
        with patch.object(rm, "download_close", side_effect=[self.old, self.old, self.full] * 3 + [self.old]):
            for ticker in order[:3]:
                self.assertIs(rm.download_core(ticker, self.ref, self.now, self.retries), self.full)
            self.assertIs(rm.download_core(order[3], self.ref, self.now, self.retries), self.old)
        self.assertEqual(self.retries["BTC-USD"], 2)
        self.assertEqual(self.retries["GLD"], 2)
        self.assertEqual(sum(self.retries.values()), 6)
        self.assertEqual(sleep.call_count, 6)
        with self.assertRaises(ValueError):
            rm.ranking_close(self.old, order[3], self.ref, self.now)
