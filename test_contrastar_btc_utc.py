import unittest
from datetime import datetime, timedelta, timezone

from contrastar_btc_utc import DAY, HOUR, check

CUTOFF = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc)
START = int(CUTOFF.timestamp()) - DAY


def payload(dates):
    return {"error": [], "result": {"XXBTZUSD": [[x, "0", "0", "0", close, "0", "0", 1]
                                                for x, close in dates], "last": 0}}


class TestBtcUtc(unittest.TestCase):
    def setUp(self):
        self.daily = [(START, "45200"), (START + DAY, "99")]
        self.hourly = [(START + i * HOUR, "45200") for i in range(25)]

    def run_check(self):
        return check(payload(self.daily), payload(self.hourly), CUTOFF, 1, daily_at=CUTOFF, hourly_at=CUTOFF)

    def test_exact_midnight_excludes_provisional(self):
        self.assertTrue(self.run_check()["passed"])
        self.assertEqual(self.run_check()["checks"][0]["date_utc"], "2026-12-04")

    def test_rejects_mismatch(self):
        self.daily[0] = (START, "45199")
        self.assertEqual(self.run_check()["checks"][0]["status"], "daily_hourly_mismatch")

    def test_rejects_missing_intermediate_hour(self):
        self.hourly.pop(12)
        self.assertEqual(self.run_check()["checks"][0]["status"], "missing_daily_or_hourly")

    def test_rejects_duplicate_or_wrong_zone_alignment(self):
        for bad in ((START, "45200"), (START + 60, "45200")):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "desalineada o duplicada"):
                    check(payload(self.daily), payload(self.hourly + [bad]), CUTOFF, 1, daily_at=CUTOFF, hourly_at=CUTOFF)

    def test_prior_capture_cannot_certify_its_then_provisional_close(self):
        before = CUTOFF - timedelta(minutes=1)
        result = check(payload(self.daily[:1]), payload(self.hourly[:24]), CUTOFF, 1,
                       daily_at=before, hourly_at=before)
        self.assertFalse(result["passed"])
        self.assertFalse(result["eligible_for_radar"])
        self.assertEqual(result["checks"][0]["status"], "missing_daily_or_hourly")

    def test_future_capture_and_truncated_payload_rejected(self):
        with self.assertRaisesRegex(ValueError, "posterior al corte"):
            check(payload(self.daily), payload(self.hourly), CUTOFF, 1,
                  daily_at=CUTOFF + timedelta(seconds=1), hourly_at=CUTOFF)
        self.hourly.pop()
        with self.assertRaisesRegex(ValueError, "vela provisional"):
            self.run_check()
