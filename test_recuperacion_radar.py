import unittest
from datetime import date, datetime, timedelta, timezone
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

    def test_explicit_ranges_recover_one_whole_adjusted_series(self, sleep):
        for symbol in ("BTC-USD", "CIBR", "SPY"):
            zone = "UTC" if symbol == "BTC-USD" else None
            days = pd.date_range(end=self.ref, periods=90, tz=zone)
            missing = pd.DataFrame({"Close": [101.] * 89 + [float("nan")]}, index=days)
            fresh = pd.DataFrame({"Close": [102.] * 90}, index=days)
            with self.subTest(symbol=symbol), patch.object(
                rm.yf, "download", side_effect=[missing, missing.iloc[:-1], fresh]
            ) as source:
                close = rm.download_core(symbol, self.ref, self.now, self.retries)
                self.assertEqual(close.tolist(), [102.] * 90)
                first, *retries = source.call_args_list
                self.assertEqual(first.kwargs["period"], "1y")
                for call, span in zip(retries, (365, 180), strict=True):
                    self.assertEqual(call.args, (symbol,))
                    self.assertNotIn("period", call.kwargs)
                    self.assertTrue(call.kwargs["auto_adjust"])
                    self.assertEqual(call.kwargs["interval"], "1d")
                    self.assertEqual(call.kwargs["start"], (self.ref - timedelta(days=span)).isoformat())
                    self.assertEqual(call.kwargs["end"], "2026-12-17")
        self.assertEqual(sum(self.retries.values()), 6)

    def test_christmas_requires_both_btc_dates_from_one_response(self, sleep):
        ref = date(2026, 12, 24)
        now = datetime(2026, 12, 26, 14, tzinfo=timezone.utc)
        days = pd.date_range(end="2026-12-26", periods=100, tz="UTC")
        data = pd.DataFrame({"Close": range(100, 200)}, index=days)
        responses = [data.drop(days[-2]), data.drop(days[-3]), data]
        with patch.object(rm.yf, "download", side_effect=responses) as source:
            close = rm.download_core("BTC-USD", ref, now, self.retries)
        self.assertEqual(source.call_count, 3)
        self.assertEqual(source.call_args.kwargs["end"], "2026-12-26")
        self.assertEqual(rm.ranking_close(close, "BTC-USD", ref, now).iloc[-1], 197)
        point = rm.independent_close("BTC-USD", {d.date(): v for d, v in close.items()}, now)
        self.assertEqual((point["observed_day"], point["close_usd"]), ("2026-12-25", 198))

    def test_bad_symbol_on_second_query_is_not_recovered(self, sleep):
        old = pd.DataFrame({"Close": self.old})
        wrong = pd.DataFrame({("Close", "QQQ"): self.full})
        with patch.object(rm.yf, "download", side_effect=[old, wrong]) as source:
            with self.assertRaisesRegex(ValueError, "símbolo distinto"):
                rm.download_core("CIBR", self.ref, self.now, self.retries)
        self.assertEqual(source.call_count, 2)
