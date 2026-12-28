import io
import unittest
from unittest.mock import patch
from datetime import date, timedelta
from pathlib import Path
from auditar_empalme_spy import compare, load_archive


def sample():
    return {date(2016, 1, 4)+timedelta(days=i): (100+i, 102+i, 99+i, 101+i, 50)
            for i in range(20)}


class SpliceTest(unittest.TestCase):
    def test_constant_scale_is_compatible(self):
        old = sample()
        new = {d: tuple(x*0.9 for x in v) for d,v in old.items()}
        self.assertEqual(compare(old, new)["status"], "compatible_observed_overlap")

    def test_material_difference(self):
        old = sample()
        new = dict(old)
        day = list(new)[5]
        new[day] = tuple(x*1.005 for x in new[day])
        result = compare(old, new)
        self.assertEqual(result["status"], "material_difference")
        self.assertEqual(result["dates_with_material_ohlc_deviation"], 1)
        self.assertEqual(result["intervals_with_material_return_deviation"], 2)

    def test_missing_and_short_abstain(self):
        old = sample()
        new = dict(old)
        new.pop(next(iter(new)))
        self.assertEqual(compare(old, new)["status"], "unavailable")
        self.assertEqual(compare(new, new)["status"], "unavailable")

    def test_archive_currency_and_base_and_cutoff(self):
        header = "date,open,high,low,close,volume,symbol,source,price_basis,retrieved_at_utc,currency\n"
        row = "2016-01-04,100,102,99,101,50,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted,2026-12-19T14:57:21+00:00,USD\n"
        with patch.object(Path, "open", return_value=io.StringIO(header+row+"2017-01-03,INVALID\n")):
            self.assertEqual(len(load_archive(Path("csv"))[0]), 1)
        for wrong in [row.replace("USD","EUR"), row.replace("dividend_and_split_adjusted","nominal_unadjusted")]:
            with patch.object(Path, "open", return_value=io.StringIO(header+wrong)):
                with self.assertRaises(ValueError):
                    load_archive(Path("csv"))
