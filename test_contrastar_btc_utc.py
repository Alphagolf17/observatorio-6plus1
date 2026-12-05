import unittest
from datetime import datetime, timezone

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
        return check(payload(self.daily), payload(self.hourly), CUTOFF, 1)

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
                    check(payload(self.daily), payload(self.hourly + [bad]), CUTOFF, 1)
