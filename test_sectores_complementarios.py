from datetime import date, datetime, timezone
from unittest import TestCase
from unittest.mock import Mock

import pandas as pd

from amplitud_etf import required_sessions, SECTOR_INSTRUMENTS, INDUSTRY_INSTRUMENTS
from sectores_complementarios import run


class SectorTest(TestCase):
    def setUp(self):
        self.ref = date(2026, 12, 24)
        self.now = datetime(2026, 12, 24, 18, tzinfo=timezone.utc)
        self.dates = pd.DatetimeIndex(required_sessions(self.ref, 61, self.now))
        self.series = pd.Series(range(100, 161), index=self.dates, dtype=float)

    def test_explicit_closed_reference_and_five_queries(self):
        download = Mock(return_value=self.series)
        result = run(self.ref, self.now, download)
        self.assertEqual(download.call_count, 5)
        self.assertEqual(set(result["instruments"]), set(SECTOR_INSTRUMENTS))
        self.assertEqual(result["quote_currency"], "USD")
        for pair in result["pairs"].values():
            self.assertEqual(pair["windows"]["60"]["status"], "available")
            self.assertEqual(pair["windows"]["60"]["difference_pp"], 0)
        self.assertNotIn(pd.Timestamp("2026-11-26"), self.dates)
        self.assertEqual(download.call_args.kwargs["end"], "2026-12-25")

    def test_missing_symbol_preserves_other_pairs(self):
        def download(symbol, **kwargs):
            if symbol == "XLC":
                raise TimeoutError()
            return self.series
        r = run(self.ref, self.now, download)
        self.assertEqual(r["download_errors"], {"XLC": "TimeoutError"})
        self.assertEqual(r["pairs"]["XLC/SPY"]["windows"]["20"]["status"], "missing_or_invalid_prices")
        self.assertEqual(r["pairs"]["XLRE/SPY"]["windows"]["60"]["status"], "available")

    def test_open_or_holiday_never_downloads(self):
        for day, now in ((self.ref, self.now.replace(hour=17)),
                         (date(2026, 12, 25), self.now.replace(day=26))):
            download = Mock()
            result = run(day, now, download)
            download.assert_not_called()
            self.assertEqual(result["pairs"]["XLY/SPY"]["windows"]["5"]["status"],
                             "calendar_or_close_unverified")

    def test_explicit_industry_batch_only(self):
        download = Mock(return_value=self.series)
        result = run(self.ref, self.now, download, group="industries")
        self.assertEqual([c.args[0] for c in download.call_args_list],
                         ["SPY", *INDUSTRY_INSTRUMENTS])
        self.assertEqual(set(result["instruments"]), {"XSW", "XAR", "KRE", "XBI"})
        for pair in result["pairs"].values():
            self.assertEqual(pair["windows"]["60"]["status"], "available")

    def test_industry_missing_and_holiday(self):
        def download(symbol, **kwargs):
            if symbol == "XSW":
                raise TimeoutError()
            return self.series
        result = run(self.ref, self.now, download, group="industries")
        self.assertEqual(result["pairs"]["XSW/SPY"]["windows"]["20"]["status"],
                         "missing_or_invalid_prices")
        self.assertEqual(result["pairs"]["XBI/SPY"]["windows"]["60"]["status"], "available")
        mock = Mock()
        result = run(date(2026, 12, 25), self.now.replace(day=26), mock, group="industries")
        mock.assert_not_called()
        self.assertEqual(result["pairs"]["KRE/SPY"]["windows"]["5"]["status"],
                         "calendar_or_close_unverified")
