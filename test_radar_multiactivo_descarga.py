import unittest
from unittest.mock import patch

import pandas as pd

from radar_multiactivo import download_close


def frame(columns, index, values, names=None):
    if names is not None:
        columns = pd.MultiIndex.from_tuples(columns, names=names)
    return pd.DataFrame(values, index=pd.DatetimeIndex(index), columns=columns)


class DownloadCloseTests(unittest.TestCase):
    def fetch(self, data, ticker="SPY"):
        with patch("radar_multiactivo.yf.download", return_value=data) as download:
            close = download_close(ticker)
            self.assertEqual(download.call_args.args, (ticker,))
            self.assertTrue(download.call_args.kwargs["auto_adjust"])
            return close

    def test_regular_normalized_duplicate_even_with_invalid_first_price(self):
        data = frame(["Close"], ["2026-12-01 09:00", "2026-12-01 16:00"], [[None], [100.0]])
        with self.assertRaisesRegex(ValueError, "duplicadas por sesión"):
            self.fetch(data)

    def test_regular_flat_single_series_still_filters_invalid(self):
        data = frame(["Open", "Close"], ["2026-12-02", "2026-12-01", "2026-11-30"],
                     [[2, 3], [2, "NA"], [3, 5]])
        actual = self.fetch(data)
        self.assertEqual(actual.index.strftime("%Y-%m-%d").tolist(), ["2026-11-30", "2026-12-02"])
        self.assertEqual(actual.tolist(), [5, 3])

    def test_btc_duplicate_utc_session_even_with_invalid_second_price(self):
        index = pd.DatetimeIndex(["2026-12-02 01:00", "2026-12-02 01:00"], tz="Europe/Madrid")
        data = frame([("Close", "BTC-USD")], index, [[48000.0], [float("inf")]], ("Price", "Ticker"))
        with self.assertRaisesRegex(ValueError, "duplicadas por sesión.*BTC-USD"):
            self.fetch(data, "BTC-USD")

    def test_btc_legitimate_yfinance_shape_and_utc_labels(self):
        index = pd.DatetimeIndex(["2026-12-02 01:00", "2026-12-03 01:00"], tz="Europe/Madrid")
        data = frame([("Close", "BTC-USD"), ("Open", "BTC-USD")], index, [[48000, 48100], [49000, 48000]],
                     ("Price", "Ticker"))
        close = self.fetch(data, "BTC-USD")
        self.assertFalse(close.index.tz)
        self.assertEqual(close.index.strftime("%Y-%m-%d").tolist(), ["2026-12-02", "2026-12-03"])
        self.assertEqual(close.tolist(), [48000, 49000])

    def test_multiindex_close_symbol_and_ambiguity(self):
        options = (
            ([("Close", "QQQ")], ("Price", "Ticker"), "símbolo distinto"),
            ([("QQQ", "Close")], ("Ticker", "Price"), "símbolo distinto"),
            ([("Close", "SPY"), ("Close", "QQQ")], ("Price", "Ticker"), "ambigua"),
            ([("Close", "SPY"), ("Close", "SPY")], ("Price", "Ticker"), "ambigua"),
        )
        for columns, names, error in options:
            data = frame(columns, ["2026-12-02"], [[100] * len(columns)], names)
            with self.subTest(columns=columns), self.assertRaisesRegex(ValueError, error):
                self.fetch(data)

    def test_flat_ambiguous_close_and_valid_reversed_multiindex(self):
        with self.assertRaisesRegex(ValueError, "ambigua"):
            self.fetch(frame(["Close", "Close"], ["2026-12-02"], [[100, 101]]))
        self.assertEqual(self.fetch(frame([("SPY", "Close"), ("SPY", "Open")],
                         ["2026-12-02"], [[100, 99]], ("Ticker", "Price"))).tolist(), [100])
