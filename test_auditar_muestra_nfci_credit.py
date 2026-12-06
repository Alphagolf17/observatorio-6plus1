from datetime import date
import unittest
from urllib.error import HTTPError

from auditar_muestra_nfci_credit import Result, probe, sample


class SampleTests(unittest.TestCase):
    def test_inaccessible_does_not_count_as_valid_absence(self):
        day = date(2022, 6, 3)
        def fail_not_found(*args):
            raise HTTPError("https://example.test", 404, "Not Found", None, None)
        self.assertEqual(probe(day, day, fail_not_found), Result.INACCESSIBLE)
        self.assertEqual(probe(day, day, lambda *_: []), Result.ABSENT)
        self.assertEqual(probe(day, day, lambda *_: [object()]), Result.PRESENT)

    def test_rate_limit_is_not_an_absent_vintage(self):
        def rate_limited(*args):
            raise HTTPError("https://example.test", 429, "Too Many Requests", None, None)
        with self.assertRaises(HTTPError):
            probe(date(2022, 6, 3), date(2022, 6, 7), rate_limited)

    def test_predeclared_dates_and_bound_of_twelve_requests(self):
        calls = []
        def read(day, vintage):
            calls.append((day, vintage))
            return []
        rows = list(sample(read))
        self.assertEqual([x[0].isoformat() for x in rows],
                         ["2016-06-03", "2017-06-02", "2018-06-01", "2019-06-07",
                          "2021-06-04", "2022-06-03"])
        self.assertEqual(len(set(calls)), 12)
        self.assertTrue(all(x[1].weekday() == 1 and x[2].weekday() == 2 for x in rows))
