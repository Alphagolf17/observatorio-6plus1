from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import csv
import json

import pandas as pd

import collector
import radar_multiactivo as radar


class TestCierresProduccion(TestCase):
    def setUp(self):
        self.ref = date(2026, 12, 3)
        self.now = datetime.fromisoformat('2026-12-04T02:10:00+00:00')

    def test_collector_rejects_provisional_future_row(self):
        dates = pd.bdate_range(end='2026-12-04', periods=30)
        val = {"1. open": "10", "2. high": "12", "3. low": "9",
               "4. close": "11", "5. volume": "100"}
        fixture = {"Time Series (Daily)": {str(d.date()): val for d in dates}}
        with TemporaryDirectory() as tmp, patch.dict(collector.SUMMARY, {'markets': {}}), \
             patch.object(collector, 'OUT', Path(tmp)), patch.object(collector, 'fetch', return_value=fixture):
            collector.market('SPY', 'test', self.ref)
            with (Path(tmp)/'market_SPY.csv').open() as fp:
                self.assertEqual(list(csv.DictReader(fp))[-1]['date'], '2026-12-03')

    def simulate(self, arrives):
        calls = []
        def market(sym, key, expected):
            self.assertEqual(expected, self.ref)
            previous = '2026-12-02' if sym == 'SMH' and (not arrives or sym not in calls) else '2026-12-03'
            calls.append(sym)
            collector.SUMMARY['markets'][sym] = {'last_date': previous, 'observations': 100}
        def macro(sym, key):
            collector.SUMMARY['macro'][sym] = {'last_date': '2026-12-02', 'observations': 501}
        with TemporaryDirectory() as tmp, patch.object(collector, 'OUT', Path(tmp)), \
             patch.object(collector, 'market', side_effect=market), patch.object(collector, 'fred', side_effect=macro), \
             patch.object(collector.time, 'sleep'), patch.dict(collector.os.environ,
                {'ALPHAVANTAGE_API_KEY': 'dummy-a', 'FRED_API_KEY': 'dummy-f'}), \
             patch.object(collector, 'datetime', wraps=datetime) as clk:
            clk.now.return_value = self.now
            code = collector.main()
            data = json.loads((Path(tmp)/'report.json').read_text())
        self.assertEqual(calls, ['SPY','QQQ','SMH','ASML','AVGO','SMH'])
        return code, data

    def test_alpha_lag_recovers_on_one_retry(self):
        code, data = self.simulate(True)
        self.assertEqual(code,0)
        self.assertTrue(data['complete'])
        self.assertEqual(data['market_alignment']['retried'],['SMH'])

    def test_alpha_lag_cannot_be_marked_complete(self):
        code, data = self.simulate(False)
        self.assertEqual(code,1)
        self.assertFalse(data['complete'])
        self.assertEqual(data['market_alignment']['missing_or_late'],['SMH'])

    def test_yahoo_lag_recovers_after_first_attempt(self):
        idx = pd.bdate_range(end=self.ref,periods=90)
        series = pd.Series(range(100,190),index=idx,dtype=float)
        with patch.object(radar,'download_close',side_effect=[series.iloc[:-1], series]) as fetch, patch.object(radar.time,'sleep'):
            prices, failures = radar.load_benchmark(self.ref,self.now)
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(prices.index[-1].date(),self.ref)
            self.assertEqual(len(failures),1)

    def test_yahoo_failure_keeps_diagnostic_without_inventing_prices(self):
        with TemporaryDirectory() as tmp, patch.object(radar,'OUT',Path(tmp)/'output'), \
             patch.object(radar,'HISTORY',Path(tmp)/'history'), \
             patch.object(radar,'get_reference_date',return_value=self.ref), \
             patch.object(radar,'download_close',side_effect=TimeoutError("secret probe")) as fetch, \
             patch.object(radar.time,'sleep'):
            with self.assertRaises(SystemExit):
                radar.main()
            self.assertEqual(fetch.call_count,3)
            path = radar.OUT/'radar_multiactivo_status.json'
            status = json.loads(path.read_text())
            self.assertEqual(status['status'],'benchmark_unavailable')
            self.assertNotIn("secret probe",path.read_text())
            self.assertFalse((radar.OUT/'radar_multiactivo.json').exists())
            self.assertFalse(radar.HISTORY.exists())

    def test_explicit_bounds_replace_rolling_query(self):
        day = pd.Timestamp(self.ref)
        with patch.object(radar.yf,'download',
                          return_value=pd.DataFrame({'Close':[100]},index=[day])) as download:
            radar.download_close('SPY',self.ref)
        args, kwargs = download.call_args
        self.assertEqual(args,('SPY',))
        self.assertNotIn('period',kwargs)
        self.assertEqual(kwargs['end'],'2026-12-04')
        self.assertEqual(kwargs['auto_adjust'],True)

    def test_overlap_allows_constant_rescale_but_rejects_bad_returns(self):
        dates = pd.bdate_range(end=self.ref,periods=90)
        long = pd.Series(range(100,190),index=dates,dtype=float).iloc[:-1]
        short = pd.Series(range(100,190),index=dates,dtype=float).iloc[-10:] * .5
        joined = radar.extend_same_yahoo(long,short,'SPY',self.ref,self.now)
        self.assertEqual(len(joined),90)
        self.assertEqual(joined.iloc[-1],short.iloc[-1])
        self.assertAlmostEqual(joined.iloc[-2],short.iloc[-2])
        short.iloc[-3] *= 1.01
        with self.assertRaisesRegex(ValueError,'incompatible'):
            radar.extend_same_yahoo(long,short,'SPY',self.ref,self.now)

    def test_overlap_never_skips_an_expected_close(self):
        dates = pd.bdate_range(end=self.ref,periods=90)
        prices = pd.Series(range(100,190),index=dates,dtype=float)
        with self.assertRaisesRegex(ValueError,'Falta sesión'):
            radar.extend_same_yahoo(prices.iloc[:-2],prices.iloc[-10:].drop(dates[-2]),
                                   'SPY',self.ref,self.now)
