from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from auditar_fred_vintages import audit_availability
from guardar_historico import VINTAGE_FIELDS


def row(day, stamp, value):
    return dict(date=day, known_at_utc=stamp, value=value)


class FredAvailabilityTest(TestCase):
    def setUp(self):
        self.rows = [
            row("2026-01-02", "2026-01-04T10:00:00Z", "1.5"),
            row("2026-01-02", "2026-01-06T10:00:00Z", "1.8"),
            row("2026-01-05", "2026-01-06T11:00:00Z", "2.0"),
        ]

    def audit(self, cutoff, dates=()):
        with patch("auditar_fred_vintages.load_rows", return_value=(VINTAGE_FIELDS, self.rows)):
            return audit_availability(Path("fake.csv"), cutoff, dates)

    def test_revision_and_missing_cohort(self):
        dates = ["2026-01-02", "2026-01-05", "2026-01-03"]
        r = self.audit("2026-01-04T11:00:00+01:00", dates)
        self.assertEqual(r["captured_dates_as_of"], 1)
        self.assertEqual(r["versions_recorded_after_cutoff"], 2)
        self.assertEqual(r["requested_dates"][dates[0]]["selected_known_at_utc"], "2026-01-04T10:00:00+00:00")
        self.assertEqual(r["requested_dates"][dates[1]]["status"], "first_capture_after_cutoff")
        self.assertEqual(r["requested_dates"][dates[2]]["status"], "not_captured_in_archive")
        self.assertEqual(self.audit("2026-01-06T10:00:00Z", dates)["requested_dates"][dates[0]]["selected_known_at_utc"], "2026-01-06T10:00:00+00:00")

    def test_before_first_capture(self):
        r = self.audit("2026-01-03T00:00:00Z")
        self.assertEqual(r["captured_dates_as_of"], 0)
        self.assertEqual(r["dates_first_captured_later"], 2)

    def test_conflict_at_old_stamp_even_after_newer_version(self):
        self.rows.append(row("2026-01-02", "2026-01-04T11:00:00+01:00", "1.9"))
        with self.assertRaisesRegex(ValueError, "conflicto"):
            self.audit("2026-01-07T00:00:00Z")

    def test_future_observation_and_naive_cutoff(self):
        with self.assertRaises(ValueError):
            self.audit("2026-01-07T00:00:00")
        self.rows.append(row("2026-01-07", "2026-01-06T10:00:00Z", "1"))
        with self.assertRaises(ValueError):
            self.audit("2026-01-08T00:00:00Z")
