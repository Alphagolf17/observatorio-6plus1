from datetime import date, datetime, timezone
import unittest

from lab_macro_coverage import ExpectedObservation, require_pit_coverage
from lab_macro_pit import MacroPointInTime, Vintage


def dt(day):
    return datetime(2026, 2, day, 16, tzinfo=timezone.utc)


def expected(day, cutoff):
    return ExpectedObservation(date(2026, 2, day), dt(cutoff))


def row(day, released):
    return Vintage("SYNTH", date(2026, 2, day), 1.0, dt(released), dt(10),
                   "published_timestamp", "fixture://macro")


class CoverageTests(unittest.TestCase):
    def test_exact_expected_window_is_eligible(self):
        panel = MacroPointInTime([row(1, 2), row(2, 3)])
        coverage = require_pit_coverage(panel, "SYNTH", [expected(1, 2), expected(2, 3)])
        self.assertTrue(coverage.eligible)
        self.assertEqual((coverage.expected, coverage.matched, coverage.missing), (2, 2, ()))

    def test_latest_value_cannot_fill_missing_or_late_data(self):
        panel = MacroPointInTime([row(1, 2), row(3, 5)])
        missing = [expected(2, 3), expected(3, 4)]
        coverage = require_pit_coverage(panel, "SYNTH", [expected(1, 2), *missing])
        self.assertFalse(coverage.eligible)
        self.assertEqual(coverage.missing, tuple(missing))

    def test_no_recent_tail_can_make_earlier_window_eligible(self):
        coverage = require_pit_coverage(MacroPointInTime([row(3, 4)]), "SYNTH",
                                        [expected(1, 2), expected(2, 3)])
        self.assertFalse(coverage.eligible)
        self.assertEqual(coverage.matched, 0)

    def test_empty_and_duplicate_manifest_are_not_eligible(self):
        for inputs in ([], [expected(1, 2), expected(2, 2)]):
            with self.assertRaises(ValueError):
                require_pit_coverage(MacroPointInTime([]), "SYNTH", inputs)
