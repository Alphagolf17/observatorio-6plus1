from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import io

from experimento_correccion_spy import calendar, first_crossings, load_bars, evaluate, sma_crossings


class CorrectionTest(TestCase):
    def test_calendar_extraordinary_and_early(self):
        days = calendar()
        self.assertNotIn(date(2018, 12, 5), days)
        self.assertIn(date(2018, 11, 23), days)
        self.assertEqual(len(days), 754)

    def test_first_crossing_not_every_stressed_session(self):
        days = [date(2017, 1, 1) + timedelta(days=i) for i in range(70)]
        closes = [100] * 64 + [90, 89, 92, 90, 91, 89]
        bars = {d: (100, c) for d, c in zip(days, closes)}
        r = first_crossings(days, bars)
        self.assertIsNone(r[days[63]])
        self.assertEqual([d for d in days if r[d] is True], [days[64], days[67], days[69]])
        bars.pop(days[66])
        self.assertIsNone(first_crossings(days, bars)[days[67]])

    def test_loader_never_parses_holdout_price(self):
        data = ("date,open,close,symbol,source,price_basis\n"
                "2019-12-31,100,101,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted\n"
                "2020-01-02,no-price,no-price,BAD,BAD,BAD\n")
        with patch.object(Path, "open", return_value=io.StringIO(data)):
            self.assertEqual(load_bars(Path("csv")), {date(2019, 12, 31): (100, 101)})

    def test_explicit_qqq_rejects_spy_and_preserves_cutoff(self):
        data = ("date,open,close,symbol,source,price_basis\n"
                "2019-12-31,100,101,QQQ,Yahoo Finance via yfinance,dividend_and_split_adjusted\n"
                "2020-01-02,no-price,no-price,BAD,BAD,BAD\n")
        with patch.object(Path, "open", return_value=io.StringIO(data)):
            self.assertEqual(load_bars(Path("csv"), "QQQ"), {date(2019, 12, 31): (100, 101)})
        with patch.object(Path, "open", return_value=io.StringIO(data)):
            with self.assertRaises(ValueError):
                load_bars(Path("csv"))

    def test_symbol_changes_only_identity(self):
        days = calendar()
        bars = {d: (100, 90 if i == 64 else 100) for i, d in enumerate(days)}
        spy = evaluate(bars)
        qqq = evaluate(bars, "QQQ")
        self.assertEqual(spy["matrix"], qqq["matrix"])
        self.assertEqual(spy["alerts"], qqq["alerts"])
        self.assertEqual(qqq["universe"], "QQQ")

    def test_sma_cross_equal_and_gap_no_lookahead(self):
        days = [date(2016,1,1)+timedelta(days=i) for i in range(203)]
        bars = {d:(100,100 if i<200 else 99) for i,d in enumerate(days)}
        result = sma_crossings(days,bars)
        self.assertIsNone(result[days[199]])
        self.assertIs(result[days[200]],True)
        self.assertIs(result[days[201]],False)
        bars[days[-1]] = (100,10000)
        self.assertEqual(sma_crossings(days,bars)[days[200]],True)
        bars.pop(days[198])
        self.assertIsNone(sma_crossings(days,bars)[days[200]])

    def test_sma_calendar_warmup_and_bounds(self):
        self.assertEqual(len(calendar(warmup=True)),1006)
        self.assertEqual(len(calendar()),754)
        data = ("date,open,close,symbol,source,price_basis\n"
                "2016-01-04,100,101,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted\n"
                "2020-01-02,INVALID,INVALID,BAD,BAD,BAD\n")
        with patch.object(Path,"open",return_value=io.StringIO(data)):
            self.assertIn(date(2016,1,4),load_bars(Path("csv"),warmup=True))
