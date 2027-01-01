import unittest
from datetime import datetime
from calendario_h10 import metadata, expected


class H10ScheduleTest(unittest.TestCase):
    def check(self, observed, stamp, status, expected_date):
        cutoff = datetime.fromisoformat(stamp)
        try:
            dates = expected(cutoff)[0]
        except ValueError:
            dates = []
        details, result = metadata(observed,cutoff,dates)
        self.assertEqual(result,status)
        self.assertEqual(details["expected_observation_date"],expected_date)
        return details

    def test_new_year_release_boundary(self):
        d = self.check("2026-12-24","2027-01-01T16:00:00+00:00","within_h10_schedule","2026-12-24")
        self.assertEqual(d["scheduled_release_at_utc"],"2026-12-28T21:15:00+00:00")
        self.assertEqual(d["next_scheduled_release_at_utc"],"2027-01-04T21:15:00+00:00")
        self.check("2026-12-24","2027-01-04T21:14:59+00:00","within_h10_schedule","2026-12-24")
        self.check("2026-12-24","2027-01-04T21:15:00+00:00","h10_unexpected_date","2026-12-31")
        self.check("2026-12-31","2027-01-04T21:15:00+00:00","within_h10_schedule","2026-12-31")

    def test_holiday_monday_stale_future_and_unverified(self):
        self.check("2027-01-08","2027-01-18T21:16:00Z","within_h10_schedule","2027-01-08")
        self.check("2027-01-15","2027-01-19T21:15:00Z","within_h10_schedule","2027-01-15")
        # Previous Wednesday is within seven days, but not the scheduled week-end.
        self.check("2027-01-13","2027-01-19T21:15:00Z","h10_unexpected_date","2027-01-15")
        self.check("2027-01-21","2027-01-19T21:15:00Z","h10_unexpected_date","2027-01-15")
        self.check("2027-01-15","2028-01-03T22:00:00Z","h10_calendar_unverified",None)
        self.check("2027-01-15","2027-01-19T21:15:00","h10_calendar_unverified",None)

    def test_expected_week_has_no_christmas_and_detects_hole(self):
        cutoff = datetime.fromisoformat("2027-01-01T16:30:00Z")
        details, result = metadata("2026-12-24",cutoff,["2026-12-21","2026-12-23","2026-12-24"])
        self.assertEqual(result,"h10_incomplete_week")
        self.assertEqual(details["expected_week_dates"],["2026-12-21","2026-12-22","2026-12-23","2026-12-24"])
        self.assertEqual(details["missing_week_dates"],["2026-12-22"])

    def test_daylight_saving(self):
        d = self.check("2027-03-12","2027-03-15T20:15:00Z","within_h10_schedule","2027-03-12")
        self.assertEqual(d["scheduled_release_at_utc"],"2027-03-15T20:15:00+00:00")

    def test_collector_manifest_uses_observed_week_not_age_window(self):
        from unittest.mock import patch
        import collector
        stamp = "2027-01-01T16:30:00+00:00"
        for omit,status in ((None,"within_h10_schedule"),("2026-12-22","h10_incomplete_week")):
            dates = [d for d in ("2026-12-21","2026-12-22","2026-12-23","2026-12-24") if d != omit]
            summary = {"collected_at_utc":stamp,"markets":{},"macro":{}}
            response = {"observations":[{"date":d,"value":"125"} for d in dates]}
            with patch.object(collector,"STAMP",stamp),patch.object(collector,"SUMMARY",summary), \
                 patch.object(collector,"fetch",return_value=response),patch.object(collector,"save_csv"):
                collector.fred("DTWEXBGS","mock")
            manifest = collector.series_manifest(summary)
            self.assertEqual(manifest["schema_version"],2)
            row = next(r for r in manifest["series"] if r["id"]=="DTWEXBGS")
            self.assertEqual(row["observation_age_calendar_days"],8)
            self.assertEqual(row["status"],status)
            self.assertIsNone(row["published_at_utc"])
            self.assertIsNone(row["review_after_calendar_days"])
            self.assertEqual(row["release_schedule"]["missing_week_dates"],[omit] if omit else [])
