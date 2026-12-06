from datetime import date, datetime, timezone
from io import StringIO
import unittest

from verificar_nfci_credit import SAMPLES, confirm, exact_observation


class ProxyTests(unittest.TestCase):
    def make_rows(self, day, vintage, rows):
        csv_file = StringIO(f"observation_date,NFCICREDIT_{vintage:%Y%m%d}\n" + rows)
        return exact_observation(csv_file, day=day, vintage=vintage,
                                 retrieved=datetime(2026, 12, 6, tzinfo=timezone.utc),
                                 reference="fixture://proxy")

    def test_returned_range_does_not_substitute_other_weeks(self):
        day, before, after = SAMPLES[0]
        self.assertEqual(self.make_rows(day, before, "2016-01-01,3\n2016-01-15,4\n"), [])
        self.assertEqual(len(self.make_rows(day, after, f"{day},4\n2016-01-15,5\n")), 1)

    def test_missing_and_present_reproduce_a_publication_boundary(self):
        day, before, after = SAMPLES[2]
        def fetch(d, vintage):
            return self.make_rows(d, vintage, f"{d},.\n" if vintage == before else f"{d},1\n")
        self.assertEqual(confirm(SAMPLES[2], fetch), (day, before, after))

    def test_missing_expected_day_is_an_error_not_an_imputation(self):
        with self.assertRaisesRegex(ValueError, "No se reproduce"):
            confirm(SAMPLES[0], lambda d, v: [])
