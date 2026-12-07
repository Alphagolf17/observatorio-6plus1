from datetime import timedelta, timezone
from io import StringIO
import unittest

from piloto_apertura_arca_dst_2022 import check


HEADER = "date,open,close,symbol,price_basis\n"


class ArcaDstTests(unittest.TestCase):
    def source(self, missing=None):
        rows = ("2022-03-11", "2022-03-14", "2022-11-04", "2022-11-07")
        return StringIO(HEADER + "".join(
            f"{day},100,101,SPY,dividend_and_split_adjusted\n" for day in rows if day != missing
        ) + "2022-11-08,IGNORE_PRICE\n")

    def test_spring_and_fall_shift_the_utc_open_in_opposite_directions(self):
        result = check(self.source())
        self.assertEqual([[x.utcoffset() for x in pair] for pair in result],
                         [[timedelta(hours=-5), timedelta(hours=-4)],
                          [timedelta(hours=-4), timedelta(hours=-5)]])

    def test_fixed_offset_fails_even_with_complete_bars(self):
        with self.assertRaisesRegex(ValueError, "cambio horario"):
            check(self.source(), timezone(timedelta(hours=-5)))

    def test_valid_calendar_does_not_impute_a_missing_monday_bar(self):
        with self.assertRaisesRegex(ValueError, "Falta el precio de la primera apertura"):
            check(self.source("2022-03-14"))
