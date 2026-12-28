"""Escenarios artificiales con fechas de bolsa reales, sin descargar datos."""
from dataclasses import replace
from datetime import date, datetime, time, timezone
import math
import unittest
from unittest.mock import Mock

import radar_empresas as r

NOW = datetime(2026, 12, 28, 17, tzinfo=timezone.utc)
DAY = date(2026, 12, 24)
DAYS = r.required_sessions(DAY, 121, NOW)
TIMES = [int(datetime.combine(d, time(9, 30), r.NY).timestamp()) for d in DAYS]


def chart(s):
    prices = [100.0] * 121
    return {"chart": {"result": [dict(
        meta=dict(symbol=s, currency="USD", exchangeName="NMS", dataGranularity="1d",
                  instrumentType="ETF" if s in r.FUNDS else "EQUITY",
                  exchangeTimezoneName=r.NY.key, regularMarketTime=int(NOW.timestamp())),
        timestamp=TIMES.copy(),
        indicators={"quote": [dict(close=prices.copy(), open=prices.copy(), high=[102]*121,
                                   low=[98]*121, volume=[100]*121)],
                    "adjclose": [dict(adjclose=[50.0]*121)]})]}}


def bars():
    return [r.Bar(d, 100, 92, 96, 100, 96) for d in DAYS[:-1]]


class CompaniesTests(unittest.TestCase):
    def test_strict_windows_and_price_basis(self):
        def loader(symbol):
            p = chart(symbol)
            if symbol == "MU":
                p["chart"]["result"][0]["indicators"]["adjclose"][0]["adjclose"][-1] = 60
            return p
        one = Mock(side_effect=loader)
        res = r.run(DAY, NOW, "ia", one)
        self.assertEqual(res["coverage"], 10)
        self.assertEqual(one.call_count, len(set(r.FIRST) | set(r.FIRST.values()) | {"SPY"}))
        mu = res["rows"]["MU"]
        self.assertEqual(mu["rank"], 1)
        self.assertEqual(mu["old_rank"], 1)
        self.assertEqual(res["rows"]["SNDK"]["rank"], 2)
        for n in r.WINDOWS:
            self.assertAlmostEqual(mu["sector_pp"][n], 20)
        self.assertEqual(mu["raw_close"], 100)
        self.assertEqual(mu["adjusted"], 60)
        self.assertIsNone(mu["relative_volume"])
        self.assertIn("10/10", str(r.markdown(res)))

    def test_mismatch_and_unavailable_data(self):
        for bad in (dict(symbol="BAD"), dict(currency="CAD"), dict(exchangeTimezoneName="UTC"),
                    dict(regularMarketTime=TIMES[-1]), dict(instrumentType="ETF")):
            p = chart("MU")
            p["chart"]["result"][0]["meta"].update(bad)
            with self.assertRaises(r.Excluded):
                r.parse(p, "MU", DAYS)
        for key in ("high", "volume", "adjclose", "date"):
            p = chart("MU")
            series = p["chart"]["result"][0]
            if key == "date":
                series["timestamp"][10] = TIMES[9]
            elif key == "adjclose":
                series["indicators"]["adjclose"][0][key][0] = math.nan
            else:
                series["indicators"]["quote"][0][key][30] = 0
            with self.assertRaises(r.Excluded):
                r.parse(p, "MU", DAYS)

    def test_open_day_no_download_and_failed_sector_isolated(self):
        fetch = Mock()
        with self.assertRaises(ValueError):
            r.run(NOW.date(), NOW, loader=fetch)
        fetch.assert_not_called()
        def loader(s):
            if s == "XLK":
                raise TimeoutError("detalle interno")
            return chart(s)
        result = r.run(DAY, NOW, loader=loader)
        self.assertEqual(result["coverage"], 8)
        self.assertEqual(result["rows"]["MSFT"]["state"], "descartada")
        self.assertNotIn("detalle interno", str(result))
        self.assertEqual(r.run(DAY, NOW, "mineras", chart)["rows"]["GDX"]["gdx_gld"]["sma60"], 1)

    def test_breakout_retest_failure_and_target(self):
        seq = bars()
        seq[10] = replace(seq[10], high=112)
        seq[-1] = replace(seq[-1], high=103, close=102, volume=200)
        self.assertEqual(r.pattern(seq)["pattern"], "ruptura inicial")
        seq[-2] = replace(seq[-2], high=103, close=102, volume=180)
        seq[-1] = replace(seq[-1], low=100.25, close=101)
        p = r.pattern(seq)
        self.assertEqual(p["state"], "preparación")
        self.assertEqual(p["target"], 112)
        self.assertEqual(p["max_price"], 102)
        seq[-1] = replace(seq[-1], low=99)
        self.assertEqual(r.pattern(seq)["state"], "invalidada")
        seq[-2] = replace(seq[-2], volume=110)
        self.assertNotEqual(r.pattern(seq)["state"], "preparación")

    def test_no_forced_target_and_no_chasing(self):
        seq = bars()
        seq[-2] = replace(seq[-2], low=91, high=92.5, close=92.25)
        seq[-1] = replace(seq[-1], low=92.2, high=94, close=93)
        p = r.pattern(seq)
        self.assertEqual(p["pattern"], "recuperación confirmada")
        self.assertIsNone(p["target"])
        self.assertIsNone(p["max_price"])
        for i in range(20,25):
            seq[i] = replace(seq[i], high=95 if i == 22 else 94, close=93)
        p = r.pattern(seq)
        self.assertEqual(p["target"], 95)
        self.assertLess(p["max_price"], 93)
        self.assertEqual(p["state"], "vigilancia")
        seq[-1] = replace(seq[-1], close=94)
        self.assertEqual(r.pattern(seq)["state"], "extendida")

    def test_split_suppresses_volume(self):
        seq = bars()
        self.assertEqual(r.relative_volume(seq, len(seq)-1), 1)
        seq[-10] = replace(seq[-10], split=True)
        self.assertIsNone(r.relative_volume(seq, len(seq)-1))
