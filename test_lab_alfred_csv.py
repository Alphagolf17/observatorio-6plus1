from datetime import date, datetime, timezone
from io import StringIO
import unittest

from lab_alfred_csv import read_alfred_graph
from lab_macro_pit import MacroPointInTime


def read(s, stamp=date(2026, 3, 8)):
    return read_alfred_graph(StringIO(s), series="TEST", vintage_day=stamp,
                            retrieved_at=datetime(2026, 3, 12, tzinfo=timezone.utc),
                            source_reference="fixture://alfred/day")


class AlfredCsvTests(unittest.TestCase):
    def test_exact_vintage_only_with_midnight_gate(self):
        before = date(2026, 3, 6)
        lines = read("observation_date,TEST_20260306\n2026-02-01,3\n", before)
        lines += read("observation_date,TEST_20260308\n2026-02-01,4\n")
        panel = MacroPointInTime(lines)
        self.assertEqual(panel.latest("TEST", datetime(2026, 3, 9, 4, 59, tzinfo=timezone.utc)).value, 3)
        self.assertEqual(panel.latest("TEST", datetime(2026, 3, 9, 5, tzinfo=timezone.utc)).value, 4)

    def test_absence_remains_absent(self):
        lines = read("observation_date,TEST_20260308\n2026-02-01,.\n2026-01-01,\n")
        self.assertEqual(lines, [])

    def test_wrong_version_or_duplicates_rejected(self):
        with self.assertRaisesRegex(ValueError, "vintage"):
            read("observation_date,TEST_20260307\n2026-02-01,1\n")
        with self.assertRaisesRegex(ValueError, "duplicada"):
            read("observation_date,TEST_20260308\n2026-02-01,1\n2026-02-01,2\n")
