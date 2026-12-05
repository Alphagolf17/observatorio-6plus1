from datetime import date, datetime, timezone
import unittest

from lab_macro_pit import MacroPointInTime, Vintage, availability_after_vintage_day


def dt(s):
    return datetime.fromisoformat(s)


def make(day, value, release, evidence="published_timestamp",
         retrieved="2026-04-04T20:00:00+00:00"):
    return Vintage("SYNTH", date.fromisoformat(day), value, dt(release), dt(retrieved),
                   evidence, "fixture://source/edition")


class MacroPitTests(unittest.TestCase):
    def test_revision_and_original_release_boundary(self):
        old = make("2026-01-31", 1, "2026-02-13T08:30:00-05:00")
        rev = make("2026-01-31", 2, "2026-03-13T08:30:00-04:00")
        p = MacroPointInTime([rev, old])
        self.assertIsNone(p.latest("SYNTH", dt("2026-02-13T13:29:59+00:00")))
        self.assertEqual(p.latest("SYNTH", dt("2026-02-13T13:30:00+00:00")), old)
        self.assertEqual(p.latest("SYNTH", dt("2026-03-13T12:29:59+00:00")), old)
        self.assertEqual(p.latest("SYNTH", dt("2026-03-13T12:30:00+00:00")), rev)

    def test_new_revision_of_old_period_does_not_replace_later_observation(self):
        old = make("2026-01-31", 1, "2026-03-03T10:00:00+00:00")
        new = make("2026-02-28", 2, "2026-03-02T10:00:00+00:00")
        p = MacroPointInTime([old, new])
        cutoff = dt("2026-03-03T11:00:00+00:00")
        self.assertEqual(list(p.snapshot("SYNTH", cutoff).values()), [old, new])
        self.assertEqual(p.latest("SYNTH", cutoff), new)
        self.assertEqual(p.snapshot("UNKNOWN", cutoff), {})

    def test_day_only_archives_use_next_local_midnight_with_dst(self):
        lim = availability_after_vintage_day(date(2026, 3, 8), "America/New_York")
        self.assertEqual(lim, datetime(2026, 3, 9, 4, tzinfo=timezone.utc))
        vintage = make("2026-01-31", 5, lim.isoformat(), "archive_vintage_date")
        p = MacroPointInTime([vintage])
        self.assertIsNone(p.latest("SYNTH", dt("2026-03-09T03:59:59+00:00")))
        self.assertEqual(p.latest("SYNTH", lim), vintage)

    def test_capture_is_not_a_license_to_backdate(self):
        with self.assertRaisesRegex(ValueError, "no acredita"):
            MacroPointInTime([make("2026-01-31", 1, "2026-02-01T10:00:00+00:00",
                                   "contemporaneous_capture")])

    def test_naive_cutoff_and_ambiguous_revision_are_rejected(self):
        r = make("2026-01-31", 1, "2026-02-01T10:00:00+00:00")
        with self.assertRaisesRegex(ValueError, "ambiguas"):
            MacroPointInTime([r, r])
        with self.assertRaisesRegex(ValueError, "con zona"):
            MacroPointInTime([r]).snapshot("SYNTH", dt("2026-02-01T10:00:00"))

    def test_future_release_and_unverified_retrieval_are_rejected(self):
        for r in (make("2026-01-31", 1, "2026-12-01T10:00:00+00:00"),
                  make("2026-01-31", 1, "2026-02-01T10:00:00+00:00", "download_only")):
            with self.assertRaisesRegex(ValueError, "evidencia"):
                MacroPointInTime([r])
