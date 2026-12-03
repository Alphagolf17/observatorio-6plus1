from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from alfred_disponibilidad import Archive, build


def observation(d, start, end, v):
    return {"date": d, "realtime_start": start, "realtime_end": end, "value": v}


def response(*rows, **kw):
    return dict(dict(realtime_start="2025-01-01", realtime_end="2025-02-01",
                     output_type=1, units="lin", count=len(rows), offset=0,
                     observations=list(rows)), **kw)


class TestAvailability(unittest.TestCase):
    def setUp(self):
        self.old = observation("2025-01-02", "2025-01-03", "2025-01-09", "100")
        self.revision = observation("2025-01-02", "2025-01-10", "2025-02-01", "200")
        self.next = observation("2025-01-09", "2025-01-13", "2025-02-01", "300")
        self.archive = Archive(response(self.next, self.revision, self.old))

    def test_only_what_the_previous_day_knew(self):
        self.assertEqual(self.archive.at(date(2025, 1, 3))["status"], "unavailable")
        self.assertEqual(self.archive.at(date(2025, 1, 10))["value"], "100")
        self.assertEqual(self.archive.at(date(2025, 1, 13))["value"], "200")
        self.assertEqual(self.archive.at(date(2025, 1, 14))["value"], "300")

    def test_missing_revision_is_not_previous_value(self):
        erased = dict(self.revision, value=".")
        a = Archive(response(self.old, erased))
        self.assertEqual(a.at(date(2025, 1, 14))["status"], "unavailable")

    def test_expired_vintage_is_not_carried(self):
        a = Archive(response(self.old, self.next))
        self.assertEqual(a.at(date(2025, 1, 13))["status"], "unavailable")

    def test_refuses_partial_or_conflicting_source(self):
        for bad in (response(self.old, count=2), response(self.old, offset=1),
                    response(self.old, output_type=4),
                    response(self.old, dict(self.revision, realtime_start="2025-01-09")),
                    response(dict(self.old, date="2025-01-04")),
                    response(self.old, realtime_end="2025-01-01")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Archive(bad)

    def test_cutoff_age_and_observation_date_bounds(self):
        self.assertEqual(self.archive.at(date(2025, 2, 3))["status"], "outside_archive")
        self.assertEqual(self.archive.at(date(2025, 1, 15), max_age=5)["status"], "stale")
        past = self.archive.at(date(2025, 1, 15), on_or_before=date(2025, 1, 2))
        self.assertEqual(past["value"], "200")

    def test_missing_series_and_duplicate_sessions_are_explicit(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "WALCL.json").write_text(json.dumps(response(self.old, self.revision)))
            r = build(path, ["2025-01-10"])
            self.assertEqual(r["sessions"][0]["series"]["WALCL"]["value"], "100")
            self.assertEqual(r["sessions"][0]["series"]["VIXCLS"]["status"], "missing_archive")
            with self.assertRaises(ValueError):
                build(path, ["2025-01-10", "2025-01-10"])


    def test_quarantine_keeps_known_history_without_repairing_future_row(self):
        impossible = observation("2025-01-10", "2025-01-08", "2025-01-11", "999")
        known_later = observation("2025-01-10", "2025-01-13", "2025-02-01", "250")
        with self.assertRaises(ValueError):
            Archive(response(self.old, impossible, known_later))
        data = response(self.old, impossible, known_later)
        a = Archive(data, quarantine_future_observations=True)
        self.assertEqual(a.quarantined_future_rows, 1)
        self.assertEqual(a.at(date(2025, 1, 10))["value"], "100")
        self.assertEqual(a.at(date(2025, 1, 13))["status"], "unavailable")
        self.assertEqual(a.at(date(2025, 1, 14))["value"], "250")
        bad = dict(impossible, realtime_end="2025-01-01")
        with self.assertRaises(ValueError):
            Archive(response(bad), quarantine_future_observations=True)
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "VIXCLS.json").write_text(json.dumps(data))
            out = build(path, ["2025-01-13"], quarantine_future_observations=True)
            self.assertEqual(out["quarantined_future_rows"], {"VIXCLS": 1})
