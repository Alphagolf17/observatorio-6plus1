from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import io

from experimento_correccion_spy import calendar, first_crossings, load_bars, evaluate, sma_crossings, relative_crossings, recovery_confirmations, volume_comparison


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

    def test_relative_cross_equal_and_gap_no_lookahead(self):
        days = [date(2016,1,1)+timedelta(days=i) for i in range(25)]
        spy = {d:(100,100) for d in days}
        qqq = {d:(200,200 if i<21 else 198) for i,d in enumerate(days)}
        r = relative_crossings(days,spy,qqq)
        self.assertIsNone(r[days[20]])
        self.assertIs(r[days[21]],True)
        self.assertIs(r[days[22]],False)
        qqq[days[24]] = (200,1000)
        self.assertIs(relative_crossings(days,spy,qqq)[days[21]],True)
        spy.pop(days[20])
        self.assertIsNone(relative_crossings(days,spy,qqq)[days[21]])

    def test_relative_uses_both_symbols_and_cohort(self):
        days = calendar(warmup=True)
        spy = {d:(100,100) for d in days}
        qqq = {d:(200,200) for d in days}
        r = evaluate(spy, detector="relative20", qqq=qqq)
        self.assertEqual(r["valid_count"],734)
        self.assertEqual(r["warmup_observed_sessions"],252)
        self.assertEqual(r["qqq_warmup_observed_sessions"],252)
        self.assertEqual(r["paired_observed_sessions"],754)
        self.assertEqual(r["objective"],"adverse_before_recovery_at_closes")
        self.assertEqual(r["alert_episode_starts"],[])
        with self.assertRaises(ValueError):
            evaluate(spy, detector="relative20")

    def test_recovery_episode_strict_breakout_once_and_no_same_close(self):
        days = [date(2016,1,1)+timedelta(days=i) for i in range(75)]
        closes = [100]*64 + [90,89,92,90,90,90,90,90,91,92,93]
        bars = {d:(100,c) for d,c in zip(days,closes)}
        signals, episodes = recovery_confirmations(days,bars)
        self.assertIs(signals[days[64]],False)
        self.assertIs(signals[days[67]],False)  # second cross ignored
        self.assertIs(signals[days[72]],True)
        self.assertIs(signals[days[73]],False)
        self.assertEqual(len(episodes),1)
        self.assertEqual(episodes[0]["confirmation"],days[72].isoformat())

    def test_recovery_expiration_and_gap(self):
        days = [date(2016,1,1)+timedelta(days=i) for i in range(90)]
        closes = [100]*64 + [90]*21 + [91]*5
        bars = {d:(100,c) for d,c in zip(days,closes)}
        signals, episodes = recovery_confirmations(days,bars)
        self.assertEqual(episodes[0]["status"],"expired")
        self.assertFalse(any(s is True for s in signals.values()))
        bars.pop(days[70])
        signals, episodes = recovery_confirmations(days,bars)
        self.assertEqual(episodes[0]["status"],"gap")
        self.assertIsNone(signals[days[71]])

    def test_recovery_baseline_uses_same_cohort_and_default_preserved(self):
        days = calendar(warmup=True)
        spy = {d:(100,100) for d in days}
        r = evaluate(spy,detector="recovery5")
        self.assertEqual(r["valid_count"],734)
        self.assertEqual(r["baseline_correction"]["valid_count"],734)
        self.assertEqual(r["matrix"],r["baseline_correction"]["matrix"])
        self.assertEqual(r["episodes"],[])
        self.assertEqual(evaluate(spy)["valid_count"],670)
        with self.assertRaises(ValueError):
            evaluate(spy,"QQQ",detector="recovery5")

    def test_volume_threshold_prior_only_and_gap(self):
        days = [date(2016,1,1)+timedelta(days=i) for i in range(25)]
        bars = {d:(100,100 if i<20 else 99) for i,d in enumerate(days)}
        # Mediana previa 100; incluye igualdad, no volumen futuro.
        vols = {d:100 for d in days}
        vols[days[20]] = 150
        base, candidate = volume_comparison(days,bars,vols)
        self.assertIsNone(candidate[days[19]])
        self.assertIs(base[days[20]],True)
        self.assertIs(candidate[days[20]],True)
        vols[days[20]] = 149
        self.assertIs(volume_comparison(days,bars,vols)[1][days[20]],False)
        vols[days[24]] = 100000
        self.assertIs(volume_comparison(days,bars,vols)[1][days[20]],False)
        vols.pop(days[19])
        base, candidate = volume_comparison(days,bars,vols)
        self.assertIsNone(base[days[20]])
        self.assertIsNone(candidate[days[20]])

    def test_volume_loader_positive_only_and_reserve_untouched(self):
        data = ("date,open,close,volume,symbol,source,price_basis\n"
                "2016-01-04,100,101,0,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted\n"
                "2016-01-05,100,101,150,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted\n"
                "2020-01-02,BAD,BAD,BAD,BAD,BAD,BAD\n")
        volumes = {}
        with patch.object(Path,"open",return_value=io.StringIO(data)):
            load_bars(Path("csv"),warmup=True,volumes=volumes)
        self.assertEqual(volumes,{date(2016,1,4):None,date(2016,1,5):150})

    def test_volume_common_cohort_and_zero_denominator(self):
        days = calendar(warmup=True)
        bars = {d:(100,100) for d in days}
        volumes = {d:100 for d in days}
        result = evaluate(bars,detector="volume20",volumes=volumes)
        self.assertEqual(result["valid_count"],734)
        self.assertEqual(result["valid_count"],result["baseline_price_only"]["valid_count"])
        self.assertIsNone(result["incremental_criterion"]["met"])
        volumes.pop(days[300])
        result = evaluate(bars,detector="volume20",volumes=volumes)
        self.assertEqual(result["valid_count"],713)
        self.assertEqual(result["valid_count"],result["baseline_price_only"]["valid_count"])
