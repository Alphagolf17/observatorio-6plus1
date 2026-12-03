from unittest import TestCase
from tga_diario import CLOSE, LEGACY, PRE_REDESIGN, normalize

CAPTURE = "2026-12-03T19:56:00+00:00"


def row(day, name, opening="123", closing="456"):
    return {"record_date": day, "account_type": name,
            "open_today_bal": opening, "close_today_bal": closing}


class TestTga(TestCase):
    def test_three_schemas_in_date_order(self):
        rows = [row("2022-04-18", CLOSE, "7", "null"),
                row("2021-10-01", PRE_REDESIGN),
                row("2021-09-30", LEGACY, closing="0"),
                row("2022-04-18", PRE_REDESIGN + " Opening Balance", "900", "null")]
        result = normalize(rows, CAPTURE)
        self.assertEqual([x["balance"] for x in result["observations"]], [0, 456, 7])
        self.assertTrue(all(x["published_at"] is None for x in result["observations"]))
        self.assertFalse(result["point_in_time_history"])

    def test_duplicate_close_rejected(self):
        rows = [row("2022-04-18", CLOSE)] * 2
        with self.assertRaisesRegex(ValueError, "exactly one"):
            normalize(rows, CAPTURE)

    def test_missing_close_is_not_filled(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            normalize([row("2022-04-18", PRE_REDESIGN + " Opening Balance")], CAPTURE)

    def test_invalid_close_is_not_treated_as_zero(self):
        with self.assertRaisesRegex(ValueError, "invalid TGA close"):
            normalize([row("2022-04-18", CLOSE, "null")], CAPTURE)

    def test_wrong_schema_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected TGA schema"):
            normalize([row("2022-04-18", PRE_REDESIGN)], CAPTURE)

    def test_require_provenance(self):
        with self.assertRaisesRegex(ValueError, "time zone"):
            normalize([row("2022-04-18", CLOSE)], "2026-12-03T19:56:00")

    def test_future_statement_rejected(self):
        with self.assertRaisesRegex(ValueError, "after capture"):
            normalize([row("2026-12-04", CLOSE)], CAPTURE)
