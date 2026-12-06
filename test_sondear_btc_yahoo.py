import unittest
from datetime import date, datetime
from unittest.mock import Mock

from sondear_btc_yahoo import probe


SESSION = date(2026, 12, 4)
UTC_END = datetime.fromisoformat("2026-12-05T00:00:00+00:00")
CURRENT = (UTC_END, 100)
PRIOR = (datetime.fromisoformat("2026-12-03T00:00:00+00:00"), 30)
EXPECTED = (datetime.fromisoformat("2026-12-04T00:00:00+00:00"), 40)


class TestProbe(unittest.TestCase):
    def run_after_close(self, rows):
        result = probe(SESSION, lambda: UTC_END, lambda: ("test", rows))
        self.assertFalse(result["eligible_for_radar"])
        self.assertNotIn("price", result)
        return result

    def test_skip_open_session_without_fetch(self):
        fetch = Mock()
        result = probe(SESSION, lambda: EXPECTED[0], fetch)
        fetch.assert_not_called()
        self.assertEqual(result["status"], "session_still_open")

    def test_only_a_provisional_and_prior_bar_does_not_count(self):
        result = self.run_after_close([PRIOR, CURRENT])
        self.assertEqual(result["latest_calendar_closed_date_in_response"], "2026-12-03")
        self.assertEqual(result["status"], "requested_close_missing")

    def test_expected_bar_at_boundary(self):
        result = self.run_after_close([PRIOR, EXPECTED, CURRENT])
        self.assertEqual(result["status"], "requested_close_observed")
        self.assertEqual(result["closed_rows_in_response"], 2)

    def test_refuses_missing_timezone_and_invalid_close(self):
        self.assertEqual(self.run_after_close([(EXPECTED[0].replace(tzinfo=None), 40)])["status"],
                         "download_or_schema_error")
        self.assertEqual(self.run_after_close([(EXPECTED[0], 0)])["status"], "requested_close_invalid")


if __name__ == "__main__":
    unittest.main()
