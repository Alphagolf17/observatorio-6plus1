from io import StringIO
import unittest

from piloto_apertura_arca_2022 import check, read_openings


HEADER = "date,symbol,price_basis,open\n"
BASE = "dividend_and_split_adjusted"


class ArcaPilotTests(unittest.TestCase):
    def source(self, rows):
        return StringIO(HEADER + "".join(f"{date},SPY,{BASE},{price}\n" for date, price in rows))

    def test_primary_session_holiday_early_close_and_weekend(self):
        rows = [("2022-11-23", 98), ("2022-11-25", 101), ("2022-11-28", 99)]
        result = check(self.source(rows))
        self.assertEqual([[x.isoformat() for x in pair] for pair in result],
                         [["2022-11-23T16:00:00-05:00", "2022-11-25T09:30:00-05:00"],
                          ["2022-11-25T13:00:00-05:00", "2022-11-28T09:30:00-05:00"]])

    def test_missing_short_session_does_not_use_monday(self):
        with self.assertRaisesRegex(ValueError, "Falta el precio de la primera apertura"):
            check(self.source([("2022-11-23", 98), ("2022-11-28", 99)]))

    def test_rogue_holiday_bar_rejected(self):
        with self.assertRaisesRegex(ValueError, "fuera de las sesiones oficiales"):
            read_openings(self.source([("2022-11-24", 100), ("2022-11-25", 101)]))

    def test_does_not_use_price_after_window(self):
        rows = [("2022-11-23", 98), ("2022-11-25", 101), ("2022-11-28", 99),
                ("2022-11-29", "NOT_A_PRICE")]
        self.assertEqual(len(check(self.source(rows))), 2)
