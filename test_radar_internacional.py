"""Calendarios, precios ajustados y ausencias con datos sintéticos."""
from datetime import datetime, date, time, timezone
from zoneinfo import ZoneInfo
import unittest

import radar_internacional as r

NOW = datetime(2026,12,28,19,tzinfo=timezone.utc)
REF = date(2026,12,24)


def chart(s):
    ex = "PAR" if s.endswith(".PA") else "KSC"
    zone, currency, _, _, stocks = r.MARKETS[ex]
    days = r.sessions(ex,NOW)
    stamps = [int(datetime.combine(d,time(9),ZoneInfo(zone)).timestamp()) for d in days]
    prices = [100]*120+[110]
    return {"chart":{"result":[{
        "meta":dict(exchangeTimezoneName=zone, exchangeName=ex, symbol=s, currency=currency,
                    instrumentType="EQUITY" if s in stocks else "ETF", dataGranularity="1d",
                    regularMarketTime=int(NOW.timestamp())),
        "timestamp":stamps,
        "indicators":{"quote":[{"volume":[40]*120+[60],"close":prices}],
                      "adjclose":[{"adjclose":prices.copy()}]},
    }]}}


class LocalRadarTests(unittest.TestCase):
    def test_calendar_holiday_shift_and_year_end(self):
        day = datetime(2026,12,31,20,tzinfo=timezone.utc)
        self.assertEqual(r.sessions("KSC",day)[-1],date(2026,12,30))
        self.assertEqual(r.sessions("PAR",day)[-1],date(2026,12,31))
        self.assertNotIn(date(2026,7,17),r.sessions("KSC",NOW))
        self.assertIn(date(2026,7,17),r.sessions("PAR",NOW))
        self.assertEqual(r.sessions("PAR",NOW.replace(hour=13))[-1],REF)
        self.assertEqual(r.sessions("KSC",NOW.replace(hour=13))[-1],NOW.date())
        self.assertEqual(r.sessions("KSC",NOW,REF)[-1],REF)
        with self.assertRaises(ValueError):
            r.sessions("KSC",NOW.replace(year=2028))

    def test_currency_and_cleared_close(self):
        def loader(symbol):
            data = chart(symbol)
            obj = data["chart"]["result"][0]
            if symbol == "SU.PA":
                obj["meta"]["currency"]="USD"
            if symbol == "005930.KS":
                obj["indicators"]["adjclose"][0]["adjclose"][-1]=None
            return data
        out = r.run(NOW,loader=loader)
        self.assertEqual(out["coverage"],1)
        self.assertIn("SU.PA",out["errors"])
        self.assertEqual(out["rows"]["005930.KS"]["previous"],"2026-12-24")
        self.assertNotIn("returns",out["rows"]["005930.KS"])
        self.assertIn("1/3",str(r.markdown(out)))

    def test_missing_benchmark_only_removes_affected_horizon(self):
        def loader(symbol):
            data = chart(symbol)
            obj = data["chart"]["result"][0]
            if symbol == "IND.PA":
                obj["indicators"]["adjclose"][0]["adjclose"][-6]=None
            if symbol == "091160.KS":
                raise TimeoutError
            return data
        out = r.run(NOW,loader=loader)
        self.assertEqual(out["coverage"],3)
        row = out["rows"]["SU.PA"]
        self.assertAlmostEqual(row["returns"][120],10)
        self.assertEqual(row["relative_volume"],1.5)
        self.assertIsNone(row["comparisons"]["IND.PA"]["excess_pp"][5])
        self.assertEqual(row["comparisons"]["IND.PA"]["excess_pp"][20],0)
        self.assertIn("091160.KS",out["errors"])

    def test_reject_duplicate_and_omit_short_session_volume(self):
        data = chart("SU.PA")
        t = data["chart"]["result"][0]["timestamp"]
        t[2]=t[1]
        with self.assertRaises(ValueError):
            r.prices(data,"SU.PA","PAR",r.sessions("PAR",NOW))
        days=r.sessions("PAR",NOW,REF)
        values={d:(11,100) for d in days}
        self.assertIsNone(r.company(values,set(),days,"PAR",{})["relative_volume"])
        self.assertIn("reason",r.company({**values,days[7]:(None,10)},set(),days,"PAR",{}))
