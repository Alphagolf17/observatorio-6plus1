from datetime import date, datetime, timezone
from unittest import TestCase

import pandas as pd

from amplitud_etf import build, build_asia, required_sessions


class TestAmplitud(TestCase):
    def setUp(self):
        self.ref = date(2026,12,2)
        self.now = datetime(2026,12,3,2,tzinfo=timezone.utc)
        self.dates = pd.DatetimeIndex(required_sessions(self.ref,61,self.now))
        self.series = {s: pd.Series(range(100,161),index=self.dates,dtype=float)
                       for s in ("SPY","RSP","SOXX","SMH")}

    def test_calendar_excludes_thanksgiving_and_includes_half_day(self):
        self.assertNotIn(pd.Timestamp("2026-11-26"),self.dates)
        self.assertIn(pd.Timestamp("2026-11-27"),self.dates)
        pair = build(self.series,self.ref,self.now)["pairs"]["RSP/SPY"]
        self.assertEqual(pair["windows"]["5"]["difference_pp"],0)
        self.assertEqual(pair["windows"]["20"]["end_date"],"2026-12-02")

    def test_gap_not_replaced_by_earlier_date(self):
        self.series["RSP"] = self.series["RSP"].drop(self.dates[-12])
        pair = build(self.series,self.ref,self.now)["pairs"]["RSP/SPY"]["windows"]
        self.assertEqual(pair["5"]["status"],"available")
        self.assertEqual(pair["20"]["status"],"missing_or_invalid_prices")

    def test_spy_gap_also_blocks_soxx_smh(self):
        self.series["SPY"] = self.series["SPY"].drop(self.dates[-3])
        self.assertEqual(build(self.series,self.ref,self.now)["pairs"]["SOXX/SMH"]["windows"]["5"]["missing_symbols"],["SPY"])

    def test_open_reference_is_not_a_close(self):
        too_early = datetime(2026,12,2,20,59,tzinfo=timezone.utc)
        status = build(self.series,self.ref,too_early)["pairs"]["RSP/SPY"]["windows"]["5"]["status"]
        self.assertEqual(status,"calendar_or_close_unverified")

    def test_unadjusted_split_degrades_only_affected_windows(self):
        self.series["SOXX"].loc[:"2026-11-04"] *= 3
        pair = build(self.series,self.ref,self.now)["pairs"]["SOXX/SPY"]["windows"]
        self.assertEqual(pair["5"]["status"],"available")
        self.assertEqual(pair["60"]["status"],"soxx_split_review")

    def test_future_row_does_not_change_results(self):
        before = build(self.series,self.ref,self.now)
        self.series["RSP"].loc[pd.Timestamp("2026-12-03")] = 100000
        self.assertEqual(build(self.series,self.ref,self.now),before)

    def test_jan_first_2027_is_not_counted(self):
        dates = required_sessions(date(2027,1,4),2,datetime(2027,1,5,2,tzinfo=timezone.utc))
        self.assertEqual(dates,[date(2026,12,31),date(2027,1,4)])

    def test_main_supplemental_failure_keeps_core_snapshot(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import radar_multiactivo as radar
        dates = pd.bdate_range(end=self.ref,periods=90)
        close = pd.Series(range(100,190),index=dates,dtype=float)

        calls = []

        def download(s):
            calls.append(s)
            if s in ("RSP","SOXX","INDA"):
                raise TimeoutError("provider")
            return close

        fixed = self.now

        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)

        with TemporaryDirectory() as tmp:
            out, history = Path(tmp)/"output",Path(tmp)/"history"
            with patch.multiple(radar,OUT=out,HISTORY=history,datetime=FixedDateTime,
                                download_close=download,get_reference_date=lambda:self.ref):
                radar.main()
            self.assertEqual(calls[:3], ["SPY", "BTC-USD", "GLD"])
            data = json.loads((out/"radar_multiactivo.json").read_text())
            self.assertEqual(data["coverage"],{"expected":20,"valid":20})
            self.assertEqual(len(data["assets"]),20)
            self.assertEqual(data["supplemental_etf_breadth"]["pairs"]["RSP/SPY"]["windows"]["5"]["missing_symbols"],["RSP"])
            asia = data["supplemental_etf_asia"]["pairs"]
            self.assertEqual(asia["INDA/SPY"]["windows"]["5"]["missing_symbols"], ["INDA"])
            self.assertEqual(asia["EWJ/SPY"]["windows"]["60"]["status"], "available")
            self.assertTrue((history/"clasificacion_2026-12-02.json").is_file())

    def test_asia_refuses_unverified_year_and_preserves_venue(self):
        day = date(2028, 1, 13)
        now = datetime(2028, 1, 14, tzinfo=timezone.utc)
        data = build_asia({}, day, now)
        self.assertEqual(data["instruments"]["INDA"]["mic"], "BATS")
        self.assertEqual(data["instruments"]["EWJ"]["mic"], "ARCX")
        self.assertEqual(data["pairs"]["INDA/SPY"]["windows"]["5"]["status"],
                         "calendar_or_close_unverified")
