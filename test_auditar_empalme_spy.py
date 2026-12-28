import io
import json
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch
from datetime import date, timedelta
from pathlib import Path
from auditar_empalme_spy import compare, load_archive, compare_candidate, main, CANDIDATE_START, END, modeled_dates, compare_model


def sample():
    return {date(2016, 1, 4)+timedelta(days=i): (100+i, 102+i, 99+i, 101+i, 50)
            for i in range(20)}


class SpliceTest(unittest.TestCase):
    def test_constant_scale_is_compatible(self):
        old = sample()
        new = {d: tuple(x*0.9 for x in v) for d,v in old.items()}
        self.assertEqual(compare(old, new)["status"], "compatible_observed_overlap")

    def test_material_difference(self):
        old = sample()
        new = dict(old)
        day = list(new)[5]
        new[day] = tuple(x*1.005 for x in new[day])
        result = compare(old, new)
        self.assertEqual(result["status"], "material_difference")
        self.assertEqual(result["dates_with_material_ohlc_deviation"], 1)
        self.assertEqual(result["intervals_with_material_return_deviation"], 2)

    def test_missing_and_short_abstain(self):
        old = sample()
        new = dict(old)
        new.pop(next(iter(new)))
        self.assertEqual(compare(old, new)["status"], "unavailable")
        self.assertEqual(compare(new, new)["status"], "unavailable")

    def test_archive_currency_and_base_and_cutoff(self):
        header = "date,open,high,low,close,volume,symbol,source,price_basis,retrieved_at_utc,currency\n"
        row = "2016-01-04,100,102,99,101,50,SPY,Yahoo Finance via yfinance,dividend_and_split_adjusted,2026-12-19T14:57:21+00:00,USD\n"
        with patch.object(Path, "open", return_value=io.StringIO(header+row+"2017-01-03,INVALID\n")):
            self.assertEqual(len(load_archive(Path("csv"))[0]), 1)
        for wrong in [row.replace("USD","EUR"), row.replace("dividend_and_split_adjusted","nominal_unadjusted")]:
            with patch.object(Path, "open", return_value=io.StringIO(header+wrong)):
                with self.assertRaises(ValueError):
                    load_archive(Path("csv"))

    def test_candidate_metadata_and_truncated_abstention(self):
        old = sample()
        values = next(iter(old.values()))
        batch = {**old, date(2002, 1, 2): values, date(2015, 12, 31): values}
        result = compare_candidate(old, batch)
        self.assertEqual(result["status"], "compatible_observed_overlap")
        self.assertEqual(result["candidate"]["observed_rows"], 2)
        self.assertFalse(result["candidate"]["calendar_continuity_verified"])
        self.assertTrue(result["candidate"]["same_batch_as_overlap"])
        self.assertEqual(compare_candidate(old, old)["status"], "unavailable")
        batch.pop(date(2002, 1, 2))
        self.assertEqual(compare_candidate(old, batch)["status"], "unavailable")

    def test_candidate_cli_one_download(self):
        old = sample()
        values = next(iter(old.values()))
        batch = {**old, date(2002, 1, 2): values, date(2015, 12, 31): values}
        out = io.StringIO()
        with patch("sys.argv", ["auditar_empalme_spy.py", "--archive", "csv", "--candidate"]), \
             patch("auditar_empalme_spy.load_archive", return_value=(old, None)), \
             patch("auditar_empalme_spy.download_validated", return_value=(batch, "capture")) as download, \
             redirect_stdout(out):
            self.assertEqual(main(), 0)
        download.assert_called_once_with("SPY", CANDIDATE_START, END)
        result = json.loads(out.getvalue())
        self.assertEqual(result["candidate"]["observed_rows"], 2)
        self.assertNotIn("open", result["candidate"])
        self.assertEqual(result["matched_dates"], 20)

    def test_calendar_model_extraordinary_and_year_end(self):
        days = modeled_dates()
        for d in (date(2004,6,11), date(2007,1,2), date(2012,10,29),
                  date(2012,10,30), date(2015,4,3)):
            self.assertNotIn(d, days)
        self.assertIn(date(2010,12,31), days)
        self.assertIn(date(2012,11,23), days)
        self.assertEqual(len(days), 3525)

    def test_equal_counts_do_not_hide_missing_and_extra(self):
        expected = modeled_dates()
        observed = expected-{date(2004,6,10)} | {date(2004,6,11)}
        result = compare_model(observed, expected)
        self.assertEqual(result["observed_count"], result["expected_count"])
        self.assertFalse(result["model_dates_match"])
        self.assertEqual(result["missing_dates"], ["2004-06-10"])
        self.assertEqual(result["extra_dates"], ["2004-06-11"])
        self.assertFalse(result["venue_calendar_verified"])

    def test_candidate_model_mismatch_prevents_compatible_status(self):
        old = sample()
        values = next(iter(old.values()))
        observed = modeled_dates()-{date(2004,6,10)} | {date(2004,6,11)}
        batch = {**old, **{d: values for d in observed}}
        result = compare_candidate(old, batch, audit_model=True)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["reason"], "candidate_model_dates_mismatch")
