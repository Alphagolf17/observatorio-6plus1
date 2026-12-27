import contextlib
import io
import json
import unittest
from datetime import date
from unittest.mock import patch

import pandas as pd

import sondear_historico


def frame(dates=("2002-01-02", "2002-01-03"), symbol="SPY"):
    return pd.DataFrame(
        [[10, 12, 9, 11, 100]] * len(dates),
        index=pd.DatetimeIndex(dates),
        columns=pd.MultiIndex.from_product([sondear_historico.FIELDS, [symbol]]),
    )


class CoverageTest(unittest.TestCase):
    def run_audit(self, data):
        with patch.object(sondear_historico.yf, "download", return_value=data) as mock:
            result = sondear_historico.audit("SPY", date(2002, 1, 1), date(2016, 1, 1))
            self.assertEqual(mock.call_args.kwargs["end"], "2016-01-01")
            return result

    def test_metadata_only_and_explicit_limit(self):
        result = self.run_audit(frame())
        self.assertEqual((result["first_date"], result["last_date"], result["observed_rows"]),
                         ("2002-01-02", "2002-01-03", 2))
        self.assertFalse(result["calendar_continuity_verified"])
        self.assertFalse(result["point_in_time_verified"])
        self.assertNotIn("close", result)

    def test_invalid_window_no_query(self):
        with patch.object(sondear_historico.yf, "download") as mock:
            for start, end in [(date(1992, 1, 1), date(2000, 1, 1)),
                               (date(2002, 1, 1), date(2020, 1, 1))]:
                with self.assertRaises(ValueError):
                    sondear_historico.audit("SPY", start, end)
            mock.assert_not_called()

    def test_invalid_dates_or_symbol(self):
        for data in [frame(("2002-01-02", "2002-01-02")),
                     frame(("2002-01-03", "2002-01-02")),
                     frame(("2002-01-05",)), frame(("2016-01-01",)),
                     frame(symbol="QQQ")]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.run_audit(data)

    def test_cli_invalid_ohlcv_no_prices(self):
        data = frame()
        data.iloc[0, 0] = 123456
        out = io.StringIO()
        with patch.object(sondear_historico.yf, "download", return_value=data), \
             patch("sys.argv", ["sondear_historico.py", "--symbol", "SPY",
                                "--start", "2002-01-01", "--end", "2016-01-01"]), \
             contextlib.redirect_stdout(out):
            self.assertEqual(sondear_historico.main(), 1)
        self.assertEqual(json.loads(out.getvalue())["status"], "unavailable")
        self.assertNotIn("123456", out.getvalue())


if __name__ == "__main__":
    unittest.main()
